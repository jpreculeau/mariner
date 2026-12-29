"""The tour of the screens says what the page shows, in the page's own words.

docs/screens.rst names the buttons and the messages of the web page, in bold.
Each of those texts is held to the page of the interface: it is a text of
en.ts (word for word, a blank such as ``{file}`` standing for a name) and a
component really shows it. The sections of the settings, the entries of the
navigation, the states of the printer and the ways of sorting the list come
from the code, and each is on the page. Nothing is run and nothing is built.
"""

import pathlib
import re
from functools import lru_cache
from typing import Dict, List, Set
from unittest import TestCase

from pyexpect import expect

from mariner.tests.test_certificate_docs import _flat
from mariner.tests.test_first_steps_docs import DOCS, ROOT, text_of

PAGE = "screens.rst"
FR_PAGE = "fr/screens.rst"
SRC: pathlib.Path = ROOT / "frontend" / "src"
CATALOGUES: Dict[str, str] = {
    "en": (SRC / "lib" / "i18n" / "en.ts").read_text(),
    "fr": (SRC / "lib" / "i18n" / "fr.ts").read_text(),
}
EN: str = CATALOGUES["en"]
SETTINGS: str = (SRC / "pages" / "Settings.tsx").read_text()
NAV: str = (SRC / "components" / "AppNav.tsx").read_text()
STATUS: str = (SRC / "components" / "StatusIndicator.tsx").read_text()
SORT: str = (SRC / "lib" / "fileSort.ts").read_text()
THEMES: str = (SRC / "lib" / "themes.ts").read_text()
FONTS: str = (SRC / "lib" / "fonts.ts").read_text()
LANGUAGES: str = (SRC / "lib" / "i18n" / "core.ts").read_text()
BLANK: re.Pattern[str] = re.compile(r"\{\w+\}")

# What the page says about the menus and the dialogs, by key.
ASKS_FIRST = (
    "print.cancel.title",
    "file.delete.title",
    "printerOff.title",
    "start.check",
    "power.losing.agree",
)


@lru_cache(maxsize=None)
def texts(lang: str = "en") -> Dict[str, str]:
    """key -> the text in *lang*, as a reader sees it (quotes and \\uXXXX unescaped)."""
    found = {}
    pattern = (
        r"^  \"([\w.-]+)\":\s*"
        r"((?:(?:\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')\s*)+),?$"
    )
    for match in re.finditer(pattern, CATALOGUES[lang], re.MULTILINE):
        pieces = re.findall(
            r"\"((?:[^\"\\]|\\.)*)\"|'((?:[^'\\]|\\.)*)'", match.group(2)
        )
        found[match.group(1)] = "".join(
            re.sub(
                r"\\u([0-9a-fA-F]{4})|\\(.)",
                lambda escaped: (
                    chr(int(escaped.group(1), 16))
                    if escaped.group(1)
                    else escaped.group(2)
                ),
                double or single,
            )
            for double, single in pieces
        )
    return found


def says(text: str, shown: str) -> bool:
    """Whether *text* is *shown*, a blank of which may be any name."""
    return _as_said(shown).fullmatch(text) is not None


@lru_cache(maxsize=None)
def _as_said(shown: str) -> "re.Pattern[str]":
    return re.compile(".+".join(re.escape(piece) for piece in BLANK.split(shown)))


def sources() -> str:
    """What the components say, except the catalogues and the tests."""
    return "\n".join(
        path.read_text()
        for path in SRC.rglob("*.ts*")
        if ".test." not in path.name and "i18n" not in path.parts
    )


def is_shown(key: str, code: str) -> bool:
    """Whether a component asks for *key*: by name, or by a name it builds."""
    if f'"{key}"' in code:
        return True
    return any(
        key.startswith(prefix) for prefix in re.findall(r"`([\w.-]+\.)\$\{", code)
    )


def bold(page: str = PAGE) -> List[str]:
    return [_flat(one) for one in re.findall(r"\*\*([^*]+)\*\*", text_of(page))]


def bold_exact(page: str) -> List[str]:
    """The bold texts as written: only the line breaks of the source are joined.

    _flat also turns the no-break spaces of French typography into plain ones,
    which would hide the text the catalogue holds.
    """
    return [
        re.sub(r"[ \t]*\n[ \t]*", " ", one)
        for one in re.findall(r"\*\*([^*]+)\*\*", text_of(page))
    ]


def keys_of(text: str, lang: str = "en") -> Set[str]:
    return {key for key, shown in texts(lang).items() if says(text, shown)}


def settings_sections(lang: str = "en") -> List[str]:
    return [
        texts(lang)[key]
        for key in re.findall(r"<Part\s[^>]*?title=\{t\(\"([\w.-]+)\"\)\}", SETTINGS)
    ]


def section_of_the_settings(
    page: str = PAGE, heading: str = "The Settings page", end: str = "Next: "
) -> str:
    text = text_of(page)
    part, _ = text.split(f"\n{heading}\n--", 1)[1].split(f"\n{end}", 1)
    return part


