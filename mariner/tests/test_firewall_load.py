"""Tests of `dist/scripts/firewall-load`, the program that puts the kernel in
line with one rule: outside a 5-minute trial, the table `inet mariner3d`
exists if and only if `mariner3d-firewall.service` is enabled, and what it
holds is always made again from Meepearl's settings.

It is never run as it is. Every run goes through `_FirewallWorld.run`, which
is the `_World` of the tests of the set-up script (the folder that stands for
the system, `MARINER3D_ROOT`, and the guard that refuses any other folder)
with a `PATH` that holds only stand-ins: `nft`, `systemctl`, `flock` and `id`.
They write down what they are given in `calls.log` (and `nft` what it is
given on its input, in the folder `control`), and refuse every form that the
program does not use. The program of Meepearl's own Python is a stand-in too,
at the path the package gives it, inside the folder of the test.
"""

import configparser
import pathlib
import re
import shlex
import shutil
import subprocess
from typing import Any, cast
from unittest import TestCase

from pyexpect import expect

from mariner.tests import test_setup_script as setup
from mariner.tests.folders import remove_tree

DIST: pathlib.Path = pathlib.Path(__file__).parent.parent.parent / "dist"
SCRIPT: pathlib.Path = DIST / "scripts" / "firewall-load"
UNIT: pathlib.Path = DIST / "debian" / "mariner3d.mariner3d-firewall.service"
UNDO_UNIT: pathlib.Path = DIST / "debian" / "mariner3d.mariner3d-firewall-undo.service"

# Where the package puts the Python of Meepearl (dh-virtualenv: see
# dist/debian/mariner3d.install and .links), inside the root of the test.
PYTHON = "opt/venvs/mariner3d/bin/python"
MARK = "RULES-MARK-7f3a"
RULES = (
    "table inet mariner3d\n"
    "delete table inet mariner3d\n"
    "table inet mariner3d {\n"
    f"\t# {MARK}\n"
    "\tchain input { tcp dport 5050 accept }\n"
    "}\n"
)
NOT_MADE = "Meepearl's firewall rules could not be made: nothing was loaded.\n"
REFUSED = "nft refused Meepearl's firewall rules: nothing was loaded.\n"
NOT_LOADED = "nft could not load Meepearl's firewall rules.\n"
NO_NFT = "nft is not installed\n"
NOT_DELETED = "nft could not remove the table of Meepearl's firewall.\n"

PYTHON_CALL = "python -I -m mariner.firewall rules"
IS_ENABLED = "systemctl is-enabled --quiet mariner3d-firewall.service"
CHECK = "nft -c -f -"
LOAD = "nft -f -"
LIST = "nft list table inet mariner3d"
DELETE = "nft delete table inet mariner3d"

# Whole lines (stripped) of the program that the guard of the set-up script
# would flag and that are not paths of the system. None is needed.
EXEMPTED: tuple[str, ...] = ()
UNIT_LINES = [
    "[Unit]",
    "Description=Meepearl's firewall: from addresses that are not local,"
    " Meepearl's HTTPS port alone",
    "Documentation=https://github.com/jpreculeau/meepearl",
    "DefaultDependencies=no",
    "After=local-fs.target nftables.service",
    "Before=network-pre.target",
    "Wants=network-pre.target",
    "PartOf=nftables.service",
    "ReloadPropagatedFrom=nftables.service",
    "[Service]",
    "Type=oneshot",
    "RemainAfterExit=yes",
    "ExecStart=/usr/lib/mariner3d/firewall-load try",
    "ExecReload=/usr/lib/mariner3d/firewall-load",
    "ExecStop=/usr/lib/mariner3d/firewall-load off",
    "[Install]",
    "WantedBy=multi-user.target",
]
UNDO_LINES = [
    "[Unit]",
    "Description=Meepearl's firewall: taken away when its trial was not confirmed",
    "Documentation=https://github.com/jpreculeau/meepearl",
    "[Service]",
    "Type=oneshot",
    "ExecStart=/usr/lib/mariner3d/firewall-load",
]


def _real(name: str) -> str:
    return shlex.quote(setup._tool(name))


