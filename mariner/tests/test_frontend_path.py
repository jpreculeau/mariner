import contextlib
import gzip
import tempfile
from pathlib import Path
from unittest import TestCase

from pyexpect import expect
from werkzeug.test import Client
from whitenoise import WhiteNoise

from mariner.server import app


def _page(folder: Path) -> Path:
    """Make *folder* hold a built page."""
    folder.mkdir(parents=True)
    (folder / "index.html").write_text("<html></html>")
    return folder


class FrontendAssetsPathTest(TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        # What an installed copy and a checkout look like, side by side.
        self.prefix = self.root / "venv"
        self.package = self.root / "checkout" / "mariner"
        self.package.mkdir(parents=True)
        self.installed = self.prefix / "dist"
        self.built = self.root / "checkout" / "frontend" / "dist"
        # Where the packages put it, whatever the virtualenv is called.
        self.packaged = self.root / "opt" / "dist"

    def _chosen(self) -> Path:
        return app.choose_frontend_assets_path(self.prefix, self.package, self.packaged)

    def test_the_page_of_the_virtualenv_is_taken_first(self) -> None:
        _page(self.installed)
        _page(self.built)
        expect(self._chosen()).to_equal(self.installed)

    def test_the_page_built_in_the_checkout_is_taken_without_one_installed(
        self,
    ) -> None:
        _page(self.built)
        expect(self._chosen()).to_equal(self.built)

    def test_a_folder_without_a_page_in_it_is_passed_over(self) -> None:
        # An empty folder of the same name, left by a build that failed.
        self.installed.mkdir(parents=True)
        _page(self.built)
        expect(self._chosen()).to_equal(self.built)

    def test_where_no_page_is_found_the_checkout_s_folder_is_named(self) -> None:
        # Where the page will be once built; it is said in the log.
        expect(self._chosen()).to_equal(self.built)

    def test_the_folder_mariner_is_started_from_decides_nothing(self) -> None:
        _page(self.built)
        elsewhere = self.root / "elsewhere"
        decoy = _page(elsewhere / "frontend" / "dist")
        with contextlib.chdir(elsewhere):
            chosen = self._chosen()
        expect(chosen).to_equal(self.built)
        expect(chosen == decoy).to_equal(False)

    def test_the_folder_mariner_is_started_from_is_not_chosen_without_a_page(
        self,
    ) -> None:
        elsewhere = self.root / "elsewhere"
        decoy = _page(elsewhere / "frontend" / "dist")
        with contextlib.chdir(elsewhere):
            chosen = self._chosen()
        expect(chosen == decoy).to_equal(False)
        expect(chosen.is_absolute()).to_equal(True)

    def test_the_folder_of_the_packages_comes_after_the_other_two(self) -> None:
        # The container image keeps its page there, and a virtualenv it
        # is run from may not be the folder it was copied to.
        _page(self.packaged)
        expect(self._chosen()).to_equal(self.packaged)
        _page(self.built)
        expect(self._chosen()).to_equal(self.built)

    def test_the_folder_of_the_packages_is_the_one_they_install_to(self) -> None:
        expect(app.PACKAGED_PAGE_DIRECTORY).to_equal(Path("/opt/venvs/mariner3d/dist"))


class CompressedPageTest(TestCase):
    def test_what_the_build_compressed_is_sent_to_who_accepts_it(self) -> None:
        text = b"console.log('Meepearl');" * 99
        with tempfile.TemporaryDirectory() as folder:
            name = "/assets/index-Q-zpu2Rs.js"
            file = Path(folder + name)
            file.parent.mkdir()
            file.write_bytes(text)
            Path(f"{file}.gz").write_bytes(gzip.compress(text))
            served = WhiteNoise(None, add_headers_function=app.add_static_headers)
            served.add_files(folder)
            client = Client(served)
            small = client.get(name, headers={"Accept-Encoding": "gzip"})
            plain = client.get(name)
        expect(small.headers["Content-Encoding"]).to_equal("gzip")
        expect(gzip.decompress(small.data)).to_equal(text)
        expect(plain.data).to_equal(text)
        for answer in (small, plain):
            expect("immutable" in answer.headers["Cache-Control"]).to_equal(True)
            expect(answer.headers["Vary"]).to_equal("Accept-Encoding")
