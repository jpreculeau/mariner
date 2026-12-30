"""The page about upgrading and uninstalling holds to the package.

``upgrading-and-uninstalling.rst`` says what an upgrade keeps, what ``apt
remove`` and ``apt purge`` take away and leave, how to undo the firewall and
the certificate first, and what to take away by hand. What it says that the
repository can bear out is held to it here: the paths the postrm removes are
the paths the page says a purge removes, and no other; the paths it says stay
are not in the postrm; the options of the set-up script are real; the
commands, units, ports and backup names exist; and a warning comes before
every command that erases. The package is read as text, never run.
"""

import re
import shlex
from typing import List, Set, Tuple
from unittest import TestCase

from pyexpect import expect

from mariner.tests.test_certificate_docs import _flat, _section, _usage
from mariner.tests.test_first_steps_docs import (
    CONFIG_TOML,
    CONTROL,
    DOCS,
    ROOT,
    code_commands,
    literals,
    text_of,
)
from mariner.tests.test_install_docs import UNITS

PAGE = "upgrading-and-uninstalling.rst"
KEEP = "Keeping what matters"
PURGED = "What a purge removes"
STAYS = "What stays after a purge"
UNDO = "Undoing the firewall and the certificate first"
POSTRM_TEXT: str = (ROOT / "dist" / "debian" / "meepearl.postrm").read_text()
# What the postrm does, without its comments (they name /var/lib/meepearl to
# say that it is left alone).
POSTRM: str = "\n".join(
    line for line in POSTRM_TEXT.splitlines() if not line.strip().startswith("#")
)
SERVICE: str = (ROOT / "dist" / "debian" / "meepearl.service").read_text()
DOCKERFILE: str = (ROOT / "Dockerfile").read_text()
SCRIPT: str = (ROOT / "dist" / "scripts" / "meepearl-setup-pi").read_text()
# The one file of /etc that a purge takes and the postrm does not name: the
# package installs config.toml under etc/ (meepearl.install), so it is a
# configuration file, which dpkg itself removes on a purge.
DPKG_REMOVES = {"/etc/meepearl/config.toml"}
# The commands that erase, whatever follows them.
ERASING: re.Pattern[str] = re.compile(
    r"^\$ (?:sudo )?"
    r"(?:rm|rmdir|apt purge|docker volume rm|tar -x\w*|cp [^ ]+\.meepearl\.bak)\b"
)


def postrm_removed() -> Set[str]:
    """Every path an ``rm`` of the postrm names (written out, all of them)."""
    found: Set[str] = set()
    for line in POSTRM.splitlines():
        match = re.match(r"\s*(?:then\s+)?rm\s+((?:-\w+\s+)*)(.*)$", line)
        if match:
            found.update(shlex.split(match.group(2)))
    return found


def paths_in(section: str) -> Set[str]:
    return {one for one in literals(section) if one.startswith("/")}


def lines_of_page() -> List[str]:
    return text_of(PAGE).splitlines()


def erasing_blocks() -> List[Tuple[int, str]]:
    """For each command that erases: the line of its code block, and it."""
    lines = lines_of_page()
    found = []
    block = -1
    for number, line in enumerate(lines):
        if line.startswith(".. code-block::"):
            block = number
        if ERASING.match(line.strip()):
            found.append((block, line.strip()))
    return found


def first_erasing_line() -> int:
    lines = lines_of_page()
    return next(n for n, line in enumerate(lines) if ERASING.match(line.strip()))


