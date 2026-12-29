"""The guide is copied to the wiki with its links and its pictures.

Neither Sphinx nor pandoc is run here: a page is given as the guide is built,
and what is handed to pandoc is looked at.
"""

import json
import runpy
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Dict
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.tests.test_first_steps_docs import DOCS

WIKI: Dict[str, Any] = runpy.run_path(str(DOCS / "_guide" / "wiki.py"))
AT = "https://github.com/jpreculeau/meepearl/wiki"
TITLES = {
    "en": {"index": "Welcome!", "https": "HTTPS", "files": "The files"},
    "fr": {"index": "Bienvenue", "https": "HTTPS", "files": "L’envoi : les fichiers"},
}
BODY = """<main data-guide="files">
<p><a class="reference internal" href="https.html#warning">a</a>
<a href="#again">b</a> <a href="https://example.com/x.html">c</a>
<img alt="d" src="../images/home.png" style="width: 300px;" /></p>
<h2><a class="toc-backref" href="#id1" role="doc-backlink">f <code>g</code></a></h2>
<table class="docutils" id="id2">
<caption><span class="caption-text">h</span></caption>
<tbody></tbody>
</table>
<div class="highlight-console notranslate"><div class="highlight"><pre>$ ls

$ cd</pre></div>
</div>
<div class="admonition note">
<p class="admonition-title">Note</p>
<p>e</p>
</div>
</main>"""


def guide_in(folder: Path) -> None:
    (folder / "images").mkdir()
    (folder / "images" / "home.png").write_bytes(b"picture")
    for lang, titles in TITLES.items():
        (folder / lang).mkdir()
        pages = []
        for page, title in titles.items():
            sections = [
                {"ids": [page], "title": title, "words": ""},
                {"ids": ["warning"], "title": "It warns: why?", "words": ""},
                {"ids": ["again"], "title": "It warns, why", "words": ""},
            ]
            pages.append({"page": page, "sections": sections})
            (folder / lang / f"{page}.html").write_text(BODY)
        (folder / lang / "contents.json").write_text(json.dumps(pages))


class WikiTest(TestCase):
    def setUp(self) -> None:
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.guide: Path = Path(scratch.name, "guide")
        self.wiki: Path = Path(scratch.name, "wiki")
        self.guide.mkdir()
        self.wiki.mkdir()
        guide_in(self.guide)

        def as_is(command: Any, input: str, **more: Any) -> Any:
            return subprocess.CompletedProcess(command, 0, stdout=input)

        with patch("subprocess.run", as_is):
            (self.wiki / "Old.md").write_text("")
            WIKI["write"](self.guide, self.wiki)

    def text(self, name: str) -> str:
        return (self.wiki / f"{name}.md").read_text()

    def test_each_page_has_a_name_of_its_own_and_the_old_ones_go(self) -> None:
        names = {path.name for path in self.wiki.glob("*.md")}
        expect(names).to_equal(
            {"Home.md", "HTTPS.md", "The-files.md", "Accueil.md", "HTTPS-(fr).md"}
            | {"L'envoi-les-fichiers.md", "_Sidebar.md", "_Footer.md"}
        )

    def test_a_link_goes_to_the_same_place_in_the_wiki(self) -> None:
        text = self.text("The-files")
        expect(f'<a href="{AT}/HTTPS#it-warns-why">a</a>' in text).to_equal(True)
        # Two titles GitHub would give the same place.
        expect(f'<a href="{AT}/The-files#it-warns-why-1">b</a>' in text).to_equal(True)
        expect('<a href="https://example.com/x.html">c</a>' in text).to_equal(True)
        french = self.text("L'envoi-les-fichiers")
        expect(f'"{AT}/HTTPS-%28fr%29#it-warns-why"' in french).to_equal(True)

    def test_a_page_leads_to_itself_in_the_other_language(self) -> None:
        expect(self.text("Home").startswith(f"[Français]({AT}/Accueil)")).to_equal(True)
        expect(self.text("Accueil").startswith(f"[English]({AT}/Home)")).to_equal(True)

    def test_the_pictures_come_with_the_pages(self) -> None:
        expect((self.wiki / "images" / "home.png").read_bytes()).to_equal(b"picture")
        address = "raw.githubusercontent.com/wiki/jpreculeau/meepearl/images/home.png"
        expect(f'src="https://{address}"' in self.text("Home")).to_equal(True)

    def test_blocks_and_notes_are_put_as_pandoc_knows_them(self) -> None:
        text = self.text("Home")
        expect('<pre class="console">$ ls\n\n$ cd</pre>' in text).to_equal(True)
        note = "<blockquote><p><strong>Note</strong></p>\n<p>e</p>\n</blockquote>"
        expect(note in text).to_equal(True)

    def test_a_picture_keeps_its_width(self) -> None:
        # GitHub drops the style of a picture and keeps its width.
        text = self.text("Home")
        expect('home.png" width="300" />' in text).to_equal(True)
        expect("style=" in text).to_equal(False)

    def test_a_title_is_not_a_link(self) -> None:
        expect("<h2>f <code>g</code></h2>" in self.text("Home")).to_equal(True)

    def test_the_words_of_a_table_come_before_it(self) -> None:
        # Within the table, pandoc writes its name for the guide beside them.
        table = "<p><strong>h</strong></p>\n<table>\n<tbody></tbody>\n</table>"
        expect(table in self.text("Home")).to_equal(True)

    def test_the_side_lists_every_page_in_the_order_of_the_guide(self) -> None:
        listed = [
            line[3:].split("]")[0]
            for line in self.text("_Sidebar").splitlines()
            if line.startswith("- ")
        ]
        expect(listed).to_equal([*TITLES["en"].values(), *TITLES["fr"].values()])
