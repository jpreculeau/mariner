"""The access keys kept, and where they can be made."""

import errno
import json
import os
import threading
from typing import Any, Callable, Dict, List, Optional
from unittest.mock import patch

from pyexpect import expect

from mariner import webauthn
from mariner.server import passkeys, state
from mariner.tests.faults import failing_once
from mariner.tests.authenticator import ORIGIN, RP_ID, Authenticator
from mariner.tests.test_auth import _WithState


def _found(identifier: str = "one") -> Dict[str, Any]:
    """What ``webauthn.registered`` gives, for a key that is not real."""
    return {"id": identifier, "key": "secret-part", "alg": -7, "count": 4}


def _mark_kept(identifier: str) -> str:
    """The mark of the key kept with this identifier."""
    (one,) = [one for one in passkeys._keys() if one["id"] == identifier]
    return passkeys._mark_of_key(one)


def _name(name: Any) -> Any:
    return patch("mariner.config.get_public_name", return_value=name)


def _ports(public: int, https: int = 5443) -> Any:
    first = patch("mariner.config.get_public_port", return_value=public)
    second = patch("mariner.config.get_https_port", return_value=https)

    class Both:
        def __enter__(self) -> None:
            first.start()
            second.start()

        def __exit__(self, *_: Any) -> None:
            second.stop()
            first.stop()

    return Both()


class KeptTest(_WithState):
    def test_there_are_none_at_first(self) -> None:
        expect(passkeys.count()).to_equal(0)
        expect(passkeys.listed()).to_equal([])

    def test_a_key_added_is_listed(self) -> None:
        passkeys.add(_found(), "Phone", "user-handle", now=1797530000)
        expect(passkeys.count()).to_equal(1)
        expect(passkeys.listed()).to_equal(
            [{"id": "one", "name": "Phone", "created": 1797530000, "last_used": None}]
        )

    def test_the_secret_parts_are_never_listed(self) -> None:
        passkeys.add(_found(), "Phone", "user-handle")
        listed = passkeys.listed()[0]
        for hidden in ("key", "count", "alg", "user"):
            expect(hidden in listed).to_equal(False)

    def test_it_is_kept_as_the_record_says_where_only_mariner_reads(self) -> None:
        passkeys.add(_found(), "Phone", "user-handle", now=5)
        path = self.root / "s" / webauthn.KEPT_AS
        expect(path.stat().st_mode & 0o077).to_equal(0)
        record = json.loads(path.read_bytes())
        salt = record["keys"][0].pop("salt")
        expect(len(salt)).to_equal(16)
        expect(record).to_equal(
            {
                "user": "user-handle",
                "keys": [
                    {
                        "id": "one",
                        "key": "secret-part",
                        "alg": -7,
                        "count": 4,
                        "name": "Phone",
                        "created": 5,
                        "last_used": None,
                    }
                ],
            }
        )

    def test_it_outlasts_a_restart(self) -> None:
        passkeys.add(_found(), "Phone", "user-handle")
        state.forget()
        expect(passkeys.count()).to_equal(1)

    def test_the_user_is_made_once(self) -> None:
        # The browser tells keys of one user apart from another's by it.
        first = passkeys.user_id()
        passkeys.add(_found(), "Phone", first)
        expect(passkeys.user_id()).to_equal(first)
        passkeys.add(_found("two"), "Laptop", first)
        expect(passkeys.user_id()).to_equal(first)

    def test_a_user_that_is_made_is_long_enough_and_kept_at_once(self) -> None:
        # Two devices started before any key is kept are told the same.
        one, other = passkeys.user_id(), passkeys.user_id()
        expect(one == other).to_equal(True)
        # 16 bytes, as base64 without its padding.
        expect(len(one)).to_equal(22)
        expect(passkeys.count()).to_equal(0)

    def test_a_user_is_not_the_same_from_one_mariner_to_another(self) -> None:
        one = passkeys.user_id()
        state.remove(webauthn.KEPT_AS)
        expect(passkeys.user_id() == one).to_equal(False)

    def test_asking_for_the_user_over_a_record_that_cannot_be_read_writes_nothing(
        self,
    ) -> None:
        state.write(webauthn.KEPT_AS, b"{ not a record")
        passkeys.user_id()
        expect(state.read(webauthn.KEPT_AS)).to_equal(b"{ not a record")

    def test_the_same_key_twice_is_refused(self) -> None:
        passkeys.add(_found(), "Phone", "u")
        with self.assertRaises(passkeys.Refused) as refused:
            passkeys.add(_found(), "Again", "u")
        expect(refused.exception.code).to_equal("passkey_already_there")
        expect(refused.exception.status).to_equal(409)
        expect(passkeys.count()).to_equal(1)

    def test_ten_are_the_most(self) -> None:
        for number in range(passkeys.MAX_KEYS):
            passkeys.add(_found(f"key-{number}"), "Key", "u")
        expect(passkeys.is_full()).to_equal(True)
        with self.assertRaises(passkeys.Refused) as refused:
            passkeys.add(_found("one-more"), "Key", "u")
        expect(refused.exception.code).to_equal("passkeys_full")
        expect(refused.exception.status).to_equal(409)
        expect(passkeys.count()).to_equal(10)

    def test_nine_are_not_full(self) -> None:
        for number in range(passkeys.MAX_KEYS - 1):
            passkeys.add(_found(f"key-{number}"), "Key", "u")
        expect(passkeys.is_full()).to_equal(False)

    def test_one_can_be_removed(self) -> None:
        passkeys.add(_found("a"), "A", "u")
        passkeys.add(_found("b"), "B", "u")
        passkeys.remove("a")
        expect([one["id"] for one in passkeys.listed()]).to_equal(["b"])

    def test_one_that_is_not_kept_cannot_be_removed(self) -> None:
        passkeys.add(_found("a"), "A", "u")
        with self.assertRaises(passkeys.Refused) as refused:
            passkeys.remove("nobody")
        expect(refused.exception.code).to_equal("passkey_not_found")
        expect(refused.exception.status).to_equal(404)
        expect(passkeys.count()).to_equal(1)

    def test_removing_the_last_leaves_the_user_for_the_next(self) -> None:
        user = passkeys.user_id()
        passkeys.add(_found("a"), "A", user)
        passkeys.remove("a")
        expect(passkeys.count()).to_equal(0)
        expect(passkeys.user_id()).to_equal(user)

    def test_a_write_that_fails_is_for_the_caller_to_answer(self) -> None:
        with patch("mariner.server.state.write", side_effect=OSError("full")):
            with self.assertRaises(OSError):
                passkeys.add(_found(), "Phone", "u")
        expect(passkeys.count()).to_equal(0)
        passkeys.add(_found(), "Phone", "u")
        with patch("mariner.server.state.write", side_effect=OSError("full")):
            with self.assertRaises(OSError):
                passkeys.remove("one")
        expect(passkeys.count()).to_equal(1)


