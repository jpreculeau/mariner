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

Every page is in both languages. A page added in English before its translation
is named in NOT_YET_IN_FRENCH, which has to be exactly the pages without a
French page, and which is empty again once it is translated. Nothing is run and
no page is built here; the text is read.
"""

import re
from pathlib import Path
from typing import Dict, List, Set, Tuple
from unittest import TestCase

from pyexpect import expect

from mariner.tests.test_first_steps_docs import DOCS, ROOT

FRENCH: Path = DOCS / "fr"
SITE = "https://jpreculeau.github.io/meepearl/"

NOT_YET_IN_FRENCH: Set[str] = set()

UNDERLINE: re.Pattern[str] = re.compile(r"([=\-~^\"'`#*+._:])\1{2,}")
URL: re.Pattern[str] = re.compile(r"https?://[^\s<>`)\]]+")
IMAGE: re.Pattern[str] = re.compile(r"\.\. (?:\|[^|]+\| )?(?:image|figure):: (\S+)")
INLINE: re.Pattern[str] = re.compile(r"``([^`]+)``")
DIRECTIVE: re.Pattern[str] = re.compile(
    r"^\s*\.\. (?:\|[^|]+\| )?([\w-]+)::", re.MULTILINE
)
LIST_ITEM: re.Pattern[str] = re.compile(r"^\s*(?:[*-]|#\.|\d+\.) ", re.MULTILINE)
PAGE_LINK: re.Pattern[str] = re.compile(r":doc:`(?:[^`<]*<)?/?([\w-]+)>?`")


def stems(folder: Path) -> Set[str]:
    return {page.stem for page in folder.glob("*.rst")}


def english(name: str) -> str:
    return (DOCS / f"{name}.rst").read_text()


def french(name: str) -> str:
    return (FRENCH / f"{name}.rst").read_text()


def is_heading_underline(lines: List[str], number: int) -> bool:
    """Whether ``lines[number]`` underlines the title on the line before."""
    line = lines[number]
    title = lines[number - 1] if number else ""
    return bool(
        UNDERLINE.fullmatch(line)
        and title.strip()
        and not title.startswith(" ")
        and not UNDERLINE.fullmatch(title)
        and len(line) >= len(title)
    )


def heading_levels(text: str) -> List[int]:
    """The level of each heading, in order; a level is the order in which
    the page first uses its underline."""
    lines = text.splitlines()
    seen: List[str] = []
    levels = []
    for number in range(1, len(lines)):
        if is_heading_underline(lines, number):
            line = lines[number]
            if line[0] not in seen:
                seen.append(line[0])
            levels.append(seen.index(line[0]))
    return levels


def literal_blocks(text: str) -> List[str]:
    """The text of each block that follows ``::`` or ``.. code-block::``."""
    return [body for _, _, body in literal_spans(text.splitlines())]


def literal_spans(lines: List[str]) -> List[Tuple[int, int, str]]:
    """Where each such block is (its lines are ``lines[first:stop]``), and
    its text."""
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
        first = number
        while number < len(lines) and (
            not lines[number].strip()
            or len(lines[number]) - len(lines[number].lstrip()) > indent
        ):
            block.append(lines[number])
            number += 1
        # What is left of the directive's options and of the blank lines.
        body = [one for one in block if not one.lstrip().startswith(":")]
        blocks.append((first, number, "\n".join(body).strip()))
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
    """Their files; a screen, taken in each language, is one picture."""
    return [
        re.sub(r"\.(en|fr)\.webp$", ".webp", one.lstrip("/."))
        for one in IMAGE.findall(text)
    ]


# A line of a directive's options (``:widths: 50 18 32``), not a role.
OPTION: re.Pattern[str] = re.compile(r"^[ \t]*:[\w-]+:(?:[ \t].*)?$", re.MULTILINE)
# What is not worded: the address a link goes to, a picture's file, the
# number of a numbered list.
TARGET: re.Pattern[str] = re.compile(r"<[^<>`]*>")
PICTURE_LINE: re.Pattern[str] = re.compile(
    r"^\s*\.\. (?:\|[^|]+\| )?(?:image|figure):: .*$", re.M
)
ITEM_NUMBER: re.Pattern[str] = re.compile(r"^\s*\d+\.\s", re.MULTILINE)
THOUSANDS: re.Pattern[str] = re.compile(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))")
DECIMAL_COMMA: re.Pattern[str] = re.compile(r"(?<=\d),(?=\d)")
# Not the 3 of a name such as mariner3d.
NUMBER: re.Pattern[str] = re.compile(r"(?<![^\W\d])\d+(?:\.\d+)*")


# Where the French legitimately has other numbers than the English, said once
# per (page, English title): (numbers only the French has, numbers only the
# English has).
# - https: the comments of a block stay in English (blocks are the same to the
#   letter), so the French says in a sentence under the block what they say,
#   1024 included.
# - password-and-settings, troubleshooting: the English quotes the page's
#   message with "3 minutes"; the French quotes the French message, which does
#   not give the delay (the page says "trois minutes" a few lines further).
# - setup-script: as for https, the 4 GB and 2 GB of the commented commands.
DIFFERENT_NUMBERS: Dict[Tuple[str, str], Tuple[List[str], List[str]]] = {
    ("https", "Another port, or no HTTPS"): (["1024"], []),
    ("setup-script", "The options you need"): (["2", "4"], []),
    ("password-and-settings", "Adding an access key"): ([], ["3"]),
    ("troubleshooting", "Access keys and signing in"): ([], ["3"]),
}


def prose_sections(text: str) -> List[Tuple[str, str]]:
    """(title, text) of each section: the text before the first heading,
    then each heading with what follows it, without the commands and blocks,
    the names in literals, the links' addresses and the pictures' files."""
    lines = text.splitlines()
    for first, stop, _ in literal_spans(lines):
        lines[first:stop] = [""] * (stop - first)
    sections = [("", [])]
    for number, line in enumerate(lines):
        if is_heading_underline(lines, number):
            sections[-1][1].pop()
            sections.append((lines[number - 1], [lines[number - 1]]))
        else:
            sections[-1][1].append(line)
    found = []
    for title, body in sections:
        prose = "\n".join(body)
        for pattern in (OPTION, PICTURE_LINE, ITEM_NUMBER):
            prose = pattern.sub("", prose)
        for pattern in (INLINE, URL, TARGET):
            prose = pattern.sub(" ", prose)
        found.append((title, prose))
    return found


def numbers_by_section(text: str) -> List[Tuple[str, List[str]]]:
    """The numbers written in digits in each section, in a form that does
    not depend on the language: 2 048 is 2048 and 3,3 is 3.3."""
    found = []
    for title, prose in prose_sections(text):
        prose = DECIMAL_COMMA.sub(".", THOUSANDS.sub("", prose))
        found.append((title, sorted(NUMBER.findall(prose))))
    return found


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

    def test_each_french_page_has_the_same_numbers_in_each_section(self) -> None:
        # The digits of the prose are the facts: a count, a size, a delay,
        # a port. A changed number is a changed fact.
        for name in sorted(stems(FRENCH)):
            # By section, said with the English title: the French one differs.
            wanted, found = [], []
            for (title, said), (_, numbers) in zip(
                numbers_by_section(english(name)), numbers_by_section(french(name))
            ):
                only_french, only_english = DIFFERENT_NUMBERS.get(
                    (name, title), ([], [])
                )
                for number in only_french:
                    numbers.remove(number)  # an error when the French omits it
                for number in only_english:
                    said.remove(number)
                wanted.append((title, said))
                found.append((title, numbers))
            expect((name, found)).to_equal((name, wanted))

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

    def test_each_page_shows_the_screens_in_its_own_language(self) -> None:
        shown = set()
        for lang, of in (("en", english), ("fr", french)):
            for name in sorted(stems(FRENCH)):
                for one in IMAGE.findall(of(name)):
                    if "/screens/" not in one:
                        continue
                    expect((name, one.endswith(f".{lang}.webp"))).to_equal((name, True))
                    shown.add(one.rsplit("/", 1)[1])
        # Each is there, and none is there for nothing.
        there = {one.name for one in (DOCS / "_static" / "screens").iterdir()}
        expect(len(there) > 40).to_equal(True)
        expect(sorted(shown)).to_equal(sorted(there))

    def test_each_picture_says_what_it_shows_to_who_does_not_see_it(self) -> None:
        for page in [*DOCS.glob("*.rst"), *FRENCH.glob("*.rst")]:
            text = page.read_text()
            said = re.findall(
                r"\.\. (?:\|[^|]+\| )?(?:image|figure):: \S+\n +:alt: \S", text
            )
            expect((page.name, len(said))).to_equal(
                (page.name, len(IMAGE.findall(text)))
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


README: Path = ROOT / "README.md"
README_FR: Path = ROOT / "README.fr.md"
MARKDOWN_LITERAL: re.Pattern[str] = re.compile(r"`([^`]+)`")
MARKDOWN_LINK: re.Pattern[str] = re.compile(
    r"\]\(([^)\s]+)\)|(?:src|href)=\"([^\"]+)\""
)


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
