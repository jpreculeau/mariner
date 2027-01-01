import copy
import json
import logging
import socket
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional
from unittest import TestCase
from unittest.mock import Mock, patch

from pyexpect import expect

from mariner import config
from mariner.printer import PrinterState, PrintStatus
from mariner.server import (
    backup,
    cameras,
    early,
    growth,
    heating,
    home_assistant,
    mqtt,
    plate,
    printer_access,
    printer_models,
    robots,
    sending,
    settings,
    state,
    timelapse,
    waiting,
)
from mariner.server.app import app
from mariner.server.providers.sdcp import history
from mariner.server.tests.running import run_checked
from mariner.tests import REAL_DEFAULT_PATH
from mariner.tests.logs import expect_warnings, messages

SECRETS = {
    "token": "tokenThatIsSecret",
    "mqtt": "brokerPasswordThatIsSecret",
    "robot": "robotKeyThatIsSecret",
    "printer": "printerPasswordThatIsSecret",
    "camera": "cameraPasswordThatIsSecret",
}
# What else is kept, and is not for a backup.
OTHERS = (
    "session.key",
    "password.json",
    "passkeys.json",
    "totp.json",
    "app-keys.json",
    "homekit.json",
    "homekit-keys.json",
    "journal.json",
    "update-answer",
)
PROFILE = {
    "brand": "Forge",
    "model": "One",
    "resolution": "2560x1620",
    "xyz_size": "130x80x165",
    "vat_ml": 180.0,
    "built_in": ["fan"],
}
SECRETIVE = ["settings", "home_assistant", "mqtt", "robots", "cameras"]
# What the page asks to show what is set.
SHOWN = (
    "/api/settings",
    "/api/profiles",
    "/api/resins",
    "/api/upkeep",
    "/api/home_assistant",
    "/api/mqtt",
    "/api/robots/settings",
    "/api/cameras/settings",
    "/api/cameras/settings/timelapse",
    "/api/cameras/settings/growth",
    "/api/history",
)
IDLE = PrintStatus(state=PrinterState.IDLE, counters_seen=True)
SILENT = PrintStatus(state=PrinterState.CLOSED, silent=True)
PRINTING = PrintStatus(state=PrinterState.PRINTING, counters_seen=True)