class NamesTest(_WithState):
    def test_a_key_made_for_another_user_than_the_one_kept_is_not_kept(
        self,
    ) -> None:
        passkeys.add(_found("one"), "Phone", "the-user")
        with self.assertRaises(passkeys.Refused) as raised:
            passkeys.add(_found("two"), "Laptop", "another-user")
        expect(raised.exception.code).to_equal("passkey_not_started")
        expect(passkeys.count()).to_equal(1)

    def test_a_record_open_to_others_is_left_alone_when_a_key_is_started(
        self,
    ) -> None:
        # Brought back from a backup with other rights: not used, but the
        # keys in it are not done away with for a start that may be given up.
        passkeys.add(_found("one"), "Phone", passkeys.user_id())
        kept = self.root / "s" / webauthn.KEPT_AS
        before = kept.read_bytes()
        kept.chmod(0o644)
        passkeys.user_id()
        expect(kept.read_bytes()).to_equal(before)

    def test_a_record_open_to_others_is_set_aside_before_it_is_replaced(
        self,
    ) -> None:
        passkeys.add(_found("one"), "Phone", passkeys.user_id())
        kept = self.root / "s" / webauthn.KEPT_AS
        before = kept.read_bytes()
        kept.chmod(0o644)
        with self.assertLogs("mariner.server.passkeys", level="WARNING"):
            passkeys.add(_found("two"), "Laptop", passkeys.user_id())
        aside = self.root / "s" / passkeys.SET_ASIDE_AS
        expect(aside.read_bytes()).to_equal(before)
        # What is set aside is closed to other accounts.
        expect(aside.stat().st_mode & 0o777).to_equal(0o600)
        expect([one["id"] for one in passkeys.listed()]).to_equal(["two"])

    def test_a_start_is_not_undone_by_the_clock_being_set(self) -> None:
        # A Pi has no clock of its own: the time it is told at start-up
        # may jump either way while a key is being made.
        challenge, _ = passkeys.begin("Phone")
        with patch("time.time", return_value=0.0):
            expect(passkeys.take(challenge) is None).to_equal(False)

    def test_a_name_refused_says_what_is_wrong_with_it(self) -> None:
        with self.assertRaises(passkeys.Refused) as raised:
            passkeys.clean_name("Phone\u200d")
        expect("cannot be seen" in raised.exception.description).to_equal(True)

    def _set_aside(self) -> float:
        """A record set aside just now; when the folder says it was."""
        state.write(webauthn.KEPT_AS, b"{ not a record")
        passkeys.add(_found("one"), "Phone", passkeys.user_id())
        # pyre-ignore[16]: pyre cannot read the platform check around st_ctime
        return (self.root / "s" / passkeys.SET_ASIDE_AS).lstat().st_ctime

    def test_what_was_set_aside_is_done_away_with_after_thirty_days(self) -> None:
        since = self._set_aside()
        with patch("time.time", return_value=since + 31 * 86400):
            with self.assertLogs("mariner.server.passkeys", level="INFO"):
                passkeys.listed()
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(False)
        # The keys in use are another matter.
        expect(passkeys.count()).to_equal(1)

    def test_the_thirty_days_run_from_when_it_was_set_aside(self) -> None:
        # Not from when the record was last written, long before.
        import os

        state.write(webauthn.KEPT_AS, b"{ not a record")
        kept = self.root / "s" / webauthn.KEPT_AS
        long_ago = kept.stat().st_mtime - 40 * 86400
        os.utime(kept, (long_ago, long_ago))
        passkeys.add(_found("one"), "Phone", passkeys.user_id())
        # pyre-ignore[16]: pyre cannot read the platform check around st_ctime
        since = (self.root / "s" / passkeys.SET_ASIDE_AS).lstat().st_ctime
        with patch("time.time", return_value=since + 86400):
            passkeys.listed()
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(True)

    def test_what_was_set_aside_is_kept_for_thirty_days(self) -> None:
        since = self._set_aside()
        with patch("time.time", return_value=since + 29 * 86400):
            passkeys.listed()
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(True)

    def test_what_was_set_aside_is_kept_up_to_the_last_second_of_thirty_days(
        self,
    ) -> None:
        since = self._set_aside()
        expect(passkeys.SET_ASIDE_FOR_SECS).to_equal(30 * 86400)
        with patch("time.time", return_value=since + 30 * 86400 - 1):
            passkeys.listed()
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(True)

    def test_what_was_set_aside_is_done_away_with_at_thirty_days(self) -> None:
        self._set_aside()
        # The time of the file system has many digits: ``now - since``, for
        # a ``now`` made by adding thirty days to it, may fall a hair short
        # of thirty days. A round time makes the boundary exact.
        since = 1_700_000_000.0
        with patch.object(state, "since", return_value=since):
            with patch("time.time", return_value=since + 30 * 86400):
                with self.assertLogs("mariner.server.passkeys", level="INFO"):
                    passkeys.listed()
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(False)

    def test_doing_away_with_what_was_set_aside_is_done_with_the_lock(self) -> None:
        # Not while ``add`` is setting a record aside at this very moment.
        since = self._set_aside()
        held: Dict[str, bool] = {}
        real_since: Callable[[str], Optional[float]] = state.since
        real_remove: Callable[[str], None] = state.remove

        def looking(name: str) -> Optional[float]:
            held["since"] = passkeys._lock.locked()
            return real_since(name)

        def removing(name: str) -> None:
            held["remove"] = passkeys._lock.locked()
            real_remove(name)

        with patch("time.time", return_value=since + 31 * 86400):
            with patch.object(state, "since", side_effect=looking):
                with patch.object(state, "remove", side_effect=removing):
                    with self.assertLogs("mariner.server.passkeys", level="INFO"):
                        passkeys.listed()
        expect(held).to_equal({"since": True, "remove": True})

    def test_a_clock_that_is_behind_does_away_with_nothing(self) -> None:
        # A Pi started before it is told the time.
        since = self._set_aside()
        with patch("time.time", return_value=since - 400 * 86400):
            passkeys.listed()
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(True)

    def test_what_cannot_be_done_away_with_does_not_stop_the_list(self) -> None:
        since = self._set_aside()
        with patch("time.time", return_value=since + 31 * 86400):
            with patch.object(state, "remove", side_effect=OSError("read-only")):
                expect(len(passkeys.listed())).to_equal(1)

    def test_few_keys_are_being_made_at_once(self) -> None:
        # One owner, a device or two: far fewer than the keys kept.
        expect(passkeys.PENDING_AT_MOST).to_equal(4)
        expect(passkeys.PENDING_AT_MOST < passkeys.MAX_KEYS).to_equal(True)

    def test_a_name_that_would_not_read_as_it_is_written_is_refused(self) -> None:
        # Shown later in a list: what turns the writing round, cannot be
        # seen, or is no character at all, would make one key pass for
        # another.
        for name in (
            "Phone\u202eenohP",
            "\u200b\u200b",
            "a\ud800b",
            "x\ue000",
            "\ufeffx",
        ):
            with self.subTest(name=repr(name)):
                with self.assertRaises(passkeys.Refused) as raised:
                    passkeys.clean_name(name)
                expect(raised.exception.code).to_equal("passkey_name_invalid")

    def test_a_name_is_kept_in_one_form(self) -> None:
        # "é" typed as one character or as two is the same name.
        expect(passkeys.clean_name("Te\u0301le\u0301phone")).to_equal("Téléphone")

    def test_a_record_that_cannot_be_read_is_set_aside_before_it_is_replaced(
        self,
    ) -> None:
        state.write(webauthn.KEPT_AS, b"{ not a record")
        with self.assertLogs("mariner.server.passkeys", level="WARNING"):
            passkeys.add(_found("one"), "Phone", passkeys.user_id())
        expect(state.read(passkeys.SET_ASIDE_AS)).to_equal(b"{ not a record")
        expect(passkeys.count()).to_equal(1)

    def test_a_name_is_stripped(self) -> None:
        expect(passkeys.clean_name("  My phone \n")).to_equal("My phone")

    def test_none_given_is_a_name_all_the_same(self) -> None:
        for empty in ("", "   ", "\t\n"):
            expect(passkeys.clean_name(empty)).to_equal("Access key")

    def test_forty_characters_are_the_most(self) -> None:
        expect(passkeys.clean_name("é" * 40)).to_equal("é" * 40)
        with self.assertRaises(passkeys.Refused) as refused:
            passkeys.clean_name("é" * 41)
        expect(refused.exception.code).to_equal("passkey_name_invalid")
        expect(refused.exception.status).to_equal(400)

    def test_no_character_that_breaks_a_line_is_taken(self) -> None:
        for bad in ("a\nb", "a\rb", "a\x00b", "a\x1bb", "a\u2028b", "a\x7fb"):
            with self.assertRaises(passkeys.Refused) as refused:
                passkeys.clean_name(bad)
            expect(refused.exception.code).to_equal("passkey_name_invalid")

    def test_a_name_already_used_is_no_trouble(self) -> None:
        passkeys.add(_found("a"), "Phone", "u")
        passkeys.add(_found("b"), "Phone", "u")
        expect([one["name"] for one in passkeys.listed()]).to_equal(["Phone", "Phone"])


