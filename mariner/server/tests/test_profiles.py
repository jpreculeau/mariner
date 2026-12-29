import dataclasses
import pathlib
import tempfile
from typing import Any, Dict
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner import config
from mariner.file_formats.ctb import CTBFile
from mariner.server import app as application, auth, profiles, settings, state
from mariner.server.fit import misfit, vat_exceeded
from mariner.tests.logs import expect_warnings

_STAIRS: pathlib.Path = (
    pathlib.Path(__file__).parents[2] / "file_formats" / "tests" / "stairs.ctb"
)

WRITTEN = b"""
brand = "Maker"
model = "One"
resolution = "3840x2400"
xyz_size = "192x120.5x200"
vat_ml = 300
sources = ["https://maker.example/one"]
"""


def a_profile(**changes: Any) -> Dict[str, Any]:
    given = {**profiles.read(WRITTEN), **changes}
    return {name: value for name, value in given.items() if value != "left out"}


class ReadTest(TestCase):
    def _refused(self, raw: bytes) -> str:
        with self.assertRaises(profiles.NotAProfile) as caught:
            profiles.read(raw)
        return str(caught.exception)

    def test_a_file_is_read(self) -> None:
        expect(profiles.read(WRITTEN)).to_equal(
            {
                "brand": "Maker",
                "model": "One",
                "resolution": "3840x2400",
                "xyz_size": "192x120.5x200",
                "vat_ml": 300.0,
                "sources": ["https://maker.example/one"],
            }
        )
        expect(profiles.read(b"\xef\xbb\xbf" + WRITTEN)["model"]).to_equal("One")

    def test_a_name_copied_from_a_page_is_taken(self) -> None:
        profile = profiles.checked(a_profile(model=" Sonic\u00a04K\u00a0"))
        expect(profile["model"]).to_equal("Sonic 4K")

    def test_the_vat_and_the_sources_may_be_left_out(self) -> None:
        profile = profiles.checked(a_profile(vat_ml="left out", sources="left out"))
        expect(sorted(profile)).to_equal(["brand", "model", "resolution", "xyz_size"])

    def test_what_the_printer_has_of_its_own(self) -> None:
        profile = profiles.checked(a_profile(built_in=["light", "heater", "light"]))
        expect(profile["built_in"]).to_equal(["heater", "light"])
        expect("built_in" in profiles.checked(a_profile(built_in=[]))).to_equal(False)
        for wrong in (["vat"], "heater", [["fan"]], {"fan": 1}):
            with self.assertRaisesRegex(profiles.NotAProfile, "built_in is a list"):
                profiles.checked(a_profile(built_in=wrong))

    def test_the_others_may_not(self) -> None:
        for name in ("brand", "model", "resolution", "xyz_size"):
            with self.assertRaisesRegex(profiles.NotAProfile, f"{name} is missing"):
                profiles.checked(a_profile(**{name: "left out"}))

    def test_a_setting_of_mariner_is_not_taken_from_a_file(self) -> None:
        for more in (b'files_directory = "/"', b"[http]\nport = 1", b"[sdcp]"):
            expect(self._refused(WRITTEN + more)).to_equal(
                "it has a field that is not one of a profile"
            )

    def test_what_is_not_a_profile_is_refused(self) -> None:
        for raw in (
            b"",
            b"not a profile",
            b"\xff\xfe",
            b"a = " + b"[" * 5000,
            WRITTEN + b'brand = "Twice"',
        ):
            self._refused(raw)
        expect(self._refused(WRITTEN + b"#" * 8192)).to_equal(
            "the file is too large for a profile"
        )

    def test_each_field_is_within_its_bounds(self) -> None:
        address = "https://maker.example/"
        for name, wrong in {
            "brand": ("", " ", 3, None, "a" * 65, "a\nb", "a\u202eb", "a\x00"),
            "model": ("", ["One"], "a\u200bb"),
            "resolution": (
                "",
                3840,
                "3840",
                "0x2400",
                "3840x0",
                "100001x1",
                "3840x2400x1",
                "3840x2400\n",
                "٣x٣",
                "-1x5",
            ),
            "xyz_size": (
                "",
                "192x120",
                "0x120x200",
                "192x120x5001",
                "1e3x1x1",
                "nanx1x1",
                "192x120x200\n",
            ),
            "vat_ml": (0, -1, True, "300", float("nan"), float("inf"), 100001, 10**400),
            "sources": (
                address,
                [address] * 9,
                [address + "a" * 300],
                ["http://maker.example/"],
                ["javascript:alert(1)"],
                [address + " x"],
                [3],
            ),
        }.items():
            for value in wrong:
                with self.subTest(name=name, value=str(value)[:40]):
                    with self.assertRaises(profiles.NotAProfile):
                        profiles.checked(a_profile(**{name: value}))


