"""The guide is in two languages, and what points to it points to this fork.

``docs/conf.py`` builds the English tree and ``docs/fr/conf.py`` the French
one; each fixes its language, and both share one template that puts a link to
the other language at the top of a page. The conf files are run (they only
read the folder); no page is built here.

The READMEs, the pages, the templates of issues, the workflows and the
metadata of the project give the addresses of this fork and of its site, not
those of the project it comes from or of services that are not used. The
original's name stays where it is owed or of use: the first paragraphs and the
credit of the READMEs, the first page of the guide, the list of the printers its
community has confirmed, how its work is taken in (``contributing.rst``), the
licence, the Debian and RPM files that record who wrote what.
"""

import pathlib
import re
import runpy
import tomllib
from typing import Any, Dict, List, Pattern, Tuple
from unittest import TestCase

from pyexpect import expect

from mariner.tests.test_first_steps_docs import DOCS, ROOT

TEMPLATE: pathlib.Path = DOCS / "_templates" / "breadcrumbs.html"
SITE = "https://jpreculeau.github.io/meepearl/"
READMES: List[pathlib.Path] = [ROOT / "README.md", ROOT / "README.fr.md"]
FILES_OF_THE_FORK: List[pathlib.Path] = (
    READMES
    + sorted(DOCS.rglob("*.rst"))
    + [ROOT / "pyproject.toml"]
    + sorted(path for path in (ROOT / ".github").rglob("*") if path.is_file())
)
# Services the project does not use, and the original's badges.
NOT_USED = (
    "mariner.readthedocs.io",
    "readthedocs.org/projects/mariner",
    "codecov.io/gh/mariner3d",
    "amd.mit-license.org",
)
# The original's address: before the first section of each README and in the last
# one (the credit), in the pages below, and in the files it is owed (LICENSE.txt,
# dist/debian/copyright and changelog, the changelog of dist/rpm, the author in
# pyproject.toml, the changelog of the project) none of which is among
# FILES_OF_THE_FORK but pyproject.toml.
THE_ORIGINAL = ("mariner3d/mariner", "luizribeiro")
# Up to these words.
SAY_WHERE_IT_COMES_FROM: Dict[pathlib.Path, str] = {
    folder / page: up_to
    for folder in (DOCS, DOCS / "fr")
    for page, up_to in (
        ("index.rst", "|Screenshot|"),
        ("supported-printers.rst", "- Anycubic Photon"),
    )
}
# And in the section on how its work is taken in, up to the next one.
TAKEN_IN: Pattern[str] = re.compile(
    r"^(Taking in the work of|Reprendre les travaux du) .*?(?=^Documentation$)",
    re.MULTILINE | re.DOTALL,
)


def conf_of(folder: pathlib.Path) -> Dict[str, Any]:
    return runpy.run_path(str(folder / "conf.py"))


def stems(folder: pathlib.Path) -> List[str]:
    return sorted(page.stem for page in folder.glob("*.rst"))


