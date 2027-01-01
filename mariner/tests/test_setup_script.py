"""Tests of `dist/scripts/meepearl-setup-pi`, the script that sets a Raspberry
Pi or an Armbian board up as a USB drive for the printer.

The script edits the boot files, `/etc/fstab` and makes a 2 GB file, as root.
So it is never run as it is: every run goes through `_World.run`, which gives
it a folder of its own as the root of the system (`MEEPEARL_ROOT`) and a
`PATH` holding only stand-ins for the commands that act on the system and
copies of a few harmless ones. Whatever path the script forgot to put in the
folder would then find nothing, instead of the real file.
"""

import itertools
import os
import pathlib
import pty
import re
import select
import shlex
import shutil
import signal
import subprocess
import tempfile
import termios
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Mapping, Tuple, cast
from unittest import TestCase, mock

from pyexpect import expect

from mariner import passwords
from mariner.file_formats.utils import get_supported_extensions
from mariner.tests.folders import remove_tree

SCRIPT: pathlib.Path = (
    pathlib.Path(__file__).parent.parent.parent
    / "dist"
    / "scripts"
    / "meepearl-setup-pi"
)

# Whole lines (stripped, and exact) where a real path, not one under
# MEEPEARL_ROOT, is what is wanted. A line of the script that has such a path
# and is not one of these fails the test: it would read or change the real
# system when tested. Words said to the owner in `log "..."` and `echo "..."`
# are not looked at, so they are not here.
REAL_PATH_ALLOWED = (
    # The folder the boot files are in is named as the system names it;
    # the folder of the tests is put in front where it is used.
    ("BOOT=/boot/firmware", "the name of the folder, shown in a message"),
    ("BOOT=/boot", "the name of the folder, shown in a message"),
    # What is written in /etc/fstab is read by the system at its boot, where
    # there is no root folder: it has to be the real paths.
    (
        'line="/piusb.bin /mnt/usb_share vfat users,gid=$gid,umask=002,utf8 0 2"',
        "the line put in fstab",
    ),
    # The text of the APT source that the certificate part writes, and of
    # the file it gives Meepearl: read by the system, they name the real
    # places. Each is one constant, and everything else goes through $ROOT.
    (
        "KEYRING_FOLDER=/usr/share/keyrings",
        "the place of the keyring, written in the source",
    ),
    (
        "APT_SOURCE_URI=http://deb.debian.org/debian",
        "the address written in the source",
    ),
    (
        "TLS_FOLDER=/etc/meepearl/tls",
        "the place of the pair, written in the file for Meepearl",
    ),
    (
        "SAMBA_LIMITS=/etc/systemd/system/smbd.service.d/meepearl.conf",
        "a name, used after $ROOT",
    ),
    ("RestrictAddressFamilies=~AF_INET6", "a setting of systemd, not a folder"),
    (
        "SHARE_FILE=/etc/samba/meepearl.conf",
        "the place of the share, written in the settings of Samba",
    ),
    # What to look for in the lines of fstab: the same real paths.
    (
        "if grep -qE '^[[:space:]]*/piusb\\.bin[[:space:]]+/mnt/usb_share'"
        ' "$ROOT/etc/fstab" 2>/dev/null; then',
        "the line looked for in fstab, in the file of the root folder",
    ),
)
REFUSED_WITHOUT_A_TERMINAL = (
    "Meepearl's password is typed at a terminal: run this command in one, with"
    " its output not sent elsewhere (when the command is given to ssh, add -t)."
    " Nothing was changed. For the rest alone: --only usb"
)
MOVE_THE_ACCOUNT = (
    "This account cannot be renamed from its own session. The simplest is to"
    " install the system again with another account name (on a Raspberry Pi:"
    " prepare the card again), then go through the installation again."
)
SHELL_TOOLS = (
    "bash",
    "sh",
    "cat",
    "grep",
    "sed",
    "cut",
    "tr",
    "tail",
    "cp",
    "mkdir",
    "basename",
    "dirname",
    "printf",
    "env",
    "test",
    "[",
)
# What may not be in a line of the script (once the words of messages are cut
# out of it). Each rule is a pattern: it must be found in none of the lines.
# Not in front of a place: the root folder of the test.
NOT_UNDER_ROOT = r"(?<!\$ROOT)(?<!\$\{ROOT\})"
# Any absolute path, wherever it is (/sbin, /lib64, /media... as well as /etc):
# a list of folders would let through the one it forgot.
# When the guard flags a new line, the line is rewritten to go through $ROOT
# (or reworded): the exemptions below are not widened to let it through.
# (After ${BOOT} the rule on BOOT looks at what comes before.)
ABSOLUTE_PATH: re.Pattern[str] = re.compile(
    NOT_UNDER_ROOT + r"(?<!\$\{BOOT\})(?<![\w.)\]])/(?=[A-Za-z.])"
)
# `~` and $HOME are the home of root, as the tests are run: not the folder of
# the test. (`=~` is the operator of [[ ]], with a blank in front.)
HOME_FOLDER: re.Pattern[str] = re.compile(r"(?<![\w$])(?<!\s=)~|\$HOME\b|\$\{HOME")
# $BOOT is the name of the folder only: the root folder has to come first.
BOOT_WITHOUT_ROOT: re.Pattern[str] = re.compile(NOT_UNDER_ROOT + r"\$\{?BOOT\b")
# `command -p` looks for the commands in the real folders of the system.
COMMAND_P: re.Pattern[str] = re.compile(r"\bcommand\s+-\w*p")
# ROOT is given its value once, at the top, and by that line alone.
ROOT_LINE = 'ROOT="${MEEPEARL_ROOT:-}"'
ROOT_CHANGED: re.Pattern[str] = re.compile(
    r"(?<![\w$])(?:MEEPEARL_)?ROOT\+?="
    r"|\$\{ROOT:?="
    r"|\b(?:unset|local|declare|typeset|readonly|export|read|for|mapfile|readarray"
    r"|getopts|printf\s+-v)\b[^;&|]*(?<![\w$])(?<!\$\{)(?:MEEPEARL_)?ROOT\b"
)
# Going up by `..` leaves the folder of the test: $ROOT/../etc is the real
# /etc. (`...` in a message is not a path.)
PARENT: re.Pattern[str] = re.compile(r"(?<![.\w])\.\.(?![.\w])")
# Changing folder would make a relative path mean something else.
FOLDER_CHANGE: re.Pattern[str] = re.compile(r"(?<![\w-])(cd|pushd)(?![\w-])")
# What is allowed to name a real path, cut out before the line is looked at:
# the words of a message (when they run no command), and the places that
# only give or swallow bytes.
NARROW_EXEMPTIONS: Tuple[re.Pattern[str], re.Pattern[str], re.Pattern[str]] = (
    re.compile(r'\b(?:log|echo) "(?:[^"\\`$]|\$(?!\())*"'),
    re.compile(r"/dev/null\b"),
    re.compile(r"\bif=/dev/zero\b"),
)


def _code_lines(text: str | None = None) -> list[tuple[int, str]]:
    """The lines that do something: no comments, nor the text of --help."""
    lines = []
    in_usage = False
    for number, line in enumerate((text or SCRIPT.read_text()).splitlines(), 1):
        if in_usage:
            in_usage = line != "USAGE"
        elif "<<'USAGE'" in line:
            in_usage = True
        elif not line.lstrip().startswith("#"):
            lines.append((number, line))
    return lines


def _unprefixed_paths(text: str) -> list[tuple[int, str]]:
    """The lines of a script that name a path of the system without the root
    folder in front of it, that give the home or the root folder another
    place, or that change folder."""
    found = []
    root_line_seen = False
    for number, line in _code_lines(text):
        if line.strip() in {allowed for allowed, _ in REAL_PATH_ALLOWED}:
            continue
        if line.strip() == ROOT_LINE and not root_line_seen:
            root_line_seen = True
            continue
        looked_at = line
        for exempt in NARROW_EXEMPTIONS:
            looked_at = exempt.sub("", looked_at)
        if any(
            rule.search(looked_at)
            for rule in (
                ABSOLUTE_PATH,
                HOME_FOLDER,
                BOOT_WITHOUT_ROOT,
                COMMAND_P,
                ROOT_CHANGED,
                FOLDER_CHANGE,
                PARENT,
            )
        ):
            found.append((number, line.strip()))
    return found