class _FirewallWorld(setup._World):
    """The world of the set-up script's tests, with the stand-ins that this
    program needs and no other."""

    def __init__(self, user: int = 0) -> None:
        super().__init__({}, user=user)
        for entry in self.bin.iterdir():
            entry.unlink()
        self.control: pathlib.Path = self.base / "control"
        self.control.mkdir()
        (self.root / "run").mkdir()
        self._stub("id", f'[ "$1" = -u ] && echo {user}\nexit 0')
        for name, value in (
            ("enabled-exit", 0),
            ("check-exit", 0),
            ("load-exit", 0),
            ("list-exit", 1),
            ("delete-exit", 0),
            ("python-exit", 0),
        ):
            (self.control / name).write_text(f"{value}\n")
        (self.control / "python-out").write_text(RULES)
        self.stand_in_nft()
        self.stand_in_systemctl()
        self.stand_in_flock()
        self.stand_in_python()

    def _status(self, name: str) -> str:
        return f"$({_real('cat')} {shlex.quote(str(self.control))}/{name})"

    def stand_in_nft(self) -> None:
        c = shlex.quote(str(self.control))
        cat = _real("cat")
        self._stub(
            "nft",
            'case "$*" in\n'
            f"  '-c -f -') {cat} > {c}/stdin-check;"
            f" exit {self._status('check-exit')};;\n"
            f"  '-f -') {cat} > {c}/stdin-load; exit {self._status('load-exit')};;\n"
            "  'list table inet mariner3d')"
            f" exit {self._status('list-exit')};;\n"
            "  'delete table inet mariner3d')"
            f" exit {self._status('delete-exit')};;\n"
            '  *) echo "nft: not the form allowed: $*" >&2; exit 98;;\n'
            "esac",
        )

    def stand_in_systemctl(self) -> None:
        self._stub(
            "systemctl",
            '[ "$*" = "is-enabled --quiet mariner3d-firewall.service" ] ||'
            ' { echo "systemctl: not the form allowed: $*" >&2; exit 98; }\n'
            f"exit {self._status('enabled-exit')}",
        )

    def stand_in_flock(self) -> None:
        self._stub(
            "flock",
            '[ "$*" = 9 ] || { echo "flock: not the form allowed: $*" >&2;'
            " exit 98; }\n"
            '( : >&9 ) 2>/dev/null || { echo "flock: 9 is not open" >&2;'
            " exit 97; }\nexit 0",
        )

    def stand_in_python(self) -> None:
        """The Python of the package, at its own path under the test root:
        it prints the rules it is told to, or fails, and takes one form."""
        path = self.root / PYTHON
        path.parent.mkdir(parents=True)
        c = shlex.quote(str(self.control))
        path.write_text(
            "#!/bin/sh\n"
            f'echo "python $*" >> {shlex.quote(str(self.calls_log))}\n'
            '[ "$*" = "-I -m mariner.firewall rules" ] || { echo "python: not the'
            ' form allowed: $*" >&2; exit 98; }\n'
            f"{_real('cat')} {c}/python-out\n"
            f"exit {self._status('python-exit')}\n"
        )
        path.chmod(0o755)

    def enabled(self, yes: bool) -> None:
        (self.control / "enabled-exit").write_text("0\n" if yes else "1\n")

    def table_there(self, yes: bool = True) -> None:
        (self.control / "list-exit").write_text("0\n" if yes else "1\n")

    def set_exit(self, name: str, status: int) -> None:
        (self.control / f"{name}-exit").write_text(f"{status}\n")

    def rules_are(self, text: str) -> None:
        (self.control / "python-out").write_text(text)

    def no_nft(self) -> None:
        (self.bin / "nft").unlink()

    def stdin_of(self, which: str) -> str | None:
        path = self.control / f"stdin-{which}"
        return path.read_text() if path.exists() else None

    def run(
        self, *arguments: str, extra_env: dict[str, str] | None = None
    ) -> tuple[int, str, str]:
        setup._check_test_root(self.root, self.base)
        done = subprocess.run(
            [setup._tool("bash"), str(SCRIPT), *arguments],
            **cast("dict[str, Any]", self._options(extra_env)),
        )
        return done.returncode, done.stdout, done.stderr

    def seen(self) -> list[str]:
        """The calls, without the question of `id`."""
        return [call for call in self.calls() if not call.startswith("id ")]