class LanguageOfTheTreesTest(TestCase):
    def test_each_tree_says_its_language(self) -> None:
        expect(conf_of(DOCS)["language"]).to_equal("en")
        expect(conf_of(DOCS / "fr")["language"]).to_equal("fr")

    def test_the_english_tree_leaves_the_french_one_out(self) -> None:
        expect("fr" in conf_of(DOCS)["exclude_patterns"]).to_equal(True)

    def test_the_french_tree_reads_what_it_shares_from_the_folder_above(self) -> None:
        french = conf_of(DOCS / "fr")
        expect("fr" in french["exclude_patterns"]).to_equal(False)
        expect(french["html_static_path"]).to_equal(["../_static"])
        expect(french["templates_path"]).to_equal(["../_templates"])
        # What is not said again is the English tree's.
        expect(french["project"]).to_equal(conf_of(DOCS)["project"])
        expect(french["extensions"]).to_equal(conf_of(DOCS)["extensions"])

    def test_each_tree_tells_the_template_which_pages_the_other_has(self) -> None:
        english = conf_of(DOCS)
        french = conf_of(DOCS / "fr")
        expect(sorted(english["html_context"]["other_language_pages"])).to_equal(
            stems(DOCS / "fr")
        )
        expect(sorted(french["html_context"]["other_language_pages"])).to_equal(
            stems(DOCS)
        )
        # Beside the page: in English the other tree is under fr/, in
        # French the other tree is the folder above.
        expect(english["html_context"]["other_language_dir"]).to_equal("fr/")
        expect(french["html_context"]["other_language_dir"]).to_equal("../")
        expect(english["html_context"]["other_language_name"]).to_equal("Français")
        expect(french["html_context"]["other_language_name"]).to_equal("English")

    def test_the_template_never_links_to_a_page_the_other_tree_lacks(self) -> None:
        text = TEMPLATE.read_text()
        expect(text.startswith('{% extends "!breadcrumbs.html" %}')).to_equal(True)
        # The theme hides this class on a phone, and the link with it.
        expect('class="wy-breadcrumbs-aside"' in text).to_equal(False)
        # The page's own name when the other tree has it, its index when it
        # has not, and a path from the page, never from the site's root.
        expect("pagename in other_language_pages" in text).to_equal(True)
        expect("index.html" in text).to_equal(True)
        expect("pagename.count('/')" in text).to_equal(True)
        expect('href="/' in text).to_equal(False)


class DocsBuildTest(TestCase):
    def test_the_checks_build_both_trees_with_every_warning_an_error(self) -> None:
        lines = (ROOT / ".github" / "workflows" / "ci.yaml").read_text().splitlines()
        build = "sphinx-build -b html -n -W --keep-going"
        builds = [one.strip() for one in lines if "sphinx-build" in one]
        expect(builds).to_equal(
            [
                f"run: {build} docs docs/_build/html",
                f"run: {build} docs/fr docs/_build/html/fr",
            ]
        )


class ContributingPageTest(TestCase):
    text: str = " ".join((DOCS / "contributing.rst").read_text().split())

    def test_the_development_server_finds_mariner_at_the_port_the_page_sets(
        self,
    ) -> None:
        vite = (ROOT / "frontend" / "vite.config.ts").read_text()
        proxied = re.search(r'target: "http://localhost:(\d+)"', vite)
        assert proxied is not None
        expect(
            f"[http] port = {proxied.group(1)} [https] enabled = false" in self.text
        ).to_equal(True)

    def test_the_documentation_is_built_from_the_file_the_workflows_install(
        self,
    ) -> None:
        expect((ROOT / "docs" / "requirements.txt").is_file()).to_equal(True)
        expect("pip install -r docs/requirements.txt" in self.text).to_equal(True)
        python = re.search(
            r'^python = ">=(\d+\.\d+)',
            (ROOT / "pyproject.toml").read_text(),
            re.MULTILINE,
        )
        assert python is not None
        expect(f"Python {python.group(1)} (or newer)" in self.text).to_equal(True)


def parts_of(readme: pathlib.Path) -> Tuple[str, str, str]:
    """What comes before the first section, the sections, and the credit."""
    start, rest = readme.read_text().split("\n## ", 1)
    sections, credit = rest.rsplit("\n## ", 1)
    return start, sections, credit


