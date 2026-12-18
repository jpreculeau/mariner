"""Tests of `dist/scripts/mariner3d-setup-pi`, the script that sets a Raspberry
Pi or an Armbian board up as a USB drive for the printer.

The script edits the boot files, `/etc/fstab` and makes a 2 GB file, as root.
So it is never run as it is: every run goes through `_World.run`, which gives
it a folder of its own as the root of the system (`MARINER3D_ROOT`) and a
`PATH` holding only stand-ins for the commands that act on the system and
copies of a few harmless ones. Whatever path the script forgot to put in the
folder would then find nothing, instead of the real file.
"""

import pathlib
import re
import shlex
import shutil
import subprocess
import tempfile
from unittest import TestCase

from pyexpect import expect

SCRIPT = (
    pathlib.Path(__file__).parent.parent.parent
    / "dist"
    / "scripts"
    / "mariner3d-setup-pi"
)

# Lines where a real path, not one under MARINER3D_ROOT, is what is wanted.
# A line of the script that has such a path and is in none of these fails
# the test: it would read or change the real system when tested.
REAL_PATH_ALLOWED = (
    # The folder the boot files are in is named as the system names it;
    # the folder of the tests is put in front where it is used.
    ("BOOT=/boot", "the name of the folder, shown in a message and added to the root"),
    (
        '"cannot find config.txt under /boot or /boot/firmware"',
        "tells the owner where it looked",
    ),
    # Words said to whoever runs it, who knows the system by its real paths.
    ('log "creating /piusb.bin', "message"),
    ('log "/piusb.bin already exists', "message"),
    ('log "created /mnt/usb_share"', "message"),
    ('log "fstab entry for /piusb.bin already present"', "message"),
    ('log "added fstab entry for /piusb.bin"', "message"),
    # What is written in /etc/fstab is read by the system at its boot, where
    # there is no root folder: it has to be the real paths.
    ('line="/piusb.bin /mnt/usb_share vfat', "the line put in fstab"),
    # What to look for in the lines of fstab: the same real paths.
    ("grep -qE '^[[:space:]]*/piusb", "the line looked for in fstab"),
)
SHELL_TOOLS = (
    "bash",
    "sh",
    "cat",
    "grep",
    "sed",
    "cut",
    "tr",
    "cp",
    "mkdir",
    "basename",
    "dirname",
    "printf",
    "env",
    "test",
    "[",
)
PATH_WORDS = re.compile(
    r"(?<!\$ROOT)(?<!\$\{ROOT\})(/boot|/etc/|/proc/|/piusb\.bin|/mnt/usb_share)"
)


def _code_lines() -> list[tuple[int, str]]:
    """The lines that do something: no comments, nor the text of --help."""
    lines = []
    in_usage = False
    for number, line in enumerate(SCRIPT.read_text().splitlines(), 1):
        if in_usage:
            in_usage = line != "USAGE"
        elif "<<'USAGE'" in line:
            in_usage = True
        elif not line.lstrip().startswith("#"):
            lines.append((number, line))
    return lines


class SetupScriptTextTest(TestCase):
    # These read the text of the script and run nothing of it.

    def test_every_path_of_the_system_it_uses_goes_through_the_test_root(self) -> None:
        # Else a test, as root, would read or change the real /boot or
        # /etc/fstab.
        loose = [
            (number, line.strip())
            for number, line in _code_lines()
            if PATH_WORDS.search(line)
            and not any(allowed in line for allowed, _ in REAL_PATH_ALLOWED)
        ]
        expect(loose).to_equal([])

    def test_every_real_path_it_is_allowed_is_still_in_the_script(self) -> None:
        # Else the list of what is allowed would only grow, and let
        # through the line that comes to look like one of them.
        code = "\n".join(line for _, line in _code_lines())
        gone = [allowed for allowed, _ in REAL_PATH_ALLOWED if allowed not in code]
        expect(gone).to_equal([])

    def test_it_takes_the_root_of_the_system_from_the_environment(self) -> None:
        expect('ROOT="${MARINER3D_ROOT:-}"' in SCRIPT.read_text()).to_equal(True)

    def test_it_runs_no_string_as_a_command(self) -> None:
        # A name with a quote in it would be run as a command.
        for number, line in _code_lines():
            expect((number, re.search(r"\beval\b", line))).to_equal((number, None))

    def test_it_does_nothing_when_it_is_read_by_another_script(self) -> None:
        expect('[ "${BASH_SOURCE[0]}" = "$0" ]' in SCRIPT.read_text()).to_equal(True)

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
FSTAB_LINE = "/piusb.bin /mnt/usb_share vfat users,gid=993,umask=002 0 2\n"
RASPBERRY = {
    "proc/device-tree/model": PI_ZERO,
    "boot/firmware/config.txt": CONFIG,
    "boot/firmware/cmdline.txt": CMDLINE,
}
ARMBIAN_SYSTEM = {
    "etc/armbian-release": ARMBIAN,
    "boot/armbianEnv.txt": ARMBIAN_ENV,
    "etc/fstab": FSTAB,
}


