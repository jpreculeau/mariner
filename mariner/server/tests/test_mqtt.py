import itertools
import json
import os
import signal
import socket
import ssl
import stat
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List
from unittest import TestCase
from unittest.mock import Mock, patch

from pyexpect import expect

from mariner.printer import PrinterState
from mariner.server import (
    home_assistant,
    homekit,
    how_it_goes,
    mqtt,
    outgoing,
    state,
)
from mariner.server.app import app
from mariner.server.home_assistant import Event
from mariner.server.tests.broker import Broker, until
from mariner.tests.logs import expect_warnings, messages

SECRET = "not to be told"


def _hours() -> Iterator[float]:
    """A clock that is an hour later at each look."""
    return itertools.count(0.0, 3600.0)


class _WithABroker(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.mqtt")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "s"
        for forget in (
            state.forget,
            home_assistant.forget,
            how_it_goes.forget,
            homekit.forget,
            mqtt.forget,
        ):
            forget()
            self.addCleanup(forget)
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(self.root)),
            patch("mariner.config._get_config", return_value={}),
            patch("mariner.server.auth.let_in", return_value=True),
            patch("mariner.server.mqtt.EVERY_SECS", 0.02),
            # Long enough for a computer that is busy: shorter where nothing is
            # to come.
            patch("mariner.server.mqtt.TIMEOUT_SECS", 5.0),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        self.there = Broker(self)
        self.failed: List[str] = []
        self.client = app.test_client()

    def _save(self, **given: Any) -> Any:
        return self.client.post("/api/mqtt", json=given)

    def _link(self, **more: Any) -> None:
        answer = self._save(
            **{"enabled": True, "host": "127.0.0.1", "port": self.there.port, **more}
        )
        expect(answer.status_code).to_equal(200)

    def _shown(self) -> Any:
        return self.client.get("/api/mqtt").get_json()

    def _tell(self) -> None:
        """Speak to the broker, again and again, for as long as the test runs."""
        stopped: threading.Event = threading.Event()

        def go_on() -> None:
            while not stopped.is_set():
                try:
                    mqtt._once()
                except outgoing.Problem as problem:
                    self.failed.append(problem.code)
                    stopped.wait(0.02)

        thread: threading.Thread = threading.Thread(target=go_on, daemon=True)

        def stop() -> None:
            stopped.set()
            mqtt._changed.set()
            thread.join(5)
            expect(thread.is_alive()).to_equal(False)

        thread.start()
        self.addCleanup(stop)

    def _told(self, last: str) -> List[str]:
        return [words for topic, words, _ in self.there.said if topic.endswith(last)]

    def _state(self) -> Dict[str, Any]:
        return json.loads(self.there.kept["meepearl/state"])