class UnreadableTest(_WithState):
    def test_a_passing_failure_during_add_refuses_and_changes_nothing(self) -> None:
        passkeys.add(_found("one"), "Phone", "user-handle")
        kept = self.root / "s" / webauthn.KEPT_AS
        before = kept.read_bytes()
        with patch("os.open", side_effect=failing_once(os.open, webauthn.KEPT_AS)):
            with self.assertRaises(OSError):
                passkeys.add(_found("two"), "Tablet", "user-handle")
        expect(kept.read_bytes()).to_equal(before)
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(False)
        expect(passkeys.count()).to_equal(1)

    def test_a_failed_write_after_set_aside_keeps_the_old_record(self) -> None:
        passkeys.add(_found("one"), "Phone", "user-handle")
        kept = self.root / "s" / webauthn.KEPT_AS
        before = kept.read_bytes()
        kept.chmod(0o644)
        with patch.object(state, "write", side_effect=OSError(errno.ENOSPC, "full")):
            with self.assertLogs("mariner.server.passkeys", level="WARNING"):
                with self.assertRaises(OSError):
                    passkeys.add(_found("two"), "Tablet", "user-handle")
        expect(kept.read_bytes()).to_equal(before)
        aside = self.root / "s" / passkeys.SET_ASIDE_AS
        expect(aside.read_bytes()).to_equal(before)

    def test_a_failed_set_aside_refuses_and_logs_no_false_line(self) -> None:
        passkeys.add(_found("one"), "Phone", "user-handle")
        kept = self.root / "s" / webauthn.KEPT_AS
        before = kept.read_bytes()
        kept.chmod(0o644)
        with patch.object(state, "set_aside", side_effect=OSError(errno.EIO, "io")):
            with self.assertLogs("mariner.server.passkeys", level="INFO") as logged:
                with self.assertRaises(OSError):
                    passkeys.add(_found("two"), "Tablet", "user-handle")
        said = "\n".join(logged.output)
        expect("could not be set aside" in said).to_equal(True)
        expect("nothing changed" in said).to_equal(True)
        expect("is set aside as" in said).to_equal(False)
        expect(kept.read_bytes()).to_equal(before)
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(False)

    def test_a_key_started_before_the_keys_were_removed_is_not_kept(self) -> None:
        passkeys.add(_found("one"), "Phone", "user-handle")
        user = passkeys.user_id()
        (self.root / "s" / webauthn.KEPT_AS).unlink()
        with self.assertRaises(passkeys.Refused) as caught:
            passkeys.add(_found("two"), "Tablet", user, started=True)
        expect(caught.exception.code).to_equal("passkey_not_started")
        expect(caught.exception.status).to_equal(409)
        expect(state.exists(webauthn.KEPT_AS)).to_equal(False)
        # Started as it is by a direct call: kept all the same.
        passkeys.add(_found("two"), "Tablet", user)
        expect(passkeys.count()).to_equal(1)

    def test_a_key_started_where_an_empty_record_is_kept_is_kept(self) -> None:
        user = passkeys.user_id()
        passkeys.add(_found("one"), "Phone", user, started=True)
        expect(passkeys.count()).to_equal(1)

    def test_a_record_that_cannot_be_used_is_said_once_a_minute(self) -> None:
        passkeys._said.clear()
        self.addCleanup(passkeys._said.clear)
        for broken in (b"{ not a record", b'{"user": 5, "keys": []}'):
            with self.subTest(broken):
                passkeys._said.clear()
                state.write(webauthn.KEPT_AS, broken)
                with self.assertLogs(passkeys.logger, "WARNING") as logged:
                    passkeys.count()
                    passkeys.count()
                expect(len(logged.records)).to_equal(1)
                expect("can be used" in logged.records[0].getMessage()).to_equal(True)

    def test_a_record_that_is_absent_or_cannot_be_read_just_now_is_not_said(
        self,
    ) -> None:
        passkeys._said.clear()
        self.addCleanup(passkeys._said.clear)
        with self.assertNoLogs(passkeys.logger, "WARNING"):
            passkeys.count()
            passkeys.add(_found("one"), "Phone", "user-handle")
            with patch("os.open", side_effect=failing_once(os.open, webauthn.KEPT_AS)):
                with self.assertRaises(OSError):
                    passkeys._keys()
            passkeys.count()

    def test_a_damaged_record_is_still_set_aside(self) -> None:
        state.write(webauthn.KEPT_AS, b"{ not a record")
        passkeys.add(_found("one"), "Phone", "user-handle")
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(True)
        expect(passkeys.count()).to_equal(1)

    def test_holds_answers_no_while_the_record_cannot_be_read(self) -> None:
        passkeys.add(_found("one"), "Phone", "user-handle")
        mark = _mark_kept("one")
        with patch("os.open", side_effect=failing_once(os.open, webauthn.KEPT_AS)):
            expect(passkeys.holds(mark)).to_equal(False)
        expect(passkeys.holds(mark)).to_equal(True)

    def test_a_record_that_cannot_be_read_holds_no_key(self) -> None:
        for broken in (
            b"",
            b"{",
            b"[]",
            b"null",
            b'{"user": "u"}',
            b'{"user": 4, "keys": []}',
            b'{"user": "u", "keys": {}}',
            b'{"user": "u", "keys": [1]}',
            b'{"user": "u", "keys": [{"id": "x"}]}',
            json.dumps(
                {
                    "user": "u",
                    "keys": [
                        {
                            "id": "x",
                            "key": "k",
                            "alg": 99,
                            "count": 0,
                            "name": "n",
                            "created": 1,
                            "last_used": None,
                        }
                    ],
                }
            ).encode(),
        ):
            state.write(webauthn.KEPT_AS, broken)
            expect(passkeys.count()).to_equal(0)
            expect(passkeys.listed()).to_equal([])

    def test_reading_never_raises(self) -> None:
        state.write(webauthn.KEPT_AS, b"\xff\xfe not json")
        expect(passkeys.listed()).to_equal([])
        state.write(webauthn.KEPT_AS, b"[" * 100000)
        expect(passkeys.listed()).to_equal([])

    def test_it_is_not_overwritten_by_being_read(self) -> None:
        state.write(webauthn.KEPT_AS, b"{")
        passkeys.listed()
        passkeys.user_id()
        expect(state.read(webauthn.KEPT_AS)).to_equal(b"{")

    def test_it_is_replaced_when_a_key_is_added(self) -> None:
        state.write(webauthn.KEPT_AS, b"{")
        passkeys.add(_found(), "Phone", "u")
        expect(passkeys.count()).to_equal(1)
        expect(passkeys.user_id()).to_equal("u")


