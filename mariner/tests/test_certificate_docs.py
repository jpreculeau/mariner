import pathlib
import re
from unittest import TestCase

from pyexpect import expect

ROOT: pathlib.Path = pathlib.Path(__file__).parent.parent.parent
SETUP: str = (ROOT / "dist" / "scripts" / "mariner3d-setup-pi").read_text()
ACME: str = (ROOT / "dist" / "scripts" / "acme-certificate").read_text()
SECTION_TITLE = "A certificate from Let's Encrypt"


def _section(path: str, title: str) -> str:
    """The text under a heading, up to the next heading of the same level."""
    text = (ROOT / "docs" / path).read_text()
    lines = text.splitlines()
    start = lines.index(title)
    underline = lines[start + 1]
    end = len(lines)
    for number in range(start + 2, len(lines) - 1):
        if lines[number + 1] == underline[0] * len(lines[number]) and lines[number]:
            end = number
            break
    return "\n".join(lines[start:end])


def _usage() -> str:
    return SETUP.split("usage() {", 1)[1].split("USAGE\n  exit", 1)[0]


def _flat(text: str) -> str:
    return " ".join(text.split())


class CertificateDocumentationTest(TestCase):
    def test_the_section_is_in_the_page_about_the_internet(self) -> None:
        section = _section("internet.rst", SECTION_TITLE)
        expect(
            "sudo mariner3d-setup-pi --only certificate --domain" in section
        ).to_equal(True)

    def test_the_paths_of_the_table_are_those_of_the_programs(self) -> None:
        section = _section("internet.rst", SECTION_TITLE)
        programs = SETUP + ACME
        for path in (
            "/etc/mariner3d-acme/renew.conf",
            "/etc/mariner3d-acme/credentials/",
            "/etc/mariner3d-acme/credentials.verified",
            "/var/lib/mariner3d-acme/",
            "/etc/mariner/tls/",
            "/etc/mariner/config.d/50-certificate.toml",
            "/etc/apt/sources.list.d/mariner3d-backports.sources",
            "/var/lib/mariner3d-acme/last.log",
        ):
            expect((path, f"``{path}``" in section)).to_equal((path, True))
            if "apt" not in path and "last.log" not in path:
                expect((path, path.rstrip("/") in programs)).to_equal((path, True))
        expect("last.log" in ACME).to_equal(True)

    def test_every_option_named_is_one_of_the_script(self) -> None:
        section = _section("internet.rst", SECTION_TITLE)
        usage = _usage()
        options = set(re.findall(r"(?<![\w-])(--[a-z]+(?:-[a-z]+)*)", section))
        for option in (
            "--only",
            "--domain",
            "--email",
            "--dns-provider",
            "--add-backports",
            "--dry-run",
        ):
            expect((option, option in options)).to_equal((option, True))
        options -= {"--now"}  # systemctl's, in the way back
        for option in sorted(options):
            expect((option, option in usage)).to_equal((option, True))

    def test_the_hints_of_the_program_are_quoted_as_they_are(self) -> None:
        hints = _flat(ACME.split("hint() {", 1)[1].split("\n}\n", 1)[0])
        lines = re.findall(r'echo "([^"]+)" >&2', hints)
        expect(len(lines) >= 5).to_equal(True)
        section = _flat(
            _section(
                "troubleshooting.rst",
                "The certificate from Let's Encrypt was not obtained or renewed",
            )
        )
        for line in lines:
            expect((line, line in section)).to_equal((line, True))

    def test_the_pages_point_to_the_section(self) -> None:
        for name in ("https.rst", "setup-script.rst", "troubleshooting.rst"):
            text = (ROOT / "docs" / name).read_text()
            expect(
                (
                    name,
                    ":ref:`A certificate from Let's Encrypt`" in text
                    or "<A certificate from Let's Encrypt>" in text,
                )
            ).to_equal((name, True))
        readme = (ROOT / "README.md").read_text()
        expect("internet.html" in readme).to_equal(True)

    def test_the_recipe_for_another_provider_keeps_the_value_as_typed(self) -> None:
        section = _section("internet.rst", SECTION_TITLE)
        expect("IFS= read -r -s" in section).to_equal(True)
        expect("umask 077" in section).to_equal(True)

    def test_the_page_says_what_a_failed_trial_does_to_the_values_not_yet_proved(
        self,
    ) -> None:
        section = _flat(_section("internet.rst", SECTION_TITLE))
        for sentence in (
            "The login and password stay once a trial has passed with them, for "
            "the DNS provider of that trial.",
            "An address left out of a later run stays the one given before; with "
            "another address, the certificate is asked for again.",
            "When the trial fails with values that no trial has passed with yet, "
            "they are not kept and are asked again (for another provider, the "
            "files are left as they are).",
            "To type them again later, delete the two files in "
            "``/etc/mariner3d-acme/credentials`` and run the command: the trial "
            "is made again at once.",
        ):
            expect((sentence, sentence in section)).to_equal((sentence, True))
        expect("the login and password kept" in section).to_equal(False)

    def test_the_troubleshooting_page_does_not_promise_what_a_failed_trial_removes(
        self,
    ) -> None:
        text = _flat(
            _section(
                "troubleshooting.rst",
                "The certificate from Let's Encrypt was not obtained or renewed",
            )
        )
        expect("(lego, the login and password)" in text).to_equal(False)
        expect("that no trial has passed with yet are not kept" in text).to_equal(True)


FRENCH_TROUBLE_TITLE = "Le certificat de Let's Encrypt n'a pas été obtenu ou renouvelé"


class FrenchCertificateDocumentationTest(TestCase):
    def test_the_hints_of_the_program_are_quoted_as_they_are(self) -> None:
        # The French page quotes what the program prints, in English. The
        # commands, the paths and the options are held by the parity test.
        hints = _flat(ACME.split("hint() {", 1)[1].split("\n}\n", 1)[0])
        lines = re.findall(r'echo "([^"]+)" >&2', hints)
        section = _flat(_section("fr/troubleshooting.rst", FRENCH_TROUBLE_TITLE))
        expect(len(lines) >= 5).to_equal(True)
        for line in lines:
            expect((line, line in section)).to_equal((line, True))
