"""The access keys kept, and where they can be made."""

import json
from typing import Any, Dict
from unittest.mock import patch

from pyexpect import expect

from mariner import webauthn
from mariner.server import passkeys, state
from mariner.tests.authenticator import RP_ID
from mariner.tests.test_auth import _WithState


def _found(identifier: str = "one") -> Dict[str, Any]:
    """What ``webauthn.registered`` gives, for a key that is not real."""
    return {"id": identifier, "key": "secret-part", "alg": -7, "count": 4}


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
        expect(json.loads(path.read_bytes())).to_equal(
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
        # What is set aside is no longer open to others.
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
        since = (self.root / "s" / passkeys.SET_ASIDE_AS).lstat().st_ctime
        with patch("time.time", return_value=since + 86400):
            passkeys.listed()
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(True)

    def test_what_was_set_aside_is_kept_for_thirty_days(self) -> None:
        since = self._set_aside()
        with patch("time.time", return_value=since + 29 * 86400):
            passkeys.listed()
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(True)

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
        with _name(RP_ID):
            expect(passkeys.usable_here(RP_ID)).to_equal(True)
            expect(passkeys.usable_here(f"{RP_ID}:5443")).to_equal(True)
            expect(passkeys.usable_here(RP_ID.upper())).to_equal(True)
            expect(passkeys.usable_here(f"{RP_ID}.")).to_equal(True)
            expect(passkeys.usable_here(f"{RP_ID.upper()}.:443")).to_equal(True)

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