class _World:
    """A folder standing for the system, and the commands the script finds."""

    def __init__(
        self,
        files: dict[str, str],
        stubs: dict[str, int | str] | None = None,
        user: int = 0,
    ) -> None:
        # One folder for everything, made for this test alone: tests are run
        # side by side, and nothing here has a name that another could take.
        self.base = pathlib.Path(tempfile.mkdtemp(prefix="mariner-setup-test-"))
        self.root = self.base / "root"
        self.bin = self.base / "bin"
        self.calls_log = self.base / "calls.log"
        self.root.mkdir()
        self.bin.mkdir()
        self.calls_log.touch()
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())
        answers = {
            "is-enabled": 0,
            "is-active": 0,
            "list-unit-files": 0,
            "disable": 0,
            "stop": 0,
            "enable": 0,
            "start": 0,
            "getent": 0,
        }
        answers.update(stubs or {})
        for name in SHELL_TOOLS:
            (self.bin / name).symlink_to(_tool(name))
        self._stub("id", f'[ "$1" = -u ] && echo {user}\nexit 0')
        self._stub("mkdosfs", "exit 0")
        self._stub(
            "dd",
            'for a in "$@"; do case "$a" in of=*) : > "${a#of=}";; esac; done\nexit 0',
        )
        self._stub(
            "systemctl",
            'case "$1" in\n'
            + "".join(
                f"  {name}) exit {answers[name]};;\n"
                for name in (
                    "is-enabled",
                    "is-active",
                    "list-unit-files",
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
            f'[ {answers["getent"]} -ne 0 ] && exit {answers["getent"]}\n'
            'echo "mariner:x:993:"\nexit 0',
        )

    def _stub(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text(
            "#!/bin/sh\n"
            f'echo "{name} $*" >> {shlex.quote(str(self.calls_log))}\n'
            f"{body}\n"
        )
        path.chmod(0o755)

    def run(self, *arguments: str) -> tuple[int, str, str]:
        root = str(self.root)
        # The two guards that stand between the script and the real system.
        expect(root != "").to_equal(True)
        expect(root.startswith(tempfile.gettempdir())).to_equal(True)
        done = subprocess.run(
            [_tool("bash"), str(SCRIPT), *arguments],
            env={"PATH": str(self.bin), "MARINER3D_ROOT": root, "LC_ALL": "C"},
            cwd=root,
            capture_output=True,
            text=True,
            timeout=20,
        )
        return done.returncode, done.stdout, done.stderr

    def calls(self) -> list[str]:
        return self.calls_log.read_text().splitlines()

    def forget_calls(self) -> None:
        self.calls_log.write_text("")

    def read(self, name: str) -> str:
        return (self.root / name).read_text()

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
    def _run(
        self,
        *arguments: str,
        files: dict[str, str] | None = None,
        stubs: dict[str, int | str] | None = None,
        user: int = 0,
    ) -> tuple[int, str, str]:
        self.world = _World(RASPBERRY if files is None else files, stubs, user)
        self.addCleanup(shutil.rmtree, self.world.base, True)
        return self.world.run(*arguments)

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
        # after rootwait. (The space left in front is what the script does.)
        expect(world.read("boot/firmware/cmdline.txt")).to_equal(
            " console=tty1 root=PARTUUID=abcd-02 rootfstype=ext4"
            " fsck.repair=yes rootwait modules-load=dwc2 quiet\n"
        )
        # The owner can put back what was there.
        expect(world.read("boot/firmware/config.txt.mariner.bak")).to_equal(CONFIG)
        expect(world.read("boot/firmware/cmdline.txt.mariner.bak")).to_equal(CMDLINE)
        expect((world.root / "mnt" / "usb_share").is_dir()).to_equal(True)
        expect(world.exists("piusb.bin")).to_equal(True)
        expect(stdout.splitlines()[-1]).to_equal(
            "[mariner-setup] done. reboot to apply boot-time changes."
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
                "systemctl disable serial-getty@ttyS0.service",
                "systemctl stop serial-getty@ttyS0.service",
                "dd if=/dev/zero of=<root>/piusb.bin bs=1M count=2048 status=progress",
                "mkdosfs <root>/piusb.bin -F 32 -I",
                "systemctl enable mariner-usb-gadget.service",
                "systemctl start mariner-usb-gadget.service",
            ]
        )

    def test_a_second_run_changes_nothing(self) -> None:
        # Said to be safe to run again: it is what the owner does when not
        # sure the first one finished.
        self._run()
        world = self.world
        first = world.snapshot()
        world.forget_calls()
        status, stdout, _ = world.run()
        expect(status).to_equal(0)
        expect(world.snapshot()).to_equal(first)
        # The backups are still the files as they were first.
        expect(world.read("boot/firmware/config.txt.mariner.bak")).to_equal(CONFIG)
        expect(world.read("boot/firmware/cmdline.txt.mariner.bak")).to_equal(CMDLINE)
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
        expect(self.world.exists("boot/config.txt.mariner.bak")).to_equal(True)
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


class DryRunTest(_ScriptTest):
    def test_it_changes_nothing_when_asked_to_only_say(self) -> None:
        world = _World(RASPBERRY)
        self.addCleanup(shutil.rmtree, world.base, True)
        before = world.snapshot()
        status, stdout, _ = world.run("--dry-run")
        expect(status).to_equal(0)
        expect(world.snapshot()).to_equal(before)
        expect(world.exists("boot/firmware/config.txt.mariner.bak")).to_equal(False)
        changing = (
            "dd",
            "mkdosfs",
            "systemctl disable",
            "systemctl stop",
            "systemctl enable",
            "systemctl start",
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
        expect(self.world.exists("etc/fstab.mariner.bak")).to_equal(False)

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
            "Usage:\n  sudo mariner3d-setup-pi [--size MB] [--dry-run] [--force]"
            in stdout
        ).to_equal(True)
        expect(self.world.calls()).to_equal([])

    def test_an_option_it_does_not_know_is_refused(self) -> None:
        status, stdout, stderr = self._run("--frobnicate")
        expect(status).to_equal(1)
        expect(stderr.startswith("unknown option: --frobnicate\n")).to_equal(True)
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
        expect(world.read("boot/armbianEnv.txt.mariner.bak")).to_equal(ARMBIAN_ENV)
        expect(world.read("etc/fstab.mariner.bak")).to_equal(FSTAB)

    def test_a_second_run_changes_nothing(self) -> None:
        self._armbian()
        world = self.world
        first = world.snapshot()
        status, stdout, _ = world.run()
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
        expect("mariner group not found" in stdout).to_equal(True)
        expect(self.world.read("etc/fstab")).to_equal(FSTAB)
        expect(self.world.exists("etc/fstab.mariner.bak")).to_equal(False)


class SourcedScriptTest(_ScriptTest):
    def test_reading_it_from_another_script_does_nothing(self) -> None:
        # So that a later test, or script, can use one of its functions.
        world = _World(RASPBERRY)
        self.addCleanup(shutil.rmtree, world.base, True)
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
                "MARINER3D_ROOT": str(world.root),
                "LC_ALL": "C",
            },
            cwd=str(world.root),
            capture_output=True,
            text=True,
            timeout=20,
        )
        expect((done.stdout, done.stderr, done.returncode)).to_equal(
            ("sourced\n", "", 0)
        )
        expect(world.calls()).to_equal([])
        expect(world.snapshot()).to_equal(before)


def _tool(name: str) -> str:
    found = shutil.which(name)
    expect((name, found is not None)).to_equal((name, True))
    return str(found)
