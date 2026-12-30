"""The one-time code asked of who signs in from the Internet."""

import contextlib
import errno
import json
import os
import time
from typing import Any, Callable, List, Optional, Tuple
from unittest.mock import patch

from pyexpect import expect

from mariner import passwords, totp
from mariner.server import auth, journal, passkeys, state
from mariner.tests.faults import FailingAtRead, failing_once
from mariner.tests.test_auth import PASSWORD, _WithClient, _WithState

INTERNET = "203.0.113.5"
LOCAL = "192.168.1.20"


def _code(secret: str, later: int = 0) -> str:
    return totp.code_at(secret, time.time() + later) or ""


def _set_up() -> str:
    secret = auth.start_code()
    expect(auth.confirm_code(_code(secret))).to_equal(True)
    return secret


class CodeKeptTest(_WithState):
    def test_there_is_none_at_first(self) -> None:
        expect(auth.code_is_set()).to_equal(False)
        expect(auth.check_code("123456")).to_equal(False)

    def test_one_is_in_force_once_a_code_of_it_was_given(self) -> None:
        # Else a phone that never took the secret in would lock its owner
        # out of the Internet.
        secret = auth.start_code()
        expect(auth.code_is_set()).to_equal(False)
        expect(auth.confirm_code("000000")).to_equal(False)
        expect(auth.code_is_set()).to_equal(False)
        expect(auth.confirm_code(_code(secret))).to_equal(True)
        expect(auth.code_is_set()).to_equal(True)

    def test_it_is_kept_where_only_mariner_reads(self) -> None:
        _set_up()
        kept = self.root / "s" / totp.KEPT_AS
        expect(kept.stat().st_mode & 0o077).to_equal(0)

    def test_a_code_is_taken_once(self) -> None:
        secret = _set_up()
        # The one that confirmed it has served.
        expect(auth.check_code(_code(secret))).to_equal(False)
        after = _code(secret, 30)
        expect(auth.check_code(after)).to_equal(True)
        expect(auth.check_code(after)).to_equal(False)

    def test_which_holds_through_a_restart(self) -> None:
        secret = _set_up()
        after = _code(secret, 30)
        expect(auth.check_code(after)).to_equal(True)
        state.forget()
        auth.forget_code_seen()
        expect(auth.code_is_set()).to_equal(True)
        expect(auth.check_code(after)).to_equal(False)

    def test_a_code_set_up_from_a_terminal_serves_at_once(self) -> None:
        # ``meepearl set-code`` while Meepearl runs: what is remembered of
        # the last code of the old secret is nothing to the new one.
        old = _set_up()
        expect(auth.check_code(_code(old, 30))).to_equal(True)
        new = totp.new_secret()
        step = int(time.time()) // totp.PERIOD_SECS - 5
        state.write(
            totp.KEPT_AS, json.dumps({"secret": new, "last": step}).encode("ascii")
        )
        expect(auth.check_code(_code(new))).to_equal(True)

    def test_another_takes_its_place_only_once_confirmed(self) -> None:
        old = _set_up()
        new = auth.start_code()
        expect(auth.code_step(_code(old, 30)) is None).to_equal(False)
        expect(auth.confirm_code(_code(new))).to_equal(True)
        expect(auth.check_code(_code(old, 30))).to_equal(False)
        expect(auth.check_code(_code(new, 30))).to_equal(True)

    def test_it_can_be_done_away_with(self) -> None:
        _set_up()
        auth.remove_code()
        expect(auth.code_is_set()).to_equal(False)

    def _kept(self) -> bytes:
        return (self.root / "s" / totp.KEPT_AS).read_bytes()

    def _fails_once(self) -> Any:
        return patch("os.open", side_effect=failing_once(os.open, totp.KEPT_AS))

    def test_start_code_on_a_passing_failure_keeps_the_record(self) -> None:
        _set_up()
        before = self._kept()
        with self._fails_once():
            with self.assertRaises(OSError):
                auth.start_code()
        expect(self._kept()).to_equal(before)
        expect(auth.code_is_set()).to_equal(True)

    def test_ending_sessions_on_a_passing_failure_writes_nothing_and_raises(
        self,
    ) -> None:
        _set_up()
        before = self._kept()
        with self._fails_once():
            with self.assertRaises(OSError):
                auth.end_code_sessions()
        expect(self._kept()).to_equal(before)

    def test_wrong_code_count_on_a_passing_failure_keeps_secret_and_counts(
        self,
    ) -> None:
        _set_up()
        auth._count_wrong_codes()
        before = self._kept()
        with self._fails_once():
            with self.assertLogs("mariner.server.auth", level="WARNING"):
                auth._count_wrong_codes()
        expect(self._kept()).to_equal(before)
        expect(auth.code_is_set()).to_equal(True)

    def test_confirming_on_a_passing_failure_keeps_the_record(self) -> None:
        secret = auth.start_code()
        before = self._kept()
        with self._fails_once():
            with self.assertRaises(OSError):
                auth.confirm_code(_code(secret))
        expect(self._kept()).to_equal(before)

    def test_a_session_of_the_code_is_not_answered_while_the_record_cannot_be_read(
        self,
    ) -> None:
        _set_up()
        mark = auth._code_mark(auth._code_record())
        with self._fails_once():
            expect(auth._came_in_with_the_code({auth._WITH_CODE_AS: mark})).to_equal(
                False
            )
        expect(auth._came_in_with_the_code({auth._WITH_CODE_AS: mark})).to_equal(True)


class _FromPlaces(_WithClient):
    def setUp(self) -> None:
        super().setUp()
        auth.set_password(PASSWORD)

    def _from(self, address: str) -> Any:
        client = self.application.test_client()
        client.environ_base["REMOTE_ADDR"] = address
        return client

    def _sign_in(self, client: Any, **more: Any) -> Any:
        return client.post("/api/auth/login", json={"password": PASSWORD, **more})


