"""Tests of `dist/scripts/acme-certificate`, the program that gets and renews
the certificate of Meepearl's public name with lego, as root.

It is never run as it is. Every run goes through `_AcmeWorld.run`, which is
the `_World` of the tests of the set-up script (the folder that stands for
the system, `MARINER3D_ROOT`, and the guard that refuses any other folder)
with a `PATH` that holds only stand-ins: they write down what they are given
in `calls.log`, and refuse any path outside the folder of the test. The real
`lego`, `openssl`, `systemctl` and `install` are not reachable from it.
Only `stat`, `cmp` and `grep`, which change nothing, are the real ones.
"""

import fcntl
import os
import pathlib
import re
import shlex
import shutil
import tempfile
import subprocess
from typing import Dict
from unittest import TestCase

from pyexpect import expect

from mariner.tests import test_setup_script as setup
from mariner.tests.folders import remove_tree

SCRIPT: pathlib.Path = (
    pathlib.Path(__file__).parent.parent.parent
    / "dist"
    / "scripts"
    / "acme-certificate"
)

DOMAIN = "printer.example.org"
EMAIL = "owner@example.org"
SECRET = "Zq7-hunter2-Vx"
CONF = f"DOMAIN={DOMAIN}\nDNS_PROVIDER=bookmyname\nEMAIL={EMAIL}\n"
CONF_NO_EMAIL = f"DOMAIN={DOMAIN}\nDNS_PROVIDER=bookmyname\n"
STORE = "<root>/var/lib/mariner3d-acme"
TLS = "<root>/etc/mariner/tls"
CERTIFICATES = f"{STORE}/certificates"
VERSION = "lego version 4.35.2 linux/arm64\n"
HELP = (
    "NAME:\n   lego - Let's Encrypt client and ACME library\n"
    "GLOBAL OPTIONS:\n"
    "   --domains value, -d value   Add a domain to the process.\n"
    "   --server value, -s value    CA hostname (and optionally :port).\n"
    "   --accept-tos, -a            By setting this flag to true you indicate\n"
    "   --email value, -m value     Email used for registration.\n"
    "   --dns value                 Solve a DNS-01 challenge.\n"
    "   --dns.resolvers value       Set the resolvers.\n"
    "   --key-type value, -k value  Key type to use for private keys.\n"
    "   --path value                Directory to use for storing the data.\n"
)
RENEW_HELP = "OPTIONS:\n   --days value   The number of days left on a certificate\n"
ARI_DISABLE = "   --ari-disable   Do not use the renewal information extension.\n"
ARI_ENABLE = "   --ari-enable    Use the renewal information extension.\n"
CERT = "FAKE-CERTIFICATE-FROM-LEGO\n"
KEY = "FAKE-KEY-FROM-LEGO\n"
OPTIONS = f"--accept-tos --email {EMAIL} --dns bookmyname --domains {DOMAIN}"
OPTIONS_NO_EMAIL = f"--accept-tos --dns bookmyname --domains {DOMAIN}"
STAGING_URL = "https://acme-staging-v02.api.letsencrypt.org/directory"
# The one line of the program that the guard of the set-up script flags: a
# URL has `//` in it, which looks like a path to it. Said here, whole, so
# that no other line gets the same treatment.
URL_LINE = f"STAGING_SERVER={STAGING_URL}"
CRED_DIR = "etc/mariner3d-acme/credentials"

LOGIN_HINT = (
    "The DNS provider may have refused the login or password: check them on its"
    " site. To type them again, delete the files in /etc/mariner3d-acme/credentials,"
    " then run the set-up again."
)
UNAUTHORIZED_HINT = (
    "Let's Encrypt did not find the right record in the DNS: the DNS provider"
    " can be slow to show it. Run the same command again later."
)
HINTS: Dict[str, str] = {
    "rateLimited": (
        "Let's Encrypt asks to wait before trying again: see the time in the"
        " lines above."
    ),
    "CAA": "A CAA record of the domain does not allow Let's Encrypt.",
    "propagation": (
        "The DNS record was not seen in time: the DNS provider can be slow."
        " Run the same command again later."
    ),
    "time limit exceeded": (
        "The DNS record was not seen in time: the DNS provider can be slow."
        " Run the same command again later."
    ),
    "error: 403 :: urn:ietf:params:acme:error:unauthorized :: Incorrect TXT record": (
        UNAUTHORIZED_HINT
    ),
    "bookmyname: unexpected status code: [status code: 401] body: denied": LOGIN_HINT,
    "BookMyName: Invalid login": LOGIN_HINT,
    "something else broke": "The lines above say why.",
}


def _real(name: str) -> str:
    if name == "rm":
        # Not the first `rm` of the PATH: a session can have a guard in front
        # of it that runs "the next rm of the PATH", which, in the PATH of a
        # stand-in, is the stand-in itself.
        return shlex.quote(
            next(p for p in ("/usr/bin/rm", "/bin/rm") if pathlib.Path(p).exists())
        )
    return shlex.quote(setup._tool(name))