class ShippedTest(TestCase):
    def test_every_one_is_a_profile_that_says_where_it_comes_from(self) -> None:
        files = sorted(profiles._SHIPPED.glob("*"))
        expect(len(files) > 0).to_equal(True)
        for path in files:
            with self.subTest(path=path.name):
                profile = profiles.read(path.read_bytes())
                expect(len(profile["sources"]) > 0).to_equal(True)
                expect(path.name).to_equal(
                    f"{profile['brand']}-{profile['model']}.toml".lower().replace(
                        " ", "-"
                    )
                )

    def test_the_saturn_s_is_one_of_them(self) -> None:
        names = [(p["brand"], p["model"]) for p in profiles.shipped()]
        expect(("ELEGOO", "Saturn S") in names).to_equal(True)
        expect(len(set(names))).to_equal(len(names))

    def test_the_vat_is_given_for_the_saturn_s_alone(self) -> None:
        given = {p["model"]: p["vat_ml"] for p in profiles.shipped() if "vat_ml" in p}
        expect(given).to_equal({"Saturn S": 500})


class ProfilesTest(TestCase):
    def setUp(self) -> None:
        expect_warnings(self, "mariner.server.settings", "mariner.server.state")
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
        let_in = patch("mariner.server.auth.let_in", return_value=True)
        let_in.start()
        self.addCleanup(patch.stopall)
        self.client = application.app.test_client()

    def _choose(self, profile: Any) -> Any:
        return self.client.post("/api/settings", json={"printer_profile": profile})

    def test_the_one_chosen_tells_which_printer_this_is(self) -> None:
        answer = self._choose(a_profile())
        expect(answer.status_code).to_equal(200)
        expect(answer.get_json()["settings"]["printer_profile"]).to_equal(a_profile())
        expect(answer.get_json()["restart_needed"]).to_equal(False)
        # Read again from what is kept.
        config.overrides = {}
        settings.apply()
        expect(
            (
                config.get_sdcp_brand_name(),
                config.get_sdcp_machine_name(),
                config.get_sdcp_internal_machine_name(),
                config.get_sdcp_resolution(),
                config.get_sdcp_xyz_size(),
                config.get_vat_ml(),
            )
        ).to_equal(("Maker", "One", "One", "3840x2400", "192x120.5x200", 300.0))

    def test_it_comes_before_the_configuration_file(self) -> None:
        self.file = {"sdcp": {"brand_name": "File", "resolution": "1x1"}}
        self._choose(a_profile())
        expect(config.get_sdcp_brand_name()).to_equal("Maker")
        expect(config.get_sdcp_resolution()).to_equal("3840x2400")
        # Taken away, the file is what counts again.
        expect(self._choose(None).status_code).to_equal(200)
        expect(config.get_sdcp_brand_name()).to_equal("File")
        expect(config.get_sdcp_resolution()).to_equal("1x1")
        expect(config.get_sdcp_xyz_size()).to_equal("")
        expect(config.get_vat_ml()).to_equal(None)

    def test_one_that_is_not_valid_changes_nothing(self) -> None:
        self._choose(a_profile())
        for wrong in ("One", {}, a_profile(resolution="wide")):
            answer = self._choose(wrong)
            expect(answer.status_code).to_equal(400)
            expect(answer.get_json()["code"]).to_equal("setting_not_valid")
        expect(config.get_printer_profile()).to_equal(a_profile())

    def test_files_for_another_printer_are_told_before_any_print(self) -> None:
        sliced = CTBFile.read(_STAIRS)
        with patch("mariner.server.fit.recorder", return_value=None):
            expect(misfit(sliced)).to_equal(None)
            self._choose(a_profile())
            found = misfit(sliced)
            assert found is not None
            expect(found["printer"]).to_equal([3840, 2400])
            self._choose(a_profile(resolution="1440x2560", xyz_size="68x121x150"))
            expect(misfit(sliced)).to_equal(None)

    def test_a_file_that_takes_more_than_the_vat_holds_is_told(self) -> None:
        sliced = CTBFile.read(_STAIRS)
        self._choose(a_profile())
        for volume_ml, told in ((299.0, None), (300.0, None), (300.5, 300.0)):
            with patch(
                "mariner.server.api._read_or_refuse",
                return_value=dataclasses.replace(sliced, volume_ml=volume_ml),
            ), patch("mariner.config.get_files_directory", return_value=_STAIRS.parent):
                url = f"/api/file_details?filename={_STAIRS.name}"
                answer = self.client.get(url).get_json()
            expect(answer["vat_ml"]).to_equal(told)

    def test_nothing_is_told_of_a_vat_that_is_not_known(self) -> None:
        thirsty = dataclasses.replace(CTBFile.read(_STAIRS), volume_ml=5000.0)
        expect(vat_exceeded(thirsty)).to_equal(None)
        self._choose(a_profile(vat_ml="left out"))
        expect(vat_exceeded(thirsty)).to_equal(None)
        self._choose(a_profile())
        silent = dataclasses.replace(thirsty, volume_ml=0.0)
        expect(vat_exceeded(silent)).to_equal(None)

    def test_a_file_is_shown_before_anything_is_changed(self) -> None:
        answer = self.client.post("/api/profiles/read", data=WRITTEN)
        expect(answer.get_json()).to_equal({"profile": a_profile()})
        expect(config.get_printer_profile()).to_equal(None)
        for wrong in (b"", b"x", WRITTEN + b"#" * 9000):
            answer = self.client.post("/api/profiles/read", data=wrong)
            expect(answer.status_code).to_equal(400)
            expect(answer.get_json()["code"]).to_equal("profile_not_valid")

    def test_the_one_chosen_is_exported_as_it_can_be_imported(self) -> None:
        answer = self.client.get("/api/profiles/chosen.toml")
        expect(answer.status_code).to_equal(404)
        expect(answer.get_json()["code"]).to_equal("profile_not_chosen")
        for changes, name in (
            ({}, "maker-one.toml"),
            ({"brand": 'É"\\x41', "model": "['''"}, "x41.toml"),
            ({"brand": "Maker", "model": "\U0001f600"}, "maker.toml"),
            ({"brand": "é", "model": "è", "vat_ml": "left out"}, "printer.toml"),
        ):
            with self.subTest(name=name):
                expect(self._choose(a_profile(**changes)).status_code).to_equal(200)
                answer = self.client.get("/api/profiles/chosen.toml")
                expect(answer.headers["Content-Disposition"]).to_equal(
                    f'attachment; filename="{name}"'
                )
                expect(profiles.read(answer.data)).to_equal(a_profile(**changes))

    def test_those_shipped_are_listed(self) -> None:
        listed = self.client.get("/api/profiles").get_json()["profiles"]
        expect(listed).to_equal(profiles.shipped())

    def test_nobody_reaches_them_without_signing_in(self) -> None:
        patch.stopall()
        auth.forget_attempts()
        with patch("mariner.config.get_state_directory", return_value="/nonexistent"):
            state.forget()
            for ask in (
                lambda: self.client.get("/api/profiles"),
                lambda: self.client.get("/api/profiles/chosen.toml"),
                lambda: self.client.post("/api/profiles/read", data=WRITTEN),
            ):
                expect(ask().status_code in (401, 503)).to_equal(True)