class SignInFromTheInternetTest(_FromPlaces):
    def test_without_a_code_set_up_nobody_signs_in_from_there(self) -> None:
        response = self._sign_in(self._from(INTERNET))
        expect(response.status_code).to_equal(403)
        expect(response.get_json()["code"]).to_equal("code_not_set")

    def test_which_tells_nothing_of_the_password(self) -> None:
        wrong = self._from(INTERNET).post(
            "/api/auth/login", json={"password": "not the one at all"}
        )
        expect(wrong.status_code).to_equal(403)
        expect(wrong.get_json()["code"]).to_equal("code_not_set")

    def test_the_password_and_the_code_sign_in(self) -> None:
        secret = _set_up()
        client = self._from(INTERNET)
        response = self._sign_in(client, code=_code(secret, 30))
        expect(response.status_code).to_equal(200)
        expect(self.state_of(client)["signed_in"]).to_equal(True)

    def test_a_password_that_cannot_be_told_from_the_one_in_place_signs_nobody_in(
        self,
    ) -> None:
        client = self._from(LOCAL)
        real_generation: Callable[[], Optional[str]] = auth.generation
        real_claim: Callable[[str], int] = auth.claim_attempt
        cannot_tell: List[bool] = [False]

        def claim(count: str) -> Any:
            # The checks before this one still see the password in place.
            cannot_tell[0] = True
            return real_claim(count)

        def generation() -> Any:
            return None if cannot_tell[0] else real_generation()

        with patch.object(auth, "claim_attempt", claim), patch.object(
            auth, "generation", generation
        ):
            response = self._sign_in(client)
        expect(response.status_code).to_equal(401)
        expect(response.get_json()["code"]).to_equal("wrong_password")
        expect(self.state_of(client)["signed_in"]).to_equal(False)

    def test_the_password_alone_does_not(self) -> None:
        _set_up()
        response = self._sign_in(self._from(INTERNET))
        expect(response.status_code).to_equal(401)
        expect(response.get_json()["code"]).to_equal("wrong_password")

    def test_nor_with_a_wrong_code_and_it_is_said_the_same(self) -> None:
        secret = _set_up()
        wrong_code = self._sign_in(self._from(INTERNET), code="000000")
        wrong_password = self._from("198.51.100.9").post(
            "/api/auth/login",
            json={"password": "not the one at all", "code": _code(secret, 30)},
        )
        expect(wrong_code.status_code).to_equal(401)
        # Which of the two was wrong is not told.
        expect(wrong_code.get_json()).to_equal(wrong_password.get_json())

    def test_nor_by_the_time_it_takes(self) -> None:
        # A hash of an earlier version is made again at a sign-in, which
        # takes a while: not before the code was the right one too.
        secret = _set_up()
        kept = self.root / "s" / passwords.KEPT_AS
        before = kept.read_bytes()
        with patch.object(passwords, "SCRYPT_N", 2**5):
            self._sign_in(self._from(INTERNET), code="000000")
            expect(kept.read_bytes()).to_equal(before)
            code = _code(secret, 30)
            signed_in = self._sign_in(self._from(INTERNET), code=code)
        expect(signed_in.status_code).to_equal(200)
        expect(json.loads(kept.read_bytes())["n"]).to_equal(2**5)

    def test_a_code_sent_with_a_wrong_password_still_serves(self) -> None:
        # The owner's slip of the finger does not cost half a minute.
        secret = _set_up()
        code = _code(secret, 30)
        client = self._from(INTERNET)
        client.post(
            "/api/auth/login", json={"password": "not the one at all", "code": code}
        )
        expect(self._sign_in(client, code=code).status_code).to_equal(200)

    def test_a_code_signs_in_once(self) -> None:
        secret = _set_up()
        code = _code(secret, 30)
        expect(self._sign_in(self._from(INTERNET), code=code).status_code).to_equal(200)
        again = self._sign_in(self._from("198.51.100.9"), code=code)
        expect(again.status_code).to_equal(401)

    def test_on_the_local_network_the_password_is_enough(self) -> None:
        _set_up()
        expect(self._sign_in(self._from(LOCAL)).status_code).to_equal(200)


