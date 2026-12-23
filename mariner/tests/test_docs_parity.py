"""The French pages say what the English pages say.

The guide is in two trees: English in ``docs/``, French in ``docs/fr/``, with
the same file names. A page that is in French must be, for what a reader can
check, the page it translates: the same headings (by level, in the same
order), the same commands and file names (literal blocks and inline literals,
to the letter), the same warnings and notes, as many entries in its lists and
tables, the same links outside the guide and to its pages, the same pictures, and for
the index the same entries in the table of contents.

The two READMEs are held to the same: the same headings, the same blocks of
commands and the same links, the language links aside.

While the translation goes on, the pages that are only in English are named
in NOT_YET_IN_FRENCH. The list has to be exactly them: it shrinks with each
page that is translated, and no page can be translated without taking its
name off. Nothing is run and no page is built here; the text is read.
"""

import re
from typing import List, Set
from unittest import TestCase

from pyexpect import expect

from mariner.tests.test_first_steps_docs import DOCS, ROOT

FRENCH = DOCS / "fr"
SITE = "https://jpreculeau.github.io/mariner/"

NOT_YET_IN_FRENCH = {
    "commands",
    "configuration",
    "contributing",
    "errors",
    "first-visit-and-first-print",
    "flash-the-card",
    "glossary",
    "hardware-setup",
    "https",
    "install",
    "internet",
    "network-printing",
    "password-and-settings",
    "requirements",
    "screens",
    "sdcp-clients",
    "setup-script",
    "supported-printers",
    "troubleshooting",
    "upgrading-and-uninstalling",
}

UNDERLINE = re.compile(r"([=\-~^\"'`#*+._:])\1{2,}")
URL = re.compile(r"https?://[^\s<>`)\]]+")
IMAGE = re.compile(r"\.\. (?:\|[^|]+\| )?(?:image|figure):: (\S+)")
INLINE = re.compile(r"``([^`]+)``")
DIRECTIVE = re.compile(r"^\s*\.\. (?:\|[^|]+\| )?([\w-]+)::", re.MULTILINE)
LIST_ITEM = re.compile(r"^\s*(?:[*-]|#\.|\d+\.) ", re.MULTILINE)
PAGE_LINK = re.compile(r":doc:`(?:[^`<]*<)?/?([\w-]+)>?`")


def stems(folder) -> Set[str]:
    return {page.stem for page in folder.glob("*.rst")}


def english(name: str) -> str:
    return (DOCS / f"{name}.rst").read_text()


def french(name: str) -> str:
    return (FRENCH / f"{name}.rst").read_text()


def heading_levels(text: str) -> List[int]:
    """The level of each heading, in order; a level is the order in which
    the page first uses its underline."""
    lines = text.splitlines()
    seen: List[str] = []
    levels = []
    for number in range(1, len(lines)):
        line = lines[number]
        title = lines[number - 1]
        if (
            UNDERLINE.fullmatch(line)
            and title.strip()
            and not title.startswith(" ")
            and not UNDERLINE.fullmatch(title)
            and len(line) >= len(title)
        ):
            if line[0] not in seen:
                seen.append(line[0])
            levels.append(seen.index(line[0]))
    return levels


def literal_blocks(text: str) -> List[str]:
    """The text of each block that follows ``::`` or ``.. code-block::``."""
    lines = text.splitlines()
    blocks = []
    number = 0
    while number < len(lines):
        line = lines[number]
        number += 1
        # A paragraph that ends with ``::``, or a code-block directive; not
        # the other directives, whose own line ends with ``::`` too.
        # Either may be indented, in a list or in a warning.
        start = line.strip()
        if not (
            start.endswith("::")
            and not start.startswith(".. ")
            or start.startswith(".. code-block::")
        ):
            continue
        indent = len(line) - len(line.lstrip())
        block = []
        while number < len(lines) and (
            not lines[number].strip()
            or len(lines[number]) - len(lines[number].lstrip()) > indent
        ):
            block.append(lines[number])
            number += 1
        # What is left of the directive's options and of the blank lines.
        body = [one for one in block if not one.lstrip().startswith(":")]
        blocks.append("\n".join(body).strip())
    return blocks


def toctree(text: str) -> List[str]:
    lines = text.splitlines()
    start = lines.index(".. toctree::") + 1
    entries = []
    for line in lines[start:]:
        if line.strip() and not line.startswith(" "):
            break
        if line.strip() and not line.strip().startswith(":"):
            entries.append(line.strip())
    return entries


def outside_links(text: str) -> Set[str]:
    """The addresses of other sites. The guide's own address is left out:
    the French index must be able to send to the pages that are still in
    English, and the English one has no reason to name the French ones."""
    return {one.rstrip(".,;:") for one in URL.findall(text) if SITE not in one}


def literals_of(pattern: "re.Pattern[str]", text: str) -> Set[str]:
    """What is between the marks, whatever the line it is broken on."""
    return {" ".join(one.split()) for one in pattern.findall(text)}


def pictures(text: str) -> List[str]:
    return [one.lstrip("/.") for one in IMAGE.findall(text)]


