#!/usr/bin/env python3
"""Copies the guide to the wiki of the repository, in both languages.

    docs/_guide/build.sh GUIDE
    docs/_guide/wiki.py GUIDE WIKI

GUIDE is where the first wrote the guide, WIKI a clone of
https://github.com/jpreculeau/meepearl.wiki.git: its pages and pictures are
replaced, to be looked at, committed and pushed. The guide of docs/ stays the only
one that is written by hand. Takes ``pandoc``, which writes the Markdown.
"""

import html
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Match
from urllib.parse import quote

REPOSITORY = "jpreculeau/meepearl"
WIKI = f"https://github.com/{REPOSITORY}/wiki"
PICTURES = f"https://raw.githubusercontent.com/wiki/{REPOSITORY}/images"
LANGUAGES = {"en": "English", "fr": "Français"}
# The first page of a wiki has a name of its own.
FIRST = {"en": "Home", "fr": "Accueil"}
SAID = {
    "en": "A copy of the guide that comes with Meepearl: a change goes in",
    "fr": "Une copie du guide livré avec Meepearl : une modification se fait dans",
}
Page = Dict[str, Any]


def file_name(title: str) -> str:
    """What a page is called, which the wiki shows as its title."""
    plain = re.sub(r"[^\w\s().'-]", " ", title.replace("’", "'"))
    return "-".join(plain.split())


def anchors(page: Page) -> Dict[str, str]:
    """Where GitHub puts each title of a page, by what the guide calls it."""
    found: Dict[str, str] = {}
    seen: Dict[str, int] = {}
    for section in page["sections"]:
        at = re.sub(r"[^\w\- ]", "", section["title"].lower()).replace(" ", "-")
        times = seen[at] = seen.get(at, -1) + 1
        for name in section["ids"]:
            found[name] = f"{at}-{times}" if times else at
    return found


class Tree:
    """The guide in one language."""

    def __init__(self, folder: Path, lang: str, taken: List[str]) -> None:
        self.folder: Path = folder / lang
        self.lang = lang
        self.reading = "index"
        self.pages: List[Page] = json.loads((self.folder / "contents.json").read_text())
        self.names: Dict[str, str] = {}
        for page in self.pages:
            name = file_name(page["sections"][0]["title"])
            if page["page"] == "index":
                name = FIRST[lang]
            # A wiki has one folder for all, whatever the capitals.
            if name.lower() in taken:
                name = f"{name}-({lang})"
            taken.append(name.lower())
            self.names[page["page"]] = name
        self.anchors: Dict[str, Dict[str, str]] = {
            page["page"]: anchors(page) for page in self.pages
        }

    def address(self, page: str, place: str = "") -> str:
        found = self.anchors[page].get(place)
        at = f"#{quote(found)}" if found else ""
        return f"{WIKI}/{quote(self.names[page])}{at}"

    def moved(self, link: Match[str]) -> str:
        """A link within the guide, as one within the wiki."""
        page, _, place = html.unescape(link[1]).partition("#")
        name = page.removesuffix(".html") or self.reading
        return f'href="{self.address(name, place)}"' if name in self.names else link[0]

    def markdown(self, page: str) -> str:
        self.reading = page
        text = (self.folder / f"{page}.html").read_text()
        text = text.partition("<main")[2].partition(">")[2].partition("</main>")[0]
        # A title leads nowhere, a picture has the width GitHub keeps, and the
        # words of a table are before it.
        text = re.sub(r'<a [^>]*role="doc-backlink">(.*?)</a>', r"\1", text, flags=re.S)
        text = re.sub(r'style="width: (\d+)px;"', r'width="\1"', text)
        text = re.sub(
            r"<table[^>]*>\s*<caption><span[^>]*>(.*?)</span></caption>",
            r"<p><strong>\1</strong></p>\n<table>",
            text,
            flags=re.S,
        )
        # As pandoc knows them: a link without a class, the language of a block
        # of code, and a note.
        text = re.sub(r'<a class="[^"]*"', "<a", text)
        text = re.sub(
            r'<div class="highlight-([\w-]+)[^>]*><div class="highlight"><pre>'
            r"(.*?)</pre></div>\s*</div>",
            r'<pre class="\1">\2</pre>',
            text,
            flags=re.S,
        )
        text = re.sub(
            r'<div class="admonition [\w-]+">\s*<p class="admonition-title">(.*?)</p>'
            r"(.*?)</div>",
            r"<blockquote><p><strong>\1</strong></p>\2</blockquote>",
            text,
            flags=re.S,
        )
        text = re.sub(r'href="(?!\w+:)([^"]*)"', self.moved, text)
        text = re.sub(r'src="\.\./images/([^"]+)"', rf'src="{PICTURES}/\1"', text)
        return subprocess.run(
            ["pandoc", "--from", "html-native_divs-native_spans", "--to", "gfm"]
            + ["--wrap", "none"],
            input=text,
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    def listed(self) -> str:
        """The pages, in the order of the guide."""
        return "\n".join(
            f"- [{page['sections'][0]['title']}]({self.address(page['page'])})"
            for page in self.pages
        )


def write(guide: Path, wiki: Path) -> None:
    taken: List[str] = []
    trees = [Tree(guide, lang, taken) for lang in LANGUAGES]
    for old in [*wiki.glob("*.md"), *wiki.glob("images/*")]:
        old.unlink()
    for tree in trees:
        for page, name in tree.names.items():
            others = " · ".join(
                f"[{LANGUAGES[other.lang]}]({other.address(page)})"
                for other in trees
                if other is not tree and page in other.names
            )
            (wiki / f"{name}.md").write_text(f"{others}\n\n{tree.markdown(page)}")
    (wiki / "_Sidebar.md").write_text(
        "\n\n".join(f"**{LANGUAGES[tree.lang]}**\n\n{tree.listed()}" for tree in trees)
        + "\n"
    )
    docs = f"[docs/](https://github.com/{REPOSITORY}/tree/master/docs)"
    (wiki / "_Footer.md").write_text(
        "\n\n".join(f"{SAID[lang]} {docs}." for lang in LANGUAGES) + "\n"
    )
    (wiki / "images").mkdir(exist_ok=True)
    for picture in (guide / "images").iterdir():
        (wiki / "images" / picture.name).write_bytes(picture.read_bytes())


if __name__ == "__main__":
    if len(sys.argv) != 3 or not Path(sys.argv[2], ".git").exists():
        sys.exit("Usage: wiki.py <the guide, built> <a clone of the wiki>")
    write(Path(sys.argv[1]), Path(sys.argv[2]))