class SessionsAndPlacesTest(_FromPlaces):
    def test_one_signed_in_at_home_is_not_signed_in_from_the_internet(self) -> None:
        # A phone that leaves the house, or a cookie that was copied.
        _set_up()
        client = self._from(LOCAL)
        self._sign_in(client)
        expect(self.state_of(client)["signed_in"]).to_equal(True)
        client.environ_base["REMOTE_ADDR"] = INTERNET
        expect(self.state_of(client)["signed_in"]).to_equal(False)
        response = client.get("/api/settings")
        expect(response.status_code).to_equal(401)
        expect(response.get_json()["code"]).to_equal("login_required")
        # And is again, back home.
        client.environ_base["REMOTE_ADDR"] = LOCAL
        expect(self.state_of(client)["signed_in"]).to_equal(True)

    def test_one_signed_in_with_the_code_is_signed_in_everywhere(self) -> None:
        secret = _set_up()
        client = self._from(INTERNET)
        self._sign_in(client, code=_code(secret, 30))
        expect(client.get("/api/settings").status_code).to_equal(200)
        client.environ_base["REMOTE_ADDR"] = LOCAL
        expect(client.get("/api/settings").status_code).to_equal(200)

    def test_doing_away_with_the_code_ends_what_it_opened_from_outside(self) -> None:
        # Nobody signs in from the Internet without one: nobody stays
        # signed in from there either.
        secret = _set_up()
        client = self._from(INTERNET)
        self._sign_in(client, code=_code(secret, 30))
        auth.remove_code()
        expect(self.state_of(client)["signed_in"]).to_equal(False)
        expect(client.get("/api/settings").status_code).to_equal(401)
        # At home it holds.
        client.environ_base["REMOTE_ADDR"] = LOCAL
        expect(client.get("/api/settings").status_code).to_equal(200)

    def test_a_new_code_does_not_bring_back_what_the_old_one_opened(self) -> None:
        # A phone that was lost: its browser holds a session. The code is
        # done away with and set up on the new phone.
        secret = _set_up()
        lost = self._from(INTERNET)
        self._sign_in(lost, code=_code(secret, 30))
        auth.remove_code()
        _set_up()
        expect(self.state_of(lost)["signed_in"]).to_equal(False)
        expect(lost.get("/api/settings").status_code).to_equal(401)

    def test_nor_does_replacing_the_phone(self) -> None:
        secret = _set_up()
        old = self._from(INTERNET)
        self._sign_in(old, code=_code(secret, 30))
        _set_up()
        expect(old.get("/api/settings").status_code).to_equal(401)

    def test_changing_the_password_from_outside_leaves_one_signed_in(self) -> None:
        secret = _set_up()
        client = self._from(INTERNET)
        self._sign_in(client, code=_code(secret, 30))
        changed = client.post(
            "/api/auth/password",
            json={"current": PASSWORD, "new": "another one, longer!"},
        )
        expect(changed.status_code).to_equal(200)
        client.environ_base["HTTP_X_MEEPEARL_KEY"] = changed.get_json()["page_key"]
        expect(self.state_of(client)["signed_in"]).to_equal(True)
        expect(client.get("/api/settings").status_code).to_equal(200)

    def test_changing_it_at_home_does_not_make_a_session_for_outside(self) -> None:
        _set_up()
        client = self._from(LOCAL)
        self._sign_in(client)
        changed = client.post(
            "/api/auth/password",
            json={"current": PASSWORD, "new": "another one, longer!"},
        )
        client.environ_base["HTTP_X_MEEPEARL_KEY"] = changed.get_json()["page_key"]
        client.environ_base["REMOTE_ADDR"] = INTERNET
        expect(self.state_of(client)["signed_in"]).to_equal(False)

    def test_the_page_is_told_where_it_is_seen_from(self) -> None:
        expect(self.state_of(self._from(LOCAL))).to_equal(
            {
                "password_set": True,
                "signed_in": False,
                "from_internet": False,
                "code_set": False,
                "passkeys_set": False,
                "passkeys_here": False,
                "password_here": True,
                "host_commands": True,
            }
        )
        _set_up()
        told = self.state_of(self._from(INTERNET))
        expect(told["from_internet"]).to_equal(True)
        expect(told["code_set"]).to_equal(True)
        # For the page not to offer what would be refused.
        expect(told["host_commands"]).to_equal(False)
        with patch("mariner.config.get_host_commands_from_internet", return_value=True):
            expect(self.state_of(self._from(INTERNET))["host_commands"]).to_equal(True)

    def test_a_body_is_not_taken_in_from_a_session_without_the_code(self) -> None:
        # What the web server asks before storing a file.
        _set_up()
        client = self._from(LOCAL)
        self._sign_in(client)
        with client.session_transaction() as held:
            session = dict(held)
        key = client.environ_base["HTTP_X_MEEPEARL_KEY"]
        expect(auth.refusal("/api/upload_file", session, key, "POST", LOCAL)).to_equal(
            None
        )
        refused = auth.refusal("/api/upload_file", session, key, "POST", INTERNET)
        assert refused is not None
        expect(refused["code"]).to_equal("login_required")


class SettingItUpTest(_FromPlaces):
    def setUp(self) -> None:
        super().setUp()
        self.client = self._from(LOCAL)
        self._sign_in(self.client)

    def test_it_is_set_up_by_who_is_signed_in(self) -> None:
        stranger = self._from(LOCAL)
        expect(stranger.post("/api/auth/code/start").status_code).to_equal(401)
        expect(auth.code_is_set()).to_equal(False)

    def test_and_from_the_local_network_alone(self) -> None:
        secret = _set_up()
        outside = self._from(INTERNET)
        self._sign_in(outside, code=_code(secret, 30))
        for path in ("/api/auth/code/start", "/api/auth/code/remove"):
            response = outside.post(path, json={"current": PASSWORD})
            expect(response.status_code).to_equal(403)
            expect(response.get_json()["code"]).to_equal("local_network_only")
        expect(auth.code_is_set()).to_equal(True)

    def test_starting_gives_what_the_phone_takes_in(self) -> None:
        with_name = self.client.post("/api/auth/code/start").get_json()
        expect(len(with_name["secret"])).to_equal(32)
        expect(with_name["uri"].startswith("otpauth://totp/Meepearl:")).to_equal(True)
        expect(with_name["secret"] in with_name["uri"]).to_equal(True)
        expect(auth.code_is_set()).to_equal(False)

    def test_a_right_code_puts_it_in_force(self) -> None:
        secret = self.client.post("/api/auth/code/start").get_json()["secret"]
        wrong = self.client.post("/api/auth/code/confirm", json={"code": "000000"})
        expect(wrong.status_code).to_equal(400)
        expect(wrong.get_json()["code"]).to_equal("wrong_code")
        right = self.client.post("/api/auth/code/confirm", json={"code": _code(secret)})
        expect(right.status_code).to_equal(200)
        expect(self.state_of()["code_set"]).to_equal(True)

    def test_putting_another_in_its_place_asks_for_the_password(self) -> None:
        # A page left open at home is not enough to move the code to
        # another phone.
        _set_up()
        without = self.client.post("/api/auth/code/start")
        expect(without.status_code).to_equal(400)
        wrong = self.client.post("/api/auth/code/start", json={"current": "not it"})
        expect(wrong.status_code).to_equal(401)
        expect(wrong.get_json()["code"]).to_equal("wrong_password")
        right = self.client.post("/api/auth/code/start", json={"current": PASSWORD})
        expect(right.status_code).to_equal(200)
        expect(len(right.get_json()["secret"])).to_equal(32)

    def test_doing_away_with_it_asks_for_the_password(self) -> None:
        _set_up()
        wrong = self.client.post("/api/auth/code/remove", json={"current": "not it"})
        expect(wrong.status_code).to_equal(401)
        expect(auth.code_is_set()).to_equal(True)
        right = self.client.post("/api/auth/code/remove", json={"current": PASSWORD})
        expect(right.status_code).to_equal(200)
        expect(auth.code_is_set()).to_equal(False)