class WhereTest(_WithState):
    def test_with_no_public_name_there_are_no_keys_to_make(self) -> None:
        with _name(None):
            expect(passkeys.possible()).to_equal(False)
            expect(passkeys.rp_id()).to_equal(None)
            expect(passkeys.usable_here("192.168.1.2")).to_equal(False)
            expect(passkeys.usable_here(RP_ID)).to_equal(False)
            expect(passkeys.origins()).to_equal([])

    def test_with_one_there_are(self) -> None:
        with _name(RP_ID):
            expect(passkeys.possible()).to_equal(True)
            expect(passkeys.rp_id()).to_equal(RP_ID)

    def test_the_port_that_is_443_is_left_out(self) -> None:
        with _name(RP_ID), _ports(443, 443):
            expect(passkeys.origins()).to_equal([f"https://{RP_ID}"])

    def test_the_page_is_at_the_public_port_and_at_the_one_it_serves(self) -> None:
        with _name(RP_ID), _ports(443, 5443):
            expect(passkeys.origins()).to_equal(
                [f"https://{RP_ID}", f"https://{RP_ID}:5443"]
            )

    def test_two_ports_two_origins(self) -> None:
        with _name(RP_ID), _ports(8443, 5443):
            expect(passkeys.origins()).to_equal(
                [f"https://{RP_ID}:8443", f"https://{RP_ID}:5443"]
            )

    def test_the_same_port_twice_is_one_origin(self) -> None:
        with _name(RP_ID), _ports(5443, 5443):
            expect(passkeys.origins()).to_equal([f"https://{RP_ID}:5443"])

    def test_the_page_must_be_opened_at_the_public_name(self) -> None:
        with _name(RP_ID), _ports(443, 5443):
            expect(passkeys.usable_here(RP_ID)).to_equal(True)
            expect(passkeys.usable_here(f"{RP_ID}:5443")).to_equal(True)
            expect(passkeys.usable_here(RP_ID.upper())).to_equal(True)
            expect(passkeys.usable_here(f"{RP_ID}.")).to_equal(True)
            expect(passkeys.usable_here(f"{RP_ID.upper()}.:443")).to_equal(True)

    def test_an_address_written_in_brackets_is_never_the_public_name(self) -> None:
        with _name(RP_ID), _ports(443, 5443):
            for host in (
                "[::1]",
                "[::1]:5443",
                "[2001:db8::1]",
                "[2001:db8::1]:443",
                "[FE80::1]:5443",
                "[",
                "[]",
                "[::1",
            ):
                with self.subTest(host=host):
                    expect(passkeys.usable_here(host)).to_equal(False)

    def test_a_name_in_brackets_is_read_up_to_the_closing_bracket(self) -> None:
        # The colons in an IPv6 address are not where a port starts.
        expect(passkeys._name_of("[::1]:5443")).to_equal("::1")
        expect(passkeys._name_of("[2001:db8::1]")).to_equal("2001:db8::1")
        expect(passkeys._name_of("[2001:DB8::1]:443")).to_equal("2001:db8::1")

    def test_a_bracket_that_is_not_closed_or_holds_nothing_is_no_trouble(
        self,
    ) -> None:
        expect(passkeys._name_of("[")).to_equal("")
        expect(passkeys._name_of("[]")).to_equal("")
        expect(passkeys._name_of("[]:5443")).to_equal("")
        expect(passkeys._name_of("[::1")).to_equal("::1")

    def test_the_name_is_it_whatever_port_comes_with_it(self) -> None:
        # What comes after the name is what the relay or the router in front
        # of Meepearl chose to pass on, and need not be the port the browser
        # used: one may drop it, another put its own. Where keys are offered
        # goes by the name alone; what a browser signs is held to
        # ``origins()`` when a key is made or used.
        with _name(RP_ID), _ports(8443, 5443):
            for port in ("", ":", ":443", ":8443", ":5443", ":9000", ":5050"):
                expect(passkeys.usable_here(f"{RP_ID}{port}")).to_equal(True)
            expect(passkeys.usable_here(f"{RP_ID.upper()}.:9000")).to_equal(True)

    def test_a_port_of_any_length_is_read_without_harm(self) -> None:
        with _name(RP_ID), _ports(8443, 5443):
            expect(passkeys.usable_here(f"{RP_ID}:" + "1" * 5000)).to_equal(True)
            expect(passkeys.usable_here("other.example:" + "1" * 5000)).to_equal(False)

    def test_another_name_is_not_it(self) -> None:
        with _name(RP_ID):
            for other in (
                "other.example.org",
                f"www.{RP_ID}",
                f"x{RP_ID}",
                f"{RP_ID}.evil.test",
                f"{RP_ID}@evil.test",
                "localhost:5050",
                "mariner.local",
                "",
            ):
                expect(passkeys.usable_here(other)).to_equal(False)

    def test_an_address_is_never_it(self) -> None:
        with _name(RP_ID):
            for address in ("192.168.1.20", "192.168.1.20:5050", "[::1]:5443", "::1"):
                expect(passkeys.usable_here(address)).to_equal(False)

    def test_a_host_that_is_not_text_is_not_it(self) -> None:
        with _name(RP_ID):
            expect(passkeys.usable_here(None)).to_equal(False)