class SetupScriptTextTest(TestCase):
    def test_the_guard_flags_a_path_that_skips_the_test_root(self) -> None:
        flagged = [
            'dir=/etc; printf x >"$dir"/fstab',
            "cd /; printf x >>etc/fstab",
            "printf x >/var/lib/meepearl/x",
            "mkdir -p /usr/local/x",
            'log "creating /piusb.bin"; cp a /etc/fstab',
            'cp a "${ROOT:-}/etc/fstab"',
            'log "$(cp a /etc/fstab)"',
            'echo "see /etc/fstab"; cp a /etc/fstab',
            "cd /tmp && ls",
            "pushd /tmp",
            # Folders that no list had.
            "cp a /sbin/x",
            "cp a /bin/x",
            "cp a /lib64/x",
            "cp a /media/x",
            "cp a /snap/x",
            "cp a //etc/x",
        ]
        for line in flagged:
            expect((line, _unprefixed_paths(line))).to_equal((line, [(1, line)]))

    def test_the_guard_flags_each_folder_that_a_list_once_had(self) -> None:
        # One line each: none is caught only because of another (/var/lib
        # was caught through /lib).
        for folder in (
            "/var/x",
            "/usr/x",
            "/opt/x",
            "/srv/x",
            "/run/x",
            "/home/x",
            "/mnt/x",
            "/tmp/x",
            "/proc/x",
            "/sys/x",
            "/dev/sda",
            "/lib/x",
            "/root/x",
            "/boot/x",
            "/etc/x",
            "/piusb.bin",
        ):
            line = f"cp a {folder}"
            expect((line, _unprefixed_paths(line))).to_equal((line, [(1, line)]))

    def test_the_guard_flags_the_home_of_the_user(self) -> None:
        # Without a slash, so that the rule for paths does not catch them.
        for line in (
            "cp a ~",
            "cp ~ b",
            "ls ~root",
            "x=~",
            "printf x > ~/x",
            'printf x >"$HOME/x"',
            'cp a "$HOME"',
            'cp a "${HOME}"',
            "cp a ${HOME:-x}",
        ):
            expect((line, _unprefixed_paths(line))).to_equal((line, [(1, line)]))

    def test_the_guard_flags_the_boot_folder_without_the_root_in_front(self) -> None:
        for line in (
            'cp a "$BOOT/config.txt"',
            'printf x >"$BOOT/cmdline.txt"',
            'cp a "${BOOT}/config.txt"',
            'cfg="$BOOT"',
            'cp a "${ROOT:-}$BOOT/x"',
        ):
            expect((line, _unprefixed_paths(line))).to_equal((line, [(1, line)]))

    def test_the_guard_flags_command_p(self) -> None:
        for line in ("command -p cp a b", "command  -p cp a b", "command -pv cp"):
            expect((line, _unprefixed_paths(line))).to_equal((line, [(1, line)]))

    def test_the_guard_flags_another_value_for_the_root(self) -> None:
        for line in (
            "ROOT=x",
            'ROOT="$ROOT/x"',
            "ROOT+=x",
            "unset ROOT",
            "local ROOT",
            "local a ROOT",
            "declare ROOT",
            "declare -r ROOT=x",
            "readonly ROOT",
            "export ROOT",
            "export MEEPEARL_ROOT",
            "MEEPEARL_ROOT=x",
            ': "${ROOT:=x}"',
            "read -r ROOT",
            "printf -v ROOT x",
        ):
            expect((line, _unprefixed_paths(line))).to_equal((line, [(1, line)]))
        # The line at the top is the only one. A second one is not.
        expect(_unprefixed_paths(ROOT_LINE)).to_equal([])
        expect(_unprefixed_paths(f"{ROOT_LINE}\n{ROOT_LINE}")).to_equal(
            [(2, ROOT_LINE)]
        )

    def test_the_guard_flags_going_up_by_dotdot(self) -> None:
        for line in (
            'cp a "$ROOT/../etc/x"',
            'cp a "${ROOT}x/../../etc"',
            "cp a ./../../x",
            "cp a ../x",
            'cp a "$PWD/../x"',
            'x="$ROOT/a/.."',
        ):
            expect((line, _unprefixed_paths(line))).to_equal((line, [(1, line)]))
        for line in (
            'log "sections such as [pi4]... apply"',
            'cp a "$ROOT/etc/fstab"',
        ):
            expect((line, _unprefixed_paths(line))).to_equal((line, []))

    def test_the_guard_lets_a_path_under_the_test_root_pass(self) -> None:
        for line in (
            'cp a "$ROOT/etc/fstab"',
            'cp a "${ROOT}/etc/fstab"',
            'cp a "$ROOT$BOOT/config.txt"',
            'printf x >"${ROOT}${BOOT}/cmdline.txt"',
            'local cfg="$ROOT$BOOT/config.txt"',
            'log "creating /piusb.bin"',
            'echo "see /etc/fstab" >&2',
            'log "boot partition: $BOOT"',
            "ls 2>/dev/null",
            "ls >/dev/null",
            'run dd if=/dev/zero of="$ROOT/piusb.bin"',
            "if [[ $current =~ ^\\[.*\\] ]]; then :; fi",
            "s/a/b/; s/^ +//",
            "# cp a /etc/fstab",
        ):
            expect((line, _unprefixed_paths(line))).to_equal((line, []))

    # These read the text of the script and run nothing of it.

    def test_every_path_of_the_system_it_uses_goes_through_the_test_root(self) -> None:
        # Else a test, as root, would read or change the real /boot or
        # /etc/fstab.
        expect(_unprefixed_paths(SCRIPT.read_text())).to_equal([])

    def test_every_real_path_it_is_allowed_is_still_in_the_script(self) -> None:
        # Else the list of what is allowed would only grow, and let
        # through the line that comes to look like one of them.
        code = {line.strip() for _, line in _code_lines()}
        gone = [allowed for allowed, _ in REAL_PATH_ALLOWED if allowed not in code]
        expect(gone).to_equal([])

    def test_it_takes_the_root_of_the_system_from_the_environment(self) -> None:
        expect('ROOT="${MEEPEARL_ROOT:-}"' in SCRIPT.read_text()).to_equal(True)

    def test_it_runs_no_string_as_a_command(self) -> None:
        # A name with a quote in it would be run as a command.
        for number, line in _code_lines():
            expect((number, re.search(r"\beval\b", line))).to_equal((number, None))

    def test_it_does_nothing_when_it_is_read_by_another_script(self) -> None:
        expect('[ "${BASH_SOURCE[0]}" = "$0" ]' in SCRIPT.read_text()).to_equal(True)

    # The part of the script that asks for Meepearl's password.

    def test_the_password_file_it_looks_for_is_the_one_mariner_keeps(self) -> None:
        expect(
            f'"$ROOT/var/lib/meepearl/{passwords.KEPT_AS}"' in SCRIPT.read_text()
        ).to_equal(True)

    def test_the_password_is_never_given_to_the_cli_as_an_argument(self) -> None:
        # The only line that runs the command is the one with no argument but
        # the name of what it does; the script reads nothing typed (the `read`
        # of the two loops over config.txt and of the one over renew.conf are
        # the only ones), so it never holds what is typed; and it runs it as
        # itself, not as another account.
        commands = [
            line.strip()
            for _, line in _code_lines()
            if re.search(r"(?:^\s*|\brun\s+|[;&|(!]\s*)meepearl\s+[\w-]", line)
            and not re.match(r"\s*(log|echo|printf)\b", line)
        ]
        # The other is --check: the sub-command's name, nothing after it.
        expect(commands).to_equal(
            [
                "if ! run meepearl set-password; then",
                "meepearl check-internet || status=$?",
            ]
        )
        reads = [
            line.strip() for _, line in _code_lines() if re.search(r"\bread\b", line)
        ]
        expect(reads).to_equal(
            ['while IFS= read -r current || [ -n "$current" ]; do'] * 2
            + ['while IFS= read -r line || [ -n "$line" ]; do']
        )
        for number, line in _code_lines():
            # (A line that starts with a quote goes on with a message.)
            if not re.match(r"\s*(log|echo|printf|\")", line):
                expect((number, re.search(r"\b(runuser|su|sudo)\b", line))).to_equal(
                    (number, None)
                )

    def test_the_script_has_no_way_round_the_terminal(self) -> None:
        # No variable of the environment but the two the tests and sudo use:
        # every other name it reads is one it gave a value to itself, or one
        # the file of Armbian gives it.
        text = "\n".join(line for _, line in _code_lines())
        used = set(re.findall(r"\$\{?([A-Z][A-Z0-9_]*)", text))
        given = set(re.findall(r"(?<![\w$])([A-Z][A-Z0-9_]*)\+?=", text))
        outside = {"MEEPEARL_ROOT", "SUDO_USER", "BASH_SOURCE"}
        from_the_armbian_file = {"BOARD_NAME", "BOARDFAMILY"}
        expect(sorted(used - given - outside - from_the_armbian_file)).to_equal([])
        expect(sorted(used & outside)).to_equal(sorted(outside))
        # Nor a name that is read, defaulted and kept: `X="${X:-}"`.
        expect(re.findall(r"([A-Z_]+)=\"\$\{\1[:}-]", text)).to_equal([])

    def test_it_is_good_bash(self) -> None:
        done = subprocess.run(
            [_tool("bash"), "-n", str(SCRIPT)],
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect((done.stderr, done.returncode)).to_equal(("", 0))

    def test_shellcheck_finds_nothing_to_say(self) -> None:
        # Not skipped when it is missing: a check that is skipped is not
        # made, and nobody would know.
        shellcheck = shutil.which("shellcheck")
        expect(shellcheck is not None).to_equal(True)
        done = subprocess.run(
            [str(shellcheck), str(SCRIPT)], capture_output=True, text=True, timeout=60
        )
        expect((done.stdout, done.returncode)).to_equal(("", 0))


PI_ZERO = "Raspberry Pi Zero 2 W Rev 1.0\0"
PI_3A = "Raspberry Pi 3 Model A Plus Rev 1.0\0"
CONFIG = "# a comment\narm_64bit=1\ndisable_overscan=1\n"
CMDLINE = (
    "console=serial0,115200 console=tty1 root=PARTUUID=abcd-02 rootfstype=ext4"
    " fsck.repair=yes rootwait quiet\n"
)
ARMBIAN = 'BOARD_NAME="Orange Pi Zero"\nBOARDFAMILY=sun8i\n'
ARMBIAN_ENV = "overlays=usbhost2\nextraargs=quiet\nconsole=serial\n"
FSTAB = "proc /proc proc defaults 0 0\nUUID=1234 / ext4 defaults 0 1\n"
FSTAB_LINE = "/piusb.bin /mnt/usb_share vfat users,gid=993,umask=002,utf8 0 2\n"
RASPBERRY: Dict[str, str] = {
    "proc/device-tree/model": PI_ZERO,
    "boot/firmware/config.txt": CONFIG,
    "boot/firmware/cmdline.txt": CMDLINE,
}
ARMBIAN_SYSTEM: Dict[str, str] = {
    "etc/armbian-release": ARMBIAN,
    "boot/armbianEnv.txt": ARMBIAN_ENV,
    "etc/fstab": FSTAB,
}


class StubAndGuardTest(TestCase):
    def _world(self) -> "_World":
        world = _World(RASPBERRY)
        self.addCleanup(remove_tree, world.base, True)
        return world

    def test_the_dd_stand_in_refuses_a_file_outside_the_test_root(self) -> None:
        # Only the stand-in is run here, with the paths of folders made for
        # this test: never the script.
        world = self._world()
        elsewhere = pathlib.Path(tempfile.mkdtemp(prefix="meepearl-setup-test-"))
        self.addCleanup(remove_tree, elsewhere, True)
        target = elsewhere / "x"
        target.write_text("kept")
        for of in (str(target), str(world.root / ".." / "bin" / "x"), "x"):
            done = subprocess.run(
                [str(world.bin / "dd"), f"of={of}"],
                env={"PATH": str(world.bin), "MEEPEARL_ROOT": str(world.root)},
                cwd=str(elsewhere),
                capture_output=True,
                text=True,
                timeout=20,
            )
            expect((of, done.returncode)).to_equal((of, 99))
            expect("dd outside the test root" in done.stderr).to_equal(True)
        expect(target.read_text()).to_equal("kept")
        expect(sorted(path.name for path in elsewhere.iterdir())).to_equal(["x"])
        expect((world.bin / "x").exists()).to_equal(False)
        # Without a root, nothing is "inside" it.
        done = subprocess.run(
            [str(world.bin / "dd"), f"of={target}"],
            env={"PATH": str(world.bin), "MEEPEARL_ROOT": ""},
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect(done.returncode).to_equal(99)
        expect(target.read_text()).to_equal("kept")

    def test_the_dd_stand_in_empties_a_file_inside_the_test_root(self) -> None:
        world = self._world()
        target = world.root / "piusb.bin"
        target.write_text("old")
        done = subprocess.run(
            [str(world.bin / "dd"), "if=/dev/zero", f"of={target}", "bs=1M"],
            env={"PATH": str(world.bin), "MEEPEARL_ROOT": str(world.root)},
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect((done.returncode, done.stderr)).to_equal((0, ""))
        expect(target.read_text()).to_equal("")

    def test_the_guard_refuses_a_root_that_is_not_one_made_for_a_test(self) -> None:
        # The guard alone is called: nothing is run.
        world = self._world()
        elsewhere = pathlib.Path(tempfile.mkdtemp(prefix="other-"))
        self.addCleanup(remove_tree, elsewhere, True)
        (elsewhere / "root").mkdir()
        unprefixed = pathlib.Path(tempfile.mkdtemp(prefix="meepearl-setup-test-"))
        self.addCleanup(remove_tree, unprefixed, True)
        link = world.base / "link"
        link.symlink_to("/etc")
        for root, base in (
            (pathlib.Path("/"), pathlib.Path("/")),
            (pathlib.Path("/etc"), pathlib.Path("/")),
            (pathlib.Path(tempfile.gettempdir()), pathlib.Path("/")),
            (world.base, world.base.parent),
            (elsewhere / "root", elsewhere),
            (link, world.base),
            (world.root / "..", world.base),
        ):
            with self.assertRaises(AssertionError, msg=f"{root} in {base}"):
                _check_test_root(root, base)
        _check_test_root(world.root, world.base)

    def test_a_run_has_a_home_of_its_own_in_the_test_folder(self) -> None:
        # `~` would else be the home of the real root. Nothing of the script
        # is run here: the environment is built, and shown to a bash that
        # only says what `~` is.
        world = self._world()
        env = world.env()
        home = pathlib.Path(env["HOME"])
        expect((home.parent, home.is_dir())).to_equal((world.base, True))
        expect(home.name).to_equal("home")
        expect(env["MEEPEARL_ROOT"]).to_equal(str(world.root))
        done = subprocess.run(
            [_tool("bash"), "-c", 'echo ~; echo "$HOME"'],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect(done.stdout).to_equal(f"{home}\n{home}\n")

    def test_a_home_given_from_outside_is_refused(self) -> None:
        world = self._world()
        with self.assertRaises(AssertionError):
            world.env({"HOME": "/root"})

    def test_extra_env_cannot_replace_path_root_or_home(self) -> None:
        world = self._world()
        for name in ("PATH", "MEEPEARL_ROOT", "HOME"):
            with self.assertRaises(AssertionError, msg=name):
                world.env({name: "/somewhere"})

    def test_a_run_gives_the_script_that_environment(self) -> None:
        # subprocess.run is replaced: the script is not run.
        world = self._world()
        with mock.patch.object(subprocess, "run") as fake:
            fake.return_value = subprocess.CompletedProcess([], 0, "", "")
            world.run("--dry-run")
        (command,), options = fake.call_args
        expect(options["env"]).to_equal(world.env())
        expect(options["stdin"]).to_equal(subprocess.DEVNULL)
        expect(options["start_new_session"]).to_equal(True)
        expect(command[-1]).to_equal("--dry-run")

    def test_a_run_has_no_terminal(self) -> None:
        # The options of a run are given to a bash that only says whether it
        # has a terminal on its input and on its output: not the script.
        world = self._world()
        done = subprocess.run(
            [
                _tool("bash"),
                "-c",
                "[ -t 0 ] && echo in; [ -t 1 ] && echo out; [ -t 2 ] && echo err;"
                " echo done",
            ],
            **world._options(),
        )
        expect((done.stdout, done.returncode)).to_equal(("done\n", 0))

    def test_a_run_at_a_terminal_gives_the_script_one(self) -> None:
        world = self._world()
        status, output = world._at_a_terminal(
            [
                _tool("bash"),
                "-c",
                "[ -t 0 ] && echo in; [ -t 1 ] && echo out; [ -t 2 ] && echo err;"
                ' IFS= read -r line; echo "read:${#line}"',
            ],
            "secret\n",
            None,
        )
        expect((status, output)).to_equal((0, "in\nout\nerr\nread:6\n"))
        # Nothing is echoed back, whatever is typed.
        expect("secret" in output).to_equal(False)

    def test_a_run_at_a_terminal_goes_through_the_guard(self) -> None:
        world = self._world()
        world.root = pathlib.Path("/")
        with self.assertRaises(AssertionError):
            world.run_at_a_terminal()
        expect(world.calls()).to_equal([])

    def _stand_in(
        self, world: "_World", name: str, *arguments: str, root: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        # Only the stand-in is run, on paths of the folder of the test.
        return subprocess.run(
            [str(world.bin / name), *arguments],
            env={
                "PATH": str(world.bin),
                "MEEPEARL_ROOT": str(world.root) if root is None else root,
            },
            cwd=str(world.base),
            stdin=subprocess.DEVNULL,
            start_new_session=True,
            capture_output=True,
            text=True,
            timeout=20,
        )

    def test_the_mv_stand_in_moves_a_file_inside_the_test_root(self) -> None:
        world = self._world()
        (world.root / "a").write_text("one")
        done = self._stand_in(world, "mv", "-f", f"{world.root}/a", f"{world.root}/c")
        expect((done.returncode, done.stderr)).to_equal((0, ""))
        expect((world.root / "c").read_text()).to_equal("one")
        expect((world.root / "a").exists()).to_equal(False)

    def test_the_mv_stand_in_refuses_to_go_up_by_dotdot(self) -> None:
        world = self._world()
        (world.root / "a").write_text("one")
        for source, target in (
            (f"{world.root}/x/../a", f"{world.root}/c"),
            (f"{world.root}/a", f"{world.root}/.."),
            (f"{world.root}/a", f"{world.root}/x/../c"),
        ):
            done = self._stand_in(world, "mv", "-f", source, target)
            expect((source, target, done.returncode)).to_equal((source, target, 99))
            expect("mv outside the test root" in done.stderr).to_equal(True)
        expect((world.root / "a").read_text()).to_equal("one")
        expect(sorted(path.name for path in world.root.iterdir())).to_equal(
            ["a", "boot", "proc"]
        )
        expect(sorted(path.name for path in world.base.iterdir())).to_equal(
            ["bin", "calls.log", "home", "root"]
        )

    def test_the_mv_stand_in_refuses_a_link(self) -> None:
        world = self._world()
        (world.root / "a").write_text("one")
        (world.root / "b").write_text("two")
        (world.root / "from").symlink_to(world.root / "a")
        (world.root / "to").symlink_to(world.root / "b")
        for source, target in (("from", "c"), ("a", "to")):
            done = self._stand_in(
                world, "mv", "-f", f"{world.root}/{source}", f"{world.root}/{target}"
            )
            expect((source, target, done.returncode)).to_equal((source, target, 99))
        expect(sorted(path.name for path in world.root.iterdir())).to_equal(
            ["a", "b", "boot", "from", "proc", "to"]
        )
        expect(
            ((world.root / "a").read_text(), (world.root / "b").read_text())
        ).to_equal(("one", "two"))

    def test_the_mv_stand_in_refuses_everything_without_a_root(self) -> None:
        world = self._world()
        elsewhere = pathlib.Path(tempfile.mkdtemp(prefix="meepearl-setup-test-"))
        self.addCleanup(remove_tree, elsewhere, True)
        (elsewhere / "x").write_text("kept")
        for root in ("", "/"):
            done = self._stand_in(
                world, "mv", "-f", str(elsewhere / "x"), str(elsewhere / "y"), root=root
            )
            expect((root, done.returncode)).to_equal((root, 99))
        expect(sorted(path.name for path in elsewhere.iterdir())).to_equal(["x"])

    def test_the_dd_stand_in_refuses_a_link(self) -> None:
        world = self._world()
        (world.root / "t").write_text("kept")
        (world.root / "link").symlink_to(world.root / "t")
        done = self._stand_in(world, "dd", f"of={world.root}/link")
        expect(done.returncode).to_equal(99)
        expect("dd" in done.stderr).to_equal(True)
        expect((world.root / "t").read_text()).to_equal("kept")

    def test_the_install_stand_in_makes_the_folder_inside_the_test_root(self) -> None:
        world = self._world()
        form = ("-d", "-o", "meepearl", "-g", "meepearl", "-m", "0700")
        done = self._stand_in(world, "install", *form, f"{world.root}/var/lib/meepearl")
        expect((done.returncode, done.stderr)).to_equal((0, ""))
        folder = world.root / "var" / "lib" / "meepearl"
        expect(oct(folder.stat().st_mode & 0o777)).to_equal("0o700")
        expect(world.calls()[-1]).to_equal(f"install {' '.join(form)} {folder}")

    def test_the_install_stand_in_refuses_any_other_form(self) -> None:
        world = self._world()
        target = f"{world.root}/x"
        for arguments in (
            ("-d", target),
            ("-d", "-o", "root", "-g", "meepearl", "-m", "0700", target),
            ("-d", "-o", "meepearl", "-g", "meepearl", "-m", "0755", target),
            ("-d", "-o", "meepearl", "-g", "meepearl", "-m", "0700", target, target),
            ("-m", "0700", target),
            (),
        ):
            done = self._stand_in(world, "install", *arguments)
            expect((arguments, done.returncode)).to_equal((arguments, 98))
        expect(sorted(path.name for path in world.root.iterdir())).to_equal(
            ["boot", "proc"]
        )

    def test_the_install_stand_in_refuses_a_place_outside_the_test_root(self) -> None:
        world = self._world()
        elsewhere = pathlib.Path(tempfile.mkdtemp(prefix="meepearl-setup-test-"))
        self.addCleanup(remove_tree, elsewhere, True)
        (world.root / "link").symlink_to(elsewhere)
        form = ("-d", "-o", "meepearl", "-g", "meepearl", "-m", "0700")
        for target in (
            str(elsewhere / "new"),
            f"{world.root}/../new",
            f"{world.root}/a/../new",
            f"{world.root}/link",
            "relative",
        ):
            done = self._stand_in(world, "install", *form, target)
            expect((target, done.returncode)).to_equal((target, 99))
        for root in ("", "/"):
            done = self._stand_in(
                world, "install", *form, str(elsewhere / "n"), root=root
            )
            expect((root, done.returncode)).to_equal((root, 99))
        expect(sorted(path.name for path in elsewhere.iterdir())).to_equal([])

    def _mariner(
        self, world: "_World", *arguments: str, typed: str = ""
    ) -> tuple[int, str]:
        return world._at_a_terminal(
            [str(world.bin / "meepearl"), *arguments], typed, None
        )

    def test_the_mariner_stand_in_keeps_what_was_typed_twice(self) -> None:
        world = self._world()
        (world.root / "var" / "lib" / "meepearl").mkdir(parents=True)
        status, output = self._mariner(world, "set-password", typed="abc\nabc\n")
        expect((status, output)).to_equal((0, ""))
        expect(world.read("var/lib/meepearl/password")).to_equal("abc\n")
        expect(world.calls()).to_equal(["meepearl set-password"])

    def test_the_mariner_stand_in_writes_nothing_when_the_two_differ(self) -> None:
        world = self._world()
        (world.root / "var" / "lib" / "meepearl").mkdir(parents=True)
        status, output = self._mariner(world, "set-password", typed="abc\nabd\n")
        expect((status, "do not match" in output)).to_equal((1, True))
        expect(world.exists("var/lib/meepearl/password")).to_equal(False)

    def test_the_mariner_stand_in_needs_a_terminal_and_only_set_password(self) -> None:
        world = self._world()
        (world.root / "var" / "lib" / "meepearl").mkdir(parents=True)
        # No terminal: the run of the helper has none.
        done = self._stand_in(world, "meepearl", "set-password")
        expect(done.returncode).to_equal(97)
        for arguments in (("set-password", "abc"), ("status",), ()):
            status, _ = self._mariner(world, *arguments, typed="abc\nabc\n")
            expect((arguments, status)).to_equal((arguments, 97))
        expect(world.exists("var/lib/meepearl/password")).to_equal(False)

    def test_the_mariner_stand_in_needs_its_folder_and_leaves_links_alone(self) -> None:
        world = self._world()
        status, _ = self._mariner(world, "set-password", typed="abc\nabc\n")
        expect(status).to_equal(1)
        elsewhere = pathlib.Path(tempfile.mkdtemp(prefix="meepearl-setup-test-"))
        self.addCleanup(remove_tree, elsewhere, True)
        (world.root / "var" / "lib").mkdir(parents=True)
        # A link to a real folder, and a link to nothing.
        for target in (elsewhere, elsewhere / "nothing"):
            (world.root / "var" / "lib" / "meepearl").symlink_to(target)
            status, _ = self._mariner(world, "set-password", typed="abc\nabc\n")
            expect((target, status)).to_equal((target, 1))
            (world.root / "var" / "lib" / "meepearl").unlink()
        expect(sorted(path.name for path in elsewhere.iterdir())).to_equal([])

    def test_the_mariner_stand_in_will_not_write_a_link_or_outside_the_root(
        self,
    ) -> None:
        world = self._world()
        folder = world.root / "var" / "lib" / "meepearl"
        folder.mkdir(parents=True)
        elsewhere = pathlib.Path(tempfile.mkdtemp(prefix="meepearl-setup-test-"))
        self.addCleanup(remove_tree, elsewhere, True)
        (elsewhere / "kept").write_text("kept")
        (folder / "password").symlink_to(elsewhere / "kept")
        status, _ = self._mariner(world, "set-password", typed="abc\nabc\n")
        expect(status).to_equal(99)
        expect((elsewhere / "kept").read_text()).to_equal("kept")
        done = self._stand_in(world, "meepearl", "set-password", root="/")
        expect(done.returncode).to_equal(97)

    def test_the_mariner_stand_in_ends_as_a_test_says(self) -> None:
        world = self._world()
        (world.root / "var" / "lib" / "meepearl").mkdir(parents=True)
        for code in (1, 130):
            (world.base / "meepearl-exit").write_text(f"{code}\n")
            status, _ = self._mariner(world, "set-password", typed="abc\nabc\n")
            expect((code, status)).to_equal((code, code))
        expect(world.exists("var/lib/meepearl/password")).to_equal(False)

    def test_the_other_stand_ins_answer_as_a_test_says(self) -> None:
        world = self._world()
        expect(self._stand_in(world, "hostname").stdout).to_equal("testpi\n")
        passwd = self._stand_in(world, "getent", "passwd", "meepearl")
        expect(passwd.stdout).to_equal(
            "meepearl:x:993:993::/nonexistent:/usr/sbin/nologin\n"
        )
        other = _World(RASPBERRY, {"uid": 1001, "passwd": 0, "meepearl-unit": 1})
        self.addCleanup(remove_tree, other.base, True)
        expect(self._stand_in(other, "getent", "passwd", "meepearl").stdout).to_equal(
            "meepearl:x:1001:1001::/nonexistent:/usr/sbin/nologin\n"
        )
        missing = _World(RASPBERRY, {"passwd": 2, "no-meepearl": 1})
        self.addCleanup(remove_tree, missing.base, True)
        expect(
            self._stand_in(missing, "getent", "passwd", "meepearl").returncode
        ).to_equal(2)
        expect((missing.bin / "meepearl").exists()).to_equal(False)
        # The group is still told as before.
        expect(self._stand_in(missing, "getent", "group", "meepearl").stdout).to_equal(
            "meepearl:x:993:\n"
        )
        for unit, world_, code in (
            ("meepearl.service", world, 0),
            ("meepearl.service", other, 1),
            ("meepearl-usb-gadget.service", other, 0),
        ):
            done = self._stand_in(world_, "systemctl", "list-unit-files", unit)
            expect((unit, done.returncode)).to_equal((unit, code))

    def test_a_run_goes_through_the_guard(self) -> None:
        world = self._world()
        world.root = pathlib.Path("/")
        with self.assertRaises(AssertionError):
            world.run()
        expect(world.calls()).to_equal([])


# The test of a path for a stand-in that writes: inside the root folder, not by
# `..`, not a link, never without a root. {path} is the shell word to check.
_INSIDE_ROOT = (
    'case "$MEEPEARL_ROOT" in ""|/) echo "{what} outside the test root: {path}"'
    " >&2; exit 99;; esac\n"
    'case "{path}" in\n'
    '  */../*|*/..) echo "{what} outside the test root: {path}" >&2; exit 99;;\n'
    '  "$MEEPEARL_ROOT"/*) ;;\n'
    '  *) echo "{what} outside the test root: {path}" >&2; exit 99;;\n'
    "esac\n"
    'if [ -L "{path}" ]; then echo "{what} on a link: {path}" >&2; exit 99; fi\n'
)
# `meepearl set-password` as the tests have it: no terminal, no answer (97).
# It reads two lines, and keeps the first in the file Meepearl keeps its
# password in, when they are the same. An exit code set by the test stands
# for a failure or a Ctrl-C: nothing is read nor written then.
_MARINER: str = (
    '[ "$1" = set-password ] && [ "$#" -eq 1 ] || { echo "meepearl: only'
    ' set-password is allowed here: $*" >&2; exit 97; }\n'
    '[ -t 0 ] || { echo "meepearl: no terminal" >&2; exit 97; }\n'
    "code=0\n"
    "[ -e {exit_file} ] && code=$(cat {exit_file})\n"
    '[ "$code" -eq 0 ] || exit "$code"\n'
    "IFS= read -r first; IFS= read -r second\n"
    '[ "$first" = "$second" ] || { echo "The two do not match." >&2; exit 1; }\n'
    'dir="$MEEPEARL_ROOT/var/lib/meepearl"\n'
    + _INSIDE_ROOT.format(what="meepearl", path="$dir/password")
    + '[ -L "$dir" ] && { echo "meepearl: the state folder is a link" >&2; exit 1; }\n'
    '[ -d "$dir" ] || { echo "meepearl: no state folder" >&2; exit 1; }\n'
    'printf "%s\\n" "$first" > "$dir/password"\nexit 0'
)


class _World:
    """A folder standing for the system, and the commands the script finds."""

    def __init__(
        self,
        files: dict[str, str],
        stubs: Mapping[str, int | str] | None = None,
        user: int = 0,
    ) -> None:
        # One folder for everything, made for this test alone: tests are run
        # side by side, and nothing here has a name that another could take.
        self.base = pathlib.Path(tempfile.mkdtemp(prefix="meepearl-setup-test-"))
        self.root: pathlib.Path = self.base / "root"
        self.bin: pathlib.Path = self.base / "bin"
        self.calls_log: pathlib.Path = self.base / "calls.log"
        self.home: pathlib.Path = self.base / "home"
        # What the stand-in `meepearl set-password` exits with, when it is not 0.
        self.mariner_exit_file: str = shlex.quote(str(self.base / "meepearl-exit"))
        self.root.mkdir()
        self.home.mkdir()
        self.bin.mkdir()
        self.calls_log.touch()
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())
        answers: dict[str, int | str] = {
            "is-enabled": 0,
            "is-active": 0,
            "list-unit-files": 0,
            "disable": 0,
            "stop": 0,
            "enable": 0,
            "start": 0,
            "getent": 0,
            # `systemctl list-unit-files meepearl.service`
            "meepearl-unit": 0,
            # The number of the account named meepearl, and whether there is one
            # (2: "no such account", as getent says it).
            "uid": 993,
            "passwd": 0,
            # 1: the package is not installed, there is no `meepearl` command.
            "no-meepearl": 0,
            # 0: it says "testpi"; "empty": it says nothing; another number:
            # it fails with that status.
            "hostname": 0,
        }
        answers.update(stubs or {})
        for name in SHELL_TOOLS:
            (self.bin / name).symlink_to(_tool(name))
        self._stub("id", f'[ "$1" = -u ] && echo {user}\nexit 0')
        self._stub("mkdosfs", "exit 0")
        # The real mv, noted, and only for files inside the root folder: not
        # when there is no root, nor by .., nor on a link.
        self._stub(
            "mv",
            'for a in "$@"; do case "$a" in\n'
            "  -f) ;;\n"
            '  *) case "$MEEPEARL_ROOT" in\n'
            '       ""|/) echo "mv outside the test root: $a" >&2; exit 99;;\n'
            "     esac\n"
            '     case "$a" in\n'
            '       */../*|*/..) echo "mv outside the test root: $a" >&2; exit 99;;\n'
            '       "$MEEPEARL_ROOT"/*) ;;\n'
            '       *) echo "mv outside the test root: $a" >&2; exit 99;;\n'
            "     esac\n"
            '     if [ -L "$a" ]; then echo "mv of a link: $a" >&2; exit 99; fi;;\n'
            "esac; done\n"
            f'exec {shlex.quote(_tool("mv"))} "$@"',
        )
        self._stub("sync", "exit 0")
        # It empties the file given as of=, but only inside the root folder
        # of the test (and never when that is not given, goes up by .., or is a link).
        self._stub(
            "dd",
            'for a in "$@"; do case "$a" in of=*)\n'
            '  f="${a#of=}"\n'
            '  case "$f" in\n'
            '    */../*|*/..) echo "dd outside the test root: $a" >&2; exit 99;;\n'
            "  esac\n"
            '  case "$MEEPEARL_ROOT" in\n'
            '    ""|/) echo "dd outside the test root: $a" >&2; exit 99;;\n'
            "  esac\n"
            '  if [ -L "$f" ]; then echo "dd on a link: $a" >&2; exit 99; fi\n'
            '  case "$f" in\n'
            '    "$MEEPEARL_ROOT"/*) : > "$f";;\n'
            '    *) echo "dd outside the test root: $a" >&2; exit 99;;\n'
            "  esac;;\n"
            "esac; done\nexit 0",
        )
        self._stub(
            "systemctl",
            'case "$1" in\n'
            f'  list-unit-files) [ "$2" = meepearl.service ] &&'
            f' exit {answers["meepearl-unit"]}; exit {answers["list-unit-files"]};;\n'
            + "".join(
                f"  {name}) exit {answers[name]};;\n"
                for name in (
                    "is-enabled",
                    "is-active",
                    "disable",
                    "stop",
                    "enable",
                    "start",
                )
            )
            + "esac\nexit 0",
        )
        self._stub(
            "getent",
            f'if [ "$1 $2" = "passwd meepearl" ]; then\n'
            f'  [ {answers["passwd"]} -ne 0 ] && exit {answers["passwd"]}\n'
            f'  echo "meepearl:x:{answers["uid"]}:{answers["uid"]}::/nonexistent:'
            '/usr/sbin/nologin"; exit 0\n'
            "fi\n"
            f'[ {answers["getent"]} -ne 0 ] && exit {answers["getent"]}\n'
            'echo "meepearl:x:993:"\nexit 0',
        )
        name = answers["hostname"]
        self._stub(
            "hostname",
            (
                "echo testpi"
                if name == 0
                else (
                    "echo testpi.example.org"
                    if name == "fqdn"
                    else ("exit 0" if name == "empty" else f"exit {name}")
                )
            ),
        )
        # Only inside the root folder of the test, as the others. The real
        # command would also give the folder to the account named meepearl:
        # tests run as root, and there is no such account here.
        self._stub(
            "install",
            '[ "$#" -eq 8 ] && [ "$1 $2 $3 $4 $5 $6 $7" = "-d -o meepearl -g meepearl'
            f' -m 0700" ] || {{ echo "install: not the form allowed: $*" >&2;'
            " exit 98; }\n"
            f"{_INSIDE_ROOT.format(what='install', path='$8')}"
            'mkdir -p -m 0700 "$8"\nexit 0',
        )
        if not answers["no-meepearl"]:
            self._stub(
                "meepearl", _MARINER.replace("{exit_file}", self.mariner_exit_file)
            )

    def page_says(self, page: str | int = "https 5443\n") -> None:
        """The stand-in for `python -I -m mariner.firewall page` (the word
        that says the scheme and the port of the page): it prints the text,
        or, given a number, prints nothing and fails with it. Not there
        unless a test puts it: no other form of it is allowed."""
        shown = self.base / "page-output"
        shown.write_text(page if isinstance(page, str) else "")
        path = self.root / "opt/venvs/meepearl/bin/python"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "#!/bin/sh\n"
            f'echo "python $*" >> {shlex.quote(str(self.calls_log))}\n'
            'case "$*" in\n'
            '  "-I -m mariner.firewall page")'
            f" cat {shlex.quote(str(shown))};"
            f" exit {page if isinstance(page, int) else 0};;\n"
            '  *) echo "python: not the form allowed: $*" >&2; exit 98;;\n'
            "esac\n"
        )
        path.chmod(0o755)

    def _stub(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text(
            "#!/bin/sh\n"
            f'echo "{name} $*" >> {shlex.quote(str(self.calls_log))}\n'
            f"{body}\n"
        )
        path.chmod(0o755)

    def env(self, extra_env: dict[str, str] | None = None) -> dict[str, str]:
        """What the script is given: no variable of the real session, and a
        home of its own in the folder of the test, so that `~` is not the
        real one."""
        for name in ("PATH", "MEEPEARL_ROOT", "HOME"):
            if name in (extra_env or {}):
                raise AssertionError(f"{name} is the world's, not a test's to give")
        env = {
            "PATH": str(self.bin),
            "MEEPEARL_ROOT": str(self.root),
            "HOME": str(self.home),
            "LC_ALL": "C",
            **(extra_env or {}),
        }
        if pathlib.Path(env["HOME"]).resolve().parent != self.base.resolve():
            raise AssertionError(f"HOME {env['HOME']} is not in {self.base}")
        return env

    def _options(self, extra_env: dict[str, str] | None = None) -> dict[str, Any]:
        """How every run is started: no terminal on its input, and a session
        of its own (so none on its output or error either, nor from the one
        the tests are run in)."""
        return {
            "env": self.env(extra_env),
            "cwd": str(self.root),
            "stdin": subprocess.DEVNULL,
            "start_new_session": True,
            "capture_output": True,
            "text": True,
            "timeout": 20,
        }

    def run(
        self, *arguments: str, extra_env: dict[str, str] | None = None
    ) -> tuple[int, str, str]:
        # The guard that stands between the script and the real system.
        _check_test_root(self.root, self.base)
        done = subprocess.run(
            [_tool("bash"), str(SCRIPT), *arguments], **self._options(extra_env)
        )
        return done.returncode, done.stdout, done.stderr

    def run_usb(
        self, *arguments: str, extra_env: dict[str, str] | None = None
    ) -> tuple[int, str, str]:
        return self.run("--only", "usb", *arguments, extra_env=extra_env)

    def run_at_a_terminal(
        self,
        *arguments: str,
        typed: str = "",
        extra_env: dict[str, str] | None = None,
    ) -> tuple[int, str]:
        """The script with a terminal (a pty) for input, output and error, where
        `typed` is written before it starts and nothing is echoed back.
        Returns the exit status and what it wrote there."""
        return self._at_a_terminal(
            [_tool("bash"), str(SCRIPT), *arguments], typed, extra_env
        )

    def _at_a_terminal(
        self, command: list[str], typed: str, extra_env: dict[str, str] | None
    ) -> tuple[int, str]:
        _check_test_root(self.root, self.base)
        env = self.env(extra_env)
        master, slave = pty.openpty()
        try:
            attributes = termios.tcgetattr(slave)
            attributes[3] &= ~termios.ECHO
            termios.tcsetattr(slave, termios.TCSANOW, attributes)
            process = subprocess.Popen(
                command,
                env=env,
                cwd=str(self.root),
                stdin=slave,
                stdout=slave,
                stderr=slave,
                start_new_session=True,
            )
        except BaseException:
            os.close(master)
            os.close(slave)
            raise
        os.close(slave)
        chunks: list[bytes] = []
        try:
            os.write(master, typed.encode())
            deadline = time.monotonic() + 20
            while True:
                if time.monotonic() > deadline:
                    os.killpg(process.pid, signal.SIGKILL)
                    raise AssertionError("the script did not end in 20 seconds")
                ready, _, _ = select.select([master], [], [], 0.2)
                if not ready:
                    continue
                try:
                    data = os.read(master, 4096)
                except OSError:  # EIO: the other end is closed.
                    break
                if not data:
                    break
                chunks.append(data)
            status = process.wait(timeout=20)
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            os.close(master)
        return status, b"".join(chunks).decode().replace("\r\n", "\n")

    def calls(self) -> list[str]:
        return self.calls_log.read_text().splitlines()

    def forget_calls(self) -> None:
        self.calls_log.write_text("")

    def read(self, name: str) -> str:
        # Bytes, not read_text: it would turn CR LF into LF.
        return (self.root / name).read_bytes().decode()

    def exists(self, name: str) -> bool:
        return (self.root / name).exists()

    def snapshot(self) -> dict[str, bytes | None]:
        return {
            str(path.relative_to(self.root)): (
                path.read_bytes() if path.is_file() else None
            )
            for path in sorted(self.root.rglob("*"))
        }


class _ScriptTest(TestCase):
    # pyre-ignore[13]: set by the helper each test calls first
    world: _World

    def _run(
        self,
        *arguments: str,
        files: dict[str, str] | None = None,
        stubs: dict[str, int | str] | None = None,
        user: int = 0,
        env: dict[str, str] | None = None,
    ) -> tuple[int, str, str]:
        self.world = _World(RASPBERRY if files is None else files, stubs, user)
        self.addCleanup(remove_tree, self.world.base, True)
        only = () if "--only" in arguments else ("--only", "usb")
        return self.world.run(*only, *arguments, extra_env=env)

    def _pi_calls(self) -> list[str]:
        root = str(self.world.root)
        return [call.replace(root, "<root>") for call in self.world.calls()]


class RaspberryPiTest(_ScriptTest):
    def test_it_sets_up_a_raspberry_pi(self) -> None:
        status, stdout, _ = self._run()
        world = self.world
        expect(status).to_equal(0)
        # What is added comes after what the owner had, in this order.
        expect(world.read("boot/firmware/config.txt")).to_equal(
            CONFIG + "dtoverlay=dwc2\nenable_uart=1\n"
        )
        # The console on the serial port is taken out, and the module put
        # after rootwait.
        expect(world.read("boot/firmware/cmdline.txt")).to_equal(
            "console=tty1 root=PARTUUID=abcd-02 rootfstype=ext4"
            " fsck.repair=yes rootwait modules-load=dwc2 quiet\n"
        )
        # The owner can put back what was there.
        expect(world.read("boot/firmware/config.txt.meepearl.bak")).to_equal(CONFIG)
        expect(world.read("boot/firmware/cmdline.txt.meepearl.bak")).to_equal(CMDLINE)
        expect((world.root / "mnt" / "usb_share").is_dir()).to_equal(True)
        expect(world.exists("piusb.bin")).to_equal(True)
        expect(stdout.splitlines()[-1]).to_equal(
            "Reboot to apply the boot-time changes: sudo reboot"
        )

    def test_it_makes_the_drive_and_starts_the_service_in_this_order(self) -> None:
        self._run()
        expect(
            [
                call
                for call in self._pi_calls()
                if not call.startswith(("id", "systemctl is-", "systemctl list"))
            ]
        ).to_equal(
            [
                "sync -- <root>/boot/firmware/cmdline.txt.meepearl.tmp",
                "mv -f <root>/boot/firmware/cmdline.txt.meepearl.tmp"
                " <root>/boot/firmware/cmdline.txt",
                "sync ",
                "systemctl disable serial-getty@ttyS0.service",
                "systemctl stop serial-getty@ttyS0.service",
                "dd if=/dev/zero of=<root>/piusb.bin bs=1M count=2048 status=progress",
                "mkdosfs <root>/piusb.bin -F 32 -I",
                "systemctl enable meepearl-usb-gadget.service",
                "systemctl start meepearl-usb-gadget.service",
            ]
        )

    def test_a_second_run_changes_nothing(self) -> None:
        # Said to be safe to run again: it is what the owner does when not
        # sure the first one finished.
        self._run()
        world = self.world
        first = world.snapshot()
        world.forget_calls()
        status, stdout, _ = world.run_usb()
        expect(status).to_equal(0)
        expect(world.snapshot()).to_equal(first)
        # The backups are still the files as they were first.
        expect(world.read("boot/firmware/config.txt.meepearl.bak")).to_equal(CONFIG)
        expect(world.read("boot/firmware/cmdline.txt.meepearl.bak")).to_equal(CMDLINE)
        expect([c for c in world.calls() if c.startswith(("dd", "mkdosfs"))]).to_equal(
            []
        )
        expect("already present in config.txt: dtoverlay=dwc2" in stdout).to_equal(True)
        expect("modules-load=dwc2 already in cmdline.txt" in stdout).to_equal(True)
        expect("/piusb.bin already exists" in stdout).to_equal(True)

    def test_the_size_of_the_drive_can_be_given(self) -> None:
        self._run("--size", "512")
        expect(any("count=512 " in call for call in self.world.calls())).to_equal(True)

    def test_a_pi_3_model_a_is_put_in_peripheral_mode(self) -> None:
        # It cannot tell by itself, as the others can, which side it is on.
        self._run(files={**RASPBERRY, "proc/device-tree/model": PI_3A})
        expect(self.world.read("boot/firmware/config.txt")).to_equal(
            CONFIG + "dtoverlay=dwc2,dr_mode=peripheral\nenable_uart=1\n"
        )

    def test_the_older_layout_has_its_files_in_boot(self) -> None:
        files = {
            "proc/device-tree/model": PI_ZERO,
            "boot/config.txt": CONFIG,
            "boot/cmdline.txt": CMDLINE,
        }
        status, stdout, _ = self._run(files=files)
        expect(status).to_equal(0)
        expect(self.world.read("boot/config.txt")).to_equal(
            CONFIG + "dtoverlay=dwc2\nenable_uart=1\n"
        )
        expect(self.world.exists("boot/config.txt.meepearl.bak")).to_equal(True)
        expect("boot partition: /boot\n" in stdout).to_equal(True)

    def test_it_stops_when_there_is_no_config_txt(self) -> None:
        status, _, stderr = self._run(files={"proc/device-tree/model": PI_ZERO})
        expect(status).to_equal(1)
        expect(
            "cannot find config.txt under /boot or /boot/firmware" in stderr
        ).to_equal(True)
        expect(self.world.snapshot()).to_equal(
            {
                "proc": None,
                "proc/device-tree": None,
                "proc/device-tree/model": PI_ZERO.encode(),
            }
        )
        expect(self.world.calls()).to_equal(["id -u"])

    def test_the_module_goes_at_the_end_without_rootwait(self) -> None:
        cmdline = "console=tty1 root=PARTUUID=abcd-02 quiet\n"
        self._run(files={**RASPBERRY, "boot/firmware/cmdline.txt": cmdline})
        expect(self.world.read("boot/firmware/cmdline.txt")).to_equal(
            "console=tty1 root=PARTUUID=abcd-02 quiet modules-load=dwc2\n"
        )


TYPED = "correct horse battery\ncorrect horse battery\n"
SECRET = "correct horse battery"
FOLDER = "<root>/var/lib/meepearl"
ENABLE = "systemctl enable --now meepearl.service"
INSTALL = f"install -d -o meepearl -g meepearl -m 0700 {FOLDER}"


class PasswordTest(_ScriptTest):
    """The part that asks for Meepearl's password and starts it."""

    def _world(
        self,
        files: dict[str, str] | None = None,
        stubs: Mapping[str, int | str] | None = None,
    ) -> "_World":
        self.world = _World(RASPBERRY if files is None else files, stubs)
        self.addCleanup(remove_tree, self.world.base, True)
        self.world.page_says()
        return self.world

    def _changes(self) -> list[str]:
        return [
            call
            for call in self._pi_calls()
            if not call.startswith(
                ("id", "getent", "hostname", "python", "systemctl list")
            )
        ]

    def _nothing_was_changed(
        self, world: "_World", before: dict[str, bytes | None]
    ) -> None:
        expect(world.snapshot()).to_equal(before)
        expect(
            [c for c in world.calls() if not c.startswith(("id", "getent"))]
        ).to_equal([])

    def test_an_unknown_part_is_refused(self) -> None:
        for arguments in (("--only", "frob"), ("--only",), ("--only", "")):
            status, stdout, stderr = self._run(*arguments)
            expect((arguments, status)).to_equal((arguments, 1))
            expect((arguments, "unknown part" in stderr)).to_equal((arguments, True))
            expect((arguments, "Usage:" in stdout)).to_equal((arguments, True))
            expect((arguments, self.world.calls())).to_equal((arguments, []))

    def test_only_is_given_once(self) -> None:
        status, stdout, stderr = self._run("--only", "usb", "--only", "password")
        expect(status).to_equal(1)
        expect("--only is given once" in stderr).to_equal(True)
        expect("Usage:" in stdout).to_equal(True)
        expect(self.world.calls()).to_equal([])

    def test_without_a_terminal_it_refuses_before_changing_anything(self) -> None:
        world = self._world()
        before = world.snapshot()
        status, stdout, stderr = world.run()
        expect(status).to_equal(1)
        expect(REFUSED_WITHOUT_A_TERMINAL in stderr).to_equal(True)
        self._nothing_was_changed(world, before)
        expect(stdout).to_equal("")

    def test_the_usage_says_when_a_command_given_to_ssh_needs_t(self) -> None:
        status, stdout, _ = self._run("--help")
        expect(status).to_equal(0)
        expect(
            "That needs a terminal (when the command is given to ssh, add -t)."
            in " ".join(stdout.split())
        ).to_equal(True)
        expect("use ssh -t" in stdout).to_equal(False)
        for line in stdout.splitlines():
            if "terminal" in line or "add -t" in line:
                expect((line, len(line) <= 80)).to_equal((line, True))

    def test_the_whole_usage_fits_in_80_columns_and_keeps_raspberry_pi_whole(
        self,
    ) -> None:
        status, stdout, _ = self._run("--help")
        expect(status).to_equal(0)
        for line in stdout.splitlines():
            expect((line, len(line) <= 80)).to_equal((line, True))
        expect("Raspberry\nPi" in stdout).to_equal(False)

    def test_a_link_named_password_counts_as_a_password(self) -> None:
        # What the server sees is anything of that name, a dangling link too.
        world = self._world()
        (world.root / "var" / "lib" / "meepearl").mkdir(parents=True)
        (world.root / "var/lib/meepearl/password").symlink_to(world.base / "nowhere")
        status, stdout, _ = world.run("--only", "password")
        expect(status).to_equal(0)
        expect(self._changes()).to_equal([ENABLE])
        expect("To change it: sudo meepearl set-password" in stdout).to_equal(True)
        expect(
            [c for c in world.calls() if c.startswith("meepearl set-password")]
        ).to_equal([])

    def test_force_does_not_get_past_the_terminal(self) -> None:
        world = self._world()
        before = world.snapshot()
        status, stdout, stderr = world.run("--force", "--only", "password")
        expect(status).to_equal(1)
        expect(REFUSED_WITHOUT_A_TERMINAL in stderr).to_equal(True)
        self._nothing_was_changed(world, before)
        expect(stdout).to_equal("")

    def test_force_does_not_get_past_the_account(self) -> None:
        world = self._world(stubs={"uid": 1001})
        before = world.snapshot()
        status, _, stderr = world.run("--force")
        expect(status).to_equal(1)
        expect(MOVE_THE_ACCOUNT in " ".join(stderr.split())).to_equal(True)
        self._nothing_was_changed(world, before)

    def test_it_asks_for_the_password_then_starts_mariner(self) -> None:
        world = self._world()
        status, output = world.run_at_a_terminal("--only", "password", typed=TYPED)
        expect(status).to_equal(0)
        expect(self._changes()).to_equal([INSTALL, "meepearl set-password", ENABLE])
        expect(world.read("var/lib/meepearl/password")).to_equal(SECRET + "\n")
        expect(
            "Choose Meepearl's password: at least 14 characters, typed twice, "
            "not shown." in output
        ).to_equal(True)
        expect(
            "Meepearl is running: open https://testpi.local:5443/ from a computer or"
            " phone on this network (the browser warns once about the"
            " certificate) and sign in with the password you chose." in output
        ).to_equal(True)
        # What was typed is nowhere but in the file Meepearl keeps it in.
        expect(SECRET in output).to_equal(False)
        expect(SECRET in world.calls_log.read_text()).to_equal(False)
        for path in world.root.rglob("*"):
            if path.is_file() and path != world.root / "var/lib/meepearl/password":
                expect((str(path), SECRET.encode() in path.read_bytes())).to_equal(
                    (str(path), False)
                )

    def test_nothing_is_started_when_no_password_was_chosen(self) -> None:
        for code in (1, 130):
            world = self._world()
            (world.base / "meepearl-exit").write_text(f"{code}\n")
            status, output = world.run_at_a_terminal("--only", "password", typed=TYPED)
            expect((code, status)).to_equal((code, 1))
            expect(
                "No password was chosen: Meepearl was not started."
                " Run: sudo meepearl-setup-pi --only password" in output
            ).to_equal(True)
            expect(
                [c for c in world.calls() if c.startswith("systemctl enable")]
            ).to_equal([])
            expect(world.exists("var/lib/meepearl/password")).to_equal(False)

    def test_two_different_passwords_start_nothing(self) -> None:
        world = self._world()
        status, output = world.run_at_a_terminal(
            "--only", "password", typed="aaaaaaaaaaaaaaa\nbbbbbbbbbbbbbbb\n"
        )
        expect(status).to_equal(1)
        expect("do not match" in output).to_equal(True)
        expect("No password was chosen" in output).to_equal(True)
        expect([c for c in world.calls() if c.startswith("systemctl enable")]).to_equal(
            []
        )

    def test_a_password_already_chosen_is_not_asked_again(self) -> None:
        world = self._world({**RASPBERRY, "var/lib/meepearl/password": "kept\n"})
        status, stdout, _ = world.run("--only", "password")
        expect(status).to_equal(0)
        expect(self._changes()).to_equal([ENABLE])
        expect("To change it: sudo meepearl set-password" in stdout).to_equal(True)
        expect(world.read("var/lib/meepearl/password")).to_equal("kept\n")
        expect("Meepearl is running" in stdout).to_equal(True)

    def test_an_existing_folder_is_left_alone(self) -> None:
        world = self._world({**RASPBERRY, "var/lib/meepearl/other": ""})
        status, _ = world.run_at_a_terminal("--only", "password", typed=TYPED)
        expect(status).to_equal(0)
        expect(self._changes()).to_equal(["meepearl set-password", ENABLE])

    def test_a_link_where_the_folder_goes_is_left_alone_and_nothing_starts(
        self,
    ) -> None:
        world = self._world()
        (world.root / "var" / "lib").mkdir(parents=True)
        (world.root / "var" / "lib" / "meepearl").symlink_to(world.base / "nowhere")
        status, _ = world.run_at_a_terminal("--only", "password", typed=TYPED)
        expect(status).to_equal(1)
        expect(self._changes()).to_equal(["meepearl set-password"])
        expect((world.base / "nowhere").exists()).to_equal(False)

    def test_a_dry_run_asks_nothing_and_needs_no_terminal(self) -> None:
        for arguments in (("--dry-run", "--only", "password"), ("--dry-run",)):
            world = self._world()
            before = world.snapshot()
            status, stdout, _ = world.run(*arguments)
            expect((arguments, status)).to_equal((arguments, 0))
            root = str(world.root)
            for line in (
                "[dry-run] install -d -o meepearl -g meepearl -m 0700"
                f" {root}/var/lib/meepearl",
                "[dry-run] meepearl set-password",
                "[dry-run] systemctl enable --now meepearl.service",
            ):
                expect((arguments, line in stdout.splitlines())).to_equal(
                    (arguments, True)
                )
            expect((arguments, stdout.splitlines()[-1])).to_equal(
                (arguments, "Dry run: nothing was changed.")
            )
            expect(world.snapshot()).to_equal(before)
            expect(
                [
                    c
                    for c in world.calls()
                    if c.startswith(("meepearl", "install", "dd"))
                ]
            ).to_equal([])
            expect([c for c in world.calls() if "enable --now" in c]).to_equal([])
            # Nor does it need the name of the machine: it is not given.
            expect([c for c in world.calls() if c.startswith("hostname")]).to_equal([])
            # Nor the word that says the port of the page: nothing was started.
            expect([c for c in world.calls() if c.startswith("python")]).to_equal([])
            expect("5443" in stdout or "5050" in stdout).to_equal(False)

    def test_a_dry_run_needs_no_systemd(self) -> None:
        world = self._world(stubs={"meepearl-unit": 1})
        status, _, _ = world.run("--dry-run", "--only", "password")
        expect(status).to_equal(0)
        expect([c for c in world.calls() if c.startswith("systemctl list")]).to_equal(
            []
        )

    def test_an_account_someone_signs_in_with_is_refused(self) -> None:
        for uid in (0, 1000, 1001):
            world = self._world(stubs={"uid": uid})
            before = world.snapshot()
            status, _, stderr = world.run()
            expect((uid, status)).to_equal((uid, 1))
            said = " ".join(stderr.split())
            expect(
                (
                    uid,
                    MOVE_THE_ACCOUNT in said,
                )
            ).to_equal((uid, True))
            for word in ("usermod", "groupmod", "sudoers", "--reinstall"):
                expect((uid, word in stderr)).to_equal((uid, False))
            # The message's own lines: the one saying where the script works
            # is as long as the temporary folder is.
            for line in stderr.splitlines():
                if not line.startswith("[meepearl-setup] "):
                    expect((uid, line, len(line) <= 80)).to_equal((uid, line, True))
            self._nothing_was_changed(world, before)
        for uid in (1, 999):
            world = self._world(stubs={"uid": uid})
            status, _ = world.run_at_a_terminal("--only", "password", typed=TYPED)
            expect((uid, status)).to_equal((uid, 0))

    def test_without_the_package_it_says_to_install_it(self) -> None:
        for stubs in (
            {"no-meepearl": 1},
            {"passwd": 2},
            {"no-meepearl": 1, "passwd": 2},
        ):
            world = self._world(stubs=stubs)
            before = world.snapshot()
            status, _, stderr = world.run("--only", "password")
            expect((stubs, status)).to_equal((stubs, 1))
            expect((stubs, "Install the meepearl package first." in stderr)).to_equal(
                (stubs, True)
            )
            self._nothing_was_changed(world, before)

    def test_the_usb_part_alone_needs_neither_terminal_nor_package(self) -> None:
        world = self._world(stubs={"no-meepearl": 1, "passwd": 2})
        status, stdout, _ = world.run("--only", "usb")
        expect(status).to_equal(0)
        expect(world.exists("piusb.bin")).to_equal(True)
        expect(stdout.splitlines()[-1]).to_equal(
            "Reboot to apply the boot-time changes: sudo reboot"
        )
        expect(
            [c for c in world.calls() if c.startswith(("getent passwd", "meepearl"))]
        ).to_equal([])

    def test_the_password_part_alone_does_not_look_at_the_platform(self) -> None:
        world = self._world(files={})
        status, _ = world.run_at_a_terminal("--only", "password", typed=TYPED)
        expect(status).to_equal(0)
        expect(world.exists("piusb.bin")).to_equal(False)
        expect([c for c in world.calls() if c.startswith(("dd", "mkdosfs"))]).to_equal(
            []
        )

    def test_a_unit_that_is_missing_says_to_reinstall(self) -> None:
        world = self._world(stubs={"meepearl-unit": 1})
        status, output = world.run_at_a_terminal("--only", "password", typed=TYPED)
        expect(status).to_equal(1)
        expect("reinstall meepearl" in output).to_equal(True)
        expect([c for c in world.calls() if c.startswith("systemctl enable")]).to_equal(
            []
        )

    def test_without_a_name_for_the_machine_it_says_so_and_goes_on(self) -> None:
        for stubs in ({"hostname": 1}, {"hostname": "empty"}):
            world = self._world(stubs=stubs)
            status, output = world.run_at_a_terminal(typed=TYPED)
            expect((stubs, status)).to_equal((stubs, 0))
            lines = output.splitlines()
            running = [line for line in lines if "Meepearl is running" in line]
            expect((stubs, len(running))).to_equal((stubs, 1))
            expect((stubs, "http://" in output)).to_equal((stubs, False))
            expect(
                (
                    stubs,
                    " ".join(output.split()).count(
                        "Meepearl is running: open its page from a computer or phone"
                        " on this network (port 5443, over HTTPS; the browser"
                        " warns once about the certificate) and sign in with the"
                        " password you chose."
                    ),
                )
            ).to_equal((stubs, 1))
            expect((stubs, lines[-1])).to_equal(
                (stubs, "Reboot to apply the boot-time changes: sudo reboot")
            )

    def test_a_fully_qualified_name_gives_the_short_name_in_the_address(self) -> None:
        world = self._world(stubs={"hostname": "fqdn"})
        status, output = world.run_at_a_terminal(typed=TYPED)
        expect(status).to_equal(0)
        expect("https://testpi.local:5443/" in output).to_equal(True)
        expect("example.org" in output).to_equal(False)

    def test_a_full_run_ends_with_the_address_then_the_reboot(self) -> None:
        world = self._world()
        status, output = world.run_at_a_terminal(typed=TYPED)
        expect(status).to_equal(0)
        lines = output.splitlines()
        address = [
            i for i, line in enumerate(lines) if "https://testpi.local:5443/" in line
        ]
        expect(len(address)).to_equal(1)
        expect(lines[-1]).to_equal("Reboot to apply the boot-time changes: sudo reboot")
        expect(address[0] < len(lines) - 1).to_equal(True)
        calls = self._pi_calls()
        drive = next(i for i, c in enumerate(calls) if c.startswith("dd "))
        expect(
            drive < calls.index(INSTALL) < calls.index("meepearl set-password")
        ).to_equal(True)
        expect(calls.index("meepearl set-password") < calls.index(ENABLE)).to_equal(
            True
        )
        expect(world.read("var/lib/meepearl/password")).to_equal(SECRET + "\n")

    def _says(
        self, page: "str | int", stubs: Mapping[str, int | str] | None = None
    ) -> tuple[int, str, str]:
        world = self._world(stubs=stubs)
        # "@BASE@" stands for this test's own folder: a payload that is run
        # writes there, where the check below looks.
        world.page_says(
            page.replace("@BASE@", shlex.quote(str(world.base)))
            if isinstance(page, str)
            else page
        )
        status, output = world.run_at_a_terminal("--only", "password", typed=TYPED)
        # Fresh folder, so absent before: a payload the script ran leaves it here.
        expect((world.base / "pwned").exists()).to_equal(False)
        lines = output.splitlines()
        running = [line for line in lines if line.startswith("Meepearl is running")]
        expect(len(running)).to_equal(1)
        return status, running[0], output

    def test_the_address_is_the_one_the_settings_give(self) -> None:
        for page, said in (
            (
                "https 5443\n",
                "Meepearl is running: open https://testpi.local:5443/ from a"
                " computer or phone on this network (the browser warns once"
                " about the certificate) and sign in with the password you chose.",
            ),
            (
                "https 65535\n",
                "Meepearl is running: open https://testpi.local:65535/ from a"
                " computer or phone on this network (the browser warns once"
                " about the certificate) and sign in with the password you chose.",
            ),
            (
                "https 8443\n",
                "Meepearl is running: open https://testpi.local:8443/ from a"
                " computer or phone on this network (the browser warns once"
                " about the certificate) and sign in with the password you chose.",
            ),
            (
                "http 5000\n",
                "Meepearl is running: open http://testpi.local:5000/ from a"
                " computer or phone on this network and sign in with the"
                " password you chose.",
            ),
        ):
            status, running, output = self._says(page)
            expect((page, status, running)).to_equal((page, 0, said))
            expect(("5050" in output, "5050")).to_equal((False, "5050"))
            expect(
                self.world.calls().count("python -I -m mariner.firewall page")
            ).to_equal(1)

    def test_without_a_name_the_port_and_the_scheme_are_still_said(self) -> None:
        for page, said in (
            (
                "https 5443\n",
                "Meepearl is running: open its page from a computer or phone on"
                " this network (port 5443, over HTTPS; the browser warns once"
                " about the certificate) and sign in with the password you chose.",
            ),
            (
                "http 5000\n",
                "Meepearl is running: open its page from a computer or phone on"
                " this network (port 5000) and sign in with the password you"
                " chose.",
            ),
        ):
            status, running, _ = self._says(page, {"hostname": 1})
            expect((page, status, running)).to_equal((page, 0, said))

    def test_when_the_port_cannot_be_learnt_none_is_said_and_it_still_succeeds(
        self,
    ) -> None:
        said = (
            "Meepearl is running: open its page from a computer or phone on this"
            ' network (its address is given under "Where the page is" in the'
            " HTTPS page of the documentation) and sign in with the password"
            " you chose."
        )
        for page in (
            1,
            "",
            "\n",
            "https 5443; rm -rf /\n",
            "https 5443\nhttp 5000\n",
            "ftp 21\n",
            "https\n",
            "https 0x1F\n",
            "https 5443 \n",
            "https 0\n",
            "https 65536\n",
            "https 05443\n",
            "https 99999999999999999999\n",
            "https\t5443\n",
            "https 5443\t\n",
            "https 5443\r\n",
            "HTTPS 5443\n",
            "$(:>@BASE@/pwned) 80\n",
            "https $(:>@BASE@/pwned)\n",
        ):
            for stubs in (None, {"hostname": 1}):
                status, running, output = self._says(page, stubs)
                expect((page, status)).to_equal((page, 0))
                expect((page, running)).to_equal((page, said))
                for part in ("5443", "5000", "http://", "https://", "rm -rf"):
                    expect((page, part, part in output)).to_equal((page, part, False))
                expect(
                    self.world.calls().count("python -I -m mariner.firewall page")
                ).to_equal(1)
                expect(self.world.calls()[-1].startswith("rm ")).to_equal(False)
                expect(output.splitlines()[-1]).to_equal(running)

    def test_without_the_stand_in_at_all_none_is_said_either(self) -> None:
        world = self._world()
        (world.root / "opt/venvs/meepearl/bin/python").unlink()
        status, output = world.run_at_a_terminal("--only", "password", typed=TYPED)
        expect(status).to_equal(0)
        expect("Where the page is" in output).to_equal(True)
        expect("http://" in output).to_equal(False)


class DryRunTest(_ScriptTest):
    def test_it_changes_nothing_when_asked_to_only_say(self) -> None:
        world = _World(RASPBERRY)
        self.addCleanup(remove_tree, world.base, True)
        before = world.snapshot()
        status, stdout, _ = world.run_usb("--dry-run")
        expect(status).to_equal(0)
        expect(world.snapshot()).to_equal(before)
        expect(world.exists("boot/firmware/config.txt.meepearl.bak")).to_equal(False)
        changing = (
            "dd",
            "mkdosfs",
            "systemctl disable",
            "systemctl stop",
            "systemctl enable",
            "systemctl start",
            "mv",
            "sync",
        )
        expect([c for c in world.calls() if c.startswith(changing)]).to_equal([])
        expect(stdout.count("[dry-run]") > 3).to_equal(True)
        expect("[dry-run] append to" in stdout).to_equal(True)
        expect("[dry-run] dd if=/dev/zero of=" in stdout).to_equal(True)

    def test_it_says_what_it_would_do_to_the_armbian_files(self) -> None:
        status, stdout, _ = self._run("--dry-run", files=ARMBIAN_SYSTEM)
        before = self.world.snapshot()
        expect(status).to_equal(0)
        expect("[dry-run] sed -i -E" in stdout).to_equal(True)
        expect(before["etc/fstab"]).to_equal(FSTAB.encode())
        expect(self.world.exists("etc/fstab.meepearl.bak")).to_equal(False)

    def test_an_unknown_system_is_refused(self) -> None:
        status, _, stderr = self._run(files={})
        expect(status).to_equal(1)
        expect("unsupported platform" in stderr).to_equal(True)
        expect(self.world.calls()).to_equal(["id -u"])

    def test_it_goes_on_with_force_as_if_a_raspberry_pi(self) -> None:
        files = {
            "boot/firmware/config.txt": CONFIG,
            "boot/firmware/cmdline.txt": CMDLINE,
        }
        status, stdout, _ = self._run("--force", files=files)
        expect(status).to_equal(0)
        expect("treating as Raspberry Pi" in stdout).to_equal(True)
        expect(self.world.read("boot/firmware/config.txt")).to_equal(
            CONFIG + "dtoverlay=dwc2\nenable_uart=1\n"
        )

    def test_it_wants_to_be_root(self) -> None:
        status, _, stderr = self._run(user=1000)
        expect(status).to_equal(1)
        expect("must be run as root" in stderr).to_equal(True)
        expect(self.world.calls()).to_equal(["id -u"])
        expect(self.world.read("boot/firmware/config.txt")).to_equal(CONFIG)

    def test_help_says_how_it_is_used(self) -> None:
        status, stdout, _ = self._run("--help")
        expect(status).to_equal(0)
        expect(
            "Usage:\n  sudo meepearl-setup-pi [--size MB] [--dry-run] [--force]"
            in stdout
        ).to_equal(True)
        expect(self.world.calls()).to_equal([])

    def test_an_option_it_does_not_know_is_refused(self) -> None:
        status, stdout, stderr = self._run("--frobnicate")
        expect(status).to_equal(1)
        expect("unknown option: --frobnicate\n" in stderr).to_equal(True)
        expect("Usage:" in stdout).to_equal(True)


class ArmbianTest(_ScriptTest):
    def _armbian(
        self, *arguments: str, stubs: dict[str, int | str] | None = None
    ) -> tuple[int, str, str]:
        return self._run(*arguments, files=ARMBIAN_SYSTEM, stubs=stubs)

    def test_it_sets_up_an_armbian_board(self) -> None:
        status, _, _ = self._armbian()
        world = self.world
        expect(status).to_equal(0)
        expect(world.read("boot/armbianEnv.txt")).to_equal(
            "overlays=usbhost2 dwc2\nextraargs=quiet modules-load=dwc2\n"
            "console=display\n"
        )
        # The real paths, not the folder of the test: the system reads them
        # when it starts.
        expect(world.read("etc/fstab")).to_equal(FSTAB + FSTAB_LINE)
        expect(world.read("boot/armbianEnv.txt.meepearl.bak")).to_equal(ARMBIAN_ENV)
        expect(world.read("etc/fstab.meepearl.bak")).to_equal(FSTAB)

    def test_a_second_run_changes_nothing(self) -> None:
        self._armbian()
        world = self.world
        first = world.snapshot()
        status, stdout, _ = world.run_usb()
        expect(status).to_equal(0)
        expect(world.snapshot()).to_equal(first)
        expect("fstab entry for /piusb.bin already present" in stdout).to_equal(True)

    def test_it_adds_a_line_for_a_key_the_file_does_not_have(self) -> None:
        env = "console=display\n"
        self._run(files={**ARMBIAN_SYSTEM, "boot/armbianEnv.txt": env})
        expect(self.world.read("boot/armbianEnv.txt")).to_equal(
            "console=display\noverlays=dwc2\nextraargs=modules-load=dwc2\n"
        )

    def test_without_the_group_it_leaves_fstab_alone(self) -> None:
        status, stdout, _ = self._armbian(stubs={"getent": 2})
        expect(status).to_equal(0)
        expect("meepearl group not found" in stdout).to_equal(True)
        expect(self.world.read("etc/fstab")).to_equal(FSTAB)
        expect(self.world.exists("etc/fstab.meepearl.bak")).to_equal(False)


class TestOnlyRootTest(_ScriptTest):
    def test_the_test_root_is_refused_under_sudo(self) -> None:
        # Under sudo the variable would come from whoever typed the command.
        world = _World(RASPBERRY)
        self.addCleanup(remove_tree, world.base, True)
        before = world.snapshot()
        status, stdout, stderr = world.run(extra_env={"SUDO_USER": "x"})
        expect((status, stdout)).to_equal((1, ""))
        expect(stderr).to_equal("MEEPEARL_ROOT is for tests only\n")
        expect(world.calls()).to_equal([])
        expect(world.snapshot()).to_equal(before)

    def test_it_says_where_it_works_when_given_a_root(self) -> None:
        _, _, stderr = self._run()
        expect(stderr).to_equal(f"[meepearl-setup] working under {self.world.root}\n")


class SizeOptionTest(_ScriptTest):
    def test_a_size_that_is_not_a_whole_number_of_megabytes_is_refused(self) -> None:
        for arguments in (
            ("--size",),
            ("--size", "abc"),
            ("--size", "0"),
            ("--size", "-5"),
            ("--size", "1.5"),
            ("--size", "012"),
            ("--size", ""),
            ("--size", "10 --force"),
        ):
            world = _World(RASPBERRY)
            self.addCleanup(remove_tree, world.base, True)
            before = world.snapshot()
            status, stdout, stderr = world.run(*arguments)
            expect((arguments, status)).to_equal((arguments, 1))
            # Said before the usage, on stderr.
            expect((arguments, stderr.splitlines()[-1])).to_equal(
                (arguments, "--size takes a whole number of megabytes")
            )
            expect((arguments, "Usage:" in stdout)).to_equal((arguments, True))
            expect((arguments, world.calls())).to_equal((arguments, []))
            expect((arguments, world.snapshot())).to_equal((arguments, before))

    def test_a_whole_number_of_megabytes_is_taken(self) -> None:
        status, _, _ = self._run("--size", "1")
        expect(status).to_equal(0)
        expect(any("count=1 " in call for call in self.world.calls())).to_equal(True)


class DryRunBackupTest(_ScriptTest):
    def test_it_does_not_say_a_copy_was_made_when_none_was(self) -> None:
        _, stdout, _ = self._run("--dry-run")
        root = self.world.root
        expect(f"would back up {root}/boot/firmware/config.txt" in stdout).to_equal(
            True
        )
        expect("backed up" in stdout).to_equal(False)

    def test_it_says_a_copy_was_made_when_it_was(self) -> None:
        _, stdout, _ = self._run()
        cfg = f"{self.world.root}/boot/firmware/config.txt"
        expect(
            f"[meepearl-setup] backed up {cfg} -> {cfg}.meepearl.bak\n" in stdout
        ).to_equal(True)
        expect("would back up" in stdout).to_equal(False)


class CmdlineTest(_ScriptTest):
    def test_it_is_replaced_in_one_step(self) -> None:
        # A power cut half way through a write in place leaves an empty file,
        # and a Pi that no longer starts.
        status, _, _ = self._run()
        expect(status).to_equal(0)
        expect(self.world.exists("boot/firmware/cmdline.txt.meepearl.tmp")).to_equal(
            False
        )
        cmdline = "<root>/boot/firmware/cmdline.txt"
        move = f"mv -f {cmdline}.meepearl.tmp {cmdline}"
        calls = self._pi_calls()
        expect(calls.count(move)).to_equal(1)
        # The new content is on the card before the name changes, and the
        # disk is told again to write what was moved.
        expect(calls[calls.index(move) - 1]).to_equal(f"sync -- {cmdline}.meepearl.tmp")
        expect(calls[calls.index(move) + 1]).to_equal("sync ")

    def test_a_dry_run_leaves_it_and_writes_no_other_file(self) -> None:
        status, stdout, _ = self._run("--dry-run")
        expect(status).to_equal(0)
        expect(self.world.read("boot/firmware/cmdline.txt")).to_equal(CMDLINE)
        expect(self.world.exists("boot/firmware/cmdline.txt.meepearl.tmp")).to_equal(
            False
        )
        cmdline = f"{self.world.root}/boot/firmware/cmdline.txt"
        steps = [
            f"[dry-run] sync -- {cmdline}.meepearl.tmp",
            f"[dry-run] mv -f {cmdline}.meepearl.tmp {cmdline}",
            "[dry-run] sync",
        ]
        lines = stdout.splitlines()
        expect([line for line in lines if line in steps]).to_equal(steps)
        expect(
            [c for c in self.world.calls() if c.startswith(("mv", "sync"))]
        ).to_equal([])

    def test_the_first_word_is_taken_out_and_no_space_is_left(self) -> None:
        # Else a script that did nothing would pass: the word is gone, and
        # what is now first starts the file.
        self._run()
        text = self.world.read("boot/firmware/cmdline.txt")
        expect("serial0" in text).to_equal(False)
        expect(text.startswith("console=tty1 root=")).to_equal(True)
        cmdline = "console=serial0,115200 root=/dev/sda2 rootwait quiet\n"
        self._run(files={**RASPBERRY, "boot/firmware/cmdline.txt": cmdline})
        expect(self.world.read("boot/firmware/cmdline.txt")).to_equal(
            "root=/dev/sda2 rootwait modules-load=dwc2 quiet\n"
        )

    def test_a_console_in_the_middle_is_taken_out_with_one_space(self) -> None:
        cmdline = "root=/dev/sda2 console=serial0,115200 rootwait quiet\n"
        self._run(files={**RASPBERRY, "boot/firmware/cmdline.txt": cmdline})
        expect(self.world.read("boot/firmware/cmdline.txt")).to_equal(
            "root=/dev/sda2 rootwait modules-load=dwc2 quiet\n"
        )


class ConfigSectionTest(_ScriptTest):
    def _config(self, text: str, *arguments: str) -> str:
        self._run(*arguments, files={**RASPBERRY, "boot/firmware/config.txt": text})
        return self.world.read("boot/firmware/config.txt")

    def test_the_lines_are_for_every_board_after_a_section_for_one_model(self) -> None:
        text = CONFIG + "[cm4]\notg_mode=1\n"
        expect(self._config(text)).to_equal(
            text + "[all]\ndtoverlay=dwc2\nenable_uart=1\n"
        )

    def test_no_second_all_after_an_all(self) -> None:
        text = CONFIG + "[pi4]\nx=1\n[all]\ny=2\n"
        expect(self._config(text)).to_equal(text + "dtoverlay=dwc2\nenable_uart=1\n")

    def test_no_all_when_there_is_no_section(self) -> None:
        expect(self._config(CONFIG)).to_equal(
            CONFIG + "dtoverlay=dwc2\nenable_uart=1\n"
        )

    def test_a_second_run_adds_nothing(self) -> None:
        self._run(files={**RASPBERRY, "boot/firmware/config.txt": CONFIG + "[cm4]\n"})
        first = self.world.snapshot()
        status, _, _ = self.world.run_usb()
        expect(status).to_equal(0)
        expect(self.world.snapshot()).to_equal(first)
        expect(self.world.read("boot/firmware/config.txt").count("[all]")).to_equal(1)

    def test_a_line_found_only_for_another_model_does_not_count(self) -> None:
        text = CONFIG + "[pi4]\ndtoverlay=dwc2\n"
        expect(self._config(text)).to_equal(
            text + "[all]\ndtoverlay=dwc2\nenable_uart=1\n"
        )

    def test_a_line_found_before_any_section_counts(self) -> None:
        text = CONFIG + "dtoverlay=dwc2\n[pi4]\nx=1\n"
        expect(self._config(text)).to_equal(text + "[all]\nenable_uart=1\n")

    def test_a_line_found_after_an_all_counts(self) -> None:
        text = CONFIG + "[pi4]\nx=1\n[all]\nenable_uart=1\n[cm4]\ny=2\n"
        expect(self._config(text)).to_equal(text + "[all]\ndtoverlay=dwc2\n")

    def test_a_dry_run_says_all_once(self) -> None:
        _, stdout, _ = self._run(
            "--dry-run",
            files={**RASPBERRY, "boot/firmware/config.txt": CONFIG + "[cm4]\n"},
        )
        expect(stdout.count("append to ") >= 3).to_equal(True)
        expect(stdout.count("config.txt: [all]\n")).to_equal(1)
        expect(self.world.read("boot/firmware/config.txt")).to_equal(CONFIG + "[cm4]\n")


class LastLineWithoutNewlineTest(_ScriptTest):
    """A file saved by an editor that does not end it with a newline."""

    def _config(self, text: str) -> str:
        self._run(files={**RASPBERRY, "boot/firmware/config.txt": text})
        return self.world.read("boot/firmware/config.txt")

    def _second_run_changes_nothing(self) -> None:
        first = self.world.snapshot()
        status, _, _ = self.world.run_usb()
        expect(status).to_equal(0)
        expect(self.world.snapshot()).to_equal(first)

    def test_what_is_added_starts_a_line_after_a_section(self) -> None:
        # [all] itself was glued to the last line of the owner: "x=1[all]".
        expect(self._config("[cm5]\nx=1")).to_equal(
            "[cm5]\nx=1\n[all]\ndtoverlay=dwc2\nenable_uart=1\n"
        )
        self._second_run_changes_nothing()

    def test_what_is_added_starts_a_line_when_there_is_no_section(self) -> None:
        expect(self._config("arm_64bit=1")).to_equal(
            "arm_64bit=1\ndtoverlay=dwc2\nenable_uart=1\n"
        )
        self._second_run_changes_nothing()

    def test_an_empty_file_gets_no_blank_line_in_front(self) -> None:
        expect(self._config("")).to_equal("dtoverlay=dwc2\nenable_uart=1\n")
        self._second_run_changes_nothing()

    def test_a_file_that_ends_with_a_newline_gets_no_blank_line(self) -> None:
        expect(self._config("arm_64bit=1\n")).to_equal(
            "arm_64bit=1\ndtoverlay=dwc2\nenable_uart=1\n"
        )

    def test_the_owner_keeps_the_last_line_in_the_backup_as_it_was(self) -> None:
        self._config("arm_64bit=1")
        expect(self.world.read("boot/firmware/config.txt.meepearl.bak")).to_equal(
            "arm_64bit=1"
        )

    def test_the_fstab_entry_is_on_a_line_of_its_own(self) -> None:
        fstab = FSTAB.rstrip("\n")
        self._run(files={**ARMBIAN_SYSTEM, "etc/fstab": fstab})
        expect(self.world.read("etc/fstab")).to_equal(fstab + "\n" + FSTAB_LINE)
        self._second_run_changes_nothing()

    def test_the_armbian_key_is_on_a_line_of_its_own(self) -> None:
        self._run(files={**ARMBIAN_SYSTEM, "boot/armbianEnv.txt": "console=display"})
        expect(self.world.read("boot/armbianEnv.txt")).to_equal(
            "console=display\noverlays=dwc2\nextraargs=modules-load=dwc2\n"
        )
        self._second_run_changes_nothing()


class WindowsLineEndingsTest(_ScriptTest):
    """A boot partition edited from Windows: lines end with CR LF, and a
    header may have a blank or a comment after it."""

    def _config(self, text: str) -> str:
        self._run(files={**RASPBERRY, "boot/firmware/config.txt": text})
        return self.world.read("boot/firmware/config.txt")

    def _second_run_changes_nothing(self) -> None:
        first = self.world.snapshot()
        status, _, _ = self.world.run_usb()
        expect(status).to_equal(0)
        expect(self.world.snapshot()).to_equal(first)

    def test_the_lines_it_would_add_are_found_with_a_cr_in_the_file(self) -> None:
        text = "arm_64bit=1\r\n[all]\r\ndtoverlay=dwc2\r\nenable_uart=1\r\n"
        expect(self._config(text)).to_equal(text)
        expect(self.world.exists("boot/firmware/config.txt.meepearl.bak")).to_equal(
            False
        )
        self._second_run_changes_nothing()

    def test_a_cr_before_the_end_of_the_file_does_not_hide_a_line(self) -> None:
        text = "arm_64bit=1\r\n[all]\r\ndtoverlay=dwc2\r\nenable_uart=1"
        expect(self._config(text)).to_equal(text)

    def test_all_is_added_once_after_a_section_with_a_cr(self) -> None:
        text = "arm_64bit=1\r\n[cm4]\r\nx=1\r\n"
        expect(self._config(text)).to_equal(
            text + "[all]\ndtoverlay=dwc2\nenable_uart=1\n"
        )
        self._second_run_changes_nothing()

    def test_a_last_header_with_a_cr_is_not_followed_by_a_second_all(self) -> None:
        text = "[pi4]\r\nx=1\r\n[all]\r\n"
        expect(self._config(text)).to_equal(text + "dtoverlay=dwc2\nenable_uart=1\n")
        self._second_run_changes_nothing()

    def test_a_blank_after_all_is_still_all(self) -> None:
        for header in ("[all] ", "[all]\t", "[all]  \r"):
            text = f"[pi4]\nx=1\n{header}\n"
            expect((header, self._config(text))).to_equal(
                (header, text + "dtoverlay=dwc2\nenable_uart=1\n")
            )

    def test_a_comment_after_all_is_still_all(self) -> None:
        for header in ("[all] # c", "[all]# c", "[all]\t# c\r"):
            text = f"[pi4]\nx=1\n{header}\n"
            expect((header, self._config(text))).to_equal(
                (header, text + "dtoverlay=dwc2\nenable_uart=1\n")
            )

    def test_the_lines_after_such_a_header_count(self) -> None:
        for header in ("[all] ", "[all] # c", "[all]\r"):
            text = f"[pi4]\nx=1\n{header}\ndtoverlay=dwc2\nenable_uart=1\n"
            expect((header, self._config(text))).to_equal((header, text))

    def test_something_after_all_that_is_not_a_comment_is_another_section(self) -> None:
        text = "arm_64bit=1\n[all]x\ny=1\n"
        expect(self._config(text)).to_equal(
            text + "[all]\ndtoverlay=dwc2\nenable_uart=1\n"
        )

    def test_the_file_of_the_owner_is_not_rewritten(self) -> None:
        text = "arm_64bit=1\r\n[cm4]\r\nx=1\r\n"
        self._config(text)
        expect(self.world.read("boot/firmware/config.txt.meepearl.bak")).to_equal(text)
        expect(self.world.read("boot/firmware/config.txt").startswith(text)).to_equal(
            True
        )


class UnitStartTest(_ScriptTest):
    def test_a_failed_start_says_where_to_look(self) -> None:
        status, stdout, _ = self._run(stubs={"start": 1})
        expect(status).to_equal(0)
        expect(
            "[meepearl-setup] couldn't start meepearl-usb-gadget.service now"
            ": a reboot will apply it"
            " (see: journalctl -u meepearl-usb-gadget.service)\n" in stdout
        ).to_equal(True)

    def test_no_hint_when_it_starts(self) -> None:
        _, stdout, _ = self._run()
        expect("journalctl" in stdout).to_equal(False)


class SourcedScriptTest(_ScriptTest):
    def test_reading_it_from_another_script_does_nothing(self) -> None:
        # So that a later test, or script, can use one of its functions.
        world = _World(RASPBERRY)
        self.addCleanup(remove_tree, world.base, True)
        before = world.snapshot()
        done = subprocess.run(
            [
                _tool("bash"),
                "-c",
                'source "$1"; declare -F main >/dev/null && echo sourced',
                "_",
                str(SCRIPT),
            ],
            env={
                "PATH": str(world.bin),
                "MEEPEARL_ROOT": str(world.root),
                "LC_ALL": "C",
            },
            cwd=str(world.root),
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect((done.stdout, done.stderr, done.returncode)).to_equal(
            ("sourced\n", f"[meepearl-setup] working under {world.root}\n", 0)
        )
        expect(world.calls()).to_equal([])
        expect(world.snapshot()).to_equal(before)


def _check_test_root(root: pathlib.Path, base: pathlib.Path) -> None:
    """Refuses, before anything is run, a root that is not a folder made for
    this test: directly in a folder that mkdtemp made, in the temporary
    folder, with its prefix."""
    real_root, real_base = root.resolve(), base.resolve()
    if real_root == pathlib.Path(real_root.anchor) or len(real_root.parts) < 4:
        raise AssertionError(f"root too near the top of the system: {real_root}")
    if real_root.parent != real_base:
        raise AssertionError(f"root {real_root} is not directly in {real_base}")
    if not real_base.name.startswith("meepearl-setup-test-"):
        raise AssertionError(f"{real_base} was not made for a test")
    if real_base.parent != pathlib.Path(tempfile.gettempdir()).resolve():
        raise AssertionError(f"{real_base} is not in the temporary folder")


def _tool(name: str) -> str:
    found = shutil.which(name)
    expect((name, found is not None)).to_equal((name, True))
    return str(found)


# ---------------------------------------------------------------------------
# The part that gets a certificate from Let's Encrypt (--only certificate).
# ---------------------------------------------------------------------------

CERT_DOMAIN = "printer.example.org"
CERT_EMAIL = "owner@example.org"
CERT_LOGIN = "mylogin"
CERT_PASSWORD = "pass@word 1"
TRIXIE = 'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nVERSION_CODENAME=trixie\n'
BOOKWORM = 'PRETTY_NAME="Debian GNU/Linux 12"\nVERSION_CODENAME=bookworm\n'
LEGO_NEW = "lego version 4.35.2 linux/arm64\n"
LEGO_OLD = "lego version 4.9.1 linux/arm64\n"
ASK_HELP_ECHO = "systemd-ask-password [OPTIONS...] MESSAGE\n  --echo=yes  Show it\n"
ASK_HELP_PLAIN = "systemd-ask-password [OPTIONS...] MESSAGE\n  --timeout=SEC  Wait\n"
POLICY_GOOD = "lego:\n  Installed: (none)\n  Candidate: 4.35.2-3~bpo13+1\n"
POLICY_OLD = "lego:\n  Installed: (none)\n  Candidate: 4.9.1-4\n"
POLICY_NONE = "lego:\n  Installed: (none)\n  Candidate: (none)\n"
SAN = "X509v3 Subject Alternative Name: \n    DNS:{}\n"
SOURCE_FILE = "etc/apt/sources.list.d/meepearl-backports.sources"
SOURCE_TEXT = (
    "Types: deb\nURIs: http://deb.debian.org/debian\nSuites: trixie-backports\n"
    "Components: main\nSigned-By: /usr/share/keyrings/debian-archive-keyring.pgp\n"
)
KEYRING = "usr/share/keyrings/debian-archive-keyring.pgp"
CRED = "etc/meepearl-acme/credentials"
MARKER = "etc/meepearl-acme/credentials.verified"
DROPIN = "etc/meepearl/config.d/50-certificate.toml"
DROPIN_TEXT = (
    "# Written by meepearl-setup-pi --only certificate. Delete it to go back"
    " to Meepearl's own certificate.\n"
    '[https]\ncertificate = "/etc/meepearl/tls/fullchain.pem"\n'
    'key = "/etc/meepearl/tls/privkey.pem"\n\n'
    f'[internet]\npublic_name = "{CERT_DOMAIN}"\n'
)
CERT_FILES: Dict[str, str] = {
    **RASPBERRY,
    "etc/os-release": TRIXIE,
    "var/lib/meepearl/password": "x\n",
    "etc/meepearl/config.d/10-other.toml": "# the owner's\n",
    KEYRING: "keyring",
    "etc/apt/sources.list.d/debian.sources": "Types: deb\nSuites: trixie\n",
}
CERT_CHECKED = (
    "systemd-ask-password",
    "apt-get",
    "apt-cache",
    "lego",
    "acme-certificate",
)
NOT_ASKED = "Choose Meepearl's password first: sudo meepearl-setup-pi --only password"


class _CertWorld(_World):
    """The world of the script's tests with the stand-ins the certificate
    part needs. None of them runs the real tool: each logs its arguments (the
    values typed are never among them) and answers as a test says."""

    def __init__(
        self,
        files: dict[str, str] | None = None,
        lego: str | None = LEGO_NEW,
        ask_help: str = ASK_HELP_ECHO,
        policy: str = POLICY_GOOD,
    ) -> None:
        from mariner.tests import test_acme_certificate as acme

        super().__init__(CERT_FILES if files is None else files)
        self.control: pathlib.Path = self.base / "control"
        self.control.mkdir()
        (self.bin / "cmp").symlink_to(_tool("cmp"))
        # Borrowed from a world that is not a parent of this one.
        checked = cast(Callable[..., None], acme._AcmeWorld._checked)
        checked(self, "rm", "-f", real="rm")
        checked(self, "chmod", "", real="chmod", modes=True)
        control = shlex.quote(str(self.control))
        self._stub(
            "install",
            'case "$*" in\n'
            '  "-d -m 0700 "*) [ "$#" -eq 4 ] || exit 98; dir=$4; mode=0700;;\n'
            '  "-d -o root -g meepearl -m 0750 "*) [ "$#" -eq 8 ] || exit 98;'
            " dir=$8; mode=0750;;\n"
            '  *) echo "install: not the form allowed: $*" >&2; exit 98;;\n'
            "esac\n"
            f"{_INSIDE_ROOT.format(what='install', path='$dir')}"
            'mkdir -p -m "$mode" "$dir"\nexit 0',
        )
        # The real stat, except for the owner: what a test makes belongs to
        # root, as it does when the tests run as root, unless a test says
        # another owner: for all (stat-uid) or for one name (stat-uid-<name>,
        # which wins). (A missing file still fails, as with the real one.)
        self._stub(
            "stat",
            f'if [ "$1 $2" = "-c %u" ]; then\n'
            f'  {shlex.quote(_tool("stat"))} "$@" > /dev/null || exit $?\n'
            f'  name=$(basename -- "$3")\n'
            f'  if [ -e {control}/stat-uid-"$name" ]; then\n'
            f'    cat {control}/stat-uid-"$name"; exit 0; fi\n'
            f"  if [ -e {control}/stat-uid ]; then cat {control}/stat-uid; exit 0; fi\n"
            "  echo 0; exit 0\n"
            "fi\n"
            f'exec {shlex.quote(_tool("stat"))} "$@"',
        )
        self._stub(
            "systemd-ask-password",
            f'case "$*" in *--help*) cat {control}/ask-help; exit 0;; esac\n'
            f'[ -e {control}/ask-exit ] && exit "$(cat {control}/ask-exit)"\n'
            f"umask >> {control}/ask-umask\n"
            'IFS= read -r line || exit 1\nprintf "%s\\n" "$line"\nexit 0',
        )
        (self.control / "ask-help").write_text(ask_help)
        (self.control / "apt-policy").write_text(policy)
        self._stub(
            "apt-get",
            f'[ -e {control}/apt-exit ] && exit "$(cat {control}/apt-exit)"\n'
            'case "$*" in\n  update) exit 0;;\n'
            '  "install -y -t trixie-backports lego")'
            f" {shlex.quote(_tool('cp'))} {control}/lego-after"
            f" {shlex.quote(str(self.bin))}/lego &&"
            f" {shlex.quote(_tool('chmod'))} 755 {shlex.quote(str(self.bin))}/lego;"
            " exit 0;;\n"
            '  *) echo "apt-get: not the form allowed: $*" >&2; exit 98;;\nesac',
        )
        self._stub(
            "apt-cache",
            'case "$*" in *"policy lego") cat '
            f"{control}/apt-policy; exit 0;;\n"
            '  *) echo "apt-cache: not the form allowed: $*" >&2; exit 98;;\nesac',
        )
        self.after_install(LEGO_NEW)
        self.set_lego(lego)
        (self.control / "openssl-san").write_text(SAN.format(CERT_DOMAIN))
        self._stub(
            "openssl",
            'case "$*" in\n'
            f'  "x509 -noout -checkend 2592000 -in "*) exit "$(cat '
            f'{control}/checkend)";;\n'
            f'  "x509 -noout -ext subjectAltName -in "*) cat {control}/openssl-san;'
            " exit 0;;\n"
            '  "x509 -noout -enddate -in "*) echo "notAfter=Mar 10 12:00:00 2027 GMT";'
            " exit 0;;\n"
            '  *) echo "openssl: not the form allowed: $*" >&2; exit 98;;\nesac',
        )
        (self.control / "checkend").write_text("0\n")
        (self.control / "trial-exit").write_text("0\n")
        (self.control / "real-exit").write_text("0\n")
        tls = '"$MEEPEARL_ROOT/etc/meepearl/tls"'
        self._stub(
            "acme-certificate",
            'case "$*" in\n'
            f'  "run --staging") exit "$(cat {control}/trial-exit)";;\n'
            f"  run) code=$(cat {control}/real-exit)\n"
            f'    if [ "$code" -eq 0 ]; then mkdir -p {tls};'
            f" echo FAKE-CHAIN > {tls}/fullchain.pem; echo FAKE-KEY > "
            f"{tls}/privkey.pem; fi\n"
            '    exit "$code";;\n'
            '  *) echo "acme-certificate: not the form allowed: $*" >&2; exit '
            "98;;\nesac",
        )
        program = self.root / "usr/lib/meepearl/acme-certificate"
        program.parent.mkdir(parents=True, exist_ok=True)
        program.write_text(
            f'#!/bin/sh\nexec {shlex.quote(str(self.bin))}/acme-certificate "$@"\n'
        )
        program.chmod(0o755)

    def _lego_text(self, version: str) -> str:
        control = shlex.quote(str(self.control))
        return (
            "#!/bin/sh\n"
            f'echo "lego $*" >> {shlex.quote(str(self.calls_log))}\n'
            f'[ "$1" = --version ] && {{ printf %s {shlex.quote(version)}; exit 0; }}\n'
            "exit 0\n"
        ).replace("{control}", control)

    def set_lego(self, version: str | None) -> None:
        path = self.bin / "lego"
        path.unlink(missing_ok=True)
        if version is not None:
            path.write_text(self._lego_text(version))
            path.chmod(0o755)

    def set_dpkg(self, version: str, status: int = 0) -> None:
        """The stand-in of `dpkg-query` (absent unless a test puts it)."""
        (self.control / "dpkg-version").write_text(version)
        self._stub(
            "dpkg-query",
            '[ "$*" = \'-W -f=${Version} lego\' ] || { echo "dpkg-query: not the'
            ' form allowed: $*" >&2; exit 98; }\n'
            f"cat {shlex.quote(str(self.control))}/dpkg-version\nexit {status}",
        )

    def after_install(self, version: str) -> None:
        (self.control / "lego-after").write_text(self._lego_text(version))

    def set(self, name: str, text: str) -> None:
        (self.control / name).write_text(text)

    def undo_systemctl(self) -> None:
        """The stand-in of `systemctl` for the undo of the certificate: the two
        forms it uses, each answering as `undo-disable-exit` and
        `undo-restart-exit` say; any other is refused (98)."""
        c = shlex.quote(str(self.control))
        for name in ("undo-disable-exit", "undo-restart-exit"):
            self.set(name, "0")
        self._stub(
            "systemctl",
            'case "$*" in\n'
            f'  "disable --now {RENEW_TIMER}") exit "$(cat {c}/undo-disable-exit)";;\n'
            '  "try-restart meepearl.service")'
            f' exit "$(cat {c}/undo-restart-exit)";;\n'
            '  *) echo "systemctl: not the form allowed: $*" >&2; exit 98;;\nesac',
        )

    def credentials(
        self, login: str = CERT_LOGIN, password: str = CERT_PASSWORD
    ) -> None:
        folder = self.root / CRED
        folder.mkdir(parents=True, exist_ok=True)
        for folder_ in (folder.parent, folder):
            folder_.chmod(0o700)
        for name, value in (
            ("BOOKMYNAME_USERNAME", login),
            ("BOOKMYNAME_PASSWORD", password),
        ):
            (folder / name).write_text(value)
            (folder / name).chmod(0o600)

    def put(self, name: str, text: str, mode: int = 0o644) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(mode)

    def secrets_found_in(self, secret: str) -> list[str]:
        """The files under the folder of the test, but the credential that is
        meant to hold it, where the secret is."""
        return sorted(
            str(path.relative_to(self.base))
            for path in self.base.rglob("*")
            if path.is_file()
            and not path.is_symlink()
            and secret.encode() in path.read_bytes()
        )

    def shown(self) -> list[str]:
        return [call.replace(str(self.root), "<root>") for call in self.calls()]


class CertificateStandInsTest(TestCase):
    def setUp(self) -> None:
        self.world = _CertWorld()
        self.addCleanup(remove_tree, self.world.base, True)

    def stand_in(self, name: str, *arguments: str, typed: str = "") -> tuple[int, str]:
        return self.world._at_a_terminal(
            [str(self.world.bin / name), *arguments], typed, None
        )

    def test_the_ask_password_stand_in_reads_one_line_and_logs_no_value(self) -> None:
        status, output = self.stand_in(
            "systemd-ask-password", "--emoji=no", "Login:", typed="abc\ndef\n"
        )
        expect(status).to_equal(0)
        expect(self.world.calls()).to_equal(["systemd-ask-password --emoji=no Login:"])
        expect("abc" in "".join(self.world.calls())).to_equal(False)

    def test_the_ask_password_stand_in_says_its_help_and_can_be_cancelled(self) -> None:
        _, output = self.stand_in("systemd-ask-password", "--help")
        expect("--echo" in output).to_equal(True)
        self.world.set("ask-exit", "1\n")
        status, _ = self.stand_in("systemd-ask-password", "Login:", typed="abc\n")
        expect(status).to_equal(1)

    def test_the_apt_stand_ins_refuse_what_the_script_may_not_run(self) -> None:
        for name, arguments in (
            ("apt-get", ("remove", "lego")),
            ("apt-get", ("install", "lego")),
            ("apt-cache", ("search", "lego")),
            ("openssl", ("x509", "-in", "x")),
            ("acme-certificate", ("renew",)),
            ("install", ("-d", "-m", "0755", f"{self.world.root}/x")),
        ):
            done = subprocess.run(
                [str(self.world.bin / name), *arguments],
                env={
                    "PATH": str(self.world.bin),
                    "MEEPEARL_ROOT": str(self.world.root),
                },
                capture_output=True,
                text=True,
                timeout=20,
            )
            expect((name, arguments, done.returncode)).to_equal((name, arguments, 98))

    def test_the_apt_install_stand_in_makes_lego_appear(self) -> None:
        self.world.set_lego(None)
        self.world.after_install(LEGO_OLD)
        done = subprocess.run(
            [
                str(self.world.bin / "apt-get"),
                "install",
                "-y",
                "-t",
                "trixie-backports",
                "lego",
            ],
            env={"PATH": str(self.world.bin)},
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect(done.returncode).to_equal(0)
        done = subprocess.run(
            [str(self.world.bin / "lego"), "--version"],
            env={"PATH": str(self.world.bin)},
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect(done.stdout).to_equal(LEGO_OLD)

    def test_the_rm_and_chmod_stand_ins_stay_in_the_test_root(self) -> None:
        elsewhere = pathlib.Path(tempfile.mkdtemp(prefix="meepearl-setup-test-"))
        self.addCleanup(remove_tree, elsewhere, True)
        (elsewhere / "x").write_text("kept")
        for name, arguments in (
            ("rm", ("-f", str(elsewhere / "x"))),
            ("chmod", ("0600", str(elsewhere / "x"))),
            ("rm", ("-rf", str(elsewhere / "x"))),
        ):
            done = subprocess.run(
                [str(self.world.bin / name), *arguments],
                env={
                    "PATH": str(self.world.bin),
                    "MEEPEARL_ROOT": str(self.world.root),
                },
                capture_output=True,
                text=True,
                timeout=20,
            )
            expect((name, arguments, done.returncode)).to_equal((name, arguments, 99))
        expect((elsewhere / "x").read_text()).to_equal("kept")

    def test_the_stat_stand_in_says_another_owner_when_a_test_does(self) -> None:
        # What a test makes belongs to root, whoever runs the tests.
        target = self.world.root / "f"
        target.write_text("x")
        env = {"PATH": str(self.world.bin)}
        done = subprocess.run(
            [str(self.world.bin / "stat"), "-c", "%u", str(target)],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect(done.stdout).to_equal("0\n")
        self.world.set("stat-uid", "1000\n")
        done = subprocess.run(
            [str(self.world.bin / "stat"), "-c", "%u", str(target)],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect(done.stdout).to_equal("1000\n")
        # An owner given for one name is for that name only, and wins.
        self.world.set("stat-uid-f", "2000\n")
        other = self.world.root / "g"
        other.write_text("x")
        for file, owner in ((target, "2000\n"), (other, "1000\n")):
            done = subprocess.run(
                [str(self.world.bin / "stat"), "-c", "%u", str(file)],
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
            )
            expect(done.stdout).to_equal(owner)
        # A missing file still fails.
        done = subprocess.run(
            [str(self.world.bin / "stat"), "-c", "%u", str(self.world.root / "none")],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect(done.returncode != 0).to_equal(True)
        # Nor does an owner given for that name make the missing file exist.
        self.world.set("stat-uid-none", "1000\n")
        done = subprocess.run(
            [str(self.world.bin / "stat"), "-c", "%u", str(self.world.root / "none")],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect(done.returncode != 0).to_equal(True)
        expect(done.stdout).to_equal("")


class CertificateUndoStandInsTest(TestCase):
    def test_the_systemctl_stand_in_of_the_undo_knows_two_forms_only(self) -> None:
        world: _CertWorld = _CertWorld()
        self.addCleanup(remove_tree, world.base, True)
        world.undo_systemctl()
        systemctl: str = str(world.bin / "systemctl")

        def call(*arguments: str) -> int:
            return subprocess.run(
                [systemctl, *arguments], env={"PATH": str(world.bin)}
            ).returncode

        for name, arguments in (
            ("undo-disable-exit", ("disable", "--now", RENEW_TIMER)),
            ("undo-restart-exit", ("try-restart", "meepearl.service")),
        ):
            expect((name, call(*arguments))).to_equal((name, 0))
            world.set(name, "4")
            expect((name, call(*arguments))).to_equal((name, 4))
        for arguments in (
            ("enable", "--now", RENEW_TIMER),
            ("disable", RENEW_TIMER),
            ("disable", "--now", "meepearl.service"),
            ("restart", "meepearl.service"),
            ("stop", "meepearl-acme-renew.timer"),
        ):
            expect((arguments, call(*arguments))).to_equal((arguments, 98))
        expect(world.calls()[:2]).to_equal(
            [f"systemctl disable --now {RENEW_TIMER}"] * 2
        )


class CertificateTest(TestCase):
    def setUp(self) -> None:
        self.world = _CertWorld()
        self.addCleanup(remove_tree, self.world.base, True)

    def go(
        self,
        *arguments: str,
        typed: str | None = None,
        only: bool = True,
        domain: str | None = CERT_DOMAIN,
        world: "_CertWorld | None" = None,
    ) -> tuple[int, str, str]:
        world = world or self.world
        base = ("--only", "certificate") if only else ()
        if domain is not None and only:
            base += ("--domain", domain)
        if typed is None:
            return world.run(*base, *arguments)
        status, output = world.run_at_a_terminal(*base, *arguments, typed=typed)
        return status, output, output

    def typed(self, *arguments: str) -> tuple[int, str, str]:
        return self.go(*arguments, typed=f"{CERT_LOGIN}\n{CERT_PASSWORD}\n")

    def calls(self) -> list[str]:
        return [c for c in self.world.shown() if not c.startswith(("id", "getent"))]

    def refused_before_any_change(
        self,
        *arguments: str,
        said: str,
        domain: str | None = CERT_DOMAIN,
        typed: str | None = None,
    ) -> str:
        before = self.world.snapshot()
        self.world.forget_calls()
        status, stdout, stderr = self.go(*arguments, domain=domain, typed=typed)
        expect((status, said in stderr + stdout)).to_equal((1, True))
        expect(self.world.snapshot()).to_equal(before)
        expect(
            [
                c
                for c in self.calls()
                if c.split()[0]
                in CERT_CHECKED[:3]
                + ("acme-certificate", "rm", "install", "mv", "chmod", "systemctl")
            ]
        ).to_equal([])
        return stderr + stdout

    # The part is not in the default run.

    def test_the_certificate_is_never_part_of_the_default_run(self) -> None:
        for arguments in ((), ("--only", "usb"), ("--only", "password")):
            self.world.forget_calls()
            status, stdout, stderr = self.world.run(*arguments)
            expect((arguments, "--domain" in stdout + stderr)).to_equal(
                (arguments, False)
            )
            names = {c.split()[0] for c in self.world.calls()}
            expect((arguments, names & set(CERT_CHECKED))).to_equal((arguments, set()))

    # Flags.

    def test_the_flags_of_the_part_are_refused_without_it(self) -> None:
        for flag in (
            ("--domain", CERT_DOMAIN),
            ("--dns-provider", "bookmyname"),
            ("--email", CERT_EMAIL),
            ("--add-backports",),
        ):
            for only in (("--only", "usb"), ("--only", "password"), ()):
                self.world.forget_calls()
                before = self.world.snapshot()
                status, stdout, stderr = self.world.run(*only, *flag)
                expect((flag, only, status)).to_equal((flag, only, 1))
                expect((flag, "Usage:" in stdout, flag[0] in stderr)).to_equal(
                    (flag, True, True)
                )
                expect(self.world.snapshot()).to_equal(before)
                expect(CERT_EMAIL in stdout + stderr).to_equal(False)
                expect(
                    [c for c in self.world.calls() if not c.startswith("id")]
                ).to_equal([])

    def test_the_part_needs_a_domain(self) -> None:
        self.refused_before_any_change(said="--domain", domain=None)

    def test_a_bad_domain_is_refused(self) -> None:
        for domain in (
            "Printer.example.org",
            "printer",
            "192.168.1.20",
            "-a.example.org",
            "a.-b.example.org",
            "a.example-.org",
            "a" * 60 + "." + ("b" * 60 + ".") * 4 + "org",
            "a..b.org",
            "a b.org",
        ):
            self.refused_before_any_change(said="--domain", domain=domain)

    def test_a_bad_provider_or_email_is_refused(self) -> None:
        for flag in (
            ("--dns-provider", "Book-My"),
            ("--dns-provider", ""),
            ("--dns-provider",),
            ("--email", "a b@example.org"),
            ("--email", "-x@example.org"),
            ("--email", ""),
            ("--email",),
        ):
            before = self.world.snapshot()
            status, stdout, stderr = self.go(*flag)
            expect((flag, status)).to_equal((flag, 1))
            expect((flag, "Usage:" in stdout)).to_equal((flag, True))
            expect("b@example.org" in stdout + stderr).to_equal(False)
            expect(self.world.snapshot()).to_equal(before)

    # What is refused before anything is changed.

    def test_it_is_refused_until_the_password_is_chosen(self) -> None:
        (self.world.root / "var/lib/meepearl/password").unlink()
        self.refused_before_any_change(said=NOT_ASKED)

    def test_it_is_refused_on_bookworm(self) -> None:
        self.world.put("etc/os-release", BOOKWORM)
        self.refused_before_any_change(
            said=(
                "The certificate part needs Debian 13 (trixie) or Raspberry Pi OS "
                "based on it. Nothing was changed."
            )
        )
        self.world.put("etc/os-release", "ID=debian\n")
        self.refused_before_any_change(said="Debian 13 (trixie)")

    def test_it_is_refused_when_the_program_is_missing(self) -> None:
        (self.world.root / "usr/lib/meepearl/acme-certificate").unlink()
        self.refused_before_any_change(said="reinstall meepearl")

    def test_it_is_refused_without_the_package(self) -> None:
        (self.world.bin / "meepearl").unlink()
        self.refused_before_any_change(said="Install the meepearl package first.")

    def test_an_old_or_missing_lego_is_refused_without_the_flag(self) -> None:
        said = (
            "lego 4.25.2 or later is needed, from Debian's trixie-backports. Run "
            "again with --add-backports to let this script add that source and "
            "install it. Nothing was changed."
        )
        for version in (
            LEGO_OLD,
            "lego version 4.25.1 linux/arm64\n",
            "lego version 3.99.9\n",
            "garbage\n",
            None,
        ):
            self.world.set_lego(version)
            self.refused_before_any_change(said=said)

    def test_a_lego_that_is_new_enough_is_taken(self) -> None:
        for version in (
            "lego version 4.25.2 linux/arm64\n",
            "lego version 4.100.0\n",
            "lego version 5.0.0\n",
            "lego version v4.30.0\n",
        ):
            world = _CertWorld(lego=version)
            self.addCleanup(remove_tree, world.base, True)
            world.credentials()
            status, _, _ = self.go(world=world)
            expect((version, status)).to_equal((version, 0))

    def test_a_lego_that_says_no_version_is_judged_by_its_package(self) -> None:
        dev = "lego version dev linux/arm64\n"
        for package, status, accepted in (
            ("4.35.2-3~bpo13+1", 0, True),
            ("4.9.1-4", 0, False),
            ("", 1, False),
        ):
            world = _CertWorld(lego=dev)
            self.addCleanup(remove_tree, world.base, True)
            world.set_dpkg(package, status)
            world.credentials()
            status_, stdout, stderr = self.go(world=world)
            expect((package, status_ == 0)).to_equal((package, accepted))
            if not accepted:
                expect((package, "lego 4.25.2 or later is needed" in stderr)).to_equal(
                    (package, True)
                )
        world = _CertWorld(lego=dev)
        self.addCleanup(remove_tree, world.base, True)
        world.credentials()
        expect(self.go(world=world)[0]).to_equal(1)

    def test_a_lego_with_a_version_is_never_asked_about_its_package(self) -> None:
        for version in (LEGO_NEW, LEGO_OLD):
            world = _CertWorld(lego=version)
            self.addCleanup(remove_tree, world.base, True)
            world.set_dpkg("4.35.2-3~bpo13+1")
            world.credentials()
            self.go(world=world)
            expect([c for c in world.calls() if c.startswith("dpkg")]).to_equal([])

    def test_the_keyring_must_exist_to_add_the_source(self) -> None:
        self.world.set_lego(None)
        (self.world.root / KEYRING).unlink()
        self.refused_before_any_change("--add-backports", said="keyring")
        self.world.put("usr/share/keyrings/debian-archive-keyring.gpg", "k")
        self.world.credentials()
        status, _, _ = self.go("--add-backports")
        expect(status).to_equal(0)
        expect(self.world.read(SOURCE_FILE)).to_equal(
            SOURCE_TEXT.replace(".pgp", ".gpg")
        )

    def test_without_a_terminal_and_without_credentials_it_is_refused(self) -> None:
        self.refused_before_any_change(said="typed at a terminal")

    def test_another_provider_needs_its_files(self) -> None:
        said = (
            "Put the provider's values in /etc/meepearl-acme/credentials first, "
            "one file per variable (see the documentation)."
        )
        self.refused_before_any_change("--dns-provider", "ovh", said=said)
        (self.world.root / CRED).mkdir(parents=True)
        (self.world.root / CRED).chmod(0o700)
        self.refused_before_any_change("--dns-provider", "ovh", said=said)

    def test_another_provider_with_a_file_is_never_asked(self) -> None:
        self.world.put(f"{CRED}/OVH_APPLICATION_KEY", "k", 0o600)
        (self.world.root / "etc/meepearl-acme").chmod(0o700)
        (self.world.root / CRED).chmod(0o700)
        status, _, _ = self.go("--dns-provider", "ovh")
        expect(status).to_equal(0)
        expect(
            [c for c in self.calls() if c.startswith("systemd-ask-password")]
        ).to_equal([])
        expect(self.world.read("etc/meepearl-acme/renew.conf")).to_equal(
            f"DOMAIN={CERT_DOMAIN}\nDNS_PROVIDER=ovh\n"
        )

    def test_a_file_with_the_wrong_mode_or_owner_is_refused_with_the_command(
        self,
    ) -> None:
        self.world.credentials()
        # Each file is looked at, the last in the order of the glob too.
        for name in ("BOOKMYNAME_PASSWORD", "BOOKMYNAME_USERNAME"):
            file = self.world.root / CRED / name
            file.chmod(0o644)
            out = self.refused_before_any_change(said="chmod 600")
            expect(f"/etc/meepearl-acme/credentials/{name}" in out).to_equal(True)
            file.chmod(0o600)
        (self.world.root / CRED).chmod(0o755)
        out = self.refused_before_any_change(said="chmod 700")
        (self.world.root / CRED).chmod(0o700)
        self.world.set("stat-uid", "1000\n")
        self.refused_before_any_change(said="chown root:root")

    def test_a_credentials_file_of_another_owner_is_refused_in_a_folder_of_root(
        self,
    ) -> None:
        self.world.credentials()
        # Each file is looked at, the last in the order of the glob too.
        for name in ("BOOKMYNAME_PASSWORD", "BOOKMYNAME_USERNAME"):
            self.world.set(f"stat-uid-{name}", "1000\n")
            out = self.refused_before_any_change(said="chown root:root")
            expect(name in out).to_equal(True)
            (self.world.control / f"stat-uid-{name}").unlink()

    def test_force_gets_past_none_of_the_refusals(self) -> None:
        (self.world.root / "var/lib/meepearl/password").unlink()
        self.refused_before_any_change("--force", said=NOT_ASKED)
        self.world.put("var/lib/meepearl/password", "x\n")
        self.world.put("etc/os-release", BOOKWORM)
        self.refused_before_any_change("--force", said="Debian 13 (trixie)")

    # Getting lego.

    def test_the_backports_source_is_added_then_lego_installed_in_this_order(
        self,
    ) -> None:
        self.world.set_lego(None)
        self.world.credentials()
        status, stdout, _ = self.go("--add-backports")
        expect(status).to_equal(0)
        expect(self.world.read(SOURCE_FILE)).to_equal(SOURCE_TEXT)
        expect(oct((self.world.root / SOURCE_FILE).stat().st_mode & 0o777)).to_equal(
            "0o644"
        )
        apt = [c for c in self.calls() if c.startswith("apt")]
        expect(apt).to_equal(
            [
                "apt-get update",
                "apt-cache -o APT::Default-Release=trixie-backports policy lego",
                "apt-get install -y -t trixie-backports lego",
            ]
        )
        expect(self.world.exists(SOURCE_FILE + ".meepearl.tmp")).to_equal(False)

    def test_no_source_is_written_when_one_already_names_the_backports(self) -> None:
        self.world.set_lego(None)
        self.world.credentials()
        self.world.put(
            "etc/apt/sources.list.d/other.sources", "Suites: trixie-backports\n"
        )
        status, _, _ = self.go("--add-backports")
        expect(status).to_equal(0)
        expect(self.world.exists(SOURCE_FILE)).to_equal(False)
        expect("apt-get install -y -t trixie-backports lego" in self.calls()).to_equal(
            True
        )

    def test_a_too_old_candidate_takes_the_source_away_again(self) -> None:
        for policy in (POLICY_OLD, POLICY_NONE):
            world = _CertWorld(lego=None, policy=policy)
            self.addCleanup(remove_tree, world.base, True)
            world.credentials()
            before = world.snapshot()
            status, stdout, stderr = self.go("--add-backports", world=world)
            expect(
                (
                    status,
                    "trixie-backports has no lego 4.25.2 or later at the "
                    "moment. The source added was taken away again." in stderr + stdout,
                )
            ).to_equal((1, True))
            expect(world.snapshot()).to_equal(before)
            expect([c for c in world.shown() if c.startswith("apt-get")]).to_equal(
                ["apt-get update", "apt-get update"]
            )
            expect(
                [c for c in world.shown() if c.startswith(("acme", "systemctl"))]
            ).to_equal([])

    def test_a_source_that_was_there_before_is_never_removed(self) -> None:
        world = _CertWorld(lego=None, policy=POLICY_OLD)
        self.addCleanup(remove_tree, world.base, True)
        world.credentials()
        world.put(SOURCE_FILE, "mine\n")
        world.put("etc/apt/sources.list", "deb http://x trixie-backports main\n")
        self.go("--add-backports", world=world)
        expect(world.read(SOURCE_FILE)).to_equal("mine\n")
        world2 = _CertWorld(lego=None, policy=POLICY_OLD)
        self.addCleanup(remove_tree, world2.base, True)
        world2.credentials()
        world2.put(
            "etc/apt/sources.list.d/theirs.sources", "Suites: trixie-backports\n"
        )
        self.go("--add-backports", world=world2)
        expect(world2.read("etc/apt/sources.list.d/theirs.sources")).to_equal(
            "Suites: trixie-backports\n"
        )

    def test_a_lego_that_is_still_old_after_the_install_stops_it(self) -> None:
        world = _CertWorld(lego=None)
        self.addCleanup(remove_tree, world.base, True)
        world.after_install(LEGO_OLD)
        world.credentials()
        status, stdout, stderr = self.go("--add-backports", world=world)
        expect(status).to_equal(1)
        expect([c for c in world.shown() if c.startswith("acme")]).to_equal([])

    # The credentials.

    def test_the_login_and_password_are_asked_at_a_terminal_and_kept_in_files(
        self,
    ) -> None:
        status, output, _ = self.typed()
        expect(status).to_equal(0)
        folder = self.world.root / CRED
        expect(self.world.read(f"{CRED}/BOOKMYNAME_USERNAME")).to_equal(CERT_LOGIN)
        expect(self.world.read(f"{CRED}/BOOKMYNAME_PASSWORD")).to_equal(CERT_PASSWORD)
        for name in ("BOOKMYNAME_USERNAME", "BOOKMYNAME_PASSWORD"):
            expect(oct((folder / name).stat().st_mode & 0o777)).to_equal("0o600")
        for place in (folder, folder.parent):
            expect(oct(place.stat().st_mode & 0o777)).to_equal("0o700")
        expect(sorted(p.name for p in folder.iterdir())).to_equal(
            ["BOOKMYNAME_PASSWORD", "BOOKMYNAME_USERNAME"]
        )
        # The password is in no other file, in no line of the log, nor on the terminal.
        expect(self.world.secrets_found_in(CERT_PASSWORD)).to_equal(
            ["root/" + CRED + "/BOOKMYNAME_PASSWORD"]
        )
        expect(CERT_PASSWORD in output).to_equal(False)
        asks = [
            c
            for c in self.calls()
            if c.startswith("systemd-ask-password") and "--help" not in c
        ]
        expect(asks).to_equal(
            [
                "systemd-ask-password --emoji=no --timeout=0 --echo=yes "
                "BookMyName login:",
                "systemd-ask-password --emoji=no --timeout=0 BookMyName password:",
            ]
        )

    def test_what_is_typed_is_written_under_a_private_umask(self) -> None:
        # The stand-in says the umask it runs under: the file that receives
        # what it writes is made by the same subshell.
        self.typed()
        expect((self.world.control / "ask-umask").read_text()).to_equal("0077\n0077\n")

    def test_the_login_is_not_shown_while_typed_only_when_the_tool_cannot_show_it(
        self,
    ) -> None:
        world = _CertWorld(ask_help=ASK_HELP_PLAIN)
        self.addCleanup(remove_tree, world.base, True)
        status, _, _ = self.go(typed=f"{CERT_LOGIN}\n{CERT_PASSWORD}\n", world=world)
        expect(status).to_equal(0)
        expect(
            [
                c
                for c in world.shown()
                if c.startswith("systemd-ask-password") and "--help" not in c
            ]
        ).to_equal(
            [
                "systemd-ask-password --emoji=no --timeout=0 BookMyName login:",
                "systemd-ask-password --emoji=no --timeout=0 BookMyName password:",
            ]
        )

    def test_a_cancelled_prompt_leaves_nothing_and_stops(self) -> None:
        self.world.set("ask-exit", "1\n")
        status, output, _ = self.typed()
        expect(status).to_equal(1)
        folder = self.world.root / CRED
        expect(sorted(p.name for p in folder.iterdir())).to_equal([])
        expect(
            [c for c in self.calls() if c.startswith(("acme", "systemctl", "openssl"))]
        ).to_equal([])
        expect(self.world.exists("etc/meepearl-acme/renew.conf")).to_equal(False)

    def test_an_empty_answer_is_refused_and_leaves_nothing(self) -> None:
        status, output, _ = self.go(typed="\n\n")
        expect((status, "Nothing was typed." in output)).to_equal((1, True))
        expect(sorted(p.name for p in (self.world.root / CRED).iterdir())).to_equal([])
        expect(
            [c for c in self.calls() if c.startswith(("acme", "systemctl"))]
        ).to_equal([])

    def test_credentials_that_are_there_need_no_prompt_and_no_terminal(self) -> None:
        self.world.credentials()
        status, _, _ = self.go()
        expect(status).to_equal(0)
        expect(
            [c for c in self.calls() if c.startswith("systemd-ask-password")]
        ).to_equal([])
        expect(self.world.read(f"{CRED}/BOOKMYNAME_PASSWORD")).to_equal(CERT_PASSWORD)

    # What is written, and the calls.

    def test_renew_conf_has_the_settings_and_the_email_goes_nowhere_else(self) -> None:
        self.world.credentials()
        status, stdout, stderr = self.go("--email", CERT_EMAIL)
        expect(status).to_equal(0)
        expect(self.world.read("etc/meepearl-acme/renew.conf")).to_equal(
            f"DOMAIN={CERT_DOMAIN}\nDNS_PROVIDER=bookmyname\nEMAIL={CERT_EMAIL}\n"
        )
        expect(
            oct(
                (self.world.root / "etc/meepearl-acme/renew.conf").stat().st_mode
                & 0o777
            )
        ).to_equal("0o600")
        expect(CERT_EMAIL in stdout + stderr).to_equal(False)
        expect(self.world.secrets_found_in(CERT_EMAIL)).to_equal(
            ["root/etc/meepearl-acme/renew.conf"]
        )

    def test_leaving_out_the_email_keeps_the_one_in_place(self) -> None:
        self.world.credentials()
        self.go("--email", CERT_EMAIL)
        before = self.world.read("etc/meepearl-acme/renew.conf")
        self.world.forget_calls()
        status, stdout, stderr = self.go()
        expect(status).to_equal(0)
        expect(self.world.read("etc/meepearl-acme/renew.conf")).to_equal(before)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal([])
        expect(CERT_EMAIL in stdout + stderr).to_equal(False)

    def test_the_same_email_again_asks_for_nothing(self) -> None:
        self.world.credentials()
        self.go("--email", CERT_EMAIL)
        self.world.forget_calls()
        status, _, _ = self.go("--email", CERT_EMAIL)
        expect(status).to_equal(0)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal([])

    def test_another_email_with_a_certificate_in_place_gets_the_real_run(self) -> None:
        self.world.credentials()
        self.go("--email", CERT_EMAIL)
        self.world.forget_calls()
        status, _, _ = self.go("--email", "other@example.org")
        expect(status).to_equal(0)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging", "acme-certificate run"]
        )
        expect(self.world.read("etc/meepearl-acme/renew.conf")).to_equal(
            f"DOMAIN={CERT_DOMAIN}\nDNS_PROVIDER=bookmyname\nEMAIL=other@example.org\n"
        )

    def test_a_first_email_with_a_certificate_in_place_gets_the_real_run(self) -> None:
        self.world.credentials()
        self.go()
        self.world.forget_calls()
        status, _, _ = self.go("--email", CERT_EMAIL)
        expect(status).to_equal(0)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging", "acme-certificate run"]
        )

    def test_another_email_whose_run_fails_puts_the_first_back(self) -> None:
        self.world.credentials()
        self.go("--email", CERT_EMAIL)
        before = self.world.read("etc/meepearl-acme/renew.conf")
        self.world.set("trial-exit", "1\n")
        status, _, _ = self.go("--email", "other@example.org")
        expect(status).to_equal(1)
        expect(self.world.read("etc/meepearl-acme/renew.conf")).to_equal(before)

    def test_renew_conf_without_an_email(self) -> None:
        self.world.credentials()
        self.go()
        expect(self.world.read("etc/meepearl-acme/renew.conf")).to_equal(
            f"DOMAIN={CERT_DOMAIN}\nDNS_PROVIDER=bookmyname\n"
        )

    def test_the_trial_comes_before_the_real_run_and_the_timer_is_last(self) -> None:
        self.world.credentials()
        status, stdout, _ = self.go()
        expect(status).to_equal(0)
        expect(
            [c for c in self.calls() if c.startswith(("acme", "systemctl"))]
        ).to_equal(
            [
                "acme-certificate run --staging",
                "acme-certificate run",
                "systemctl try-restart meepearl.service",
                "systemctl enable --now meepearl-acme-renew.timer",
            ]
        )
        expect(
            "First a trial with Let's Encrypt's test service. Proving the name "
            "through the DNS can take up to ten minutes." in stdout
        ).to_equal(True)
        expect(self.world.read(DROPIN)).to_equal(DROPIN_TEXT)
        expect(oct((self.world.root / DROPIN).stat().st_mode & 0o777)).to_equal("0o644")
        expect(
            oct((self.world.root / "etc/meepearl/tls").stat().st_mode & 0o777)
        ).to_equal("0o750")
        expect(
            [
                p.name
                for p in (self.world.root / "etc/meepearl/config.d").iterdir()
                if "tmp" in p.name
            ]
        ).to_equal([])

    def test_the_closing_messages(self) -> None:
        self.world.credentials()
        _, stdout, _ = self.go()
        for line in (
            f"Meepearl's page has a certificate from Let's Encrypt for "
            f"{CERT_DOMAIN}, renewed by itself (sudo systemctl list-timers "
            f"meepearl-acme-renew.timer).",
            "For the Internet: on the router, forward port 443 (TCP) to this "
            "computer's port 5443 (Meepearl's HTTPS port unless you changed it), "
            "and that port alone. Then open https://printer.example.org/.",
            "Set up the one-time code first, from home: sudo meepearl set-code. "
            "Until then nobody signs in from the Internet with the password.",
        ):
            expect((line, line in stdout)).to_equal((line, True))
        expect("Reboot" in stdout).to_equal(False)

    def test_the_one_time_code_reminder_goes_when_the_code_is_there(self) -> None:
        self.world.credentials()
        self.world.put("var/lib/meepearl/one-time-code", "x")
        _, stdout, _ = self.go()
        expect("one-time code" in stdout).to_equal(False)
        world = _CertWorld()
        self.addCleanup(remove_tree, world.base, True)
        world.credentials()
        (world.root / "var/lib/meepearl/one-time-code").symlink_to("nowhere")
        _, stdout, _ = self.go(world=world)
        expect("one-time code" in stdout).to_equal(False)

    def test_a_failed_trial_stops_before_the_real_run_and_changes_nothing_more(
        self,
    ) -> None:
        self.world.credentials()
        self.world.set("trial-exit", "1\n")
        status, stdout, stderr = self.go("--email", CERT_EMAIL)
        expect(status).to_equal(1)
        expect(
            "The trial did not work: nothing was put in place. Meepearl keeps "
            "the certificate it had." in stdout + stderr
        ).to_equal(True)
        expect(
            [c for c in self.calls() if c.startswith(("acme", "systemctl"))]
        ).to_equal(["acme-certificate run --staging"])
        expect(self.world.exists(DROPIN)).to_equal(False)
        expect(self.world.exists("etc/meepearl/tls/fullchain.pem")).to_equal(False)
        # Nothing was there before: no half set-up is left.
        expect(self.world.exists("etc/meepearl-acme/renew.conf")).to_equal(False)
        # Nothing proved these credentials: they are not kept.
        expect(self.world.exists(f"{CRED}/BOOKMYNAME_PASSWORD")).to_equal(False)

    def test_a_failed_real_run_after_a_good_trial_changes_nothing_more(self) -> None:
        self.world.credentials()
        self.world.set("real-exit", "1\n")
        status, stdout, stderr = self.go()
        expect(status).to_equal(1)
        expect("nothing was put in place" in stdout + stderr).to_equal(True)
        expect(
            [c for c in self.calls() if c.startswith(("acme", "systemctl"))]
        ).to_equal(["acme-certificate run --staging", "acme-certificate run"])
        expect(self.world.exists(DROPIN)).to_equal(False)

    def test_a_second_run_with_a_valid_certificate_only_enables_the_timer(
        self,
    ) -> None:
        self.world.credentials()
        self.go()
        self.world.forget_calls()
        status, stdout, _ = self.go()
        expect(status).to_equal(0)
        expect(
            f"The certificate for {CERT_DOMAIN} is in place until Mar 10 "
            f"12:00:00 2027 GMT." in stdout
        ).to_equal(True)
        expect(
            [c for c in self.calls() if c.startswith(("acme", "systemctl"))]
        ).to_equal(["systemctl enable --now meepearl-acme-renew.timer"])
        expect(self.world.read(DROPIN)).to_equal(DROPIN_TEXT)

    def test_what_a_version_before_wrote_beside_the_settings_restarts_nothing(
        self,
    ) -> None:
        self.world.credentials()
        self.go()
        before = DROPIN_TEXT.replace("Meepearl's own", "Mariner's own")
        expect(before != DROPIN_TEXT).to_equal(True)
        (self.world.root / DROPIN).write_text(before)
        self.world.forget_calls()
        status, _, _ = self.go()
        expect(status).to_equal(0)
        expect(
            [c for c in self.calls() if c.startswith(("acme", "systemctl"))]
        ).to_equal(["systemctl enable --now meepearl-acme-renew.timer"])
        expect(self.world.read(DROPIN)).to_equal(before)

    # The credentials are trusted only when a trial has passed with them.

    def _later(self, name: str, seconds: int) -> None:
        path = self.world.root / name
        stamp = path.stat().st_mtime_ns + seconds * 10**9
        os.utime(path, ns=(stamp, stamp))

    def test_a_first_full_set_up_leaves_the_marker_private_and_not_older(self) -> None:
        self.world.credentials()
        status, _, _ = self.go()
        expect(status).to_equal(0)
        marker = self.world.root / MARKER
        expect(oct(marker.stat().st_mode & 0o777)).to_equal("0o600")
        expect(marker.read_bytes()).to_equal(b"bookmyname\n")
        for name in ("BOOKMYNAME_USERNAME", "BOOKMYNAME_PASSWORD"):
            path = self.world.root / CRED / name
            expect(
                (name, marker.stat().st_mtime_ns >= path.stat().st_mtime_ns)
            ).to_equal((name, True))
        expect(sorted(p.name for p in (self.world.root / CRED).iterdir())).to_equal(
            ["BOOKMYNAME_PASSWORD", "BOOKMYNAME_USERNAME"]
        )

    def test_a_valid_certificate_and_a_marker_in_place_need_no_trial(self) -> None:
        self.world.credentials()
        self.go()
        self.world.forget_calls()
        status, _, _ = self.go()
        expect(status).to_equal(0)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal([])

    def test_a_valid_certificate_without_the_marker_gets_the_trial_alone(self) -> None:
        self.world.credentials()
        self.go()
        (self.world.root / MARKER).unlink()
        self.world.forget_calls()
        status, _, _ = self.go()
        expect(status).to_equal(0)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging"]
        )
        expect(self.world.exists(MARKER)).to_equal(True)

    def test_a_credentials_file_newer_than_the_marker_gets_the_trial_alone(
        self,
    ) -> None:
        self.world.credentials()
        self.go()
        self._later(MARKER, -60)
        self.world.forget_calls()
        status, _, _ = self.go()
        expect(status).to_equal(0)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging"]
        )
        marker = self.world.root / MARKER
        newest = (self.world.root / CRED / "BOOKMYNAME_PASSWORD").stat().st_mtime_ns
        expect(marker.stat().st_mtime_ns > newest).to_equal(True)

    def test_another_provider_with_the_same_files_gets_the_trial(self) -> None:
        self.world.credentials()
        self.go()
        self.world.forget_calls()
        status, _, _ = self.go("--dns-provider", "ovh")
        expect(status).to_equal(0)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging"]
        )
        expect((self.world.root / MARKER).read_bytes()).to_equal(b"ovh\n")

    def test_another_provider_whose_trial_fails_changes_nothing(self) -> None:
        self.world.credentials()
        self.go()
        before = self.world.read("etc/meepearl-acme/renew.conf")
        self.world.set("trial-exit", "1\n")
        status, stdout, stderr = self.go("--dns-provider", "ovh")
        expect(status).to_equal(1)
        expect(self.CHECK in stdout + stderr).to_equal(True)
        for name in self.BOTH:
            expect((name, self.world.exists(f"{CRED}/{name}"))).to_equal((name, True))
        expect(self.world.read("etc/meepearl-acme/renew.conf")).to_equal(before)
        expect((self.world.root / MARKER).read_bytes()).to_equal(b"bookmyname\n")

    def test_a_value_typed_while_the_clock_is_behind_the_marker_is_tried(self) -> None:
        self.world.credentials()
        self.go()
        self._later(MARKER, 3600)
        (self.world.root / CRED / "BOOKMYNAME_PASSWORD").unlink()
        self.world.forget_calls()
        status, _, _ = self.go(typed=f"{CERT_PASSWORD}\n")
        expect(status).to_equal(0)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging"]
        )

    def test_without_a_valid_certificate_the_marker_comes_after_the_trial(self) -> None:
        self.world.credentials()
        control = shlex.quote(str(self.world.control))
        self.world._stub(
            "acme-certificate",
            f'[ -e "$MEEPEARL_ROOT/{MARKER}" ] && echo yes >> {control}/seen'
            f" || echo no >> {control}/seen\nexit 0",
        )
        status, _, _ = self.go()
        expect(status).to_equal(0)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging", "acme-certificate run"]
        )
        expect((self.world.control / "seen").read_text()).to_equal("no\nyes\n")

    def test_a_dry_run_with_unverified_credentials_prints_the_trial_and_touches_nothing(
        self,
    ) -> None:
        self.world.credentials()
        self.go()
        (self.world.root / MARKER).unlink()
        before = self.world.snapshot()
        self.world.forget_calls()
        status, stdout, _ = self.go("--dry-run")
        expect(status).to_equal(0)
        expect(
            "[dry-run] <root>/usr/lib/meepearl/acme-certificate run --staging"
            in stdout.replace(str(self.world.root), "<root>")
        ).to_equal(True)
        expect(self.world.snapshot()).to_equal(before)
        expect(self.world.exists(MARKER)).to_equal(False)

    def test_a_certificate_that_ends_soon_or_is_for_another_name_is_made_again(
        self,
    ) -> None:
        self.world.credentials()
        self.go()
        self.world.set("checkend", "1\n")
        self.world.forget_calls()
        self.go()
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging", "acme-certificate run"]
        )
        self.world.set("checkend", "0\n")
        self.world.set(
            "openssl-san",
            SAN.format("other.example.org, DNS:" + CERT_DOMAIN + ".evil.org"),
        )
        self.world.forget_calls()
        self.go()
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging", "acme-certificate run"]
        )

    def test_a_new_domain_rewrites_the_settings_and_the_drop_in_and_restarts(
        self,
    ) -> None:
        self.world.credentials()
        self.go()
        self.world.forget_calls()
        status, _, _ = self.go(domain="new.example.org")
        expect(status).to_equal(0)
        expect(self.world.read("etc/meepearl-acme/renew.conf")).to_equal(
            "DOMAIN=new.example.org\nDNS_PROVIDER=bookmyname\n"
        )
        expect('public_name = "new.example.org"' in self.world.read(DROPIN)).to_equal(
            True
        )
        expect(
            [c for c in self.calls() if c.startswith(("acme", "systemctl"))]
        ).to_equal(
            [
                "acme-certificate run --staging",
                "acme-certificate run",
                "systemctl try-restart meepearl.service",
                "systemctl enable --now meepearl-acme-renew.timer",
            ]
        )

    # The settings of the renewal when a run for another name does not work.

    RENEW = "etc/meepearl-acme/renew.conf"
    PREV = "etc/meepearl-acme/renew.conf.meepearl.prev"
    PUT_BACK = "The settings of the renewal are as they were."

    def _set_up_for_the_first_name(self) -> str:
        self.world.credentials()
        status, _, _ = self.go()
        expect(status).to_equal(0)
        self.world.forget_calls()
        return self.world.read(self.RENEW)

    def test_a_failed_trial_for_another_name_puts_the_settings_back(self) -> None:
        before = self._set_up_for_the_first_name()
        self.world.set("trial-exit", "1\n")
        status, stdout, stderr = self.go(domain="new.example.org")
        expect(status).to_equal(1)
        expect(self.world.read(self.RENEW)).to_equal(before)
        expect(self.world.exists(self.PREV)).to_equal(False)
        expect(self.PUT_BACK in stdout + stderr).to_equal(True)
        expect(self.world.read(DROPIN)).to_equal(DROPIN_TEXT)

    def test_a_failed_real_run_for_another_name_puts_the_settings_back(self) -> None:
        before = self._set_up_for_the_first_name()
        self.world.set("real-exit", "1\n")
        status, stdout, stderr = self.go(domain="new.example.org")
        expect(status).to_equal(1)
        expect(self.world.read(self.RENEW)).to_equal(before)
        expect(self.world.exists(self.PREV)).to_equal(False)
        expect(self.PUT_BACK in stdout + stderr).to_equal(True)

    def test_a_first_run_that_fails_leaves_no_settings(self) -> None:
        for name in ("trial-exit", "real-exit"):
            world = _CertWorld()
            self.addCleanup(remove_tree, world.base, True)
            world.credentials()
            world.set(name, "1\n")
            status, stdout, stderr = self.go(world=world)
            expect((name, status)).to_equal((name, 1))
            expect((name, world.exists(self.RENEW))).to_equal((name, False))
            expect((name, world.exists(self.PREV))).to_equal((name, False))
            expect((name, self.PUT_BACK in stdout + stderr)).to_equal((name, True))

    def test_a_good_run_for_another_name_keeps_the_new_settings_and_no_copy(
        self,
    ) -> None:
        self._set_up_for_the_first_name()
        status, _, _ = self.go(domain="new.example.org")
        expect(status).to_equal(0)
        expect(self.world.read(self.RENEW)).to_equal(
            "DOMAIN=new.example.org\nDNS_PROVIDER=bookmyname\n"
        )
        expect(self.world.exists(self.PREV)).to_equal(False)

    def test_the_copy_is_private_and_made_before_the_settings_are_written(
        self,
    ) -> None:
        self._set_up_for_the_first_name()
        self.world.set("trial-exit", "1\n")
        # The copy is seen while the trial runs: it is the old settings, 0600.
        control = shlex.quote(str(self.world.control))
        root = shlex.quote(str(self.world.root))
        self.world._stub(
            "acme-certificate",
            f"cat {root}/{self.PREV} > {control}/seen-prev\n"
            f"stat -c %a {root}/{self.PREV} > {control}/seen-mode\n"
            f"cat {root}/{self.RENEW} > {control}/seen-now\nexit 1",
        )
        self.go(domain="new.example.org")
        expect((self.world.control / "seen-prev").read_text()).to_equal(
            f"DOMAIN={CERT_DOMAIN}\nDNS_PROVIDER=bookmyname\n"
        )
        expect((self.world.control / "seen-mode").read_text()).to_equal("600\n")
        expect((self.world.control / "seen-now").read_text()).to_equal(
            "DOMAIN=new.example.org\nDNS_PROVIDER=bookmyname\n"
        )

    def test_a_copy_left_by_a_cut_short_run_is_put_back_first(self) -> None:
        self.world.credentials()
        self.world.put(self.PREV, "DOMAIN=old.example.org\nDNS_PROVIDER=bookmyname\n")
        self.world.put(self.RENEW, "DOMAIN=half.example.org\nDNS_PROVIDER=bookmyname\n")
        self.world.set("trial-exit", "1\n")
        status, _, _ = self.go()
        expect(status).to_equal(1)
        mvs = [c for c in self.calls() if c.startswith("mv")]
        expect(mvs[0]).to_equal(f"mv -f <root>/{self.PREV} <root>/{self.RENEW}")
        first = self.calls().index(mvs[0])
        expect(
            [c for c in self.calls()[:first] if c.startswith(("acme", "systemd"))]
        ).to_equal([])
        expect(self.world.read(self.RENEW)).to_equal(
            "DOMAIN=old.example.org\nDNS_PROVIDER=bookmyname\n"
        )
        expect(self.world.exists(self.PREV)).to_equal(False)

    def test_a_dry_run_touches_neither_the_settings_nor_a_copy(self) -> None:
        self.world.credentials()
        self.world.put(self.PREV, "left\n")
        self.world.put(self.RENEW, "current\n")
        before = self.world.snapshot()
        self.world.forget_calls()
        status, _, _ = self.go("--dry-run", domain="new.example.org")
        expect(status).to_equal(0)
        expect(self.world.snapshot()).to_equal(before)
        expect([c for c in self.calls() if c.split()[0] in ("mv", "rm")]).to_equal([])

    # What is typed again is tried at once.

    def test_credentials_typed_again_are_tried_at_once_with_a_valid_certificate(
        self,
    ) -> None:
        self._set_up_for_the_first_name()
        (self.world.root / CRED / "BOOKMYNAME_PASSWORD").unlink()
        status, _, _ = self.typed()
        expect(status).to_equal(0)
        acme = [c for c in self.calls() if c.startswith("acme")]
        expect(acme).to_equal(["acme-certificate run --staging"])
        expect("acme-certificate run" in self.calls()).to_equal(False)

    def test_a_failed_trial_of_what_was_typed_again_stops_and_puts_back(self) -> None:
        before = self._set_up_for_the_first_name()
        (self.world.root / CRED / "BOOKMYNAME_PASSWORD").unlink()
        self.world.set("trial-exit", "1\n")
        status, stdout, stderr = self.typed()
        expect(status).to_equal(1)
        expect("The trial did not work" in stdout + stderr).to_equal(True)
        expect(self.world.read(self.RENEW)).to_equal(before)
        expect(self.world.exists(self.PREV)).to_equal(False)
        expect([c for c in self.calls() if c.startswith("systemctl")]).to_equal([])

    # (The case of nothing typed is the test of the second run, above.)

    # An interruption while the tool waits puts the settings back.

    def test_an_interruption_while_the_tool_waits_puts_the_settings_back(self) -> None:
        before = self._set_up_for_the_first_name()
        self.world._stub("acme-certificate", 'kill -INT "$PPID"\nexit 0')
        status, stdout, stderr = self.go(domain="new.example.org")
        expect(status != 0).to_equal(True)
        expect(self.world.read(self.RENEW)).to_equal(before)
        expect(self.world.exists(self.PREV)).to_equal(False)
        expect((stdout + stderr).count(self.PUT_BACK)).to_equal(1)

    def test_a_failed_trial_puts_the_settings_back_once_only(self) -> None:
        self._set_up_for_the_first_name()
        self.world.set("trial-exit", "1\n")
        _, stdout, stderr = self.go(domain="new.example.org")
        expect((stdout + stderr).count(self.PUT_BACK)).to_equal(1)

    def test_the_interruption_is_watched_only_while_the_tool_may_wait(self) -> None:
        text = SCRIPT.read_text()
        body = text.split("\nget_certificate() {", 1)[1].split("\n}\n", 1)[0]
        watch = "trap 'put_renew_conf_back; exit 130' INT TERM HUP"
        expect(watch in text).to_equal(True)
        expect(
            body.index("catch_interruption") < body.index("acme-certificate")
        ).to_equal(True)
        phase = text.split("\nphase_certificate() {", 1)[1].split("\n}\n", 1)[0]
        expect(
            phase.index("drop_renew_conf_aside") < phase.index("trap - INT TERM HUP")
        ).to_equal(True)

    # Credentials that no trial has passed with are not kept when a trial fails.

    NOT_KEPT = (
        "The BookMyName login and password were not kept, since the trial "
        "did not pass with them: run the command again to type them."
    )
    CHECK = (
        "Check the values in /etc/meepearl-acme/credentials, "
        "then run the command again."
    )
    BOTH = ("BOOKMYNAME_USERNAME", "BOOKMYNAME_PASSWORD")
    # pyre-ignore[13]: set by the helper each test calls first
    said: str

    def _wrong_password_typed(self) -> str:
        """A good set-up, then the password deleted and typed again, and a
        trial that fails: the state a wrong value leaves."""
        before = self._set_up_for_the_first_name()
        (self.world.root / CRED / "BOOKMYNAME_PASSWORD").unlink()
        self.world.set("trial-exit", "1\n")
        status, stdout, stderr = self.typed()
        expect(status).to_equal(1)
        self.said = stdout + stderr
        return before

    def test_a_failed_trial_of_unproved_credentials_drops_both_and_the_marker(
        self,
    ) -> None:
        before = self._wrong_password_typed()
        expect(self.NOT_KEPT in self.said).to_equal(True)
        expect(
            self.said.index("The trial did not work") < self.said.index(self.NOT_KEPT)
        ).to_equal(True)
        for name in self.BOTH:
            expect((name, self.world.exists(f"{CRED}/{name}"))).to_equal((name, False))
        expect(self.world.exists(MARKER)).to_equal(False)
        expect(self.world.read(self.RENEW)).to_equal(before)
        expect(self.world.exists(self.PREV)).to_equal(False)

    def test_a_run_again_without_a_terminal_is_refused_after_a_failed_trial(
        self,
    ) -> None:
        self._wrong_password_typed()
        self.refused_before_any_change(said="typed at a terminal")

    def test_a_run_again_at_a_terminal_with_a_good_trial_keeps_what_is_typed(
        self,
    ) -> None:
        self._wrong_password_typed()
        self.world.set("trial-exit", "0\n")
        status, _, _ = self.typed()
        expect(status).to_equal(0)
        expect(self.world.read(f"{CRED}/BOOKMYNAME_USERNAME")).to_equal(CERT_LOGIN)
        expect(self.world.read(f"{CRED}/BOOKMYNAME_PASSWORD")).to_equal(CERT_PASSWORD)
        expect(self.world.exists(MARKER)).to_equal(True)

    def test_a_first_run_whose_trial_fails_keeps_nothing_that_was_typed(self) -> None:
        self.world.set("trial-exit", "1\n")
        status, stdout, stderr = self.typed()
        expect(status).to_equal(1)
        expect(self.NOT_KEPT in stdout + stderr).to_equal(True)
        for name in self.BOTH:
            expect((name, self.world.exists(f"{CRED}/{name}"))).to_equal((name, False))
        expect(self.world.exists(self.RENEW)).to_equal(False)
        expect(self.world.exists(MARKER)).to_equal(False)

    def test_a_real_run_that_fails_after_a_good_trial_keeps_what_was_typed(
        self,
    ) -> None:
        self.world.set("real-exit", "1\n")
        status, stdout, stderr = self.typed()
        expect(status).to_equal(1)
        expect(self.NOT_KEPT in stdout + stderr).to_equal(False)
        for name in self.BOTH:
            expect((name, self.world.exists(f"{CRED}/{name}"))).to_equal((name, True))
        expect(self.world.exists(MARKER)).to_equal(True)

    def test_a_failed_trial_of_another_providers_files_leaves_them_alone(self) -> None:
        self.world.put(f"{CRED}/OVH_APPLICATION_KEY", "k", 0o600)
        (self.world.root / "etc/meepearl-acme").chmod(0o700)
        (self.world.root / CRED).chmod(0o700)
        self.world.set("trial-exit", "1\n")
        status, stdout, stderr = self.go("--dns-provider", "ovh")
        expect(status).to_equal(1)
        expect(self.CHECK in stdout + stderr).to_equal(True)
        expect("BookMyName" in stdout + stderr).to_equal(False)
        expect(self.world.read(f"{CRED}/OVH_APPLICATION_KEY")).to_equal("k")
        expect(self.world.exists(MARKER)).to_equal(False)

    def test_a_failed_trial_of_verified_credentials_removes_nothing(self) -> None:
        self.world.credentials()
        self.go()
        # A certificate for another name: the trial is made, credentials proved.
        self.world.set("openssl-san", SAN.format("other.example.org"))
        self.world.set("trial-exit", "1\n")
        self.world.forget_calls()
        status, stdout, stderr = self.go()
        expect(status).to_equal(1)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging"]
        )
        expect(self.NOT_KEPT in stdout + stderr).to_equal(False)
        expect(self.CHECK in stdout + stderr).to_equal(False)
        for name in self.BOTH:
            expect((name, self.world.exists(f"{CRED}/{name}"))).to_equal((name, True))
        expect(self.world.exists(MARKER)).to_equal(True)

    # An interruption leaves values that no trial has passed with: the next
    # run makes the trial, and does not take them as good.

    def _interrupted_after_a_password_typed_again(self) -> str:
        before = self._set_up_for_the_first_name()
        (self.world.root / CRED / "BOOKMYNAME_PASSWORD").unlink()
        self.world._stub("acme-certificate", 'kill -INT "$PPID"\nexit 0')
        status, stdout, stderr = self.go(typed=f"{CERT_PASSWORD}\n")
        expect(status).to_equal(130)
        expect(self.world.read(self.RENEW)).to_equal(before)
        expect(self.world.exists(self.PREV)).to_equal(False)
        control = shlex.quote(str(self.world.control))
        self.world._stub("acme-certificate", f'exit "$(cat {control}/trial-exit)"')
        self.world.forget_calls()
        return before

    def test_the_run_after_an_interruption_makes_the_trial_and_keeps_good_values(
        self,
    ) -> None:
        self._interrupted_after_a_password_typed_again()
        status, _, _ = self.go(typed="")
        expect(status).to_equal(0)
        expect([c for c in self.calls() if c.startswith("acme")]).to_equal(
            ["acme-certificate run --staging"]
        )
        expect(self.world.exists(MARKER)).to_equal(True)
        expect(self.world.read(f"{CRED}/BOOKMYNAME_PASSWORD")).to_equal(CERT_PASSWORD)

    def test_the_run_after_an_interruption_drops_the_values_when_the_trial_fails(
        self,
    ) -> None:
        self._interrupted_after_a_password_typed_again()
        self.world.set("trial-exit", "1\n")
        status, stdout, stderr = self.go(typed="")
        expect(status).to_equal(1)
        expect(self.NOT_KEPT in stdout + stderr).to_equal(True)
        for name in self.BOTH:
            expect((name, self.world.exists(f"{CRED}/{name}"))).to_equal((name, False))
        expect(self.world.exists(MARKER)).to_equal(False)

    def test_a_login_alone_is_dropped_with_a_failed_trial_and_both_are_asked_again(
        self,
    ) -> None:
        self.world.put(f"{CRED}/BOOKMYNAME_USERNAME", "wronglogin", 0o600)
        (self.world.root / "etc/meepearl-acme").chmod(0o700)
        (self.world.root / CRED).chmod(0o700)
        self.world.set("trial-exit", "1\n")
        status, stdout, stderr = self.go(typed=f"{CERT_PASSWORD}\n")
        expect(status).to_equal(1)
        expect(self.NOT_KEPT in stdout + stderr).to_equal(True)
        for name in self.BOTH:
            expect((name, self.world.exists(f"{CRED}/{name}"))).to_equal((name, False))
        self.world.set("trial-exit", "0\n")
        self.world.forget_calls()
        status, _, _ = self.typed()
        expect(status).to_equal(0)
        asks = [
            c
            for c in self.calls()
            if c.startswith("systemd-ask-password") and "--help" not in c
        ]
        expect(len(asks)).to_equal(2)
        expect(self.world.read(f"{CRED}/BOOKMYNAME_USERNAME")).to_equal(CERT_LOGIN)

    # The dry run.

    def test_a_dry_run_says_what_it_would_do_and_changes_nothing(self) -> None:
        world = _CertWorld(lego=None)
        self.addCleanup(remove_tree, world.base, True)
        before = world.snapshot()
        status, stdout, stderr = self.go(
            "--add-backports", "--email", CERT_EMAIL, "--dry-run", world=world
        )
        expect(status).to_equal(0)
        expect(world.snapshot()).to_equal(before)
        for line in (
            "[dry-run] apt-get update",
            "[dry-run] apt-get install -y -t trixie-backports lego",
            "[dry-run] would ask for the BookMyName login and keep it in "
            "/etc/meepearl-acme/credentials/BOOKMYNAME_USERNAME",
            "[dry-run] would ask for the BookMyName password and keep it in "
            "/etc/meepearl-acme/credentials/BOOKMYNAME_PASSWORD",
            "[dry-run] systemctl try-restart meepearl.service",
            "[dry-run] systemctl enable --now meepearl-acme-renew.timer",
        ):
            expect((line, line in stdout)).to_equal((line, True))
        expect(
            len(
                [
                    line
                    for line in stdout.splitlines()
                    if "acme-certificate" in line and line.startswith("[dry-run]")
                ]
            )
        ).to_equal(2)
        expect(stdout.splitlines()[-1]).to_equal("Dry run: nothing was changed.")
        expect(CERT_EMAIL in stdout + stderr).to_equal(False)
        expect(
            [
                c
                for c in world.shown()
                if c.split()[0]
                in (
                    "systemd-ask-password",
                    "apt-get",
                    "apt-cache",
                    "acme-certificate",
                    "systemctl",
                    "install",
                    "rm",
                    "mv",
                )
            ]
        ).to_equal([])


class CertificateTextTest(TestCase):
    def test_the_interruption_is_never_watched_in_a_dry_run(self) -> None:
        text = SCRIPT.read_text()
        body = text.split("\ncatch_interruption() {", 1)[1].split("\n}\n", 1)[0]
        expect(body.strip().splitlines()).to_equal(
            [
                "[ \"$DRY_RUN\" -eq 1 ] || trap 'put_renew_conf_back; exit 130' "
                "INT TERM HUP"
            ]
        )
        expect(text.count("trap '")).to_equal(1)

    def test_putting_the_settings_back_first_clears_the_watch(self) -> None:
        text = SCRIPT.read_text()
        body = text.split("\nput_renew_conf_back() {", 1)[1].split("\n}\n", 1)[0]
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        expect(lines[0]).to_equal('local file="$ROOT/etc/meepearl-acme/renew.conf"')
        expect(lines[1]).to_equal("trap - INT TERM HUP")

    def test_the_password_the_script_is_given_is_never_in_a_command_substitution(
        self,
    ) -> None:
        for number, line in _code_lines():
            expect(
                (
                    number,
                    bool(
                        re.search(
                            r"\$\([^)]*systemd-ask-password|`[^`]*systemd-ask-password",
                            line,
                        )
                    ),
                )
            ).to_equal((number, False))
        text = SCRIPT.read_text()
        expect("systemd-ask-password" in text).to_equal(True)
        # What is typed goes straight to a file: the line has the pipe and the file.
        lines = [
            line
            for _, line in _code_lines()
            if "systemd-ask-password" in line and "--help" not in line
        ]
        expect(all("| tr -d '\\n' >" in line for line in lines)).to_equal(True)

    def test_what_the_certificate_part_adds_to_usage_fits_in_80_columns(self) -> None:
        world = _World(RASPBERRY)
        self.addCleanup(remove_tree, world.base, True)
        status, stdout, _ = world.run("--help")
        expect(status).to_equal(0)
        done = subprocess.CompletedProcess([], 0, stdout, "")
        # (--help runs nothing else: it ends at the usage.)
        lines = done.stdout.splitlines()
        first = lines.index("Usage:") + 2
        added = lines[first:][:2]
        start = [
            i for i, line in enumerate(lines) if line.startswith("The certificate part")
        ][0]
        end = [i for i, line in enumerate(lines) if line.startswith("Raspberry Pi")][0]
        for line in added + lines[start:end]:
            expect((line, len(line) <= 80)).to_equal((line, True))
        expect("An address given to Let's Encrypt with the account" in stdout).to_equal(
            True
        )
        for word in (
            "--domain",
            "--dns-provider",
            "--email",
            "--add-backports",
            "certificate",
        ):
            expect((word, word in done.stdout)).to_equal((word, True))

    def test_the_settings_are_written_to_a_file_made_under_a_private_umask(
        self,
    ) -> None:
        # A stand-in cannot see the umask of a redirection of the shell itself:
        # the text is what is looked at. The redirection to the temporary file
        # is inside the subshell that begins with umask 077.
        lines = [line.strip() for _, line in _code_lines()]
        start = lines.index("write_renew_conf() {")
        end = lines.index("}", start)
        body = lines[slice(start, end)]
        umask = body.index("umask 077")
        redirection = [
            i for i, line in enumerate(body) if '>"$file.meepearl.tmp"' in line
        ]
        expect(len(redirection)).to_equal(1)
        expect(body[umask - 1]).to_equal("(")
        expect(umask < redirection[0] < body.index(")")).to_equal(True)

    def test_a_name_written_in_a_file_is_never_used_bare(self) -> None:
        # KEYRING_FOLDER, TLS_FOLDER and APT_SOURCE_URI hold the places as the
        # system names them. A line that reads or changes something goes through
        # "$ROOT$..."; the others are the lines of the one printf that writes
        # them as text for the system, and their definitions.
        names = r"\$\{?(?:KEYRING_FOLDER|TLS_FOLDER|APT_SOURCE_URI)\b"
        lines = dict(_code_lines())
        for number, line in lines.items():
            bare = re.search(r"(?<!\$ROOT)" + names, line)
            if not bare:
                continue
            previous = lines.get(number - 1, "").strip()
            writes_text = line.strip().startswith("printf ") or (
                previous.startswith("printf ") and previous.endswith("\\")
            )
            expect((number, line, writes_text)).to_equal((number, line, True))
        # And the test sees what it is meant to: the reads are there.
        expect(
            any(re.search(r"\$ROOT" + names, line) for line in lines.values())
        ).to_equal(True)

    def test_the_email_is_not_put_in_a_message(self) -> None:
        for number, line in _code_lines():
            if re.match(r"\s*(log|echo)\b", line):
                expect((number, "$EMAIL" in line or "${EMAIL" in line)).to_equal(
                    (number, False)
                )


# ---------------------------------------------------------------------------
# The firewall part (--only firewall): the checks, and the 5-minute trial.
# ---------------------------------------------------------------------------

FW_PROGRAM = "usr/lib/meepearl/firewall-load"
FW_PYTHON = "opt/venvs/meepearl/bin/python"
FW_TIMER = (
    "systemd-run --unit=meepearl-firewall-undo --on-active=5min"
    " --timer-property=AccuracySec=1s --timer-property=RemainAfterElapse=no"
)
FW_RULES = (
    "table inet meepearl {\n\t# the rules, as the stand-in says them\n"
    "\ttcp dport 5443 accept\n}\n"
)
FW_LISTEN = (
    "LISTEN 0      128          0.0.0.0:22         0.0.0.0:*\n"
    "LISTEN 0      4096               *:5443             *:*\n"
    "LISTEN 0      128             [::]:22            [::]:*\n"
    "LISTEN 0      4096   127.0.0.53%lo:53         0.0.0.0:*\n"
)
FW_HOME = "0      0      192.168.1.20:22      192.168.1.34:51514\n"
FW_SAID_AT_THE_END = (
    "The firewall is on for 5 minutes, as a trial.\n"
    "Open a NEW ssh session to this computer, and in it run:\n"
    "  sudo meepearl-setup-pi --only firewall --confirm\n"
    "Open it by this computer's local address (not its Internet one), and do not\n"
    "confirm from this session: it stays open whatever the firewall does.\n"
    "If the new session does not open, do nothing: after the 5 minutes the\n"
    "firewall is taken away by itself, and everything is as before.\n"
)
# The same, when the firewall that was on trial had been kept.
FW_SAID_WHEN_KEPT = (
    "The firewall you had kept is on trial again, with the settings as they are"
    " now.\n"
    "The firewall is on for 5 minutes, as a trial.\n"
    "Open a NEW ssh session to this computer, and in it run:\n"
    "  sudo meepearl-setup-pi --only firewall --confirm\n"
    "Open it by this computer's local address (not its Internet one), and do not\n"
    "confirm from this session: it stays open whatever the firewall does.\n"
    "If the new session does not open, do nothing: after the 5 minutes the\n"
    "firewall is taken away by itself, the one you had kept too: there is then\n"
    "no firewall of Meepearl's. Find why the session did not open, then run this\n"
    "again.\n"
)
FW_VPN_WARNING = (
    "A VPN interface ({name}) is here. The firewall goes by the address a\n"
    "connection comes from: from a private address (10.x, 192.168.x, fd\u2026) not\n"
    "under [internet] not_local, nothing is limited, as at home; from another\n"
    "one (such as 100.x), Meepearl's page alone, unless its network is under\n"
    "[internet] local_networks.\n"
)
FW_NO_PORT = (
    "Meepearl's firewall rules have no HTTPS port: the open connections cannot"
    " be told from visits of Meepearl's page."
)
FW_SS_LOST = (
    "ss gave lines this program does not understand: the open connections"
    " could not be checked."
)


def fw_open(peer: str) -> str:
    """What is said of a connection that the firewall would cut."""
    return (
        f"A connection is open from {peer}, which the firewall would limit to\n"
        "Meepearl's page: new connections from there would be refused.\n"
        "If it is your own session from home, it came by the Internet (IPv6)"
        " address\n"
        "of this computer: open a new session by its local address (for example\n"
        "ssh -4 pi@192.168.1.20) and run this again from there.\n"
        "If it is another network of yours (a VPN), add it under\n"
        "[internet] local_networks in /etc/meepearl/config.toml.\n"
        "If it is not yours (a visitor from the Internet), do not add it: wait until\n"
        "it has closed, or close the router's forwarding of that port, then run this\n"
        "again.\n"
        "Nothing was changed.\n"
    )


FW_FOLLOW = "firewall-load "  # The log of the stand-in: no argument.
# What changes the system, as the log of the stand-ins names it.
FW_CHANGING = (
    "systemd-run",
    "systemctl disable",
    "systemctl stop",
    "systemctl enable",
    "systemctl start",
    "firewall-load",
)
FW_UNIT = "meepearl-firewall.service"
FW_UNDO_TIMER = "meepearl-firewall-undo.timer"
FW_IS_WAITING = f"systemctl is-active --quiet {FW_UNDO_TIMER}"
FW_IS_KEPT = f"systemctl is-enabled --quiet {FW_UNIT}"
FW_ALREADY_KEPT = "The firewall is already kept: nothing waits to be confirmed.\n"
FW_CONFIRM_CALLS = [
    f"systemctl enable {FW_UNIT}",
    f"systemctl stop {FW_UNDO_TIMER}",
    f"systemctl start {FW_UNIT}",
]
FW_KEPT = (
    "The firewall is kept: from addresses that are not local, only Meepearl's"
    " page answers.\n"
    "To take it away: sudo meepearl-setup-pi --only firewall --undo\n"
)
FW_NOTHING_WAITS = (
    "No trial is waiting to be confirmed (the 5 minutes are over, the computer"
    " was restarted, or none was started): the firewall is not kept. Run the"
    " firewall part again: sudo meepearl-setup-pi --only firewall."
)
FW_UNDO_CALLS: List[str] = [
    FW_IS_WAITING,
    f"systemctl stop {FW_UNDO_TIMER}",
    f"systemctl disable --now {FW_UNIT}",
    FW_IS_KEPT,
    "firewall-load ",
]
FW_UNDONE = "Meepearl's firewall was taken away.\n"
RENEW_TIMER = "meepearl-acme-renew.timer"
CERT_UNDO_CALLS = [
    f"systemctl disable --now {RENEW_TIMER}",
    f"rm -f <root>/{DROPIN}",
    "systemctl try-restart meepearl.service",
]
CERT_UNDONE = (
    "Meepearl's page uses its own certificate again: browsers warn about it once\n"
    "more. The Let's Encrypt certificate is no longer renewed.\n"
    "The public name that the certificate part had set is gone with it: unless\n"
    "public_name is written in /etc/meepearl/config.toml, signing in with an\n"
    "access key, and from the Internet by that name, is off until the certificate\n"
    "part is run again.\n"
    "If the router forwards a port to this computer for Meepearl, remove that rule.\n"
    "Kept: the login and password of the DNS provider, the settings and the\n"
    "certificates (in /etc/meepearl-acme, /var/lib/meepearl-acme and\n"
    "/etc/meepearl/tls). Running the certificate part again takes them up.\n"
    "sudo apt purge meepearl removes them, and Meepearl with them.\n"
)


class _FirewallWorld(_World):
    """The world of the script's tests with the stand-ins the firewall part
    needs. Each logs its arguments and answers as a test says, from files in
    `control`; each refuses (98) a form the script may not use."""

    def __init__(self, files: dict[str, str] | None = None) -> None:
        super().__init__(
            {**RASPBERRY, "etc/os-release": TRIXIE} if files is None else files
        )
        self.control: pathlib.Path = self.base / "control"
        self.control.mkdir()
        for name, text in {
            "nft-tables": "table inet filter\n",
            "nft-list-exit": "0",
            "nft-check-exit": "0",
            "rules": FW_RULES,
            "rules-exit": "0",
            "check-err": "",
            "check-exit": "0",
            "local": "",
            "enabled": "1",
            "timer-active": "1",
            "firewalld": "1",
            "disable-exit": "0",
            "stop-exit": "0",
            "systemd-run-exit": "0",
            "ss-established": FW_HOME,
            "ss-listen": FW_LISTEN,
            "ss-exit": "0",
            "load-try-exit": "0",
            "load-follow-exit": "0",
            "enable-exit": "0",
            "start-exit": "0",
            "disable-now-exit": "0",
            # What `is-enabled` answers once `disable --now` has succeeded in
            # the run (1: it is no longer enabled); and the flag of it.
            "enabled-after-disable": "1",
        }.items():
            self.set(name, text)
        self.set("local", "192.168.1.34\n")
        c = shlex.quote(str(self.control))
        refuse = 'echo "{n}: not the form allowed: $*" >&2; exit 98'
        self._stub(
            "nft",
            'case "$*" in\n'
            f'  "list tables") cat {c}/nft-tables; exit "$(cat {c}/nft-list-exit)";;\n'
            f'  "-c -f -") cat > {c}/nft-stdin; exit "$(cat {c}/nft-check-exit)";;\n'
            f"  *) {refuse.format(n='nft')};;\nesac",
        )
        self._stub(
            "systemctl",
            'case "$*" in\n'
            '  "is-enabled --quiet meepearl-firewall.service")'
            f' [ -e {c}/disabled-now ] && exit "$(cat {c}/enabled-after-disable)";'
            f' exit "$(cat {c}/enabled)";;\n'
            '  "is-active --quiet meepearl-firewall-undo.timer")'
            f' exit "$(cat {c}/timer-active)";;\n'
            f'  "is-active --quiet firewalld") exit "$(cat {c}/firewalld)";;\n'
            '  "disable meepearl-firewall.service")'
            f' exit "$(cat {c}/disable-exit)";;\n'
            f'  "stop meepearl-firewall-undo.timer") exit "$(cat {c}/stop-exit)";;\n'
            '  "enable meepearl-firewall.service")'
            f' exit "$(cat {c}/enable-exit)";;\n'
            '  "start meepearl-firewall.service")'
            f' exit "$(cat {c}/start-exit)";;\n'
            '  "disable --now meepearl-firewall.service")'
            f" code=$(cat {c}/disable-now-exit);"
            f' [ "$code" = 0 ] && : > {c}/disabled-now; exit "$code";;\n'
            f"  *) {refuse.format(n='systemctl')};;\nesac",
        )
        self._stub(
            "systemd-run",
            f'[ "$*" = "{FW_TIMER[len("systemd-run "):]}" ] || {{ '
            f"{refuse.format(n='systemd-run')}; }}\n"
            f'exit "$(cat {c}/systemd-run-exit)"',
        )
        self._stub(
            "ss",
            'case "$*" in\n'
            f'  "-Htn state established") cat {c}/ss-established;;\n'
            f'  "-Htnl") cat {c}/ss-listen;;\n'
            f"  *) {refuse.format(n='ss')};;\nesac\n"
            f'exit "$(cat {c}/ss-exit)"',
        )
        self._program(
            FW_PYTHON,
            "python",
            'case "$*" in\n'
            '  "-I -m mariner.firewall rules")'
            f' cat {c}/rules; exit "$(cat {c}/rules-exit)";;\n'
            f'  "-I -m mariner.firewall check") cat {c}/check-err >&2;'
            f' exit "$(cat {c}/check-exit)";;\n'
            '  "-I -m mariner.firewall local "*) [ "$#" -eq 5 ] || exit 98;'
            f' grep -qxF -- "$5" {c}/local; exit $?;;\n'
            f"  *) {refuse.format(n='python')};;\nesac",
        )
        self._program(
            FW_PROGRAM,
            "firewall-load",
            'case "$*" in\n'
            f'  try) exit "$(cat {c}/load-try-exit)";;\n'
            f'  "") exit "$(cat {c}/load-follow-exit)";;\n'
            f"  *) {refuse.format(n='firewall-load')};;\nesac",
        )

    def _program(self, name: str, shown: str, body: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "#!/bin/sh\n"
            f'echo "{shown} $*" >> {shlex.quote(str(self.calls_log))}\n{body}\n'
        )
        path.chmod(0o755)

    def set(self, name: str, text: str) -> None:
        (self.control / name).write_text(text)

    def put(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def remove(self, name: str) -> None:
        (self.bin / name).unlink()

    def run(
        self, *arguments: str, extra_env: dict[str, str] | None = None
    ) -> tuple[int, str, str]:
        # `disable --now` is remembered for one run only.
        (self.control / "disabled-now").unlink(missing_ok=True)
        return super().run(*arguments, extra_env=extra_env)

    def shown(self) -> list[str]:
        return [
            call.replace(str(self.root), "<root>")
            for call in self.calls()
            if not call.startswith(("id", "getent"))
        ]

    def changes(self) -> list[str]:
        return [c for c in self.shown() if c.startswith(FW_CHANGING)]


class FirewallStandInsTest(TestCase):
    def setUp(self) -> None:
        self.world = _FirewallWorld()
        self.addCleanup(remove_tree, self.world.base, True)

    def call(self, program: str, *arguments: str, stdin: str = "") -> tuple[int, str]:
        done = subprocess.run(
            [program, *arguments],
            env={"PATH": str(self.world.bin)},
            input=stdin,
            capture_output=True,
            text=True,
            timeout=20,
        )
        return done.returncode, done.stdout

    def bin(self, name: str) -> str:
        return str(self.world.bin / name)

    def test_each_stand_in_refuses_a_form_the_script_may_not_use(self) -> None:
        python = str(self.world.root / FW_PYTHON)
        load = str(self.world.root / FW_PROGRAM)
        for program, arguments in (
            (self.bin("nft"), ("flush", "ruleset")),
            (self.bin("nft"), ("delete", "table", "inet", "meepearl")),
            (self.bin("nft"), ("-f", "-")),
            (self.bin("systemctl"), ("enable", "ufw.service")),
            (self.bin("systemctl"), ("start", "ufw.service")),
            (self.bin("systemctl"), ("disable", "--now", "ufw.service")),
            (self.bin("systemctl"), ("disable", "--now")),
            (self.bin("systemctl"), ("enable", "--now", "meepearl-firewall.service")),
            (self.bin("systemctl"), ("stop", "meepearl-firewall.service")),
            (self.bin("systemctl"), ("stop", "ufw")),
            (self.bin("systemctl"), ("disable", "ufw")),
            (self.bin("systemctl"), ("is-active", "ssh")),
            (self.bin("systemd-run"), ("--on-active=5min", "nft", "flush")),
            (self.bin("systemd-run"), ("--unit=other",)),
            (self.bin("ss"), ("-tn",)),
            (python, ("-m", "mariner.firewall", "rules")),
            (python, ("-I", "-m", "mariner.firewall", "off")),
            (python, ("-I", "-m", "mariner.firewall", "local")),
            (load, ("off",)),
            (load, ("try", "now")),
        ):
            status, _ = self.call(program, *arguments)
            expect((program, arguments, status)).to_equal((program, arguments, 98))

    def test_the_stand_ins_answer_as_they_are_set(self) -> None:
        expect(self.call(self.bin("nft"), "list", "tables")).to_equal(
            (0, "table inet filter\n")
        )
        self.world.set("nft-list-exit", "1")
        expect(self.call(self.bin("nft"), "list", "tables")[0]).to_equal(1)
        status, _ = self.call(self.bin("nft"), "-c", "-f", "-", stdin="the rules")
        expect(status).to_equal(0)
        expect((self.world.control / "nft-stdin").read_text()).to_equal("the rules")
        self.world.set("nft-check-exit", "1")
        expect(self.call(self.bin("nft"), "-c", "-f", "-")[0]).to_equal(1)
        self.world.set("enabled", "0")
        status, _ = self.call(
            self.bin("systemctl"), "is-enabled", "--quiet", "meepearl-firewall.service"
        )
        expect(status).to_equal(0)
        expect(self.call(self.bin("ss"), "-Htnl")).to_equal((0, FW_LISTEN))
        python = str(self.world.root / FW_PYTHON)
        expect(self.call(python, "-I", "-m", "mariner.firewall", "rules")).to_equal(
            (0, FW_RULES)
        )
        base = (python, "-I", "-m", "mariner.firewall", "local")
        expect(self.call(*base, "192.168.1.34")[0]).to_equal(0)
        expect(self.call(*base, "8.8.8.8")[0]).to_equal(1)
        # One address at a time: the script is to name the first one refused.
        expect(self.call(*base, "192.168.1.34", "8.8.8.8")[0]).to_equal(98)
        load = str(self.world.root / FW_PROGRAM)
        self.world.set("load-try-exit", "3")
        expect(self.call(load, "try")[0]).to_equal(3)
        expect(self.call(load)[0]).to_equal(0)

    def test_the_stand_ins_answer_the_forms_of_confirm_and_undo(self) -> None:
        systemctl = self.bin("systemctl")
        for name, arguments in (
            ("enable-exit", ("enable", FW_UNIT)),
            ("start-exit", ("start", FW_UNIT)),
            ("disable-now-exit", ("disable", "--now", FW_UNIT)),
            ("stop-exit", ("stop", FW_UNDO_TIMER)),
        ):
            expect((name, self.call(systemctl, *arguments)[0])).to_equal((name, 0))
            self.world.set(name, "3")
            expect((name, self.call(systemctl, *arguments)[0])).to_equal((name, 3))
        expect(self.world.shown()[:2]).to_equal(
            [f"systemctl enable {FW_UNIT}", f"systemctl enable {FW_UNIT}"]
        )

    def test_the_stand_ins_log_what_they_were_given(self) -> None:
        self.call(self.bin("systemd-run"), *FW_TIMER.split()[1:])
        self.call(str(self.world.root / FW_PROGRAM), "try")
        expect(self.world.shown()).to_equal([FW_TIMER, "firewall-load try"])


class FirewallTest(TestCase):
    def setUp(self) -> None:
        self.world = _FirewallWorld()
        self.addCleanup(remove_tree, self.world.base, True)

    def go(
        self, *arguments: str, world: "_FirewallWorld | None" = None, only: bool = True
    ) -> tuple[int, str, str]:
        world = world or self.world
        status, stdout, stderr = world.run(
            *(("--only", "firewall") if only else ()), *arguments
        )
        # (What the script says of the root folder of the test is not its.)
        said = [
            line
            for line in stderr.splitlines(True)
            if not line.startswith("[meepearl-setup] working under")
        ]
        return status, stdout, "".join(said)

    def refused(self, said: str, *arguments: str) -> str:
        """Run, and expect the script to refuse as said, with nothing changed."""
        before = self.world.snapshot()
        self.world.forget_calls()
        status, stdout, stderr = self.go(*arguments)
        expect((status, said in stderr, stdout.count(said))).to_equal((1, True, 0))
        if "Install the meepearl package" not in said:
            expect(stderr.rstrip().endswith("Nothing was changed.")).to_equal(True)
        expect(self.world.snapshot()).to_equal(before)
        expect(self.world.changes()).to_equal([])
        return stderr

    def changes(self) -> list[str]:
        return self.world.changes()

    def established(self, text: str, listen: str = FW_LISTEN) -> None:
        self.world.set("ss-established", text)
        self.world.set("ss-listen", listen)

    # What is refused, before anything is changed. Each is a way to be
    # refused: (what is done to the world, what is said).

    def scenarios(self) -> dict[str, tuple[Callable[[], object], str]]:
        w = self.world
        return {
            "no program": (
                lambda: (w.root / FW_PROGRAM).unlink(),
                "The package is not complete: reinstall meepearl.",
            ),
            "no python": (
                lambda: (w.root / FW_PYTHON).unlink(),
                "The package is not complete: reinstall meepearl.",
            ),
            "no account": (
                lambda: w.remove("meepearl"),
                "Install the meepearl package first.",
            ),
            "bookworm": (
                lambda: w.put("etc/os-release", BOOKWORM),
                "The firewall part needs Debian 13 (trixie) or Raspberry Pi OS"
                " based on it.",
            ),
            "no os-release": (
                lambda: (w.root / "etc/os-release").unlink(),
                "Debian 13 (trixie)",
            ),
            "no nft": (
                lambda: w.remove("nft"),
                "nftables is not installed: sudo apt install nftables, then run"
                " this again.",
            ),
            "nft cannot list": (
                lambda: w.set("nft-list-exit", "1"),
                "nftables is not installed: sudo apt install nftables, then run"
                " this again.",
            ),
            "no systemd-run": (
                lambda: w.remove("systemd-run"),
                "systemd-run is not installed",
            ),
            "ufw": (
                lambda: w.put("etc/ufw/ufw.conf", "# x\nENABLED=yes\nLOGLEVEL=low\n"),
                "Another firewall manager (ufw) is in charge on this computer:"
                " add Meepearl's rule there instead.",
            ),
            "firewalld": (
                lambda: w.set("firewalld", "0"),
                "Another firewall manager (firewalld) is in charge on this"
                " computer: add Meepearl's rule there instead.",
            ),
            "settings": (
                lambda: (
                    w.set("check-exit", "1"),
                    w.set(
                        "check-err",
                        "[internet] local_networks: 'everything'\n"
                        "[internet] not_local: 5\n",
                    ),
                ),
                "[internet] local_networks: 'everything'\n[internet] not_local: 5\n",
            ),
            "no rules": (
                lambda: w.set("rules-exit", "1"),
                "Meepearl's firewall rules could not be made.",
            ),
            "blank rules": (
                lambda: w.set("rules", " \n\t\n"),
                "Meepearl's firewall rules could not be made.",
            ),
            "nft refuses": (
                lambda: w.set("nft-check-exit", "1"),
                "nft refused Meepearl's firewall rules.",
            ),
            "open connection": (
                lambda: self.established(
                    "0 0 192.168.1.20:22 203.0.113.9:40000\n" + FW_HOME
                ),
                fw_open("203.0.113.9").removesuffix("Nothing was changed.\n"),
            ),
            "no https port": (
                lambda: w.set("rules", "table inet meepearl {\n}\n"),
                FW_NO_PORT,
            ),
            "ss lines not understood": (
                lambda: self.established(
                    "ESTAB 0 0 192.168.1.20:22 192.168.1.34:51514\n"
                ),
                FW_SS_LOST,
            ),
            "no ss": (
                lambda: w.remove("ss"),
                "ss is not installed (package iproute2).",
            ),
            "ss fails": (lambda: w.set("ss-exit", "1"), "ss could not list"),
        }

    def refuse(self, name: str) -> None:
        change, said = self.scenarios()[name]
        change()
        self.refused(said)

    def test_refused_without_the_package(self) -> None:
        self.refuse("no program")

    def test_refused_without_the_python_of_the_package(self) -> None:
        self.refuse("no python")

    def test_refused_without_the_account(self) -> None:
        self.refuse("no account")

    def test_refused_when_not_root(self) -> None:
        world = _FirewallWorld()
        self.addCleanup(remove_tree, world.base, True)
        world._stub("id", "echo 1000; exit 0")
        status, _, stderr = self.go(world=world)
        expect((status, "must be run as root" in stderr)).to_equal((1, True))
        expect(world.changes()).to_equal([])

    def test_refused_off_trixie(self) -> None:
        self.refuse("bookworm")

    def test_refused_without_an_os_release(self) -> None:
        self.refuse("no os-release")

    def test_the_certificate_part_still_checks_trixie(self) -> None:
        world = _CertWorld()
        self.addCleanup(remove_tree, world.base, True)
        world.put("etc/os-release", BOOKWORM)
        status, _, stderr = world.run("--only", "certificate", "--domain", CERT_DOMAIN)
        expect(status).to_equal(1)
        expect(
            "The certificate part needs Debian 13 (trixie) or Raspberry Pi OS "
            "based on it. Nothing was changed." in stderr
        ).to_equal(True)
        # One test of Debian 13 for both parts.
        text = SCRIPT.read_text()
        expect(text.count("\nis_trixie() {")).to_equal(1)
        expect(text.count("if ! is_trixie; then")).to_equal(2)
        expect(
            "codename" in text.split("\nis_trixie() {", 1)[1].split("\n}\n")[0]
        ).to_equal(True)

    def test_refused_without_nft(self) -> None:
        self.refuse("no nft")

    def test_refused_when_nft_cannot_list(self) -> None:
        self.refuse("nft cannot list")

    def test_refused_without_systemd_run(self) -> None:
        self.refuse("no systemd-run")

    def test_refused_when_ufw_is_enabled(self) -> None:
        self.refuse("ufw")

    def test_ufw_installed_but_not_enabled_is_fine(self) -> None:
        for text in ("ENABLED=no\n", "# ENABLED=yes\n", "", "XENABLED=yes\n"):
            self.world.put("etc/ufw/ufw.conf", text)
            status, _, stderr = self.go()
            expect((text, status, stderr)).to_equal((text, 0, ""))

    def test_refused_when_firewalld_is_active(self) -> None:
        self.refuse("firewalld")

    def test_refused_when_a_network_of_the_settings_cannot_be_read(self) -> None:
        self.refuse("settings")
        expect(
            self.world.shown()[-1:] == ["python -I -m mariner.firewall check"]
            or "python -I -m mariner.firewall check" in self.world.shown()
        ).to_equal(True)

    def test_refused_when_the_rules_cannot_be_made(self) -> None:
        self.refuse("no rules")
        self.refuse("blank rules")

    def test_refused_when_nft_refuses_the_rules(self) -> None:
        self.refuse("nft refuses")
        expect((self.world.control / "nft-stdin").read_text()).to_equal(FW_RULES)

    def test_the_checks_are_made_in_this_order(self) -> None:
        # Everything is wrong at once: each refusal is said in its turn as the
        # one before it is put right.
        w = self.world
        for name in (
            "no account",
            "no program",
            "bookworm",
            "no nft",
            "no systemd-run",
            "ufw",
            "firewalld",
            "settings",
            "no rules",
            "nft refuses",
            "no ss",
            "open connection",
        ):
            self.scenarios()[name][0]()
        order = []
        undo = {
            "no account": lambda: w._stub("meepearl", "exit 0"),
            "no program": lambda: w._program(FW_PROGRAM, "firewall-load", "exit 0"),
            "bookworm": lambda: w.put("etc/os-release", TRIXIE),
            "no nft": lambda: w._stub("nft", self._nft_body()),
            "no systemd-run": lambda: w._stub("systemd-run", "exit 0"),
            "ufw": lambda: w.put("etc/ufw/ufw.conf", "ENABLED=no\n"),
            "firewalld": lambda: w.set("firewalld", "1"),
            "settings": lambda: w.set("check-exit", "0"),
            "no rules": lambda: w.set("rules-exit", "0"),
            "nft refuses": lambda: w.set("nft-check-exit", "0"),
            "no ss": lambda: w._stub("ss", self._ss_body()),
            "open connection": lambda: w.set("local", "203.0.113.9\n192.168.1.34\n"),
        }
        for name, put_right in undo.items():
            status, _, stderr = self.go()
            said = self.scenarios()[name][1]
            order.append((name, status, said in stderr))
            put_right()
        expect(order).to_equal([(name, 1, True) for name in undo])

    def _nft_body(self) -> str:
        c = shlex.quote(str(self.world.control))
        return (
            'case "$*" in\n'
            f'  "list tables") cat {c}/nft-tables; exit 0;;\n'
            f'  "-c -f -") cat > {c}/nft-stdin; exit "$(cat {c}/nft-check-exit)";;\n'
            "  *) exit 98;;\nesac"
        )

    def _ss_body(self) -> str:
        c = shlex.quote(str(self.world.control))
        return (
            'case "$*" in\n'
            f'  "-Htn state established") cat {c}/ss-established;;\n'
            f'  "-Htnl") cat {c}/ss-listen;;\n'
            "  *) exit 98;;\nesac"
        )

    # What is open now (ss).

    def peers_asked(self) -> list[str]:
        prefix = "python -I -m mariner.firewall local "
        return [
            c.removeprefix(prefix) for c in self.world.shown() if c.startswith(prefix)
        ]

    def test_refused_when_a_connection_is_open_from_an_address_that_is_not_local(
        self,
    ) -> None:
        self.refuse("open connection")

    def test_a_connection_is_judged_by_its_peer_in_each_notation(self) -> None:
        listen = FW_LISTEN
        for established, local, peer in (
            # IPv4, a public address: refused, named.
            ("0 0 192.168.1.20:22 203.0.113.9:51514", "", "203.0.113.9"),
            # IPv6, between brackets.
            (
                "0 0 [2a01:e0a:1:2::5]:22 [2a01:e0a:1:2::9]:40222",
                "",
                "2a01:e0a:1:2::9",
            ),
            # Mapped: named as the IPv4 address it is.
            (
                "0 0 [::ffff:192.168.1.20]:22 [::ffff:203.0.113.9]:51514",
                "",
                "203.0.113.9",
            ),
            # Link-local, with its zone: named without it.
            ("0 0 [fe80::5%eth0]:22 [fe80::1%eth0]:40222", "", "fe80::1"),
            # 100.64.0.0/10 is not local to Meepearl unless said.
            ("0 0 192.168.1.20:22 100.64.1.2:51514", "", "100.64.1.2"),
        ):
            with self.subTest(established=established):
                self.world.set("local", local)
                self.established(established + "\n", listen)
                self.refused(f"A connection is open from {peer}, which")
                expect(self.peers_asked()).to_equal([peer])
                self.world.forget_calls()

    def test_what_is_local_is_the_python_of_the_package_to_say(self) -> None:
        for established, local, peer in (
            (
                "0 0 192.168.1.20:22 192.168.1.34:51514",
                "192.168.1.34\n",
                "192.168.1.34",
            ),
            (
                "0 0 [2a01:e0a:1:2::5]:22 [2a01:e0a:1:2::9]:40222",
                "2a01:e0a:1:2::9\n",
                "2a01:e0a:1:2::9",
            ),
            (
                "0 0 [::ffff:192.168.1.20]:22 [::ffff:192.168.1.34]:51514",
                "192.168.1.34\n",
                "192.168.1.34",
            ),
            ("0 0 [fe80::5%eth0]:22 [fe80::1%eth0]:40222", "fe80::1\n", "fe80::1"),
            ("0 0 192.168.1.20:22 10.1.2.3:51514", "10.1.2.3\n", "10.1.2.3"),
        ):
            with self.subTest(established=established):
                self.world.set("local", local)
                self.established(established + "\n")
                self.world.forget_calls()
                status, _, stderr = self.go()
                expect((status, stderr)).to_equal((0, ""))
                expect(self.peers_asked()).to_equal([peer])

    def test_no_connection_at_all_is_fine(self) -> None:
        self.established("")
        status, _, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(self.peers_asked()).to_equal([])

    def test_a_connection_from_this_computer_to_itself_is_not_asked_about(self) -> None:
        self.established(
            "0 0 127.0.0.1:5050 127.0.0.1:40000\n"
            "0 0 [::1]:22 [::1]:50000\n"
            "0 0 [::ffff:127.0.0.1]:22 [::ffff:127.0.0.1]:50001\n"
        )
        status, _, _ = self.go()
        expect(status).to_equal(0)
        expect(self.peers_asked()).to_equal([])

    def test_an_outgoing_connection_is_not_counted(self) -> None:
        # The local port is one nothing listens on: this computer called out.
        self.established(
            "0 0 192.168.1.20:40000 8.8.8.8:443\n"
            "0 0 [2a01:e0a:1:2::5]:40001 [2606:4700::1111]:443\n"
        )
        status, _, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(self.peers_asked()).to_equal([])

    def test_an_incoming_connection_from_a_public_address_is_refused(self) -> None:
        self.established("0 0 192.168.1.20:22 8.8.8.8:41000\n")
        self.refused("A connection is open from 8.8.8.8, which")

    def test_the_ports_that_are_listened_on_are_read_in_each_notation(self) -> None:
        for port, local in (
            (22, "0.0.0.0:22"),
            (6000, "*:6000"),
            (2222, "[::]:2222"),
            (53, "127.0.0.53%lo:53"),
            (8080, "[2a01:e0a:1:2::5]:8080"),
        ):
            with self.subTest(port=port):
                self.world.set("ss-listen", f"LISTEN 0 128 {local} 0.0.0.0:*\n")
                self.established(
                    f"0 0 192.168.1.20:{port} 203.0.113.9:41000\n",
                    f"LISTEN 0 128 {local} 0.0.0.0:*\n",
                )
                self.refused("A connection is open from 203.0.113.9")
                self.world.forget_calls()

    def test_every_peer_is_asked_once_and_the_first_refused_is_named(self) -> None:
        self.world.set("local", "192.168.1.34\n192.168.1.35\n")
        self.established(
            "0 0 192.168.1.20:22 192.168.1.34:51514\n"
            "0 0 192.168.1.20:22 192.168.1.34:51515\n"
            "0 0 192.168.1.20:22 192.168.1.35:51516\n"
            "0 0 192.168.1.20:22 203.0.113.9:51517\n"
            "0 0 192.168.1.20:22 198.51.100.4:51518\n"
        )
        self.refused("A connection is open from 203.0.113.9, which")
        expect(self.peers_asked()).to_equal(
            ["192.168.1.34", "192.168.1.35", "203.0.113.9"]
        )

    def test_blank_lines_are_passed_over(self) -> None:
        self.established("\n   \n" + FW_HOME + "\n")
        status, _, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(self.peers_asked()).to_equal(["192.168.1.34"])

    def test_the_refusal_for_an_open_connection_is_the_whole_advice(self) -> None:
        self.established("0 0 192.168.1.20:22 203.0.113.9:40000\n")
        status, stdout, stderr = self.go()
        expect((status, stdout)).to_equal((1, ""))
        expect(stderr).to_equal(fw_open("203.0.113.9"))
        for line in stderr.splitlines():
            expect((line, len(line) <= 80)).to_equal((line, True))

    def test_a_visit_of_the_page_of_mariner_does_not_stop_the_trial(self) -> None:
        self.established("0 0 192.168.1.20:5443 203.0.113.9:40000\n")
        status, _, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(self.peers_asked()).to_equal([])
        expect(FW_TIMER in self.world.shown()).to_equal(True)

    def test_the_same_address_on_another_port_is_still_refused(self) -> None:
        self.established("0 0 192.168.1.20:22 203.0.113.9:40000\n")
        self.refused("A connection is open from 203.0.113.9, which")

    def test_a_visitor_on_another_port_is_told_to_wait_or_close_the_forwarding(
        self,
    ) -> None:
        self.established("0 0 192.168.1.20:22 203.0.113.9:40000\n")
        status, _, stderr = self.go()
        expect(status).to_equal(1)
        expect(
            "If it is not yours (a visitor from the Internet), do not add it: wait"
            " until\nit has closed, or close the router's forwarding of that port,"
            " then run this\nagain.\nNothing was changed.\n" in stderr
        ).to_equal(True)

    def test_a_visitor_that_is_also_connected_elsewhere_is_named(self) -> None:
        self.established(
            "0 0 192.168.1.20:5443 203.0.113.9:40000\n"
            "0 0 192.168.1.20:22 203.0.113.9:40001\n"
        )
        self.refused("A connection is open from 203.0.113.9, which")
        expect(self.peers_asked()).to_equal(["203.0.113.9"])

    def test_the_port_that_is_skipped_follows_the_rules(self) -> None:
        self.world.set("rules", FW_RULES.replace("5443", "8443"))
        listen = FW_LISTEN + "LISTEN 0 4096 *:8443 *:*\n"
        self.established("0 0 192.168.1.20:8443 203.0.113.9:40000\n", listen)
        status, _, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(self.peers_asked()).to_equal([])
        # 5443 is no longer Meepearl's port: someone listening there is cut.
        self.established("0 0 192.168.1.20:5443 203.0.113.9:40000\n", listen)
        self.refused("A connection is open from 203.0.113.9, which")

    def test_the_port_is_read_from_the_accept_line_of_tcp_only(self) -> None:
        # (udp dport 67 is the router's, and a comment is not a rule.)
        rules = (
            "table inet meepearl {\n\t# tcp dport 1 accept\n"
            "\tip saddr 0.0.0.0 udp dport 67 accept\n"
            "\ttcp dport 8443 accept\n}\n"
        )
        self.world.set("rules", rules)
        listen = FW_LISTEN + "LISTEN 0 4096 *:8443 *:*\n"
        self.established("0 0 192.168.1.20:8443 203.0.113.9:40000\n", listen)
        status, _, _ = self.go()
        expect(status).to_equal(0)

    def test_refused_when_the_rules_have_no_https_port(self) -> None:
        self.refuse("no https port")

    def test_refused_when_ss_gives_lines_that_are_not_the_columns_expected(
        self,
    ) -> None:
        for text in (
            "ESTAB 0 0 192.168.1.20:22 192.168.1.34:51514\n",
            "\n" + FW_HOME + "nonsense\n",
            "0 0 192.168.1.20 192.168.1.34:51514\n",
        ):
            with self.subTest(text=text):
                self.established(text)
                self.refused(FW_SS_LOST)
        self.established(FW_HOME, "LISTEN 0 128 0.0.0.0 0.0.0.0:*\n")
        self.refused(FW_SS_LOST)
        self.established(FW_HOME, "State Recv-Q Send-Q Local Peer\n")
        self.refused(FW_SS_LOST)

    def test_empty_ss_output_is_fine(self) -> None:
        self.established("", "")
        status, _, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))

    def test_refused_without_ss(self) -> None:
        self.refuse("no ss")

    def test_refused_when_ss_fails(self) -> None:
        self.refuse("ss fails")

    def test_every_refusal_changes_nothing(self) -> None:
        reads = {
            "nft list tables",
            "nft -c -f -",
            "ss -Htnl",
            "ss -Htn state established",
        }
        for name in self.scenarios():
            with self.subTest(name=name):
                world = _FirewallWorld()
                self.addCleanup(remove_tree, world.base, True)
                self.world = world
                change, said = self.scenarios()[name]
                change()
                before = world.snapshot()
                world.forget_calls()
                status, stdout, stderr = self.go()
                expect((name, status)).to_equal((name, 1))
                expect((name, said in stderr)).to_equal((name, True))
                expect(world.snapshot()).to_equal(before)
                expect((name, world.changes())).to_equal((name, []))
                done = {
                    c
                    for c in world.shown()
                    if c.split()[0] in ("nft", "ss", "systemd-run", "systemctl")
                }
                expect(
                    (
                        name,
                        sorted(
                            c
                            for c in done
                            if c.startswith("systemctl") and "is-" not in c
                        ),
                    )
                ).to_equal((name, []))
                expect(
                    (
                        name,
                        sorted(
                            c
                            for c in done
                            if c.startswith(("nft", "ss")) and c not in reads
                        ),
                    )
                ).to_equal((name, []))

    # Warnings: said, and the run goes on.

    def test_a_vpn_interface_is_a_warning(self) -> None:
        for name in ("tailscale0", "wg0", "tun1", "zt5u4abcde"):
            with self.subTest(name=name):
                self.world.forget_calls()
                (self.world.root / "sys/class/net" / name).mkdir(parents=True)
                status, _, stderr = self.go()
                expect(status).to_equal(0)
                expect(FW_VPN_WARNING.format(name=name) in stderr).to_equal(True)
                expect(FW_TIMER in self.world.shown()).to_equal(True)
                (self.world.root / "sys/class/net" / name).rmdir()

    def test_the_vpn_warning_fits_in_80_columns(self) -> None:
        # The longest name Linux gives an interface is 15 characters.
        name = "tailscale012345"
        (self.world.root / "sys/class/net" / name).mkdir(parents=True)
        _, _, stderr = self.go()
        expect(FW_VPN_WARNING.format(name=name) in stderr).to_equal(True)
        for line in FW_VPN_WARNING.format(name=name).splitlines():
            expect((line, len(line) <= 80)).to_equal((line, True))
        expect(stderr.count("A VPN interface")).to_equal(1)

    def test_other_interfaces_are_not_a_warning(self) -> None:
        for name in ("eth0", "wlan0", "lo", "docker0", "br0"):
            (self.world.root / "sys/class/net" / name).mkdir(parents=True)
        status, _, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))

    def test_container_tables_are_a_warning(self) -> None:
        for tables in ("table ip nat\n", "table inet filter\ntable ip6 nat\n"):
            with self.subTest(tables=tables):
                self.world.set("nft-tables", tables)
                self.world.forget_calls()
                status, _, stderr = self.go()
                expect(status).to_equal(0)
                expect(
                    "Ports published by containers (Docker) are not covered by"
                    " this firewall." in stderr
                ).to_equal(True)
                expect(FW_TIMER in self.world.shown()).to_equal(True)
        self.world.set("nft-tables", "table ip filter\ntable inet natural\n")
        status, _, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))

    def test_a_warning_is_said_only_when_every_check_passed(self) -> None:
        (self.world.root / "sys/class/net/wg0").mkdir(parents=True)
        self.world.set("nft-tables", "table ip nat\n")
        for name in ("nft refuses", "open connection"):
            with self.subTest(name=name):
                world = _FirewallWorld()
                self.addCleanup(remove_tree, world.base, True)
                self.world = world
                (world.root / "sys/class/net/wg0").mkdir(parents=True)
                world.set("nft-tables", "table ip nat\n")
                self.scenarios()[name][0]()
                status, _, stderr = self.go()
                expect(
                    (status, "A VPN interface" in stderr, "Docker" in stderr)
                ).to_equal((1, False, False))

    # The trial.

    def test_the_table_of_an_earlier_trial_is_taken_away_then_the_timer_then_the_load(
        self,
    ) -> None:
        # Neither kept nor on trial: the follow load (no argument) comes first.
        status, stdout, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(self.changes()).to_equal([FW_FOLLOW, FW_TIMER, "firewall-load try"])

    def test_a_kept_firewall_is_stopped_before_anything_else(self) -> None:
        self.world.set("enabled", "0")
        self.world.set("timer-active", "1")
        status, _, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(self.changes()).to_equal(
            [
                f"systemctl disable --now {FW_UNIT}",
                FW_FOLLOW,
                FW_TIMER,
                "firewall-load try",
            ]
        )

    def test_a_service_still_enabled_after_being_disabled_is_not_put_on_trial(
        self,
    ) -> None:
        self.world.set("enabled", "0")
        self.world.set("enabled-after-disable", "0")
        self.world.set("timer-active", "0")
        status, stdout, stderr = self.go()
        expect((status, stdout)).to_equal((1, ""))
        expect(stderr).to_equal(
            f"{FW_UNIT} is still enabled after being disabled (it was enabled by"
            " another way than this script's): no trial was started. See"
            f" systemctl is-enabled {FW_UNIT}.\n"
            "The firewall you had kept is off now: sudo systemctl start"
            f" {FW_UNIT} puts it back.\n"
        )
        expect(self.changes()).to_equal([f"systemctl disable --now {FW_UNIT}"])
        expect(self.world.shown().count(FW_IS_KEPT)).to_equal(2)
        expect(FW_TIMER in self.world.shown()).to_equal(False)
        expect(FW_FOLLOW in self.world.shown()).to_equal(False)

    def test_an_ordinary_kept_firewall_is_asked_twice_and_goes_on(self) -> None:
        self.world.set("enabled", "0")
        status, _, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(self.world.shown().count(FW_IS_KEPT)).to_equal(2)

    def test_a_timer_still_running_is_stopped_and_the_service_is_left(self) -> None:
        self.world.set("timer-active", "0")
        self.go()
        expect(self.changes()).to_equal(
            [
                f"systemctl stop {FW_UNDO_TIMER}",
                FW_FOLLOW,
                FW_TIMER,
                "firewall-load try",
            ]
        )

    def test_a_kept_firewall_and_a_timer_are_both_put_aside_in_that_order(
        self,
    ) -> None:
        self.world.set("enabled", "0")
        self.world.set("timer-active", "0")
        status, _, _ = self.go()
        expect(status).to_equal(0)
        expect(self.changes()).to_equal(
            [
                f"systemctl disable --now {FW_UNIT}",
                f"systemctl stop {FW_UNDO_TIMER}",
                FW_FOLLOW,
                FW_TIMER,
                "firewall-load try",
            ]
        )

    def test_nothing_is_loaded_when_the_service_or_the_timer_cannot_be_put_aside(
        self,
    ) -> None:
        for answer, command, said in (
            (
                "enabled",
                f"systemctl disable --now {FW_UNIT}",
                f"{FW_UNIT} could not be disabled and stopped: no trial was"
                " started, and the firewall may be as it was or half undone"
                f" (see systemctl status {FW_UNIT}).\n",
            ),
            (
                "timer-active",
                f"systemctl stop {FW_UNDO_TIMER}",
                "The timer of an earlier trial could not be stopped: the"
                " firewall was not loaded.\n",
            ),
        ):
            with self.subTest(command=command):
                self.world.set(
                    "enabled" if answer == "enabled" else "timer-active", "0"
                )
                self.world.set(
                    "disable-now-exit" if answer == "enabled" else "stop-exit", "1"
                )
                self.world.forget_calls()
                status, _, stderr = self.go()
                expect(status).to_equal(1)
                expect(stderr.startswith(said)).to_equal(True)
                expect(self.changes()[-1]).to_equal(command)
                expect(FW_TIMER in self.world.shown()).to_equal(False)
                expect(FW_FOLLOW in self.world.shown()).to_equal(False)
                self.world.set("enabled", "1")
                self.world.set("timer-active", "1")
                self.world.set("disable-now-exit", "0")
                self.world.set("stop-exit", "0")

    def test_a_timer_of_an_earlier_trial_that_stays_says_the_kept_firewall_is_off(
        self,
    ) -> None:
        self.world.set("enabled", "0")
        self.world.set("timer-active", "0")
        self.world.set("stop-exit", "1")
        status, _, stderr = self.go()
        expect(status).to_equal(1)
        expect(stderr).to_equal(
            "The timer of an earlier trial could not be stopped: the firewall was"
            " not loaded.\n"
            "The firewall you had kept is off now: run this again to put it back.\n"
        )

    def test_the_table_of_an_earlier_trial_that_stays_stops_the_run(self) -> None:
        self.world.set("load-follow-exit", "1")
        status, stdout, stderr = self.go()
        expect(status).to_equal(1)
        expect(stderr).to_equal(
            "The table of an earlier trial could not be taken away: the firewall"
            " was not loaded.\n"
        )
        expect(self.changes()).to_equal([FW_FOLLOW])
        expect("5 minutes" in stdout).to_equal(False)

    def test_a_timer_that_cannot_be_started_loads_nothing(self) -> None:
        self.world.set("systemd-run-exit", "1")
        status, stdout, stderr = self.go()
        expect(status).to_equal(1)
        expect(stderr).to_equal(
            "The 5-minute timer could not be started: the firewall was not loaded.\n"
            "If a timer of an earlier trial is in the way:"
            f" sudo systemctl reset-failed {FW_UNDO_TIMER}\n"
        )
        expect(self.changes()).to_equal([FW_FOLLOW, FW_TIMER])
        expect("5 minutes" in stdout).to_equal(False)

    def test_a_timer_that_cannot_be_started_when_the_firewall_was_kept(self) -> None:
        self.world.set("enabled", "0")
        self.world.set("systemd-run-exit", "1")
        status, stdout, stderr = self.go()
        expect(status).to_equal(1)
        expect(stderr).to_equal(
            "The 5-minute timer could not be started: the firewall was not loaded.\n"
            "The firewall you had kept is off now: run this again to put it back.\n"
            "If a timer of an earlier trial is in the way:"
            f" sudo systemctl reset-failed {FW_UNDO_TIMER}\n"
        )
        expect(self.changes()).to_equal(
            [f"systemctl disable --now {FW_UNIT}", FW_FOLLOW, FW_TIMER]
        )
        expect("5 minutes" in stdout).to_equal(False)

    def test_a_failed_load_takes_the_table_away_and_stops_the_timer(self) -> None:
        self.world.set("load-try-exit", "1")
        status, stdout, stderr = self.go()
        expect(status).to_equal(1)
        expect(
            "The firewall could not be loaded: nothing was kept." in stderr
        ).to_equal(True)
        expect(self.changes()).to_equal(
            [
                FW_FOLLOW,
                FW_TIMER,
                "firewall-load try",
                FW_FOLLOW,
                f"systemctl stop {FW_UNDO_TIMER}",
            ]
        )
        expect("5 minutes" in stdout).to_equal(False)

    def test_what_it_says_at_the_end(self) -> None:
        status, stdout, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(stdout.endswith(FW_SAID_AT_THE_END)).to_equal(True)
        for line in FW_SAID_AT_THE_END.splitlines():
            expect((line, len(line) <= 80)).to_equal((line, True))

    def test_what_it_says_at_the_end_when_the_firewall_was_kept(self) -> None:
        self.world.set("enabled", "0")
        status, stdout, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(stdout.endswith(FW_SAID_WHEN_KEPT)).to_equal(True)
        expect(stdout.count("you had kept is on trial")).to_equal(1)
        expect(stdout.count("the one you had kept too")).to_equal(1)
        expect("everything is as before" in stdout).to_equal(False)
        for line in FW_SAID_WHEN_KEPT.splitlines():
            expect((line, len(line) <= 80)).to_equal((line, True))
        self.world.set("enabled", "1")
        _, stdout, _ = self.go()
        expect(
            ("you had kept" in stdout, stdout.endswith(FW_SAID_AT_THE_END))
        ).to_equal((False, True))

    def test_the_rules_are_given_to_nft_as_it_gets_them_from_the_package(self) -> None:
        self.go()
        expect((self.world.control / "nft-stdin").read_text()).to_equal(FW_RULES)

    def test_dry_run_prints_the_rules_and_changes_nothing(self) -> None:
        self.world.set("enabled", "0")
        self.world.set("timer-active", "0")
        before = self.world.snapshot()
        status, stdout, stderr = self.go("--dry-run")
        expect((status, stderr)).to_equal((0, ""))
        expect(self.world.snapshot()).to_equal(before)
        expect(self.changes()).to_equal([])
        lines = stdout.splitlines()
        expect(FW_RULES.rstrip("\n").splitlines()[1] in lines).to_equal(True)
        for line in (
            f"[dry-run] systemctl disable --now {FW_UNIT}",
            f"[dry-run] systemctl stop {FW_UNDO_TIMER}",
            f"[dry-run] {self.world.root}/{FW_PROGRAM}",
            "[dry-run] " + FW_TIMER,
            f"[dry-run] {self.world.root}/{FW_PROGRAM} try",
        ):
            expect((line, line in lines)).to_equal((line, True))
        expect([i for i, l in enumerate(lines) if l.startswith("[dry-run]")]).to_equal(
            sorted(i for i, l in enumerate(lines) if l.startswith("[dry-run]"))
        )
        expect(lines[-1]).to_equal("Dry run: nothing was changed.")
        expect("5 minutes" in stdout).to_equal(False)

    def test_dry_run_still_makes_every_check(self) -> None:
        self.world.set("nft-check-exit", "1")
        before = self.world.snapshot()
        status, stdout, stderr = self.go("--dry-run")
        expect((status, "nft refused" in stderr)).to_equal((1, True))
        expect(self.world.snapshot()).to_equal(before)

    def test_the_default_run_does_not_touch_the_firewall(self) -> None:
        for arguments in ((), ("--only", "usb"), ("--only", "password")):
            self.world.forget_calls()
            self.world.run(*arguments)
            names = {c.split()[0] for c in self.world.calls()}
            expect(
                (
                    arguments,
                    names & {"nft", "ss", "systemd-run", "python", "firewall-load"},
                )
            ).to_equal((arguments, set()))
            expect(
                (
                    arguments,
                    [
                        c
                        for c in self.world.calls()
                        if c.startswith(
                            (
                                "systemctl is-enabled --quiet meepearl-firewall",
                                "systemctl disable meepearl-firewall",
                            )
                        )
                    ],
                )
            ).to_equal((arguments, []))

    def test_options_of_other_parts_are_refused_with_it(self) -> None:
        for flag in (
            ("--domain", CERT_DOMAIN),
            ("--dns-provider", "bookmyname"),
            ("--email", CERT_EMAIL),
            ("--add-backports",),
            ("--size", "100"),
            ("--force",),
        ):
            with self.subTest(flag=flag):
                before = self.world.snapshot()
                self.world.forget_calls()
                status, stdout, stderr = self.go(*flag)
                expect((status, "Usage:" in stdout, flag[0] in stderr)).to_equal(
                    (1, True, True)
                )
                expect(self.world.snapshot()).to_equal(before)
                expect(CERT_EMAIL in stdout + stderr).to_equal(False)
                expect([c for c in self.world.shown()]).to_equal([])

    def test_the_part_is_known_to_the_command_line(self) -> None:
        status, stdout, stderr = self.world.run("--only", "frobnicate")
        expect((status, "firewall" in stderr)).to_equal((1, True))