class _FirewallTest(TestCase):
    def setUp(self) -> None:
        self.world = _FirewallWorld()
        self.addCleanup(remove_tree, self.world.base, True)

    def run_it(
        self, *arguments: str, extra_env: dict[str, str] | None = None
    ) -> tuple[int, str, str]:
        return self.world.run(*arguments, extra_env=extra_env)


class LoadTest(_FirewallTest):
    def test_follow_loads_when_enabled(self) -> None:
        self.world.enabled(True)
        status, stdout, stderr = self.run_it()
        expect((status, stdout, stderr)).to_equal((0, "", ""))
        expect(self.world.seen()).to_equal(
            ["flock 9", IS_ENABLED, PYTHON_CALL, CHECK, LOAD]
        )
        expect(self.world.stdin_of("check")).to_equal(RULES)
        expect(self.world.stdin_of("load")).to_equal(RULES)

    def test_try_loads_regardless(self) -> None:
        for enabled in (True, False):
            self.world.enabled(enabled)
            self.world.forget_calls()
            status, stdout, stderr = self.run_it("try")
            expect((enabled, status, stdout, stderr)).to_equal((enabled, 0, "", ""))
            expect(self.world.seen()).to_equal(["flock 9", PYTHON_CALL, CHECK, LOAD])
            expect(self.world.stdin_of("load")).to_equal(RULES)

    def test_nothing_loaded_when_rules_fail(self) -> None:
        # Where the settings cannot be read the program says so and prints
        # nothing; and where it prints nothing without saying anything.
        for status_of_python, text in ((1, ""), (0, ""), (1, RULES), (0, "\n")):
            world = _FirewallWorld()
            self.addCleanup(remove_tree, world.base, True)
            world.set_exit("python", status_of_python)
            world.rules_are(text)
            world.table_there()
            status, stdout, stderr = world.run("try")
            case = (status_of_python, text)
            expect((case, status, stdout, stderr)).to_equal((case, 1, "", NOT_MADE))
            # The table that may be there is left as it is: not deleted.
            expect((case, world.seen())).to_equal((case, ["flock 9", PYTHON_CALL]))
            expect(world.stdin_of("load")).to_equal(None)

    def test_nothing_loaded_when_the_check_refuses(self) -> None:
        self.world.set_exit("check", 1)
        self.world.table_there()
        status, stdout, stderr = self.run_it("try")
        expect((status, stdout, stderr)).to_equal((1, "", REFUSED))
        expect(self.world.seen()).to_equal(["flock 9", PYTHON_CALL, CHECK])
        expect(self.world.stdin_of("load")).to_equal(None)

    def test_a_failed_load_exits_1(self) -> None:
        self.world.set_exit("load", 1)
        status, stdout, stderr = self.run_it("try")
        expect((status, stdout, stderr)).to_equal((1, "", NOT_LOADED))
        expect(self.world.seen()).to_equal(["flock 9", PYTHON_CALL, CHECK, LOAD])

    def test_the_rules_never_appear_in_an_argument(self) -> None:
        self.world.enabled(True)
        self.run_it()
        self.run_it("try")
        calls = "\n".join(self.world.calls())
        expect(MARK in calls).to_equal(False)
        expect("mariner3d {" in calls).to_equal(False)
        expect(self.world.stdin_of("load")).to_equal(RULES)
        # And in no file: the only thing the program made is the lock.
        expect(sorted(self.world.snapshot())).to_equal(
            [
                "opt",
                "opt/venvs",
                "opt/venvs/mariner3d",
                "opt/venvs/mariner3d/bin",
                PYTHON,
                "run",
                "run/mariner3d-firewall.lock",
            ]
        )

    def test_without_nft_a_load_exits_1(self) -> None:
        self.world.no_nft()
        self.world.enabled(True)
        for arguments in ((), ("try",)):
            self.world.forget_calls()
            status, stdout, stderr = self.run_it(*arguments)
            expect((arguments, status, stdout, stderr)).to_equal(
                (arguments, 1, "", NO_NFT)
            )
            expect(PYTHON_CALL in self.world.seen()).to_equal(False)


