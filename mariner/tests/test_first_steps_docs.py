"""The first three pages of the guide hold to the repository.

``requirements.rst``, ``hardware-setup.rst`` and ``flash-the-card.rst`` speak
of a board, a card and an operating system. What they say that the repository
can bear out is held to it here: the boards are the ones the set-up script
accepts, the size of the drive is the script's, the Debian release and the
architectures are those the packages are built for, the serial port and its
speed are the settings' defaults, and every command in them exists. The
script and the workflows are read as text, never run.
"""

import pathlib
import re
from typing import List, Set, Tuple
from unittest import TestCase

from pyexpect import expect

from mariner.tests.test_certificate_docs import _flat, _section
from mariner.tests.test_command_reference import script_options

ROOT: pathlib.Path = pathlib.Path(__file__).parent.parent.parent
DOCS: pathlib.Path = ROOT / "docs"
SCRIPT: str = (ROOT / "dist" / "scripts" / "mariner3d-setup-pi").read_text()
CONFIG_PY: str = (ROOT / "mariner" / "config.py").read_text()
CONFIG_TOML: str = (ROOT / "config.toml").read_text()
RELEASE: str = (ROOT / ".github" / "workflows" / "release.yaml").read_text()
ON_DEMAND: str = (
    ROOT / ".github" / "workflows" / "build-deb-on-demand.yaml"
).read_text()
CONTROL: str = (ROOT / "dist" / "debian" / "control").read_text()

REQUIREMENTS = "requirements.rst"
HARDWARE = "hardware-setup.rst"
FLASH = "flash-the-card.rst"
PAGES: Tuple[str, str, str] = (REQUIREMENTS, HARDWARE, FLASH)
CHAIN: Tuple[Tuple[str, str], Tuple[str, str], Tuple[str, str]] = (
    (REQUIREMENTS, "hardware-setup"),
    (HARDWARE, "flash-the-card"),
    (FLASH, "install"),
)

# As in test_command_reference.py: at the start of a word.
BANNED = (
    "vulnerab",
    "exploit",
    "flaw",
    "weakness",
    "was fixed",
    "fixed in",
)
BANNED_PHRASES = (
    "basic linux knowledge",
    "rough instructions",
    "github.com/mariner3d/mariner/issues",
)
DEBIAN_NAMES = {"buster", "bullseye", "bookworm", "trixie", "forky"}
ARCHITECTURES = {"amd64", "arm64", "armhf", "i386", "armel", "x86_64", "aarch64"}
# The programs the three pages may have a reader type.
PROGRAMS = {"mariner3d-setup-pi", "ssh"}


def text_of(page: str) -> str:
    return (DOCS / page).read_text()


def literals(text: str) -> List[str]:
    return re.findall(r"``([^`]+)``", text)


def code_commands(text: str) -> List[str]:
    """The lines of the code blocks that start with a prompt, prompt off."""
    found = []
    for block in re.findall(
        r"^\.\. code-block:: \S+\n\n((?:   .*\n|\n)+)", text, re.MULTILINE
    ):
        for line in block.splitlines():
            if line.strip().startswith("$ "):
                found.append(line.strip()[2:])
    return found


def commands_of(page: str) -> List[str]:
    """Every command a reader types: code blocks and ``inline`` ones."""
    text = text_of(page)
    inline = [
        one
        for one in literals(text)
        if one.split()[0] in PROGRAMS
        or (
            one.split()[0] == "sudo"
            and len(one.split()) > 1
            and one.split()[1] in PROGRAMS
        )
    ]
    return code_commands(text) + inline


def program_of(command: str) -> str:
    words = command.split()
    if words[0] == "sudo":
        words = words[1:]
    return words[0]


def script_platforms() -> Set[str]:
    """The names the script gives the boards it accepts."""
    return set(re.findall(r'log "platform: ([A-Za-z ]+?)(?: \(|")', SCRIPT))


def script_size() -> str:
    match = re.search(r"^SIZE_MB=(\d+)$", SCRIPT, re.MULTILINE)
    assert match is not None
    return match.group(1)


def built_codenames() -> Set[str]:
    return set(re.findall(r"codename: (\w+)", RELEASE)) | set(
        re.findall(r"codename: \[([\w, ]+)\]", RELEASE)[0].replace(" ", "").split(",")
    )


