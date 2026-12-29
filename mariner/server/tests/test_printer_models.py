import json
import tempfile
import threading
from typing import Any, Callable, Dict, List, Tuple
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner import config
from mariner.server import app as application
from mariner.server import auth, printer_models, profiles, settings, state
from mariner.tests.logs import expect_warnings


def a_model(**changes: Any) -> Dict[str, Any]:
    return {
        "brand": "Maker",
        "model": "One",
        "resolution": "3840x2400",
        "xyz_size": "192x120.5x200",
        **changes,
    }


class OrderTest(TestCase):
    def test_a_brand_then_a_model_with_numbers_as_numbers(self) -> None:
        given = [
            ("maker", "Mars 10"),
            ("Zed", "A"),
            ("Maker", "Mars 9 Pro"),
            ("Maker", "mars 9"),
            ("Maker", "8K"),
            ("Another", "Z"),
        ]
        found = profiles.in_order([a_model(brand=b, model=m) for b, m in given])
        expect([(one["brand"], one["model"]) for one in found]).to_equal(
            [
                ("Another", "Z"),
                ("Maker", "8K"),
                ("Maker", "mars 9"),
                ("Maker", "Mars 9 Pro"),
                ("maker", "Mars 10"),
                ("Zed", "A"),
            ]
        )