class ProjectLinksTest(TestCase):
    def test_nothing_points_to_a_service_that_is_not_used(self) -> None:
        for path in FILES_OF_THE_FORK:
            text = path.read_text()
            found = [one for one in NOT_USED if one in text]
            expect((str(path), found)).to_equal((str(path), []))

    def test_the_original_is_named_where_it_is_owed_only(self) -> None:
        for path in FILES_OF_THE_FORK:
            if path.name == "pyproject.toml":
                continue
            text = parts_of(path)[1] if path in READMES else path.read_text()
            if path in SAY_WHERE_IT_COMES_FROM:
                text = text.split(SAY_WHERE_IT_COMES_FROM[path], 1)[1]
            if path.name == "contributing.rst":
                text, taken_out = TAKEN_IN.subn("", text)
                expect(taken_out).to_equal(1)
            found = [one for one in THE_ORIGINAL if one in text]
            expect((str(path), found)).to_equal((str(path), []))

    def test_what_comes_from_mariner_is_told_from_what_is_added(self) -> None:
        for folder, readme, titles in (
            (DOCS, READMES[0], ["What comes from Mariner", "What Meepearl adds"]),
            (
                DOCS / "fr",
                READMES[1],
                ["Ce qui vient de Mariner", "Ce que Meepearl ajoute"],
            ),
        ):
            for path, under in ((readme, "### "), (folder / "index.rst", "")):
                lines = path.read_text().splitlines()
                found = [line for line in lines if line.removeprefix(under) in titles]
                expect(found).to_equal([under + title for title in titles])

    def test_no_page_claims_the_community_of_the_original(self) -> None:
        for path in FILES_OF_THE_FORK:
            text = " ".join(path.read_text().lower().split())
            found = [
                one for one in ("our community", "notre communauté") if one in text
            ]
            expect((str(path), found)).to_equal((str(path), []))

    def test_who_reads_the_first_lines_learns_where_it_comes_from(self) -> None:
        indexes = [path for path in SAY_WHERE_IT_COMES_FROM if path.stem == "index"]
        starts = [parts_of(readme)[0] for readme in READMES]
        starts += [path.read_text().split("|Screenshot|")[0] for path in indexes]
        for start in starts + [parts_of(readme)[2] for readme in READMES]:
            expect("https://github.com/mariner3d/mariner" in start).to_equal(True)
            expect("https://github.com/luizribeiro" in start).to_equal(True)
            expect("Alejandro Mora" in " ".join(start.split())).to_equal(True)
        for readme in READMES:
            credit = parts_of(readme)[2]
            expect("https://github.com/jpreculeau" in credit).to_equal(True)

    def test_the_printers_are_those_the_community_of_mariner_confirmed(self) -> None:
        for folder, said in (
            (
                DOCS,
                "The community of `Mariner <https://github.com/mariner3d/mariner>`_, "
                "on which Meepearl is built, has confirmed that these printers work "
                "with Mariner: ",
            ),
            (
                DOCS / "fr",
                "La communauté de `Mariner <https://github.com/mariner3d/mariner>`_, "
                "sur lequel Meepearl est bâti, a confirmé que ces imprimantes "
                "fonctionnent avec Mariner : ",
            ),
        ):
            page = " ".join((folder / "supported-printers.rst").read_text().split())
            expect(said + "- Anycubic Photon" in page).to_equal(True)

    def test_the_readmes_link_to_pages_that_exist(self) -> None:
        found = 0
        for readme in READMES:
            for language, page in re.findall(
                re.escape(SITE) + r"(fr/)?([\w-]*)", readme.read_text()
            ):
                found += 1
                folder = DOCS / "fr" if language else DOCS
                source = folder / f"{page or 'index'}.rst"
                expect((readme.name, str(source), source.is_file())).to_equal(
                    (readme.name, str(source), True)
                )
        expect(found > 10).to_equal(True)

    def test_the_readmes_point_to_each_other(self) -> None:
        expect("(README.fr.md)" in READMES[0].read_text()).to_equal(True)
        expect("(README.md)" in READMES[1].read_text()).to_equal(True)

    def test_the_project_gives_the_address_of_the_fork_and_of_its_site(self) -> None:
        with open(ROOT / "pyproject.toml", "rb") as handle:
            poetry = tomllib.load(handle)["tool"]["poetry"]
        expect(poetry["homepage"]).to_equal(SITE)
        expect(poetry["documentation"]).to_equal(SITE)
        expect(poetry["repository"]).to_equal("https://github.com/jpreculeau/meepearl")

    def test_a_person_who_files_an_issue_is_sent_to_the_fork_and_its_site(self) -> None:
        config = (ROOT / ".github" / "ISSUE_TEMPLATE" / "config.yml").read_text()
        expect("mariner3d/mariner" in config).to_equal(False)
        # The fork has no discussions: a link to them would lead nowhere.
        expect("/discussions" in config).to_equal(False)
        expect(SITE + "troubleshooting.html" in config).to_equal(True)

    def test_there_is_no_file_for_a_host_the_project_does_not_use(self) -> None:
        expect((ROOT / ".readthedocs.yaml").exists()).to_equal(False)