class SettingsTest(_WithABroker):
    def test_it_is_off_until_it_is_set_up(self) -> None:
        expect(self._shown()).to_equal(
            {
                "enabled": False,
                "host": "",
                "port": 1883,
                "secured": False,
                "user": "",
                "topic": "meepearl",
                "discovery": True,
                "matterbridge": False,
                "language": "en",
                "password_set": False,
                "prints_followed": True,
                "last": None,
            }
        )
        expect(self.root.exists()).to_equal(False)

    def test_the_password_is_kept_for_meepearl_alone_and_never_told(self) -> None:
        answer = self._save(host="broker.local", user="me", password=SECRET)
        for told in (answer, self.client.get("/api/mqtt")):
            expect(told.get_json()["password_set"]).to_equal(True)
            expect(SECRET in told.get_data(as_text=True)).to_equal(False)
        kept = self.root / "mqtt.json"
        expect(SECRET in kept.read_text()).to_equal(True)
        expect(stat.S_IMODE(os.stat(kept).st_mode)).to_equal(0o600)
        expect(any(SECRET in said for said in messages(self.warned))).to_equal(False)

    def test_an_ipv6_address_is_kept_as_it_is_typed(self) -> None:
        self._save(host="[fd00::1]")
        expect(self._shown()["host"]).to_equal("[fd00::1]")
        expect(mqtt._where(mqtt._held())).to_equal(["fd00::1"])

    def test_the_password_does_not_go_to_another_broker(self) -> None:
        self._save(host="broker.local", user="me", password=SECRET)
        expect(self._save(topic="saturn").get_json()["password_set"]).to_equal(True)
        for elsewhere in ({"host": "other.local"}, {"port": 1884}, {"secured": True}):
            self._save(host="broker.local", port=1883, secured=False, password=SECRET)
            expect(self._save(**elsewhere).get_json()["password_set"]).to_equal(False)

    def test_what_cannot_be_used_is_not_kept(self) -> None:
        for wrong in (
            {},
            {"unknown": 1},
            {"id": "0123456789ab"},
            {"enabled": 1},
            {"enabled": True},
            {"port": 0},
            {"port": "1883"},
            {"port": True},
            {"host": "mqtt://broker.local"},
            {"host": "broker.local:1883"},
            {"host": "me@broker.local"},
            {"host": "broker.local/x"},
            {"host": "bro ker"},
            {"topic": ""},
            {"topic": "/meepearl"},
            {"topic": "a/#"},
            {"topic": "a/+/b"},
            {"language": "de"},
            {"user": "a\nb"},
            {"user": "\ud800"},
            {"password": "alone"},
        ):
            answer = self._save(**wrong)
            expect((wrong, answer.status_code)).to_equal((wrong, 400))
            expect(answer.get_json()["code"]).to_equal("mqtt_not_valid")
        expect(self.root.exists()).to_equal(False)

    def test_it_is_answered_at_home_alone(self) -> None:
        for path in ("/api/mqtt", "/api/mqtt/test"):
            answer = self.client.post(
                path, json={}, environ_base={"REMOTE_ADDR": "203.0.113.5"}
            )
            expect(answer.status_code).to_equal(403)

    def test_what_is_kept_and_broken_turns_it_off(self) -> None:
        self._link()
        (self.root / "mqtt.json").write_text('{"enabled": true}')
        expect(self._shown()["enabled"]).to_equal(False)