class PrinterModelsTest(TestCase):
    def setUp(self) -> None:
        expect_warnings(
            self,
            "mariner.server.settings",
            "mariner.server.state",
            "mariner.server.printer_models",
        )
        folder = self.enterContext(tempfile.TemporaryDirectory())
        state.forget()
        self.addCleanup(state.forget)
        self.enterContext(
            patch("mariner.config.get_state_directory", return_value=f"{folder}/s")
        )
        self.file: Dict[str, Any] = {}
        self.enterContext(
            patch("mariner.config._get_config", side_effect=lambda: self.file)
        )
        self.addCleanup(lambda: setattr(config, "overrides", {}))
        config.overrides = {}
        self.enterContext(
            patch.dict(application.app.config, {"WTF_CSRF_ENABLED": False})
        )
        self.let_in = patch("mariner.server.auth.let_in", return_value=True)
        self.let_in.start()
        self.addCleanup(patch.stopall)
        self.client = application.app.test_client()

    def _add(self, profile: Any, was: Any = None) -> Tuple[int, Dict[str, Any]]:
        asked = {"profile": profile, "was": was}
        answer = self.client.post("/api/profiles/added", json=asked)
        return answer.status_code, answer.get_json()

    def _remove(self, brand: Any, model: Any) -> Tuple[int, Dict[str, Any]]:
        answer = self.client.post(
            "/api/profiles/added/remove", json={"brand": brand, "model": model}
        )
        return answer.status_code, answer.get_json()

    def _added(self) -> List[str]:
        found = self.client.get("/api/profiles").get_json()["added"]
        return [one["model"] for one in found]

    def _use(self, profile: Any) -> None:
        answer = self.client.post("/api/settings", json={"printer_profile": profile})
        expect(answer.status_code).to_equal(200)

    def test_what_is_added_is_offered_among_the_others(self) -> None:
        status, told = self._add(a_model(vat_ml=300))
        expect(status).to_equal(200)
        # As it is kept, for the page to use it.
        expect(told.pop("profile")).to_equal(a_model(vat_ml=300.0))
        expect(told["added"]).to_equal([a_model(vat_ml=300.0)])
        expect(told["profiles"]).to_equal(
            profiles.in_order(profiles.shipped() + told["added"])
        )
        # Kept: read again from the file.
        expect(self.client.get("/api/profiles").get_json()).to_equal(told)

    def test_the_field_that_is_wrong_is_said(self) -> None:
        for field, wrong in {
            "brand": "",
            "model": "a\nb",
            "resolution": "wide",
            "xyz_size": "0x1x1",
            "vat_ml": -1,
        }.items():
            with self.subTest(field=field):
                status, told = self._add(a_model(**{field: wrong}))
                expect((status, told["code"], told["field"])).to_equal(
                    (400, "profile_not_valid", field)
                )
        for wrong in (None, [], "x", a_model(more=1)):
            status, told = self._add(wrong)
            expect((status, told["field"])).to_equal((400, None))
        answer = self.client.post("/api/profiles/added", data="x")
        expect(answer.status_code).to_equal(400)
        for was in ("One", {"brand": "Maker"}, {"brand": 1, "model": "One"}):
            expect(self._add(a_model(), was)[0]).to_equal(400)
        expect(self._added()).to_equal([])

    def test_there_is_one_of_each(self) -> None:
        self._add(a_model())
        # The same again is no error: nothing is left to do.
        expect(self._add(a_model())[1]["profile"]).to_equal(a_model())
        for other in (
            a_model(vat_ml=100),
            a_model(brand="MAKER", model=" one "),
            a_model(brand="Maker", model="One", vat_ml=5),
            {**profiles.shipped()[0], "vat_ml": 1},
        ):
            status, told = self._add(other)
            expect((status, told["code"])).to_equal((409, "profile_exists"))
        expect(self._added()).to_equal(["One"])
        # One that comes with Meepearl is not kept a second time.
        expect(self._add(profiles.shipped()[0])[0]).to_equal(200)
        expect(self._added()).to_equal(["One"])

    def test_one_is_changed(self) -> None:
        self._add(a_model())
        self._add(a_model(model="Two"))
        was = {"brand": "maker", "model": "ONE"}
        expect(self._add(a_model(vat_ml=100), was)[0]).to_equal(200)
        expect(self._add(a_model(model="Three"), was)[0]).to_equal(200)
        expect(self._added()).to_equal(["Three", "Two"])
        status, told = self._add(a_model(model="Four"), was)
        expect((status, told["code"])).to_equal((404, "profile_not_found"))
        was = {"brand": "Maker", "model": "Two"}
        for taken in (a_model(model="Three"), profiles.shipped()[0]):
            expect(self._add(taken, was)[0]).to_equal(409)
        expect(self._added()).to_equal(["Three", "Two"])

    def test_one_that_comes_with_mariner_changed_is_offered_in_its_place(self) -> None:
        one = profiles.shipped()[0]
        expect(self._remove(one["brand"], one["model"])[0]).to_equal(404)
        self._use(one)
        mine = {**one, "vat_ml": 300.0}
        status, told = self._add(mine, one)
        expect((status, told["added"])).to_equal((200, [mine]))
        expect(len(told["profiles"])).to_equal(len(profiles.shipped()))
        expect(one in told["profiles"]).to_equal(False)
        expect(one in profiles.shipped()).to_equal(True)
        expect(config.get_printer_profile()).to_equal(mine)
        # Removed, or changed back, it is the one that comes with Meepearl.
        told = self._remove(one["brand"], one["model"])[1]
        expect((told["added"], one in told["profiles"])).to_equal(([], True))
        expect(config.get_printer_profile()).to_equal(one)
        self._add(mine, one)
        expect(self._add(one, one)[1]["added"]).to_equal([])
        expect(config.get_printer_profile()).to_equal(one)

    def test_the_one_in_use_follows(self) -> None:
        self._add(a_model())
        self._add(a_model(model="Two"))
        self._use(a_model())
        self._add(a_model(model="Two", vat_ml=9), {"brand": "Maker", "model": "Two"})
        expect(config.get_printer_profile()).to_equal(a_model())
        changed = a_model(model="Three", resolution="100x100")
        self._add(changed, a_model())
        expect(config.get_printer_profile()).to_equal(changed)
        expect(self._remove("Maker", "Two")[0]).to_equal(200)
        expect(config.get_printer_profile()).to_equal(changed)
        expect(self._remove("maker", "three")[0]).to_equal(200)
        expect(config.get_printer_profile()).to_equal(None)
        expect(self._added()).to_equal([])
        expect(self._remove("Maker", "Three")[1]["code"]).to_equal("profile_not_found")
        expect(self._remove(None, "Three")[1]["field"]).to_equal("brand")

    def test_names_that_differ_by_their_spaces_are_one(self) -> None:
        self._add(a_model(model="Mars 9"))
        expect(self._add(a_model(model="Mars  9", vat_ml=5))[0]).to_equal(409)

    def test_the_one_in_use_that_was_never_added_can_be_changed(self) -> None:
        # From a file, before what came from one was added.
        self._use(a_model())
        changed = a_model(vat_ml=300.0)
        expect(self._add(changed, a_model())[1]["added"]).to_equal([changed])
        expect(config.get_printer_profile()).to_equal(changed)

    def test_the_list_and_the_one_in_use_change_together_or_not_at_all(self) -> None:
        self._add(a_model())
        self._use(a_model())
        write: Callable[..., None] = state.write
        full: str
        for full in ("printer_models.json", "settings.json"):

            def fails(name: str, *more: Any) -> None:
                if name == full:
                    raise state.WriteFailed("full")
                write(name, *more)

            with self.subTest(full=full), patch("mariner.server.state.write", fails):
                expect(self._add(a_model(model="Two"), a_model())[0]).to_equal(500)
                expect(self._remove("Maker", "One")[0]).to_equal(500)
            settings.apply()
            expect(self._added()).to_equal(["One"])
            expect(config.get_printer_profile()).to_equal(a_model())

    def test_one_change_waits_for_the_other(self) -> None:
        asked = threading.Thread(target=self._add, args=(a_model(),))
        with printer_models._change_lock:
            asked.start()
            asked.join(0.2)
            expect(asked.is_alive()).to_equal(True)
            expect(self._added()).to_equal([])
        asked.join(5)
        expect(self._added()).to_equal(["One"])

    def test_only_so_many_are_kept(self) -> None:
        with patch("mariner.server.printer_models.ADDED_AT_MOST", 2):
            self._add(a_model())
            self._add(a_model(model="Two"))
            status, told = self._add(a_model(model="Three"))
            expect((status, told["code"])).to_equal((409, "profiles_full"))
            # Changed, there are no more of them.
            expect(self._add(a_model(vat_ml=5), a_model())[0]).to_equal(200)

    def test_one_that_mariner_comes_to_know_is_offered_once(self) -> None:
        self._add(a_model())
        with patch(
            "mariner.server.profiles.shipped", return_value=[a_model(vat_ml=1.0)]
        ):
            told = self.client.get("/api/profiles").get_json()
        expect(told["profiles"]).to_equal([a_model()])

    def test_what_cannot_be_read_is_passed_over(self) -> None:
        for held, left in (
            (b"x", []),
            (b"{}", []),
            (b"[" * 100_000, []),
            (json.dumps([a_model(), {"brand": 1}, 3]).encode(), ["One"]),
        ):
            with state.keeping():
                state.write("printer_models.json", held)
            expect(self._added()).to_equal(left)

    def test_a_folder_out_of_reach_is_said(self) -> None:
        with patch("mariner.server.state.read", side_effect=OSError("gone")):
            expect(self.client.get("/api/profiles").status_code).to_equal(503)
            expect(self._add(a_model())[0]).to_equal(503)
        with patch("mariner.server.state.write", side_effect=state.WriteFailed("full")):
            expect(self._add(a_model())[0]).to_equal(500)
        expect(self._added()).to_equal([])

    def test_nobody_adds_or_removes_without_signing_in(self) -> None:
        self.let_in.stop()
        auth.forget_attempts()
        for path in ("/api/profiles/added", "/api/profiles/added/remove"):
            answer = self.client.post(path, json={"profile": a_model()})
            expect(answer.status_code in (401, 503)).to_equal(True)
        self.let_in.start()
        expect(self._added()).to_equal([])

    def _asks(self) -> bool:
        told = self.client.get("/api/settings").get_json()
        return bool(told["ask_which_printer"])

    def test_which_printer_this_is_is_asked_until_known_or_put_off(self) -> None:
        expect(self._asks()).to_equal(True)
        self._use(a_model())
        expect(self._asks()).to_equal(False)
        self._use(None)
        expect(self._asks()).to_equal(True)
        answer = self.client.post("/api/settings", json={"printer_later": True})
        expect(answer.get_json()["ask_which_printer"]).to_equal(False)
        settings.apply()
        expect(self._asks()).to_equal(False)
        expect(printer_models.ADDED_AT_MOST >= 10).to_equal(True)
