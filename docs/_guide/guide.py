"""The builder ``guide``: the pages as plain HTML, and what they hold.

Each page is a document of its own, without a script, a style or anything from
elsewhere. ``contents.json`` lists the pages in the order of the guide, each
with its sections: where they are, their titles and their words, so that they
can be listed and searched without reading every page.

A line of the table of the errors is given its code as its place
(``errors.html#error-wrong_password``): the same in every language, unlike
what Sphinx makes of a title.
"""

import html
import json
import shutil
from pathlib import Path

from docutils import nodes
from docutils.nodes import make_id
from sphinx.builders.html import StandaloneHTMLBuilder
from sphinx.errors import ExtensionError

PAGE = """<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{title}</title>
</head>
<body>
<main data-guide="{name}">
{body}
</main>
</body>
</html>
"""


def place_what_is_told(app, doctree):
    """Give each rubric a place, and each line of the errors its codes."""
    for rubric in doctree.findall(nodes.rubric):
        if not rubric["ids"]:
            doctree.set_id(rubric, suggested_prefix=make_id(rubric.astext()))
    for link in list(doctree.findall(nodes.reference)):
        # The beginning of an address, given as an example, leads nowhere.
        if link.get("refuri") in ("http://", "https://"):
            link.replace_self(link.children)
    if app.env.docname != "errors":
        return
    for row in doctree.findall(nodes.row):
        cells = list(row.findall(nodes.entry))
        if len(cells) < 2:
            continue
        for code in cells[1].findall(nodes.literal):
            row["ids"].append(f"error-{code.astext()}")


def words_of(node):
    """The text of *node*, that of the sections within it left out."""
    parts = []
    for child in node.children:
        if isinstance(child, nodes.section):
            continue
        if isinstance(child, nodes.Text):
            parts.append(child.astext())
        else:
            parts.append(words_of(child))
            if not isinstance(child, nodes.Inline):
                parts.append(" ")
    return "".join(parts)


class GuideBuilder(StandaloneHTMLBuilder):
    name = "guide"
    search = False
    copysource = False

    def copy_assets(self):
        """Nothing of a theme: only the pictures of the pages (`finish`)."""

    def handle_page(self, pagename, addctx, *args, **kwargs):
        # One folder for all: a picture of a screen has its language in its name.
        body = addctx["body"].replace('src="_images/', 'src="../images/')
        if '"_images/' in body:
            raise ExtensionError(f"{pagename} leads to a picture that is not there")
        text = PAGE.format(
            lang=self.config.language,
            name=html.escape(pagename),
            title=addctx["title"],
            body=body,
        )
        Path(self.outdir, f"{pagename}.html").write_text(text, encoding="utf-8")

    def contents(self):
        """The pages in the order of the guide, the first page first."""
        pages = []
        for name in self.env.toctree_includes.get(self.config.root_doc, []):
            pages.append(name)
        return [self.page(name) for name in [self.config.root_doc, *pages]]

    def page(self, name):
        sections = []
        for section in self.env.get_doctree(name).findall(nodes.section):
            title = section.next_node(nodes.title)
            sections.append((section["ids"], title.astext(), []))
            for child in section.children:
                if isinstance(child, nodes.rubric):
                    # A title of its own, for who looks for something.
                    sections.append((child["ids"], child.astext(), []))
                if not isinstance(child, nodes.section):
                    sections[-1][2].append(words_of(child))
        return {
            "page": name,
            "sections": [
                {"ids": ids, "title": title, "words": " ".join(" ".join(words).split())}
                for ids, title, words in sections
            ],
        }

    def finish(self):
        pictures = Path(self.outdir).parent / "images"
        pictures.mkdir(exist_ok=True)
        for source, name in self.images.items():
            shutil.copyfile(Path(self.srcdir, source), pictures / name)
        Path(self.outdir, "contents.json").write_text(
            json.dumps(self.contents(), ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )


def setup(app):
    app.add_builder(GuideBuilder)
    app.connect("doctree-read", place_what_is_told)
    return {"parallel_read_safe": True}