class PasswordKnownTest(_FromPlaces):
    """Whoever has the password and not the phone is left to guess the
    code: one chance in some hundred thousand at each try."""

    def _guess(self, address: str = INTERNET) -> Any:
        with auth._attempts_lock:
            # As if time had passed: only what follows is looked at here.
            auth._attempts.clear()
            auth._internet_attempts.clear()
        return self._sign_in(self._from(address), code="000000")

    def test_wrong_codes_with_the_right_password_are_noted_as_such(self) -> None:
        # For the owner to learn that the password is known.
        _set_up()
        answer = self._guess()
        # The stranger is told what a wrong password is told.
        expect(answer.get_json()["code"]).to_equal("wrong_password")
        expect(journal.entries()[0]["what"]).to_equal("wrong_code")
        self._from(INTERNET).post(
            "/api/auth/login", json={"password": "not the one at all", "code": "000000"}
        )
        expect(journal.entries()[0]["what"]).to_equal("wrong_password")

    def test_after_some_of_them_the_internet_is_closed_until_home_signs_in(
        self,
    ) -> None:
        secret = _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            expect(self._guess().status_code).to_equal(401)
        # Even with the right code: the guessing could go on for months.
        with auth._attempts_lock:
            auth._attempts.clear()
            auth._internet_attempts.clear()
        closed = self._sign_in(self._from("198.51.100.9"), code=_code(secret, 30))
        expect(closed.status_code).to_equal(403)
        expect(closed.get_json()["code"]).to_equal("code_locked")
        # The password is what is closed: an access key still signs in.
        expect(closed.get_json()["description"]).to_contain(
            "Signing in from the Internet with the password is closed, after "
            "too many failed attempts, until"
        )
        # That the password was the right one is not told to who sent it.
        expect("right password" in closed.get_json()["description"]).to_equal(False)
        # The way out that is open, and where the others are told.
        expect(closed.get_json()["description"]).to_contain(
            "You can still sign in with an access key; the other ways to open it "
            "again are in the documentation, under Troubleshooting."
        )
        expect(
            "code_locked" in [entry["what"] for entry in journal.entries()]
        ).to_equal(True)
        # Home is as it was, and opens the Internet again.
        expect(self._sign_in(self._from(LOCAL)).status_code).to_equal(200)
        opened = self._sign_in(self._from("198.51.100.9"), code=_code(secret, 30))
        expect(opened.status_code).to_equal(200)

    def test_which_a_restart_does_not_undo(self) -> None:
        _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            self._guess()
        state.forget()
        auth.forget_attempts()
        expect(self._guess().get_json()["code"]).to_equal("code_locked")

    def test_the_owner_s_own_slips_are_forgotten_at_the_next_sign_in(self) -> None:
        secret = _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING - 1):
            self._guess()
        with auth._attempts_lock:
            auth._attempts.clear()
            auth._internet_attempts.clear()
        expect(
            self._sign_in(self._from(INTERNET), code=_code(secret, 30)).status_code
        ).to_equal(200)
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING - 1):
            expect(self._guess().status_code).to_equal(401)

    def test_they_are_counted_even_where_nothing_can_be_kept(self) -> None:
        # A card gone read-only: the page stays open, and so must this.
        _set_up()
        real: Callable[[str, bytes], None] = state.write

        def not_the_code(name: str, content: bytes) -> None:
            if name == totp.KEPT_AS:
                raise OSError(30, "Read-only file system")
            real(name, content)

        with patch.object(state, "write", side_effect=not_the_code):
            for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
                self._guess()
            expect(self._guess().get_json()["code"]).to_equal("code_locked")

    def test_a_code_set_up_from_a_terminal_starts_from_nothing_too(self) -> None:
        # ``meepearl reset-code`` then ``set-code`` while Meepearl runs,
        # after the Internet was closed: the new phone's code opens.
        _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            self._guess()
        new = totp.new_secret()
        state.write(
            totp.KEPT_AS, json.dumps({"secret": new, "last": 0}).encode("ascii")
        )
        with auth._attempts_lock:
            auth._attempts.clear()
            auth._internet_attempts.clear()
        opened = self._sign_in(self._from("198.51.100.9"), code=_code(new))
        expect(opened.status_code).to_equal(200)

    def test_changing_the_password_at_home_opens_the_internet_again(self) -> None:
        # The owner hears of it and changes the password from a browser
        # that was signed in already: the guesser no longer has it.
        secret = _set_up()
        home = self._from(LOCAL)
        self._sign_in(home)
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            self._guess()
        changed = home.post(
            "/api/auth/password",
            json={"current": PASSWORD, "new": "another one, longer!"},
        )
        expect(changed.status_code).to_equal(200)
        with auth._attempts_lock:
            auth._attempts.clear()
            auth._internet_attempts.clear()
        away = self._from("198.51.100.9").post(
            "/api/auth/login",
            json={"password": "another one, longer!", "code": _code(secret, 30)},
        )
        expect(away.status_code).to_equal(200)

    def test_changing_it_from_the_internet_does_not(self) -> None:
        # Whoever is guessing may be the one who changes it.
        secret = _set_up()
        outside = self._from(INTERNET)
        self._sign_in(outside, code=_code(secret, 30))
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            self._guess("198.51.100.9")
        outside.post(
            "/api/auth/password",
            json={"current": PASSWORD, "new": "another one, longer!"},
        )
        expect(auth.wrong_codes()).to_equal(auth.WRONG_CODES_BEFORE_CLOSING)

    def _open_again(self, secret: str, password: str) -> Any:
        with auth._attempts_lock:
            auth._attempts.clear()
            auth._internet_attempts.clear()
        return self._from("198.51.100.9").post(
            "/api/auth/login",
            json={"password": password, "code": _code(secret, 30)},
        )

    def test_a_password_set_from_a_terminal_opens_the_internet_again(self) -> None:
        # ``sudo meepearl set-password`` while Meepearl runs: the guesser no
        # longer has it, and nobody need sign in at home besides.
        secret = _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            self._guess()
        record = passwords.record_for("another one, longer!")
        state.write(passwords.KEPT_AS, json.dumps(record).encode("ascii"))
        expect(auth.wrong_codes()).to_equal(0)
        opened = self._open_again(secret, "another one, longer!")
        expect(opened.status_code).to_equal(200)

    def test_so_does_it_after_a_restart(self) -> None:
        secret = _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            self._guess()
        record = passwords.record_for("another one, longer!")
        state.write(passwords.KEPT_AS, json.dumps(record).encode("ascii"))
        # As a Meepearl just started: nothing but what is kept.
        auth._wrong_codes_seen = None
        opened = self._open_again(secret, "another one, longer!")
        expect(opened.status_code).to_equal(200)

    def test_a_password_chosen_again_at_home_opens_the_internet_again(self) -> None:
        # Lost, done away with from a terminal, and chosen in the page.
        secret = _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            self._guess()
        auth.clear_password()
        chosen = self._from(LOCAL).post(
            "/api/auth/setup", json={"password": "another one, longer!"}
        )
        expect(chosen.status_code).to_equal(200)
        opened = self._open_again(secret, "another one, longer!")
        expect(opened.status_code).to_equal(200)

    def test_changed_from_the_internet_it_stays_closed_after_a_restart(self) -> None:
        secret = _set_up()
        outside = self._from(INTERNET)
        self._sign_in(outside, code=_code(secret, 30))
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            self._guess("198.51.100.9")
        outside.post(
            "/api/auth/password",
            json={"current": PASSWORD, "new": "another one, longer!"},
        )
        auth._wrong_codes_seen = None
        expect(auth.wrong_codes()).to_equal(auth.WRONG_CODES_BEFORE_CLOSING)

    def test_a_new_code_starts_from_nothing(self) -> None:
        _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            self._guess()
        _set_up()
        expect(self._guess().get_json()["code"]).to_equal("wrong_password")


