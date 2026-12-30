"""What a user sees, types or finds on their computer is named Meepearl.

The Python module keeps the name of Mariner, for the merges from Mariner 2 to
be easy. The rest does not: the package, the commands, the services, the
folders. This fails when one of the old names comes back, by a merge say.
"""

import re
import subprocess
from pathlib import Path
from typing import Dict, List
from unittest import TestCase

from pyexpect import expect

ROOT: Path = Path(__file__).resolve().parents[2]

OLD: re.Pattern[str] = re.compile(
    r"mariner3d(?!/mariner\b)|MARINER3D"
    r"|(?:etc|var/lib|var/cache|usr/bin|srv)/mariner\b|~/\.mariner\b"
    r"|mariner-(?:usb-gadget|setup|state|backup)\b"
    r"|\bmariner (?:set|reset|check)-|(?:sudo|poetry run) mariner\b"
    r"|X-Mariner-Key"
    r'|User=mariner|user == "mariner"'
)

# Where an old name stands, and why.
ABOUT_WHAT_IS_REPLACED = "names the package that ours takes the place of"
HISTORY = "tells of versions that bore it"
STILL_OPEN = "takes the key of a page opened before the name changed"
OF_MARINER = "is about Mariner itself"
ALLOWED: Dict[str, str] = {
    "CHANGELOG.md": HISTORY,
    "dist/debian/changelog": HISTORY,
    "dist/debian/control": ABOUT_WHAT_IS_REPLACED,
    "dist/debian/meepearl.postinst": ABOUT_WHAT_IS_REPLACED,
    "dist/rpm/meepearl.spec": ABOUT_WHAT_IS_REPLACED,
    "dist/scripts/meepearl-setup-pi": ABOUT_WHAT_IS_REPLACED,
    "dist/scripts/take-over": ABOUT_WHAT_IS_REPLACED,
    "mariner/tests/test_take_over.py": ABOUT_WHAT_IS_REPLACED,
    "mariner/tests/test_packaging.py": HISTORY,
    "mariner/server/sessions.py": STILL_OPEN,
    "mariner/tests/test_auth.py": STILL_OPEN,
    "mariner/tests/test_name.py": "looks for them",
    "README.md": ABOUT_WHAT_IS_REPLACED,
    "README.fr.md": ABOUT_WHAT_IS_REPLACED,
    "docs/install.rst": ABOUT_WHAT_IS_REPLACED,
    "docs/fr/install.rst": ABOUT_WHAT_IS_REPLACED,
    "docs/upgrading-and-uninstalling.rst": ABOUT_WHAT_IS_REPLACED,
    "docs/fr/upgrading-and-uninstalling.rst": ABOUT_WHAT_IS_REPLACED,
    "mariner/tests/test_docs_parity.py": OF_MARINER,
    "mariner/tests/test_docs_wording.py": OF_MARINER,
    "mariner/tests/test_project_links.py": OF_MARINER,
    "github.toml": OF_MARINER,
    "gh-pages/index.html": OF_MARINER,
}


def _files() -> List[str]:
    listed = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    return listed.stdout.splitlines()


def _with_an_old_name(files: List[str]) -> List[str]:
    found = []
    for name in files:
        path = ROOT / name
        if not path.is_file():
            continue
        if OLD.search(name) or OLD.search(path.read_text(errors="ignore")):
            found.append(name)
    return found


class NameTest(TestCase):
    def test_the_old_names_are_nowhere_but_where_it_is_said_why(self) -> None:
        files = _files()
        if not files:
            self.skipTest("not a checkout of the repository")
        found = _with_an_old_name(files)
        expect(sorted(set(found) - set(ALLOWED))).to_equal([])
        # And the list is no longer than what is there.
        expect(sorted(set(ALLOWED) - set(found))).to_equal([])

    def test_the_guide_names_the_old_package_in_one_section(self) -> None:
        for page, title in (
            ("docs/upgrading-and-uninstalling.rst", "Coming from Mariner"),
            ("docs/fr/upgrading-and-uninstalling.rst", "Venir de Mariner"),
        ):
            before, section = (ROOT / page).read_text().split(f"\n{title}\n---", 1)
            after = re.split(r"\n[^\n]+\n-{4,}\n", section, maxsplit=1)[1]
            expect((page, OLD.findall(before + after))).to_equal((page, []))

    def test_what_is_kept_under_the_old_name_is_what_others_know_it_by(self) -> None:
        # Changed, each would have a slicer list a second printer, or would
        # sign everybody out.
        for file, name in (
            ("server/providers/sdcp/identity.py", 'f"mariner-sdcp-mainboard-'),
            ("server/providers/sdcp/identity.py", 'f"mariner-sdcp-brand-'),
            ("server/sessions.py", 'COOKIE_NAME = "mariner_session"'),
            ("server/passkeys.py", 'b"mariner access key "'),
            ("server/auth.py", 'b"mariner one-time code "'),
        ):
            text = (ROOT / "mariner" / file).read_text()
            expect((name, name in text)).to_equal((name, True))
