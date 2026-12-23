"""The guide speaks of what Mariner does today, in its own words.

README.md and every page of docs/ are held to one rule of wording: no talk of
weaknesses or of what used to be wrong, and no link to the tickets of the
projects Mariner comes from. CHANGELOG.md is not held to it: it is the place
that tells what changed.
"""

import re
from unittest import TestCase

from pyexpect import expect

from mariner.tests.test_first_steps_docs import DOCS, ROOT

PAGES = [ROOT / "README.md"] + sorted(DOCS.glob("*.rst"))

# As in test_command_reference.py: at the start of a word.
BANNED = (
    "vulnerab",
    "security hole",
    "flaw",
    "weakness",
    "exploit",
    "was fixed",
    "fixed in",
    "fixed on",
    "being worked on",
    "old issue",
)
TICKET_LINK = re.compile(r"github\.com/(mariner3d|luizribeiro)/[\w.-]+/(issues|pull)")
TICKET_NUMBER = re.compile(r"issue #\d+")


class DocsWordingTest(TestCase):
    def test_there_are_pages_to_check(self) -> None:
        expect(len(PAGES) > 10).to_equal(True)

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
