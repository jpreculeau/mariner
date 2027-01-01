"""The pages that install Meepearl and make the first visit hold to the repository.

``install.rst``, ``setup-script.rst`` and ``first-visit-and-first-print.rst``
end the guide that ``requirements.rst``, ``hardware-setup.rst`` and
``flash-the-card.rst`` begin (held to the repository by
``test_first_steps_docs.py``). What they say that the repository can bear out is
held to it here: the file names, the artifacts of the workflows, the options and
the parts of the set-up script, the ports, the size of the drive, the length of
the password, the lines the script and the package print, the steps done by hand
as the script does them, and every label of the page that is quoted. The script,
the package and the workflows are read as text, never run.
"""

import pathlib
import re
from typing import Iterator, List, Set, Tuple
from unittest import TestCase

from pyexpect import expect

from mariner.server.links import printed_extensions
from mariner.tests.test_certificate_docs import _flat, _section
from mariner.tests.test_command_reference import (
    BANNED,
    CLI,
    SCRIPT,
    dispatched,
    script_options,
    script_parts,
)
from mariner.tests.test_first_steps_docs import (
    ARCHITECTURES,
    BANNED_PHRASES,
    CONFIG_PY,
    CONFIG_TOML,
    DEBIAN_NAMES,
    DOCS,
    ON_DEMAND,
    RELEASE,
    ROOT,
    built_architectures,
    built_codenames,
    literals,
    program_of,
    script_size,
    text_of,
)

INSTALL = "install.rst"
SETUP = "setup-script.rst"
FIRST = "first-visit-and-first-print.rst"
PAGES: Tuple[str, str, str] = (INSTALL, SETUP, FIRST)
# The whole guide, in reading order; the last is the page that follows it.
GUIDE = (
    "requirements",
    "hardware-setup",
    "flash-the-card",
    "install",
    "setup-script",
    "first-visit-and-first-print",
    "how-to",
    "screens",
    "password-and-settings",
)

BUILD_DEB: str = (ROOT / ".github" / "workflows" / "build-deb.yaml").read_text()
BUILD_SCRIPT: str = (ROOT / "dist" / "build-deb.sh").read_text()
POSTINST: str = (ROOT / "dist" / "debian" / "meepearl.postinst").read_text()
RULES: str = (ROOT / "dist" / "debian" / "rules").read_text()
DASHBOARD: str = (ROOT / "frontend" / "src" / "pages" / "Index.tsx").read_text()
DOCKERFILE: str = (ROOT / "Dockerfile").read_text()
SPEC: str = (ROOT / "dist" / "rpm" / "meepearl.spec").read_text()
PASSWORDS: str = (ROOT / "mariner" / "passwords.py").read_text()
LABELS: str = (ROOT / "frontend" / "src" / "lib" / "i18n" / "en.ts").read_text()
LABELS_FR: str = (ROOT / "frontend" / "src" / "lib" / "i18n" / "fr.ts").read_text()
FIRST_FR = "fr/first-visit-and-first-print.rst"
# The units of the package: dh_installsystemd drops the package's name from
# the front of the file's name (meepearl.meepearl-acme-renew.timer), and
# keeps the unit of the service itself as meepearl.service.
UNITS: Set[str] = {
    (
        "meepearl.service"
        if path.name == "meepearl.service"
        else path.name.removeprefix("meepearl.")
    )
    for pattern in ("*.service", "*.timer")
    for path in (ROOT / "dist" / "debian").glob(pattern)
}
# What the output of the script and of the package is read in.
PRINTED: str = re.sub(r'"\s*\\\n\s*"', " ", SCRIPT) + POSTINST + CLI
# The pages that were folded into these three (their names are not written
# whole here: no page may name them, and this file is one of the pages).
GONE: Tuple[str, str] = ("software" + "-setup", "wrapping" + "-up")

# What the manual steps of the old page said, step by step. Each must still be
# on the page of the script, and each is checked against the script's own text
# below.
BY_HAND = (
    "sudo dd bs=1M if=/dev/zero of=/piusb.bin count=2048",
    "sudo mkdosfs /piusb.bin -F 32 -I",
    "sudo mkdir -p /mnt/usb_share",
    "getent group meepearl | cut -d: -f3",
    "sudo systemctl enable --now meepearl-usb-gadget.service",
    "sudo systemctl stop serial-getty@ttyS0",
    "sudo systemctl disable serial-getty@ttyS0",
    "dtoverlay=dwc2",
    "dtoverlay=dwc2,dr_mode=peripheral",
    "modules-load=dwc2",
    "overlays=dwc2",
    "extraargs=modules-load=dwc2",
    "/piusb.bin /mnt/usb_share vfat users,gid=<gid>,umask=002,utf8 0 2",
    "enable_uart=1",
    "console=serial0,115200",
)
# Files of the system the repository does not hold: nothing here can be
# checked against it, so each is named once, here.
SYSTEM_PATHS = {
    "/etc/os-release",
    "/dev/ttyUSB0",
    "/etc/fstab",
    "/etc/rc.local",
}


