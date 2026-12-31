import gzip
import io
import pathlib
import shutil
import tempfile
import threading
from typing import Callable
from unittest import TestCase
from unittest.mock import patch

import png
from pyexpect import expect

from mariner.file_formats.layers import UnreadableLayers
from mariner.server import app as application
from mariner.server import layer_picture

HERE: pathlib.Path = pathlib.Path(__file__).parents[2] / "file_formats" / "tests"


class LayerPictureTest(TestCase):
    def setUp(self) -> None:
        self.folder = pathlib.Path(
            self.enterContext(tempfile.TemporaryDirectory())
        ).resolve()
        self.path = self.folder / "a.ctb"
        shutil.copy(HERE / "stairs.ctb", self.path)
        self.now = 100.0
        self.took = 1.0
        self.enterContext(
            patch(
                "mariner.server.layer_picture.time.monotonic",
                side_effect=lambda: self.now,
            )
        )
        real: Callable[..., bytes] = layer_picture._drawn

        def drawn(*given: object) -> bytes:
            self.now += self.took
            return real(*given)  # type: ignore[arg-type]

        self.drawn = self.enterContext(
            patch("mariner.server.layer_picture._drawn", side_effect=drawn)
        )
        layer_picture.forget()
        self.addCleanup(layer_picture.forget)
        self.enterContext(
            patch("mariner.config.get_files_directory", return_value=self.folder)
        )
        self.enterContext(patch("mariner.server.auth.let_in", return_value=True))
        self.client = application.app.test_client()

    def test_it_is_a_small_picture_of_the_layer(self) -> None:
        width, height, rows, _ = png.Reader(
            bytes=layer_picture.draw(self.path, 0)
        ).read()
        expect(max(width, height) <= layer_picture.SIDE).to_equal(True)
        lit = sum(1 for row in rows for light in row if light)
        expect(0 < lit < width * height).to_equal(True)

    def test_the_same_layer_is_drawn_once(self) -> None:
        first = layer_picture.draw(self.path, 3)
        expect(layer_picture.draw(self.path, 3)).to_equal(first)
        expect(self.drawn.call_count).to_equal(1)

    def test_another_file_of_the_same_name_is_drawn_again(self) -> None:
        first = layer_picture.draw(self.path, 6)
        shutil.copy(HERE / "bolts.ctb", self.path)
        self.now += 60
        self.assertNotEqual(layer_picture.draw(self.path, 6), first)

    def test_it_rests_four_times_as_long_as_it_took(self) -> None:
        layer_picture.draw(self.path, 1)
        self.now += 3.9
        with self.assertRaises(layer_picture.Later):
            layer_picture.draw(self.path, 2)
        self.now += 0.2
        layer_picture.draw(self.path, 2)

    def test_it_rests_after_a_layer_that_cannot_be_drawn_too(self) -> None:
        with self.assertRaises(IndexError):
            layer_picture.draw(self.path, 400)
        with self.assertRaises(layer_picture.Later):
            layer_picture.draw(self.path, 1)

    def test_one_is_drawn_at_a_time(self) -> None:
        begun: threading.Event = threading.Event()
        finish: threading.Event = threading.Event()

        def drawn(*_: object) -> bytes:
            begun.set()
            finish.wait(10)
            return b"png"

        self.drawn.side_effect = drawn
        first = threading.Thread(target=layer_picture.draw, args=(self.path, 1))
        first.start()
        self.addCleanup(first.join)
        self.addCleanup(finish.set)
        begun.wait(10)
        with self.assertRaises(layer_picture.Later):
            layer_picture.draw(self.path, 1)

    # -- as the page asks for it ---------------------------------------------

    def _asked(self, **query: object) -> tuple:  # type: ignore[type-arg]
        said = self.client.get("/api/layer_picture", query_string=query)
        code = said.get_json()["code"] if said.is_json else None
        return said.status_code, code or said.content_type

    def test_the_first_layer_is_number_one(self) -> None:
        said = self.client.get("/api/layer_picture?filename=a.ctb&layer=1")
        expect(said.content_type).to_equal("image/png")
        expect(said.headers["Cache-Control"]).to_equal("no-store")
        expect(png.Reader(file=io.BytesIO(said.data)).read()[0] > 0).to_equal(True)
        expect(self.drawn.call_args.args[2]).to_equal(0)

    def test_a_layer_of_a_goo_file(self) -> None:
        made = gzip.decompress((HERE / "bolts.goo.gz").read_bytes())
        (self.folder / "b.goo").write_bytes(made)
        shutil.copy(HERE / "bolts.ctb", self.path)
        told = self.client.get("/api/layer_picture?filename=b.goo&layer=30")
        self.now += 60
        same = self.client.get("/api/layer_picture?filename=a.ctb&layer=30")
        expect((told.status_code, told.data == same.data)).to_equal((200, True))

    def test_it_says_to_ask_later(self) -> None:
        self._asked(filename="a.ctb", layer=1)
        expect(self._asked(filename="a.ctb", layer=2)).to_equal((503, "layer_later"))

    def test_what_cannot_be_shown(self) -> None:
        shutil.copy(HERE / "stairs.fdg", self.folder / "a.fdg")
        (self.folder / "bad.ctb").write_bytes(b"nothing")
        (self.folder / "note.txt").write_bytes(b"nothing")
        for query in (
            {"filename": "a.ctb", "layer": 401},
            {"filename": "a.fdg", "layer": 1},
            {"filename": "bad.ctb", "layer": 1},
            {"filename": "note.txt", "layer": 1},
        ):
            self.now += 60
            with self.subTest(query):
                with self.assertNoLogs("mariner", "INFO"):
                    found = self._asked(**query)
                expect(found).to_equal((404, "layer_not_shown"))
        self.now += 60
        self.drawn.side_effect = UnreadableLayers("a layer holds too much")
        expect(self._asked(filename="a.ctb", layer=1)).to_equal(
            (404, "layer_not_shown")
        )

    def test_what_makes_no_sense(self) -> None:
        for query in (
            {"filename": "a.ctb"},
            {"filename": "a.ctb", "layer": 0},
            {"filename": "a.ctb", "layer": "x"},
            {"filename": "gone.ctb", "layer": 1},
            {"filename": "../a.ctb", "layer": 1},
            {"layer": 1},
        ):
            with self.subTest(query):
                expect(self._asked(**query)[0]).to_equal(400)
        expect(self.drawn.call_count).to_equal(0)