class _AcmeWorld(setup._World):
    """The world of the set-up script's tests, with the stand-ins that this
    program needs instead of the ones that one needs."""

    def __init__(self) -> None:
        super().__init__({})
        for entry in self.bin.iterdir():
            entry.unlink()
        for name in ("stat", "cmp", "grep"):
            (self.bin / name).symlink_to(setup._tool(name))
        # The real one, that does not wait: what is looked at is that the
        # program does not go on.
        flock = self.bin / "flock"
        flock.write_text(
            f"#!{setup._tool('bash')}\n"
            f'case "$*" in "-n 9" | "-w 1500 9") exec {_real("flock")} -n 9 ;; esac\n'
        )
        flock.chmod(0o755)
        self.control: pathlib.Path = self.base / "control"
        self.control.mkdir()
        self.set_lego()
        self._checked("rm", "-rf|-f", real="rm")
        self._checked("mkdir", "-p", real="mkdir")
        self._checked("chmod", "", real="chmod", modes=True)
        self._checked("tee", "", real="tee")
        # The real mv, noted, and only inside the root folder, as in the
        # tests of the set-up script.
        self._stub(
            "mv",
            'for a in "$@"; do case "$a" in\n'
            "  -f) ;;\n"
            f"  *) {setup._INSIDE_ROOT.format(what='mv', path='$a')}"
            "  ;;\n"
            "esac; done\n"
            f'exec {_real("mv")} "$@"',
        )
        # What the real one would also do is give the files to the group
        # `mariner`: tests run as root and there is no such group here.
        self._stub(
            "install",
            '[ "$#" -eq 8 ] && [ "$1 $2 $3 $4 $5 $6" = "-o root -g mariner -m 0640" ]'
            ' || { echo "install: not the form allowed: $*" >&2; exit 98; }\n'
            f"{setup._INSIDE_ROOT.format(what='install', path='$7')}"
            f"{setup._INSIDE_ROOT.format(what='install', path='$8')}"
            f'{_real("cp")} "$7" "$8" && {_real("chmod")} 0640 "$8"\nexit 0',
        )
        exit_file = shlex.quote(str(self.control / "systemctl-exit"))
        self._stub(
            "systemctl",
            '[ "$*" = "try-restart mariner3d.service" ] || { echo "systemctl:'
            ' not the form allowed: $*" >&2; exit 98; }\n'
            f"[ -e {exit_file} ]"
            f' && exit "$({_real("cat")} {exit_file})"\n'
            "exit 0",
        )
        # No real openssl: the first line of the file is all it "reads", so
        # that a matching pair in a test is two files with the same first
        # line. Only the two forms of the program are known.
        self._stub(
            "openssl",
            '{ [ "$#" -eq 5 ] && [ "$1 $2 $3 $4" = "x509 -noout -pubkey -in" ] &&'
            ' f=$5; } || { [ "$#" -eq 4 ] && [ "$1 $2 $3" = "pkey -pubout -in" ]'
            ' && f=$4; } || { echo "openssl: not the form allowed: $*" >&2;'
            " exit 98; }\n"
            f"{setup._INSIDE_ROOT.format(what='openssl', path='$f')}"
            '[ -f "$f" ] || exit 1\n'
            'IFS= read -r line < "$f"; printf "%s\\n" "$line"\nexit 0',
        )

    def _checked(self, name: str, flags: str, real: str, modes: bool = False) -> None:
        """The real tool, but every path it is given is checked to be inside
        the root folder of the test, and any flag that is not in `flags` (a
        pattern of the shell) is refused."""
        known = f"  {flags}) continue;;\n" if flags else ""
        mode = "  [0-7][0-7][0-7]|[0-7][0-7][0-7][0-7]) continue;;\n" if modes else ""
        self._stub(
            name,
            'for a in "$@"; do\n'
            '  case "$a" in\n'
            f"{known}{mode}"
            f'  -*) echo "{name}: flag not allowed: $a" >&2; exit 99;;\n'
            "  esac\n"
            f"{setup._INSIDE_ROOT.format(what=name, path='$a')}"
            "done\n"
            f'exec {_real(real)} "$@"',
        )

    def set_lego(
        self,
        version: str = VERSION,
        help: str = HELP,
        renew_help: str = RENEW_HELP,
        line: str = "",
        status: int = 0,
        crt: str = CERT,
        key: str = KEY,
    ) -> None:
        """What `lego` answers and does: its text for --version, --help and
        renew --help; for run and renew, the line it prints, how it ends,
        and the certificate it leaves in the folder it is given."""
        for name, value in (
            ("version", version),
            ("help", help),
            ("renew-help", renew_help),
            ("line", line),
            ("exit", f"{status}\n"),
            ("crt", crt),
            ("key", key),
        ):
            (self.control / f"lego-{name}").write_text(value)
        control = shlex.quote(str(self.control))
        cat = _real("cat")
        self._stub(
            "lego",
            f'case "$1" in\n  --version) {cat} {control}/lego-version; exit 0;;\n'
            f"  --help) {cat} {control}/lego-help; exit 0;;\n"
            f'  renew) [ "$2" = --help ] && {{ {cat} {control}/lego-renew-help;'
            " exit 0; };;\n"
            "esac\n"
            'path=; domain=\nwhile [ "$#" -gt 0 ]; do case "$1" in\n'
            "  --path) path=$2; shift;; --domains) domain=$2; shift;;\n"
            "esac; shift; done\n"
            f"{setup._INSIDE_ROOT.format(what='lego', path='$path')}"
            f"log={shlex.quote(str(self.calls_log))}\n"
            'if [ -e "$path" ]; then echo "lego-path-existed yes" >> "$log";'
            ' else echo "lego-path-existed no" >> "$log"; fi\n'
            # The names of what it is given, and nothing of the content of the
            # files: whether they exist, and the two numbers.
            f"{_real('env')} > {control}/lego-env.txt\n"
            f"{_real('env')} | while IFS== read -r k v; do case \"$k\" in\n"
            "  *_PROPAGATION_TIMEOUT|*_POLLING_INTERVAL)"
            ' echo "lego-env $k=$v" >> "$log";;\n'
            '  *_FILE) if [ -f "$v" ]; then case "$v" in "$MARINER3D_ROOT"/*)'
            ' echo "lego-env $k=file-in-root" >> "$log";;'
            ' *) echo "lego-env $k=file-outside-root" >> "$log";; esac;'
            ' else echo "lego-env $k=no-file" >> "$log"; fi;;\n'
            "  PATH|HOME|LC_ALL|MARINER3D_ROOT|PWD|OLDPWD|SHLVL|_) ;;\n"
            '  *) echo "lego-env-unexpected $k" >> "$log";;\n'
            "esac; done\n"
            f"{cat} {control}/lego-line >&2\n"
            f"code=$({cat} {control}/lego-exit)\n"
            # What lego does first: it makes its folder.
            f'{_real("mkdir")} -p "$path"\n'
            'if [ "$code" -eq 0 ]; then\n'
            f'  {_real("mkdir")} -p "$path/certificates"\n'
            f'  {cat} {control}/lego-crt > "$path/certificates/$domain.crt"\n'
            f'  {cat} {control}/lego-key > "$path/certificates/$domain.key"\n'
            "fi\n"
            'exit "$code"',
        )

    def set_dpkg(self, version: str, status: int = 0) -> None:
        """The stand-in of `dpkg-query` (absent unless a test puts it): it says
        the version of the package and ends as told. Only the one form."""
        cat = _real("cat")
        (self.control / "dpkg-version").write_text(version)
        control = shlex.quote(str(self.control))
        self._stub(
            "dpkg-query",
            '[ "$*" = \'-W -f=${Version} lego\' ] || { echo "dpkg-query: not the form'
            ' allowed: $*" >&2; exit 98; }\n'
            f"{cat} {control}/dpkg-version\nexit {status}",
        )

    def no_lego(self) -> None:
        (self.bin / "lego").unlink()

    def systemctl_fails(self) -> None:
        (self.control / "systemctl-exit").write_text("1\n")

    def run(
        self, *arguments: str, extra_env: dict[str, str] | None = None
    ) -> tuple[int, str, str]:
        # The guard that stands between the program and the real system.
        setup._check_test_root(self.root, self.base)
        done = subprocess.run(
            [setup._tool("bash"), str(SCRIPT), *arguments],
            **self._options(extra_env),
        )
        return done.returncode, done.stdout, done.stderr

    def put(self, name: str, text: str, mode: int = 0o600) -> pathlib.Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(mode)
        return path

    def seed(self, conf: str = CONF, tls: bool = True) -> None:
        """A system that is set up: settings, the two credentials, and the
        folder of the certificate."""
        self.put("etc/mariner3d-acme/renew.conf", conf)
        (self.root / CRED_DIR).mkdir(parents=True)
        (self.root / CRED_DIR).chmod(0o700)
        self.put(f"{CRED_DIR}/BOOKMYNAME_USERNAME", "alice\n")
        self.put(f"{CRED_DIR}/BOOKMYNAME_PASSWORD", f"{SECRET}\n")
        if tls:
            (self.root / "etc/mariner/tls").mkdir(parents=True)

    def in_store(self, crt: str = CERT, key: str = KEY) -> None:
        self.put(f"var/lib/mariner3d-acme/certificates/{DOMAIN}.crt", crt)
        self.put(f"var/lib/mariner3d-acme/certificates/{DOMAIN}.key", key)

    def shown(self) -> list[str]:
        return [call.replace(str(self.root), "<root>") for call in self.calls()]

    def lego_runs(self) -> list[str]:
        return [call for call in self.shown() if call.startswith("lego --path")]

    def changes(self) -> list[str]:
        return [
            call
            for call in self.shown()
            if call.startswith(("install", "mv", "systemctl"))
        ]


class _AcmeTest(TestCase):
    def setUp(self) -> None:
        self.world = _AcmeWorld()
        self.addCleanup(remove_tree, self.world.base, True)
        self.world.seed()

    def run_it(
        self, *arguments: str, extra_env: dict[str, str] | None = None
    ) -> tuple[int, str, str]:
        return self.world.run(*arguments, extra_env=extra_env)


