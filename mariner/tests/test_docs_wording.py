"""The guide speaks of what Meepearl does today, in its own words.

Both READMEs and every page of docs/ and of docs/fr/ are held to one rule of
wording: no talk of weaknesses or of what used to be wrong, and no link to the
tickets of the projects Meepearl comes from. CHANGELOG.md is not held to it: it
is the place that tells what changed.

The French pages follow one more rule of typography: a no-break space (not an
ordinary one, and not the end of a line) stands before ``: ; ? ! »`` and after
``«``.
"""

import re
from pathlib import Path
from typing import Iterator, List, Optional
from unittest import TestCase

from pyexpect import expect

from mariner.tests.test_first_steps_docs import DOCS, ROOT

PAGES: List[Path] = (
    [ROOT / "README.md", ROOT / "README.fr.md"]
    + sorted(DOCS.glob("*.rst"))
    + sorted((DOCS / "fr").glob("*.rst"))
)

# As in test_command_reference.py: at the start of a word. Then the same
# in French.
BANNED = (
    "vulnerab",
    "security hole",
    "flaw",
    "weakness",
    "bug",
    "exploit",
    "was fixed",
    "fixed in",
    "fixed on",
    "being worked on",
    "old issue",
    "faille",
    "vulnérab",
    "bogue",
    "défaut corrigé",
    "corrigé dans",
)
TICKET_LINK: re.Pattern[str] = re.compile(
    r"github\.com/(mariner3d|luizribeiro)/[\w.-]+/(issues|pull)"
)
TICKET_NUMBER: re.Pattern[str] = re.compile(r"issue #\d+")

FRENCH_PAGES: List[Path] = [ROOT / "README.fr.md"] + sorted((DOCS / "fr").glob("*.rst"))
LITERAL_DIRECTIVE: re.Pattern[str] = re.compile(
    r"\.\. (code-block|code|sourcecode|parsed-literal)::"
)
# What is written as is: ``a``, `a <url>`_, `a`, and the roles :doc:`a`.
INLINE_LITERAL: re.Pattern[str] = re.compile(
    r"(:[\w:-]+:)?``.+?``|(:[\w:-]+:)?`[^`]+`_{0,2}", re.S
)
# An ordinary space or a line break where a no-break space belongs.
BREAKABLE: re.Pattern[str] = re.compile(r"[ \n][»:;?!]|«[ \n]")


def prose_paragraphs(page: Path) -> Iterator[str]:
    """The paragraphs of a page, without the blocks and literals."""
    text = page.read_text()
    markdown = page.suffix == ".md"
    paragraph: List[str] = []
    literal_of: Optional[int] = None  # indent of what opened the block
    for line in text.splitlines() + [""]:
        indent = len(line) - len(line.lstrip())
        blank = not line.strip()
        if markdown and line.lstrip().startswith("```"):
            literal_of = None if literal_of is not None else indent
            line = ""
        elif markdown and literal_of is not None:
            line = ""
        elif not markdown and literal_of is not None:
            if blank or indent > literal_of:
                line = ""
            else:
                literal_of = None
        if literal_of is None and not markdown:
            stripped = line.strip()
            if LITERAL_DIRECTIVE.match(stripped) or stripped.endswith("::"):
                literal_of = indent
            if stripped.startswith(".. ") or re.match(r":[\w-]+:( |$)", stripped):
                line = ""  # a directive or an option: not a sentence
        if line.strip():
            paragraph.append(line.strip())
        elif paragraph:
            yield INLINE_LITERAL.sub("X", "\n".join(paragraph))
            paragraph = []


class DocsWordingTest(TestCase):
    def test_there_are_pages_to_check(self) -> None:
        expect(len(PAGES) > 10).to_equal(True)

    def test_the_french_tree_and_both_readmes_are_among_the_pages(self) -> None:
        names = {str(page.relative_to(ROOT)) for page in PAGES}
        expect({"README.fr.md", "docs/fr/index.rst"} <= names).to_equal(True)
        expect(all(page.is_file() for page in PAGES)).to_equal(True)

    def test_no_page_speaks_of_weaknesses_or_of_what_was_wrong(self) -> None:
        for page in PAGES:
            text = page.read_text().lower()
            found = [word for word in BANNED if re.search(r"\b" + word, text)]
            expect((page.name, found)).to_equal((page.name, []))

    def test_no_page_links_to_a_ticket_or_names_one(self) -> None:
        for page in PAGES:
            text = page.read_text()
            found = TICKET_LINK.findall(text) + TICKET_NUMBER.findall(text.lower())
            expect((page.name, found)).to_equal((page.name, []))

    def test_the_french_pages_keep_a_no_break_space_before_marks_and_in_quotes(
        self,
    ) -> None:
        # English quotes between French quotation marks are held to it too.
        for page in FRENCH_PAGES:
            found = [
                paragraph[: hit.end()].splitlines()[-1]
                for paragraph in prose_paragraphs(page)
                for hit in BREAKABLE.finditer(paragraph)
            ]
            expect((page.name, found)).to_equal((page.name, []))