class FirewallTextTest(TestCase):
    def test_usage_has_the_part_and_fits_in_80_columns(self) -> None:
        world = _World(RASPBERRY)
        self.addCleanup(remove_tree, world.base, True)
        status, stdout, _ = world.run("--help")
        expect(status).to_equal(0)
        lines = stdout.splitlines()
        end = [i for i, line in enumerate(lines) if line.startswith("Raspberry Pi")][0]
        for line in lines[:end]:
            expect((line, len(line) <= 80)).to_equal((line, True))
        expect(
            "  sudo meepearl-setup-pi --only firewall [--dry-run]" in lines
        ).to_equal(True)
        expect(
            "confirmed from a new ssh session opened by the computer's local"
            " address." in " ".join(lines[:end])
        ).to_equal(True)
        expect("firewall" in " ".join(lines[:end])).to_equal(True)
        expect(
            [line for line in lines if line.startswith("The firewall part")]
        ).to_equal(
            [
                "The firewall part (--only firewall; Debian 13 or Raspberry Pi OS "
                "based on it)"
            ]
        )

    def test_the_script_says_router_and_never_box(self) -> None:
        expect(re.findall(r".*\bbox\b.*", SCRIPT.read_text())).to_equal([])

    def test_no_new_read_and_no_trap(self) -> None:
        reads = [
            line.strip() for _, line in _code_lines() if re.search(r"\bread\b", line)
        ]
        expect(len(reads)).to_equal(3)
        text = SCRIPT.read_text()
        expect(text.count("trap '")).to_equal(1)
        expect(
            len([1 for _, line in _code_lines() if re.search(r"\btrap\b", line)])
        ).to_equal(3)

    def test_the_part_runs_no_command_that_it_is_not_meant_to(self) -> None:
        body = SCRIPT.read_text().split("# The firewall: the checks, and the trial", 1)[
            1
        ]
        text = "\n".join(line for _, line in _code_lines(body))
        for line in text.splitlines():
            expect(
                (
                    line,
                    re.search(
                        r"(^\s*|\brun\s+|[;&|(!]\s*)(iptables|ufw)\b"
                        r"|\bfirewall-cmd\b|\bnft\s+(add|delete|flush)\b",
                        line,
                    ),
                )
            ).to_equal((line, None))
        # nft is asked two things only, and loads nothing.
        unquoted = re.sub(r'"[^"]*"', '""', text)
        used = re.findall(r"(?<!-v )\bnft\b[^|;)&>]*", unquoted)
        expect(sorted(u.strip()[:14] for u in used)).to_equal(
            ["nft -c -f -", "nft list table"]
        )

    def test_the_part_has_no_state_file(self) -> None:
        body = SCRIPT.read_text().split("# The firewall: the checks, and the trial", 1)[
            1
        ]
        for _, line in _code_lines(body):
            expect(
                (
                    line,
                    re.search(
                        r">>?\s*\"?\$ROOT|\bmv\b|\btouch\b|\.prev\b|\bmktemp\b", line
                    ),
                )
            ).to_equal((line, None))