class DocsParityTest(TestCase):
    def test_there_is_a_french_tree_with_an_index(self) -> None:
        expect("index" in stems(FRENCH)).to_equal(True)

    def test_the_list_of_pages_to_come_is_exactly_the_pages_without_a_french_page(
        self,
    ) -> None:
        expect(stems(DOCS) - stems(FRENCH)).to_equal(NOT_YET_IN_FRENCH)

    def test_no_french_page_is_without_its_english_page(self) -> None:
        expect(sorted(stems(FRENCH) - stems(DOCS))).to_equal([])

    def test_the_index_lists_the_pages_that_are_in_french_in_the_english_order(
        self,
    ) -> None:
        present = stems(FRENCH)
        expect(toctree(french("index"))).to_equal(
            [one for one in toctree(english("index")) if one in present]
        )

    def test_the_index_says_where_the_pages_still_in_english_are(self) -> None:
        # Not a page of the table of contents: a sentence with a link to
        # the English guide, for as long as there are such pages.
        if NOT_YET_IN_FRENCH:
            expect(SITE in french("index")).to_equal(True)

    def test_each_french_page_has_the_headings_of_the_english_one(self) -> None:
        for name in sorted(stems(FRENCH)):
            expect((name, heading_levels(french(name)))).to_equal(
                (name, heading_levels(english(name)))
            )

    def test_each_french_page_has_the_same_commands_and_blocks(self) -> None:
        for name in sorted(stems(FRENCH)):
            expect((name, literal_blocks(french(name)))).to_equal(
                (name, literal_blocks(english(name)))
            )

    def test_each_french_page_has_the_same_names_in_literals(self) -> None:
        for name in sorted(stems(FRENCH)):
            expect((name, literals_of(INLINE, french(name)))).to_equal(
                (name, literals_of(INLINE, english(name)))
            )

    def test_each_french_page_links_to_the_same_other_sites_and_shows_the_same_pictures(
        self,
    ) -> None:
        for name in sorted(stems(FRENCH)):
            expect((name, outside_links(french(name)))).to_equal(
                (name, outside_links(english(name)))
            )
            expect((name, pictures(french(name)))).to_equal(
                (name, pictures(english(name)))
            )

    def test_each_french_page_has_the_warnings_and_lists_of_the_english_one(
        self,
    ) -> None:
        for name in sorted(stems(FRENCH)):
            expect((name, DIRECTIVE.findall(french(name)))).to_equal(
                (name, DIRECTIVE.findall(english(name)))
            )
            expect((name, len(LIST_ITEM.findall(french(name))))).to_equal(
                (name, len(LIST_ITEM.findall(english(name))))
            )

    def test_each_french_page_links_to_the_same_pages_of_the_guide(self) -> None:
        # A page that is still in English is not in the French tree: the
        # link to it is an address of the site.
        for name in sorted(stems(FRENCH)):
            for page in set(PAGE_LINK.findall(english(name))) & NOT_YET_IN_FRENCH:
                address = f"{SITE}{page}.html"
                expect((name, address, address in french(name))).to_equal(
                    (name, address, True)
                )
            expect((name, set(PAGE_LINK.findall(french(name))))).to_equal(
                (name, set(PAGE_LINK.findall(english(name))) - NOT_YET_IN_FRENCH)
            )


README = ROOT / "README.md"
README_FR = ROOT / "README.fr.md"
MARKDOWN_LITERAL = re.compile(r"`([^`]+)`")
MARKDOWN_LINK = re.compile(r"\]\(([^)\s]+)\)|(?:src|href)=\"([^\"]+)\"")


def outside_of_blocks(text: str) -> List[str]:
    """The lines that are not in a fenced block."""
    lines = []
    fenced = False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced:
            lines.append(line)
    return lines


def readme_headings(text: str) -> List[int]:
    return [
        len(one.split()[0]) for one in outside_of_blocks(text) if one.startswith("#")
    ]


def readme_blocks(text: str) -> List[str]:
    return re.findall(r"^```[^\n]*\n(.*?)^```", text, flags=re.S | re.M)


def readme_links(text: str) -> Set[str]:
    """Where the links go, the other language's README aside; and an
    address of the guide's French tree is the English one's."""
    found = {one or two for one, two in MARKDOWN_LINK.findall(text)}
    return {
        one.replace(SITE + "fr/", SITE)
        for one in found
        if one not in ("README.md", "README.fr.md")
    }


class ReadmeParityTest(TestCase):
    def test_the_headings_are_the_same_in_level_and_order(self) -> None:
        expect(readme_headings(README_FR.read_text())).to_equal(
            readme_headings(README.read_text())
        )

    def test_the_blocks_of_commands_are_the_same_to_the_letter(self) -> None:
        blocks = readme_blocks(README.read_text())
        expect(len(blocks) > 5).to_equal(True)
        expect(readme_blocks(README_FR.read_text())).to_equal(blocks)

    def test_the_links_go_to_the_same_places(self) -> None:
        links = readme_links(README.read_text())
        expect(len(links) > 10).to_equal(True)
        expect(readme_links(README_FR.read_text())).to_equal(links)

    def test_the_names_in_literals_are_the_same(self) -> None:
        def names(text: str) -> Set[str]:
            return literals_of(MARKDOWN_LITERAL, "\n".join(outside_of_blocks(text)))

        expect(names(README_FR.read_text())).to_equal(names(README.read_text()))