class ClockTest(_WithState):
    def test_a_code_that_served_while_the_clock_was_ahead_does_not_shut_it(
        self,
    ) -> None:
        secret = auth.start_code()
        now = 1_800_000_000.0
        expect(auth.confirm_code(totp.code_at(secret, now) or "", now=now)).to_equal(
            True
        )
        ahead = now + 86400
        expect(auth.check_code(totp.code_at(secret, ahead) or "", now=ahead)).to_equal(
            True
        )
        # Put right, the clock is a day behind the last code that served.
        later = now + 120
        expect(auth.check_code(totp.code_at(secret, later) or "", now=later)).to_equal(
            True
        )
        # And still none serves twice.
        expect(auth.check_code(totp.code_at(secret, later) or "", now=later)).to_equal(
            False
        )


class OddBodiesTest(_FromPlaces):
    def test_a_password_that_is_no_text_is_a_wrong_one(self) -> None:
        # Half of a pair of characters, which cannot be written down.
        answer = self._from(LOCAL).post(
            "/api/auth/login",
            data='{"password": "\\ud800 not the one at all"}',
            content_type="application/json",
        )
        expect(answer.status_code).to_equal(401)
        expect(journal.entries()[0]["what"]).to_equal("wrong_password")

    def test_a_new_password_that_is_no_text_is_not_taken(self) -> None:
        client = self._from(LOCAL)
        client.post("/api/auth/login", json={"password": PASSWORD})
        answer = client.post(
            "/api/auth/password",
            data='{"current": "%s", "new": "\\ud800 correct horse battery"}' % PASSWORD,
            content_type="application/json",
        )
        expect(answer.status_code).to_equal(400)
        expect(answer.get_json()["code"]).to_equal("password_not_text")
        expect(auth.check_password(PASSWORD)).to_equal(True)

    def test_a_body_nested_beyond_reason_is_no_password(self) -> None:
        deep = "[" * 100000 + "]" * 100000
        answer = self._from(LOCAL).post(
            "/api/auth/login", data=deep, content_type="application/json"
        )
        expect(answer.status_code).to_equal(400)


class CountsApartTest(_FromPlaces):
    def test_wrong_ones_from_the_internet_do_not_make_home_wait(self) -> None:
        secret = _set_up()
        for sent in range(25):
            self._from(f"198.51.100.{sent + 1}").post(
                "/api/auth/login",
                json={"password": "not the one at all", "code": _code(secret)},
            )
        # A computer of the house that has no count of its own yet.
        answer = self._sign_in(self._from("192.168.1.60"))
        expect(answer.status_code).to_equal(200)


class CodeUnreadableRoutesTest(_FromPlaces):
    def test_the_state_route_says_unavailable_on_a_passing_failure(self) -> None:
        _set_up()
        client = self._from(INTERNET)
        with patch("os.open", side_effect=failing_once(os.open, totp.KEPT_AS)):
            answered = client.get("/api/auth/state")
        expect(answered.status_code).to_equal(200)
        expect(answered.get_json()["unavailable"]).to_equal(True)

    def test_signing_in_from_the_internet_answers_503_on_a_passing_failure(
        self,
    ) -> None:
        secret = _set_up()
        client = self._from(INTERNET)
        with patch("os.open", side_effect=failing_once(os.open, totp.KEPT_AS)):
            answered = self._sign_in(client, code=_code(secret, 30))
        expect(answered.status_code).to_equal(503)
        expect(answered.get_json()["code"]).to_equal("state_unavailable")