# ---------------------------------------------------------------------------
# --confirm and --undo.
# ---------------------------------------------------------------------------


def _said(stderr: str) -> str:
    # (What the script says of the root folder of the test is not its.)
    return "".join(
        line
        for line in stderr.splitlines(True)
        if not line.startswith("[meepearl-setup] working under")
    )


def _seed_the_state_of_mariner(
    world: "_FirewallWorld | _CertWorld",
) -> dict[str, bytes]:
    """Meepearl's own state and settings, which no undo touches."""
    world.put("var/lib/meepearl/password", "the hash\n")
    world.put("var/lib/meepearl/one-time-code", "the code\n")
    world.put(
        "etc/meepearl/config.toml", "[internet]\nlocal_networks = ['10.0.0.0/8']\n"
    )
    names = (
        "var/lib/meepearl/password",
        "var/lib/meepearl/one-time-code",
        "etc/meepearl/config.toml",
    )
    return {name: (world.root / name).read_bytes() for name in names}


class FirewallConfirmTest(TestCase):
    def setUp(self) -> None:
        self.world = _FirewallWorld()
        self.addCleanup(remove_tree, self.world.base, True)
        self.world.set("timer-active", "0")  # A trial is waiting.

    def go(
        self, *arguments: str, world: "_FirewallWorld | None" = None
    ) -> tuple[int, str, str]:
        status, stdout, stderr = (world or self.world).run(
            "--only", "firewall", "--confirm", *arguments
        )
        return status, stdout, _said(stderr)

    def test_confirm_is_refused_when_nothing_waits(self) -> None:
        self.world.set("timer-active", "1")
        before = self.world.snapshot()
        status, stdout, stderr = self.go()
        expect((status, stdout)).to_equal((1, ""))
        expect(stderr).to_equal(FW_NOTHING_WAITS + " Nothing was changed.\n")
        expect(self.world.snapshot()).to_equal(before)
        expect(self.world.shown()).to_equal([FW_IS_WAITING, FW_IS_KEPT])
        expect(self.world.changes()).to_equal([])

    def test_confirm_when_the_firewall_is_already_kept_says_so_and_changes_nothing(
        self,
    ) -> None:
        self.world.set("timer-active", "1")
        self.world.set("enabled", "0")
        for arguments in ((), ("--dry-run",)):
            with self.subTest(arguments=arguments):
                self.world.forget_calls()
                before = self.world.snapshot()
                status, stdout, stderr = self.go(*arguments)
                expect((status, stdout, stderr)).to_equal((0, FW_ALREADY_KEPT, ""))
                expect(self.world.snapshot()).to_equal(before)
                expect(self.world.shown()).to_equal([FW_IS_WAITING, FW_IS_KEPT])
                expect(self.world.changes()).to_equal([])

    def test_a_waiting_trial_is_confirmed_even_when_the_service_is_enabled(
        self,
    ) -> None:
        self.world.set("enabled", "0")
        status, stdout, stderr = self.go()
        expect((status, stderr, stdout)).to_equal((0, "", FW_KEPT))
        expect(self.world.changes()).to_equal(FW_CONFIRM_CALLS)

    def test_confirm_enables_then_stops_the_timer_then_starts(self) -> None:
        status, stdout, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(self.world.shown()).to_equal([FW_IS_WAITING, *FW_CONFIRM_CALLS])
        expect(self.world.changes()).to_equal(FW_CONFIRM_CALLS)

    def test_confirm_that_cannot_enable_leaves_the_timer_running(self) -> None:
        self.world.set("enable-exit", "1")
        status, stdout, stderr = self.go()
        expect((status, stdout)).to_equal((1, ""))
        expect(stderr).to_equal(
            "The firewall could not be kept: it will be taken away when the 5"
            " minutes are over.\n"
        )
        expect(self.world.changes()).to_equal([FW_CONFIRM_CALLS[0]])
        expect([c for c in self.world.shown() if "stop" in c]).to_equal([])

    def test_confirm_whose_timer_cannot_be_stopped_still_starts_the_service(
        self,
    ) -> None:
        self.world.set("stop-exit", "1")
        status, stdout, stderr = self.go()
        expect(status).to_equal(0)
        expect(stderr).to_equal(
            "The timer of the trial could not be stopped (it may just have ended):"
            " the firewall is kept either way.\n"
        )
        expect(self.world.changes()).to_equal(FW_CONFIRM_CALLS)
        expect(stdout).to_equal(FW_KEPT)

    def test_confirm_whose_start_fails_exits_1(self) -> None:
        self.world.set("start-exit", "1")
        status, stdout, stderr = self.go()
        expect((status, stdout)).to_equal((1, ""))
        expect(stderr).to_equal(
            "The firewall is kept, but could not be loaded again now: see"
            " journalctl -u meepearl-firewall.service.\n"
        )
        expect(self.world.changes()).to_equal(FW_CONFIRM_CALLS)

    def test_confirm_does_not_run_the_checks_of_the_trial_again(self) -> None:
        # Everything the trial refuses on is wrong, and none of it is looked at.
        w = self.world
        w.put("etc/os-release", BOOKWORM)
        w.put("etc/ufw/ufw.conf", "ENABLED=yes\n")
        w.set("firewalld", "0")
        w.set("check-exit", "1")
        w.set("nft-check-exit", "1")
        w.set("ss-established", "0 0 192.168.1.20:22 203.0.113.9:40000\n")
        w.remove("nft")
        w.remove("ss")
        w.remove("systemd-run")
        (w.root / FW_PYTHON).unlink()
        status, stdout, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        names = {c.split()[0] for c in w.shown()}
        expect(names).to_equal({"systemctl"})
        expect(w.shown()).to_equal([FW_IS_WAITING, *FW_CONFIRM_CALLS])

    def test_confirm_needs_the_firewall_part(self) -> None:
        for name in ("no program", "no account"):
            with self.subTest(name=name):
                world = _FirewallWorld()
                self.addCleanup(remove_tree, world.base, True)
                world.set("timer-active", "0")
                if name == "no program":
                    (world.root / FW_PROGRAM).unlink()
                    said = "The package is not complete: reinstall meepearl."
                else:
                    world.remove("meepearl")
                    said = "Install the meepearl package first."
                before = world.snapshot()
                status, stdout, stderr = self.go(world=world)
                expect((status, said in stderr)).to_equal((1, True))
                expect(world.snapshot()).to_equal(before)
                expect(world.changes()).to_equal([])
        world = _FirewallWorld()
        self.addCleanup(remove_tree, world.base, True)
        world._stub("id", "echo 1000; exit 0")
        status, _, stderr = self.go(world=world)
        expect((status, "must be run as root" in stderr)).to_equal((1, True))
        expect(world.shown()).to_equal([])

    def test_the_program_is_checked_before_the_timer_is_asked_about(self) -> None:
        self.world.set("timer-active", "1")
        (self.world.root / FW_PROGRAM).unlink()
        status, _, stderr = self.go()
        expect((status, "reinstall meepearl" in stderr)).to_equal((1, True))
        expect(self.world.shown()).to_equal([])

    def test_confirm_in_a_dry_run_changes_nothing(self) -> None:
        before = self.world.snapshot()
        status, stdout, stderr = self.go("--dry-run")
        expect((status, stderr)).to_equal((0, ""))
        expect(self.world.snapshot()).to_equal(before)
        expect(self.world.changes()).to_equal([])
        lines = stdout.splitlines()
        expect([line for line in lines if line.startswith("[dry-run]")]).to_equal(
            ["[dry-run] " + call for call in FW_CONFIRM_CALLS]
        )
        expect(lines[-1]).to_equal("Dry run: nothing was changed.")
        expect("is kept" in stdout).to_equal(False)

    def test_the_undone_text_fits_in_80_columns_and_says_what_the_drop_in_held(
        self,
    ) -> None:
        for line in CERT_UNDONE.splitlines():
            expect((line, len(line) <= 80)).to_equal((line, True))
        # The drop-in the certificate part writes holds the pair and the name.
        expect(('public_name = "' in DROPIN_TEXT, "[https]" in DROPIN_TEXT)).to_equal(
            (True, True)
        )

    def test_a_dry_run_still_refuses_when_nothing_waits(self) -> None:
        self.world.set("timer-active", "1")
        status, stdout, stderr = self.go("--dry-run")
        expect((status, FW_NOTHING_WAITS in stderr)).to_equal((1, True))

    def test_what_confirm_says(self) -> None:
        status, stdout, stderr = self.go()
        expect((status, stderr)).to_equal((0, ""))
        expect(stdout).to_equal(FW_KEPT)
        # The trial's own closing message is as it was.
        self.world.set("timer-active", "1")
        self.world.forget_calls()
        _, trial, _ = self.world.run("--only", "firewall")
        expect(trial.endswith(FW_SAID_AT_THE_END)).to_equal(True)

    def test_confirm_is_only_with_the_firewall_part(self) -> None:
        for only in (
            (),
            ("--only", "usb"),
            ("--only", "password"),
            ("--only", "certificate"),
        ):
            with self.subTest(only=only):
                self.world.forget_calls()
                before = self.world.snapshot()
                status, stdout, stderr = self.world.run(*only, "--confirm")
                expect((status, "Usage:" in stdout)).to_equal((1, True))
                expect("Not without --only firewall: --confirm" in stderr).to_equal(
                    True
                )
                expect(self.world.snapshot()).to_equal(before)
                expect(self.world.shown()).to_equal([])

    def test_confirm_does_not_take_the_options_of_the_other_parts(self) -> None:
        for flag in (("--size", "100"), ("--force",), ("--domain", CERT_DOMAIN)):
            with self.subTest(flag=flag):
                status, stdout, stderr = self.go(*flag)
                expect((status, "Usage:" in stdout)).to_equal((1, True))
                expect(self.world.shown()).to_equal([])