class _Backup(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(
            self,
            *(
                f"mariner.server.{name}"
                for name in (
                    "backup",
                    "cameras",
                    "home_assistant",
                    "mqtt",
                    "printer_models",
                    "robots",
                    "settings",
                    "refusals",
                )
            ),
        )
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(folder) / "s"
        self.config: Dict[str, Any] = {}
        for replaced in (
            patch("mariner.config.get_state_directory", lambda: str(self.root)),
            patch("mariner.config._get_config", lambda: self.config),
            patch.object(config, "overrides", {}),
            # Where it is kept, tests put aside.
            patch.object(history, "default_path", REAL_DEFAULT_PATH),
            patch("mariner.server.auth.let_in", return_value=True),
            patch(
                "mariner.server.printer_access.read_status",
                side_effect=lambda: (self.now, ""),
            ),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
            patch.dict("os.environ"),
        ):
            self.enterContext(replaced)
        settings.os.environ.pop("INVOCATION_ID", None)
        self.now: PrintStatus = IDLE
        self._forget()
        self.addCleanup(self._forget)
        self.client = app.test_client()

    def _forget(self) -> None:
        for forget in (
            state.forget,
            home_assistant.forget,
            heating.forget,
            mqtt.forget,
            robots.forget,
            cameras.forget,
            timelapse.forget,
            growth.forget,
            waiting.forget,
            plate.forget,
            history.forget_recorder,
            printer_access.forget_everything,
        ):
            forget()

    def _post(self, path: str, given: Any) -> Any:
        answer = self.client.post(path, json=given)
        expect(
            (
                path,
                answer.status_code,
                answer.get_json() if answer.status_code != 200 else None,
            )
        ).to_equal((path, 200, None))
        return answer.get_json()

    def _print(self, name: str = "bust.ctb") -> None:
        recorder = history.recorder()
        assert recorder is not None
        recorder.store.start_task(name, 100)
        recorder.store.update_progress(
            name, 100, 100, resin=(12.5, 14.0), exposure=(2.5, 30.0, 5)
        )
        recorder.store.finish_task(history.TaskStatus.COMPLETED)

    def _set_all(self) -> None:
        self._post("/api/profiles/added", {"profile": PROFILE})
        self._post(
            "/api/settings",
            {
                "printer_display_name": "Pearl",
                "stir_before_print": 7,
                "stir_after_hours": 12,
                "adhesion_check": True,
                "printer_profile": PROFILE,
                "printer_link": {
                    "kind": "halot",
                    "address": "printer.local",
                    "password": SECRETS["printer"],
                },
            },
        )
        self._post("/api/resins", {"name": "Grey", "colour": "#808080"})
        self._post("/api/resins", {"name": "Aqua", "colour": "#00c8c8"})
        self._post("/api/resins/in_vat", {"name": "Aqua"})
        self._post(
            "/api/home_assistant",
            {
                "enabled": True,
                "address": "http://ha.local:8123",
                "token": SECRETS["token"],
                "notify": "notify.phone",
                "heater": "switch.heater",
                "heater_timer": "timer.heater",
                "language": "fr",
            },
        )
        self._post(
            "/api/mqtt",
            {
                "enabled": True,
                "host": "broker.local",
                "user": "me",
                "password": SECRETS["mqtt"],
                "topic": "forge/pearl",
            },
        )
        robot = {"id": "", "minutes": 5, "after": None}
        self._post(
            "/api/robots/settings",
            {
                "robots": [
                    {
                        **robot,
                        "name": "Lid",
                        "target": "http://robot.local/lid",
                        "key": SECRETS["robot"],
                    },
                    {**robot, "name": "Arm", "target": "script.arm", "key": ""},
                ],
                "instead_of": [],
            },
        )
        given: List[Dict[str, Any]] = [
            {"kind": "ribbon", "number": 1, "upside_down": True},
            {"kind": "network", "address": "http://cam.local/?action=snapshot"},
            {
                "kind": "network",
                "address": f"http://door.local/a.jpg?pwd={SECRETS['camera']}",
            },
        ]
        made: Any = None
        for camera in given:
            made = self._post(
                "/api/cameras/settings",
                {
                    "name": f"By {len(camera)} {camera.get('address', '')[:15]}",
                    **camera,
                },
            )
        chosen = made["cameras"][0]["id"]
        self._post("/api/cameras/settings/timelapse", {"camera": chosen, "secs": 20})
        self._post("/api/cameras/settings/growth", {"camera": chosen})
        self._print()
        self._post("/api/upkeep/film", {"limit": 5000})
        self._post("/api/upkeep/film", {"changed": True})
        self._post("/api/upkeep/screen", {"limit": 300})
        self._print("ring.ctb")

    def _shown(self) -> Dict[str, Any]:
        shown = {path: self.client.get(path).get_json() for path in SHOWN}
        for path, said in shown.items():
            expect((path, said is None)).to_equal((path, False))
        return shown

    def _kept(self) -> Dict[str, bytes]:
        """All there is, byte for byte."""
        if not self.root.exists():
            return {}
        return {one.name: one.read_bytes() for one in self.root.iterdir()}

    def _wipe(self) -> None:
        """A new card, and a Meepearl that was just started."""
        for one in self.root.iterdir():
            one.unlink()
        self._forget()

    def _file(self) -> bytes:
        answer = self.client.get("/api/backup")
        expect(answer.status_code).to_equal(200)
        return answer.data

    def _parts(self) -> Dict[str, Any]:
        return json.loads(self._file())["parts"]

    def _put(self, raw: Any, **more: Any) -> Any:
        if not isinstance(raw, bytes):
            raw = json.dumps(raw).encode()
        return self.client.post(
            "/api/backup", data=raw, content_type="application/json", **more
        )

    def _put_parts(self, **parts: Any) -> Any:
        return self._put({"meepearl_backup": 1, "parts": parts})

    def _taken(self, answer: Any) -> List[str]:
        expect((answer.status_code, answer.get_json().get("description"))).to_equal(
            (200, None)
        )
        return answer.get_json()["to_type_again"]

    def _refused(
        self, answer: Any, status: int = 400, code: Optional[str] = None
    ) -> str:
        code = code or {400: "backup_not_valid", 409: "restore_not_now"}.get(status)
        said = answer.get_json()
        expect((answer.status_code, said["code"])).to_equal((status, code))
        return said["description"]


class RoundTripTest(_Backup):
    def test_all_that_was_set_is_back(self) -> None:
        self._set_all()
        before, kept = self._shown(), self._kept()
        raw = self._file()
        expect(json.loads(raw)["meepearl_backup"]).to_equal(1)
        expect({*json.loads(raw)["parts"]}).to_equal({*backup._PARTS, "prints"})
        # Here, where nothing else was changed: byte for byte, secrets too.
        expect(self._taken(self._put(raw))).to_equal([])
        after = self._kept()
        expect({*after}).to_equal({*kept})
        for name, content in kept.items():
            if name not in ("upkeep.json", "resins.json", "printer_models.json"):
                read = json.loads(after[name])
                expect((name, read)).to_equal((name, json.loads(content)))
        expect(self._shown()).to_equal(before)

        self._wipe()
        expect(self._shown() == before).to_equal(False)
        expect(self._taken(self._put(raw))).to_equal(SECRETIVE)
        now = self._shown()
        self._now_as_before(now, before)
        # Told again by a Meepearl that starts there.
        self._forget()
        again = self._shown()
        expect(again).to_equal(now)
        # And that one can be saved in its turn.
        expect(self._put(self._file()).status_code).to_equal(200)

    def _now_as_before(self, now: Dict[str, Any], before: Dict[str, Any]) -> None:
        """But for what is to be typed again."""
        before = copy.deepcopy(before)
        before["/api/settings"]["printer_link"]["password_set"] = False
        for path, secret in (("home_assistant", "token"), ("mqtt", "password")):
            before[f"/api/{path}"].update({"enabled": False, f"{secret}_set": False})
        before["/api/robots/settings"]["robots"][0]["key_set"] = False
        before["/api/robots/settings"]["home_assistant"] = False
        del before["/api/cameras/settings"]["cameras"][2]
        for path in SHOWN:
            expect((path, now[path])).to_equal((path, before[path]))

    def test_nothing_set_can_be_saved_and_put_back(self) -> None:
        raw = self._file()
        # Looking makes no folder.
        expect(self.root.exists()).to_equal(False)
        before = self._shown()
        expect(self._taken(self._put(raw))).to_equal([])
        expect(self._shown()).to_equal(before)
        self._taken(self._put(self._file()))

    def test_a_file_has_a_name_and_is_not_kept_by_the_browser(self) -> None:
        answer = self.client.get("/api/backup")
        expect(
            answer.headers["Content-Disposition"].startswith(
                'attachment; filename="meepearl-2'
            )
        ).to_equal(True)
        expect(answer.headers["Cache-Control"]).to_equal("no-store")

    def test_only_the_parts_there_are_changed(self) -> None:
        self._set_all()
        before = self._kept()
        self._taken(self._put_parts(resins={"resins": [], "in_vat": None}))
        after = self._kept()
        changed = [name for name in before if after[name] != before[name]]
        expect(changed).to_equal(["resins.json"])
        expect({*after}).to_equal({*before})

    def test_a_name_that_cannot_be_written_as_text_is_saved(self) -> None:
        self._print("caf\udce9.ctb")
        raw = self._file()
        self._wipe()
        self._taken(self._put(raw))
        recorder = history.recorder()
        assert recorder is not None
        (task,) = recorder.store.finished_tasks()
        expect(task.filename).to_equal("caf\udce9.ctb")

    def test_what_is_kept_and_damaged_does_not_keep_the_rest_from_being_saved(
        self,
    ) -> None:
        expect_warnings(
            self,
            "mariner.server.resins",
            "mariner.server.upkeep",
            "mariner.server.providers.sdcp.history",
            "mariner.server.wear",
            "mariner.server.printed_files",
        )
        self._set_all()
        for damaged in (b"{", b"7", b'[7, {"end_time": 1}]', b'{"worn": 1}', b"\xff"):
            for name in (*self._kept(),):
                (self.root / name).write_bytes(damaged)
            self._taken(self._put(self._file()))


class SecretsTest(_Backup):
    def test_none_is_in_the_file(self) -> None:
        self._set_all()
        for name in OTHERS:
            state.write(name, f"{name} is secret".encode())
        kept = b"".join(self._kept().values())
        for secret in SECRETS.values():
            expect((secret, secret.encode() in kept)).to_equal((secret, True))
        raw = self._file()
        for secret in (*SECRETS.values(), "is secret", "ThatIsSecret", "pwd="):
            expect((secret, secret.encode() in raw)).to_equal((secret, False))
        # A usual camera is asked nothing that is.
        expect(b"http://cam.local/?action=snapshot" in raw).to_equal(True)
        expect(b"http://door.local/a.jpg" in raw).to_equal(True)

    def test_every_file_kept_was_thought_of(self) -> None:
        # One that is added is either saved, or not: somebody decides.
        self._set_all()
        known = {part.kept_as for part in backup._PARTS.values()}
        expect({*self._kept()} - known - {*backup._OF_PRINTS}).to_equal(set())

    def test_a_password_in_an_address_is_never_taken(self) -> None:
        me = "me:password@"
        for path, given in (
            ("/api/home_assistant", {"address": f"http://{me}ha.local"}),
            ("/api/mqtt", {"host": f"{me}broker.local"}),
            (
                "/api/cameras/settings",
                {"name": "a", "kind": "network", "address": f"http://{me}cam/"},
            ),
            (
                "/api/settings",
                {"printer_link": {"kind": "sdcp", "address": f"{me}printer"}},
            ),
        ):
            expect(self.client.post(path, json=given).status_code).to_equal(400)

    def test_those_kept_here_stay_with_the_same_address(self) -> None:
        self._set_all()
        raw = self._file()
        self._post("/api/mqtt", {"topic": "other"})
        self._post("/api/home_assistant", {"notify": ""})
        self._post("/api/settings", {"printer_display_name": "Other"})
        expect(self._taken(self._put(raw))).to_equal([])
        kept = b"".join(self._kept().values())
        for secret in SECRETS.values():
            expect((secret, secret.encode() in kept)).to_equal((secret, True))
        expect(self._shown()["/api/mqtt"]["enabled"]).to_equal(True)

    def test_one_that_was_given_since_the_backup_stays_as_well(self) -> None:
        self._set_all()
        parts = self._parts()
        parts["settings"]["printer_link"]["password_set"] = False
        parts["home_assistant"].update(token_set=False, enabled=False)
        parts["mqtt"].update(password_set=False)
        parts["robots"][0].update(key_set=False)
        expect(self._taken(self._put_parts(**parts))).to_equal([])
        kept = b"".join(self._kept().values())
        for secret in SECRETS.values():
            expect((secret, secret.encode() in kept)).to_equal((secret, True))

    def test_they_go_nowhere_else(self) -> None:
        self._set_all()
        parts = self._parts()
        parts["settings"]["printer_link"]["address"] = "other.local"
        parts["home_assistant"]["address"] = "http://other.local:8123"
        parts["mqtt"]["host"] = "other.local"
        parts["robots"][0]["target"] = "http://other.local/lid"
        parts["cameras"][2]["address"] = "http://other.local/a.jpg"
        expect(self._taken(self._put_parts(**parts))).to_equal(SECRETIVE)
        kept = b"".join(self._kept().values())
        for secret in SECRETS.values():
            expect((secret, secret.encode() in kept)).to_equal((secret, False))
        shown = self._shown()
        for path in ("/api/home_assistant", "/api/mqtt"):
            expect(shown[path]["enabled"]).to_equal(False)
        expect(len(shown["/api/cameras/settings"]["cameras"])).to_equal(2)
        # Not called after a print without the key it was given.
        lid = shown["/api/robots/settings"]["robots"][0]
        expect((lid["key_set"], lid["after"])).to_equal((False, None))

    def test_another_kind_port_user_or_robot_is_another_place(self) -> None:
        for part, change in (
            ("settings", {"printer_link": {"kind": "prusa_sl1"}}),
            ("mqtt", {"port": 1884}),
            ("mqtt", {"secured": True}),
            ("mqtt", {"user": "you"}),
            ("robots", {"id": "00000000"}),
            ("cameras", {"id": "00000000"}),
        ):
            self._wipe() if self.root.exists() else None
            self._set_all()
            given = self._parts()[part]
            changed = (
                given[2 if part == "cameras" else 0] if type(given) is list else given
            )
            for name, value in change.items():
                if isinstance(value, dict):
                    changed[name].update(value)
                else:
                    changed[name] = value
            expect((change, self._taken(self._put_parts(**{part: given})))).to_equal(
                (change, [part])
            )

    def test_none_is_taken_from_a_file(self) -> None:
        self._set_all()
        parts = self._parts()
        self._wipe()
        bad = "SmuggledIn"
        link = parts["settings"]["printer_link"]
        parts["settings"]["printer_link"] = {**link, "password": bad}
        parts["home_assistant"]["token"] = bad
        parts["mqtt"]["password"] = bad
        parts["robots"][0]["key"] = bad
        parts["cameras"][0]["key"] = bad
        parts["resins"]["key"] = bad
        parts["resins"]["resins"][0]["key"] = bad
        parts["timelapse"]["key"] = bad
        parts["growth"]["key"] = bad
        upkeep = parts["upkeep"]
        upkeep["key"] = upkeep["parts"]["key"] = bad
        upkeep["parts"]["film"]["key"] = upkeep["parts"]["film"]["before"]["key"] = bad
        upkeep["parts"]["film"]["at"][bad] = 1
        parts["prints"]["sdcp_history.json"][0][bad] = bad
        parts["prints"]["printed_files.json"][bad] = {bad: bad}
        parts["prints"]["wear.json"][bad] = bad
        expect(self._taken(self._put_parts(**parts))).to_equal(SECRETIVE)
        for name, content in self._kept().items():
            expect((name, bad.encode() in content)).to_equal((name, False))
        kept = {*backup._OF_PRINTS} | {p.kept_as for p in backup._PARTS.values()}
        expect({*self._kept()}).to_equal(kept)

    def test_what_is_wrong_is_never_said_with_all_of_it(self) -> None:
        said = self._refused(self._put_parts(settings={"x" * 10_000: 1}))
        expect(len(said) < 400).to_equal(True)


def _wrongs() -> Iterator[Any]:
    yield from (None, [], {}, "x", "", 0, 1, -1, 1.5, True, [[]], [{}], {"x": []})


def _places(value: Any) -> Iterator[Any]:
    """Each place inside *value*, as what holds it and under what."""
    inside = (
        value.items()
        if isinstance(value, dict)
        else enumerate(value) if isinstance(value, list) else ()
    )
    for name, one in list(inside):
        yield value, name
        yield from _places(one)


class NotTakenTest(_Backup):
    def test_what_is_no_backup(self) -> None:
        self._set_all()
        before = self._kept()
        good = json.loads(self._file())
        deep = b'{"meepearl_backup": 1, "parts": {"resins": %s}}'
        for raw in (
            b"",
            b"x",
            b"\xff\xfe\x00",
            b"null",
            b"[]",
            b"{}",
            b'"x"',
            {"parts": {}},
            {**good, "meepearl_backup": 0},
            {**good, "meepearl_backup": True},
            {**good, "meepearl_backup": 1.0},
            {**good, "meepearl_backup": "1"},
            {**good, "meepearl_backup": 10**400},
            {**good, "parts": {}},
            {**good, "parts": None},
            {**good, "parts": [["resins", {}]]},
            deep % (b"[" * 200_000),
            deep % (b"[" * 200_000 + b"]" * 200_000),
            deep % (b'{"a":' * 50_000 + b"1" + b"}" * 50_000),
            deep % (b"[" * 900 + b"]" * 900),
        ):
            self._refused(self._put(raw))
        for newer in (
            {**good, "meepearl_backup": 2},
            {**good, "meepearl_backup": 2, "parts": None},
            {**good, "parts": {**good["parts"], "lasers": {}}},
        ):
            self._refused(self._put(newer), code="backup_too_new")
        expect(self._kept()).to_equal(before)

    def test_what_is_too_large(self) -> None:
        good = self._file()
        room = backup._LARGEST_FILE - len(good)
        self._taken(self._put(good + b" " * room))
        said = self._refused(self._put(good + b" " * (room + 1)))
        expect("too large" in said).to_equal(True)
        # Not read to its end.
        expect("too large" in self._refused(self._put(b" " * 9_000_000))).to_equal(True)

    def test_one_that_comes_in_pieces(self) -> None:
        raw = self._file()

        class Slow:
            def __init__(self) -> None:
                self.left = raw

            def read(self, size: int = -1) -> bytes:
                piece, self.left = self.left[:7], self.left[7:]
                return piece

        with patch.object(backup, "request", Mock(stream=Slow())):
            expect(backup._sent()).to_equal(raw)

    def test_without_a_length_there_is_nothing(self) -> None:
        answer = self.client.post("/api/backup", content_type="application/json")
        self._refused(answer)

    def test_a_form_is_not_a_backup(self) -> None:
        self._refused(self.client.post("/api/backup", data={"file": "x"}))

    def test_one_wrong_part_and_nothing_is_changed(self) -> None:
        self._set_all()
        parts = self._parts()
        parts["resins"]["in_vat"] = "Grey"
        self._post("/api/mqtt", {"topic": "since"})
        before, applied = self._kept(), dict(config.overrides)
        for name in parts:
            with self.subTest(name):
                self._refused(self._put_parts(**{**parts, name: 7}))
                expect(self._kept()).to_equal(before)
        expect(config.overrides).to_equal(applied)

    def test_a_part_of_the_wrong_kind_is_always_refused(self) -> None:
        self._set_all()
        parts = self._parts()
        before = self._kept()
        for name, good in parts.items():
            for wrong in _wrongs():
                if type(wrong) is type(good) and wrong in ([], {}):
                    # None of them, or nothing that was set.
                    if name in ("robots", "cameras", "printer_models", "settings"):
                        continue
                    if name == "prints":
                        continue
                with self.subTest(name, wrong=wrong):
                    self._refused(self._put_parts(**{name: wrong}))
        expect(self._kept()).to_equal(before)

    def test_whatever_is_wrong_inside_nothing_falls(self) -> None:
        expect_warnings(self, "mariner.server.wear")
        self._set_all()
        parts = self._parts()
        shown = 0
        huge = (10**400, float("inf"), float("nan"), 1e308, -(10**20), "\ud800")
        for name, good in parts.items():
            for number in range(len(list(_places(good)))):
                for wrong in (*_wrongs(), *huge):
                    given = copy.deepcopy(good)
                    holds, under = list(_places(given))[number]
                    holds[under] = wrong
                    answer = self._put_parts(**{name: given})
                    where = (name, under, repr(wrong)[:20], answer.status_code)
                    expect((where, answer.status_code in (200, 400))).to_equal(
                        (where, True)
                    )
                    if answer.status_code == 200:
                        # Then it can be used, and saved again.
                        shown += 1
                        for path in SHOWN:
                            status = self.client.get(path).status_code
                            expect((where, path, status)).to_equal((where, path, 200))
                        self._file()
        expect(shown > 0).to_equal(True)

    def test_what_is_left_out_inside(self) -> None:
        self._set_all()
        parts = self._parts()
        for name, good in parts.items():
            for number in range(len(list(_places(good)))):
                given = copy.deepcopy(good)
                holds, under = list(_places(given))[number]
                del holds[under]
                answer = self._put_parts(**{name: given})
                expect(answer.status_code in (200, 400)).to_equal(True)
                for path in SHOWN:
                    expect(self.client.get(path).status_code).to_equal(200)

    def test_the_rules_between_settings_hold(self) -> None:
        self._set_all()
        good = self._parts()
        before = self._kept()
        for part, change in (
            ("home_assistant", {"heater_timer": ""}),
            ("home_assistant", {"fan": "fan.fan"}),
            ("home_assistant", {"fan": "fan.fan", "fan_timer": "timer.heater"}),
            ("home_assistant", {"light": "switch.heater"}),
            ("home_assistant", {"light_follows": True}),
            ("home_assistant", {"warm_from": 36}),
            ("home_assistant", {"address": ""}),
            ("home_assistant", {"token_set": None}),
            ("mqtt", {"host": "", "password_set": False}),
            ("mqtt", {"id": "x"}),
            ("mqtt", {"id": []}),
            ("mqtt", {"password_set": 1}),
            ("resins", {"in_vat": ["Grey"]}),
            ("resins", {"resins": {}}),
            ("settings", {"printer_link": {"kind": "halot", "address": "a/b"}}),
            ("settings", {"lasers": True}),
            ("upkeep", {"fan": "switch.a&b"}),
            ("timelapse", {"secs": 1}),
            ("growth", {"camera": 1}),
        ):
            with self.subTest(part, **change):
                given = {**good[part], **change}
                if change == {"address": ""}:
                    given["token_set"] = False
                self._refused(self._put_parts(**{part: given}))
        expect(self._kept()).to_equal(before)

    def test_ids_and_names_are_there_once(self) -> None:
        self._set_all()
        good = self._parts()
        lid, arm = good["robots"]
        ribbon, _, cut = good["cameras"]
        model = good["printer_models"][0]
        resin = good["resins"]["resins"][0]
        for part, given in (
            ("robots", [lid, {**arm, "id": lid["id"]}]),
            ("robots", [lid, {**arm, "name": lid["name"]}]),
            ("robots", [{**lid, "id": "../x"}]),
            (
                "robots",
                [{**arm, "id": f"0000000{n}", "name": str(n)} for n in range(7)],
            ),
            ("cameras", [ribbon, ribbon]),
            ("cameras", [{**ribbon, "id": cut["id"]}, cut]),
            ("cameras", [{**ribbon, "id": 12345678}]),
            ("cameras", [{**ribbon, "id": "../x"}]),
            ("cameras", [{**ribbon, "address_cut": True}]),
            ("cameras", [{**ribbon, "id": f"0000000{n}"} for n in range(5)]),
            ("printer_models", [model, {**model, "brand": "FORGE"}]),
            ("printer_models", [{**model, "model": str(n)} for n in range(51)]),
            ("resins", {"resins": [resin, resin], "in_vat": None}),
        ):
            with self.subTest(part):
                self._refused(self._put_parts(**{part: given}))
        self._put_parts(prints=self._twice(good["prints"]))
        expect(len(self._shown()["/api/history"]["prints"])).to_equal(2)

    def _twice(self, prints: Dict[str, Any]) -> Dict[str, Any]:
        tasks = prints["sdcp_history.json"]
        return {**prints, "sdcp_history.json": tasks + tasks}


class WritingTest(_Backup):
    def setUp(self) -> None:
        super().setUp()
        for level in (logging.WARNING, logging.ERROR):
            names = ("state", "home_assistant", "backup", "auth")
            loggers = [f"mariner.server.{name}" for name in names]
            expect_warnings(self, *loggers, level=level)
        self._set_all()
        self.raw = self._file()
        # All is something else by then.
        parts = json.loads(self.raw)["parts"]
        parts["resins"]["in_vat"] = None
        parts["mqtt"]["topic"] = "since"
        parts["prints"]["sdcp_history.json"] = []
        self.parts: Dict[str, Any] = parts

    def _fails_at(self, where: Any, name: str) -> None:
        """Whichever is the one that cannot be written, all is as it was."""
        before = self._kept()
        real: Any = getattr(where, name)
        failed = 0
        for number in range(30):
            left: Iterator[int] = iter(range(number, -1, -1))

            def once(*given: Any, **more: Any) -> Any:
                if next(left, None) == 0:
                    raise OSError(28, "No space left on device")
                return real(*given, **more)

            with patch.object(where, name, once):
                answer = self._put_parts(**self.parts)
            if answer.status_code == 200:
                break
            failed += 1
            expect(answer.get_json()["code"]).to_equal("state_not_written")
            expect(answer.status_code).to_equal(500)
            expect(self._kept()).to_equal(before)
        expect(failed >= len(backup._PARTS)).to_equal(True)
        expect(self._kept() == before).to_equal(False)
        expect(
            [one for one in self._kept() if one[-6:] in (".after", "before")]
        ).to_equal([])

    def test_one_that_cannot_be_written(self) -> None:
        self._fails_at(state, "write")

    def test_one_that_cannot_be_put_in_its_place(self) -> None:
        self._fails_at(backup.os, "replace")

    def test_one_that_was_not_there_goes_again(self) -> None:
        self._wipe()
        with patch.object(
            backup.os, "replace", side_effect=OSError(5, "Input/output error")
        ):
            expect(self._put(self.raw).status_code).to_equal(500)
        expect(self._kept()).to_equal({})

    def test_what_a_power_cut_left_aside_is_not_put_back(self) -> None:
        (self.root / "mqtt.json").unlink()
        (self.root / "mqtt.json.before").write_text("old")
        real: Any = backup.os.replace

        def third(a: Any, b: Any) -> None:
            if str(b).endswith("/robots.json"):
                raise OSError(5, "Input/output error")
            real(a, b)

        with patch.object(backup.os, "replace", third):
            expect(self._put_parts(**self.parts).status_code).to_equal(500)
        expect((self.root / "mqtt.json").exists()).to_equal(False)

    def test_what_is_kept_cannot_be_read(self) -> None:
        before = self._kept()
        with patch("mariner.server.state.read", side_effect=OSError(24, "Too many")):
            for answer in (self.client.get("/api/backup"), self._put(self.raw)):
                expect(answer.status_code).to_equal(503)
                expect(answer.get_json()["code"]).to_equal("state_unavailable")
        expect(self._kept()).to_equal(before)


class WhenTest(_Backup):
    def setUp(self) -> None:
        super().setUp()
        self._post("/api/resins", {"name": "Grey", "colour": "#808080"})
        self.raw = self._file()

    def _is_now(self, is_now: bool) -> None:
        self._post("/api/resins", {"name": "Aqua", "colour": "#00c8c8"})
        before, answer = self._kept(), self._put(self.raw)
        if is_now:
            self._taken(answer)
        else:
            self._refused(answer, 409)
        expect(self._kept() == before).to_equal(not is_now)

    def test_not_while_something_goes_on(self) -> None:
        self.now = PRINTING
        self._is_now(False)
        self.now = PrintStatus(state=PrinterState.PAUSED, counters_seen=True)
        self._is_now(False)
        self.now = IDLE
        for where, name, said in (
            (printer_access, "file_just_started", Path("a.ctb")),
            (printer_access, "plate_is_moving", True),
            (printer_access, "robot_is_working", True),
            (printer_access, "held_back", True),
            (sending, "path_under_way", "a.ctb"),
            (waiting, "shown", {"waiting": {"file": "a.ctb"}}),
        ):
            with patch.object(where, name, return_value=said):
                with self.subTest(name):
                    self._is_now(False)
        with patch.object(heating, "in_use", return_value=True):
            self._is_now(False)
            with patch.object(heating, "is_wanted", return_value=False):
                self._is_now(True)
        self._is_now(True)

    def test_a_silent_printer_that_was_not_printing(self) -> None:
        # On a new card, it is the backup that says how to reach it.
        self.now = SILENT
        self._is_now(True)
        printer_access.note_printing({"file": "a.ctb"})
        self._is_now(False)
        printer_access.forget_last_printing()
        self._is_now(True)

    def test_a_silent_printer_whose_print_is_still_open(self) -> None:
        recorder = history.recorder()
        assert recorder is not None
        recorder.store.start_task("a.ctb", 10)
        printer_access.forget_everything()
        self.now = SILENT
        self._is_now(False)

    def test_no_print_begins_meanwhile(self) -> None:
        held: List[bool] = []
        real: Any = backup.restore

        def looked(raw: bytes) -> Any:
            def other() -> None:
                there = printer_access._change_lock.acquire(blocking=False)
                held.append(not there)
                if there:
                    printer_access._change_lock.release()

            thread = threading.Thread(target=other)
            thread.start()
            thread.join(5)
            return real(raw)

        with patch.object(backup, "restore", looked):
            self._is_now(True)
        expect(held).to_equal([True])

    def test_from_home_alone(self) -> None:
        away = {"environ_base": {"REMOTE_ADDR": "203.0.113.5"}}
        for answer in (
            self.client.get("/api/backup", **away),
            self._put(self.raw, **away),
        ):
            expect(answer.status_code).to_equal(403)
            expect(answer.get_json()["code"]).to_equal("local_network_only")

    def test_for_who_is_signed_in(self) -> None:
        with patch("mariner.server.auth.let_in", return_value=False):
            for answer in (self.client.get("/api/backup"), self._put(self.raw)):
                expect(answer.status_code).to_equal(401)

    def test_with_the_token_of_the_page(self) -> None:
        with patch.dict(app.config, WTF_CSRF_ENABLED=True):
            before = self._put(self.raw)
            expect(before.get_json()["code"]).to_equal("token_refused")
            expect(before.status_code).to_equal(400)
            token = self.client.get("/api/csrf_token").get_json()["csrf_token"]
            self._taken(self._put(self.raw, headers={"X-CSRFToken": token}))

    def test_it_is_started_again_by_a_service_alone(self) -> None:
        with patch.object(settings, "_stop_soon") as stop:
            expect(self._put(self.raw).get_json()["restarts"]).to_equal(False)
            expect(stop.called).to_equal(False)
            with patch.dict("os.environ", INVOCATION_ID="abc"):
                expect(self._put(b"x").status_code).to_equal(400)
                expect(stop.called).to_equal(False)
                expect(self._put(self.raw).get_json()["restarts"]).to_equal(True)
            expect(stop.call_count).to_equal(1)
        said = [one for one in messages(self.warned) if "put back" in one]
        expect(len(said)).to_equal(2)


class GoingOnTest(_Backup):
    def test_what_runs_goes_by_what_was_put_back(self) -> None:
        self._set_all()
        raw = self._file()
        mqtt._changed.clear()
        robots._news.clear()
        robots._woken.clear()
        self._post("/api/settings", {"printer_display_name": "Other"})
        self._taken(self._put(raw))
        expect(config.get_printer_display_name()).to_equal("Pearl")
        expect(mqtt._changed.is_set()).to_equal(True)
        # None that was to come after a print is asked.
        expect(list(robots._news)).to_equal([None])
        expect(robots._woken.is_set()).to_equal(True)

    def test_the_history_is_read_again_by_who_held_it(self) -> None:
        self._print("old.ctb")
        raw = self._file()
        self._wipe()
        # The service of the slicers has it for as long as it runs.
        held = history.recorder()
        assert held is not None
        held.store.start_task("open.ctb", 10)
        self._print("since.ctb")
        self._taken(self._put(raw))
        expect(history.recorder() is held).to_equal(True)
        names = [task.filename for task in held.store.finished_tasks()]
        expect(names).to_equal(["old.ctb"])
        worn = held.store.worn()[0]
        expect((worn.layers, worn.exposed_secs)).to_equal((100, 387.5))
        printed = [name for name, _ in held.store.printed_files()]
        expect(printed).to_equal(["old.ctb"])
        # What it writes next leaves it there.
        self._print("new.ctb")
        history.forget_recorder()
        again = history.recorder()
        assert again is not None
        names = [task.filename for task in again.store.finished_tasks()]
        expect(names).to_equal(["new.ctb", "old.ctb"])
        expect(again.store.worn()[0].layers).to_equal(200)

    def test_counts_that_are_not_in_the_file_are_not_mixed_with_those_here(
        self,
    ) -> None:
        self._print("old.ctb")
        prints = self._parts()["prints"]
        self._print("since.ctb")
        only = {"sdcp_history.json": prints["sdcp_history.json"]}
        self._taken(self._put_parts(prints=only))
        recorder = history.recorder()
        assert recorder is not None
        expect(recorder.store.worn()[0].layers).to_equal(100)
        expect([n for n, _ in recorder.store.printed_files()]).to_equal(["old.ctb"])

    def test_which_file_was_printed_goes_with_its_counts(self) -> None:
        with patch.object(history, "_version_now", return_value=(6, 1_700_000_000)):
            recorder = history.recorder()
            assert recorder is not None
            recorder.store.start_task("old.ctb", 1)
            recorder.store.update_progress("old.ctb", 1, 1)
            recorder.store.finish_task(history.TaskStatus.COMPLETED)
        prints = self._parts()["prints"]
        prints["printed_files.json"][""]["versions"]["not counted.ctb"] = [1, 2]
        self._wipe()
        self._taken(self._put_parts(prints=prints))
        recorder = history.recorder()
        assert recorder is not None
        expect(recorder.store.completed_versions()).to_equal(
            {"old.ctb": (6, 1_700_000_000)}
        )
        # And where a file too large is made smaller, down to nothing.
        fewer = backup._checked_prints(prints)
        fewer = backup._with_fewer_prints(fewer)
        expect(fewer["printed_files.json"]).to_equal({})

    def test_a_print_that_goes_on_is_left_out(self) -> None:
        self._print("old.ctb")
        recorder = history.recorder()
        assert recorder is not None
        recorder.store.start_task("open.ctb", 10)
        prints = self._parts()["prints"]
        names = [one["filename"] for one in prints["sdcp_history.json"]]
        expect(names).to_equal(["old.ctb"])
        prints["sdcp_history.json"][0]["end_time"] = 0
        recorder.store.finish_task(3)
        self._taken(self._put_parts(prints=prints))
        expect(recorder.store.open_task_id()).to_equal(None)

    def test_what_is_deep_in_a_print_is_passed_over(self) -> None:
        self._print()
        prints = self._parts()["prints"]
        deep: Any = 1
        for _ in range(400):
            deep = [deep]
        extra = prints["sdcp_history.json"][0]["extra"]
        extra["deep"], extra["there"] = deep, {"a": {}}
        self._taken(self._put_parts(prints=prints))
        kept = json.loads((self.root / "sdcp_history.json").read_text())
        expect({*kept[0]["extra"]}).to_equal({*extra} - {"deep", "there"})

    def test_a_history_in_a_place_of_its_own_is_left_alone(self) -> None:
        self._print("old.ctb")
        parts = self._parts()
        place = self.root.parent / "elsewhere" / "h.json"
        self.config["sdcp"] = {"history_path": str(place)}
        self._print("there.ctb")
        there = place.read_bytes()
        here = (self.root / "sdcp_history.json").read_bytes()
        expect("prints" in self._parts()).to_equal(False)
        # The rest of a file that has one is taken.
        parts["prints"]["sdcp_history.json"] = []
        self._taken(self._put_parts(**parts))
        expect(place.read_bytes()).to_equal(there)
        expect((self.root / "sdcp_history.json").read_bytes()).to_equal(here)
        self.config["sdcp"] = {"history_enabled": False}
        expect("prints" in self._parts()).to_equal(False)

    def test_a_long_history_is_cut_to_what_is_taken_back(self) -> None:
        self.config["sdcp"] = {"history_limit": 3000}
        task = {"filename": "f" * 200 + ".ctb", "begin_time": 5, "end_time": 9}
        many = [{**task, "task_id": str(n)} for n in range(3000)]
        self.root.mkdir(mode=0o700)
        (self.root / "sdcp_history.json").write_text(json.dumps(many))
        raw = self._file()
        expect(len(raw) <= backup._LARGEST_FILE).to_equal(True)
        kept = json.loads(raw)["parts"]["prints"]["sdcp_history.json"]
        # Those of last.
        expect(kept[0]["task_id"]).to_equal("0")
        expect(500 < len(kept) < 3000).to_equal(True)
        self._taken(self._put(raw))

    def test_the_camera_of_the_videos_is_gone(self) -> None:
        self._set_all()
        parts = self._parts()
        parts["timelapse"]["camera"] = parts["cameras"][2]["id"]
        parts["growth"]["camera"] = parts["cameras"][2]["id"]
        self._wipe()
        self._taken(self._put_parts(**parts))
        said = self.client.get("/api/cameras/settings/timelapse").get_json()
        expect((said["camera"], said["secs"])).to_equal((None, 20))
        said = self.client.get("/api/cameras/settings/growth").get_json()
        expect(said["camera"]).to_equal(None)
        recorder = history.recorder()
        assert recorder is not None
        recorder.store.start_task("a.ctb", 10)
        with patch.object(timelapse, "_shoot") as shoot:
            timelapse.look()
        expect(shoot.called).to_equal(False)

    def test_changes_made_at_once_wait_for_one_another(self) -> None:
        self._set_all()
        raw = self._file()
        until: float = time.monotonic() + 1.0
        failed: List[Any] = []

        def again(path: str, given: Any, data: Optional[bytes] = None) -> None:
            client = app.test_client()
            while time.monotonic() < until:
                if path == "/api/backup" and data is None:
                    answer = client.get(path)
                elif data is not None:
                    answer = client.post(path, data=data, content_type="text/plain")
                else:
                    answer = client.post(path, json=given)
                if answer.status_code != 200:
                    failed.append((path, answer.status_code))

        changed = {**PROFILE, "vat_ml": 200}
        threads = [
            threading.Thread(target=again, args=args, daemon=True)
            for args in (
                ("/api/backup", None, raw),
                ("/api/backup", None, raw),
                ("/api/backup", None),
                ("/api/profiles/added", {"profile": changed, "was": PROFILE}),
                ("/api/settings", {"stir_before_print": 3}),
                ("/api/upkeep/film", {"limit": 7}),
                ("/api/upkeep/film", {"changed": True}),
                ("/api/home_assistant", {"notify": "notify.other"}),
                ("/api/resins", {"name": "Red", "colour": "#ff0000"}),
            )
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(20)
        expect([thread.is_alive() for thread in threads]).to_equal([False] * 9)
        expect(failed).to_equal([])
        # A model in use is the same in both places.
        profile = settings.current()["printer_profile"]
        expect(printer_models.saved()).to_equal([profile])


class ByTheWebServerTest(_Backup):
    """As it is served: see ``early``."""

    def setUp(self) -> None:
        super().setUp()
        self.server = early.create_guarded_server(
            app, host="127.0.0.1", port=0, max_request_body_size=10**9
        )
        run_checked(self, self.server)

    def _ask(self, head: str, body: bytes = b"") -> bytes:
        port = self.server.effective_port
        with socket.create_connection(("127.0.0.1", port), 10) as line:
            line.sendall(
                f"{head} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n".encode()
                + body
            )
            said = b""
            while more := line.recv(65536):
                said += more
        return said

    def _sent(self, more: str, body: bytes) -> bytes:
        kind = "Content-Type: application/json\r\n"
        return self._ask("POST /api/backup", f"{kind}{more}\r\n".encode() + body)

    def test_the_largest_there_can_be_is_taken_back(self) -> None:
        raw = self._ask("GET /api/backup", b"\r\n").partition(b"\r\n\r\n")[2]
        raw += b" " * (backup._LARGEST_FILE - len(raw))
        said = self._sent(f"Content-Length: {len(raw)}\r\n", raw)
        expect(said.startswith(b"HTTP/1.1 200")).to_equal(True)
        raw += b" "
        said = self._sent(f"Content-Length: {len(raw)}\r\n", raw)
        expect(b"backup_not_valid" in said).to_equal(True)

    def test_one_of_no_length(self) -> None:
        said = self._sent("Transfer-Encoding: chunked\r\n", b"2\r\n{}\r\n0\r\n\r\n")
        expect(b"request_too_large" in said).to_equal(True)
        said = self._sent("", b"")
        expect(b"backup_not_valid" in said).to_equal(True)