class CountUnreadableTest(_FromPlaces):
    """What is kept of the code cannot be read at the moment a count is
    made: the count is kept in memory, and what was done goes on."""

    def _read_fails_after(self, noted: str) -> None:
        """The first read of the code's record fails once *noted* has been
        written in the journal."""
        stack: contextlib.ExitStack[Any] = contextlib.ExitStack()
        self.addCleanup(stack.close)
        real_note: Callable[..., None] = journal.note

        def note(what: str, *more: Any, **named: Any) -> Any:
            answer = real_note(what, *more, **named)
            if what == noted:
                stack.enter_context(
                    patch("os.open", side_effect=failing_once(os.open, totp.KEPT_AS))
                )
            return answer

        stack.enter_context(patch.object(journal, "note", side_effect=note))

    def test_a_change_of_password_is_not_undone_by_a_passing_failure(self) -> None:
        _set_up()
        client = self._from(LOCAL)
        expect(self._sign_in(client).status_code).to_equal(200)
        self._read_fails_after("password_changed")
        with self.assertLogs("mariner.server.auth", level="WARNING"):
            answered = client.post(
                "/api/auth/password",
                json={"current": PASSWORD, "new": "a new passphrase!"},
            )
        expect(answered.status_code).to_equal(200)
        expect(auth.check_password("a new passphrase!")).to_equal(True)
        expect(self.state_of(client)["signed_in"]).to_equal(True)

    def test_a_wrong_code_is_counted_though_the_record_cannot_be_read(self) -> None:
        _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING - 1):
            auth._count_wrong_codes()
        self._read_fails_after("wrong_code")
        with self.assertLogs("mariner.server.auth", level="WARNING"):
            answered = self._sign_in(self._from(INTERNET), code="000000")
        expect(answered.status_code).to_equal(401)
        expect(answered.get_json()["code"]).to_equal("wrong_password")
        expect(auth.wrong_codes()).to_equal(auth.WRONG_CODES_BEFORE_CLOSING)
        with auth._attempts_lock:
            auth._attempts.clear()
            auth._internet_attempts.clear()
        closed = self._sign_in(self._from("198.51.100.9"), code="000000")
        expect(closed.status_code).to_equal(403)
        expect(closed.get_json()["code"]).to_equal("code_locked")

    def test_the_closing_is_noted_though_the_code_that_closed_it_was_not_read(
        self,
    ) -> None:
        # As after a start, one short of the limit on the disk.
        _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING - 1):
            auth._count_wrong_codes()
        auth.forget_code_seen()
        auth._wrong_codes_seen_of = None
        self._read_fails_after("wrong_code")
        with self.assertLogs("mariner.server.auth", level="WARNING"):
            answered = self._sign_in(self._from(INTERNET), code="000000")
        expect(answered.status_code).to_equal(401)

        def closings() -> int:
            return [one["what"] for one in journal.entries()].count("code_locked")

        for _ in range(2):
            with auth._attempts_lock:
                auth._attempts.clear()
                auth._internet_attempts.clear()
            closed = self._sign_in(self._from("198.51.100.9"), code="000000")
            expect(closed.get_json()["code"]).to_equal("code_locked")
            # Noted once, at the first that is turned away for it.
            expect(closings()).to_equal(1)

    def test_a_closing_noted_at_once_is_not_noted_again(self) -> None:
        # The count is remembered: the one that closes it is known to.
        _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING - 1):
            auth._count_wrong_codes()
        self._read_fails_after("wrong_code")
        with self.assertLogs("mariner.server.auth", level="WARNING"):
            self._sign_in(self._from(INTERNET), code="000000")

        def closings() -> int:
            return [one["what"] for one in journal.entries()].count("code_locked")

        expect(closings()).to_equal(1)
        for _ in range(2):
            with auth._attempts_lock:
                auth._attempts.clear()
                auth._internet_attempts.clear()
            closed = self._sign_in(self._from("198.51.100.9"), code="000000")
            expect(closed.get_json()["code"]).to_equal("code_locked")
            expect(closings()).to_equal(1)

    def test_one_counted_with_nothing_remembered_yet_is_not_lost(self) -> None:
        # As after a start: the count is on the disk alone.
        _set_up()
        auth._count_wrong_codes()
        auth._count_wrong_codes()
        auth.forget_code_seen()
        auth._wrong_codes_seen_of = None
        with patch("os.open", side_effect=failing_once(os.open, totp.KEPT_AS)):
            with self.assertLogs("mariner.server.auth", level="WARNING"):
                auth._count_wrong_codes()
        expect(auth.wrong_codes()).to_equal(3)
        # The next one that can be read keeps them all.
        expect(auth._count_wrong_codes()).to_equal(4)
        auth.forget_code_seen()
        auth._wrong_codes_seen_of = None
        expect(auth.wrong_codes()).to_equal(4)

    def test_the_owner_coming_back_clears_what_was_counted_meanwhile(self) -> None:
        _set_up()
        auth._count_wrong_codes()
        auth.forget_code_seen()
        auth._wrong_codes_seen_of = None
        with patch("os.open", side_effect=failing_once(os.open, totp.KEPT_AS)):
            with self.assertLogs("mariner.server.auth", level="WARNING"):
                auth._count_wrong_codes()
        auth._count_wrong_codes(to=0)
        expect(auth.wrong_codes()).to_equal(0)


