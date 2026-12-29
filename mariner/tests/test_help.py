"""The guide Meepearl carries with it: every place the page sends to is there,
in both languages (frontend/src/lib/help.ts, docs/_guide)."""

import pathlib
import re
from typing import Dict, Set
from unittest import TestCase

from pyexpect import expect

ROOT: pathlib.Path = pathlib.Path(__file__).parent.parent.parent
PAGE: pathlib.Path = ROOT / "frontend" / "src"
GUIDES: Dict[str, pathlib.Path] = {"en": ROOT / "docs", "fr": ROOT / "docs" / "fr"}
# What docs/_guide/conf.py leaves out: it is for who changes Meepearl.
LEFT_OUT = "contributing"


def _sources() -> Dict[str, str]:
    return {
        str(path.relative_to(PAGE)): path.read_text()
        for path in sorted(PAGE.rglob("*.ts*"))
        if ".test." not in path.name
    }


def _places_sent_to() -> Set[str]:
    """What is written as a place of the guide in the code of the page."""
    pages = "|".join(re.escape(path.stem) for path in GUIDES["en"].glob("*.rst"))
    place = re.compile(rf'"((?:{pages})(?:\.[\w-]+)?)"')
    found = set(place.findall(_sources()["lib/help.ts"]))
    for text in _sources().values():
        found |= set(re.findall(r'(?:HelpButton|WhatToDo)\s+at="([^"]+)"', text))
        found |= set(re.findall(rf'"((?:{pages})\.(?:help|error)-[\w-]+)"', text))
    return found


def _codes_told(errors: str) -> Set[str]:
    """The codes in the second column of the table: docs/_guide/guide.py
    gives each line its own as its place."""
    return set(re.findall(r"^     - ``(\w+)``", errors, re.MULTILINE)) | {
        code
        for line in re.findall(r"^     - (``\w+``(?:, ``\w+``)+)", errors, re.MULTILINE)
        for code in re.findall(r"``(\w+)``", line)
    }


class HelpPlacesTest(TestCase):
    def test_every_place_the_page_sends_to_is_in_both_guides(self) -> None:
        places = _places_sent_to()
        expect(len(places) > 30).to_equal(True)
        for lang, folder in GUIDES.items():
            codes = _codes_told((folder / "errors.rst").read_text())
            for at in sorted(places):
                page, _, place = at.partition(".")
                expect((at, page == LEFT_OUT)).to_equal((at, False))
                source = folder / f"{page}.rst"
                expect((lang, at, source.is_file())).to_equal((lang, at, True))
                if place.startswith("error-"):
                    there = place.removeprefix("error-") in codes
                else:
                    there = not place or f"\n.. _{place}:\n" in source.read_text()
                expect((lang, at, there)).to_equal((lang, at, True))

    def test_every_failure_the_page_can_say_has_its_line(self) -> None:
        said = _sources()["lib/i18n/en.ts"]
        codes = set(re.findall(r'^  "error\.(\w+)":', said, re.MULTILINE))
        expect(len(codes) > 50).to_equal(True)
        for lang, folder in GUIDES.items():
            told = _codes_told((folder / "errors.rst").read_text())
            expect((lang, sorted(codes - told))).to_equal((lang, []))

    def test_both_guides_have_the_same_places(self) -> None:
        for path in sorted(GUIDES["en"].glob("*.rst")):
            if path.stem == LEFT_OUT:
                continue
            of = [
                re.findall(r"^\.\. _(help-[\w-]+):$", text, re.MULTILINE)
                for text in (
                    path.read_text(),
                    (GUIDES["fr"] / path.name).read_text(),
                )
            ]
            expect((path.name, of[0])).to_equal((path.name, of[1]))


class HelpIsCarriedTest(TestCase):
    """Built with the page, wherever Meepearl is packaged: it is read without
    the Internet, and is that of the version installed."""

    MADE = "docs/_guide/build.sh"

    def test_each_package_is_made_after_the_guide(self) -> None:
        workflows = ROOT / ".github" / "workflows"
        release = (workflows / "release.yaml").read_text()
        armhf = release.split("\n  build-deb-armhf:", 1)[1]
        for text in (
            (workflows / "build-deb.yaml").read_text(),
            armhf.split("\n  build-rpm:", 1)[0],
            armhf.split("\n  build-rpm:", 1)[1].split("\n  build-container:", 1)[0],
        ):
            # The page first: building it empties the folder.
            page, guide = text.index("npm run build"), text.index(self.MADE)
            expect(page < guide < text.index("docker run")).to_equal(True)

    def test_no_package_is_made_without_it(self) -> None:
        for name in ("dist/build-deb.sh", ".github/workflows/release.yaml"):
            text = (ROOT / name).read_text()
            for lang in GUIDES:
                asked = f"test -f frontend/dist/guide/{lang}/contents.json"
                expect((name, lang, text.count(asked))).to_equal(
                    (name, lang, text.count("test -f frontend/dist/index.html"))
                )

    def test_the_image_has_it(self) -> None:
        dockerfile = (ROOT / "Dockerfile").read_text()
        expect(self.MADE in dockerfile).to_equal(True)
        final = dockerfile.rsplit("\nFROM ", 1)[1]
        expect(
            "COPY --from=guide-builder /build/guide /opt/venvs/mariner3d/dist/guide"
            in final
        ).to_equal(True)

    def test_a_change_that_breaks_it_is_stopped(self) -> None:
        checks = (ROOT / ".github" / "workflows" / "ci.yaml").read_text()
        docs = checks.split("\n  docs-build:", 1)[1].split("\n  codecov:", 1)[0]
        expect(self.MADE in docs).to_equal(True)