class UndoTest(TestCase):
    def setUp(self) -> None:
        self.fw = _FirewallWorld()
        self.addCleanup(remove_tree, self.fw.base, True)
        self.cert = _CertWorld()
        self.addCleanup(remove_tree, self.cert.base, True)
        self.cert.undo_systemctl()
        self.cert.put(DROPIN, DROPIN_TEXT)
        self.cert.put("etc/meepearl-acme/credentials/BOOKMYNAME_USERNAME", "me", 0o600)
        self.cert.put("etc/meepearl-acme/credentials/BOOKMYNAME_PASSWORD", "pw", 0o600)
        self.cert.put("etc/meepearl-acme/renew.conf", "settings\n", 0o600)
        self.cert.put("var/lib/meepearl-acme/accounts/key", "the account\n")
        self.cert.put("etc/meepearl/tls/fullchain.pem", "FAKE-CHAIN\n")
        self.cert.put("etc/meepearl/tls/privkey.pem", "FAKE-KEY\n", 0o600)
        self.cert.put(SOURCE_FILE, SOURCE_TEXT)

    def firewall(
        self, *arguments: str, world: "_FirewallWorld | None" = None
    ) -> tuple[int, str, str]:
        status, stdout, stderr = (world or self.fw).run(
            "--only", "firewall", "--undo", *arguments
        )
        return status, stdout, _said(stderr)

    def certificate(
        self, *arguments: str, world: "_CertWorld | None" = None
    ) -> tuple[int, str, str]:
        status, stdout, stderr = (world or self.cert).run(
            "--only", "certificate", "--undo", *arguments
        )
        return status, stdout, _said(stderr)

    def cert_calls(self) -> list[str]:
        return [c for c in self.cert.shown() if not c.startswith(("id", "getent"))]

    def kept(self) -> dict[str, bytes | None]:
        return {
            name: value
            for name, value in self.cert.snapshot().items()
            if name.startswith(
                (
                    "etc/meepearl-acme",
                    "var/lib/meepearl-acme",
                    "etc/meepearl/tls",
                    "etc/apt",
                )
            )
        }

    # The firewall.

    def test_undo_firewall_takes_everything_away(self) -> None:
        self.fw.set("timer-active", "0")  # A trial is waiting.
        status, stdout, stderr = self.firewall()
        expect((status, stderr)).to_equal((0, ""))
        expect(stdout).to_equal(FW_UNDONE)
        expect(self.fw.shown()).to_equal(FW_UNDO_CALLS)
        # The service is enabled, and nothing is waiting.
        self.fw.forget_calls()
        self.fw.set("timer-active", "1")
        self.fw.set("enabled", "0")
        status, stdout, stderr = self.firewall()
        expect((status, stderr, stdout)).to_equal((0, "", FW_UNDONE))
        expect(self.fw.shown()).to_equal([FW_IS_WAITING, *FW_UNDO_CALLS[2:]])

    def test_undo_firewall_twice_is_fine(self) -> None:
        self.fw.set("timer-active", "0")
        first = self.firewall()
        self.fw.set("timer-active", "1")
        self.fw.forget_calls()
        second = self.firewall()
        expect((first[0], second[0])).to_equal((0, 0))
        expect(second[1:]).to_equal((FW_UNDONE, ""))
        expect(self.fw.shown()).to_equal([FW_IS_WAITING, *FW_UNDO_CALLS[2:]])

    def test_undo_firewall_goes_on_after_a_step_that_fails(self) -> None:
        for control, said in (
            ("stop-exit", "The timer of the trial could not be stopped."),
            (
                "disable-now-exit",
                "meepearl-firewall.service could not be disabled.",
            ),
            (
                "load-follow-exit",
                "The table of Meepearl's firewall could not be taken away.",
            ),
        ):
            with self.subTest(control=control):
                world = _FirewallWorld()
                self.addCleanup(remove_tree, world.base, True)
                world.set("timer-active", "0")
                world.set(control, "1")
                status, stdout, stderr = self.firewall(world=world)
                expect((control, status)).to_equal((control, 1))
                expect((control, said in stderr)).to_equal((control, True))
                # A service that could not be disabled is not asked whether
                # it is still enabled: the reason is already said.
                calls = [
                    call
                    for call in FW_UNDO_CALLS
                    if control != "disable-now-exit" or call != FW_IS_KEPT
                ]
                expect((control, world.shown())).to_equal((control, calls))
                expect(FW_UNDONE in stdout).to_equal(False)

    def test_undo_firewall_says_when_the_service_is_still_enabled(self) -> None:
        self.fw.set("timer-active", "0")
        self.fw.set("enabled-after-disable", "0")
        status, stdout, stderr = self.firewall()
        expect(status).to_equal(1)
        expect(stderr).to_equal(
            f"{FW_UNIT} is still enabled (by another way than this script's):"
            " the firewall was not taken away. See systemctl is-enabled"
            f" {FW_UNIT}.\n"
        )
        expect(FW_UNDONE in stdout).to_equal(False)
        # The later steps still run.
        expect(self.fw.shown()).to_equal(FW_UNDO_CALLS)

    def test_undo_firewall_whose_disable_fails_gives_that_reason_alone(self) -> None:
        self.fw.set("timer-active", "0")
        self.fw.set("enabled", "0")
        self.fw.set("disable-now-exit", "1")
        status, stdout, stderr = self.firewall()
        expect(status).to_equal(1)
        expect("could not be disabled" in stderr).to_equal(True)
        expect("by another way" in stderr).to_equal(False)
        expect(FW_UNDONE in stdout).to_equal(False)

    def test_undo_of_a_kept_firewall_in_a_dry_run_says_nothing_is_wrong(self) -> None:
        self.fw.set("enabled", "0")
        before = self.fw.snapshot()
        status, stdout, stderr = self.firewall("--dry-run")
        expect((status, stderr)).to_equal((0, ""))
        expect(self.fw.snapshot()).to_equal(before)
        expect(self.fw.changes()).to_equal([])

    def test_undo_firewall_works_where_the_trial_would_be_refused(self) -> None:
        w = self.fw
        w.put("etc/os-release", BOOKWORM)
        w.put("etc/ufw/ufw.conf", "ENABLED=yes\n")
        w.set("firewalld", "0")
        w.set("check-exit", "1")
        w.set("ss-established", "0 0 192.168.1.20:22 203.0.113.9:40000\n")
        w.remove("nft")
        w.remove("ss")
        w.remove("systemd-run")
        (w.root / FW_PYTHON).unlink()
        w.set("timer-active", "0")
        status, stdout, stderr = self.firewall()
        expect((status, stderr, stdout)).to_equal((0, "", FW_UNDONE))
        expect(w.shown()).to_equal(FW_UNDO_CALLS)

    def test_undo_firewall_needs_the_package_and_root(self) -> None:
        for name in ("no program", "no account"):
            with self.subTest(name=name):
                world = _FirewallWorld()
                self.addCleanup(remove_tree, world.base, True)
                if name == "no program":
                    (world.root / FW_PROGRAM).unlink()
                    said = "The package is not complete: reinstall meepearl."
                else:
                    world.remove("meepearl")
                    said = "Install the meepearl package first."
                before = world.snapshot()
                status, stdout, stderr = self.firewall(world=world)
                expect((status, said in stderr)).to_equal((1, True))
                expect((world.snapshot(), world.shown())).to_equal((before, []))
        world = _FirewallWorld()
        self.addCleanup(remove_tree, world.base, True)
        world._stub("id", "echo 1000; exit 0")
        status, _, stderr = self.firewall(world=world)
        expect((status, "must be run as root" in stderr)).to_equal((1, True))
        expect(world.shown()).to_equal([])

    # The certificate.

    def test_undo_certificate_stops_the_renewal_and_the_use(self) -> None:
        status, stdout, stderr = self.certificate()
        expect((status, stderr)).to_equal((0, ""))
        expect(stdout).to_equal(CERT_UNDONE)
        expect(self.cert_calls()).to_equal(CERT_UNDO_CALLS)
        expect(self.cert.exists(DROPIN)).to_equal(False)
        expect(self.cert.exists("etc/meepearl/config.d/10-other.toml")).to_equal(True)
        # No drop-in: no restart.
        self.cert.forget_calls()
        status, stdout, stderr = self.certificate()
        expect((status, stderr, stdout)).to_equal((0, "", CERT_UNDONE))
        expect(self.cert_calls()).to_equal(CERT_UNDO_CALLS[:1])

    def test_undo_certificate_keeps_the_login_the_settings_and_the_certificates(
        self,
    ) -> None:
        before = self.kept()
        expect(len(before) > 6).to_equal(True)
        status, _, stderr = self.certificate()
        expect((status, stderr)).to_equal((0, ""))
        expect(self.kept()).to_equal(before)
        expect(self.cert.exists(SOURCE_FILE)).to_equal(True)
        expect(DROPIN in self.cert.snapshot()).to_equal(False)

    def test_undo_certificate_twice_is_fine(self) -> None:
        first = self.certificate()
        self.cert.forget_calls()
        after_the_first = self.cert.snapshot()
        second = self.certificate()
        expect((first[0], second[0], second[2])).to_equal((0, 0, ""))
        expect(self.cert.snapshot()).to_equal(after_the_first)
        expect(self.cert_calls()).to_equal(CERT_UNDO_CALLS[:1])

    def test_undo_certificate_goes_on_after_a_step_that_fails(self) -> None:
        for control, said in (
            ("undo-disable-exit", "meepearl-acme-renew.timer could not be disabled."),
            ("undo-restart-exit", "Meepearl could not be restarted:"),
        ):
            with self.subTest(control=control):
                world = _CertWorld()
                self.addCleanup(remove_tree, world.base, True)
                world.undo_systemctl()
                world.put(DROPIN, DROPIN_TEXT)
                world.set(control, "1")
                status, stdout, stderr = self.certificate(world=world)
                expect((control, status)).to_equal((control, 1))
                expect((control, said in stderr)).to_equal((control, True))
                expect(world.exists(DROPIN)).to_equal(False)
                expect(
                    [c for c in world.shown() if not c.startswith(("id", "getent"))]
                ).to_equal(CERT_UNDO_CALLS)
                expect(CERT_UNDONE in stdout).to_equal(False)
        world = _CertWorld()
        self.addCleanup(remove_tree, world.base, True)
        world.undo_systemctl()
        world.put(DROPIN, DROPIN_TEXT)
        world._stub("rm", "exit 1")
        status, stdout, stderr = self.certificate(world=world)
        expect((status, "could not be removed" in stderr)).to_equal((1, True))
        # The drop-in is still there: Meepearl is not restarted for nothing.
        expect(
            [c for c in world.shown() if not c.startswith(("id", "getent"))]
        ).to_equal(CERT_UNDO_CALLS[:2])

    def test_undo_certificate_needs_no_name_and_refuses_one(self) -> None:
        status, _, stderr = self.certificate()
        expect((status, "--domain" in stderr)).to_equal((0, False))
        for flag in (
            ("--domain", CERT_DOMAIN),
            ("--dns-provider", "bookmyname"),
            ("--email", CERT_EMAIL),
            ("--add-backports",),
        ):
            with self.subTest(flag=flag):
                world = _CertWorld()
                self.addCleanup(remove_tree, world.base, True)
                world.put(DROPIN, DROPIN_TEXT)
                before = world.snapshot()
                status, stdout, stderr = self.certificate(*flag, world=world)
                expect((status, "Usage:" in stdout)).to_equal((1, True))
                expect(f"Not with --undo: {flag[0]}" in stderr).to_equal(True)
                expect((world.snapshot(), world.shown())).to_equal((before, []))

    def test_undo_certificate_needs_the_account_and_root(self) -> None:
        world = _CertWorld()
        self.addCleanup(remove_tree, world.base, True)
        world.put(DROPIN, DROPIN_TEXT)
        (world.bin / "meepearl").unlink()
        before = world.snapshot()
        status, _, stderr = self.certificate(world=world)
        expect((status, "Install the meepearl package first." in stderr)).to_equal(
            (1, True)
        )
        expect(world.snapshot()).to_equal(before)
        expect(
            [c for c in world.shown() if not c.startswith(("id", "getent"))]
        ).to_equal([])
        world._stub("id", "echo 1000; exit 0")
        status, _, stderr = self.certificate(world=world)
        expect((status, "must be run as root" in stderr)).to_equal((1, True))

    def test_undo_certificate_asks_for_nothing_of_the_trial_part(self) -> None:
        # Not trixie, no password chosen, no lego: it still works.
        world = _CertWorld()
        self.addCleanup(remove_tree, world.base, True)
        world.undo_systemctl()
        world.put(DROPIN, DROPIN_TEXT)
        world.put("etc/os-release", BOOKWORM)
        (world.root / "var/lib/meepearl/password").unlink()
        world.set_lego(None)
        status, stdout, stderr = self.certificate(world=world)
        expect((status, stderr, stdout)).to_equal((0, "", CERT_UNDONE))

    # Both.

    def test_undo_is_refused_for_usb_password_and_without_a_part(self) -> None:
        for only in (("--only", "usb"), ("--only", "password"), ()):
            with self.subTest(only=only):
                world = _CertWorld()
                self.addCleanup(remove_tree, world.base, True)
                before = world.snapshot()
                status, stdout, stderr = world.run(*only, "--undo")
                expect((status, "Usage:" in stdout)).to_equal((1, True))
                expect(
                    "Nothing to take back for this part: --undo is for --only"
                    " firewall, --only certificate or --only share." in stderr
                ).to_equal(True)
                expect(world.snapshot()).to_equal(before)
                expect([c for c in world.shown() if not c.startswith("id")]).to_equal(
                    []
                )

    def test_undo_and_confirm_together_are_refused(self) -> None:
        for arguments in (
            ("--only", "firewall", "--undo", "--confirm"),
            ("--only", "firewall", "--confirm", "--undo"),
            ("--undo", "--confirm", "--only", "firewall"),
        ):
            with self.subTest(arguments=arguments):
                self.fw.set("timer-active", "0")
                self.fw.forget_calls()
                before = self.fw.snapshot()
                status, stdout, stderr = self.fw.run(*arguments)
                expect((status, "Usage:" in stdout)).to_equal((1, True))
                expect(
                    "--undo and --confirm are not given together" in stderr
                ).to_equal(True)
                expect((self.fw.snapshot(), self.fw.shown())).to_equal((before, []))

    def test_an_undo_never_touches_the_state_or_the_settings_of_mariner(self) -> None:
        seeded = _seed_the_state_of_mariner(self.fw)
        self.fw.set("timer-active", "0")
        for _ in range(2):
            expect(self.firewall()[0]).to_equal(0)
            expect(
                {name: (self.fw.root / name).read_bytes() for name in seeded}
            ).to_equal(seeded)
        seeded = _seed_the_state_of_mariner(self.cert)
        for _ in range(2):
            expect(self.certificate()[0]).to_equal(0)
            expect(
                {name: (self.cert.root / name).read_bytes() for name in seeded}
            ).to_equal(seeded)
        # The folders themselves are there too.
        expect(self.cert.exists("var/lib/meepearl")).to_equal(True)

    def test_undo_in_a_dry_run_changes_nothing(self) -> None:
        self.fw.set("timer-active", "0")
        before = self.fw.snapshot()
        status, stdout, stderr = self.firewall("--dry-run")
        expect((status, stderr)).to_equal((0, ""))
        expect(self.fw.snapshot()).to_equal(before)
        expect(self.fw.changes()).to_equal([])
        expect([c for c in stdout.splitlines() if c.startswith("[dry-run]")]).to_equal(
            [
                f"[dry-run] systemctl stop {FW_UNDO_TIMER}",
                f"[dry-run] systemctl disable --now {FW_UNIT}",
                f"[dry-run] {self.fw.root}/{FW_PROGRAM}",
            ]
        )
        expect(stdout.splitlines()[-1]).to_equal("Dry run: nothing was changed.")
        expect("taken away" in stdout).to_equal(False)
        before = self.cert.snapshot()
        status, stdout, stderr = self.certificate("--dry-run")
        expect((status, stderr)).to_equal((0, ""))
        expect(self.cert.snapshot()).to_equal(before)
        expect(self.cert_calls()).to_equal([])
        expect([c for c in stdout.splitlines() if c.startswith("[dry-run]")]).to_equal(
            [
                f"[dry-run] systemctl disable --now {RENEW_TIMER}",
                f"[dry-run] rm -f {self.cert.root}/{DROPIN}",
                "[dry-run] systemctl try-restart meepearl.service",
            ]
        )
        expect(stdout.splitlines()[-1]).to_equal("Dry run: nothing was changed.")

    def test_the_undo_is_not_part_of_the_default_run(self) -> None:
        for arguments in ((), ("--only", "usb"), ("--only", "password")):
            self.cert.forget_calls()
            self.cert.run(*arguments)
            expect(
                (
                    arguments,
                    [
                        c
                        for c in self.cert.calls()
                        if c.startswith(("rm", "systemctl disable"))
                    ],
                )
            ).to_equal((arguments, []))
        expect(self.cert.exists(DROPIN)).to_equal(True)