class ChangeFromTheInternetUnreadableTest(_FromPlaces):
    """The record of the code cannot be read while the password is
    changed from the Internet, with wrong codes counted."""

    NEW = "another one, longer!"

    def _outside(self) -> Any:
        secret = _set_up()
        outside = self._from(INTERNET)
        self._sign_in(outside, code=_code(secret, 30))
        for _ in range(3):
            with auth._attempts_lock:
                auth._attempts.clear()
                auth._internet_attempts.clear()
            self._sign_in(self._from("198.51.100.9"), code="000000")
        expect(auth.wrong_codes()).to_equal(3)
        return outside

    def _unreadable_from(self, noted: str, calls: Any) -> Any:
        """From the moment *noted* has been written in the journal, or
        the call of *calls* has returned, the record of the code cannot
        be read; until the returned function is called."""
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        real_open: Callable[..., int] = os.open
        down: List[bool] = [False]

        def fake(path: Any, *args: Any, **kwargs: Any) -> Any:
            if down[0] and os.path.basename(str(path)) == totp.KEPT_AS:
                raise OSError(errno.EIO, os.strerror(errno.EIO))
            return real_open(path, *args, **kwargs)

        stack.enter_context(patch("os.open", side_effect=fake))
        real: Callable[..., object] = getattr(*calls)

        def wrapped(*args: Any, **named: Any) -> Any:
            answer = real(*args, **named)
            if not noted or args[:1] == (noted,):
                down[0] = True
            return answer

        stack.enter_context(patch.object(calls[0], calls[1], side_effect=wrapped))
        return lambda: down.__setitem__(0, False)

    def test_nothing_is_written_when_the_code_record_cannot_be_read_before(
        self,
    ) -> None:
        outside = self._outside()
        self._unreadable_from("", (auth, "note_success"))
        with self.assertLogs("mariner.server.auth", level="WARNING"):
            answered = outside.post(
                "/api/auth/password",
                json={"current": PASSWORD, "new": self.NEW},
            )
        expect(answered.status_code).to_equal(503)
        expect(answered.get_json()["code"]).to_equal("state_unavailable")
        expect(auth.check_password(PASSWORD)).to_equal(True)
        expect(auth.check_password(self.NEW)).to_equal(False)

    def test_it_is_kept_and_counted_when_the_record_cannot_be_read_after(
        self,
    ) -> None:
        outside = self._outside()
        readable = self._unreadable_from("password_changed", (journal, "note"))
        with self.assertLogs("mariner.server.auth", level="WARNING"):
            answered = outside.post(
                "/api/auth/password",
                json={"current": PASSWORD, "new": self.NEW},
            )
        readable()
        expect(answered.status_code).to_equal(200)
        expect(auth.check_password(self.NEW)).to_equal(True)
        expect(self.state_of(outside)["signed_in"]).to_equal(True)
        expect(auth.wrong_codes()).to_equal(3)

    def test_whichever_read_of_the_code_record_fails_the_session_keeps_its_mark(
        self,
    ) -> None:
        held_on = 0
        for k in range(1, 60):
            auth.forget_attempts()
            auth.forget_signed_out()
            auth.forget_code_seen()
            auth.remove_code()
            auth.set_password(PASSWORD)
            outside = self._outside()
            fault = FailingAtRead(k, names=[totp.KEPT_AS])
            with patch("os.open", side_effect=fault.around(os.open)):
                with patch("os.lstat", side_effect=fault.around(os.lstat)):
                    answered = outside.post(
                        "/api/auth/password",
                        json={"current": PASSWORD, "new": self.NEW},
                    )
            if not fault.fired:
                break
            with self.subTest(read=k):
                if answered.status_code in (401, 503):
                    expect(auth.check_password(PASSWORD)).to_equal(True)
                    expect(auth.check_password(self.NEW)).to_equal(False)
                else:
                    held_on += 1
                    expect(answered.status_code).to_equal(200)
                    expect(auth.check_password(self.NEW)).to_equal(True)
                    expect(self.state_of(outside)["signed_in"]).to_equal(True)
        expect(held_on > 0).to_equal(True)


class ReadFailsAtEachStepTest(_FromPlaces):
    """Whichever read of the password or of the code fails, a route says
    "unavailable" (or what it says anyway), and never that something was
    not kept or an error page."""

    FILES: Tuple[str, str] = (passwords.KEPT_AS, totp.KEPT_AS)

    def _at_each_read(self, prepare: Any, call: Any) -> None:
        fired = 0
        for k in range(1, 40):
            prepare()
            fault = FailingAtRead(k, self.FILES)
            with patch("os.open", side_effect=fault.around(os.open)):
                with patch("os.lstat", side_effect=fault.around(os.lstat)):
                    answered = call()
            if not fault.fired:
                break
            fired += 1
            body = answered.get_json() or {}
            with self.subTest(read=k):
                expect(
                    body.get("code") in ("internal_error", "state_not_written")
                ).to_equal(False)
                expect(answered.status_code == 500).to_equal(False)
        expect(fired > 0).to_equal(True)

    def test_setting_the_password_up(self) -> None:
        client = self._from(LOCAL)
        self._at_each_read(
            auth.clear_password,
            lambda: client.post("/api/auth/setup", json={"password": PASSWORD}),
        )

    def test_starting_the_code(self) -> None:
        client = self._from(LOCAL)
        self._sign_in(client)
        self._at_each_read(
            lambda: None, lambda: client.post("/api/auth/code/start", json={})
        )

    def test_confirming_the_code(self) -> None:
        client = self._from(LOCAL)
        self._sign_in(client)
        secrets: List[str] = []

        def prepare() -> None:
            secrets[:] = [auth.start_code()]

        self._at_each_read(
            prepare,
            lambda: client.post(
                "/api/auth/code/confirm", json={"code": _code(secrets[0])}
            ),
        )

    def test_removing_the_code(self) -> None:
        client = self._from(LOCAL)
        self._sign_in(client)
        self._at_each_read(
            _set_up,
            lambda: client.post("/api/auth/code/remove", json={"current": PASSWORD}),
        )