def console_lines(page: str) -> Iterator[Tuple[str, bool]]:
    """Each line of the console blocks, nested ones too: (text, whether the
    reader types it)."""
    lines = text_of(page).splitlines()
    at = 0
    while at < len(lines):
        opening = re.match(
            r"^(\s*)\.\. code-block:: (?:console|shell-session)$", lines[at]
        )
        at += 1
        if not opening:
            continue
        indent = len(opening.group(1))
        continuing = False
        while at < len(lines):
            line = lines[at]
            if line.strip() and len(line) - len(line.lstrip()) <= indent:
                break
            at += 1
            line = line.strip()
            if not line:
                continue
            if line.startswith("$ ") or continuing:
                yield line.removeprefix("$ "), True
                continuing = line.endswith("\\")
            else:
                yield line, False


def commands_in(page: str) -> List[str]:
    """What the reader types: the console blocks, and the literals that start
    with a program of this repository, or with ``sudo`` and one of them."""
    own = {"meepearl", "meepearl-setup-pi"}
    inline = []
    for one in literals(text_of(page)):
        words = one.split()
        if words and words[0] == "sudo":
            words = words[1:]
        if len(words) > 1 and words[0] in own:
            inline.append(one)
    return [line for line, typed in console_lines(page) if typed] + inline


def by_hand() -> str:
    """The section of the script's page that gives its steps to type."""
    return text_of(SETUP).split("Doing the same by hand\n", 1)[1]


def script_commands(*functions: str) -> List[str]:
    """What the script runs (through ``run``) in these functions, as the reader
    would type it."""
    found = []
    for name in functions:
        body = SCRIPT.split(name + "() {", 1)[1].split("\n}\n", 1)[0]
        for line in re.findall(r"\brun (.+?)(?:; then)?$", body, re.MULTILINE):
            found.append("sudo " + line.replace('"$ROOT/', "/").replace('"', ""))
    return found


def labels(catalogue: str = LABELS) -> Set[str]:
    """Every text of the page in the catalogue (en.ts): ``"key": "text"``."""
    return set(
        text.replace("\\u00a0", "\u00a0")
        for text in re.findall(
            r'^\s+"[\w.]+":\s*"((?:[^"\\]|\\.)*)",?$', catalogue, re.MULTILINE
        )
    )


def is_a_command(one: str) -> bool:
    return " " in one and not one.startswith(("/", "<", "-", "["))