SMB_CONF = (
    "[global]\n   workgroup = WORKGROUP\n\n[homes]\n   read only = yes\n\n"
    "[print$]\n   path = /var/lib/samba/printers\n"
)
SHARE_LINE = "include = /etc/samba/meepearl.conf\n"
SHARE_FILE = "etc/samba/meepearl.conf"
# The commands of the share part that change something.
SHARE_CHANGING = (
    "apt-get",
    "smbpasswd",
    "smbcontrol",
    "rm",
    "mv",
    "systemctl daemon-reload",
    "systemctl enable",
    "systemctl reload",
    "systemctl restart",
    "systemctl try-restart",
    "systemctl disable",
)
SHARE_LOCAL_V4 = "127.0.0.0/8 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 169.254.0.0/16"
SHARE_LOCAL = f"hosts allow = {SHARE_LOCAL_V4} ::1 fe80::/10 fc00::/7"
# What holds for the whole of Samba, where the script installed it.
SHARE_GLOBAL = f"""[global]
   hosts allow = {SHARE_LOCAL_V4}
   hosts deny = ALL
   unix password sync = no
   disable netbios = yes
   smb ports = 445
"""
SHARE_LIMITS_FILE = "etc/systemd/system/smbd.service.d/meepearl.conf"
SHARE_LIMITS = f"""\
# Written by meepearl-setup-pi --only share: Samba answers the local network
# alone, over IPv4.
[Service]
RestrictAddressFamilies=~AF_INET6
IPAddressDeny=any
IPAddressAllow={SHARE_LOCAL_V4}
"""
SHARE_LIMITS_CALLS = [
    f"mv -f <root>/{SHARE_LIMITS_FILE}.meepearl.tmp" f" <root>/{SHARE_LIMITS_FILE}",
    "systemctl daemon-reload",
]
SHARE_CALLS = [
    "smbpasswd -a meepearl",
    "rm -f <root>/etc/samba/meepearl.conf.meepearl.trial",
    "mv -f <root>/etc/samba/meepearl.conf.meepearl.tmp"
    " <root>/etc/samba/meepearl.conf",
    "systemctl enable smbd.service",
    "systemctl reload-or-restart smbd.service",
]
SHARE_UNDO_CALLS = [
    "smbpasswd -x meepearl",
    "systemctl reload smbd.service",
    "smbcontrol smbd close-share meepearl",
    "rm -f <root>/etc/samba/meepearl.conf",
]
# What is cut, in turn, in test_a_cut_at_any_command_...
SHARE_CUT: Tuple[str, ...] = ("apt-get", "smbpasswd", "smbcontrol", "systemctl") + (
    "cp",
    "mv",
    "rm",
    "sed",
    "chmod",
    "mkdir",
)
SHARE_NO_TERMINAL = (
    "The password of the shared folder is typed at a terminal: run this command"
    " in one, with its output not sent elsewhere (when the command is given to"
    " ssh, add -t). Nothing was changed.\n"
)