class TellingTest(_WithABroker):
    def _note(self, state: PrinterState, **details: Any) -> None:
        how_it_goes.note(state, "figures/bust.ctb", 42.123, details)

    def test_how_a_print_goes_is_told_as_it_changes(self) -> None:
        self._link(user="me", password=SECRET)
        self._tell()
        until(lambda: self.there.kept)
        expect(self.there.users).to_equal([("me", SECRET)])
        expect("meepearl/state" in self.there.kept).to_equal(False)
        self._note(
            PrinterState.PRINTING,
            current_layer=12,
            layer_count=90,
            time_left_secs=3590,
            ends_at=1_800_000_010,
        )
        until(lambda: "meepearl/state" in self.there.kept)
        expect(self._state()).to_equal(
            {
                "state": "printing",
                "file": "bust.ctb",
                "progress": 42.1,
                "layer": 12,
                "layers": 90,
                "minutes_left": 60,
                "ends_at": "2027-01-15T08:00:00+00:00",
                "waiting": None,
                "starts_at": None,
            }
        )
        self._note(PrinterState.IDLE)
        until(lambda: self._state()["state"] == "idle")
        expect(self._state()["file"]).to_equal(None)
        # Nothing new, nothing said.
        told = len(self.there.said)
        self._note(PrinterState.IDLE)
        threading.Event().wait(0.1)
        expect(len(self.there.said)).to_equal(told)
        self._save(enabled=False)
        # Nothing is left behind.
        until(lambda: not self.there.kept)
        until(lambda: self.there.left == 2)

    def test_what_happens_is_told_without_being_kept(self) -> None:
        self._link()
        home_assistant.heard_by(mqtt.note_event)
        self._tell()
        home_assistant.tell(Event.PRINT_FINISHED, "figures/bust.ctb")

        def told() -> List[Any]:
            return [one for one in self.there.said if one[0] == "meepearl/event"]

        until(told)
        ((_, words, kept),) = told()
        expect(json.loads(words)).to_equal(
            {"event_type": "print_finished", "file": "bust.ctb"}
        )
        expect(kept).to_equal(False)
        until(lambda: not mqtt._events)

    def test_home_assistant_makes_a_device_of_it(self) -> None:
        self._link(topic="forge/saturn", language="fr")
        self._tell()
        until(lambda: len(self.there.kept) == 2)
        (topic,) = [one for one in self.there.kept if one.startswith("homeassistant/")]
        said = json.loads(self.there.kept[topic])
        unique = topic.split("/")[2]
        expect(said["device"]["identifiers"]).to_equal([unique])
        expect(said["availability_topic"]).to_equal("forge/saturn/availability")
        for name, one in said["components"].items():
            expect(one["unique_id"]).to_equal(f"{unique}_{name}")
            last = "event" if name == "event" else "state"
            expect(one["state_topic"]).to_equal(f"forge/saturn/{last}")
        expect(said["components"]["layer"]["name"]).to_equal("Couche")
        # What the templates look for is what is told.
        self._note(PrinterState.IDLE)
        until(lambda: "forge/saturn/state" in self.there.kept)
        state = json.loads(self.there.kept["forge/saturn/state"])
        expect({*said["components"]} - {"event"}).to_equal({*state})
        # It goes by the name of the printer, which can change.
        with patch("mariner.config.get_printer_display_name", return_value="Pearl"):
            until(lambda: '"name": "Pearl"' in self.there.kept[topic])
        self._save(discovery=False)
        until(lambda: topic not in self.there.kept)
        expect({*self.there.kept}).to_equal(
            {"forge/saturn/availability", "forge/saturn/state"}
        )

    def test_matterbridge_makes_two_sensors_of_it(self) -> None:
        start: str = "matterbridge/meepearl_"

        def said(which: str, what: str) -> Any:
            (words,) = [
                json.loads(words)
                for topic, words in self.there.kept.items()
                if topic.startswith(start) and topic.endswith(f"_{which}/{what}/root")
            ]
            return words

        def shown(which: str) -> Any:
            now = said(which, "state")
            is_known = now["BridgedDeviceBasicInformation"]["reachable"]
            return now["OccupancySensing"]["occupancy"]["occupied"] if is_known else "?"

        self._link(language="fr")
        self._tell()
        until(lambda: self._told("availability") == ["online"])
        expect([one for one in self.there.kept if one.startswith(start)]).to_equal([])
        name = "Une imprimante au nom sans fin, é" * 3
        with patch("mariner.config.get_printer_display_name", return_value=name):
            self._save(matterbridge=True)
            until(lambda: len([o for o in self.there.kept if o.startswith(start)]) == 4)
            # It may tell them again under the real name after this.
            for which, words in homekit.WORDS["fr"].items():
                about = said(which, "config")
                expect(about["deviceTypes"]).to_equal(["OccupancySensor"])
                told = about["clusters"]["BridgedDeviceBasicInformation"]
                expect(told["nodeLabel"].startswith(f"{words} (Une")).to_equal(True)
                # Not that of another printer whose name begins the same.
                expect(
                    told["nodeLabel"].endswith(f" {mqtt._held()['id'][-4:]})")
                ).to_equal(True)
                for one in told.values():
                    expect(0 < len(one.encode()) <= 32).to_equal(True)
        expect((shown("printing"), shown("needs_you"))).to_equal(("?", False))
        self._note(PrinterState.PRINTING)
        until(lambda: shown("printing") is True)
        homekit.note_event(Event.PRINT_FINISHED, "a.ctb")
        until(lambda: shown("needs_you") is True)
        self._note(PrinterState.IDLE)
        until(lambda: shown("printing") is False)
        # One is told, then the other.
        until(lambda: len(self._told("/state/root")) % 2 == 0)
        # Said twice, for a sensor that was not made yet the first time; then
        # nothing more of what stays as it is.
        count = len(self._told("/state/root"))
        with patch("mariner.server.mqtt.MADE_WITHIN_SECS", 1):
            self._save(matterbridge=True)
            until(lambda: len(self._told("/state/root")) >= count + 6)
            time.sleep(0.2)
        expect(len(self._told("/state/root"))).to_equal(count + 6)
        # Off: Matterbridge takes the sensors away.
        self._save(matterbridge=False)
        until(lambda: not [one for one in self.there.kept if one.startswith(start)])
        config_first = [topic for topic, *_ in self.there.said if start in topic]
        expect(config_first[0].endswith("/config/root")).to_equal(True)

    def test_matterbridge_knows_when_nobody_tells_it_any_more(self) -> None:
        self._link(matterbridge=True)
        self._tell()
        self._note(PrinterState.PRINTING)
        until(lambda: "true" in str(self.there.kept))
        with patch("mariner.server.mqtt._withdraw"):
            self._save(enabled=False)
            until(lambda: self.there.kept["meepearl/availability"] == "offline")
            until(lambda: mqtt._changed.is_set() is False)
        kept = [w for t, w in self.there.kept.items() if t.endswith("/state/root")]
        expect(len(kept)).to_equal(2)
        for words in kept:
            expect(json.loads(words)).to_equal(
                {"BridgedDeviceBasicInformation": {"reachable": False}}
            )

    def _told_to_stop(self, how: signal.Signals) -> None:
        ended: Mock = Mock()
        for asked in (signal.SIGTERM, signal.SIGINT):
            self.addCleanup(signal.signal, asked, signal.signal(asked, ended))
        mqtt.start()
        if mqtt._held()["enabled"]:
            until(lambda: "true" in str(self.there.kept))
        os.kill(os.getpid(), how)
        until(lambda: ended.called)
        # It is as it was without this that Meepearl ends.
        ended.assert_called_once()
        expect(ended.call_args.args[0]).to_equal(how)
        for asked in (signal.SIGTERM, signal.SIGINT):
            expect(signal.getsignal(asked)).to_equal(ended)
        names = [thread.name for thread in threading.enumerate()]
        expect("mqtt" in names).to_equal(False)

    def test_the_sensors_do_not_answer_once_meepearl_is_stopped(self) -> None:
        self._link(matterbridge=True)
        self._note(PrinterState.PRINTING)
        for times, how in enumerate((signal.SIGTERM, signal.SIGINT), 1):
            with self.subTest(how):
                self._told_to_stop(how)
                until(lambda: self.there.left == times)
                kept = [
                    w for t, w in self.there.kept.items() if t.endswith("/state/root")
                ]
                away = {"BridgedDeviceBasicInformation": {"reachable": False}}
                expect([json.loads(words) for words in kept]).to_equal([away] * 2)
                expect(self.there.kept["meepearl/availability"]).to_equal("offline")
                mqtt._leaving.clear()

    def test_what_does_not_stop_meepearl_does_not_silence_it(self) -> None:
        # As a script does to what it runs in the background.
        ended: Mock = Mock()
        for asked, how in ((signal.SIGTERM, ended), (signal.SIGINT, signal.SIG_IGN)):
            self.addCleanup(signal.signal, asked, signal.signal(asked, how))
        mqtt.start()
        os.kill(os.getpid(), signal.SIGINT)
        time.sleep(0.05)
        expect(mqtt._leaving.is_set()).to_equal(False)
        os.kill(os.getpid(), signal.SIGTERM)
        until(lambda: ended.called)
        expect(signal.getsignal(signal.SIGINT)).to_equal(signal.SIG_IGN)

    def test_what_is_off_does_not_hold_the_end_of_meepearl_up(self) -> None:
        began = time.monotonic()
        self._told_to_stop(signal.SIGTERM)
        expect(time.monotonic() - began < 1).to_equal(True)

    def test_a_name_that_cannot_be_written_does_not_hold_the_rest_up(self) -> None:
        self._link(matterbridge=True)
        with patch(
            "mariner.config.get_printer_display_name", return_value="Pearl \ud83d"
        ):
            described = mqtt._described(mqtt._held())
        expect(["(Pearl)" in one for one in described.values()]).to_equal([True] * 2)

    def test_matterbridge_is_told_of_another_name(self) -> None:
        self._link(matterbridge=True)
        self._tell()
        with patch("mariner.config.get_printer_display_name", return_value="Pearl"):
            until(lambda: str(self.there.kept).count("(Pearl)") == 2)

    def test_the_broker_says_it_when_meepearl_is_gone(self) -> None:
        self._link()
        self._tell()
        until(lambda: self._told("availability") == ["online"])
        self.there.cut()
        # And it comes back by itself.
        until(lambda: self._told("availability") == ["online", "offline", "online"])
        expect(self.failed[0]).to_equal("unreachable")

    def test_a_link_removed_while_cut_off_leaves_nothing(self) -> None:
        self._link()
        self._tell()
        until(lambda: len(self.there.kept) == 2)
        self.there.answer = 3
        self.there.cut()
        until(lambda: "refused" in self.failed)
        self.there.answer = 0
        with patch("mariner.server.mqtt._tell_all"):
            self._save(enabled=False)
            until(lambda: not self.there.kept)

    def test_what_no_longer_works_is_off_line_and_can_still_be_removed(self) -> None:
        self._link()
        self._tell()
        until(lambda: len(self.there.kept) == 2)
        self.there.answer = 5
        self._save(user="me", password="wrong")
        until(lambda: "refused" in self.failed)
        expect(self.there.kept["meepearl/availability"]).to_equal("offline")
        self.there.answer = 0
        with patch("mariner.server.mqtt._tell_all"):
            self._save(enabled=False)
            until(lambda: not self.there.kept)

    def test_what_was_left_before_a_restart_is_removed_too(self) -> None:
        self._link()
        self._tell()
        until(lambda: len(self.there.kept) == 2)
        self.there.answer = 3
        self.there.cut()
        until(lambda: "refused" in self.failed)
        mqtt._left_there = None
        mqtt._take_up()
        self.there.answer = 0
        with patch("mariner.server.mqtt._tell_all"):
            self._save(enabled=False)
            until(lambda: not self.there.kept)

    def _put_back(self, **changes: Any) -> None:
        """As a backup would have it."""
        held, _ = mqtt.restored({**mqtt.saved(), **changes})
        with state.keeping():
            state.write(mqtt._KEPT_AS, json.dumps(held).encode())

    def test_put_back_under_another_name_it_is_there_once(self) -> None:
        self._link(matterbridge=True)
        was = mqtt._held()["id"]
        self._tell()
        self._note(PrinterState.IDLE)
        until(lambda: len([one for one in self.there.kept if was in one]) == 5)
        self._put_back(id="0123456789ab")
        mqtt.is_set_up_anew()
        until(lambda: not [one for one in self.there.kept if was in one])
        until(
            lambda: "homeassistant/device/meepearl_0123456789ab/config"
            in self.there.kept
        )
        expect(self.there.kept["meepearl/availability"]).to_equal("online")

    def test_one_without_a_name_keeps_the_one_it_has(self) -> None:
        self._link()
        was = mqtt._held()["id"]
        self._put_back(id="")
        expect(mqtt._held()["id"]).to_equal(was)

    def test_what_was_put_back_just_before_a_stop_leaves_nothing(self) -> None:
        self._link()
        thread = threading.Thread(target=mqtt._go_on_for_ever, daemon=True)
        thread.start()
        until(lambda: len(self.there.kept) == 2)
        self._put_back(topic="other")
        # Stopped before it has noticed.
        mqtt._leaving.set()
        mqtt._changed.set()
        thread.join(5)
        expect(thread.is_alive()).to_equal(False)
        left = [one for one in self.there.kept if one.startswith("meepearl/")]
        expect(left).to_equal([])

    def test_a_plain_stop_takes_nothing_back(self) -> None:
        self._link()
        thread = threading.Thread(target=mqtt._go_on_for_ever, daemon=True)
        thread.start()
        until(lambda: len(self.there.kept) == 2)
        mqtt._leaving.set()
        mqtt._changed.set()
        thread.join(5)
        expect(self.there.kept["meepearl/availability"]).to_equal("offline")
        expect(len(self.there.kept)).to_equal(2)

    def test_what_the_broker_does_not_take_back_is_said(self) -> None:
        self._link()
        self._tell()
        until(lambda: len(self.there.kept) == 2)
        self.there.deaf = True
        with patch("mariner.server.mqtt.LEAVE_SECS", 0.1):
            self._save(enabled=False)
            until(lambda: any("is left" in said for said in messages(self.warned)))

    def test_a_broker_that_hangs_up_is_called_less_and_less(self) -> None:
        self._link()
        self.there.hangs_up = "when told"
        waits: List[float] = []

        def wait(secs: float) -> bool:
            waits.append(secs)
            return False

        tries = mqtt._Tries()
        mqtt._changed.clear()
        with patch("mariner.server.mqtt._changed.wait", wait):
            for _ in range(9):
                tries.one_more()
        expect(waits).to_equal([5, 10, 20, 40, 80, 160, 300, 300, 300])
        expect(len(messages(self.warned))).to_equal(2)
        expect(self._shown()["last"]["problem"]).to_equal("unreachable")
        # It had gone well for long: soon again.
        with patch("mariner.server.mqtt._changed.wait", wait):
            with patch("mariner.server.mqtt.time.monotonic", side_effect=_hours()):
                with patch("mariner.server.mqtt._once", side_effect=OSError):
                    tries.one_more()
        expect(waits[-1]).to_equal(5)

    def test_another_topic_takes_the_place_of_the_first(self) -> None:
        self._link()
        self._tell()
        until(lambda: len(self.there.kept) == 2)
        self._save(topic="saturn")
        until(lambda: "saturn/availability" in self.there.kept)
        expect("meepearl/availability" in self.there.kept).to_equal(False)

    def test_a_broker_gone_for_good_does_not_hold_up_the_next(self) -> None:
        self._link()
        self._tell()
        until(lambda: self.there.kept)
        other = Broker(self)
        self.there._listening.close()
        self.there.answer = None
        # The one that is gone is waited for; the next is tried again and again.
        with patch("mariner.server.mqtt.TIMEOUT_SECS", 0.5):
            self._save(port=other.port)
            until(lambda: "meepearl/availability" in other.kept)
        left = [said for said in messages(self.warned) if "is left" in said]
        expect(len(left)).to_equal(1)

    def test_what_the_broker_did_not_get_is_told_again(self) -> None:
        self._link()
        self._tell()
        until(lambda: self.there.kept)
        self.there.deaf = True
        mqtt.note_event(Event.PRINT_FINISHED, "bust.ctb")
        until(lambda: self._told("/event"))
        self.there.deaf = False
        self.there.cut()
        until(lambda: len(self._told("/event")) == 2)
        until(lambda: not mqtt._events)

    def test_old_news_is_told_no_more(self) -> None:
        self._link()
        mqtt.note_event(Event.PRINT_STARTED, "bust.ctb")
        with patch("mariner.server.mqtt.NEWS_SECS", -1):
            self._tell()
            until(lambda: not mqtt._events)
        mqtt.note_event(Event.PRINT_FINISHED, "bust.ctb")
        until(lambda: self._told("/event"))
        expect("print_finished" in self._told("/event")[0]).to_equal(True)

    def test_the_words_are_there_in_both_languages(self) -> None:
        for words in mqtt._WORDS.values():
            expect({*words}).to_equal({*mqtt._AS, "event"})