class UpgradeDocumentationTest(TestCase):
    def test_the_page_exists_and_the_toctree_places_it(self) -> None:
        expect((DOCS / PAGE).is_file()).to_equal(True)
        index = text_of("index.rst")
        names = re.findall(r"^   ([a-z-]+)$", index, re.MULTILINE)
        expect(
            names.index("first-visit-and-first-print")
            < names.index("password-and-settings")
            < names.index("upgrading-and-uninstalling")
        ).to_equal(True)
        expect(names.index("glossary") + 1).to_equal(names.index("contributing"))

    def test_a_purge_removes_the_paths_of_the_postrm_and_no_other(self) -> None:
        listed = paths_in(_section(PAGE, PURGED))
        expect(len(postrm_removed())).to_equal(6)
        expect(sorted(listed)).to_equal(sorted(postrm_removed() | DPKG_REMOVES))

    def test_what_stays_is_not_in_the_postrm(self) -> None:
        stays = paths_in(_section(PAGE, STAYS))
        for path in (
            "/var/lib/meepearl",
            "/var/cache/meepearl",
            "/piusb.bin",
            "/mnt/usb_share",
        ):
            expect((path, path in stays)).to_equal((path, True))
        for path in stays:
            named = re.search(r"(?<![\w/.-])" + re.escape(path) + r"(?![\w.-])", POSTRM)
            expect((path, named is None)).to_equal((path, True))
        expect(stays & (postrm_removed() | DPKG_REMOVES)).to_equal(set())

    def test_the_state_folders_are_those_of_the_service(self) -> None:
        expect("StateDirectory=meepearl\n" in SERVICE).to_equal(True)
        expect("CacheDirectory=meepearl\n" in SERVICE).to_equal(True)
        expect('files_directory = "/mnt/usb_share"' in CONFIG_TOML).to_equal(True)

    def test_the_package_is_named_as_the_control_file_names_it(self) -> None:
        expect("Package: meepearl\n" in CONTROL).to_equal(True)
        text = text_of(PAGE)
        for command in ("remove", "purge"):
            expect(f"$ sudo apt {command} meepearl\n" in text).to_equal(True)
        # One section is about the package of Mariner, that Meepearl's replaces.
        text = text.replace(_section(PAGE, "Coming from Mariner"), "")
        for found in re.findall(r"sudo apt (?:remove|purge) (\S+)", text):
            expect(found).to_equal("meepearl")

    def test_every_option_and_form_of_the_script_exists(self) -> None:
        usage = _usage()
        forms = {
            " ".join(re.sub(r"\[[^\]]*\]", "", line).split())
            for line in usage.splitlines()
            if line.strip().startswith("sudo meepearl-setup-pi")
        }
        commands = [
            one
            for one in code_commands(text_of(PAGE)) + literals(text_of(PAGE))
            if one.startswith("sudo meepearl-setup-pi")
        ]
        expect(len(commands) >= 2).to_equal(True)
        for command in commands:
            words = " ".join(command.split())
            expect((words, words in forms)).to_equal((words, True))
        undo = " ".join(_flat(_section(PAGE, UNDO)).split())
        for part in ("firewall", "certificate"):
            expect(
                (part, f"sudo meepearl-setup-pi --only {part} --undo" in undo)
            ).to_equal((part, True))

    def test_the_units_it_names_are_units_of_the_package(self) -> None:
        text = text_of(PAGE)
        named = set(re.findall(r"\b((?:meepearl[\w-]*)\.(?:service|timer))\b", text))
        expect(len(named) >= 3).to_equal(True)
        for unit in named:
            expect((unit, unit in UNITS)).to_equal((unit, True))

    def test_the_ports_and_the_docker_names_are_the_real_ones(self) -> None:
        text = text_of(PAGE)
        expect("EXPOSE 5000 5443" in DOCKERFILE).to_equal(True)
        for port in set(re.findall(r"\b(5\d{3})\b", text)):
            expect((port, port in ("5000", "5443"))).to_equal((port, True))
        install = text_of("install.rst")
        for name in (
            "--name meepearl",
            "meepearl-state",
            "ghcr.io/jpreculeau/meepearl",
        ):
            expect((name, name in install)).to_equal((name, True))
        for name in ("meepearl-state", "ghcr.io/jpreculeau/meepearl"):
            expect((name, name in text)).to_equal((name, True))

    def test_the_backups_it_restores_are_those_the_script_makes(self) -> None:
        text = text_of(PAGE)
        copies = set(re.findall(r"([\w/.-]+)\.meepearl\.bak", text))
        names = {one.rsplit("/", 1)[-1] for one in copies}
        expect(names).to_equal({"config.txt", "cmdline.txt", "armbianEnv.txt", "fstab"})
        expect('backup_once "$ROOT/etc/fstab"' in SCRIPT).to_equal(True)
        expect('backup_once "$cmdline"' in SCRIPT).to_equal(True)
        expect("armbianEnv.txt" in SCRIPT and "ensure_line_in_file" in SCRIPT).to_equal(
            True
        )

    def test_a_warning_stands_before_each_command_that_erases(self) -> None:
        lines = lines_of_page()
        blocks = erasing_blocks()
        expect(len(blocks) >= 5).to_equal(True)
        for block, command in blocks:
            earlier = [
                n for n, line in enumerate(lines[:block]) if ".. warning::" in line
            ]
            expect((command, bool(earlier))).to_equal((command, True))
            warning = earlier[-1]
            between = [
                n
                for n in range(warning + 1, block)
                if lines[n].startswith(".. code-block::")
            ]
            expect((command, between)).to_equal((command, []))
            expect((command, block - warning <= 12)).to_equal((command, True))

    def test_what_to_keep_comes_before_anything_erases(self) -> None:
        lines = lines_of_page()
        keep = lines.index(KEEP)
        undo = lines.index(UNDO)
        remove = next(
            n
            for n, line in enumerate(lines)
            if line.strip() == "$ sudo apt remove meepearl"
        )
        expect(keep < first_erasing_line()).to_equal(True)
        expect(keep < undo < remove).to_equal(True)
        for part in ("firewall", "certificate"):
            at = next(
                n
                for n, line in enumerate(lines)
                if f"--only {part} --undo" in line and "$ " in line
            )
            expect((part, undo < at < remove)).to_equal((part, True))

    def test_the_mount_is_taken_away_before_the_drive_file(self) -> None:
        # With the line of fstab there and the file gone, the board does not
        # start normally.
        drive = _section(PAGE, "The drive")
        steps = (
            "$ grep piusb /etc/fstab",
            "``sudo nano /etc/fstab``",
            "``sudo umount /mnt/usb_share``",
            "$ sudo rm /piusb.bin",
            "$ sudo rmdir /mnt/usb_share",
        )
        for step in steps:
            expect((step, drive.count(step))).to_equal((step, 1))
        places = [drive.index(step) for step in steps]
        expect(places).to_equal(sorted(places))