class _ShareWorld(_World):
    """The world of the script's tests with the stand-ins of the share part.
    Each logs its arguments, answers from a file of `control`, and refuses
    (98) a form that the script may not use."""

    def __init__(self, installed: bool = True, account: bool = False) -> None:
        # Imported here: that module imports this one.
        from mariner.tests import test_acme_certificate as acme

        super().__init__(RASPBERRY)
        (self.root / "mnt/usb_share").mkdir(parents=True)
        self.control: pathlib.Path = self.base / "control"
        self.control.mkdir()
        for name in (
            "apt-exit",
            "testparm-exit",
            "trial-exit",
            "add-exit",
            "remove-exit",
            "enable-exit",
            "reload-exit",
            "disable-exit",
            "running-exit",
            "list-exit",
            "nmbd-exit",
            "python-exit",
        ):
            self.set(name, "0")
        self.set("folder", "/mnt/usb_share\n")
        self.set("others", "")
        # The command at the end of which the script is killed.
        self.set("cut", "")
        self.set("addresses", "2001:db8::5 172.32.0.1 10.0.0.12 192.168.1.20 \n")
        self.account: pathlib.Path = self.control / "account"
        self.account.write_text("meepearl" if account else "")
        c = shlex.quote(str(self.control))
        refuse = 'echo "{n}: not the form allowed: $*" >&2; exit 98'
        self._stub(
            "hostname",
            f'case "$*" in "") echo testpi;; -I) cat {c}/addresses;;'
            f" *) {refuse.format(n='hostname')};; esac",
        )
        self._stub(
            "systemctl",
            'case "$*" in\n'
            "  daemon-reload) exit 0;;\n"
            f'  "enable smbd.service") exit "$(cat {c}/enable-exit)";;\n'
            f'  "disable --now smbd.service") exit "$(cat {c}/disable-exit)";;\n'
            f'  "disable --now nmbd.service") exit "$(cat {c}/nmbd-exit)";;\n'
            '  "reload-or-restart smbd.service"|"restart smbd.service"'
            '|"reload smbd.service")'
            f' exit "$(cat {c}/reload-exit)";;\n'
            '  "try-restart smbd.service") exit 0;;\n'
            '  "is-active --quiet smbd.service")'
            f' exit "$(cat {c}/running-exit)";;\n'
            f"  *) {refuse.format(n='systemctl')};;\nesac",
        )
        checked = cast(Callable[..., None], acme._AcmeWorld._checked)
        checked(self, "rm", "-f", real="rm")
        checked(self, "chmod", "", real="chmod", modes=True)
        # Samba comes with the packages, and its settings with it.
        smb_conf = shlex.quote(str(self.root / "etc/samba/smb.conf"))
        ready = shlex.quote(str(self.base / "samba"))
        self._stub(
            "apt-get",
            'case "$*" in\n'
            "  update) exit 0;;\n"
            '  "install -y --no-install-recommends samba")'
            f' code="$(cat {c}/apt-exit)"; [ "$code" = 0 ] || exit "$code"\n'
            f"    mkdir -p {shlex.quote(str(self.root / 'etc/samba'))}\n"
            f"    [ -e {smb_conf} ] || cat {c}/smb.conf > {smb_conf}\n"
            f"    cp -p {ready}/* {shlex.quote(str(self.bin))}/\n"
            f'    [ "$(cat {c}/cut)" != apt-get ] || kill -9 "$PPID";;\n'
            f"  *) {refuse.format(n='apt-get')};;\nesac",
        )
        self.set("smb.conf", SMB_CONF)
        self._stub("smbd", "exit 98")
        # It writes the settings back as they were given, with a tab in front
        # of each value, as the real one does.
        self._stub(
            "testparm",
            f'[ "$#" -eq 2 ] && [ "$1" = -s ] || {{ {refuse.format(n="testparm")}; }}\n'
            "echo 'Load smb config files' >&2\n"
            f'case "$2" in *.meepearl.trial) cat "$2" > {c}/tried;'
            f' code="$(cat {c}/trial-exit)";;'
            f' *) code="$(cat {c}/testparm-exit)";; esac\n'
            '[ "$code" = 0 ] || exit "$code"\n'
            "sed -e 's/^ */\t/' -e 's/^\t\\[/[/' \"$2\"",
        )
        self._stub(
            "pdbedit",
            'case "$*" in\n'
            f'  "-L -u meepearl") [ -s {c}/account ] || exit 255;;\n'
            f'  -L) if [ -s {c}/account ]; then echo "meepearl:990:"; fi;'
            f' cat {c}/others; exit "$(cat {c}/list-exit)";;\n'
            f"  *) {refuse.format(n='pdbedit')};;\nesac",
        )
        self._stub(
            "smbpasswd",
            'case "$*" in\n'
            '  "-a meepearl") [ -t 0 ] || exit 97;'
            f' code="$(cat {c}/add-exit)";'
            f' [ "$code" != 0 ] || echo meepearl > {c}/account;'
            f' [ "$(cat {c}/cut)" != smbpasswd ] || kill -9 "$PPID";'
            ' exit "$code";;\n'
            f'  "-x meepearl") code="$(cat {c}/remove-exit)";'
            f' [ "$code" != 0 ] || : > {c}/account;'
            ' exit "$code";;\n'
            f"  *) {refuse.format(n='smbpasswd')};;\nesac",
        )
        self._stub(
            "smbcontrol",
            f'[ "$*" = "smbd close-share meepearl" ] || '
            f"{{ {refuse.format(n='smbcontrol')}; }}",
        )
        if installed:
            self.put("etc/samba/smb.conf", SMB_CONF)
        else:
            (self.base / "samba").mkdir()
            for name in ("smbd", "testparm", "pdbedit", "smbpasswd", "smbcontrol"):
                (self.bin / name).rename(self.base / "samba" / name)
        path = self.root / "opt/venvs/meepearl/bin/python"
        path.parent.mkdir(parents=True)
        path.write_text(
            "#!/bin/sh\n"
            f'echo "python $*" >> {shlex.quote(str(self.calls_log))}\n'
            '[ "$*" = "-I -c from mariner import config;'
            ' print(config.get_files_directory())" ] || exit 98\n'
            f'cat {c}/folder; exit "$(cat {c}/python-exit)"\n'
        )
        path.chmod(0o755)

    def has_account(self) -> bool:
        return bool(self.account.read_text())

    def set(self, name: str, text: str) -> None:
        (self.control / name).write_text(text)

    def put(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def changes(self) -> list[str]:
        return [
            call.replace(str(self.root), "<root>")
            for call in self.calls()
            if call.startswith(SHARE_CHANGING)
        ]


class ShareTest(TestCase):
    def world(self, installed: bool = True, account: bool = False) -> _ShareWorld:
        world = _ShareWorld(installed, account)
        self.addCleanup(remove_tree, world.base, True)
        return world

    def share(self, world: _ShareWorld, *arguments: str) -> tuple[int, str]:
        return world.run_at_a_terminal("--only", "share", *arguments)

    def undo(self, world: _ShareWorld, *arguments: str) -> tuple[int, str, str]:
        status, stdout, stderr = world.run("--only", "share", "--undo", *arguments)
        return status, stdout, _said(stderr)

    def assert_refused(
        self, world: _ShareWorld, said: str, terminal: bool = True
    ) -> None:
        before = world.snapshot()
        if terminal:
            status, told = self.share(world)
        else:
            status, _, told = world.run("--only", "share")
        expect((status, said in told, told)).to_equal((1, True, told))
        expect(told.endswith("Nothing was changed.\n")).to_equal(True)
        expect(world.changes()).to_equal([])
        expect(world.snapshot()).to_equal(before)

    def test_it_shares_the_folder_of_the_files(self) -> None:
        world = self.world()
        status, told = self.share(world)
        expect((status, told)).to_equal((0, told))
        expect(world.changes()).to_equal(SHARE_CALLS)
        expect(world.read("etc/samba/smb.conf")).to_equal(SMB_CONF + SHARE_LINE)
        expect(world.read("etc/samba/smb.conf.meepearl.bak")).to_equal(SMB_CONF)
        lines = [line.strip() for line in world.read(SHARE_FILE).splitlines()]
        for line in (
            "[meepearl]",
            "path = /mnt/usb_share",
            "valid users = meepearl",
            "force user = meepearl",
            "writable = yes",
            "guest ok = no",
            "follow symlinks = no",
            "wide links = no",
            SHARE_LOCAL,
            "hosts deny = ALL",
            # The drive keeps none of these: without it a copy can fail.
            "store dos attributes = no",
            "ea support = no",
            "nt acl support = no",
            "map archive = no",
        ):
            expect((line, line in lines)).to_equal((line, True))
        expect("[global]" in lines).to_equal(False)
        # That Samba has uses of its own: its service is left as it is.
        expect(world.exists(SHARE_LIMITS_FILE)).to_equal(False)
        mode = (world.root / SHARE_FILE).stat().st_mode & 0o777
        expect(mode).to_equal(0o644)
        # Tried first, beside what Samba had.
        expect((world.control / "tried").read_text()).to_equal(
            SMB_CONF + "\n" + world.read(SHARE_FILE)
        )
        for line in (
            "\\\\testpi.local\\meepearl\n",
            " smb://testpi.local/meepearl\n",
            "If the name is not found, or the computer is refused:  "
            "\\\\10.0.0.12\\meepearl  or  smb://10.0.0.12/meepearl\n",
            "at least 12 characters",
            # The whole of that Samba is not this script's to close.
            "sudo meepearl-setup-pi --only firewall\n",
            "User name: meepearl.",
            "sudo meepearl-setup-pi --only share --undo\n",
        ):
            expect((line, line in told)).to_equal((line, True))
        leftovers = [name for name in world.snapshot() if ".meepearl.t" in name]
        expect(leftovers).to_equal([])

    def test_a_second_run_changes_nothing_and_says_how_to_change_the_password(
        self,
    ) -> None:
        world = self.world()
        self.share(world)
        before = world.snapshot()
        world.forget_calls()
        # No terminal is needed any more: nothing is typed.
        status, stdout, _ = world.run("--only", "share")
        expect(status).to_equal(0)
        expect("To change it: sudo smbpasswd meepearl" in stdout).to_equal(True)
        expect(world.changes()).to_equal(SHARE_CALLS[1:])
        expect(world.snapshot()).to_equal(before)

    def test_it_installs_samba_when_it_is_missing(self) -> None:
        world = self.world(installed=False)
        status, told = self.share(world)
        expect((status, told)).to_equal((0, told))
        expect(world.changes()).to_equal(
            [
                "apt-get update",
                # Before the package starts it.
                *SHARE_LIMITS_CALLS,
                "apt-get install -y --no-install-recommends samba",
                *SHARE_CALLS[1:3],
                "systemctl daemon-reload",
                "systemctl restart smbd.service",
                "systemctl disable --now nmbd.service",
                *SHARE_CALLS[:3],
                "systemctl daemon-reload",
                "systemctl enable smbd.service",
                "systemctl restart smbd.service",
            ]
        )
        expect("is not installed: installing it" in told).to_equal(True)
        # The whole of it is closed to what is not local, not the share alone.
        expect(SHARE_GLOBAL + "[meepearl]\n" in world.read(SHARE_FILE)).to_equal(True)
        expect("::" in world.read(SHARE_FILE)).to_equal(False)
        expect(world.read(SHARE_LIMITS_FILE)).to_equal(SHARE_LIMITS)
        mode = (world.root / SHARE_LIMITS_FILE).stat().st_mode & 0o777
        expect(mode).to_equal(0o644)
        expect("--only firewall" in told).to_equal(False)
        # Known by the next run.
        before = world.snapshot()
        world.forget_calls()
        expect(world.run("--only", "share")[0]).to_equal(0)
        expect(world.snapshot()).to_equal(before)
        expect(world.changes()).to_equal(
            [
                *SHARE_CALLS[1:3],
                "systemctl daemon-reload",
                "systemctl enable smbd.service",
                "systemctl restart smbd.service",
            ]
        )

    def test_a_share_from_before_the_limits_gets_them(self) -> None:
        world = self.world(installed=False)
        self.share(world)
        for left in ("", "[Service]\n"):
            (world.root / SHARE_LIMITS_FILE).unlink()
            if left:
                world.put(SHARE_LIMITS_FILE, left)
            world.forget_calls()
            expect(world.run("--only", "share")[0]).to_equal(0)
            expect(world.read(SHARE_LIMITS_FILE)).to_equal(SHARE_LIMITS)
            changes = world.changes()
            expect(
                changes.index("systemctl daemon-reload")
                < changes.index("systemctl restart smbd.service")
            ).to_equal(True)

    def test_a_samba_installed_again_by_its_owner_loses_the_limits(self) -> None:
        for undo in (False, True):
            world = self.world(installed=False)
            self.share(world)
            self.undo(world)
            # Purged with its settings, then installed again for another use.
            family = SMB_CONF + "[family]\n   path = /srv/family\n"
            world.put("etc/samba/smb.conf", family)
            before = world.snapshot()
            arguments = ("--undo",) if undo else ()
            told = self.share(world, "--dry-run", *arguments)[1]
            expect(f"rm -f {world.root}/{SHARE_LIMITS_FILE}" in told).to_equal(True)
            expect(world.snapshot()).to_equal(before)
            world.forget_calls()
            status = self.undo(world)[0] if undo else self.share(world)[0]
            expect((undo, status)).to_equal((undo, 0))
            expect((undo, world.exists(SHARE_LIMITS_FILE))).to_equal((undo, False))
            expect("systemctl try-restart smbd.service" in world.changes()).to_equal(
                True
            )

    def test_limits_taken_off_are_taken_off_again_after_a_cut(self) -> None:
        # Emptied, then the power went off before systemd was told.
        world = self.world()
        world.put(SHARE_LIMITS_FILE, "")
        expect(self.share(world)[0]).to_equal(0)
        expect(world.exists(SHARE_LIMITS_FILE)).to_equal(False)
        expect(world.changes()[:4]).to_equal(
            [
                "systemctl daemon-reload",
                "systemctl try-restart smbd.service",
                f"rm -f <root>/{SHARE_LIMITS_FILE}",
                "systemctl daemon-reload",
            ]
        )

    def test_a_dry_run_of_a_share_in_place_does_not_write_the_limits(self) -> None:
        world = self.world(installed=False)
        self.share(world)
        told = self.share(world, "--dry-run")[1]
        expect((SHARE_LIMITS in told, "daemon-reload" in told)).to_equal((False, True))

    def test_a_samba_it_installed_is_closed_even_without_a_password(self) -> None:
        world = self.world(installed=False)
        world.set("add-exit", "1")
        world.set("nmbd-exit", "1")
        status, told = self.share(world)
        expect((status, "nothing is shared" in told)).to_equal((1, True))
        expect(world.read(SHARE_FILE).endswith(SHARE_GLOBAL)).to_equal(True)
        world.set("add-exit", "0")
        expect(self.share(world)[0]).to_equal(0)
        expect(SHARE_GLOBAL + "[meepearl]\n" in world.read(SHARE_FILE)).to_equal(True)

    def test_undo_stops_the_samba_it_installed_and_keeps_it_closed(self) -> None:
        # From a share, or from a run that stopped at the password.
        for shared in (True, False):
            world = self.world(installed=False)
            world.set("add-exit", "0" if shared else "1")
            self.share(world)
            world.set("add-exit", "0")
            world.forget_calls()
            status, stdout, stderr = self.undo(world)
            expect((status, stderr)).to_equal((0, ""))
            stop = "systemctl disable --now smbd.service"
            taken_back = [SHARE_UNDO_CALLS[0], SHARE_CALLS[2]] if shared else []
            expect(world.changes()).to_equal([*taken_back, stop])
            expect("is stopped. sudo apt remove samba" in stdout).to_equal(True)
            expect(world.has_account()).to_equal(False)
            expect(world.read(SHARE_FILE).endswith(SHARE_GLOBAL)).to_equal(True)
            expect(SHARE_LINE in world.read("etc/samba/smb.conf")).to_equal(True)
            # Again: it still knows that this Samba is its own.
            before = world.snapshot()
            world.forget_calls()
            expect(self.undo(world)[0]).to_equal(0)
            expect(world.changes()).to_equal([stop])
            expect(world.snapshot()).to_equal(before)
            # And so does the next share, which starts it again.
            world.forget_calls()
            status, told = self.share(world)
            expect((status, "--only firewall" in told)).to_equal((0, False))
            expect(world.changes()).to_equal(
                [
                    *SHARE_CALLS[:3],
                    "systemctl daemon-reload",
                    "systemctl enable smbd.service",
                    "systemctl restart smbd.service",
                ]
            )
            expect(SHARE_GLOBAL + "[meepearl]\n" in world.read(SHARE_FILE)).to_equal(
                True
            )

    def test_undo_does_not_stop_a_samba_that_has_another_use_since(self) -> None:
        for other in ("share", "account", "near", "unknown", "unlisted"):
            world = self.world(installed=False)
            self.share(world)
            if other == "share":
                with open(world.root / "etc/samba/smb.conf", "a") as settings:
                    settings.write("[Family]\n   path = /srv/family\n")
            elif other == "account":
                world.set("others", "someone:1000:\n")
            elif other == "near":
                world.set("others", "mariner2:1001:\n")
            elif other == "unlisted":
                world.set("list-exit", "1")
            else:
                world.set("testparm-exit", "1")
            world.forget_calls()
            status, stdout, stderr = self.undo(world)
            expect((other, status, stderr)).to_equal((other, 0, ""))
            expect(world.changes()).to_equal(
                [SHARE_UNDO_CALLS[0], SHARE_CALLS[2], *SHARE_UNDO_CALLS[1:3]]
            )
            expect("Samba is not stopped" in stdout).to_equal(True)
            expect(world.read(SHARE_FILE).endswith(SHARE_GLOBAL)).to_equal(True)
            expect(SHARE_LINE in world.read("etc/samba/smb.conf")).to_equal(True)

    def test_undo_of_the_samba_it_installed_is_taken_up_again(self) -> None:
        for step in ("remove-exit", "disable-exit"):
            world = self.world(installed=False)
            self.share(world)
            world.set(step, "1")
            status, stdout, stderr = self.undo(world)
            expect((step, status, "run this again" in stderr)).to_equal((step, 1, True))
            expect("no longer shared" in stdout).to_equal(False)
            world.set(step, "0")
            expect(self.undo(world)[0]).to_equal(0)
            expect(world.has_account()).to_equal(False)
            expect(world.changes()[-1]).to_equal("systemctl disable --now smbd.service")

    def test_its_samba_is_known_again_once_it_was_taken_away(self) -> None:
        # Removed, which leaves its settings, or purged, which does not.
        for purged in (True, False):
            world = self.world(installed=False)
            self.share(world)
            for name in ("smbd", "testparm", "pdbedit", "smbpasswd", "smbcontrol"):
                (world.bin / name).unlink()
            if purged:
                (world.root / "etc/samba/smb.conf").unlink()
            else:
                world.set("smb.conf", world.read("etc/samba/smb.conf"))
            world.set("account", "")
            status, stdout, stderr = self.undo(world)
            expect((status, stderr, "Samba" in stdout)).to_equal((0, "", False))
            # As a share made before there were limits leaves it.
            (world.root / SHARE_LIMITS_FILE).unlink()
            world.forget_calls()
            status, told = self.share(world)
            expect((status, "--only firewall" in told)).to_equal((0, False))
            expect(world.changes()[:4]).to_equal(
                [
                    "apt-get update",
                    *SHARE_LIMITS_CALLS,
                    "apt-get install -y --no-install-recommends samba",
                ]
            )
            expect(SHARE_GLOBAL + "[meepearl]\n" in world.read(SHARE_FILE)).to_equal(
                True
            )

    def test_settings_an_earlier_samba_left_are_not_taken_for_its_own(self) -> None:
        for settings, others, account in (
            (SMB_CONF + "[family]\n   path = /srv/family\n", "", False),
            (SMB_CONF, "someone:1000:\n", False),
            (SMB_CONF, "", True),
        ):
            world = self.world(installed=False, account=account)
            world.put("etc/samba/smb.conf", settings)
            world.set("others", others)
            status, told = self.share(world)
            expect((status, "--only firewall" in told)).to_equal((0, True))
            expect("[global]" in world.read(SHARE_FILE)).to_equal(False)
            expect("systemctl disable --now nmbd.service" in world.changes()).to_equal(
                False
            )
            expect(self.undo(world)[0]).to_equal(0)
            expect((world.has_account(), world.exists(SHARE_FILE))).to_equal(
                (account, False)
            )
            expect(world.read("etc/samba/smb.conf")).to_equal(settings)

    def test_settings_that_came_without_a_samba_do_not_make_it_somebody_s(self) -> None:
        # samba-common, which smbclient needs, brings them.
        world = self.world(installed=False)
        world.put("etc/samba/smb.conf", SMB_CONF)
        status, told = self.share(world)
        expect((status, "--only firewall" in told)).to_equal((0, False))
        expect(SHARE_GLOBAL + "[meepearl]\n" in world.read(SHARE_FILE)).to_equal(True)
        expect("not installed" in world.read(SHARE_FILE)).to_equal(False)

    def test_a_run_cut_once_samba_is_installed_is_taken_up_again(self) -> None:
        for settings in (True, False):
            for again in (True, False):
                world = self.world(installed=False)
                if settings:
                    world.put("etc/samba/smb.conf", SMB_CONF)
                world.set("cut", "apt-get")
                expect(self.share(world)[0] != 0).to_equal(True)
                world.set("cut", "")
                world.forget_calls()
                if again:
                    status, told = self.share(world)
                    expect((status, "--only firewall" in told)).to_equal((0, False))
                    expect(
                        SHARE_GLOBAL + "[meepearl]\n" in world.read(SHARE_FILE)
                    ).to_equal(True)
                    expect(
                        "systemctl disable --now nmbd.service" in world.changes()
                    ).to_equal(True)
                else:
                    status, stdout, stderr = self.undo(world)
                    expect((status, stderr)).to_equal((0, ""))
                    expect(world.changes()[-1]).to_equal(
                        "systemctl disable --now smbd.service"
                    )
                    expect("password" in stdout).to_equal(False)
                    expect(world.read(SHARE_FILE).endswith(SHARE_GLOBAL)).to_equal(True)

    def test_a_run_cut_after_the_password_is_undone_whole(self) -> None:
        for installed in (True, False):
            world = self.world(installed=installed)
            world.set("cut", "smbpasswd")
            expect(self.share(world)[0] != 0).to_equal(True)
            expect(world.has_account()).to_equal(True)
            world.set("cut", "")
            status, stdout, stderr = self.undo(world)
            expect((status, stderr)).to_equal((0, ""))
            expect("Its password is removed." in stdout).to_equal(True)
            expect(world.has_account()).to_equal(False)
            expect(world.exists(SHARE_FILE)).to_equal(not installed)
            # Again: nothing is removed, and nothing is said to be.
            expect("password" in self.undo(world)[1]).to_equal(False)

    def test_undo_keeps_an_account_that_was_there_before_the_share(self) -> None:
        world = self.world(account=True)
        for _ in range(2):
            expect(self.share(world)[0]).to_equal(0)
        world.forget_calls()
        status, stdout, _ = self.undo(world)
        expect((status, world.has_account())).to_equal((0, True))
        expect("Its password is removed" in stdout).to_equal(False)
        expect("was not made by this script: it is kept" in stdout).to_equal(True)
        expect(world.changes()).to_equal(SHARE_UNDO_CALLS[1:])

    def test_an_account_made_by_hand_after_an_undo_is_somebody_s(self) -> None:
        for shared_again in (False, True):
            world = self.world(installed=False)
            self.share(world)
            self.undo(world)
            world.account.write_text("meepearl")
            if shared_again:
                expect(self.share(world)[0]).to_equal(0)
            status, stdout, _ = self.undo(world)
            expect((status, world.has_account())).to_equal((0, True))
            # Somebody uses that Samba: it stays closed, but goes on.
            expect("Samba is not stopped" in stdout).to_equal(True)

    def test_an_account_whose_password_was_not_chosen_is_not_the_share_s(self) -> None:
        for installed in (True, False):
            world = self.world(installed=installed)
            world.set("add-exit", "1")
            self.share(world)
            world.account.write_text("meepearl")
            expect(self.undo(world)[0]).to_equal(0)
            expect(world.has_account()).to_equal(True)

    def test_a_dry_run_says_what_a_run_does_where_samba_is_not_installed(self) -> None:
        for settings, closed in (
            (None, True),
            (SMB_CONF, True),
            (SMB_CONF + "  [family]\n   path = /srv/family\n", False),
        ):
            world = self.world(installed=False)
            if settings:
                world.put("etc/samba/smb.conf", settings)
            before = world.snapshot()
            status, told = self.share(world, "--dry-run")
            expect((status, world.snapshot() == before)).to_equal((0, True))
            expect("disable --now nmbd.service" in told).to_equal(closed)
            expect(self.share(world)[0]).to_equal(0)
            expect(world.read(SHARE_FILE) in told).to_equal(True)
            # Written before Samba is there, and once in all.
            expect(told.count(SHARE_LIMITS)).to_equal(1)
            # And taken off again, where Samba turns out to be somebody's.
            off = f"rm -f {world.root}/{SHARE_LIMITS_FILE}"
            expect(off in told).to_equal(not closed)
            expect(told.index(SHARE_LIMITS) < told.index("install -y")).to_equal(True)
            expect(world.exists(SHARE_LIMITS_FILE)).to_equal(closed)

    def _follow(self, world: _ShareWorld, cut: int, when: str) -> None:
        """The world with a Samba that keeps what it was last told, and where
        the power goes off at the command number `cut` that changes something."""
        c, etc = world.control, world.root / "etc/samba"
        for name in ("apt-get", "systemctl"):
            (world.bin / name).unlink()
        cp, mkdir = _tool("cp"), _tool("mkdir")
        read = (
            f"cat {etc}/smb.conf > {c}/told; if grep -qx '{SHARE_LINE.strip()}'"
            f" {etc}/smb.conf; then cat {etc}/meepearl.conf >> {c}/told; fi"
        )
        world._stub(
            "apt-get",
            f'if [ "$1" = install ] && [ -d {world.base}/samba ]; then\n'
            f"  {mkdir} -p {etc}; [ -e {etc}/smb.conf ] || cat {c}/smb.conf"
            f" > {etc}/smb.conf\n"
            f"  {cp} -p {world.base}/samba/* {world.bin}/\n"
            f"  {read}; echo yes > {c}/enabled\n"
            f"  cat {c}/limits > {c}/limits-first\n"
            f"  cat {c}/limits > {c}/limits-held\nfi",
        )
        world._stub(
            "systemctl",
            'case "$1 $2 $3" in\n'
            f'  "enable smbd.service ") echo yes > {c}/enabled;;\n'
            f'  "disable --now smbd.service") : > {c}/enabled; : > {c}/told;;\n'
            f'  "is-active --quiet smbd.service") [ -s {c}/told ];;\n'
            f'  "try-reload-or-restart smbd.service "|"reload smbd.service ")'
            f" [ ! -s {c}/told ] || {{ {read}; }};;\n"
            f'  "daemon-reload  ") cat {etc}/../{SHARE_LIMITS_FILE[4:]}'
            f" > {c}/limits 2>/dev/null || : > {c}/limits;;\n"
            f'  "try-restart smbd.service ") [ ! -s {c}/told ]'
            f" || {{ {read}; cat {c}/limits > {c}/limits-held; }};;\n"
            f"  *restart*smbd.service*) {read}; cat {c}/limits > {c}/limits-held;;\n"
            "esac",
        )
        reals = world.base / "reals"
        reals.mkdir()
        (c / "cut-at").write_text(str(cut))
        (c / "count").write_text("0")
        (c / "limits").write_text("")
        (c / "limits-held").write_text("")
        for name in SHARE_CUT:
            for folder in (world.bin, world.base / "samba"):
                stub = folder / name
                if not stub.is_symlink() and not stub.exists():
                    continue
                if stub.is_symlink():
                    real = str(stub.resolve())
                    stub.unlink()
                else:
                    real = str(stub.rename(reals / name))
                stub.write_text(
                    # The stand-ins use some of them too: that is no cut.
                    f'#!/bin/sh\n[ "$(cat /proc/$PPID/comm)" = bash ]'
                    f' || exec {real} "$@"\n'
                    f"n=$(($(cat {c}/count) + 1)); echo $n > {c}/count\n"
                    f'[ "$n" -eq "$(cat {c}/cut-at)" ]'
                    f' || exec {real} "$@"\n'
                    f": > {c}/power-off\n"
                    + (f'{real} "$@"\n' if when == "after" else "")
                    + 'kill -9 "$PPID"\n'
                )
                stub.chmod(0o755)

    def _purge(self, world: _ShareWorld) -> None:
        text = (SCRIPT.parent.parent / "debian/meepearl.postrm").read_text()
        part = text.partition("    used=\n")[2].partition("  ;;")[0]
        part = re.sub("(?<!include = )/etc/samba", f"{world.root}/etc/samba", part)
        part = part.replace("/etc/systemd", f"{world.root}/etc/systemd")
        part = part.replace("/run/systemd/system", str(world.root))
        done = subprocess.run(
            [_tool("sh"), "-c", "set -e\nused=\n" + part],
            env=world.env(None),
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect((done.returncode, done.stderr)).to_equal((0, ""))

    def _cut_world(self, name: str) -> _ShareWorld:
        world = self.world(installed="there" in name, account="account" in name)
        world.set("told", "")
        world.set("enabled", "")
        if "settings" in name:
            world.put("etc/samba/smb.conf", SMB_CONF)
        if "family" in name:
            world.put(
                "etc/samba/smb.conf", SMB_CONF + "[family]\n   path = /srv/family\n"
            )
        if "undone" in name:
            self.share(world)
            self.undo(world)
            if "by hand" in name:
                world.account.write_text("meepearl")
        if "there" in name or "by hand" in name:
            # It runs, with the settings it has.
            text = world.read("etc/samba/smb.conf")
            if SHARE_LINE in text:
                text += world.read(SHARE_FILE)
            world.set("told", text)
            world.set("enabled", "yes")
        return world

    def _one_cut(self, name: str, first: str, cut: int, when: str, then: str) -> bool:
        world = self._cut_world(name)
        theirs = world.has_account()
        if first == "undo":
            self.share(world)
            if not (world.control / "told").read_text():
                world.set(
                    "told", world.read("etc/samba/smb.conf") + world.read(SHARE_FILE)
                )
                world.set("enabled", "yes")
        self._follow(world, cut, when)
        runs = {
            "share": lambda: self.share(world)[0],
            "undo": lambda: self.undo(world)[0],
            "purge": lambda: self._purge(world) or 0,
        }
        runs[first]()
        happened = (world.control / "power-off").exists()
        world.set("cut-at", "0")
        case = (name, first, cut, when, then)
        expect((case, runs[then]())).to_equal((case, 0))
        told = world.control / "told"
        # Empty: it is stopped, or not switched on.
        runs_now = bool(told.read_text())
        on_disk = ""
        if world.exists("etc/samba/smb.conf"):
            on_disk = world.read("etc/samba/smb.conf")
        if SHARE_LINE in on_disk:
            on_disk += world.read(SHARE_FILE)
        installed_by_it = not ("there" in name or "family" in name or name == "account")
        if theirs or then == "share":
            expect((case, world.has_account())).to_equal((case, True))
        else:
            expect((case, world.has_account())).to_equal((case, False))
        if then == "share":
            expect((case, "[meepearl]" in told.read_text())).to_equal((case, True))
        elif runs_now:
            expect((case, "[meepearl]" in told.read_text())).to_equal((case, False))
        if installed_by_it and runs_now:
            # What its owner did not ask for: told at once, and at the next start.
            for settings in (told.read_text(), on_disk):
                expect((case, SHARE_GLOBAL in settings)).to_equal((case, True))
        first_start = world.control / "limits-first"
        if first_start.exists():
            # From the moment the package starts it.
            expect((case, first_start.read_text())).to_equal((case, SHARE_LIMITS))
        if name == "family" and runs_now:
            # Somebody's settings were waiting for it: it is not held to them.
            held = (world.control / "limits-held").read_text()
            expect((case, held)).to_equal((case, ""))
            expect((case, world.exists(SHARE_LIMITS_FILE))).to_equal((case, False))
        if installed_by_it and then == "share":
            expect((case, world.read(SHARE_LIMITS_FILE))).to_equal((case, SHARE_LIMITS))
            held = (world.control / "limits-held").read_text()
            expect((case, held)).to_equal((case, SHARE_LIMITS))
        if installed_by_it and then != "share" and not theirs:
            enabled = bool((world.control / "enabled").read_text())
            expect((case, runs_now, enabled)).to_equal((case, False, False))
        if not installed_by_it and "there" in name:
            expect((case, runs_now)).to_equal((case, True))
        if then == "purge" and not (theirs and installed_by_it):
            expect((case, SHARE_LINE in on_disk)).to_equal((case, False))
            expect((case, world.exists(SHARE_FILE))).to_equal((case, False))
            expect((case, world.exists(SHARE_LIMITS_FILE))).to_equal((case, False))
        remove_tree(world.base, True)
        return happened

    def test_a_cut_at_any_command_leaves_no_samba_open_and_no_account_lost(
        self,
    ) -> None:
        def all_cuts(name: str, first: str, when: str) -> int:
            cut = 1
            while True:
                happened = [
                    self._one_cut(name, first, cut, when, then)
                    for then in ("share", "undo", "purge")
                ]
                if not any(happened):
                    return cut
                cut += 1

        names = ("nothing", "settings", "family", "account", "undone")
        names += ("undone by hand", "there", "there account")
        with ThreadPoolExecutor(8) as pool:
            done = [
                pool.submit(all_cuts, name, first, when)
                for name in names
                for first in ("share", "undo")
                for when in ("before", "after")
            ]
            counts = [one.result() for one in done]
        expect((min(counts) > 3, max(counts) > 15)).to_equal((True, True))

    def test_the_block_alone_does_not_make_a_samba_its_own(self) -> None:
        # The settings of Samba do not name the file: it is another Samba.
        world = self.world()
        world.put(SHARE_FILE, SHARE_GLOBAL)
        status, told = self.share(world)
        expect((status, "--only firewall" in told)).to_equal((0, True))
        expect("[global]" in world.read(SHARE_FILE)).to_equal(False)

    def test_an_installation_that_fails_shares_nothing(self) -> None:
        world = self.world(installed=False)
        world.set("apt-exit", "100")
        status, told = self.share(world)
        expect(status).to_equal(100)
        expect("sudo meepearl-setup-pi --only share --undo" in told).to_equal(True)
        expect("[" in world.read(SHARE_FILE)).to_equal(False)
        expect(world.has_account()).to_equal(False)
        # One that was unpacked and not set up may run already.
        expect(world.read(SHARE_LIMITS_FILE)).to_equal(SHARE_LIMITS)
        expect(self.undo(world)[0]).to_equal(0)
        expect(world.exists(SHARE_FILE)).to_equal(False)
        expect(world.exists(SHARE_LIMITS_FILE)).to_equal(False)

    def test_the_refused_kinds_never_have_one_that_a_printer_prints(self) -> None:
        world = self.world()
        self.share(world)
        refused = re.findall(r"veto files = (.*)", world.read(SHARE_FILE))[0]
        names = refused.strip("/").split("/")
        printed = get_supported_extensions()
        expect(len(printed) >= 6).to_equal(True)
        expect(sorted(one for one in printed if f"*{one}" in names)).to_equal([])
        for name in (".upload-*.part", ".sdcp_uploads", "*.3mf", "*.gcode", "*.stl"):
            expect((name, name in names)).to_equal((name, True))
        # What a Mac writes beside each file is let through.
        expect([one for one in names if one.startswith("._")]).to_equal([])

    def test_without_a_terminal_it_changes_nothing(self) -> None:
        for installed in (True, False):
            world = self.world(installed=installed)
            self.assert_refused(world, SHARE_NO_TERMINAL, terminal=False)

    def test_a_share_made_by_hand_is_left_alone(self) -> None:
        for path in ("/mnt/usb_share", "/mnt/usb_share/"):
            world = self.world()
            world.put("etc/samba/smb.conf", SMB_CONF + f"[resin]\n   path = {path}\n")
            self.assert_refused(
                world, "already share /mnt/usb_share, under the name resin:"
            )

    def test_a_share_of_that_name_made_by_hand_is_left_alone(self) -> None:
        world = self.world()
        world.put("etc/samba/smb.conf", SMB_CONF + "[Meepearl]\n   path = /srv/x\n")
        self.assert_refused(world, "already have a share named meepearl")
        # Also beside what an undo leaves, which has no share.
        world = self.world(installed=False)
        self.share(world)
        self.undo(world)
        settings = world.read("etc/samba/smb.conf")
        world.put("etc/samba/smb.conf", settings + "[Meepearl]\n   path = /srv/x\n")
        world.forget_calls()
        self.assert_refused(world, "already have a share named meepearl")
        # Nor is it stopped with what the script takes back.
        expect("Samba is not stopped" in self.undo(world)[1]).to_equal(True)

    def test_settings_of_samba_with_an_error_are_left_alone(self) -> None:
        world = self.world()
        world.set("testparm-exit", "1")
        self.assert_refused(world, "its settings have an error")

    def test_a_folder_that_cannot_be_shared_is_refused(self) -> None:
        for folder, said in (
            ("/mnt/not-there\n", "is not there: /mnt/not-there."),
            ("/mnt/usb%share\n", "cannot be given"),
            ('/mnt/usb"share\n', "cannot be given"),
            ("/mnt/usb_share\nx\n", "cannot be given"),
            ("usb_share\n", "cannot be given"),
            ("", "cannot be given"),
        ):
            with self.subTest(folder=folder):
                world = self.world()
                world.set("folder", folder)
                self.assert_refused(world, said)
        world = self.world()
        world.set("python-exit", "1")
        self.assert_refused(world, "could not be told from Meepearl's settings")

    def test_settings_that_samba_refuses_are_not_put_in_place(self) -> None:
        world = self.world()
        world.set("trial-exit", "1")
        before = world.snapshot()
        status, told = self.share(world)
        expect((status, "Samba does not take these settings" in told)).to_equal(
            (1, True)
        )
        expect(world.snapshot()).to_equal(before)
        # The password it had just been given goes too.
        expect(world.has_account()).to_equal(False)
        # One that was there before stays, and so does the share in place.
        world = self.world()
        self.share(world)
        before = world.snapshot()
        world.set("trial-exit", "1")
        status, _ = self.share(world)
        expect(status).to_equal(1)
        expect(world.snapshot()).to_equal(before)
        expect(world.has_account()).to_equal(True)

    def test_no_password_chosen_shares_nothing(self) -> None:
        world = self.world()
        world.set("add-exit", "1")
        before = world.snapshot()
        status, told = self.share(world)
        expect((status, "nothing is shared" in told)).to_equal((1, True))
        expect(world.snapshot()).to_equal(before)
        expect(world.changes()).to_equal(
            ["smbpasswd -a meepearl", "rm -f <root>/etc/samba/meepearl.conf"]
        )

    def test_samba_that_does_not_start_is_said(self) -> None:
        for step in ("enable-exit", "reload-exit"):
            world = self.world()
            world.set(step, "1")
            status, told = self.share(world)
            expect((step, status, "Samba did not start" in told)).to_equal(
                (step, 1, True)
            )
            expect("is shared on the local network" in told).to_equal(False)

    def test_a_dry_run_changes_nothing(self) -> None:
        for installed in (True, False):
            for arguments in ((), ("--undo",)):
                world = self.world(installed=installed)
                before = world.snapshot()
                status, stdout, _ = world.run(
                    "--only", "share", *arguments, "--dry-run"
                )
                expect(status).to_equal(0)
                expect(world.changes()).to_equal([])
                expect(world.snapshot()).to_equal(before)
                expect("Dry run: nothing was changed." in stdout).to_equal(True)

    def test_it_is_not_part_of_the_run_without_a_part(self) -> None:
        world = self.world()
        _, stdout, _ = world.run("--dry-run")
        expect("samba" in stdout.lower() or "share]" in stdout).to_equal(False)

    def test_undo_takes_back_what_the_part_did(self) -> None:
        world = self.world()
        world.put("mnt/usb_share/model.ctb", "a model")
        self.share(world)
        world.forget_calls()
        status, stdout, stderr = self.undo(world)
        expect((status, stderr)).to_equal((0, ""))
        expect(world.changes()).to_equal(SHARE_UNDO_CALLS)
        expect(world.read("etc/samba/smb.conf")).to_equal(SMB_CONF)
        expect(world.exists(SHARE_FILE)).to_equal(False)
        expect(world.has_account()).to_equal(False)
        expect(world.read("mnt/usb_share/model.ctb")).to_equal("a model")
        # That Samba was here before: nothing to say of it.
        expect("Samba" in stdout).to_equal(False)
        # Again: nothing is left to take back.
        world.forget_calls()
        before = world.snapshot()
        expect(self.undo(world)[0]).to_equal(0)
        expect(world.snapshot()).to_equal(before)

    def test_undo_leaves_the_account_of_another_share_alone(self) -> None:
        world = self.world(account=True)
        expect(self.undo(world)[0]).to_equal(0)
        expect((world.has_account(), world.changes())).to_equal((True, []))

    def test_undo_that_could_not_finish_is_taken_up_again(self) -> None:
        for step in ("remove-exit", "reload-exit"):
            world = self.world()
            self.share(world)
            world.set(step, "1")
            status, _, stderr = self.undo(world)
            expect((status, "To finish, run this again" in stderr)).to_equal((1, True))
            world.set(step, "0")
            world.forget_calls()
            expect(self.undo(world)[0]).to_equal(0)
            expect((world.has_account(), world.exists(SHARE_FILE))).to_equal(
                (False, False)
            )

    def test_undo_without_samba_is_fine(self) -> None:
        world = self.world(installed=False)
        world.set("running-exit", "4")
        status, _, stderr = self.undo(world)
        expect((status, stderr)).to_equal((0, ""))
        expect(world.changes()).to_equal([])

    def test_undo_stops_at_a_step_that_fails(self) -> None:
        for step, said, done in (
            ("reload-exit", "Samba could not be told", 2),
            ("remove-exit", "The password of the shared folder could not be", 1),
        ):
            world = self.world()
            self.share(world)
            world.forget_calls()
            world.set(step, "1")
            status, stdout, stderr = self.undo(world)
            expect((step, status, said in stderr)).to_equal((step, 1, True))
            expect(world.changes()).to_equal(SHARE_UNDO_CALLS[:done])
            expect("no longer shared" in stdout).to_equal(False)

    def test_the_options_of_the_other_parts_are_refused_with_it(self) -> None:
        for arguments, said in (
            (("--force",), "Not with --only share: --force"),
            (("--size", "4"), "Not with --only share: --size"),
            (("--email", "a@example.org"), "Only with --only certificate: --email"),
            (("--confirm",), "Not without --only firewall: --confirm"),
        ):
            world = self.world()
            status, _, stderr = world.run("--only", "share", *arguments)
            expect((said, status, said in stderr)).to_equal((said, 1, True))
            expect(world.changes()).to_equal([])

    def test_the_password_never_goes_through_the_script(self) -> None:
        typed = [
            line.strip()
            for _, line in _code_lines()
            if re.search(r"\bsmbpasswd\s+-[as]", line)
        ]
        expect(typed).to_equal(["if ! run smbpasswd -a meepearl; then"])


class UndoTextTest(TestCase):
    def test_usage_has_the_forms_and_fits_in_80_columns(self) -> None:
        world = _World(RASPBERRY)
        self.addCleanup(remove_tree, world.base, True)
        status, stdout, _ = world.run("--help")
        expect(status).to_equal(0)
        lines = stdout.splitlines()
        end = [i for i, line in enumerate(lines) if line.startswith("Raspberry Pi")][0]
        for line in lines[:end]:
            expect((line, len(line) <= 80)).to_equal((line, True))
        for form in (
            "  sudo meepearl-setup-pi --only firewall --confirm [--dry-run]",
            "  sudo meepearl-setup-pi --only firewall --undo [--dry-run]",
            "  sudo meepearl-setup-pi --only certificate --undo [--dry-run]",
            "  sudo meepearl-setup-pi --only share [--dry-run]",
            "  sudo meepearl-setup-pi --only share --undo [--dry-run]",
        ):
            expect((form, form in lines)).to_equal((form, True))
        text = "\n".join(lines[:end])
        expect("--confirm" in text and "--undo" in text).to_equal(True)

    def test_the_new_code_has_no_trap_and_no_new_read(self) -> None:
        reads = [line for _, line in _code_lines() if re.search(r"\bread\b", line)]
        expect(len(reads)).to_equal(3)
        expect(SCRIPT.read_text().count("trap '")).to_equal(1)


CHECK_LINES = "ok: the page is not open\nto do: forward port 443\n"
CHECK_SUMMARY = "1 thing is left to do.\n"


class _CheckWorld(_FirewallWorld):
    """The firewall world, with a `meepearl` that knows `check-internet` alone:
    it logs its arguments, prints what a test sets in `control` and exits with
    the status a test sets."""

    def __init__(self, files: dict[str, str] | None = None, user: int = 0) -> None:
        super().__init__(files)
        self.set("check-out", CHECK_LINES + CHECK_SUMMARY)
        self.set("check-said", "")
        self.set("check-status", "1")
        c = shlex.quote(str(self.control))
        self._stub(
            "id",
            f'[ "$1" = -u ] && echo {user}\nexit 0',
        )
        self._stub(
            "meepearl",
            '[ "$*" = check-internet ] || { echo "meepearl: only check-internet'
            ' is allowed here: $*" >&2; exit 98; }\n'
            f"cat {c}/check-out; cat {c}/check-said >&2\n"
            f'exit "$(cat {c}/check-status)"',
        )


class CheckTest(TestCase):
    def setUp(self) -> None:
        self.world = _CheckWorld()
        self.addCleanup(remove_tree, self.world.base, True)

    def test_check_runs_the_command_and_gives_its_status(self) -> None:
        for status in (0, 1, 3):
            with self.subTest(status=status):
                self.world.set("check-status", str(status))
                self.world.forget_calls()
                got, _, _ = self.world.run("--check")
                expect(got).to_equal(status)
                expect(self.world.calls()).to_equal(
                    ["id -u", "meepearl check-internet"]
                )

    def test_check_lets_its_lines_through_and_adds_nothing(self) -> None:
        self.world.set("check-said", "cannot tell from here: the log\n")
        status, stdout, stderr = self.world.run("--check")
        expect(status).to_equal(1)
        expect(stdout).to_equal(CHECK_LINES + CHECK_SUMMARY)
        expect(_said(stderr)).to_equal("cannot tell from here: the log\n")

    def test_check_changes_nothing(self) -> None:
        before = self.world.snapshot()
        self.world.run("--check")
        expect(self.world.snapshot()).to_equal(before)
        expect(self.world.calls()).to_equal(["id -u", "meepearl check-internet"])
        expect(self.world.changes()).to_equal([])

    def test_check_is_given_alone(self) -> None:
        for others in (
            ("--only", "usb"),
            ("--only", "firewall"),
            ("--only", "certificate"),
            ("--confirm",),
            ("--undo",),
            ("--dry-run",),
            ("--size", "10"),
            ("--force",),
            ("--domain", "a.example.org"),
            ("--dns-provider", "ovh"),
            ("--email", "me@example.org"),
            ("--add-backports",),
        ):
            for arguments in (("--check", *others), (*others, "--check")):
                with self.subTest(arguments=arguments):
                    self.world.forget_calls()
                    status, stdout, stderr = self.world.run(*arguments)
                    expect(status).to_equal(1)
                    expect("--check is given alone\n" in stderr).to_equal(True)
                    expect("Usage:" in stdout).to_equal(True)
                    expect(self.world.calls()).to_equal([])

    def test_check_needs_root(self) -> None:
        world = _CheckWorld(user=1000)
        self.addCleanup(remove_tree, world.base, True)
        status, stdout, stderr = world.run("--check")
        expect((status, stdout)).to_equal((1, ""))
        expect("this script must be run as root" in stderr).to_equal(True)
        expect("meepearl check-internet" in world.calls()).to_equal(False)

    def test_check_without_the_package(self) -> None:
        self.world.remove("meepearl")
        status, stdout, stderr = self.world.run("--check")
        expect((status, stdout)).to_equal((1, ""))
        expect(_said(stderr)).to_equal("Install the meepearl package first.\n")
        expect(self.world.calls()).to_equal(["id -u"])

    def test_check_is_not_stopped_by_what_stops_the_other_parts(self) -> None:
        # Not Debian 13, no nft, no program for the firewall, and an account
        # named meepearl that is a login account.
        world = _CheckWorld({**RASPBERRY, "etc/os-release": "ID=debian\n"})
        self.addCleanup(remove_tree, world.base, True)
        world.remove("nft")
        (world.root / FW_PROGRAM).unlink()
        world._stub(
            "getent",
            'echo "meepearl:x:1001:1001::/home/meepearl:/bin/bash"; exit 0',
        )
        world.set("check-status", "0")
        status, stdout, stderr = world.run("--check")
        expect((status, stdout)).to_equal((0, CHECK_LINES + CHECK_SUMMARY))
        expect(_said(stderr)).to_equal("")
        expect(world.calls()).to_equal(["id -u", "meepearl check-internet"])

    def test_usage_has_the_form_and_the_option_and_fits_in_80_columns(self) -> None:
        status, stdout, _ = self.world.run("--help")
        expect(status).to_equal(0)
        lines = stdout.splitlines()
        end = [i for i, line in enumerate(lines) if line.startswith("Raspberry Pi")][0]
        for line in lines[:end]:
            expect((line, len(line) <= 80)).to_equal((line, True))
        expect("  sudo meepearl-setup-pi --check" in lines).to_equal(True)
        option = [i for i, line in enumerate(lines) if line.startswith("  --check ")]
        expect(len(option)).to_equal(1)
        text = " ".join(
            line.strip() for line in itertools.islice(lines, option[0], option[0] + 3)
        )
        expect("without changing anything" in text).to_equal(True)
        expect("(meepearl check-internet)" in text).to_equal(True)
