import io
import logging
import re
import socket
import stat
import struct
import tempfile
import threading
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, List
from unittest import TestCase
from unittest.mock import Mock, patch

from pyexpect import expect

from mariner.printer import PrinterState
from mariner.server import home_assistant, homekit, how_it_goes, state
from mariner.server.app import app
from mariner.server.home_assistant import Event
from mariner.server.tests.broker import until
from mariner.tests.logs import expect_warnings, messages
from mariner.vendor.pyhap import hap_handler, util


def _free_port() -> int:
    with socket.socket() as looking:
        looking.bind(("127.0.0.1", 0))
        return int(looking.getsockname()[1])


class HomeKitTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(self, "mariner.server.homekit")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "s"
        for forget in (
            state.forget,
            home_assistant.forget,
            how_it_goes.forget,
            homekit.forget,
        ):
            forget()
            self.addCleanup(forget)
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(self.root)),
            patch("mariner.config._get_config", return_value={}),
            patch("mariner.server.auth.let_in", return_value=True),
            patch("mariner.server.homekit.EVERY_SECS", 0.02),
            # Heard, and called out, on this computer alone.
            patch("mariner.server.homekit._own_address", return_value="127.0.0.1"),
            patch("mariner.server.homekit.PORT", _free_port()),
            patch.dict(app.config, WTF_CSRF_ENABLED=False),
        ):
            self.enterContext(replaced)
        self.client = app.test_client()

    def test_json_is_as_the_telephones_expect_it(self) -> None:
        said = {"b": "é", "a": [1, True, None]}
        expect(util.to_hap_json(said)).to_equal('{"b":"é","a":[1,true,null]}'.encode())
        expect(util.to_sorted_hap_json(said)).to_equal(
            '{"a":[1,true,null],"b":"é"}'.encode()
        )
        expect(util.from_hap_json(util.to_hap_json(said))).to_equal(said)
        for refused in (b'"\\ud800"', b'"\xed\xa0\x80"', b"NaN", b"1e999", b"{"):
            with self.subTest(refused=refused), self.assertRaises(ValueError):
                util.from_hap_json(refused)

    def test_what_is_known_to_write_past_its_memory_is_not_installed(self) -> None:
        lock = Path(__file__).parents[3] / "poetry.lock"
        expect('name = "orjson"' in lock.read_text()).to_equal(False)

    def _save(self, enabled: bool) -> Any:
        answer = self.client.post(
            "/api/homekit", json={"enabled": enabled, "language": "fr"}
        )
        expect(answer.status_code).to_equal(200)
        return answer.get_json()

    def _shown(self) -> Any:
        return self.client.get("/api/homekit").get_json()

    def _run(self) -> None:
        stopped: threading.Event = threading.Event()

        def go_on() -> None:
            while not stopped.is_set():
                homekit._once()

        thread: threading.Thread = threading.Thread(target=go_on, daemon=True)

        def stop() -> None:
            stopped.set()
            homekit._changed.set()
            thread.join(10)
            expect(thread.is_alive()).to_equal(False)

        thread.start()
        self.addCleanup(stop)

    def _sensors(self) -> Any:
        printer = homekit._driver.accessory
        return tuple(
            printer.get_service(service).get_characteristic(name).value
            for service, name in (
                ("OccupancySensor", "OccupancyDetected"),
                ("OccupancySensor", "StatusActive"),
                ("MotionSensor", "MotionDetected"),
            )
        )

    def test_it_is_off_until_it_is_asked_for(self) -> None:
        expect(self._shown()).to_equal(
            {
                "enabled": False,
                "possible": True,
                "paired": None,
                "code": None,
                "problem": None,
                "prints_followed": True,
            }
        )
        expect(self.root.exists()).to_equal(False)

    def test_the_code_is_shown_until_an_iphone_is_paired(self) -> None:
        homekit._said = "OSError: before"
        self._save(True)
        self._run()
        until(lambda: self._shown()["code"])
        expect(self._shown()["code"]).to_match(r"^\d{3}-\d\d-\d{3}$")
        expect(self._shown()["paired"]).to_equal(False)
        expect(homekit._said).to_equal(None)
        kept = self.root / "homekit.keys"
        expect(stat.S_IMODE(kept.stat().st_mode)).to_equal(0o600)
        self._pair()
        shown = self._shown()
        expect((shown["paired"], shown["code"])).to_equal((True, None))
        # Switched off, the pairing is gone for good.
        self._save(False)
        until(lambda: not kept.exists())
        self._save(True)
        until(lambda: self._shown()["code"])

    def _pair(self) -> None:
        homekit._driver.pair(
            b"4D4A4B4C-0000-4000-8000-000000000000", b"0" * 32, b"\x01"
        )

    def test_off_then_on_at_once_leaves_no_pairing(self) -> None:
        self._save(True)
        self._run()
        until(lambda: self._shown()["code"])
        self._pair()
        self._save(False)
        self._save(True)
        until(lambda: self._shown()["code"])

    def test_what_is_shown_is_not_of_before_the_last_change(self) -> None:
        with patch("mariner.server.homekit.EVERY_SECS", 1.0):
            self._save(True)
            self._run()
            until(lambda: self._shown()["code"])
            self._pair()
            self._save(False)
            shown = self._save(True)
            expect((shown["paired"], shown["code"])).to_equal((None, None))

    def test_the_code_is_told_to_the_page_alone(self) -> None:
        told, noted = io.StringIO(), io.StringIO()
        handler: logging.Handler = logging.StreamHandler(noted)
        logging.getLogger().addHandler(handler)
        self.addCleanup(logging.getLogger().removeHandler, handler)
        codes = []
        with redirect_stdout(told):
            self._save(True)
            self._run()
            until(lambda: self._shown()["code"])
            codes.append(self._shown()["code"])
            self._pair()
            until(lambda: self._shown()["paired"])
            driver = homekit._driver
            # Removed from Home: another code, for another phone. Not before it
            # was seen to be paired, which it is once per turn.
            seen = []
            with patch("mariner.server.homekit._tell", side_effect=seen.append):
                until(lambda: len(seen) > 2)
            client = next(iter(driver.state.paired_clients))
            driver.loop.call_soon_threadsafe(driver.unpair, client)
            until(lambda: self._shown()["code"] not in (None, *codes))
            codes.append(self._shown()["code"])
        expect(re.findall(r"\d{3}-\d\d-\d{3}", told.getvalue())).to_equal([])
        for code in codes:
            expect(code in noted.getvalue()).to_equal(False)

    def test_a_start_that_fails_half_way_frees_the_port(self) -> None:
        self._save(True)
        with patch(
            "mariner.vendor.pyhap.accessory_driver.AsyncZeroconf",
            side_effect=OSError("no network"),
        ):
            for _ in range(2):
                with self.assertRaisesRegex(OSError, "no network"):
                    homekit._once()
        self._run()
        until(lambda: self._shown()["code"])

    def test_strangers_do_not_fill_the_memory(self) -> None:
        self._save(True)
        self._run()
        until(lambda: self._shown()["code"])
        driver = homekit._driver
        there = driver.http_server.connections
        opened: List[socket.socket] = []
        for _ in range(30):
            one = socket.create_connection(("127.0.0.1", homekit.PORT), 5)
            self.addCleanup(one.close)
            opened.append(one)
        # The first to come are told that it is over.
        self._is_shut(opened[21])
        expect(len(there)).to_equal(8)
        # Those that are paired are not counted among them.
        for known in list(there.values()):
            known.hap_crypto = Mock()
        opened.append(socket.create_connection(("127.0.0.1", homekit.PORT), 5))
        self.addCleanup(opened[-1].close)
        until(lambda: len(there) == 9)

    def _is_shut(self, one: socket.socket) -> None:
        try:
            expect(one.recv(1)).to_equal(b"")
        except ConnectionError:
            pass

    def test_a_request_without_an_end_is_not_listened_to_for_ever(self) -> None:
        self._save(True)
        self._run()
        until(lambda: self._shown()["code"])
        with socket.create_connection(("127.0.0.1", homekit.PORT), 5) as stranger:
            asks = b"POST /pair-setup HTTP/1.1\r\nHost: a\r\n"
            stranger.sendall(asks + b"Transfer-Encoding: chunked\r\n\r\n")
            stranger.sendall(b"1\r\nx\r\n" * 16 * 1024)
            there = homekit._driver.http_server.connections
            until(
                lambda: [one._request_body_size for one in there.values()]
                == [16 * 1024]
            )
            try:
                stranger.sendall(b"1\r\nx\r\n")
            except ConnectionError:
                pass
            self._is_shut(stranger)

    def _leaves(self, stranger: socket.socket, size: int) -> Any:
        """The connection of who does not read *size* bytes of answers."""
        there = homekit._driver.http_server.connections
        until(lambda: len(there) == 1)
        (one,) = there.values()
        homekit._driver.loop.call_soon_threadsafe(one.transport.write, b"x" * size)
        return one

    def test_answers_nobody_reads_are_not_kept_for_ever(self) -> None:
        self._save(True)
        self._run()
        until(lambda: self._shown()["code"])
        with socket.create_connection(("127.0.0.1", homekit.PORT), 5) as stranger:
            # More than the network itself keeps for who does not read.
            one = self._leaves(stranger, 16 * 1024 * 1024)
            until(lambda: not homekit._driver.http_server.connections)
            expect(one.transport.get_write_buffer_size()).to_equal(0)

    def test_nor_once_the_connection_is_over(self) -> None:
        self._save(True)
        self._run()
        until(lambda: self._shown()["code"])
        with socket.create_connection(("127.0.0.1", homekit.PORT), 5) as stranger:
            with patch("mariner.server.homekit_accessory._Connection.pause_writing"):
                one = self._leaves(stranger, 16 * 1024 * 1024)
                until(lambda: one.transport.get_write_buffer_size() > 0)
                # What it says is no request: it is closed.
                stranger.sendall(b"nothing\r\n\r\n")
                until(lambda: not homekit._driver.http_server.connections)
                expect(one.transport.get_write_buffer_size() > 0).to_equal(True)
                until(lambda: one.transport.get_write_buffer_size() == 0)

    def test_a_flood_neither_fills_the_journal_nor_takes_all_the_time(self) -> None:
        self._save(True)
        self._run()
        until(lambda: self._shown()["code"])
        noted: List[logging.LogRecord] = []
        handler = logging.Handler()
        handler.emit = noted.append  # type: ignore[method-assign]
        logging.getLogger().addHandler(handler)
        self.addCleanup(logging.getLogger().removeHandler, handler)
        there = homekit._driver.http_server.connections
        many = b"GET /x HTTP/1.1\r\nHost: a\r\n\r\n" * 5000
        no_address = b"GET //[ HTTP/1.1\r\nHost: a\r\n\r\n"
        with self.assertNoLogs("asyncio"), patch(
            "mariner.vendor.pyhap.hap_handler.HAPServerHandler.dispatch",
            autospec=True,
            side_effect=hap_handler.HAPServerHandler.dispatch,
        ) as answers:
            for said, is_reset in ((many, True), (many, False), (no_address, False)):
                before = answers.call_count
                with socket.create_connection(("127.0.0.1", homekit.PORT), 5) as one:
                    until(lambda: len(there) == 1)
                    if is_reset:
                        one.setsockopt(
                            socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0)
                        )
                    try:
                        one.sendall(said)
                    except ConnectionError:
                        pass
                    if not is_reset:
                        self._is_shut_after_answers(one)
                until(lambda: not there)
                # None of the others: who pairs waits for each answer.
                expect(answers.call_count - before <= 1).to_equal(True)
        expect([one.name for one in noted if one.name.startswith("pyhap")]).to_equal([])

    def _is_shut_after_answers(self, one: socket.socket) -> None:
        try:
            while one.recv(4096):
                pass
        except ConnectionError:
            pass

    def test_a_connection_that_is_over_is_not_kept(self) -> None:
        self._save(True)
        self._run()
        until(lambda: self._shown()["code"])
        there = homekit._driver.http_server.connections
        loop = homekit._driver.loop
        with patch.object(loop, "call_later", wraps=loop.call_later) as later:
            with socket.create_connection(("127.0.0.1", homekit.PORT), 5):
                until(lambda: len(there) == 1)
            until(lambda: not there)
        kept = [call for call in later.mock_calls if "abort" in repr(call)]
        expect(kept).to_equal([])

    def test_it_goes_by_a_name_the_network_can_carry(self) -> None:
        for name, shown in (
            ("Saturn", "Saturn"),
            ("a" + "é" * 40, "a" + "é" * 27),
            ("打印机", "Meepearl"),
            ("-", "Meepearl"),
            (None, "Meepearl"),
        ):
            with patch("mariner.config.get_printer_display_name", return_value=name):
                expect((name, homekit._shown_name())).to_equal((name, shown))

    def test_a_long_name_is_shown_in_home(self) -> None:
        with patch("mariner.config.get_printer_display_name", return_value="a" * 64):
            self._save(True)
            self._run()
            until(lambda: self._shown()["code"])

    def test_the_sensors_go_by_the_print(self) -> None:
        self._save(True)
        self._run()
        until(lambda: self._shown()["code"])
        expect(self._sensors()).to_equal((0, False, False))
        how_it_goes.note(PrinterState.PRINTING, "bust.ctb", 3, {})
        until(lambda: self._sensors() == (1, True, False))
        # A silence is not the end of a print.
        how_it_goes.note(PrinterState.CLOSED, "", 0, {})
        until(lambda: self._sensors() == (1, False, False))
        # What needs nobody says nothing.
        homekit.note_event(Event.PRINT_STARTED, "bust.ctb")
        how_it_goes.note(PrinterState.IDLE, "", 0, {})
        homekit.note_event(Event.ROBOT_NOT_DONE, "Lid")
        expect(homekit._needed_at is not None).to_equal(True)
        homekit.note_event(Event.PRINT_FINISHED, "bust.ctb")
        until(lambda: self._sensors() == (0, True, True))
        with patch("mariner.server.homekit.NEEDS_YOU_SECS", 0):
            until(lambda: self._sensors() == (0, True, False))
            how_it_goes.note(PrinterState.CLOSED, "", 0, {})
            until(lambda: self._sensors() == (0, False, False))

    def test_another_address_has_it_start_again(self) -> None:
        self._save(True)
        self._run()
        until(lambda: homekit._driver)
        first = homekit._driver
        with patch("mariner.server.homekit._own_address", return_value="127.0.0.2"):
            until(lambda: homekit._driver not in (None, first))
            expect(homekit._driver.state.address).to_equal("127.0.0.2")

    def test_what_keeps_it_from_starting_is_said_once(self) -> None:
        self._save(True)
        turns = [OSError("no network"), OSError("no network"), SystemExit()]
        with patch("mariner.server.homekit._own_address", side_effect=turns):
            with patch("mariner.server.homekit.AGAIN_AFTER_SECS", 0):
                with self.assertRaises(SystemExit):
                    homekit._go_on_for_ever()
        expect(self._shown()["problem"]).to_equal("OSError")
        said = [one for one in messages(self.warned) if "not in Home" in one]
        expect(len(said)).to_equal(1)

    def test_it_is_said_again_once_it_was_there_or_for_another_reason(self) -> None:
        self._save(True)
        turns: List[Any] = [
            OSError("a"),
            OSError("b"),
            "there",
            OSError("b"),
            SystemExit(),
        ]

        def once() -> None:
            turn = turns.pop(0)
            if isinstance(turn, BaseException):
                raise turn
            homekit._said = None

        with patch("mariner.server.homekit._once", side_effect=once):
            with patch("mariner.server.homekit.AGAIN_AFTER_SECS", 0):
                with self.assertRaises(SystemExit):
                    homekit._go_on_for_ever()
        said = [one[-1] for one in messages(self.warned) if "not in Home" in one]
        expect(said).to_equal(["a", "b", "b"])

    def test_what_is_left_half_way_is_called_out_no_more(self) -> None:
        self._save(True)
        closed = []

        class Zeroconf:
            zeroconf = None

            def __init__(self, **_: Any) -> None:
                pass

            async def async_register_service(self, *_: Any, **__: Any) -> None:
                raise OSError("no network")

            async def async_close(self) -> None:
                closed.append(True)

        with patch("mariner.vendor.pyhap.accessory_driver.AsyncZeroconf", Zeroconf):
            with self.assertRaisesRegex(OSError, "no network"):
                homekit._once()
        expect(closed).to_equal([True])

    def test_what_is_not_understood_is_refused(self) -> None:
        for wrong in ({}, {"enabled": 1, "language": "en"}, {"enabled": True}, []):
            answer = self.client.post("/api/homekit", json=wrong)
            expect((wrong, answer.status_code)).to_equal((wrong, 400))
        expect(self.root.exists()).to_equal(False)

    def test_it_is_answered_at_home_alone(self) -> None:
        answer = self.client.get(
            "/api/homekit", environ_base={"REMOTE_ADDR": "203.0.113.5"}
        )
        expect(answer.status_code).to_equal(403)

    def test_what_is_kept_and_broken_turns_it_off(self) -> None:
        self._save(True)
        (self.root / "homekit.json").write_text('{"enabled": 1}')
        expect(self._shown()["enabled"]).to_equal(False)


class OwnAddressTest(TestCase):
    def test_a_network_that_leads_nowhere_else_has_one_too(self) -> None:
        loop = Mock(ips=[Mock(is_IPv4=True, ip="127.0.0.1")])
        cable = Mock(
            ips=[
                Mock(is_IPv4=False, ip=("fe80::1", 0, 2)),
                Mock(is_IPv4=True, ip="192.168.50.2"),
            ]
        )
        nowhere = patch("socket.socket.connect", side_effect=OSError("unreachable"))
        with nowhere, patch("ifaddr.get_adapters", return_value=[loop, cable]):
            expect(homekit._own_address()).to_equal("192.168.50.2")
        with nowhere, patch("ifaddr.get_adapters", return_value=[loop]):
            with self.assertRaisesRegex(OSError, "unreachable"):
                homekit._own_address()