class ScreensDocumentationTest(TestCase):
    # -- the catalogue is read -------------------------------------------------

    def test_the_catalogue_is_read_whole(self) -> None:
        known = texts()
        expect(len(known)).to_equal(len(re.findall(r'^  "[^"]+":', EN, re.MULTILINE)))
        # a value on several lines, one with a quote in it, one with a blank
        expect(known["settings.keys.only.off.title"]).to_equal(
            "Accept the password from the Internet again?"
        )
        expect(known["settings.keys.remove.named"]).to_equal(
            "Remove the access key “{name}”"
        )
        expect(known["files.uploaded"]).to_equal("{file} uploaded")
        expect(known["error.name_not_allowed"].startswith("This name")).to_equal(True)

    def test_a_blank_stands_for_any_name_and_nothing_else_is_loose(self) -> None:
        expect(says("benchy.ctb uploaded", "{file} uploaded")).to_equal(True)
        expect(says(" uploaded", "{file} uploaded")).to_equal(False)
        expect(says("benchy.ctb uploaded now", "{file} uploaded")).to_equal(False)
        expect(says("Upload a file", "Upload a file")).to_equal(True)
        expect(says("Upload", "Upload a file")).to_equal(False)

    # -- the page and its place ------------------------------------------------

    def test_the_page_follows_the_first_print_in_the_index(self) -> None:
        tree = text_of("index.rst").split(".. toctree::", 1)[1]
        entries = [
            line.strip()
            for line in tree.splitlines()
            if line.startswith("   ") and line.strip() and line.strip()[0] != ":"
        ]
        at = entries.index("screens")
        expect(entries[at - 2]).to_equal("first-visit-and-first-print")
        expect(entries[at - 1]).to_equal("how-to")
        expect(entries[at + 1]).to_equal("password-and-settings")

    def test_the_how_to_leads_from_the_first_print_to_this_page(self) -> None:
        for page, following in (
            ("first-visit-and-first-print.rst", "Next: :doc:`how-to`."),
            ("how-to.rst", "Next: :doc:`screens`."),
        ):
            last = _flat(text_of(page).rstrip().split("\n\n")[-1])
            expect((page, last)).to_equal((page, following))

    def test_every_word_in_bold_of_the_how_to_is_a_text_of_the_page(self) -> None:
        for page, lang in (("how-to.rst", "en"), ("fr/how-to.rst", "fr")):
            found = bold_exact(page)
            expect(len(found) >= 50).to_equal(True)
            for one in found:
                expect((page, one, bool(keys_of(one, lang)))).to_equal(
                    (page, one, True)
                )

    def test_the_how_to_names_the_same_buttons_in_both_languages(self) -> None:
        pages = (bold_exact("how-to.rst"), bold_exact("fr/how-to.rst"))
        expect(len(pages[0])).to_equal(len(pages[1]))
        for one, other in zip(*pages):
            same = keys_of(one, "en") & keys_of(other, "fr")
            expect((one, other, bool(same))).to_equal((one, other, True))

    def test_the_first_print_points_to_the_page(self) -> None:
        expect(":doc:`screens`" in text_of("first-visit-and-first-print.rst")).to_equal(
            True
        )

    def test_the_page_ends_with_a_next_line(self) -> None:
        last = _flat(text_of(PAGE).rstrip().split("\n\n")[-1])
        expect(last).to_equal("Next: :doc:`password-and-settings`.")

    def test_every_page_it_points_to_exists(self) -> None:
        for target in re.findall(r":doc:`(?:[^`<]*<)?/?([\w-]+)>?`", text_of(PAGE)):
            expect((target, (DOCS / f"{target}.rst").is_file())).to_equal(
                (target, True)
            )

    # -- the words in bold -----------------------------------------------------

    def test_every_bold_text_is_a_text_of_the_page(self) -> None:
        found = bold()
        expect(len(found) >= 80).to_equal(True)
        for one in found:
            expect((one, bool(keys_of(one)))).to_equal((one, True))

    def test_every_bold_text_is_shown_by_a_component(self) -> None:
        code = sources()
        for one in bold():
            shown = [key for key in keys_of(one) if is_shown(key, code)]
            expect((one, bool(shown))).to_equal((one, True))

    def test_no_bold_text_is_one_the_page_says_only_to_a_screen_reader(self) -> None:
        # the names of the icon buttons are heard, not read
        for key in ("nav.main", "app.skipToContent", "upkeep.isDue"):
            expect((key, texts()[key] in bold())).to_equal((key, False))

    # -- what the code has and the page must say -------------------------------

    def test_every_entry_of_the_navigation_is_named(self) -> None:
        keys = re.findall(r"label: \"(nav\.\w+)\"", NAV)
        expect(len(keys)).to_equal(4)
        for key in keys:
            expect((key, texts()[key] in bold())).to_equal((key, True))

    def test_every_state_of_the_printer_is_named(self) -> None:
        keys = re.findall(r"label: \"(status\.\w+)\"", STATUS)
        expect(len(keys)).to_equal(9)
        for key in keys:
            expect((key, texts()[key] in bold())).to_equal((key, True))

    def test_every_way_of_sorting_is_named(self) -> None:
        values = re.findall(r"\{ value: \"([\w-]+)\" \}", SORT)
        expect(len(values)).to_equal(6)
        for value in values:
            shown = texts()[f"files.sort.{value}"]
            expect((shown, shown in bold())).to_equal((shown, True))

    def test_every_question_asked_before_acting_is_on_the_page(self) -> None:
        for key in ASKS_FIRST:
            expect((key, texts()[key] in bold())).to_equal((key, True))

    def test_every_tab_of_the_settings_is_named(self) -> None:
        tabs = SETTINGS.split("const TABS = {", 1)[1].split("} satisfies", 1)[0]
        keys = re.findall(r"title: \"([\w.]+)\"", tabs)
        expect(len(keys)).to_equal(8)
        intro = section_of_the_settings().split(".. _help-settings-", 1)[0]
        for key in keys:
            expect((key, f"**{texts()[key]}**" in _flat(intro))).to_equal((key, True))

    def test_every_section_of_the_settings_is_a_heading_of_its_part(self) -> None:
        sections = settings_sections()
        expect(len(sections)).to_equal(20)
        part = section_of_the_settings()
        for title in sections:
            expect((title, f"\nSettings: {title}\n~~" in part)).to_equal((title, True))

    def test_the_settings_have_no_other_heading_than_the_sections(self) -> None:
        part = section_of_the_settings()
        titles = re.findall(r"^Settings: (.+)\n~{3,}$", part, re.MULTILINE)
        expect(titles).to_equal(settings_sections())
        expect(len(re.findall(r"\n~{3,}\n", part))).to_equal(len(titles))

    # -- the same page in French -----------------------------------------------

    def test_every_bold_text_of_the_french_page_is_a_text_of_fr_ts(self) -> None:
        found = bold_exact(FR_PAGE)
        expect(len(found) >= 80).to_equal(True)
        for one in found:
            expect((one, bool(keys_of(one, "fr")))).to_equal((one, True))

    def test_the_french_page_names_the_same_keys_as_the_english_one(self) -> None:
        english = {key for one in bold() for key in keys_of(one)}
        french = {key for one in bold_exact(FR_PAGE) for key in keys_of(one, "fr")}
        expect(sorted(french - english)).to_equal([])
        # A word that two texts share in English ("Light") is no key missing
        # where French has two words, and says one of them.
        shared = {
            key for one in bold() if set(keys_of(one)) & french for key in keys_of(one)
        }
        expect(sorted(english - french - shared)).to_equal([])

    def test_every_section_of_the_french_settings_is_a_heading_of_its_part(
        self,
    ) -> None:
        sections = settings_sections("fr")
        expect(len(sections)).to_equal(20)
        part = section_of_the_settings(FR_PAGE, "La page Réglages", "Page suivante")
        for title in sections:
            expect((title, f"\nRéglages\u00a0: {title}\n~~" in part)).to_equal(
                (title, True)
            )
        titles = re.findall(r"^Réglages\u00a0: (.+)\n~{3,}$", part, re.MULTILINE)
        expect(titles).to_equal(sections)

    # -- the names that are not in en.ts ---------------------------------------

    def test_the_themes_the_typefaces_and_the_languages_are_the_ones_of_the_code(
        self,
    ) -> None:
        names = (
            re.findall(r"brand: \"([^\"]+)\"", THEMES)
            + re.findall(r"name: \"([^\"]+)\"", FONTS)
            + re.findall(r"name: \"([^\"]+)\"", LANGUAGES)
        )
        expect(len(names)).to_equal(10)
        for page in (PAGE, FR_PAGE):
            text = _flat(text_of(page))
            for name in names:
                expect((page, name, f"*{name}*" in text)).to_equal((page, name, True))
            # and no other name in italics that looks like one of them
            italics = set(re.findall(r"(?<![*\w])\*([^*\s][^*]*?)\*(?![*\w])", text))
            expect(("unknown names", page, sorted(italics - set(names)))).to_equal(
                ("unknown names", page, [])
            )

    def test_every_theme_and_every_ground_is_named(self) -> None:
        keys = [
            f"appearance.theme.{name}"
            for name in re.findall(r"id: \"(\w+)\",\n(?!\s+brand:)", THEMES)
        ]
        expect(len(keys)).to_equal(9)
        for key in (
            *keys,
            "appearance.ground.dark",
            "appearance.ground.light",
            "appearance.ground.device",
        ):
            expect((key, texts()[key] in bold())).to_equal((key, True))

    # -- what is done from the local network alone -----------------------------

    def test_what_the_internet_does_not_have_is_said(self) -> None:
        text = _flat(text_of(PAGE))
        for key in ("settings.code.localOnly", "power.localOnly"):
            expect((key, f"**{texts()[key]}**" in text)).to_equal((key, True))
        expect("``host_commands``" in text).to_equal(True)