class InstallDocumentationTest(TestCase):
    # -- the pages and their order -------------------------------------------

    def test_the_pages_exist_and_the_two_they_replace_do_not(self) -> None:
        for page in PAGES:
            expect((page, (DOCS / page).is_file())).to_equal((page, True))
        for name in GONE:
            expect((name, (DOCS / (name + ".rst")).exists())).to_equal((name, False))

    def test_no_page_and_no_test_names_the_pages_they_replace(self) -> None:
        here = pathlib.Path(__file__).resolve()
        places = (
            list(DOCS.glob("*.rst"))
            + [ROOT / "README.md", ROOT / "CHANGELOG.md"]
            + [p for p in (ROOT / "mariner" / "tests").glob("*.py") if p != here]
        )
        for path in places:
            for name in GONE:
                expect((path.name, name, name in path.read_text())).to_equal(
                    (path.name, name, False)
                )

    def test_the_index_lists_the_guide_in_reading_order(self) -> None:
        tree = text_of("index.rst").split(".. toctree::", 1)[1]
        entries = [
            line.strip()
            for line in tree.splitlines()
            if line.startswith("   ") and line.strip() and line.strip()[0] != ":"
        ]
        start = entries.index(GUIDE[0])
        end = start + len(GUIDE)
        expect(entries[start:end]).to_equal(list(GUIDE))
        expect(".. toctree::" in text_of(INSTALL)).to_equal(False)

    def test_each_page_ends_with_a_next_line_to_the_following_one(self) -> None:
        for page, following in zip(PAGES, GUIDE[4:]):
            last = _flat(text_of(page).rstrip().split("\n\n")[-1])
            expect((page, last)).to_equal((page, "Next: :doc:`%s`." % following))

    def test_each_page_opens_with_what_the_reader_will_have_done(self) -> None:
        for page in PAGES:
            blocks = text_of(page).split("\n\n")
            expect((page, _flat(blocks[1])[:10])).to_equal((page, "By the end"))

    def test_the_note_on_warranty_and_support_stays(self) -> None:
        said = {
            "install.rst": (
                "as is, without warranty of any kind",
                "at your own risk",
                "No support is provided",
            ),
            "fr/install.rst": (
                "en l'état, sans garantie d'aucune sorte",
                "sous votre seule responsabilité",
                "Aucune assistance n'est fournie",
            ),
        }
        for page, phrases in said.items():
            text = _flat((DOCS / page).read_text())
            missing = [phrase for phrase in phrases if phrase not in text]
            expect((page, missing)).to_equal((page, []))

    def test_docker_is_told_to_listen_over_ipv4_alone(self) -> None:
        # Else who comes over IPv6 passes for a computer of the house.
        for page in ("README.md", "README.fr.md", "docs/install.rst"):
            text = (ROOT / page).read_text()
            ports = re.findall(r"^ +-p (\S+)", text, re.MULTILINE)
            expect((page, len(ports) > 1)).to_equal((page, True))
            for port in ports:
                expect((page, port[:8])).to_equal((page, "0.0.0.0:"))

    # -- the file to take ----------------------------------------------------

    def test_the_file_name_is_the_form_the_build_gives_it(self) -> None:
        expect('"1s/([^)]*)/(${version}-1+${codename})/"' in BUILD_SCRIPT).to_equal(
            True
        )
        expect("meepearl_<version>-1+<codename>_<arch>.deb" in RELEASE).to_equal(True)
        found = re.findall(r"meepearl_<version>-1\+(\w+)_(\w+)\.deb", text_of(INSTALL))
        expect(len(found) >= 2).to_equal(True)
        for codename, arch in found:
            expect((codename, codename in built_codenames())).to_equal((codename, True))
            expect((arch, arch in built_architectures())).to_equal((arch, True))
        # nothing of the form is written another way
        for one in re.findall(r"meepearl_\S+?\.deb", text_of(INSTALL)):
            shaped = re.fullmatch(
                r"meepearl_<version>-1\+(?:\w+|<codename>)_(?:\w+|<arch>)\.deb", one
            )
            expect((one, shaped is not None)).to_equal((one, True))

    def test_a_development_version_is_told_as_the_workflow_makes_it(self) -> None:
        expect('version="${base}~dev${RUN_NUMBER}"' in ON_DEMAND).to_equal(True)
        expect("``~dev``" in text_of(INSTALL)).to_equal(True)

    def test_the_codenames_and_architectures_named_are_built(self) -> None:
        text = text_of(INSTALL)
        named = {
            one for one in re.findall(r"[a-z]+", text.lower()) if one in DEBIAN_NAMES
        }
        expect(("named but not built", sorted(named - built_codenames()))).to_equal(
            ("named but not built", [])
        )
        rpm = set(re.findall(r"- arch: (\w+)", RELEASE))
        arches = {one for one in literals(text) if one in ARCHITECTURES}
        expect(
            ("named but not built", sorted(arches - built_architectures() - rpm))
        ).to_equal(("named but not built", []))
        expect(arches >= {"arm64", "armhf", "amd64"}).to_equal(True)

    def test_the_main_case_comes_first(self) -> None:
        text = _flat(_section(INSTALL, "Which file"))
        expect(text.index("trixie") < text.index("bookworm")).to_equal(True)
        expect(text.index("arm64") < text.index("armhf")).to_equal(True)
        expect("64-bit Raspberry Pi OS" in text).to_equal(True)

    def test_the_artifacts_are_those_the_workflows_keep(self) -> None:
        expect(
            "name: meepearl-${{ inputs.codename }}-${{ inputs.arch }}"
            "${{ inputs.artifact-suffix }}" in BUILD_DEB
        ).to_equal(True)
        codenames = re.search(r"codename:.*?options: \[([\w, ]+)\]", ON_DEMAND, re.S)
        arches = re.search(r"arch:.*?options: \[([\w, ]+)\]", ON_DEMAND, re.S)
        assert codenames is not None and arches is not None
        tried = ON_DEMAND.split("  install-test:", 1)[1].split("\n  smoke-install:")[0]
        suffix = re.search(r'artifact-suffix: "([^"]+)"', tried)
        assert suffix is not None
        found = [
            one
            for one in literals(text_of(INSTALL))
            if re.fullmatch(r"meepearl-\w+-\w+(?:-tried)?", one)
            and one != "meepearl-setup-pi"
        ]
        expect(len(found) >= 2).to_equal(True)
        for one in found:
            name = one.removesuffix(suffix.group(1))
            _, codename, arch = name.split("-")
            if one.endswith(suffix.group(1)):
                # the one the clean-container test makes: not the board's
                expect((one, codename, arch)).to_equal((one, "trixie", "amd64"))
            else:
                expect((one, codename in codenames.group(1).split(", "))).to_equal(
                    (one, True)
                )
                expect((one, arch in arches.group(1).split(", "))).to_equal((one, True))
        expect(any(one.endswith(suffix.group(1)) for one in found)).to_equal(True)

    def test_the_run_is_found_by_the_name_the_workflow_has(self) -> None:
        name = re.search(r'^name: "([^"]+)"', ON_DEMAND, re.MULTILINE)
        assert name is not None
        expect(("``%s``" % name.group(1)) in text_of(INSTALL)).to_equal(True)
        expect("- 'build-deb/**'" in ON_DEMAND).to_equal(True)
        expect("``build-deb/``" in text_of(INSTALL)).to_equal(True)

    def test_the_days_a_file_is_kept_are_the_workflows(self) -> None:
        days = re.search(r"retention-days:.*?default: (\d+)", BUILD_DEB, re.S)
        assert days is not None
        found = re.findall(r"(\d+) days", text_of(INSTALL))
        expect(found).to_equal([days.group(1)])

    # -- what is typed and what is seen --------------------------------------

    def test_the_commands_are_found(self) -> None:
        # a guard against a reading that finds nothing
        for page in PAGES:
            expect((page, len(commands_in(page)) >= 2)).to_equal((page, True))
        expect(
            "sudo apt install ./meepearl_<version>-1+trixie_arm64.deb"
            in commands_in(INSTALL)
        ).to_equal(True)

    def test_every_option_of_the_script_exists_and_every_part_too(self) -> None:
        options = script_options()
        for page in PAGES:
            for one in commands_in(page):
                if program_of(one) != "meepearl-setup-pi":
                    continue
                for option in re.findall(r"(?<![\w-])--?[a-z][\w-]*", one):
                    expect((page, option, option in options)).to_equal(
                        (page, option, True)
                    )
                for part in re.findall(r"--only (\S+)", one):
                    expect((page, part, part in script_parts())).to_equal(
                        (page, part, True)
                    )
            for one in literals(text_of(page)):
                if re.fullmatch(r"--[a-z][\w-]*", one):
                    expect((page, one, one in options)).to_equal((page, one, True))
        for one in ("--size", "--dry-run", "--only", "--check"):
            expect((one, one in literals(text_of(SETUP)))).to_equal((one, True))
        for part in script_parts():
            expect((part, "--only %s" % part in text_of(SETUP))).to_equal((part, True))

    def test_every_mariner_command_exists(self) -> None:
        for page in PAGES:
            for one in commands_in(page):
                if program_of(one) == "meepearl":
                    words = one.split()
                    words = words[1:] if words[0] == "sudo" else words
                    expect((page, one, " ".join(words[:2]) in dispatched())).to_equal(
                        (page, one, True)
                    )

    def test_every_line_shown_as_printed_is_one_the_programs_print(self) -> None:
        shown = 0
        for page in PAGES:
            for line, typed in console_lines(page):
                if typed or not line.startswith(
                    (
                        "[meepearl-setup] ",
                        "[dry-run] ",
                        "meepearl:",
                        "Meepearl ",
                        "New ",
                        "Again",
                        "Reboot",
                        "The password",
                        "Every browser",
                    )
                ):
                    continue
                shown += 1
                line = line.removeprefix("[meepearl-setup] ")
                # The script puts this part in through a variable ($warns).
                warns = "the browser warns once about the certificate"
                line = line.replace("(%s)" % warns, "<>" if warns in PRINTED else "")
                for part in re.split(r"<[^>]*>", line):
                    expect((page, part, part.strip() in PRINTED)).to_equal(
                        (page, part, True)
                    )
        expect(shown >= 5).to_equal(True)

    def test_the_script_asks_for_a_terminal_as_the_page_says(self) -> None:
        text = _flat(_section(SETUP, "Before you run it"))
        expect("add -t" in SCRIPT).to_equal(True)
        expect("``ssh -t``" in text).to_equal(True)
        expect("Nothing was changed" in SCRIPT).to_equal(True)

    def test_the_script_saves_what_it_edits_and_asks_for_a_restart(self) -> None:
        text = _flat(text_of(SETUP))
        expect("${1}.meepearl.bak" in SCRIPT).to_equal(True)
        expect("``<file>.meepearl.bak``" in text).to_equal(True)
        expect("sudo reboot" in SCRIPT).to_equal(True)
        expect("sudo reboot" in commands_in(SETUP)).to_equal(True)
        expect("leaving as-is" in SCRIPT).to_equal(True)
        expect("Dry run: nothing was changed." in SCRIPT).to_equal(True)

    # -- the numbers ---------------------------------------------------------

    def test_the_boot_files_are_changed_by_hand_as_the_script_does(self) -> None:
        text = _flat(by_hand())
        # The place of the module in the one line of cmdline.txt.
        expect("& modules-load=dwc2/" in SCRIPT).to_equal(True)
        expect("just after ``rootwait``" in text).to_equal(True)
        # A copy that is there already is the file as it first was: the
        # script leaves it, and so does what is typed.
        expect('[ ! -e "$bak" ]' in SCRIPT).to_equal(True)
        for name in ("cmdline.txt", "config.txt"):
            file = f"/boot/firmware/{name}"
            expect(f"$ sudo cp -n {file} {file}.meepearl.bak" in text).to_equal(True)
            expect(f"$ sudo cp {file} {file}.meepearl.bak" in text).to_equal(False)

    def test_docker_is_given_the_serial_port_its_settings_name(self) -> None:
        settings = (ROOT / "config.toml").read_text()
        port = re.search(r'^serial_port = "([^"]+)"', settings, re.M)
        assert port is not None
        expect(f"--device /dev/ttyUSB0:{port.group(1)} " in text_of(INSTALL)).to_equal(
            True
        )
        copied = "COPY config.toml /etc/meepearl/config.toml"
        expect(copied in (ROOT / "Dockerfile").read_text()).to_equal(True)

    def test_the_ports_are_the_defaults_of_the_settings(self) -> None:
        http = re.search(r"^\[http\]\n(?:.*\n)*?port = (\d+)", CONFIG_TOML, re.M)
        https = re.search(r"^DEFAULT_HTTPS_PORT = (\d+)", CONFIG_PY, re.M)
        assert http is not None and https is not None
        expose = re.search(r"^EXPOSE (\d+) (\d+)$", DOCKERFILE, re.M)
        assert expose is not None
        ports = {http.group(1), https.group(1)}
        expect(set(expose.groups())).to_equal(ports)
        found: Set[str] = set()
        for page in PAGES:
            text = text_of(page)
            found.update(re.findall(r"https?://[^\s`]*?:(\d+)", text))
            found.update(re.findall(r"\bports? (\d+)\b", text))
            for published in re.findall(r"-p (\d+:\d+)", text):
                expect(published.split(":")[0]).to_equal(published.split(":")[1])
                found.add(published.split(":")[0])
        expect(("not a port of Meepearl", sorted(found - ports))).to_equal(
            ("not a port of Meepearl", [])
        )
        expect(found).to_equal(ports)

    def test_the_size_of_the_drive_is_the_scripts(self) -> None:
        size = int(script_size())
        text = text_of(SETUP)
        expect(re.findall(r"count=(\d+)", text)).to_equal([str(size)])
        examples = {int(one) for one in re.findall(r"--size (\d+)", text)}
        expect(examples).to_equal({4096})
        for gigabytes in re.findall(r"(\d+) GB", text):
            expect((gigabytes, int(gigabytes) * 1024 in examples | {size})).to_equal(
                (gigabytes, True)
            )
        for megabytes in re.findall(r"(\d+) MB", text):
            expect(int(megabytes)).to_equal(size)

    def test_the_length_of_the_password_is_the_codes(self) -> None:
        length = re.search(r"^MIN_LENGTH = (\d+)$", PASSWORDS, re.MULTILINE)
        assert length is not None
        for page in PAGES:
            for found in re.findall(r"at least (\d+) characters", text_of(page)):
                expect((page, found)).to_equal((page, length.group(1)))
        expect("at least %s characters" % length.group(1) in text_of(SETUP)).to_equal(
            True
        )

    # -- the steps by hand ---------------------------------------------------

    def test_every_step_by_hand_of_the_old_page_is_still_there(self) -> None:
        text = text_of(SETUP)
        for step in BY_HAND:
            expect((step, step in text)).to_equal((step, True))
        # the same steps as the section on Docker and the other systems says
        for step in (
            "docker pull ghcr.io/jpreculeau/meepearl",
            "sudo dnf install ./meepearl-<version>-1.el9.<arch>.rpm",
            "sudo apt install ./meepearl_",
            "-v meepearl-state:/var/lib/meepearl",
            "--device /dev/ttyUSB0",
            "-v /mnt/usb_share:/mnt/usb_share",
        ):
            expect((step, step in _flat(text_of(INSTALL)))).to_equal((step, True))
        expect("systemctl status meepearl" in text_of(FIRST)).to_equal(True)

    def test_the_steps_by_hand_are_what_the_script_does(self) -> None:
        text = text_of(SETUP)
        expect('bs=1M count="$SIZE_MB"' in SCRIPT).to_equal(True)
        expect("-F 32 -I" in SCRIPT).to_equal(True)
        expect(
            'line="/piusb.bin /mnt/usb_share vfat users,gid=$gid,umask=002,utf8 0 2"'
            in SCRIPT
        ).to_equal(True)
        for one in (
            "dtoverlay=dwc2",
            "dtoverlay=dwc2,dr_mode=peripheral",
            "enable_uart=1",
            "modules-load=dwc2",
            "console=serial0,115200",
            "serial-getty@ttyS0.service",
            '"overlays"  "dwc2"',
            '"extraargs" "modules-load=dwc2"',
            "getent group meepearl | cut -d: -f3",
            "systemctl enable meepearl-usb-gadget.service",
            "console=display",
        ):
            expect((one, one in SCRIPT)).to_equal((one, True))
        # what the script does for the serial console of an Armbian board
        expect("console=serial" in text and "console=display" in text).to_equal(True)
        expect("Pi 3 Model A" in SCRIPT and "Pi 3A+" in text).to_equal(True)

    def test_the_units_and_the_paths_named_are_those_of_the_package(self) -> None:
        known = SCRIPT + CONFIG_TOML + CONFIG_PY + DOCKERFILE + POSTINST
        for page in PAGES:
            for one in literals(text_of(page)):
                if re.fullmatch(r"[\w@.-]+\.(?:service|timer)", one):
                    ok = one in UNITS or one.startswith("serial-getty@")
                    expect((page, one, ok)).to_equal((page, one, True))
                if one.startswith("/boot/"):
                    rest = re.sub(r"^/boot/(?:firmware/)?", "", one)
                    expect((page, one, rest in SCRIPT)).to_equal((page, one, True))
                elif one.startswith("/") and not is_a_command(one):
                    ok = one in known or one in SYSTEM_PATHS
                    expect((page, one, ok)).to_equal((page, one, True))
        expect("BOOT=/boot/firmware" in SCRIPT and "BOOT=/boot\n" in SCRIPT).to_equal(
            True
        )

    # -- the first visit -----------------------------------------------------

    def test_every_label_quoted_is_a_text_of_the_page(self) -> None:
        known = labels()
        expect(len(known) > 300).to_equal(True)
        quoted = [_flat(one) for one in re.findall(r"\*\*([^*]+)\*\*", text_of(FIRST))]
        expect(len(quoted) >= 25).to_equal(True)
        for one in quoted:
            expect((one, one in known)).to_equal((one, True))

    def test_every_label_quoted_on_the_french_page_is_a_text_of_fr_ts(self) -> None:
        known = labels(LABELS_FR)
        quoted = [
            re.sub(r"[ \t]*\n[ \t]*", " ", one)
            for one in re.findall(r"\*\*([^*]+)\*\*", text_of(FIRST_FR))
        ]
        expect(len(quoted) >= 25).to_equal(True)
        for one in quoted:
            expect((one, one in known)).to_equal((one, True))

    def test_the_screens_come_in_the_order_the_page_shows_them(self) -> None:
        text = text_of(FIRST)
        order = [
            "**Sign in**",
            "**Home**",
            "**Files**",
            "**Upload a file**",
            "**Print**",
            "**Pause**",
            "**Resume**",
            "**Stop**",
            "**Stop the print**",
        ]
        at = [text.index(one) for one in order]
        expect(at).to_equal(sorted(at))

    def test_the_french_screens_come_in_the_order_the_page_shows_them(self) -> None:
        text = text_of(FIRST_FR)
        order = [
            "**Se connecter**",
            "**Accueil**",
            "**Fichiers**",
            "**Envoyer un fichier**",
            "**Imprimer**",
            "**Pause**",
            "**Reprendre**",
            "**Arrêter**",
            "**Arrêter cette impression\u00a0?**",
        ]
        at = [text.index(one) for one in order]
        expect(at).to_equal(sorted(at))

    def test_the_kinds_of_file_named_are_those_mariner_takes(self) -> None:
        named = {one for one in literals(text_of(FIRST)) if re.fullmatch(r"\.\w+", one)}
        expect(len(named) >= 3).to_equal(True)
        expect(("not taken", sorted(named - printed_extensions()))).to_equal(
            ("not taken", [])
        )

    def test_the_first_visit_points_to_where_to_look(self) -> None:
        text = text_of(FIRST)
        for target in (":doc:`troubleshooting`", ":doc:`errors`", ":doc:`https`"):
            expect((target, target in text)).to_equal((target, True))
        expect("journalctl -u meepearl" in text).to_equal(True)

    # -- the corrections of the review (round 1) -------------------------------

    def test_the_steps_by_hand_end_with_the_password_and_the_start(self) -> None:
        text = by_hand()
        typed = script_commands(
            "make_state_folder", "choose_password", "start_meepearl"
        )
        expect(len(typed)).to_equal(3)
        # the password is chosen before Meepearl is started, as in the script
        expect(typed[1].endswith("meepearl set-password")).to_equal(True)
        expect(typed[2].endswith("enable --now meepearl.service")).to_equal(True)
        at = [text.index("$ " + one) for one in typed + ["sudo reboot"]]
        expect(at).to_equal(sorted(at))

    def test_the_boot_files_are_given_by_both_paths_newest_first(self) -> None:
        # what the script chooses: /boot/firmware when it has the file
        expect(
            SCRIPT.index('"$ROOT/boot/firmware/config.txt"')
            < SCRIPT.index('"$ROOT/boot/config.txt"')
        ).to_equal(True)
        text = text_of(SETUP)
        for name in ("config.txt", "cmdline.txt"):
            newer = [
                m.start() for m in re.finditer("``/boot/firmware/%s``" % name, text)
            ]
            older = [m.start() for m in re.finditer("``/boot/%s``" % name, text)]
            expect((name, len(newer) >= 2)).to_equal((name, True))
            expect((name, len(older))).to_equal((name, len(newer)))
            for first, second in zip(newer, older):
                expect((name, first < second)).to_equal((name, True))

    def test_the_drive_is_not_made_again_by_hand_when_it_exists(self) -> None:
        text = by_hand()
        expect('-e "$ROOT/piusb.bin"' in SCRIPT).to_equal(True)
        warning = "If ``/piusb.bin`` exists already, skip the next two commands"
        expect(warning in _flat(text)).to_equal(True)
        expect(text.index("exists already") < text.index("$ sudo dd ")).to_equal(True)
        expect("erase the drive and the files on it" in _flat(text)).to_equal(True)

    def test_what_the_page_says_the_script_prints_is_what_it_prints(self) -> None:
        text = _flat(text_of(SETUP))
        for phrase in (
            "The password was set (in",
            "Every browser that was signed in has to sign in again.",
            "couldn't start meepearl-usb-gadget.service now: a reboot will apply it",
        ):
            expect((phrase, phrase in text)).to_equal((phrase, True))
            expect((phrase, phrase in PRINTED)).to_equal((phrase, True))
        expect("status=progress" in SCRIPT and "counter" in text).to_equal(True)
        for gone in ("stays on that line", "ends with two lines"):
            expect((gone, gone in text)).to_equal((gone, False))
        expect("are examples" in text).to_equal(True)

    def test_install_says_what_is_true_of_the_package(self) -> None:
        # the line of Meepearl's own unit: neither enabled nor started
        expect(
            re.search(
                r"^\tdh_installsystemd --no-enable --no-start --no-stop-on-upgrade$",
                RULES,
                re.MULTILINE,
            )
            is not None
        ).to_equal(True)
        # the unit of the USB gadget is enabled, so nothing is claimed of "nothing"
        expect("--name meepearl-usb-gadget --no-start" in RULES).to_equal(True)
        text = _flat(text_of(INSTALL))
        expect("started nothing" in text or "switched nothing" in text).to_equal(False)
        expect("did not start Meepearl" in text).to_equal(True)
        expect("did not enable it at boot" in text).to_equal(True)
        expect("signed in to a GitHub account" in text).to_equal(True)
        expect(
            "On the ``Loaded:`` line the text says ``disabled``" in text
            and "on the ``Active:`` line ``inactive (dead)``" in text
        ).to_equal(True)
        # a package installed from a file has no repository to be fetched from
        expect("--reinstall meepearl" in text).to_equal(False)

    def test_the_card_page_warns_against_the_account_name_the_package_refuses(
        self,
    ) -> None:
        user = re.search(r'^\s*USER="(\w+)"', POSTINST, re.MULTILINE)
        assert user is not None
        expect(
            f"Do not call it ``{user.group(1)}``"
            in _flat(text_of("flash-the-card.rst"))
        ).to_equal(True)
        # that account cannot be renamed from its own session: the page says
        # how to get out of it by another way
        text = _flat(text_of(INSTALL))
        expect("cannot be renamed from its own session" in text).to_equal(True)
        expect("Prepare the card again" in text).to_equal(True)
        # Neither the messages nor the pages send anyone to rename the account.
        for page in (INSTALL, "fr/install.rst"):
            expect((page, "usermod" in text_of(page))).to_equal((page, False))
            expect((page, "renaming that account" in _flat(text_of(page)))).to_equal(
                (page, False)
            )
        expect(
            "Préparez de nouveau la carte microSD" in _flat(text_of("fr/install.rst"))
        ).to_equal(True)
        expect(
            'the account "meepearl" (uid <n>) is not the system account this package'
            " makes." in _flat(text_of("fr/install.rst"))
        ).to_equal(True)

    def test_the_seconds_are_the_dashboards(self) -> None:
        every = re.search(r"refetchInterval: (\d+),", DASHBOARD)
        assert every is not None
        expect(re.findall(r"every (\d+) seconds", _flat(text_of(FIRST)))).to_equal(
            [str(int(every.group(1)) // 1000)]
        )

    def test_the_first_visit_says_that_a_printer_reads_one_kind_of_file(self) -> None:
        text = _flat(text_of(FIRST))
        expect(len(printed_extensions())).to_equal(4)
        expect("takes four kinds of file" in text).to_equal(True)
        expect("reads only one of them" in text).to_equal(True)
        expect("choose your printer's model" in text).to_equal(True)
        expect(":ref:`The port of HTTPS must be reachable`" in text).to_equal(True)
        expect(
            "The port of HTTPS must be reachable\n" in text_of("https.rst")
        ).to_equal(True)
        expect("manual" in text).to_equal(True)

    def test_the_installation_guide_is_a_page_not_a_label(self) -> None:
        expect(".. _installation guide:" in text_of("requirements.rst")).to_equal(False)
        expect(
            ":doc:`installation guide <requirements>` once again"
            in _flat(text_of("troubleshooting.rst"))
        ).to_equal(True)

    def test_the_english_is_the_one_the_pages_use(self) -> None:
        for page in PAGES:
            text = _flat(text_of(page))
            for wrong in (
                "setup the",
                "bar of progress",
                "stays so",
                "the sending",
                "phone as on a computer",
                "asks for peripheral mode",
                "uploaded to meepearl",
                "by removing",
            ):
                expect((page, wrong, wrong in text)).to_equal((page, wrong, False))
        text = _flat(text_of(SETUP))
        expect(
            "For a Pi 3A+" in text
            and "any other model, such as a Zero W, a Zero 2 W or a 4B" in text
        ).to_equal(True)
        expect("uses peripheral mode" in text).to_equal(True)
        expect("no longer sees the drive" in text).to_equal(True)

    # -- the words -----------------------------------------------------------

    def test_the_wording(self) -> None:
        for page in PAGES:
            text = text_of(page).lower()
            for word in BANNED:
                expect((page, word, re.search(r"\b" + word, text))).to_equal(
                    (page, word, None)
                )
            for phrase in BANNED_PHRASES + (
                "issue #",
                "mariner3d/mariner",
            ):
                expect((page, phrase, phrase in text)).to_equal((page, phrase, False))