class RemoveTest(_FirewallTest):
    def test_follow_deletes_when_not_enabled(self) -> None:
        self.world.enabled(False)
        self.world.table_there()
        status, stdout, stderr = self.run_it()
        expect((status, stdout, stderr)).to_equal((0, "", ""))
        expect(self.world.seen()).to_equal(["flock 9", IS_ENABLED, LIST, DELETE])

    def test_follow_does_nothing_when_not_enabled_and_no_table(self) -> None:
        self.world.enabled(False)
        self.world.table_there(False)
        status, stdout, stderr = self.run_it()
        expect((status, stdout, stderr)).to_equal((0, "", ""))
        expect(self.world.seen()).to_equal(["flock 9", IS_ENABLED, LIST])

    def test_follow_takes_the_table_away_when_the_service_cannot_be_asked(
        self,
    ) -> None:
        # systemctl says 3 (inactive, disabled...) or 4 (no such unit): only
        # "enabled" keeps the table.
        for answer in (3, 4):
            self.world.set_exit("enabled", answer)
            self.world.table_there()
            self.world.forget_calls()
            status, stdout, stderr = self.run_it()
            expect((answer, status, stdout, stderr)).to_equal((answer, 0, "", ""))
            expect((answer, self.world.seen())).to_equal(
                (answer, ["flock 9", IS_ENABLED, LIST, DELETE])
            )

    def test_off_deletes(self) -> None:
        self.world.enabled(True)
        self.world.table_there()
        status, stdout, stderr = self.run_it("off")
        expect((status, stdout, stderr)).to_equal((0, "", ""))
        expect(self.world.seen()).to_equal(["flock 9", LIST, DELETE])

    def test_off_without_a_table_is_fine(self) -> None:
        self.world.table_there(False)
        status, stdout, stderr = self.run_it("off")
        expect((status, stdout, stderr)).to_equal((0, "", ""))
        expect(self.world.seen()).to_equal(["flock 9", LIST])

    def test_a_table_that_cannot_be_deleted_is_an_error(self) -> None:
        self.world.table_there()
        self.world.set_exit("delete", 1)
        status, stdout, stderr = self.run_it("off")
        expect((status, stdout, stderr)).to_equal((1, "", NOT_DELETED))

    def test_without_nft_a_removal_has_nothing_to_do(self) -> None:
        self.world.no_nft()
        self.world.enabled(False)
        for arguments in (("off",), ()):
            self.world.forget_calls()
            status, stdout, stderr = self.run_it(*arguments)
            expect((arguments, status, stdout, stderr)).to_equal((arguments, 0, "", ""))
            expect(PYTHON_CALL in self.world.seen()).to_equal(False)


class LockAndRefusalsTest(_FirewallTest):
    def test_lock_taken_before_anything_else(self) -> None:
        # The question of `id` (is it root) comes first and changes nothing;
        # then the lock, then everything else, in every mode.
        for arguments in ((), ("try",), ("off",)):
            self.world.enabled(True)
            self.world.table_there()
            self.world.forget_calls()
            self.run_it(*arguments)
            calls = self.world.calls()
            expect((arguments, calls[0])).to_equal((arguments, "id -u"))
            expect((arguments, calls[1])).to_equal((arguments, "flock 9"))
            expect(calls.count("flock 9")).to_equal(1)
        lock = self.world.root / "run" / "mariner3d-firewall.lock"
        expect(lock.is_file()).to_equal(True)
        expect(lock.read_text()).to_equal("")

    def test_not_root_is_refused(self) -> None:
        world = _FirewallWorld(user=1000)
        self.addCleanup(remove_tree, world.base, True)
        for arguments in ((), ("try",), ("off",)):
            status, stdout, stderr = world.run(*arguments)
            expect((arguments, status, stdout)).to_equal((arguments, 1, ""))
            expect(stderr.startswith("this script must be run as root")).to_equal(True)
        expect(world.calls()).to_equal(["id -u"] * 3)
        expect(world.snapshot().get("run/mariner3d-firewall.lock")).to_equal(None)

    def test_a_test_root_under_sudo_is_refused(self) -> None:
        status, stdout, stderr = self.run_it("off", extra_env={"SUDO_USER": "pi"})
        expect((status, stdout, stderr)).to_equal(
            (1, "", "MARINER3D_ROOT is for tests only\n")
        )
        expect(self.world.calls()).to_equal([])

    def test_another_argument_is_usage(self) -> None:
        for arguments in (
            ("follow",),
            ("on",),
            ("--help",),
            ("-h",),
            ("try", "x"),
            ("off", "off"),
            ("",),
            ("TRY",),
        ):
            status, stdout, stderr = self.run_it(*arguments)
            expect((arguments, status, stdout)).to_equal((arguments, 2, ""))
            expect(stderr.startswith("Usage: firewall-load")).to_equal(True)
        expect(self.world.calls()).to_equal([])
        expect("run/mariner3d-firewall.lock" in sorted(self.world.snapshot())).to_equal(
            False
        )