class StandInsTest(TestCase):
    """The stand-ins alone, on paths of the folder of the test."""

    def setUp(self) -> None:
        self.world = _AcmeWorld()
        self.addCleanup(remove_tree, self.world.base, True)
        self.elsewhere = pathlib.Path(tempfile.mkdtemp(prefix="mariner-setup-test-"))
        self.addCleanup(remove_tree, self.elsewhere, True)

    def stand_in(
        self, name: str, *arguments: str, root: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(self.world.bin / name), *arguments],
            env={
                "PATH": str(self.world.bin),
                "MARINER3D_ROOT": str(self.world.root) if root is None else root,
            },
            cwd=str(self.world.base),
            capture_output=True,
            text=True,
            timeout=20,
        )

    def test_the_rm_stand_in_removes_a_folder_inside_the_test_root(self) -> None:
        (self.world.root / "d" / "e").mkdir(parents=True)
        (self.world.root / "d" / "e" / "f").write_text("x")
        done = self.stand_in("rm", "-rf", f"{self.world.root}/d")
        expect((done.returncode, done.stderr)).to_equal((0, ""))
        expect((self.world.root / "d").exists()).to_equal(False)

    def test_the_rm_stand_in_refuses_everything_else(self) -> None:
        kept = self.elsewhere / "kept"
        kept.write_text("kept")
        (self.world.root / "inside").write_text("kept")
        (self.world.root / "link").symlink_to(self.elsewhere)
        for arguments in (
            ("-rf", str(kept)),
            ("-rf", str(self.elsewhere)),
            ("-rf", f"{self.world.root}/../x"),
            ("-rf", f"{self.world.root}/a/../x"),
            ("-rf", f"{self.world.root}/link"),
            ("-rf", "relative"),
            ("-rf", "/"),
            ("-r", f"{self.world.root}/inside"),
            ("-rfv", f"{self.world.root}/inside"),
            ("--no-preserve-root", "-rf", f"{self.world.root}/inside"),
            ("-rf", f"{self.world.root}/inside", str(kept)),
        ):
            done = self.stand_in("rm", *arguments)
            expect((arguments, done.returncode)).to_equal((arguments, 99))
        for root in ("", "/"):
            done = self.stand_in("rm", "-rf", str(kept), root=root)
            expect((root, done.returncode)).to_equal((root, 99))
        expect(kept.read_text()).to_equal("kept")
        expect((self.world.root / "inside").read_text()).to_equal("kept")
        expect(sorted(path.name for path in self.elsewhere.iterdir())).to_equal(
            ["kept"]
        )

    def test_mkdir_chmod_and_tee_stay_inside_the_test_root(self) -> None:
        target = self.world.root / "a" / "b"
        expect(self.stand_in("mkdir", "-p", str(target)).returncode).to_equal(0)
        file = self.world.root / "f"
        done = subprocess.run(
            [str(self.world.bin / "tee"), str(file)],
            input="hello\n",
            env={"PATH": str(self.world.bin), "MARINER3D_ROOT": str(self.world.root)},
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect((done.stdout, file.read_text())).to_equal(("hello\n", "hello\n"))
        expect(self.stand_in("chmod", "0600", str(file)).returncode).to_equal(0)
        expect(oct(file.stat().st_mode & 0o777)).to_equal("0o600")
        outside = self.elsewhere / "x"
        for arguments in (
            ("mkdir", "-p", str(outside)),
            ("mkdir", "-m", "0777", str(target)),
            ("mkdir", "-p", f"{self.world.root}/../x"),
            ("chmod", "0600", str(self.elsewhere)),
            ("chmod", "-R", "0600", str(file)),
            ("tee", str(outside)),
            ("tee", "-a", str(file)),
        ):
            done = self.stand_in(*arguments)
            expect((arguments, done.returncode)).to_equal((arguments, 99))
        expect(sorted(path.name for path in self.elsewhere.iterdir())).to_equal([])

    def test_the_install_stand_in_copies_a_file_inside_the_root_with_mode_0640(
        self,
    ) -> None:
        source = self.world.put("s", "content\n")
        target = self.world.root / "t"
        form = ("-o", "root", "-g", "mariner", "-m", "0640")
        done = self.stand_in("install", *form, str(source), str(target))
        expect((done.returncode, done.stderr)).to_equal((0, ""))
        expect(target.read_text()).to_equal("content\n")
        expect(oct(target.stat().st_mode & 0o777)).to_equal("0o640")

    def test_the_install_stand_in_refuses_other_forms_and_other_places(self) -> None:
        source = self.world.put("s", "content\n")
        target = f"{self.world.root}/t"
        form = ("-o", "root", "-g", "mariner", "-m", "0640")
        for arguments in (
            (str(source), target),
            ("-o", "root", "-g", "mariner", "-m", "0644", str(source), target),
            ("-o", "root", "-g", "root", "-m", "0640", str(source), target),
            ("-d", target),
            (*form, str(source)),
            (),
        ):
            done = self.stand_in("install", *arguments)
            expect((arguments, done.returncode)).to_equal((arguments, 98))
        for source_, target_ in (
            (str(source), str(self.elsewhere / "t")),
            (str(source), f"{self.world.root}/../t"),
            (str(self.elsewhere / "s"), target),
            (str(source), "relative"),
        ):
            done = self.stand_in("install", *form, source_, target_)
            expect((source_, target_, done.returncode)).to_equal((source_, target_, 99))
        expect((self.world.root / "t").exists()).to_equal(False)
        expect(sorted(path.name for path in self.elsewhere.iterdir())).to_equal([])

    def test_the_openssl_stand_in_shows_the_first_line_and_knows_two_forms(
        self,
    ) -> None:
        file = self.world.put("f", "first\nsecond\n")
        for arguments in (
            ("x509", "-noout", "-pubkey", "-in", str(file)),
            ("pkey", "-pubout", "-in", str(file)),
        ):
            done = self.stand_in("openssl", *arguments)
            expect((done.stdout, done.returncode)).to_equal(("first\n", 0))
        for arguments in (
            ("x509", "-noout", "-text", "-in", str(file)),
            ("pkey", "-in", str(file)),
            ("genrsa",),
        ):
            expect(self.stand_in("openssl", *arguments).returncode).to_equal(98)
        outside = self.elsewhere / "o"
        outside.write_text("x\n")
        done = self.stand_in("openssl", "pkey", "-pubout", "-in", str(outside))
        expect(done.returncode).to_equal(99)

    def test_the_systemctl_stand_in_knows_one_command_and_fails_as_told(self) -> None:
        expect(
            self.stand_in("systemctl", "try-restart", "mariner3d.service").returncode
        ).to_equal(0)
        expect(self.stand_in("systemctl", "restart", "mariner3d").returncode).to_equal(
            98
        )
        self.world.systemctl_fails()
        expect(
            self.stand_in("systemctl", "try-restart", "mariner3d.service").returncode
        ).to_equal(1)

    def test_the_lego_stand_in_refuses_a_folder_outside_the_test_root(self) -> None:
        for path in (str(self.elsewhere / "p"), f"{self.world.root}/../p", "relative"):
            done = self.stand_in("lego", "--path", path, "--domains", DOMAIN, "run")
            expect((path, done.returncode)).to_equal((path, 99))
        expect(sorted(path.name for path in self.elsewhere.iterdir())).to_equal([])

    def test_the_bin_holds_only_what_the_program_may_use(self) -> None:
        expect(sorted(path.name for path in self.world.bin.iterdir())).to_equal(
            sorted(
                [
                    "chmod",
                    "cmp",
                    "flock",
                    "grep",
                    "install",
                    "lego",
                    "mkdir",
                    "mv",
                    "openssl",
                    "rm",
                    "stat",
                    "systemctl",
                    "tee",
                ]
            )
        )


class SettingsTest(_AcmeTest):
    def test_it_refuses_a_test_root_under_sudo(self) -> None:
        status, stdout, stderr = self.run_it("renew", extra_env={"SUDO_USER": "pi"})
        expect((status, stdout, stderr)).to_equal(
            (1, "", "MARINER3D_ROOT is for tests only\n")
        )
        expect(self.world.calls()).to_equal([])

    def test_a_command_it_does_not_know_prints_the_usage_and_exits_2(self) -> None:
        for arguments in (
            (),
            ("start",),
            ("run", "--production"),
            ("run", "--staging", "x"),
            ("renew", "x"),
            ("deploy", "x"),
        ):
            status, stdout, stderr = self.run_it(*arguments)
            expect((arguments, status, stdout)).to_equal((arguments, 2, ""))
            expect(stderr.startswith("Usage: acme-certificate")).to_equal(True)
        expect(self.world.calls()).to_equal([])

    def test_without_settings_it_says_so(self) -> None:
        (self.world.root / "etc/mariner3d-acme/renew.conf").unlink()
        status, stdout, stderr = self.run_it("renew")
        expect((status, stdout)).to_equal((1, ""))
        expect("No settings in /etc/mariner3d-acme/renew.conf" in stderr).to_equal(True)
        expect(self.world.lego_runs()).to_equal([])

    def test_the_settings_are_accepted_with_and_without_an_email(self) -> None:
        for conf, options in ((CONF, OPTIONS), (CONF_NO_EMAIL, OPTIONS_NO_EMAIL)):
            self.world.put("etc/mariner3d-acme/renew.conf", conf)
            self.world.forget_calls()
            status, _, stderr = self.run_it("renew")
            expect((status, stderr)).to_equal((0, ""))
            expect(self.world.lego_runs()[0]).to_equal(
                f"lego --path {STORE} {options} --key-type ec256 renew --days 30"
            )

    def test_comments_blank_lines_and_a_last_line_without_a_newline_are_fine(
        self,
    ) -> None:
        self.world.put(
            "etc/mariner3d-acme/renew.conf",
            f"# the name\n\nDOMAIN={DOMAIN}\n# the provider\nDNS_PROVIDER=ovh\n\n"
            "EMAIL=a@b.org",
        )
        status, _, stderr = self.run_it("renew")
        expect((status, stderr)).to_equal((0, ""))
        expect(self.world.lego_runs()[0]).to_equal(
            f"lego --path {STORE} --accept-tos --email a@b.org --dns ovh"
            f" --domains {DOMAIN} --key-type ec256 renew --days 30"
        )

    def test_a_value_with_an_equal_sign_is_kept_whole(self) -> None:
        self.world.put(
            "etc/mariner3d-acme/renew.conf", CONF_NO_EMAIL + "EMAIL=a=b@example.org\n"
        )
        status, _, _ = self.run_it("renew")
        expect(status).to_equal(0)
        expect("--email a=b@example.org " in self.world.lego_runs()[0]).to_equal(True)

    def test_a_line_that_is_not_one_of_the_three_is_refused(self) -> None:
        for extra in (
            "FOO=bar\n",
            "domain=printer.example.org\n",
            "=x\n",
            "PATH=/x\n",
            " DOMAIN=printer.example.org\n",
            "$(touch x)=1\n",
        ):
            self.world.put("etc/mariner3d-acme/renew.conf", CONF + extra)
            self.world.forget_calls()
            status, stdout, stderr = self.run_it("renew")
            expect((extra, status, stdout)).to_equal((extra, 1, ""))
            expect((extra, stderr)).to_equal((extra, "renew.conf: unknown line\n"))
            expect(self.world.lego_runs()).to_equal([])

    def test_a_bad_domain_is_refused(self) -> None:
        for domain in (
            "Printer.example.org",
            "printer",
            "192.168.1.20",
            "-printer.example.org",
            "printer-.example.org",
            "printer.-example.org",
            "printer..example.org",
            ".example.org",
            "example.org.",
            "pri nter.example.org",
            "a" * 64 + ".org",
            ".".join(["a" * 63] * 4 + ["org"]),
            "",
        ):
            self.world.put(
                "etc/mariner3d-acme/renew.conf",
                f"DOMAIN={domain}\nDNS_PROVIDER=bookmyname\n",
            )
            status, stdout, stderr = self.run_it("renew")
            expect((domain, status, stdout)).to_equal((domain, 1, ""))
            expect((domain, "DOMAIN must be a name" in stderr)).to_equal((domain, True))
        expect(self.world.lego_runs()).to_equal([])
        self.world.put(
            "etc/mariner3d-acme/renew.conf",
            f"DOMAIN={'a' * 63}.{'b' * 63}.{'c' * 63}.{'d' * 55}.org\n"
            "DNS_PROVIDER=bookmyname\n",
        )
        expect(self.run_it("renew")[0]).to_equal(0)

    def test_a_domain_of_254_characters_is_refused(self) -> None:
        domain = ".".join(["a" * 63] * 3 + ["b" * 58, "org"])
        expect(len(domain)).to_equal(254)
        self.world.put(
            "etc/mariner3d-acme/renew.conf",
            f"DOMAIN={domain}\nDNS_PROVIDER=bookmyname\n",
        )
        status, _, stderr = self.run_it("renew")
        expect((status, "DOMAIN must be a name" in stderr)).to_equal((1, True))

    def test_it_waits_for_the_one_under_way(self) -> None:
        held = os.open(self.world.root / "etc" / "mariner3d-acme", os.O_RDONLY)
        try:
            fcntl.flock(held, fcntl.LOCK_EX)
            for command in ("run", "renew", "deploy"):
                status, stdout, stderr = self.run_it(command)
                expect(status).to_equal(1)
                expect("already being asked for" in stdout).to_equal(True)
                expect("again later" in stderr).to_equal(True)
            expect(self.world.lego_runs()).to_equal([])
        finally:
            os.close(held)
        expect(self.run_it("renew")[0]).to_equal(0)

    def test_a_bad_provider_is_refused(self) -> None:
        for provider in ("", "BookMyName", "book-my-name", "a b", "x;y", "a/b"):
            self.world.put(
                "etc/mariner3d-acme/renew.conf",
                f"DOMAIN={DOMAIN}\nDNS_PROVIDER={provider}\n",
            )
            status, _, stderr = self.run_it("renew")
            expect((provider, status)).to_equal((provider, 1))
            expect((provider, "DNS_PROVIDER must be" in stderr)).to_equal(
                (provider, True)
            )
        expect(self.world.lego_runs()).to_equal([])

    def test_a_bad_email_is_refused_and_never_shown(self) -> None:
        for email in ("--server=x@y.org", "-x", "a b@example.org", "a\tb"):
            self.world.put(
                "etc/mariner3d-acme/renew.conf", CONF_NO_EMAIL + f"EMAIL={email}\n"
            )
            status, stdout, stderr = self.run_it("renew")
            expect((email, status, stdout)).to_equal((email, 1, ""))
            expect((email, "EMAIL must not" in stderr)).to_equal((email, True))
            expect(email in stderr).to_equal(False)
        expect(self.world.lego_runs()).to_equal([])


class CredentialsTest(_AcmeTest):
    def cred(self, name: str) -> pathlib.Path:
        return self.world.root / CRED_DIR / name

    def test_lego_is_told_where_the_two_files_are_and_nothing_else(self) -> None:
        status, _, stderr = self.run_it("renew")
        expect((status, stderr)).to_equal((0, ""))
        env = [call for call in self.world.shown() if call.startswith("lego-env")]
        expect(sorted(env)).to_equal(
            [
                "lego-env BOOKMYNAME_PASSWORD_FILE=file-in-root",
                "lego-env BOOKMYNAME_POLLING_INTERVAL=15",
                "lego-env BOOKMYNAME_PROPAGATION_TIMEOUT=600",
                "lego-env BOOKMYNAME_USERNAME_FILE=file-in-root",
            ]
        )

    def test_the_secret_is_in_no_call_no_output_and_no_file_but_its_own(self) -> None:
        self.world.set_lego(line="all went well\n")
        for arguments in (("run",), ("renew",), ("run", "--staging")):
            status, stdout, stderr = self.run_it(*arguments)
            expect((arguments, status)).to_equal((arguments, 0))
            for where, text in (("stdout", stdout), ("stderr", stderr)):
                expect((arguments, where, SECRET in text)).to_equal(
                    (arguments, where, False)
                )
        self.world.set_lego(line="the login failed\n", status=1)
        status, stdout, stderr = self.run_it("run")
        expect(status).to_equal(1)
        expect(SECRET in stdout + stderr).to_equal(False)
        own = self.cred("BOOKMYNAME_PASSWORD")
        expect(own.read_text()).to_equal(f"{SECRET}\n")
        files = [
            path
            for path in self.world.base.rglob("*")
            if path.is_file() and not path.is_symlink() and path != own
        ]
        expect(len(files) > 5).to_equal(True)
        for path in files:
            expect((str(path), SECRET.encode() in path.read_bytes())).to_equal(
                (str(path), False)
            )
        expect(SECRET in "\n".join(self.world.calls())).to_equal(False)
        expect((self.world.root / "var/lib/mariner3d-acme/last.log").exists()).to_equal(
            True
        )

    def test_the_value_is_never_given_to_lego_as_a_variable(self) -> None:
        self.run_it("renew")
        expect(
            [c for c in self.world.shown() if c.startswith("lego-env-unexpected")]
        ).to_equal([])
        expect(
            f"={SECRET}" in (self.world.control / "lego-env.txt").read_text()
        ).to_equal(False)

    def test_a_marker_beside_the_folder_of_the_credentials_changes_nothing(
        self,
    ) -> None:
        self.world.put("etc/mariner3d-acme/credentials.verified", "")
        status, _, stderr = self.run_it("renew")
        expect((status, stderr)).to_equal((0, ""))
        expect(len(self.world.lego_runs())).to_equal(1)
        # It is not a file of the folder: an empty folder is still refused.
        self.cred("BOOKMYNAME_USERNAME").unlink()
        self.cred("BOOKMYNAME_PASSWORD").unlink()
        status, stdout, stderr = self.run_it("renew")
        expect((status, stdout)).to_equal((1, ""))
        expect(stderr).to_equal("No credentials in /etc/mariner3d-acme/credentials\n")

    def test_an_empty_folder_is_refused(self) -> None:
        self.cred("BOOKMYNAME_USERNAME").unlink()
        self.cred("BOOKMYNAME_PASSWORD").unlink()
        status, stdout, stderr = self.run_it("renew")
        expect((status, stdout)).to_equal((1, ""))
        expect(stderr).to_equal("No credentials in /etc/mariner3d-acme/credentials\n")
        expect(self.world.lego_runs()).to_equal([])

    def test_a_missing_folder_is_refused(self) -> None:
        shutil.rmtree(self.world.root / CRED_DIR)
        status, _, stderr = self.run_it("renew")
        expect((status, "No credentials in" in stderr)).to_equal((1, True))

    def test_a_file_with_another_name_is_refused(self) -> None:
        for name in ("bookmyname_password", "1PASSWORD", "PASS-WORD", ".HIDDEN", "A B"):
            self.world.put(f"{CRED_DIR}/{name}", "x\n")
            status, stdout, stderr = self.run_it("renew")
            expect((name, status, stdout)).to_equal((name, 1, ""))
            expect(stderr).to_equal(f"credentials: unexpected file {name}\n")
            self.cred(name).unlink()
        (self.cred("SUBFOLDER")).mkdir()
        expect(self.run_it("renew")[2]).to_equal(
            "credentials: unexpected file SUBFOLDER\n"
        )
        self.cred("SUBFOLDER").rmdir()
        self.cred("LINKED").symlink_to(self.cred("BOOKMYNAME_USERNAME"))
        expect(self.run_it("renew")[2]).to_equal(
            "credentials: unexpected file LINKED\n"
        )
        expect(self.world.lego_runs()).to_equal([])

    def test_a_file_that_others_can_read_is_refused_with_the_chmod_to_run(self) -> None:
        # Each file is looked at, the last in the order of the glob too.
        for name in ("BOOKMYNAME_PASSWORD", "BOOKMYNAME_USERNAME"):
            for mode in (0o644, 0o640, 0o660, 0o400, 0o700):
                self.cred(name).chmod(mode)
                status, stdout, stderr = self.run_it("renew")
                expect((name, mode, status, stdout)).to_equal((name, mode, 1, ""))
                expect(stderr).to_equal(
                    f"The file {name} must be open to root alone: sudo chmod"
                    f" 600 /etc/mariner3d-acme/credentials/{name}\n"
                )
            self.cred(name).chmod(0o600)
        expect(self.world.lego_runs()).to_equal([])

    def test_a_folder_that_others_can_enter_is_refused_with_the_chmod_to_run(
        self,
    ) -> None:
        for mode in (0o755, 0o750, 0o500):
            (self.world.root / CRED_DIR).chmod(mode)
            status, stdout, stderr = self.run_it("renew")
            expect((mode, status, stdout)).to_equal((mode, 1, ""))
            expect("sudo chmod 700 /etc/mariner3d-acme/credentials" in stderr).to_equal(
                True
            )
        (self.world.root / CRED_DIR).chmod(0o700)
        expect(self.world.lego_runs()).to_equal([])

    def test_the_timing_variables_name_the_provider_in_capitals(self) -> None:
        self.world.put(
            "etc/mariner3d-acme/renew.conf", f"DOMAIN={DOMAIN}\nDNS_PROVIDER=ovh\n"
        )
        self.cred("BOOKMYNAME_USERNAME").rename(self.cred("OVH_APPLICATION_KEY"))
        self.cred("BOOKMYNAME_PASSWORD").rename(self.cred("OVH_APPLICATION_SECRET"))
        status, _, stderr = self.run_it("renew")
        expect((status, stderr)).to_equal((0, ""))
        env = sorted(c for c in self.world.shown() if c.startswith("lego-env"))
        expect(env).to_equal(
            [
                "lego-env OVH_APPLICATION_KEY_FILE=file-in-root",
                "lego-env OVH_APPLICATION_SECRET_FILE=file-in-root",
                "lego-env OVH_POLLING_INTERVAL=15",
                "lego-env OVH_PROPAGATION_TIMEOUT=600",
            ]
        )


class LegoGateTest(_AcmeTest):
    def test_a_new_enough_lego_is_accepted(self) -> None:
        for version in (
            "lego version 4.25.2 linux/arm64\n",
            "lego version v4.25.2\n",
            "lego version 4.35.2 linux/arm64\n",
            "lego version 5.0.0 linux/arm64\n",
            "lego version 4.26.0-dev linux/arm64\n",
            "lego version 4.25.3+git linux/arm64\n",
            "lego version 4.100.0\n",
            "lego version 10.0.0\n",
        ):
            self.world.set_lego(version=version)
            self.world.forget_calls()
            status, _, stderr = self.run_it("renew")
            expect((version, status, stderr)).to_equal((version, 0, ""))
            expect((version, len(self.world.lego_runs()))).to_equal((version, 1))

    def test_an_old_or_unreadable_lego_is_refused_and_never_run(self) -> None:
        for version in (
            "lego version 4.9.1 linux/arm64\n",
            "lego version 4.25.1 linux/arm64\n",
            "lego version 3.99.99\n",
            "lego version 4.24.9\n",
            "garbage\n",
            "ok\n",
            "",
            "lego 4.35.2\n",
        ):
            self.world.set_lego(version=version)
            self.world.forget_calls()
            status, stdout, stderr = self.run_it("renew")
            expect((version, status, stdout)).to_equal((version, 1, ""))
            expect(
                stderr.startswith("lego 4.25.2 or later is needed (found: ")
            ).to_equal(True)
            expect((version, self.world.lego_runs())).to_equal((version, []))
        status, _, stderr = self.run_it("run")
        expect(status).to_equal(1)
        expect(self.world.changes()).to_equal([])

    def test_a_lego_that_says_no_version_is_judged_by_its_package(self) -> None:
        dev = "lego version dev linux/arm64\n"
        for package, status, accepted in (
            ("4.35.2-3~bpo13+1", 0, True),
            ("4.25.2-1", 0, True),
            ("4.9.1-4", 0, False),
            ("4.25.1-1", 0, False),
            ("", 1, False),
            ("garbage", 0, False),
        ):
            self.world.set_lego(version=dev)
            self.world.set_dpkg(package, status)
            self.world.forget_calls()
            status_, _, stderr = self.run_it("renew")
            expect((package, status_ == 0)).to_equal((package, accepted))
            expect(
                self.world.shown().count("dpkg-query -W -f=${Version} lego")
            ).to_equal(1)
            if not accepted:
                expect(
                    (package, "(found: lego version dev linux/arm64)" in stderr)
                ).to_equal((package, True))
                expect(self.world.lego_runs()).to_equal([])

    def test_without_dpkg_a_lego_with_no_version_is_refused(self) -> None:
        self.world.set_lego(version="lego version dev linux/arm64\n")
        status, _, stderr = self.run_it("renew")
        expect(status).to_equal(1)
        expect(stderr.startswith("lego 4.25.2 or later is needed (found: ")).to_equal(
            True
        )

    def test_a_lego_that_says_a_version_is_never_asked_about_its_package(self) -> None:
        self.world.set_dpkg("4.35.2-3~bpo13+1")
        for version in (VERSION, "lego version 4.9.1 linux/arm64\n"):
            self.world.set_lego(version=version)
            self.world.forget_calls()
            self.run_it("renew")
            expect([c for c in self.world.calls() if c.startswith("dpkg")]).to_equal([])

    def test_a_missing_lego_is_refused(self) -> None:
        self.world.no_lego()
        for arguments in (("renew",), ("run",), ("run", "--staging")):
            status, stdout, stderr = self.run_it(*arguments)
            expect((arguments, status, stdout, stderr)).to_equal(
                (arguments, 1, "", "lego is not installed\n")
            )
        expect(self.world.calls()).to_equal([])

    def test_a_lego_that_lacks_an_option_is_refused_naming_it(self) -> None:
        for flag in (
            "--path",
            "--server",
            "--accept-tos",
            "--email",
            "--dns ",
            "--domains",
            "--key-type",
        ):
            self.world.set_lego(help=HELP.replace(flag, "--xyz"))
            self.world.forget_calls()
            status, stdout, stderr = self.run_it("renew")
            expect((flag, status, stdout)).to_equal((flag, 1, ""))
            expect((flag, stderr)).to_equal(
                (flag, f"The lego installed lacks {flag.strip()}\n")
            )
            expect(self.world.lego_runs()).to_equal([])

    def test_dns_is_not_found_in_the_name_of_another_option(self) -> None:
        self.world.set_lego(help=HELP.replace("--dns value", "--dns-x value"))
        status, _, stderr = self.run_it("renew")
        expect((status, stderr)).to_equal((1, "The lego installed lacks --dns\n"))

    def test_a_lego_whose_renew_has_no_days_is_refused(self) -> None:
        self.world.set_lego(renew_help="OPTIONS:\n   --force   Renew anyway\n")
        status, _, stderr = self.run_it("renew")
        expect((status, stderr)).to_equal((1, "The lego installed lacks --days\n"))
        expect(self.world.lego_runs()).to_equal([])

    def test_the_ari_option_is_added_only_where_it_has_to_be(self) -> None:
        base = f"lego --path {STORE} {OPTIONS} --key-type ec256 renew --days 30"
        for renew_help, expected in (
            (RENEW_HELP + ARI_DISABLE, base),
            (RENEW_HELP + ARI_ENABLE, f"{base} --ari-enable"),
            (RENEW_HELP, base),
            (RENEW_HELP + ARI_DISABLE + ARI_ENABLE, base),
        ):
            self.world.set_lego(renew_help=renew_help)
            self.world.forget_calls()
            expect(self.run_it("renew")[0]).to_equal(0)
            expect(self.world.lego_runs()).to_equal([expected])


class CommandLinesTest(_AcmeTest):
    def test_the_production_run_and_the_renewal_have_these_arguments(self) -> None:
        for conf, options in ((CONF, OPTIONS), (CONF_NO_EMAIL, OPTIONS_NO_EMAIL)):
            self.world.put("etc/mariner3d-acme/renew.conf", conf)
            self.world.forget_calls()
            self.run_it("run")
            self.run_it("renew")
            expect(self.world.lego_runs()).to_equal(
                [
                    f"lego --path {STORE} {options} --key-type ec256 run",
                    f"lego --path {STORE} {options} --key-type ec256 renew --days 30",
                ]
            )

    def test_the_staging_run_has_the_test_service_and_a_folder_of_its_own(self) -> None:
        for conf, options in ((CONF, OPTIONS), (CONF_NO_EMAIL, OPTIONS_NO_EMAIL)):
            self.world.put("etc/mariner3d-acme/renew.conf", conf)
            self.world.forget_calls()
            self.run_it("run", "--staging")
            expect(self.world.lego_runs()).to_equal(
                [
                    f"lego --path {STORE}/staging --server {STAGING_URL} {options}"
                    " --key-type ec256 run"
                ]
            )

    def test_the_email_is_in_the_arguments_of_lego_and_nowhere_else(self) -> None:
        self.world.set_lego(line="done\n", status=1)
        for arguments in (("run",), ("renew",), ("run", "--staging")):
            status, stdout, stderr = self.run_it(*arguments)
            expect((arguments, status)).to_equal((arguments, 1))
            expect((arguments, EMAIL in stdout + stderr)).to_equal((arguments, False))
        self.world.set_lego(line="done\n")
        for arguments in (("run",), ("renew",), ("run", "--staging"), ("deploy",)):
            status, stdout, stderr = self.run_it(*arguments)
            expect((arguments, EMAIL in stdout + stderr)).to_equal((arguments, False))
        for path in self.world.root.rglob("*"):
            if path.is_file() and path.name != "renew.conf":
                expect((str(path), EMAIL in path.read_text())).to_equal(
                    (str(path), False)
                )
        others = [c for c in self.world.shown() if EMAIL in c]
        expect(all(c.startswith("lego --path") for c in others)).to_equal(True)
        expect(len(others) > 0).to_equal(True)


class StagingTest(_AcmeTest):
    def folder(self) -> pathlib.Path:
        return self.world.root / "var/lib/mariner3d-acme/staging"

    def test_it_starts_from_nothing_and_leaves_nothing(self) -> None:
        self.world.put("var/lib/mariner3d-acme/staging/old-account", "old\n")
        status, stdout, stderr = self.run_it("run", "--staging")
        expect((status, stderr)).to_equal((0, ""))
        expect("test service worked" in stdout).to_equal(True)
        expect(
            [c for c in self.world.shown() if c.startswith("lego-path-existed")]
        ).to_equal(["lego-path-existed no"])
        expect(self.folder().exists()).to_equal(False)
        expect(self.world.shown().count(f"rm -rf {STORE}/staging")).to_equal(2)

    def test_it_leaves_nothing_when_lego_fails_and_ends_with_failure(self) -> None:
        self.world.set_lego(line="boom\n", status=7)
        self.world.put("var/lib/mariner3d-acme/staging/old", "old\n")
        status, stdout, stderr = self.run_it("run", "--staging")
        expect(status).to_equal(1)
        expect("test service worked" in stdout).to_equal(False)
        expect(stderr.endswith("The lines above say why.\n")).to_equal(True)
        expect(self.folder().exists()).to_equal(False)
        expect(self.world.shown().count(f"rm -rf {STORE}/staging")).to_equal(2)

    def test_it_never_puts_a_certificate_in_place(self) -> None:
        for status_of_lego in (0, 1):
            self.world.set_lego(status=status_of_lego)
            self.run_it("run", "--staging")
            expect(self.world.changes()).to_equal([])
        expect(
            sorted(p.name for p in (self.world.root / "etc/mariner/tls").iterdir())
        ).to_equal([])
        expect(
            (self.world.root / "var/lib/mariner3d-acme/certificates").exists()
        ).to_equal(False)


class RunAndRenewTest(_AcmeTest):
    def test_a_production_run_that_works_puts_the_certificate_in_place(self) -> None:
        status, stdout, stderr = self.run_it("run")
        expect((status, stderr)).to_equal((0, ""))
        expect(stdout.splitlines()[-1]).to_equal(
            f"The certificate for {DOMAIN} is in place."
        )
        tls = self.world.root / "etc/mariner/tls"
        expect((tls / "fullchain.pem").read_text()).to_equal(CERT)
        expect((tls / "privkey.pem").read_text()).to_equal(KEY)

    def test_a_renewal_that_changes_nothing_does_nothing_more(self) -> None:
        tls = self.world.root / "etc/mariner/tls"
        (tls / "fullchain.pem").write_text(CERT)
        (tls / "privkey.pem").write_text(KEY)
        status, stdout, stderr = self.run_it("renew")
        expect((status, stderr)).to_equal((0, ""))
        expect(stdout).to_equal("The certificate in place is the current one.\n")
        expect(self.world.changes()).to_equal([])

    def test_a_failed_run_or_renewal_puts_nothing_in_place(self) -> None:
        self.world.set_lego(line="boom\n", status=3)
        for arguments in (("run",), ("renew",)):
            status, stdout, _ = self.run_it(*arguments)
            expect((arguments, status, stdout)).to_equal((arguments, 1, "boom\n"))
        expect(self.world.changes()).to_equal([])

    def test_the_output_of_lego_is_shown_and_kept_in_last_log(self) -> None:
        self.world.set_lego(line="a line of lego\n")
        self.world.put("var/lib/mariner3d-acme/last.log", "from yesterday\n", 0o644)
        status, stdout, _ = self.run_it("run")
        expect(status).to_equal(0)
        expect(stdout.startswith("a line of lego\n")).to_equal(True)
        log = self.world.root / "var/lib/mariner3d-acme/last.log"
        expect(log.read_text()).to_equal("a line of lego\n")
        expect(oct(log.stat().st_mode & 0o777)).to_equal("0o600")

    def test_the_log_of_a_first_run_is_made_with_mode_0600(self) -> None:
        self.run_it("renew")
        log = self.world.root / "var/lib/mariner3d-acme/last.log"
        expect(oct(log.stat().st_mode & 0o777)).to_equal("0o600")
        expect(
            oct((self.world.root / "var/lib/mariner3d-acme").stat().st_mode & 0o777)
        ).to_equal("0o700")


class HintsTest(_AcmeTest):
    def test_one_hint_for_each_kind_of_failure(self) -> None:
        for line, hint in HINTS.items():
            self.world.set_lego(line=f"error: {line}\n", status=1)
            for arguments in (("run",), ("renew",), ("run", "--staging")):
                status, stdout, stderr = self.run_it(*arguments)
                expect((line, arguments, status)).to_equal((line, arguments, 1))
                expect((line, stderr)).to_equal((line, hint + "\n"))
                expect((line, stdout)).to_equal((line, f"error: {line}\n"))
            log = self.world.root / "var/lib/mariner3d-acme/last.log"
            expect((line, log.read_text())).to_equal((line, f"error: {line}\n"))
            expect(oct(log.stat().st_mode & 0o777)).to_equal("0o600")

    def test_the_first_kind_that_fits_wins(self) -> None:
        unauthorized = "urn:ietf:params:acme:error:unauthorized"
        said = {
            "rateLimited": HINTS["rateLimited"],
            "CAA": HINTS["CAA"],
            unauthorized: UNAUTHORIZED_HINT,
            "propagation": HINTS["propagation"],
        }
        order = [
            ("rateLimited", "CAA", unauthorized, "propagation", "bookmyname 401"),
            ("CAA", unauthorized, "propagation", "bookmyname 401"),
            (unauthorized, "propagation", "bookmyname 401"),
            ("propagation", "bookmyname 401"),
        ]
        for words in order:
            self.world.set_lego(line=" ".join(words) + "\n", status=1)
            _, _, stderr = self.run_it("run")
            expect((words, stderr)).to_equal((words, said[words[0]] + "\n"))
        self.world.set_lego(
            line="bookmyname: Authentication failed (login)\n", status=1
        )
        expect(self.run_it("run")[2]).to_equal(LOGIN_HINT + "\n")

    def test_a_refused_login_is_told_only_for_a_line_that_names_the_provider(
        self,
    ) -> None:
        for line, hint in (
            # Let's Encrypt's own 403 for a wrong record is not the login.
            (
                "acme: error: 403 :: urn:ietf:params:acme:error:unauthorized ::"
                " Incorrect TXT record for bookmyname",
                UNAUTHORIZED_HINT,
            ),
            # A number inside an address is not a status.
            (
                "https://acme.example/acme/authz/401234567 pending",
                "The lines above say why.",
            ),
            ("unexpected status code: [status code: 401]", "The lines above say why."),
            (
                "otherprovider: unexpected status code: [status code: 401]",
                "The lines above say why.",
            ),
            (
                "bookmyname: unexpected status code: [status code: 401] body: x",
                LOGIN_HINT,
            ),
            ("BOOKMYNAME: Forbidden", LOGIN_HINT),
            ("bookmyname: bad credentials", LOGIN_HINT),
            ("authentication failed", "The lines above say why."),
        ):
            self.world.set_lego(line=line + "\n", status=1)
            _, _, stderr = self.run_it("run")
            expect((line, stderr)).to_equal((line, hint + "\n"))


class DeployTest(_AcmeTest):
    def tls(self, name: str) -> pathlib.Path:
        return self.world.root / "etc/mariner/tls" / name

    def put_pair(self, certificate: str, key: str) -> None:
        self.tls("fullchain.pem").write_text(certificate)
        self.tls("privkey.pem").write_text(key)

    def test_without_a_certificate_in_the_store_it_says_so(self) -> None:
        status, stdout, stderr = self.run_it("deploy")
        expect((status, stdout)).to_equal((1, ""))
        expect(stderr).to_equal(f"No certificate for {DOMAIN} in the store yet\n")
        self.world.in_store()
        (self.world.root / f"var/lib/mariner3d-acme/certificates/{DOMAIN}.key").unlink()
        expect(self.run_it("deploy")[0]).to_equal(1)
        expect(self.world.changes()).to_equal([])

    def test_without_the_folder_of_mariner_it_says_so(self) -> None:
        self.world.in_store()
        shutil.rmtree(self.world.root / "etc/mariner/tls")
        status, stdout, stderr = self.run_it("deploy")
        expect((status, stdout)).to_equal((1, ""))
        expect("/etc/mariner/tls does not exist" in stderr).to_equal(True)
        expect(self.world.changes()).to_equal([])

    def test_a_first_deploy_puts_the_key_then_the_certificate_and_does_not_restart(
        self,
    ) -> None:
        self.world.in_store()
        status, stdout, stderr = self.run_it("deploy")
        expect((status, stderr)).to_equal((0, ""))
        expect(stdout).to_equal(f"The certificate for {DOMAIN} is in place.\n")
        expect(self.world.changes()).to_equal(
            [
                f"install -o root -g mariner -m 0640 {CERTIFICATES}/{DOMAIN}.key"
                f" {TLS}/.privkey.pem.new",
                f"install -o root -g mariner -m 0640 {CERTIFICATES}/{DOMAIN}.crt"
                f" {TLS}/.fullchain.pem.new",
                f"mv -f {TLS}/.privkey.pem.new {TLS}/privkey.pem",
                f"mv -f {TLS}/.fullchain.pem.new {TLS}/fullchain.pem",
            ]
        )
        expect(self.tls("fullchain.pem").read_text()).to_equal(CERT)
        expect(self.tls("privkey.pem").read_text()).to_equal(KEY)
        for name in ("fullchain.pem", "privkey.pem"):
            expect(oct(self.tls(name).stat().st_mode & 0o777)).to_equal("0o640")
        expect(sorted(p.name for p in self.tls("x").parent.iterdir())).to_equal(
            ["fullchain.pem", "privkey.pem"]
        )

    def test_a_pair_that_matched_is_replaced_without_a_restart(self) -> None:
        self.world.in_store()
        self.put_pair("SAME\nold certificate\n", "SAME\nold key\n")
        status, stdout, _ = self.run_it("deploy")
        expect((status, stdout)).to_equal(
            (0, f"The certificate for {DOMAIN} is in place.\n")
        )
        expect(self.tls("fullchain.pem").read_text()).to_equal(CERT)
        expect(self.tls("privkey.pem").read_text()).to_equal(KEY)
        expect(
            [c for c in self.world.changes() if c.startswith(("install", "mv"))]
        ).to_equal(self.world.changes()[:4])
        expect(len(self.world.changes())).to_equal(4)

    def test_a_pair_that_did_not_match_is_replaced_and_mariner_restarted(self) -> None:
        self.world.in_store()
        self.put_pair("ONE\nold certificate\n", "OTHER\nold key\n")
        status, _, _ = self.run_it("deploy")
        expect(status).to_equal(0)
        expect(self.world.changes()[-1]).to_equal(
            "systemctl try-restart mariner3d.service"
        )
        expect(
            self.world.changes().count("systemctl try-restart mariner3d.service")
        ).to_equal(1)
        expect(self.tls("fullchain.pem").read_text()).to_equal(CERT)

    def test_a_half_pair_or_an_empty_one_counts_as_not_matching(self) -> None:
        for certificate, key in (
            ("SAME\nx\n", None),
            (None, "SAME\nx\n"),
            ("\n", "\n"),
        ):
            self.world.in_store()
            for name in ("fullchain.pem", "privkey.pem"):
                self.tls(name).unlink(missing_ok=True)
            if certificate is not None:
                self.tls("fullchain.pem").write_text(certificate)
            if key is not None:
                self.tls("privkey.pem").write_text(key)
            self.world.forget_calls()
            expect(self.run_it("deploy")[0]).to_equal(0)
            expect(self.world.changes()[-1]).to_equal(
                "systemctl try-restart mariner3d.service"
            )

    def test_what_is_already_in_place_is_left_alone(self) -> None:
        self.world.in_store()
        self.put_pair(CERT, KEY)
        status, stdout, stderr = self.run_it("deploy")
        expect((status, stdout, stderr)).to_equal(
            (0, "The certificate in place is the current one.\n", "")
        )
        expect(self.world.changes()).to_equal([])

    def test_a_certificate_that_changed_but_not_its_key_is_still_put_in_place(
        self,
    ) -> None:
        self.world.in_store()
        self.put_pair("SAME\nold\n", KEY)
        self.run_it("deploy")
        expect(self.tls("fullchain.pem").read_text()).to_equal(CERT)

    def test_when_the_restart_fails_it_says_what_to_do_and_still_succeeds(self) -> None:
        self.world.in_store()
        self.put_pair("ONE\nold certificate\n", "OTHER\nold key\n")
        self.world.systemctl_fails()
        status, stdout, stderr = self.run_it("deploy")
        expect((status, stderr)).to_equal((0, ""))
        expect(stdout.splitlines()).to_equal(
            [
                f"The certificate for {DOMAIN} is in place.",
                "Restart Meepearl for it to use the certificate:"
                " sudo systemctl restart mariner3d",
            ]
        )
        expect(self.tls("fullchain.pem").read_text()).to_equal(CERT)


class TheTextOfTheProgramTest(TestCase):
    """These read the text of the program and run nothing of it."""

    def lines(self) -> list[tuple[int, str]]:
        return setup._code_lines(SCRIPT.read_text())

    def test_every_path_it_uses_goes_through_the_test_root(self) -> None:
        # The guard of the set-up script, unchanged. It reads a URL (the `//`)
        # as a path: that one line is let through, whole.
        found = [
            (number, line)
            for number, line in setup._unprefixed_paths(SCRIPT.read_text())
            if line != URL_LINE
        ]
        expect(found).to_equal([])
        expect(sum(1 for _, line in self.lines() if line.strip() == URL_LINE)).to_equal(
            1
        )

    def test_the_guard_still_holds_for_the_set_up_script_too(self) -> None:
        expect(setup._unprefixed_paths(setup.SCRIPT.read_text())).to_equal([])

    def test_the_only_line_it_reads_is_the_one_of_the_settings(self) -> None:
        reads = [
            line.strip() for _, line in self.lines() if re.search(r"\bread\b", line)
        ]
        expect(reads).to_equal(
            ["while IFS='=' read -r key value || [ -n \"$key\" ]; do"]
        )
        expect([line.strip() for _, line in self.lines() if "done <" in line]).to_equal(
            ['done <"$CONF"']
        )

    def test_it_never_reads_a_credential_nor_runs_a_file_nor_a_string(self) -> None:
        for number, line in self.lines():
            for pattern in (
                r"\beval\b",
                r"\$\(\s*<",
                r"(?<![\w-])cat(?![\w-])",
                r"(?:^|[;&|(]\s*)(?:source|\.)\s",
                r"<\s*\"?\$(?:file|\{file|CREDENTIALS)",
                r"\bmapfile\b|\breadarray\b",
            ):
                expect((number, line, re.search(pattern, line))).to_equal(
                    (number, line, None)
                )

    def test_rm_is_only_called_on_the_staging_folder(self) -> None:
        calls = [line.strip() for _, line in self.lines() if re.search(r"\brm\b", line)]
        expect(calls).to_equal(['rm -rf "$STAGING"'])
        expect(
            [line.strip() for _, line in self.lines() if line.startswith("STAGING=")]
        ).to_equal(['STAGING="$STORE/staging"'])

    def test_the_variables_of_the_environment_it_reads_are_two(self) -> None:
        text = "\n".join(line for _, line in self.lines())
        used = set(re.findall(r"\$\{?([A-Z][A-Z0-9_]*)", text))
        given = set(re.findall(r"(?<![\w$])([A-Z][A-Z0-9_]*)\+?=", text))
        outside = {"MARINER3D_ROOT", "SUDO_USER", "BASH_SOURCE"}
        expect(
            sorted(used - given - outside - {"BASH_REMATCH", "PIPESTATUS"})
        ).to_equal([])
        expect(sorted(used & outside)).to_equal(sorted(outside))
        expect(re.findall(r"([A-Z_]+)=\"\$\{\1[:}-]", text)).to_equal([])

    def test_it_takes_the_root_from_the_environment_and_runs_only_when_run(
        self,
    ) -> None:
        text = SCRIPT.read_text()
        expect(setup.ROOT_LINE in text.splitlines()).to_equal(True)
        expect('[ "${BASH_SOURCE[0]}" = "$0" ]' in text).to_equal(True)
        expect(text.count('main "$@"')).to_equal(1)

    def test_commands_are_arrays_and_nothing_is_asked(self) -> None:
        text = "\n".join(line for _, line in self.lines())
        expect(re.search(r"\bcd\b|\bpushd\b|\.\.|(?<!=)~|\$HOME", text)).to_equal(None)
        expect(re.search(r"\bread\b[^\n]*(?:-p|-s)\b", text)).to_equal(None)
        expect(re.search(r"/dev/tty|\[ -t", text)).to_equal(None)

    def test_it_is_good_bash(self) -> None:
        done = subprocess.run(
            [setup._tool("bash"), "-n", str(SCRIPT)],
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect((done.stderr, done.returncode)).to_equal(("", 0))

    def test_shellcheck_finds_nothing_to_say(self) -> None:
        shellcheck = shutil.which("shellcheck")
        expect(shellcheck is not None).to_equal(True)
        done = subprocess.run(
            [str(shellcheck), str(SCRIPT)], capture_output=True, text=True, timeout=60
        )
        expect((done.stdout, done.returncode)).to_equal(("", 0))