def built_architectures() -> Set[str]:
    found = set(re.findall(r"^\s+arch: (\w+)$", RELEASE, re.MULTILINE))
    found |= set(re.findall(r"mariner3d_\*_(\w+)\.deb", RELEASE))
    return found


def first_paragraph_after_title(page: str) -> str:
    # a label that other pages refer to may come before the title
    text = re.sub(r"\A(?:\.\. _[\w-]+:\n\n)+", "", text_of(page))
    blocks = text.split("\n\n")
    # the title and its underline are the first block
    return _flat(blocks[1])


class FirstStepsDocumentationTest(TestCase):
    def test_the_three_pages_exist(self) -> None:
        for page in PAGES:
            expect((page, (DOCS / page).is_file())).to_equal((page, True))

    # -- the board -----------------------------------------------------------

    def test_the_script_names_the_boards_it_reads(self) -> None:
        # a guard against a reading that finds nothing and so agrees with an
        # empty page
        expect(script_platforms()).to_equal({"Armbian", "Raspberry Pi"})
        expect('*"Raspberry Pi"*)' in SCRIPT).to_equal(True)
        expect("/etc/armbian-release" in SCRIPT).to_equal(True)
        expect("--force      Skip platform detection" in SCRIPT).to_equal(True)

    def test_the_boards_of_the_page_are_those_the_script_accepts(self) -> None:
        section = _section(REQUIREMENTS, "The board")
        named = set(re.findall(r"\*\*([^*]+)\*\*", section))
        expect(named).to_equal(script_platforms())

    def test_the_page_says_what_happens_on_another_system(self) -> None:
        section = _flat(_section(REQUIREMENTS, "The board"))
        expect("``--force``" in section).to_equal(True)
        expect("--force" in script_options()).to_equal(True)

    def test_the_page_says_the_board_needs_usb_otg(self) -> None:
        section = _flat(_section(REQUIREMENTS, "The board"))
        expect("USB OTG" in section).to_equal(True)
        expect("requires OTG-capable hardware" in SCRIPT).to_equal(True)

    # -- the card ------------------------------------------------------------

    def test_the_size_of_the_drive_is_the_scripts(self) -> None:
        size = script_size()
        expect("(default: %s)" % size in SCRIPT).to_equal(True)
        section = _flat(_section(REQUIREMENTS, "The microSD card"))
        expect("%s MB" % size in section).to_equal(True)
        for page in PAGES:
            for quoted in re.findall(r"(\d+) MB", text_of(page)):
                expect((page, quoted)).to_equal((page, size))

    def test_the_drive_is_a_container_file_of_that_name(self) -> None:
        for name in ("/piusb.bin", "/mnt/usb_share"):
            expect((name, name in SCRIPT)).to_equal((name, True))
        expect("``/piusb.bin``" in text_of(REQUIREMENTS)).to_equal(True)
        expect("``--size``" in text_of(REQUIREMENTS)).to_equal(True)

    # -- the system ----------------------------------------------------------

    def test_the_debian_releases_named_are_built(self) -> None:
        built = built_codenames()
        expect(built).to_equal({"bookworm", "trixie"})
        named = {
            one
            for page in PAGES
            for one in re.findall(r"[a-z]+", text_of(page).lower())
            if one in DEBIAN_NAMES
        }
        expect(("named but not built", sorted(named - built))).to_equal(
            ("named but not built", [])
        )
        expect("trixie" in named).to_equal(True)

    def test_the_release_the_guide_follows_is_the_default_build(self) -> None:
        expect("default: trixie" in ON_DEMAND).to_equal(True)
        # the parts the script keeps for Debian 13
        expect("Debian 13 or Raspberry Pi OS based" in SCRIPT).to_equal(True)
        text = _flat(text_of(FLASH))
        expect("Debian 13" in text).to_equal(True)
        expect("``trixie``" in text).to_equal(True)

    def test_the_architectures_named_are_built(self) -> None:
        built = built_architectures()
        expect(built >= {"amd64", "arm64", "armhf"}).to_equal(True)
        expect("Architecture: any" in CONTROL).to_equal(True)
        named = {
            one
            for page in PAGES
            for one in literals(text_of(page))
            if one in ARCHITECTURES
        }
        expect(("named but not built", sorted(named - built))).to_equal(
            ("named but not built", [])
        )
        expect("arm64" in named).to_equal(True)

    # -- the serial port -----------------------------------------------------

    def test_the_serial_port_and_its_speed_are_the_settings_defaults(self) -> None:
        port = re.search(r'default_port = "([^"]+)"', CONFIG_PY)
        speed = re.search(r"default_baudrate = (\d+)", CONFIG_PY)
        assert port is not None and speed is not None
        expect('serial_port = "%s"' % port.group(1) in CONFIG_TOML).to_equal(True)
        expect("baudrate = %s" % speed.group(1) in CONFIG_TOML).to_equal(True)
        text = _flat(text_of(HARDWARE))
        expect("``%s``" % port.group(1) in text).to_equal(True)
        expect("``%s``" % speed.group(1) in text).to_equal(True)

    def test_every_path_quoted_is_one_of_the_programs(self) -> None:
        known = SCRIPT + CONFIG_TOML + CONFIG_PY
        for page in PAGES:
            for one in literals(text_of(page)):
                if one.startswith("/"):
                    expect((page, one, one in known)).to_equal((page, one, True))

    # -- the commands --------------------------------------------------------

    def test_the_commands_are_found(self) -> None:
        # a guard against a reading that finds nothing
        found = {program_of(one) for page in PAGES for one in commands_of(page)}
        expect("ssh" in found).to_equal(True)
        expect(len(code_commands(text_of(FLASH))) >= 1).to_equal(True)

    def test_only_the_two_programs_are_used(self) -> None:
        used = {program_of(one) for page in PAGES for one in commands_of(page)}
        expect(("programs used", sorted(used - PROGRAMS))).to_equal(
            ("programs used", [])
        )

    def test_every_option_of_the_script_exists(self) -> None:
        options = script_options()
        for page in PAGES:
            for one in commands_of(page):
                if program_of(one) == "mariner3d-setup-pi":
                    for option in re.findall(r"(?<![\w-])--[a-z][\w-]*", one):
                        expect((page, option, option in options)).to_equal(
                            (page, option, True)
                        )

    def test_every_option_in_prose_exists(self) -> None:
        options = script_options()
        for page in PAGES:
            for one in literals(text_of(page)):
                if re.fullmatch(r"--[a-z][\w-]*", one):
                    expect((page, one, one in options)).to_equal((page, one, True))

    # -- the reading order ---------------------------------------------------

    def test_each_page_opens_with_what_the_reader_will_have_done(self) -> None:
        for page in PAGES:
            expect((page, first_paragraph_after_title(page)[:10])).to_equal(
                (page, "By the end")
            )

    def test_each_page_ends_with_a_next_line_to_the_following_one(self) -> None:
        for page, following in CHAIN:
            last = _flat(text_of(page).rstrip().split("\n\n")[-1])
            expect((page, last.startswith("Next: :doc:`"))).to_equal((page, True))
            expect((page, ":doc:`%s`" % following in last)).to_equal((page, True))

    def test_the_toctree_follows_the_reading_order(self) -> None:
        tree = text_of("index.rst").split(".. toctree::", 1)[1]
        entries = [
            line.strip()
            for line in tree.splitlines()
            if line.startswith("   ") and line.strip() and not line.strip()[0] == ":"
        ]
        start = entries.index("requirements")
        end = start + 4
        expect(entries[start:end]).to_equal(
            ["requirements", "hardware-setup", "flash-the-card", "install"]
        )

    def test_the_requirements_link_the_list_of_printers(self) -> None:
        expect("<supported-printers>`" in text_of(REQUIREMENTS)).to_equal(True)
        expect((DOCS / "supported-printers.rst").is_file()).to_equal(True)

    # -- the words -----------------------------------------------------------

    def test_the_wording(self) -> None:
        for page in PAGES:
            text = text_of(page).lower()
            for word in BANNED:
                expect((page, word, re.search(r"\b" + word, text))).to_equal(
                    (page, word, None)
                )
            expect((page, "bug", re.search(r"\bbug\b", text))).to_equal(
                (page, "bug", None)
            )
            for phrase in BANNED_PHRASES:
                expect((page, phrase, phrase in text)).to_equal((page, phrase, False))