class SignInChallengeTest(_WithState):
    def setUp(self) -> None:
        super().setUp()
        passkeys.forget_pending()
        self.addCleanup(passkeys.forget_pending)

    def test_sign_ins_pushed_out_by_many_places_are_logged_once_a_minute(self) -> None:
        passkeys._said.clear()
        self.addCleanup(passkeys._said.clear)
        with self.assertLogs(passkeys.logger, "WARNING") as logged:
            for number in range(passkeys.SIGN_IN_AT_MOST + 3):
                passkeys.challenge_to_sign_in(f"place-{number}", True, now=100.0)
        expect(len(logged.records)).to_equal(1)
        said = logged.records[0].getMessage()
        expect("0 more" in said).to_equal(True)
        # The next, within the minute, is counted and not written.
        with self.assertNoLogs(passkeys.logger, "WARNING"):
            passkeys.challenge_to_sign_in("another", True, now=100.0)

    def test_sign_ins_pushed_out_by_one_place_are_not_logged(self) -> None:
        passkeys._said.clear()
        self.addCleanup(passkeys._said.clear)
        with self.assertNoLogs(passkeys.logger, "WARNING"):
            for _ in range(passkeys.SIGN_IN_PER_PLACE + 3):
                passkeys.challenge_to_sign_in("one place", True, now=100.0)

    def test_one_that_is_given_is_good_once(self) -> None:
        challenge = passkeys.challenge_to_sign_in("192.0.2.7", False, now=100.0)
        expect(passkeys.take_sign_in(challenge, now=101.0)).to_equal(True)
        expect(passkeys.take_sign_in(challenge, now=101.0)).to_equal(False)

    def test_one_that_was_never_given_is_not_good(self) -> None:
        expect(passkeys.take_sign_in("never given", now=100.0)).to_equal(False)

    def test_what_is_not_text_is_not_good(self) -> None:
        for odd in (None, 5, b"bytes", ["a"], {"a": 1}):
            with self.subTest(odd):
                expect(passkeys.take_sign_in(odd, now=100.0)).to_equal(False)

    def test_one_older_than_three_minutes_is_not_good(self) -> None:
        challenge = passkeys.challenge_to_sign_in("192.0.2.7", False, now=100.0)
        expect(passkeys.take_sign_in(challenge, now=100.0 + 181)).to_equal(False)

    def test_one_of_just_three_minutes_is_good(self) -> None:
        challenge = passkeys.challenge_to_sign_in("192.0.2.7", False, now=100.0)
        expect(passkeys.take_sign_in(challenge, now=100.0 + 180)).to_equal(True)

    def test_one_that_is_too_old_is_used_up_all_the_same(self) -> None:
        challenge = passkeys.challenge_to_sign_in("192.0.2.7", False, now=100.0)
        expect(passkeys.take_sign_in(challenge, now=100.0 + 181)).to_equal(False)
        expect(passkeys.take_sign_in(challenge, now=101.0)).to_equal(False)

    def test_a_clock_set_back_does_not_make_one_good(self) -> None:
        challenge = passkeys.challenge_to_sign_in("192.0.2.7", False, now=100.0)
        expect(passkeys.take_sign_in(challenge, now=50.0)).to_equal(False)

    def test_each_one_given_is_another(self) -> None:
        first = passkeys.challenge_to_sign_in("192.0.2.7", False, now=100.0)
        second = passkeys.challenge_to_sign_in("192.0.2.7", False, now=100.0)
        expect(first == second).to_equal(False)

    def test_one_address_holds_four_at_most_its_oldest_giving_way(self) -> None:
        given = [
            passkeys.challenge_to_sign_in("192.0.2.7", False, now=100.0 + step)
            for step in range(passkeys.SIGN_IN_PER_PLACE + 1)
        ]
        expect(passkeys.take_sign_in(given[0], now=110.0)).to_equal(False)
        for kept in given[1:]:
            expect(passkeys.take_sign_in(kept, now=110.0)).to_equal(True)

    def test_one_address_pushes_out_only_its_own(self) -> None:
        theirs = [
            passkeys.challenge_to_sign_in("192.0.2.8", False, now=100.0)
            for _ in range(passkeys.SIGN_IN_PER_PLACE)
        ]
        for step in range(passkeys.SIGN_IN_PER_PLACE * 3):
            passkeys.challenge_to_sign_in("192.0.2.7", False, now=101.0 + step)
        for kept in theirs:
            expect(passkeys.take_sign_in(kept, now=120.0)).to_equal(True)

    def test_the_internet_never_pushes_out_the_local_network(self) -> None:
        home = [
            passkeys.challenge_to_sign_in(f"192.168.0.{number}", False, now=100.0)
            for number in range(passkeys.SIGN_IN_AT_MOST)
        ]
        for number in range(passkeys.SIGN_IN_AT_MOST * 2):
            passkeys.challenge_to_sign_in(f"203.0.113.{number}", True, now=101.0)
        for kept in home:
            expect(passkeys.take_sign_in(kept, now=102.0)).to_equal(True)

    def test_a_pool_holds_thirty_two_at_most(self) -> None:
        given = [
            passkeys.challenge_to_sign_in(f"203.0.113.{number}", True, now=100.0)
            for number in range(passkeys.SIGN_IN_AT_MOST + 1)
        ]
        expect(passkeys.take_sign_in(given[0], now=101.0)).to_equal(False)
        for kept in given[1:]:
            expect(passkeys.take_sign_in(kept, now=101.0)).to_equal(True)

    def test_expired_ones_leave_before_any_is_pushed_out(self) -> None:
        for number in (1, 2):
            passkeys.challenge_to_sign_in(f"203.0.113.{number}", True, now=0.0)
        good = [
            passkeys.challenge_to_sign_in(f"203.0.113.{number}", True, now=100.0)
            for number in range(3, passkeys.SIGN_IN_AT_MOST + 1)
        ]
        late = passkeys.challenge_to_sign_in("203.0.113.99", True, now=200.0)
        # Both old ones are gone: pushing out only the oldest would leave
        # the other taking the place of a good one.
        expect(len(passkeys._signing_in)).to_equal(len(good) + 1)
        for kept in good + [late]:
            expect(passkeys.take_sign_in(kept, now=201.0)).to_equal(True)

    def test_a_challenge_to_register_does_not_sign_in(self) -> None:
        challenge, _ = passkeys.begin("Phone", now=100.0)
        expect(passkeys.take_sign_in(challenge, now=101.0)).to_equal(False)
        expect(passkeys.take(challenge, now=101.0) is not None).to_equal(True)

    def test_a_challenge_to_sign_in_does_not_register(self) -> None:
        challenge = passkeys.challenge_to_sign_in("192.0.2.7", False, now=100.0)
        expect(passkeys.take(challenge, now=101.0)).to_equal(None)
        expect(passkeys.take_sign_in(challenge, now=101.0)).to_equal(True)

    def test_forgetting_what_is_pending_forgets_both(self) -> None:
        registering, _ = passkeys.begin("Phone", now=100.0)
        signing_in = passkeys.challenge_to_sign_in("192.0.2.7", False, now=100.0)
        passkeys.forget_pending()
        expect(passkeys.take(registering, now=101.0)).to_equal(None)
        expect(passkeys.take_sign_in(signing_in, now=101.0)).to_equal(False)

    def test_two_threads_never_take_the_same_challenge(self) -> None:
        for _ in range(20):
            challenge: str = passkeys.challenge_to_sign_in(
                "192.0.2.7", False, now=100.0
            )
            got: List[bool] = []
            start: threading.Barrier = threading.Barrier(8)

            def take() -> None:
                start.wait()
                got.append(passkeys.take_sign_in(challenge, now=101.0))

            threads = [threading.Thread(target=take) for _ in range(8)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            expect(got.count(True)).to_equal(1)


_HANDLE = b"0123456789abcdef"


class SignedWithTest(_WithState):
    def setUp(self) -> None:
        super().setUp()
        self.phone = Authenticator()
        self._keep_a_key(self.phone)

    def _keep_a_key(self, device: Authenticator) -> None:
        challenge = webauthn.new_challenge()
        made = device.create(challenge)
        found = webauthn.registered(
            made["client"], made["attestation"], challenge, [ORIGIN], RP_ID
        )
        self.identifier = found["id"]
        passkeys.add(found, "Phone", webauthn._b64(_HANDLE), now=1797530000)

    def _check(self, device: Optional[Authenticator] = None, **changed: Any) -> Any:
        """The check the page makes: what the device signs for a challenge."""
        challenge: str = webauthn.new_challenge()
        sent: Dict[str, bytes] = (device or self.phone).get(challenge, **changed)

        def check(key: Any) -> int:
            return webauthn.asserted(
                key,
                sent["client"],
                sent["data"],
                sent["signature"],
                challenge,
                [ORIGIN],
                RP_ID,
            )

        return check

    def _sign(self, check: Callable[[Any], int], **more: Any) -> str:
        return passkeys.signed_with(self.identifier, None, check, **more)

    def _kept(self) -> bytes:
        return (self.root / "s" / webauthn.KEPT_AS).read_bytes()

    def _write(self, content: bytes) -> None:
        path = self.root / "s" / webauthn.KEPT_AS
        path.write_bytes(content)
        path.chmod(0o600)

    def _refused(self, code: str, status: int, *args: Any, **more: Any) -> None:
        with self.assertRaises(passkeys.Refused) as caught:
            passkeys.signed_with(*args, **more)
        expect(caught.exception.code).to_equal(code)
        expect(caught.exception.status).to_equal(status)

    def test_a_key_kept_signs_in_and_its_mark_is_given(self) -> None:
        mark = self._sign(self._check())
        expect(mark).to_equal(_mark_kept(self.identifier))
        expect(passkeys.holds(mark)).to_equal(True)

    def test_an_unknown_identifier_is_refused(self) -> None:
        self._refused("passkey_unknown", 401, "AAAA", None, self._check())
        self._refused("passkey_unknown", 401, "not base64 !", None, self._check())

    def test_an_identifier_written_with_padding_is_the_same_key(self) -> None:
        padded = self.identifier + "=" * (-len(self.identifier) % 4)
        expect(padded == self.identifier).to_equal(False)
        mark = passkeys.signed_with(padded, None, self._check())
        expect(mark).to_equal(_mark_kept(self.identifier))

    def test_a_user_handle_that_is_not_the_one_kept_is_refused(self) -> None:
        self._refused(
            "passkey_wrong_user", 401, self.identifier, b"someone else", self._check()
        )

    def test_the_user_handle_kept_is_no_trouble(self) -> None:
        mark = passkeys.signed_with(self.identifier, _HANDLE, self._check())
        expect(mark).to_equal(_mark_kept(self.identifier))

    def test_a_user_handle_left_out_is_no_trouble(self) -> None:
        for left_out in (None, b""):
            with self.subTest(left_out):
                passkeys.signed_with(self.identifier, left_out, self._check())

    def test_the_check_is_not_made_for_a_wrong_user(self) -> None:
        def never(key: Any) -> int:
            raise AssertionError("checked")

        self._refused("passkey_wrong_user", 401, self.identifier, b"nobody", never)

    def test_the_count_and_when_it_was_last_used_are_kept(self) -> None:
        self._sign(self._check(), now=1797540000.7)
        record = json.loads(self._kept())
        expect(record["keys"][0]["count"]).to_equal(1)
        expect(record["keys"][0]["last_used"]).to_equal(1797540000)
        expect(passkeys.listed()[0]["last_used"]).to_equal(1797540000)

    def test_a_count_is_never_lowered_by_what_is_given(self) -> None:
        passkeys.signed_with(self.identifier, None, lambda key: 9)
        passkeys.signed_with(self.identifier, None, lambda key: 2)
        expect(json.loads(self._kept())["keys"][0]["count"]).to_equal(9)

    def test_the_check_is_given_the_key_kept(self) -> None:
        seen: List[Any] = []

        def check(key: Any) -> int:
            seen.append(key)
            return 1

        self._sign(check)
        expect(seen[0]["id"]).to_equal(self.identifier)
        expect(seen[0]["count"]).to_equal(0)

    def test_a_key_that_never_counts_signs_in_again_and_again(self) -> None:
        passkeys.remove(self.identifier)
        synced = Authenticator(synced=True)
        self._keep_a_key(synced)
        for _ in range(3):
            self._sign(self._check(synced))
        expect(json.loads(self._kept())["keys"][0]["count"]).to_equal(0)

    def test_a_count_that_goes_back_is_refused_as_copied(self) -> None:
        self.phone.count = 5
        self._sign(self._check())
        self.phone.count = 2
        self._refused("passkey_copied", 401, self.identifier, None, self._check())

    def test_a_count_that_stays_the_same_above_nothing_is_refused_as_copied(
        self,
    ) -> None:
        self.phone.count = 5
        self._sign(self._check())
        # It counts one more before it signs: this is 6 again.
        self.phone.count = 5
        self._refused("passkey_copied", 401, self.identifier, None, self._check())

    def test_a_count_that_falls_to_nothing_is_refused_as_copied(self) -> None:
        self.phone.count = 5
        self._sign(self._check())
        self.phone.count = -1
        self._refused("passkey_copied", 401, self.identifier, None, self._check())

    def test_a_key_that_was_copied_is_not_disabled(self) -> None:
        self.phone.count = 5
        self._sign(self._check())
        self.phone.count = 2
        self._refused("passkey_copied", 401, self.identifier, None, self._check())
        self.phone.count = 6
        self._sign(self._check())
        expect(passkeys.count()).to_equal(1)

    def test_a_refused_signature_changes_nothing_kept(self) -> None:
        before = self._kept()
        other = Authenticator()
        with self.assertRaises(webauthn.Refused) as caught:
            self._sign(self._check(other))
        expect(caught.exception.code).to_equal("wrong_signature")
        expect(self._kept()).to_equal(before)
        self.phone.count = 5
        self._sign(self._check())
        before = self._kept()
        self.phone.count = 2
        self._refused("passkey_copied", 401, self.identifier, None, self._check())
        expect(self._kept()).to_equal(before)

    def test_what_is_refused_by_the_check_is_passed_on_as_it_is(self) -> None:
        with self.assertRaises(webauthn.Refused) as caught:
            self._sign(self._check(flags=1))
        expect(caught.exception.code).to_equal("user_not_verified")

    def test_a_write_that_fails_still_signs_in_and_keeps_the_old_count(self) -> None:
        before = self._kept()
        with patch("mariner.server.state.write", side_effect=OSError("full")):
            with self.assertLogs(passkeys.logger, "WARNING"):
                mark = self._sign(self._check())
        expect(mark).to_equal(_mark_kept(self.identifier))
        expect(self._kept()).to_equal(before)

    def test_a_record_that_cannot_be_read_signs_nobody_in(self) -> None:
        self._write(b"{ not json")
        self._refused("passkey_unknown", 401, self.identifier, None, self._check())

    def test_nothing_kept_signs_nobody_in(self) -> None:
        passkeys.remove(self.identifier)
        self._refused("passkey_unknown", 401, self.identifier, None, self._check())

    def test_the_mark_is_short_and_not_the_identifier(self) -> None:
        mark = passkeys.mark_of(self.identifier)
        expect(len(mark)).to_equal(16)
        expect(all(one in "0123456789abcdef" for one in mark)).to_equal(True)
        expect(self.identifier in mark).to_equal(False)
        expect(passkeys.mark_of("another") == mark).to_equal(False)

    def test_a_mark_that_no_key_has_is_not_held(self) -> None:
        for odd in ("0" * 16, "", None, 5, b"bytes"):
            with self.subTest(odd):
                expect(passkeys.holds(odd)).to_equal(False)

    def test_a_removed_key_is_no_longer_held(self) -> None:
        mark = _mark_kept(self.identifier)
        expect(passkeys.holds(mark)).to_equal(True)
        passkeys.remove(self.identifier)
        expect(passkeys.holds(mark)).to_equal(False)

    def test_a_key_removed_and_added_again_does_not_hold_what_it_signed_before(
        self,
    ) -> None:
        mark = self._sign(self._check())
        expect(passkeys.holds(mark)).to_equal(True)
        record = json.loads(self._kept())
        again = {**record["keys"][0]}
        passkeys.remove(self.identifier)
        passkeys.add(
            {name: again[name] for name in ("id", "key", "alg", "count")},
            "Phone",
            record["user"],
        )
        expect(passkeys.holds(mark)).to_equal(False)
        expect(passkeys.holds(self._sign(self._check()))).to_equal(True)

    def test_a_key_kept_before_marks_as_it_did(self) -> None:
        record = json.loads(self._kept())
        for one in record["keys"]:
            one.pop("salt", None)
        self._write(json.dumps(record).encode("ascii"))
        mark = passkeys.mark_of(self.identifier)
        expect(passkeys.holds(mark)).to_equal(True)
        expect(self._sign(self._check())).to_equal(mark)

    def test_a_value_that_is_not_a_string_makes_the_record_unusable(self) -> None:
        mark = passkeys.mark_of(self.identifier)
        for odd in (5, None, ["a"], {"a": 1}):
            with self.subTest(odd=odd):
                record = json.loads(self._kept())
                record["keys"][0]["salt"] = odd
                self._write(json.dumps(record).encode("ascii"))
                expect(passkeys.holds(mark)).to_equal(False)

    def test_a_value_of_no_length_or_too_long_is_not_a_key(self) -> None:
        one = json.loads(self._kept())["keys"][0]
        expect(passkeys._is_a_key(one)).to_equal(True)
        expect(passkeys._is_a_key({**one, "salt": "a" * 64})).to_equal(True)
        for odd in ("", "a" * 65):
            with self.subTest(length=len(odd)):
                expect(passkeys._is_a_key({**one, "salt": odd})).to_equal(False)

    def test_the_mark_given_at_sign_in_is_held(self) -> None:
        expect(isinstance(json.loads(self._kept())["keys"][0]["salt"], str)).to_equal(
            True
        )
        mark = self._sign(self._check())
        expect(mark == passkeys.mark_of(self.identifier)).to_equal(False)
        expect(passkeys.holds(mark)).to_equal(True)
        expect(passkeys.holds(passkeys.mark_of(self.identifier))).to_equal(False)

    def test_writing_a_count_keeps_the_rest_of_the_record(self) -> None:
        record = json.loads(self._kept())
        record["later"] = {"kept": "for another version"}
        record["keys"][0]["more"] = 1
        self._write(json.dumps(record).encode())
        self._sign(self._check())
        after = json.loads(self._kept())
        expect(after["later"]).to_equal({"kept": "for another version"})
        expect(after["user"]).to_equal(record["user"])
        expect(after["keys"][0]["more"]).to_equal(1)
        expect(after["keys"][0]["count"]).to_equal(1)

    def test_adding_and_removing_keep_the_rest_of_the_record_too(self) -> None:
        record = json.loads(self._kept())
        record["later"] = 1
        self._write(json.dumps(record).encode())
        passkeys.add(_found("two"), "Other", record["user"])
        expect(json.loads(self._kept())["later"]).to_equal(1)
        passkeys.remove("two")
        expect(json.loads(self._kept())["later"]).to_equal(1)


class OnlyFromInternetTest(_WithState):
    def _on(self) -> None:
        passkeys.add(_found(), "Phone", "user-handle")
        passkeys.set_only(True)

    def test_a_passing_failure_keeps_only_keys_on(self) -> None:
        self._on()
        with patch(
            "os.lstat",
            side_effect=failing_once(os.lstat, passkeys.ONLY_AS, errno.EIO),
        ):
            expect(passkeys.only_from_internet()).to_equal(True)
        expect(passkeys.only_from_internet()).to_equal(True)

    def test_it_is_off_at_first(self) -> None:
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_it_is_turned_on_once_a_key_is_kept(self) -> None:
        passkeys.add(_found(), "Phone", "user-handle")
        passkeys.set_only(True)
        expect(passkeys.only_from_internet()).to_equal(True)

    def test_it_is_turned_off_again(self) -> None:
        self._on()
        passkeys.set_only(False)
        expect(passkeys.only_from_internet()).to_equal(False)
        expect(state.exists(passkeys.ONLY_AS)).to_equal(False)

    def test_turning_it_on_or_off_twice_changes_nothing(self) -> None:
        self._on()
        passkeys.set_only(True)
        expect(passkeys.only_from_internet()).to_equal(True)
        passkeys.set_only(False)
        passkeys.set_only(False)
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_it_cannot_be_on_with_no_key(self) -> None:
        with self.assertRaises(passkeys.Refused) as raised:
            passkeys.set_only(True)
        expect(raised.exception.code).to_equal("passkeys_none")
        expect(raised.exception.status).to_equal(409)
        expect(passkeys.only_from_internet()).to_equal(False)
        expect(state.exists(passkeys.ONLY_AS)).to_equal(False)

    def test_it_cannot_be_on_where_the_keys_kept_cannot_be_read(self) -> None:
        state.write(webauthn.KEPT_AS, b"{ not a record")
        with self.assertRaises(passkeys.Refused) as raised:
            passkeys.set_only(True)
        expect(raised.exception.code).to_equal("passkeys_none")

    def test_it_can_always_be_turned_off(self) -> None:
        passkeys.set_only(False)
        self._on()
        state.remove(webauthn.KEPT_AS)
        passkeys.set_only(False)
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_it_is_kept_in_a_file_of_its_own_where_only_mariner_reads(self) -> None:
        self._on()
        path = self.root / "s" / passkeys.ONLY_AS
        expect(path.stat().st_mode & 0o077).to_equal(0)
        expect(passkeys.ONLY_AS).to_equal("access-keys-only")
        # Not in the settings, which the page changes without a password,
        # nor in the record of the keys.
        expect(state.exists("settings.json")).to_equal(False)
        expect("only" in (self.root / "s" / webauthn.KEPT_AS).read_text()).to_equal(
            False
        )

    def test_it_outlasts_a_restart(self) -> None:
        self._on()
        state.forget()
        expect(passkeys.only_from_internet()).to_equal(True)

    def test_it_stays_on_when_the_keys_cannot_be_read(self) -> None:
        # Else damaging a file would let the password in from the Internet.
        self._on()
        state.write(webauthn.KEPT_AS, b"{ not a record")
        expect(passkeys.only_from_internet()).to_equal(True)

    def test_what_cannot_be_written_is_said_and_changes_nothing(self) -> None:
        passkeys.add(_found(), "Phone", "user-handle")
        with patch.object(state, "write", side_effect=OSError(30, "Read-only")):
            with self.assertRaises(OSError):
                passkeys.set_only(True)
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_the_last_key_is_not_removed_while_it_is_on(self) -> None:
        self._on()
        with self.assertRaises(passkeys.Refused) as raised:
            passkeys.remove("one")
        expect(raised.exception.code).to_equal("passkeys_only_last_key")
        expect(raised.exception.status).to_equal(409)
        expect("Turn that off first" in raised.exception.description).to_equal(True)
        expect(passkeys.count()).to_equal(1)

    def test_a_key_that_is_not_the_last_is_removed_while_it_is_on(self) -> None:
        self._on()
        passkeys.add(_found("two"), "Laptop", "user-handle")
        passkeys.remove("one")
        expect([one["id"] for one in passkeys.listed()]).to_equal(["two"])

    def test_a_key_that_is_not_kept_is_not_found_while_it_is_on(self) -> None:
        self._on()
        with self.assertRaises(passkeys.Refused) as raised:
            passkeys.remove("nothing")
        expect(raised.exception.code).to_equal("passkey_not_found")

    def test_the_last_key_is_removed_once_it_is_off(self) -> None:
        self._on()
        passkeys.set_only(False)
        passkeys.remove("one")
        expect(passkeys.count()).to_equal(0)

    def test_nothing_turns_it_off_by_itself(self) -> None:
        self._on()
        passkeys.add(_found("two"), "Laptop", "user-handle")
        passkeys.remove("two")
        expect(passkeys.only_from_internet()).to_equal(True)
