import tempfile
from typing import Any
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.server import app as application
from mariner.server import resins, state
from mariner.tests.logs import expect_warnings


class ResinsTest(TestCase):
    def setUp(self) -> None:
        folder = self.enterContext(tempfile.TemporaryDirectory())
        state.forget()
        self.addCleanup(state.forget)
        self.enterContext(
            patch("mariner.config.get_state_directory", return_value=f"{folder}/s")
        )
        self.enterContext(
            patch.dict(application.app.config, {"WTF_CSRF_ENABLED": False})
        )
        self.let_in = patch("mariner.server.auth.let_in", return_value=True)
        self.let_in.start()
        self.addCleanup(patch.stopall)
        self.client = application.app.test_client()

    def _ask(self, what: str = "", status: int = 200, **given: Any) -> Any:
        response = self.client.post(f"/api/resins{what}", json=given)
        expect(response.status_code).to_equal(status)
        return response.get_json()

    def _shown(self) -> Any:
        return self.client.get("/api/resins").get_json()

    def test_there_is_none_to_begin_with(self) -> None:
        expect(self._shown()).to_equal({"resins": [], "in_vat": None})
        expect(resins.in_vat()).to_equal(None)

    def test_the_first_one_is_in_the_vat_until_another_is(self) -> None:
        self._ask(name=" Grey ", colour="#808080")
        added = self._ask(name="aqua", colour="#00C8C8")
        expect(added).to_equal(
            {
                "resins": [
                    {"name": "aqua", "colour": "#00c8c8"},
                    {"name": "Grey", "colour": "#808080"},
                ],
                "in_vat": "Grey",
            }
        )
        expect(self._ask("/in_vat", name="aqua")["in_vat"]).to_equal("aqua")
        expect(self._shown()["in_vat"]).to_equal("aqua")
        expect(resins.in_vat()).to_equal({"name": "aqua", "colour": "#00c8c8"})
        expect(self._ask("/in_vat", name=None)["in_vat"]).to_equal(None)

    def test_the_same_name_again_changes_the_colour(self) -> None:
        self._ask(name="Grey", colour="#808080")
        changed = self._ask(name="Grey", colour="#606060")
        expect(changed).to_equal(
            {"resins": [{"name": "Grey", "colour": "#606060"}], "in_vat": "Grey"}
        )

    def test_one_removed_is_no_longer_in_the_vat(self) -> None:
        self._ask(name="Grey", colour="#808080")
        self._ask(name="Aqua", colour="#00c8c8")
        expect(self._ask("/remove", name="Aqua")["in_vat"]).to_equal("Grey")
        expect(self._ask("/remove", name="Grey")).to_equal(
            {"resins": [], "in_vat": None}
        )
        gone = self._ask("/remove", 404, name="Grey")
        expect(gone["code"]).to_equal("resin_not_found")
        gone = self._ask("/in_vat", 404, name="Grey")
        expect(gone["code"]).to_equal("resin_not_found")

    def test_what_is_not_a_resin_changes_nothing(self) -> None:
        for given in (
            {},
            {"name": "", "colour": "#808080"},
            {"name": "x" * 61, "colour": "#808080"},
            {"name": "a\nb", "colour": "#808080"},
            {"name": 7, "colour": "#808080"},
            {"name": "Grey"},
            {"name": "Grey", "colour": "grey"},
            {"name": "Grey", "colour": "#8080801"},
            {"name": "Grey", "colour": "#808080\n"},
        ):
            expect(self._ask("", 400, **given)["code"]).to_equal("resin_not_valid")
        for route in ("", "/remove", "/in_vat"):
            response = self.client.post(f"/api/resins{route}", json=[1])
            expect(response.status_code).to_equal(400)
        expect(self._shown()["resins"]).to_equal([])

    def test_no_more_than_so_many(self) -> None:
        with patch.object(resins, "AT_MOST", 1):
            self._ask(name="Grey", colour="#808080")
            expect(self._ask("", 409, name="Aqua", colour="#00c8c8")["code"]).to_equal(
                "resins_full"
            )
            # Its colour can still be changed.
            self._ask(name="Grey", colour="#606060")

    def test_a_record_that_cannot_be_read_is_none(self) -> None:
        expect_warnings(self, "mariner.server.resins")
        self._ask(name="Grey", colour="#808080")
        for kept in (
            b"{",
            b"[]",
            b'{"resins": 7, "in_vat": null}',
            b'{"resins": []}',
            b'{"resins": [{"name": "Grey", "colour": "red"}], "in_vat": "Grey"}',
        ):
            state.write("resins.json", kept)
            expect(self._shown()).to_equal({"resins": [], "in_vat": None})
        state.write("resins.json", b'{"resins": [], "in_vat": ["Grey"]}')
        expect(self._shown()["in_vat"]).to_equal(None)

    def test_out_of_reach_the_vat_is_not_known(self) -> None:
        self._ask(name="Grey", colour="#808080")
        with patch("mariner.server.state.read", side_effect=OSError("away")):
            expect(resins.in_vat()).to_equal(None)
            expect(self.client.get("/api/resins").status_code).to_equal(503)
        with patch("mariner.server.state.write", side_effect=state.WriteFailed("full")):
            self._ask("", 500, name="Aqua", colour="#00c8c8")
        expect(len(self._shown()["resins"])).to_equal(1)

    def test_nothing_is_kept_in_a_makeshift_folder(self) -> None:
        self._ask(name="Grey", colour="#808080")
        with patch("mariner.server.state.is_makeshift", return_value=True):
            expect(resins.in_vat()).to_equal(None)

    def test_it_is_for_who_is_signed_in(self) -> None:
        self.let_in.stop()
        with patch("mariner.server.auth.let_in", return_value=False):
            expect(self.client.get("/api/resins").status_code == 200).to_equal(False)
