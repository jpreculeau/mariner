import json
import os
import socket
import ssl
import stat
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, List, Mapping
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.server import home_assistant, outgoing, state
from mariner.server.app import app
from mariner.server.home_assistant import Event
from mariner.server.tests.home_assistant import TOKEN, HomeAssistant
from mariner.tests.logs import expect_warnings, messages

BOTH = {
    "heater": "switch.heater",
    "heater_timer": "timer.heater",
    "fan": "switch.air",
    "fan_timer": "timer.air",
}


class _Linked(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(
            self, "mariner.server.home_assistant", "mariner.server.state"
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "s"
        for forget in (state.forget, home_assistant.forget):
            forget()
            self.addCleanup(forget)
        self.slept: List[float] = []
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(self.root)),
            patch("mariner.config._get_config", return_value={}),
            patch("mariner.server.home_assistant.sleep", self.slept.append),
            patch("mariner.server.auth.let_in", return_value=True),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        self.there = HomeAssistant(self)
        self.client = app.test_client()

    def _link(self, **changes: Any) -> None:
        home_assistant.change(
            {
                "enabled": True,
                "address": self.there.address,
                "token": TOKEN,
                "notify": "notify.phone",
                **changes,
            }
        )

    def _save(self, **given: Any) -> Any:
        return self.client.post("/api/home_assistant", json=given)

    def _shown(self) -> Any:
        return self.client.get("/api/home_assistant").get_json()


class SettingsTest(_Linked):
    def test_it_is_off_until_it_is_set_up(self) -> None:
        expect(self._shown()).to_equal(
            {
                "enabled": False,
                "address": "",
                "token_set": False,
                "notify": "",
                "script": "",
                "sensor": "",
                "heater": "",
                "heater_timer": "",
                "heat_on_file": False,
                "heat_wait_minutes": 60,
                "wait_warm": False,
                "warm_from": 22,
                "warm_to": 35,
                "warm_minutes": 5,
                "fan": "",
                "fan_timer": "",
                "fan_minutes": 30,
                "light": "",
                "light_follows": False,
                "light_resin": False,
                "prints_followed": True,
                "last": None,
                "built_in": [],
            }
        )
        expect(self.root.exists()).to_equal(False)

    def test_what_the_printer_has_of_its_own_is_told(self) -> None:
        with patch(
            "mariner.config.get_printer_profile", return_value={"built_in": ["fan"]}
        ):
            told = self.client.get("/api/home_assistant").get_json()
        expect(told["built_in"]).to_equal(["fan"])

    def test_the_token_is_kept_for_mariner_alone_and_never_told(self) -> None:
        answer = self._save(enabled=True, address=self.there.address, token=TOKEN)
        expect(answer.status_code).to_equal(200)
        for told in (answer, self.client.get("/api/home_assistant")):
            expect(told.get_json()["token_set"]).to_equal(True)
            expect(TOKEN in told.get_data(as_text=True)).to_equal(False)
        kept = self.root / "home_assistant.json"
        expect(TOKEN in kept.read_text()).to_equal(True)
        expect(stat.S_IMODE(os.stat(kept).st_mode)).to_equal(0o600)
        expect(any(TOKEN in said for said in messages(self.warned))).to_equal(False)

    def test_what_is_not_given_stays_as_it_was(self) -> None:
        self._link()
        self._save(script="script.printer")
        shown = self._shown()
        expect(shown["token_set"]).to_equal(True)
        expect(shown["notify"]).to_equal("notify.phone")
        expect(shown["script"]).to_equal("script.printer")

    def test_a_token_is_not_sent_to_another_address_than_its_own(self) -> None:
        self._link()
        answer = self._save(address="http://192.168.1.77:8123")
        # On without a token is refused: nothing was changed.
        expect(answer.status_code).to_equal(400)
        expect(self._shown()["address"]).to_equal(self.there.address)
        answer = self._save(address="http://192.168.1.77:8123", enabled=False)
        expect(answer.status_code).to_equal(200)
        expect(answer.get_json()["token_set"]).to_equal(False)

    def test_the_same_address_written_otherwise_keeps_the_token(self) -> None:
        self._link()
        self._save(address=self.there.address.upper() + "/")
        expect(self._shown()["token_set"]).to_equal(True)
        expect(self._shown()["address"]).to_equal(self.there.address)

    def test_the_token_can_be_removed(self) -> None:
        self._link()
        answer = self._save(token="", enabled=False)
        expect(answer.get_json()["token_set"]).to_equal(False)
        expect(TOKEN in (self.root / "home_assistant.json").read_text()).to_equal(False)

    def test_an_address_is_completed(self) -> None:
        for given, kept in (
            ("homeassistant.local", "http://homeassistant.local:8123"),
            (" 192.168.1.5:80 ", "http://192.168.1.5:80"),
            ("https://ha.example.org/", "https://ha.example.org"),
            ("http://[fd00::5]:8123", "http://[fd00::5]:8123"),
        ):
            answer = self._save(address=given)
            expect(answer.get_json()["address"]).to_equal(kept)

    def test_what_cannot_be_used_is_refused_whole(self) -> None:
        for given in (
            {"address": "ftp://ha.local"},
            {"address": "http://me:secret@ha.local"},
            {"address": "http://ha.local/somewhere"},
            {"address": "http://ha.local?x=1"},
            {"address": "http://ha.local#x"},
            {"address": "http://ha.local:99999"},
            {"address": "http://ha.local\r\nX: y"},
            {"address": "http://" + "a" * 300},
            {"address": 5},
            {"token": "with space"},
            {"token": "line\nbreak"},
            {"token": "x" * 5000},
            {"notify": "light.kitchen"},
            {"notify": "notify.phone/../../x"},
            {"script": "notify.phone"},
            {"sensor": "switch.heater"},
            {"heater": "light.heater", "heater_timer": "timer.heater"},
            {"heater": "switch.heater", "heater_timer": "switch.heater"},
            {"heater": "switch.heater"},
            {"heat_on_file": "yes"},
            {"heat_wait_minutes": 4},
            {"heat_wait_minutes": 241},
            {"heat_wait_minutes": True},
            {"heat_wait_minutes": "60"},
            {"fan": "light.air", "fan_timer": "timer.air"},
            {"fan": "switch.air", "fan_timer": "switch.air"},
            {"fan": "switch.air"},
            {"fan": "fan", "fan_timer": "timer.air"},
            {"fan": "fan.Air", "fan_timer": "timer.air"},
            {"fan_minutes": 4},
            {"fan_minutes": 241},
            # One timer cannot limit both, nor one plug be both.
            {**BOTH, "fan_timer": "timer.heater"},
            {**BOTH, "fan": "switch.heater"},
            {"light": "scene.evening"},
            {"light_follows": "yes"},
            {"light_follows": True},
            {"light": "switch.lamp", "light_follows": True},
            # Switched as a light, either would go round what limits it.
            {**BOTH, "light": BOTH["heater"]},
            {**BOTH, "light": BOTH["fan"]},
            {"enabled": "yes"},
            {"enabled": True},
            {"language": "xx"},
            {"else": 1},
            {},
        ):
            with self.subTest(given=given):
                answer = self._save(**given)
                expect(answer.status_code).to_equal(400)
                expect(answer.get_json()["code"]).to_equal("home_assistant_not_valid")
        expect(self._shown()["address"]).to_equal("")

    def test_a_heater_and_a_fan_each_have_their_timer(self) -> None:
        answer = self._save(**BOTH, fan_minutes=45)
        for name, value in {**BOTH, "fan_minutes": 45}.items():
            expect(answer.get_json()[name]).to_equal(value)

    def test_what_was_kept_before_there_was_a_fan_still_serves(self) -> None:
        self._link()
        kept = self.root / "home_assistant.json"
        held = json.loads(kept.read_text())
        for name in ("fan", "fan_timer", "fan_minutes", "light", "light_follows"):
            del held[name]
        kept.write_text(json.dumps(held))
        shown = self._shown()
        expect(shown["enabled"]).to_equal(True)
        expect(shown["fan_minutes"]).to_equal(30)

    def test_a_refusal_does_not_repeat_the_token(self) -> None:
        answer = self._save(token="its own words")
        expect("its own words" in answer.get_data(as_text=True)).to_equal(False)

    def test_what_is_kept_and_damaged_is_as_nothing(self) -> None:
        self._link()
        kept = self.root / "home_assistant.json"
        for content in ("{", "[]", json.dumps({"enabled": True, "token": "a b"})):
            kept.write_text(content)
            expect(self._shown()["enabled"]).to_equal(False)

    def test_nothing_is_taken_from_a_folder_that_is_not_the_real_one(self) -> None:
        self._link()
        with patch("mariner.server.state.is_makeshift", return_value=True):
            home_assistant.send(Event.PRINT_FINISHED, "part.ctb")
        expect(self.there.asked).to_equal([])

    def test_what_cannot_be_written_or_read_is_said(self) -> None:
        with patch("mariner.server.state.write", side_effect=OSError(28, "full")):
            expect(self._save(notify="notify.phone").status_code).to_equal(500)
        with patch("mariner.server.state.read", side_effect=OSError(5, "card")):
            expect(self._save(notify="notify.phone").status_code).to_equal(503)
            expect(self.client.get("/api/home_assistant").status_code).to_equal(503)

    def test_it_is_for_the_local_network_alone(self) -> None:
        self._link()
        away = {"REMOTE_ADDR": "203.0.113.7"}
        expect_warnings(self, "mariner.server.refusals")
        for answer in (
            self.client.get("/api/home_assistant", environ_overrides=away),
            self.client.post("/api/home_assistant", json={}, environ_overrides=away),
            self.client.post("/api/home_assistant/test", environ_overrides=away),
        ):
            expect(answer.status_code).to_equal(403)
            expect(answer.get_json()["code"]).to_equal("local_network_only")
        expect(self.there.asked).to_equal([])

    def test_it_says_when_prints_are_not_followed(self) -> None:
        with patch("mariner.config.get_follow_enabled", return_value=False):
            expect(self._shown()["prints_followed"]).to_equal(False)


class SendingTest(_Linked):
    def _message(self) -> str:
        path, body = self.there.told()[-1]
        expect(path).to_equal("/api/services/notify/send_message")
        expect(body["entity_id"]).to_equal("notify.phone")
        return str(body["message"])

    def test_what_calls_for_somebody_is_notified(self) -> None:
        self._link()
        for event, said in (
            (Event.PRINT_FINISHED, "finished"),
            (Event.PRINT_STOPPED, "stopped before its end"),
            (Event.CHECK_PAUSE, "holds on the plate"),
            (Event.CHECK_MISSED, "did not pause"),
            (Event.PRINT_NOT_GROWING, "nothing growing under the plate"),
            (Event.PRINTER_SILENT, "no longer answers"),
            (Event.UNDER_VOLTAGE, "supply of Meepearl's computer weakened"),
        ):
            home_assistant.send(event, "part.ctb")
            expect(said in self._message()).to_equal(True)
            expect("part.ctb" in self._message()).to_equal(True)
        for event, said in (
            (Event.HEATER_NOT_OFF, "the heater was asked"),
            (Event.FAN_NOT_ON, "the fan was asked"),
        ):
            home_assistant.send(event, "")
            expect(said in self._message()).to_equal(True)
        expect(set(self.there.tokens)).to_equal({f"Bearer {TOKEN}"})

    def test_a_pause_is_told_in_the_words_of_the_buttons(self) -> None:
        for lang, button, other in (
            ("en", "resume it or stop it", "cancel"),
            ("fr", "reprenez-la ou arrêtez-la", "annul"),
        ):
            words = home_assistant._MESSAGES[lang][Event.CHECK_PAUSE]
            expect(button in words).to_equal(True)
            expect(other in words).to_equal(False)

    def test_what_calls_for_nobody_is_not(self) -> None:
        self._link()
        for event in (Event.FILE_RECEIVED, Event.PRINT_STARTED, Event.PRINT_ENDED):
            home_assistant.send(event, "part.ctb")
        # Stopped from Meepearl: whoever did knows.
        home_assistant.send(Event.PRINT_STOPPED, "part.ctb", expected=True)
        expect(self.there.asked).to_equal([])

    def test_a_script_is_told_everything(self) -> None:
        self._link(notify="", script="script.printer")
        for event in Event:
            home_assistant.send(event, "part.ctb")
        expect(self.there.told()).to_equal(
            [
                (
                    "/api/services/script/turn_on",
                    {
                        "entity_id": "script.printer",
                        "variables": {
                            "meepearl_event": event.value,
                            "meepearl_file": "part.ctb",
                            # What they were called first.
                            "mariner_event": event.value,
                            "mariner_file": "part.ctb",
                        },
                    },
                )
                for event in Event
            ]
        )

    def test_it_speaks_the_language_of_the_page_and_names_the_printer(self) -> None:
        self._link(language="fr")
        with patch("mariner.config.get_printer_display_name", return_value="Saturn"):
            home_assistant.send(Event.PRINT_FINISHED, "part.ctb")
        expect(self._message().startswith("Saturn\u00a0: ")).to_equal(True)
        expect("terminée" in self._message()).to_equal(True)

    def test_an_older_notify_action_is_found_by_its_name(self) -> None:
        self._link(notify="notify.mobile_app_old")
        home_assistant.send(Event.PRINT_FINISHED, "part.ctb")
        ((path, body),) = self.there.told()
        expect(path).to_equal("/api/services/notify/mobile_app_old")
        expect(list(body)).to_equal(["message"])

    def test_a_file_name_is_not_run_as_a_template(self) -> None:
        self._link(script="script.printer")
        home_assistant.send(Event.PRINT_FINISHED, "{{ states('x') }}{% if %}.ctb")
        for _, body in self.there.told():
            said = body.get("message") or body["variables"]["meepearl_file"]
            expect("states('x')" in said).to_equal(True)
            expect("{" in said or "}" in said).to_equal(False)
        self._save(script="")
        home_assistant.send(Event.PRINT_FINISHED, "a\n\x1bb" + "c" * 500)
        expect("\n" in self._message() or "\x1b" in self._message()).to_equal(False)
        expect(len(self._message()) < 300).to_equal(True)

    def test_nothing_is_sent_once_it_is_off(self) -> None:
        self._link()
        self._save(enabled=False)
        home_assistant.send(Event.PRINT_FINISHED, "part.ctb")
        expect(self.there.asked).to_equal([])

    def _problem(self) -> Any:
        home_assistant.send(Event.PRINT_FINISHED, "part.ctb")
        return self._shown()["last"]["problem"]

    def test_how_the_last_one_went_is_told(self) -> None:
        self._link()
        expect(self._problem()).to_equal(None)
        expect(self._shown()["last"]["at"] > 0).to_equal(True)
        self.there.entities.clear()
        expect(self._problem()).to_equal("unknown_target")
        self._save(notify="notify.gone")
        expect(self._problem()).to_equal("unknown_target")
        # Home Assistant itself says nothing of a script it does not have.
        self._save(notify="", script="script.gone")
        expect(self._problem()).to_equal("unknown_target")
        self._save(notify="notify.phone", script="")
        self.there.instead = (404, {})
        expect(self._problem()).to_equal("unknown_target")
        self.there.instead = (500, {})
        expect(self._problem()).to_equal("failed")
        for refused in (401, 403):
            self.there.instead = (refused, {})
            expect(self._problem()).to_equal("token_refused")
        expect(self.slept).to_equal([])

    def test_it_is_tried_again_only_when_nothing_can_have_been_done(self) -> None:
        self._link()
        self.there.instead = (503, {})
        expect(self._problem()).to_equal("unreachable")
        expect(len(self.there.asked)).to_equal(len(self.slept) + 1)
        expect(self.slept).to_equal(list(home_assistant.AGAIN_AFTER_SECS))

    def test_what_is_removed_while_waiting_is_not_told(self) -> None:
        removed: Mapping[str, object]
        for removed in ({"notify": ""}, {"script": ""}, {"enabled": False}):
            self._link(script="script.printer")
            self.there.instead = (503, {})
            self.there.asked.clear()

            def meanwhile(_: float) -> None:
                self.there.instead = None
                self._save(**removed)

            with patch("mariner.server.home_assistant.sleep", meanwhile):
                home_assistant.send(Event.PRINT_FINISHED, "part.ctb")
            told = [path for path, _ in self.there.told()]
            by_removed = {
                "notify": ["/api/services/script/turn_on"],
                "script": ["/api/services/notify/send_message"],
                "enabled": [],
            }
            expect(told).to_equal(by_removed[next(iter(removed))])
            expect((self._shown()["last"] or {}).get("problem")).to_equal(None)

    def test_what_went_wrong_is_forgotten_once_it_is_set_up_anew(self) -> None:
        self._link(token="wrong")
        expect(self._problem()).to_equal("token_refused")
        self._save(token=TOKEN)
        expect(self._shown()["last"]).to_equal(None)

    def test_a_file_goes_by_its_name_alone_whatever_its_folder(self) -> None:
        self._link(script="script.printer")
        home_assistant.send(Event.PRINT_FINISHED, "a folder/part.ctb")
        for _, body in self.there.told():
            expect("a folder" in json.dumps(body)).to_equal(False)
            expect("part.ctb" in json.dumps(body)).to_equal(True)

    def test_a_redirection_is_not_followed(self) -> None:
        other = HomeAssistant(self)
        self._link()
        self.there.instead = (307, {"Location": other.address + "/api/"})
        expect(self._problem()).to_equal("failed")
        expect(other.asked).to_equal([])

    def test_no_proxy_is_told_the_token(self) -> None:
        other = HomeAssistant(self)
        self._link()
        with patch.dict(os.environ, http_proxy=other.address):
            expect(self._problem()).to_equal(None)
        expect(other.asked).to_equal([])

    def test_a_token_is_not_sent_in_the_clear_over_the_internet(self) -> None:
        self._link()
        with patch("mariner.server.outgoing.is_near", return_value=False) as near:
            expect(self._problem()).to_equal("not_secured")
        expect(near.call_args.args).to_equal(("127.0.0.1",))
        expect(self.there.asked).to_equal([])

    def test_what_is_near(self) -> None:
        for address, near in (
            ("127.0.0.1", True),
            ("192.168.1.5", True),
            ("203.0.113.7", False),
        ):
            expect(outgoing.is_near(address)).to_equal(near)
        with patch("mariner.config.get_not_local", return_value=["127.0.0.1"]):
            expect(outgoing.is_near("127.0.0.1")).to_equal(True)

    def test_nobody_there_is_said(self) -> None:
        with socket.socket() as taken:
            taken.bind(("127.0.0.1", 0))
            self._link(address=f"http://127.0.0.1:{taken.getsockname()[1]}")
            expect(self._problem()).to_equal("unreachable")
        # Nothing can have been done: it was tried again.
        expect(self.slept).to_equal(list(home_assistant.AGAIN_AFTER_SECS))

    def test_what_may_have_been_done_is_not_asked_again(self) -> None:
        self._link()
        with patch("http.client.HTTPConnection.getresponse", side_effect=TimeoutError):
            expect(self._problem()).to_equal("no_answer")
        expect(self.slept).to_equal([])

    def test_a_secured_address_must_prove_who_it_is(self) -> None:
        # The stand-in does not speak TLS: the handshake fails, and nothing
        # was sent in the clear.
        self._link(address=self.there.address.replace("http:", "https:"))
        expect(self._problem()).to_equal("unreachable")
        expect(self.there.asked).to_equal([])

    def test_a_certificate_that_proves_nothing_is_said(self) -> None:
        self._link(address="https://127.0.0.1:1")
        with patch(
            "http.client.HTTPSConnection.connect",
            side_effect=ssl.SSLCertVerificationError(1, "self-signed"),
        ):
            expect(self._problem()).to_equal("certificate")

    def test_what_is_logged_says_neither_the_token_nor_the_address(self) -> None:
        self._link()
        self.there.instead = (401, {})
        self._problem()
        said = messages(self.warned)
        expect(any("token_refused" in line for line in said)).to_equal(True)
        for line in said:
            expect(TOKEN in line or self.there.address in line).to_equal(False)


class TryingTest(_Linked):
    def setUp(self) -> None:
        super().setUp()
        self.temperature: Any = None

    def _try(self) -> Any:
        answer = self.client.post("/api/home_assistant/test")
        expect(answer.status_code).to_equal(200)
        self.temperature = answer.get_json()["temperature"]
        return answer.get_json()["problem"]

    def test_it_sends_a_message_and_runs_no_script(self) -> None:
        self._link(script="script.printer")
        expect(self._try()).to_equal(None)
        ((path, _),) = self.there.told()
        expect(path).to_equal("/api/services/notify/send_message")
        expect(
            ("GET", "/api/states/script.printer", None) in self.there.asked
        ).to_equal(True)

    def test_it_says_what_is_wrong_at_once(self) -> None:
        self._link(script="script.gone")
        expect(self._try()).to_equal("unknown_target")
        self._save(token="another", script="")
        expect(self._try()).to_equal("token_refused")
        self.there.instead = (503, {})
        expect(self._try()).to_equal("unreachable")
        expect(self.slept).to_equal([])

    def test_it_tells_the_temperature_it_read(self) -> None:
        self.there.warm("21.46")
        self._link(sensor="sensor.shed")
        expect(self._try()).to_equal(None)
        expect(self.temperature).to_equal({"degrees": 21.5, "unit": "°C"})
        self._save(sensor="sensor.gone")
        expect(self._try()).to_equal("unknown_target")
        expect(self.temperature).to_equal(None)
        self.there.warm("unavailable")
        self._save(sensor="sensor.shed")
        self.there.asked.clear()
        expect(self._try()).to_equal("no_temperature")
        # The message came all the same.
        expect(len(self.there.told())).to_equal(1)

    def test_what_is_switched_is_looked_for_and_no_more(self) -> None:
        self.there.entities.add("switch.heater")
        self._link(notify="", heater="switch.heater", heater_timer="timer.heater")
        expect(self._try()).to_equal("unknown_target")
        self.there.entities.add("timer.heater")
        expect(self._try()).to_equal(None)
        self._save(fan="switch.air", fan_timer="timer.air")
        expect(self._try()).to_equal("unknown_target")
        self.there.entities.update(("switch.air", "timer.air"))
        expect(self._try()).to_equal(None)
        self._save(light="light.strip")
        expect(self._try()).to_equal("unknown_target")
        self.there.entities.add("light.strip")
        expect(self._try()).to_equal(None)
        expect(self.there.told()).to_equal([])

    def test_something_else_at_the_address_is_said(self) -> None:
        self._link(notify="")
        self.there.instead = (404, {})
        expect(self._try()).to_equal("unreachable")

    def test_the_link_alone_can_be_tried(self) -> None:
        self._link(notify="", enabled=False)
        expect(self._try()).to_equal(None)
        expect(self.there.asked).to_equal([("GET", "/api/", None)])

    def test_there_is_nothing_to_try_without_an_address_and_a_token(self) -> None:
        answer = self.client.post("/api/home_assistant/test")
        expect(answer.status_code).to_equal(400)


class TemperatureTest(_Linked):
    def test_it_is_read_from_the_sensor_that_was_named(self) -> None:
        self.there.warm("70.2", "°F")
        self._link(sensor="sensor.shed")
        expect(home_assistant.temperature()).to_equal((70.2, "°F"))
        expect(self.there.asked).to_equal([("GET", "/api/states/sensor.shed", None)])

    def test_zero_has_no_sign(self) -> None:
        self.there.warm("-0.04")
        self._link(sensor="sensor.shed")
        expect(str(home_assistant.temperature())).to_equal("(0.0, '°C')")

    def test_nothing_is_asked_without_a_sensor_or_once_it_is_off(self) -> None:
        self._link()
        expect(home_assistant.temperature()).to_equal(None)
        self._save(sensor="sensor.shed", enabled=False)
        expect(home_assistant.temperature()).to_equal(None)
        expect(self.there.asked).to_equal([])

    def test_what_is_no_temperature_is_not_taken_for_one(self) -> None:
        self._link(sensor="sensor.shed")
        self.there.warm("55", "%")
        expect(home_assistant.temperature()).to_equal(None)
        for no_number in ("unavailable", "unknown", "", "nan", "inf", "-5000"):
            self.there.warm(no_number)
            expect(home_assistant.temperature()).to_equal(None)
        for said in ([], {}, {"state": None}, {"state": "20"}, "x" * 100_000):
            self.there.states["sensor.shed"] = said
            expect(home_assistant.temperature()).to_equal(None)

    def test_an_answer_without_end_is_not_read_whole(self) -> None:
        self._link(sensor="sensor.shed")
        self.there.warm("20")
        expect(home_assistant.temperature()).to_equal((20.0, "°C"))
        self.there.states["sensor.shed"]["more"] = "x" * 100_000
        expect(home_assistant.temperature()).to_equal(None)

    def test_home_assistant_out_of_reach_is_not_insisted_upon(self) -> None:
        self._link(sensor="sensor.shed")
        self.there.instead = (503, {})
        expect(home_assistant.temperature()).to_equal(None)
        expect(self.slept).to_equal([])
        expect(self._shown()["last"]).to_equal(None)


class StateTest(_Linked):
    def test_what_is_no_state_is_not_taken_for_one(self) -> None:
        self._link()
        for said in ([], "off", None, {}, {"state": None}, {"state": ["off"]}):
            self.there.states["switch.heater"] = said
            known = home_assistant.state_of(home_assistant.set_up(), "switch.heater")
            expect(known).to_equal(None)

    def test_an_answer_that_has_no_end_is_not_waited_for(self) -> None:
        there: socket.socket = socket.create_server(("127.0.0.1", 0))
        with there:

            def drip() -> None:
                talk, _ = there.accept()
                with talk:
                    talk.sendall(b"HTTP/1.1 200 OK\r\nX: ")
                    try:
                        while True:
                            talk.sendall(b"-")
                            time.sleep(0.02)
                    except OSError:
                        # Nobody listens any more.
                        pass

            thread = threading.Thread(target=drip)
            thread.start()
            self.addCleanup(thread.join)
            self._link(address=f"http://127.0.0.1:{there.getsockname()[1]}")
            with patch("mariner.server.home_assistant._TIMEOUT_SECS", 0.1):
                try:
                    home_assistant.read(home_assistant.set_up(), "script.lid")
                    code = ""
                except home_assistant.Problem as problem:
                    code = problem.code
            expect(code).to_equal("no_answer")


class TellingTest(_Linked):
    def test_what_sends_does_not_keep_mariner_from_stopping(self) -> None:
        with patch("threading.Thread") as thread:
            home_assistant.start()
        expect(thread.call_args.kwargs["daemon"]).to_equal(True)
        thread.return_value.start.assert_called_once_with()

    def test_nothing_is_held_before_it_is_started(self) -> None:
        home_assistant.tell(Event.PRINT_FINISHED, "part.ctb")
        expect(home_assistant._waiting.qsize()).to_equal(0)

    def test_telling_never_waits_and_holds_only_so_much(self) -> None:
        with patch("threading.Thread.start"):
            home_assistant.start()
        for _ in range(home_assistant.HELD_AT_MOST + 5):
            home_assistant.tell(Event.FILE_RECEIVED, "part.ctb")
        expect(home_assistant._waiting.qsize()).to_equal(home_assistant.HELD_AT_MOST)

    def test_a_failure_does_not_end_what_sends(self) -> None:
        with patch("threading.Thread.start"):
            home_assistant.start()
        home_assistant.tell(Event.FILE_RECEIVED, "a.ctb")
        home_assistant.tell(Event.PRINT_FINISHED, "b.ctb")
        with patch(
            "mariner.server.home_assistant.send", side_effect=[ValueError(TOKEN), None]
        ):
            home_assistant.send_next()
            home_assistant.send_next()
        expect(home_assistant._waiting.qsize()).to_equal(0)
        said = messages(self.warned)
        expect(any("ValueError" in line for line in said)).to_equal(True)
        expect(any(TOKEN in line for line in said)).to_equal(False)