class OnlyFromInternetUnknownTest(_FromPlaces):
    """Whether only access keys sign in from the Internet cannot be told
    just now: said as it is, and nothing is used up or let in."""

    def _kept(self) -> bytes:
        return (self.root / "s" / totp.KEPT_AS).read_bytes()

    def _fails_once(self) -> Any:
        return patch("os.lstat", side_effect=failing_once(os.lstat, passkeys.ONLY_AS))

    def _fails_after(self, owner: Any, name: str) -> None:
        """The first look at the setting fails once *owner.name* was called."""
        stack: contextlib.ExitStack[Any] = contextlib.ExitStack()
        self.addCleanup(stack.close)
        real: Callable[..., object] = getattr(owner, name)

        def wrapped(*args: Any, **named: Any) -> Any:
            answer = real(*args, **named)
            stack.enter_context(self._fails_once())
            return answer

        stack.enter_context(patch.object(owner, name, side_effect=wrapped))

    def test_with_it_off_the_first_look_failing_is_not_a_refusal_of_the_kind(
        self,
    ) -> None:
        secret = _set_up()
        before = self._kept()
        code = _code(secret, 30)
        client = self._from(INTERNET)
        with self._fails_once():
            answered = self._sign_in(client, code=code)
        expect(answered.status_code).to_equal(503)
        expect(answered.get_json()["code"]).to_equal("state_unavailable")
        expect(self._kept()).to_equal(before)
        # The same code, the next time: it was not used.
        expect(self._sign_in(client, code=code).status_code).to_equal(200)

    def test_with_it_off_a_failing_look_before_the_code_serves_does_not_use_it(
        self,
    ) -> None:
        secret = _set_up()
        before = self._kept()
        code = _code(secret, 30)
        client = self._from(INTERNET)
        self._fails_after(auth, "code_step")
        answered = self._sign_in(client, code=code)
        expect(answered.status_code).to_equal(503)
        expect(answered.get_json()["code"]).to_equal("state_unavailable")
        expect(self._kept()).to_equal(before)
        expect(self.state_of(client)["signed_in"]).to_equal(False)

    def test_with_it_off_a_failing_look_at_the_end_signs_nobody_in(self) -> None:
        secret = _set_up()
        client = self._from(INTERNET)
        self._fails_after(auth, "_use_the_key_that_is_kept")
        answered = self._sign_in(client, code=_code(secret, 30))
        expect(answered.status_code).to_equal(503)
        expect(self.state_of(client)["signed_in"]).to_equal(False)

    def test_with_it_on_a_failing_look_still_signs_nobody_in(self) -> None:
        secret = _set_up()
        state.write(passkeys.ONLY_AS, b"on\n")
        client = self._from(INTERNET)
        with self._fails_once():
            answered = self._sign_in(client, code=_code(secret, 30))
        expect(answered.status_code in (403, 503)).to_equal(True)
        expect(self.state_of(client)["signed_in"]).to_equal(False)

    def test_the_state_is_unavailable_from_the_internet(self) -> None:
        _set_up()
        client = self._from(INTERNET)
        self._fails_after(auth, "out_of_reach")
        answered = client.get("/api/auth/state")
        expect(answered.status_code).to_equal(200)
        expect(answered.get_json()).to_equal(
            {"password_set": True, "signed_in": False, "unavailable": True}
        )


class SignOutFromTheInternetReadFailsTest(_FromPlaces):
    """Signing out from the Internet, whichever read fails: never answered
    done while a copy of the cookie and of the page key still sign in."""

    def _signed_in_from_the_internet(self, _round: int = 0) -> Any:
        client = self._from(INTERNET)
        secret = _set_up()
        answer = self._sign_in(client, code=_code(secret, 30))
        expect(answer.status_code).to_equal(200)
        return client

    def _copy_of(self, client: Any) -> Any:
        copy = self._from(INTERNET)
        with client.session_transaction() as held:
            kept = dict(held)
        with copy.session_transaction() as held:
            held.update(kept)
        copy.environ_base["HTTP_X_MEEPEARL_KEY"] = client.environ_base[
            "HTTP_X_MEEPEARL_KEY"
        ]
        return copy

    def _sweep(self, prepare: Any) -> None:
        fired = 0
        for k in range(1, 60):
            auth.forget_attempts()
            auth.forget_signed_out()
            client = prepare(k)
            copy = self._copy_of(client)
            fault = FailingAtRead(k, under=state.directory())
            with patch("os.open", side_effect=fault.around(os.open)):
                with patch("os.lstat", side_effect=fault.around(os.lstat)):
                    answered = client.post("/api/auth/logout", json={})
            if not fault.fired:
                break
            fired += 1
            still_in = self.state_of(copy)["signed_in"]
            with self.subTest(read=k):
                expect(answered.status_code == 200 and still_in).to_equal(False)
        expect(fired > 0).to_equal(True)

    def test_a_session_of_the_code(self) -> None:
        self._sweep(self._signed_in_from_the_internet)

    def test_with_only_the_marker_of_access_keys_failing(self) -> None:
        client = self._signed_in_from_the_internet()
        copy = self._copy_of(client)
        fault = FailingAtRead(1, names=[passkeys.ONLY_AS])
        with patch("os.lstat", side_effect=fault.around(os.lstat)):
            answered = client.post("/api/auth/logout", json={})
        # The marker is not looked at to sign out: done, and noted.
        expect(answered.status_code).to_equal(200)
        expect(self.state_of(copy)["signed_in"]).to_equal(False)


class ChangeWithAStaleCodeMarkTest(_FromPlaces):
    """A session that came in with a code that was replaced since keeps no
    mark of it through a change of password."""

    def test_it_holds_no_mark_afterwards(self) -> None:
        client = self._from(INTERNET)
        self._sign_in(client, code=_code(_set_up(), 30))
        with client.session_transaction() as held:
            expect(auth._WITH_CODE_AS in held).to_equal(True)
        # The code is replaced; the session, at home, is still signed in.
        _set_up()
        client.environ_base["REMOTE_ADDR"] = LOCAL
        answered = client.post(
            "/api/auth/password",
            json={"current": PASSWORD, "new": "another one, longer!"},
        )
        expect(answered.status_code).to_equal(200)
        with client.session_transaction() as held:
            expect(auth._WITH_CODE_AS in held).to_equal(False)