class StandInsTest(TestCase):
    """The stand-ins alone: each refuses every form it is not for."""

    def setUp(self) -> None:
        self.world = _FirewallWorld()
        self.addCleanup(remove_tree, self.world.base, True)

    def stand_in(
        self, name: str, *arguments: str, text: str = ""
    ) -> subprocess.CompletedProcess[str]:
        path = self.world.root / PYTHON if name == "python" else self.world.bin / name
        return subprocess.run(
            [str(path), *arguments],
            env={"PATH": str(self.world.bin), "MARINER3D_ROOT": str(self.world.root)},
            cwd=str(self.world.base),
            input=text,
            capture_output=True,
            text=True,
            timeout=20,
        )

    def test_nft_knows_four_forms_and_keeps_what_it_is_given(self) -> None:
        done = self.stand_in("nft", "-c", "-f", "-", text="A\n")
        expect((done.returncode, self.world.stdin_of("check"))).to_equal((0, "A\n"))
        self.world.set_exit("load", 3)
        done = self.stand_in("nft", "-f", "-", text="B\n")
        expect((done.returncode, self.world.stdin_of("load"))).to_equal((3, "B\n"))
        expect(
            self.stand_in("nft", "list", "table", "inet", "mariner3d").returncode
        ).to_equal(1)
        self.world.table_there()
        expect(
            self.stand_in("nft", "list", "table", "inet", "mariner3d").returncode
        ).to_equal(0)
        self.world.set_exit("delete", 4)
        expect(
            self.stand_in("nft", "delete", "table", "inet", "mariner3d").returncode
        ).to_equal(4)

    def test_nft_refuses_every_other_form(self) -> None:
        for arguments in (
            (),
            ("list", "ruleset"),
            ("flush", "ruleset"),
            ("list", "tables"),
            ("list", "table", "inet", "filter"),
            ("delete", "table", "inet", "filter"),
            ("delete", "table", "ip", "mariner3d"),
            ("delete", "table", "inet", "mariner3d", "x"),
            ("-f", "/etc/nftables.conf"),
            ("-c", "-f", "/etc/nftables.conf"),
            ("-f", "-", "x"),
            ("-c", "-f", "-", "x"),
            ("add", "table", "inet", "mariner3d"),
            ("-e", "-f", "-"),
        ):
            done = self.stand_in("nft", *arguments, text="x")
            expect((arguments, done.returncode)).to_equal((arguments, 98))
        expect(self.world.stdin_of("load")).to_equal(None)
        expect(self.world.stdin_of("check")).to_equal(None)

    def test_systemctl_knows_one_form(self) -> None:
        form = ("is-enabled", "--quiet", "mariner3d-firewall.service")
        expect(self.stand_in("systemctl", *form).returncode).to_equal(0)
        self.world.enabled(False)
        expect(self.stand_in("systemctl", *form).returncode).to_equal(1)
        for arguments in (
            (),
            ("is-enabled", "mariner3d-firewall.service"),
            ("is-enabled", "--quiet", "mariner3d.service"),
            ("is-enabled", "--quiet", "nftables.service"),
            ("enable", "mariner3d-firewall.service"),
            ("disable", "--now", "mariner3d-firewall.service"),
            ("start", "mariner3d-firewall.service"),
            ("daemon-reload",),
            (*form, "x"),
        ):
            done = self.stand_in("systemctl", *arguments)
            expect((arguments, done.returncode)).to_equal((arguments, 98))

    def test_flock_knows_one_form_and_wants_the_descriptor_open(self) -> None:
        lock = self.world.root / "run" / "x.lock"
        for arguments in (
            (),
            ("8",),
            ("-n", "9"),
            ("-x", "9"),
            ("9", "ls"),
            (str(lock),),
            ("-c", "ls", "9"),
        ):
            done = self.stand_in("flock", *arguments)
            expect((arguments, done.returncode)).to_equal((arguments, 98))
        expect(self.stand_in("flock", "9").returncode).to_equal(97)
        done = subprocess.run(
            [setup._tool("sh"), "-c", f"exec 9>{shlex.quote(str(lock))}; flock 9"],
            env={"PATH": str(self.world.bin)},
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect((done.returncode, done.stderr)).to_equal((0, ""))

    def test_python_prints_what_it_is_told_and_knows_one_form(self) -> None:
        form = ("-I", "-m", "mariner.firewall", "rules")
        done = self.stand_in("python", *form)
        expect((done.returncode, done.stdout)).to_equal((0, RULES))
        self.world.set_exit("python", 1)
        self.world.rules_are("")
        done = self.stand_in("python", *form)
        expect((done.returncode, done.stdout)).to_equal((1, ""))
        for arguments in (
            (),
            ("-m", "mariner.firewall", "rules"),
            ("-I", "-m", "mariner.firewall", "local", "10.0.0.1"),
            ("-I", "-m", "mariner.firewall"),
            ("-I", "-c", "print(1)"),
            ("-I", "-m", "http.server"),
            (*form, "x"),
        ):
            done = self.stand_in("python", *arguments)
            expect((arguments, done.returncode)).to_equal((arguments, 98))

    def test_the_world_has_only_the_stand_ins_it_needs(self) -> None:
        expect(sorted(p.name for p in self.world.bin.iterdir())).to_equal(
            ["flock", "id", "nft", "systemctl"]
        )
        for path in self.world.bin.iterdir():
            expect((path.name, path.is_symlink())).to_equal((path.name, False))


class TheTextOfTheProgramTest(TestCase):
    """These read the text of the program and run nothing of it."""

    def lines(self) -> list[tuple[int, str]]:
        return setup._code_lines(SCRIPT.read_text())

    def test_every_path_it_uses_goes_through_the_test_root(self) -> None:
        found = [
            (number, line)
            for number, line in setup._unprefixed_paths(SCRIPT.read_text())
            if line.strip() not in EXEMPTED
        ]
        expect(found).to_equal([])

    def test_it_takes_the_root_from_the_environment_and_runs_only_when_run(
        self,
    ) -> None:
        text = SCRIPT.read_text()
        expect(setup.ROOT_LINE in text.splitlines()).to_equal(True)
        expect("set -euo pipefail" in text.splitlines()).to_equal(True)
        expect('[ "${BASH_SOURCE[0]}" = "$0" ]' in text).to_equal(True)
        expect(text.count('main "$@"')).to_equal(1)
        expect(text.startswith("#!/bin/bash\n")).to_equal(True)

    def test_it_is_executable_in_git(self) -> None:
        done = subprocess.run(
            ["git", "ls-files", "--stage", str(SCRIPT)],
            capture_output=True,
            text=True,
            cwd=str(SCRIPT.parent),
            timeout=20,
        )
        mode = done.stdout.split()[:1]
        # Not yet added while it is being written: then the file's mode.
        expect(bool(SCRIPT.stat().st_mode & 0o111)).to_equal(True)
        expect(mode in ([], ["100755"])).to_equal(True)

    def test_only_one_table_is_ever_named_and_only_by_four_commands(self) -> None:
        text = "\n".join(line for _, line in self.lines())
        expect(sorted(set(re.findall(r"\binet\s+(\w+)", text)))).to_equal(["mariner3d"])
        expect(re.findall(r"\bnft\s+(?:list|delete)\s+table\s+(\w+)", text)).to_equal(
            ["inet"] * 2
        )
        commands = sorted(
            line.strip() for _, line in self.lines() if re.search(r"\bnft\b", line)
        )
        expect(len(commands) >= 4).to_equal(True)
        expect(
            re.search(r"\b(?:flush|ruleset|iptables|ufw|ip6tables)\b", text)
        ).to_equal(None)

    def test_the_rules_go_only_through_a_pipe(self) -> None:
        uses = [
            line.strip() for _, line in self.lines() if re.search(r"\$\{?rules", line)
        ]
        expect(uses).to_equal(
            [
                'if [ -z "${rules//[[:space:]]/}" ]; then',
                "if ! printf '%s\\n' \"$rules\" | nft -c -f -; then",
                "if ! printf '%s\\n' \"$rules\" | nft -f -; then",
            ]
        )
        text = "\n".join(line for _, line in self.lines())
        expect(re.search(r"<<<|<<|mktemp|\bcat\b|\btee\b", text)).to_equal(None)

    def test_it_writes_nothing_but_the_lock(self) -> None:
        for number, line in self.lines():
            for redirection in re.findall(r"(?<![\w$])(\d?>>?)\s*([^\s;]+)", line):
                allowed = (
                    ("9>", '"$ROOT/run/mariner3d-firewall.lock"'),
                    (">", "/dev/null"),
                    ("2>", "/dev/null"),
                    (">", "&2"),
                    ("2>", "&1"),
                )
                expect((number, line, redirection in allowed)).to_equal(
                    (number, line, True)
                )

    def test_it_does_not_reach_the_network_nor_other_tools(self) -> None:
        text = "\n".join(line for _, line in self.lines())
        expect(
            re.search(r"\b(curl|wget|ssh|nc|ncat|eval|source|rm|mv|cp|sed)\b", text)
        ).to_equal(None)
        expect(re.search(r"\bcd\b|\bpushd\b|\.\.|(?<!=)~", text)).to_equal(None)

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


def _lines(unit: pathlib.Path) -> list[str]:
    return [
        line
        for line in unit.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]


class TheHeaderTest(TestCase):
    def test_the_header_says_who_runs_which_form(self) -> None:
        head = "\n".join(SCRIPT.read_text().split("\n\n", 1)[0].splitlines())
        flat = " ".join(line.lstrip("# ") for line in head.splitlines())
        expect("at boot, on a reload" in flat).to_equal(False)
        expect("on a reload and by the undo unit)" in flat).to_equal(True)
        expect("what the unit runs at boot)" in flat).to_equal(True)


class TheUnitsTest(TestCase):
    def test_the_firewall_unit_is_what_it_is_pinned_to(self) -> None:
        expect(_lines(UNIT)).to_equal(UNIT_LINES)

    def test_the_undo_unit_is_what_it_is_pinned_to(self) -> None:
        expect(_lines(UNDO_UNIT)).to_equal(UNDO_LINES)

    def test_the_undo_unit_has_no_install_section(self) -> None:
        parser = configparser.ConfigParser(strict=False, interpolation=None)
        parser.optionxform = str  # type: ignore[assignment,method-assign]
        parser.read(UNDO_UNIT)
        expect(parser.sections()).to_equal(["Unit", "Service"])
        expect("[Install]" in UNDO_UNIT.read_text()).to_equal(False)
        parser.read(UNIT)
        expect(parser.sections()).to_equal(["Unit", "Service", "Install"])
        expect(parser["Service"]["ExecStop"]).to_equal(
            "/usr/lib/mariner3d/firewall-load off"
        )

    def test_the_table_is_not_dropped_at_shutdown(self) -> None:
        text = UNIT.read_text()
        expect("shutdown.target" in "\n".join(_lines(UNIT))).to_equal(False)
        expect("Conflicts" in "\n".join(_lines(UNIT))).to_equal(False)
        expect("shutdown" in text).to_equal(True)  # the reason is said

    def test_neither_unit_names_another_path(self) -> None:
        for unit in (UNIT, UNDO_UNIT):
            text = re.sub(r"https://\S+", "", "\n".join(_lines(unit)))
            paths = set(re.findall(r"(?<![\w:./-])/[A-Za-z][\w./-]*", text))
            expect((unit.name, paths)).to_equal(
                (unit.name, {"/usr/lib/mariner3d/firewall-load"})
            )
