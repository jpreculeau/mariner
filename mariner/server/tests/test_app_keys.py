import json
import stat
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.server import app_keys, auth, state
from mariner.tests.logs import expect_warnings


class AppKeysTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(
            self, "mariner.server.app_keys", "mariner.server.state"
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "s"
        self.kept: Path = self.root / "app-keys.json"
        for replaced in (
            patch("mariner.config.get_state_directory", return_value=str(self.root)),
            patch("mariner.config._get_config", return_value={}),
        ):
            self.enterContext(replaced)
        for forget in (state.forget, app_keys.forget):
            forget()
            self.addCleanup(forget)
        self.clock = self.enterContext(
            patch("mariner.server.app_keys.time.monotonic", return_value=1000.0)
        )

    def _password(self) -> None:
        auth.set_password("a long enough password")

    # -- the keys -------------------------------------------------------------

    def test_only_the_hash_of_a_key_is_kept(self) -> None:
        self._password()
        key = app_keys.make("OctoApp")
        expect(len(key)).to_equal(32)
        expect(key in self.kept.read_text()).to_equal(False)
        expect(stat.S_IMODE(self.kept.stat().st_mode)).to_equal(0o600)
        shown = app_keys.listed()
        expect([one["name"] for one in shown]).to_equal(["OctoApp"])
        expect(set(shown[0])).to_equal({"id", "name", "given_at", "last_used"})

    def test_a_key_is_good_until_it_is_taken_back(self) -> None:
        self._password()
        key = app_keys.make("OctoApp")
        other = app_keys.make("OctoPod")
        holder = app_keys.holder(key)
        assert holder is not None
        expect(holder["name"]).to_equal("OctoApp")
        for wrong in ("", "notanapikey", key[:-1], key.upper() + "x", "\ud800"):
            expect(app_keys.holder(wrong)).to_equal(None)
        # As after a restart.
        app_keys.forget()
        expect(app_keys.holder(key) is not None).to_equal(True)
        expect(app_keys.remove(holder["id"])).to_equal(True)
        expect(app_keys.remove(holder["id"])).to_equal(False)
        expect(app_keys.holder(key)).to_equal(None)
        expect(app_keys.holder(other) is not None).to_equal(True)

    def test_keys_open_nothing_without_a_password(self) -> None:
        key = app_keys.make("OctoApp")
        expect(app_keys.holder(key)).to_equal(None)
        expect(app_keys.good_ids()).to_equal([])
        self._password()
        expect(app_keys.holder(key) is not None).to_equal(True)
        secret = app_keys.camera_secret(app_keys.holder(key) or {})
        # Changed, they stay; cleared, they wait for the next one.
        auth.set_password("another long password")
        expect(app_keys.holder(key) is not None).to_equal(True)
        auth.clear_password()
        expect(app_keys.holder(key)).to_equal(None)
        expect(app_keys.camera_holder(secret)).to_equal(None)

    def test_the_last_use_is_written_seldom(self) -> None:
        self._password()
        key = app_keys.make("OctoApp")
        app_keys.holder(key)
        written = self.kept.stat().st_ino
        expect(json.loads(self.kept.read_text())["keys"][0]["last_used"] > 0).to_equal(
            True
        )
        for _ in range(3):
            app_keys.holder(key)
        expect(self.kept.stat().st_ino).to_equal(written)

    def test_there_are_so_many_and_no_more(self) -> None:
        with patch.object(app_keys, "MOST_KEYS", 2):
            app_keys.make("a")
            app_keys.make("b")
            with self.assertRaises(app_keys.TooMany):
                app_keys.make("c")

    def test_what_is_damaged_opens_nothing_and_is_set_aside(self) -> None:
        self._password()
        key = app_keys.make("OctoApp")
        for broken in (b"{", b"[]", b'{"keys": [{"id": 1}]}', b'{"keys": 3}'):
            state.write("app-keys.json", broken)
            expect(app_keys.holder(key)).to_equal(None)
            expect(app_keys.listed()).to_equal([])
            # Said once.
            expect(len(self.warned)).to_equal(1)
            self.warned.clear()
        expect((self.root / "app-keys.json.unreadable").exists()).to_equal(True)
        expect(app_keys.holder(app_keys.make("again")) is not None).to_equal(True)

    def test_a_drive_that_fails_opens_nothing(self) -> None:
        self._password()
        key = app_keys.make("OctoApp")
        with patch("mariner.server.state.version", side_effect=OSError("card")):
            expect(app_keys.holder(key)).to_equal(None)
            expect(app_keys.good_ids()).to_equal([])

    def test_a_name_is_one_that_can_be_shown(self) -> None:
        for given, shown in (
            ("OctoApp", "OctoApp"),
            ("  Octo\r\n  App\x1b[31m ", "Octo App [31m"),
            ("\u202egnp\u200b", "gnp"),
            ("x" * 100, "x" * 40),
            # The applications put it in JSON as it is.
            ('Octo"App\\', "OctoApp"),
            ("", "Application"),
            # Letters and signs that show nothing.
            ("\u3164\u2800\u115f\u1160\uffa0\u034f\ufe0f", "Application"),
            ("Octo\u3164App", "OctoApp"),
            # Two marks on a letter are writing, twenty a stain on the page.
            ("Ti\u0323\u0304" + "\u0301" * 20, "T\u1ecb\u0304\u0301"),
            ("\u0301\u0301Octo", "Octo"),
            (None, "Application"),
            ({"a": 1}, "Application"),
        ):
            expect(app_keys.clean_name(given)).to_equal(shown)

    def test_the_address_of_the_camera_goes_with_the_key(self) -> None:
        self._password()
        one = app_keys.holder(app_keys.make("OctoApp")) or {}
        secret = app_keys.camera_secret(one)
        expect(app_keys.camera_holder(secret)).to_equal(one["id"])
        for wrong in ("", one["hash"], secret[:-1], "é"):
            expect(app_keys.camera_holder(wrong)).to_equal(None)
        app_keys.remove(one["id"])
        expect(app_keys.camera_holder(secret)).to_equal(None)

    # -- asking for one -------------------------------------------------------

    def test_somebody_says_yes_and_the_key_is_given_once(self) -> None:
        self._password()
        token = app_keys.ask("OctoApp", "192.168.1.20")
        (one,) = app_keys.waiting()
        expect((one.name, one.address)).to_equal(("OctoApp", "192.168.1.20"))
        # What the page is told does not lead to the key.
        expect(token in str(one)).to_equal(False)
        expect(app_keys.collect(token)).to_equal((True, None))
        expect(app_keys.collect(one.id)).to_equal((False, None))
        expect(app_keys.answer(one.id, True) is not None).to_equal(True)
        expect([one.allowed for one in app_keys.waiting()]).to_equal([True])
        expect(app_keys.answer(one.id, True)).to_equal(None)
        # None is made for who does not come for it.
        expect(app_keys.listed()).to_equal([])
        there, key = app_keys.collect(token)
        expect(there).to_equal(True)
        expect(app_keys.holder(key or "") is not None).to_equal(True)
        expect(app_keys.collect(token)).to_equal((False, None))

    def test_refused_or_left_there_it_is_gone(self) -> None:
        token = app_keys.ask("OctoApp", "192.168.1.20")
        app_keys.answer(app_keys.waiting()[0].id, False)
        expect(app_keys.collect(token)).to_equal((False, None))
        app_keys.forget_requests()
        token = app_keys.ask("OctoApp", "192.168.1.20")
        request_id = app_keys.waiting()[0].id
        app_keys.answer(request_id, True)
        self.clock.return_value += app_keys.REQUEST_SECS
        expect(app_keys.waiting()).to_equal([])
        expect(app_keys.answer(request_id, True)).to_equal(None)
        expect(app_keys.collect(token)).to_equal((False, None))
        expect(app_keys.listed()).to_equal([])

    def test_a_drive_that_is_full_leaves_what_was_allowed(self) -> None:
        self._password()
        token = app_keys.ask("OctoApp", "192.168.1.20")
        app_keys.answer(app_keys.waiting()[0].id, True)
        with patch("mariner.server.state.write", side_effect=OSError("full")):
            with self.assertRaises(OSError):
                app_keys.collect(token)
        expect(app_keys.collect(token)[1] is not None).to_equal(True)

    def test_one_place_has_one_request_and_only_so_many_in_a_while(self) -> None:
        first = app_keys.ask("a", "192.168.1.20")
        app_keys.ask("b", "192.168.1.20")
        expect([one.name for one in app_keys.waiting()]).to_equal(["b"])
        expect(app_keys.collect(first)).to_equal((False, None))
        for _ in range(3):
            app_keys.ask("c", "192.168.1.20")
        with self.assertRaises(app_keys.TooMany):
            app_keys.ask("d", "192.168.1.20")
        # Another is asked nothing of it, and later neither is this one.
        app_keys.ask("e", "192.168.1.21")
        self.clock.return_value += app_keys.REQUEST_SECS
        app_keys.ask("f", "192.168.1.20")

    def test_few_wait_at_once(self) -> None:
        for number in range(app_keys.MOST_REQUESTS):
            app_keys.ask("a", f"192.168.1.{number}")
        with self.assertRaises(app_keys.TooMany):
            app_keys.ask("a", "192.168.1.99")
        # Another device of the home is another, over IPv6 too.
        app_keys.forget_requests()
        app_keys.ask("a", "fd00::1")
        app_keys.ask("b", "fd00::2")
        expect(len(app_keys.waiting())).to_equal(2)
        app_keys.answer(app_keys.waiting()[0].id, False)
        with self.assertRaises(app_keys.WasRefused):
            app_keys.ask("a", "fd00::1")
        app_keys.ask("b", "fd00::2")

    def test_no_key_can_be_promised_that_there_is_no_room_for(self) -> None:
        with patch.object(app_keys, "MOST_KEYS", 1):
            token = app_keys.ask("b", "192.168.1.20")
            app_keys.make("a")
            request_id = app_keys.waiting()[0].id
            with self.assertRaises(app_keys.TooMany):
                app_keys.answer(request_id, True)
            # One was made between the answer and the application's return.
            app_keys.remove(app_keys.listed()[0]["id"])
            app_keys.answer(request_id, True)
            app_keys.make("a")
            expect(app_keys.collect(token)).to_equal((False, None))

    def test_a_yes_can_be_taken_back_until_the_key_is_fetched(self) -> None:
        self._password()
        token = app_keys.ask("OctoApp", "192.168.1.20")
        request_id = app_keys.waiting()[0].id
        app_keys.answer(request_id, True)
        expect(app_keys.answer(request_id, False) is not None).to_equal(True)
        expect(app_keys.waiting()).to_equal([])
        expect(app_keys.collect(token)).to_equal((False, None))
        expect(app_keys.listed()).to_equal([])
        # That is no refusal: it may ask again.
        app_keys.ask("OctoApp", "192.168.1.20")

    def test_who_was_refused_is_not_heard_for_an_hour(self) -> None:
        # Not enough of them to use up what all may ask together.
        with patch.object(app_keys, "_ASKED_BY_ALL", 2):
            app_keys.ask("a", "192.168.1.20")
            app_keys.answer(app_keys.waiting()[0].id, False)
            for _ in range(5):
                with self.assertRaises(app_keys.WasRefused):
                    app_keys.ask("a", "192.168.1.20")
            app_keys.ask("mine", "192.168.1.21")
            app_keys.ask("mine", "192.168.1.21")
        self.clock.return_value += app_keys.REFUSED_SECS
        app_keys.ask("a", "192.168.1.20")
        app_keys.answer(app_keys.waiting()[0].id, False)
        # Refused by mistake: switched off, then on.
        app_keys.forget_requests()
        app_keys.ask("a", "192.168.1.20")

    def test_so_many_refusals_are_remembered(self) -> None:
        with patch.object(app_keys, "_REFUSED_AT_MOST", 2):
            for number in range(4):
                app_keys.ask("a", f"192.168.1.{number}")
                app_keys.answer(app_keys.waiting()[0].id, False)
        expect(sorted(app_keys._refused)).to_equal(["192.168.1.2", "192.168.1.3"])

    def test_a_drive_that_is_full_is_not_tried_at_each_use(self) -> None:
        self._password()
        key = app_keys.make("OctoApp")
        with patch(
            "mariner.server.state.write", side_effect=OSError("full")
        ) as written:
            for _ in range(5):
                expect(app_keys.holder(key) is not None).to_equal(True)
        expect(written.call_count).to_equal(1)