class TrialTest(_WithABroker):
    def _try(self) -> Any:
        return self.client.post("/api/mqtt/test").get_json()["problem"]

    def test_a_trial_says_what_is_wrong_and_tells_nothing(self) -> None:
        self._link()
        expect(self._try()).to_equal(None)
        self.there.answer = 5
        expect(self._try()).to_equal("refused")
        self.there.answer = None
        with patch("mariner.server.mqtt.TIMEOUT_SECS", 0.5):
            expect(self._try()).to_equal("no_answer")
        # As a secured port that is spoken to in the clear.
        self.there.hangs_up = "at once"
        expect(self._try()).to_equal("no_answer")
        expect(self.there.said).to_equal([])
        self.there._listening.close()
        self._save(port=1)
        expect(self._try()).to_equal("unreachable")

    def test_each_address_of_a_name_is_tried(self) -> None:
        self._link(host="two.local")
        found: Callable[..., Any] = socket.getaddrinfo

        def both(host: str, *more: Any, **named: Any) -> Any:
            if host != "two.local":
                return found(host, *more, **named)
            return [(2, 1, 6, "", (one, 0)) for one in ("127.0.0.9", "127.0.0.1")]

        with patch("mariner.server.mqtt.socket.getaddrinfo", both):
            expect(self._try()).to_equal(None)

    def test_a_certificate_that_is_not_known(self) -> None:
        self._link(secured=True)
        for error, why in (
            (ssl.SSLCertVerificationError("no"), "certificate"),
            (ssl.SSLError("no"), "no_answer"),
            (ConnectionResetError("no"), "no_answer"),
            (ConnectionRefusedError("no"), "unreachable"),
            (TimeoutError("The handshake operation timed out"), "no_answer"),
            (TimeoutError("timed out"), "unreachable"),
        ):
            with patch("paho.mqtt.client.Client.connect", side_effect=error):
                expect(self._try()).to_equal(why)

    def test_nothing_goes_in_the_clear_outside_of_home(self) -> None:
        self._link(user="me", password=SECRET)
        with patch(
            "mariner.server.mqtt.socket.getaddrinfo",
            return_value=[(2, 1, 6, "", ("203.0.113.5", 1883))],
        ):
            expect(self._try()).to_equal("not_secured")
        expect(self.there.names).to_equal([])

    def test_there_is_nothing_to_try_before_it_is_set_up(self) -> None:
        expect(self.client.post("/api/mqtt/test").status_code).to_equal(400)
