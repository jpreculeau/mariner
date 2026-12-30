"""Signing in with an access key: what a session of one is let do, the two
routes, and what is written down."""

import hashlib
import json
import os
from typing import Any, Callable, Dict, List, Optional
from unittest.mock import patch

from flask import session
from pyexpect import expect
from pyre_extensions import none_throws

from mariner import totp, webauthn
from mariner.server import auth, journal, passkeys, state
from mariner.tests.faults import FailingAtRead, failing_once
from mariner.tests.authenticator import (
    ORIGIN,
    PRESENT,
    RP_ID,
    VERIFIED,
    Authenticator,
    b64,
)
from mariner.tests.test_auth import PASSWORD
from mariner.tests.test_passkeys import _mark_kept
from mariner.tests.test_auth_code import _code, _set_up
from mariner.tests.test_auth_passkeys import INTERNET, LOCAL, _Setup

NEW_PASSWORD = "another one, longer!"


def _only_keys_from_the_internet(on: bool) -> None:
    """Choose whether from the Internet only an access key signs in: turned
    on, the sessions of the code are ended before and after the setting."""
    if on:
        auth.end_code_sessions()
    passkeys.set_only(on)
    if on:
        auth.end_code_sessions()


def _keep(identifier: str = "one") -> str:
    """Keep a key that is not real, and give its mark."""
    passkeys.add(
        {"id": identifier, "key": "x", "alg": -7, "count": 0}, "Phone", "user-handle"
    )
    return _mark_kept(identifier)


class LetInTest(_Setup):
    def _with_the_key(self, client: Any, mark: Any) -> Any:
        """A session as ``_sign_in`` leaves it for a key, written by hand."""
        with self._held(client) as held:
            held["with_key"] = mark
        return client

    def _key_session(self, mark: str, address: str = LOCAL) -> Any:
        client = self._signed_in(LOCAL)
        self._with_the_key(client, mark)
        client.environ_base["REMOTE_ADDR"] = address
        return client

    def _opens(self, client: Any) -> int:
        return int(client.get("/api/settings", headers=self._at(client)).status_code)

    def test_signing_in_with_a_key_marks_the_session_with_it(self) -> None:
        with self.application.test_request_context():
            auth._sign_in("generation", with_key="a mark")
            expect(session["with_key"]).to_equal("a mark")

    def test_signing_in_without_a_key_marks_nothing(self) -> None:
        with self.application.test_request_context():
            auth._sign_in("generation")
            expect("with_key" in session).to_equal(False)

    def test_a_session_of_the_password_made_at_home_is_not_let_in_from_the_internet(
        self,
    ) -> None:
        for with_a_code in (False, True):
            with self.subTest(code=with_a_code):
                if with_a_code:
                    _set_up()
                client = self._signed_in(LOCAL)
                expect(self._opens(client)).to_equal(200)
                client.environ_base["REMOTE_ADDR"] = INTERNET
                expect(self._opens(client)).to_equal(401)

    def test_a_session_of_the_code_is_let_in_from_the_internet(self) -> None:
        client = self._signed_in(INTERNET)
        expect(self._opens(client)).to_equal(200)

    def test_a_session_of_a_key_is_let_in_from_the_internet_with_no_code(self) -> None:
        mark = _keep()
        client = self._key_session(mark, INTERNET)
        expect(auth.code_is_set()).to_equal(False)
        expect(self._opens(client)).to_equal(200)

    def test_one_made_at_home_is_let_in_from_the_internet_all_the_same(self) -> None:
        mark = _keep()
        client = self._key_session(mark)
        expect(self._opens(client)).to_equal(200)
        client.environ_base["REMOTE_ADDR"] = INTERNET
        expect(self._opens(client)).to_equal(200)

    def test_a_key_removed_ends_its_sessions_from_the_internet_only(self) -> None:
        mark = _keep()
        _keep("two")
        client = self._key_session(mark, INTERNET)
        expect(self._opens(client)).to_equal(200)
        passkeys.remove("one")
        expect(self._opens(client)).to_equal(401)
        client.environ_base["REMOTE_ADDR"] = LOCAL
        expect(self._opens(client)).to_equal(200)

    def test_a_key_removed_and_added_again_does_not_let_its_sessions_in(self) -> None:
        mark = _keep()
        _keep("two")
        client = self._key_session(mark, INTERNET)
        expect(self._opens(client)).to_equal(200)
        passkeys.remove("one")
        _keep()
        expect(self._opens(client)).to_equal(401)
        client.environ_base["REMOTE_ADDR"] = LOCAL
        expect(self._opens(client)).to_equal(200)

    def test_a_key_removed_leaves_the_sessions_of_the_other_keys(self) -> None:
        _keep()
        other = _keep("two")
        client = self._key_session(other, INTERNET)
        passkeys.remove("one")
        expect(self._opens(client)).to_equal(200)

    def test_the_code_removed_does_not_end_a_session_of_a_key(self) -> None:
        _set_up()
        mark = _keep()
        client = self._key_session(mark, INTERNET)
        auth.remove_code()
        expect(self._opens(client)).to_equal(200)

    def test_a_session_of_a_key_opens_nothing_with_a_password_that_changed(
        self,
    ) -> None:
        mark = _keep()
        client = self._key_session(mark, INTERNET)
        auth.set_password(NEW_PASSWORD)
        expect(self._opens(client)).to_equal(401)

    def test_a_mark_written_by_hand_lets_nothing_in(self) -> None:
        _keep()
        for odd in (
            passkeys.mark_of("nobody"),
            "",
            "0" * 16,
            5,
            None,
            ["a"],
            {"mark": 1},
        ):
            with self.subTest(odd=odd):
                client = self._key_session(odd)  # type: ignore[arg-type]
                client.environ_base["REMOTE_ADDR"] = INTERNET
                expect(self._opens(client)).to_equal(401)

    def test_a_mark_written_by_hand_when_no_key_is_kept_lets_nothing_in(self) -> None:
        client = self._key_session(passkeys.mark_of("one"), INTERNET)
        expect(self._opens(client)).to_equal(401)

    def test_a_session_of_a_key_without_the_page_key_is_not_let_in(self) -> None:
        mark = _keep()
        client = self._key_session(mark, INTERNET)
        client.environ_base.pop("HTTP_X_MEEPEARL_KEY")
        expect(self._opens(client)).to_equal(401)

    def test_nor_with_the_page_key_of_another_session(self) -> None:
        mark = _keep()
        client = self._key_session(mark, INTERNET)
        other = self._signed_in(LOCAL)
        client.environ_base["HTTP_X_MEEPEARL_KEY"] = other.environ_base[
            "HTTP_X_MEEPEARL_KEY"
        ]
        expect(self._opens(client)).to_equal(401)

    def _preview(self, client: Any) -> int:
        return int(
            client.get(
                "/api/file_preview?filename=nowhere.ctb", headers=self._at(client)
            ).status_code
        )

    def test_a_picture_is_shown_without_the_key_to_a_session_of_a_key(self) -> None:
        # Asked for by the browser itself, which sends no page key.
        mark = _keep()
        client = self._key_session(mark, INTERNET)
        client.environ_base.pop("HTTP_X_MEEPEARL_KEY")
        expect(self._preview(client) == 401).to_equal(False)

    def test_not_to_a_session_of_the_password_from_the_internet(self) -> None:
        client = self._signed_in(LOCAL)
        client.environ_base.pop("HTTP_X_MEEPEARL_KEY")
        expect(self._preview(client) == 401).to_equal(False)
        client.environ_base["REMOTE_ADDR"] = INTERNET
        expect(self._preview(client)).to_equal(401)

    def test_nor_to_one_of_a_key_that_is_gone_or_never_was(self) -> None:
        mark = _keep()
        _keep("two")
        client = self._key_session(mark, INTERNET)
        client.environ_base.pop("HTTP_X_MEEPEARL_KEY")
        expect(self._preview(client) == 401).to_equal(False)
        passkeys.remove("one")
        expect(self._preview(client)).to_equal(401)
        self._with_the_key(client, passkeys.mark_of("nobody"))
        expect(self._preview(client)).to_equal(401)

    def _change(self, client: Any) -> Any:
        changed = client.post(
            "/api/auth/password",
            json={"current": PASSWORD, "new": NEW_PASSWORD},
            headers=self._at(client),
        )
        expect(changed.status_code).to_equal(200)
        client.environ_base["HTTP_X_MEEPEARL_KEY"] = changed.get_json()["page_key"]
        return changed

    def test_changing_the_password_from_the_internet_keeps_a_session_of_a_key(
        self,
    ) -> None:
        mark = _keep()
        client = self._key_session(mark, INTERNET)
        self._change(client)
        expect(self._opens(client)).to_equal(200)
        with self._held(client) as held:
            expect(held["with_key"]).to_equal(mark)

    def test_changing_it_at_home_keeps_the_mark_too(self) -> None:
        mark = _keep()
        client = self._key_session(mark)
        self._change(client)
        client.environ_base["REMOTE_ADDR"] = INTERNET
        expect(self._opens(client)).to_equal(200)

    def test_changing_the_password_ends_the_other_sessions_of_keys(self) -> None:
        mark = _keep()
        client = self._key_session(mark, INTERNET)
        other = self._key_session(mark, INTERNET)
        self._change(client)
        expect(self._opens(other)).to_equal(401)
        other.environ_base["REMOTE_ADDR"] = LOCAL
        expect(self._opens(other)).to_equal(401)

    def test_changing_the_password_does_not_make_a_key_of_a_session_of_the_password(
        self,
    ) -> None:
        _keep()
        client = self._signed_in(LOCAL)
        self._change(client)
        with self._held(client) as held:
            expect("with_key" in held).to_equal(False)
        client.environ_base["REMOTE_ADDR"] = INTERNET
        expect(self._opens(client)).to_equal(401)

    def test_changing_it_does_not_carry_the_mark_of_a_key_removed_since(self) -> None:
        mark = _keep()
        _keep("two")
        client = self._key_session(mark)
        passkeys.remove("one")
        self._change(client)
        with self._held(client) as held:
            expect("with_key" in held).to_equal(False)

    def test_changing_it_keeps_the_code_of_a_session_of_the_code(self) -> None:
        client = self._signed_in(INTERNET)
        self._change(client)
        expect(self._opens(client)).to_equal(200)

    def test_with_only_keys_from_the_internet_a_session_of_the_code_is_not_let_in(
        self,
    ) -> None:
        mark = _keep()
        # Signed in before it is on: from the Internet, the password is
        # no longer taken once it is.
        coded = self._signed_in(INTERNET)
        _only_keys_from_the_internet(True)
        expect(self._opens(coded)).to_equal(401)
        # At home it holds.
        coded.environ_base["REMOTE_ADDR"] = LOCAL
        expect(self._opens(coded)).to_equal(200)
        # A session of a key is.
        expect(self._opens(self._key_session(mark, INTERNET))).to_equal(200)

    def test_with_it_turned_off_again_a_session_of_the_code_is_still_not_let_in(
        self,
    ) -> None:
        _keep()
        coded = self._signed_in(INTERNET)
        _only_keys_from_the_internet(True)
        passkeys.set_only(False)
        expect(self._opens(coded)).to_equal(401)

    def test_with_only_keys_from_the_internet_a_code_does_not_open_a_picture(
        self,
    ) -> None:
        _keep()
        coded = self._signed_in(INTERNET)
        coded.environ_base.pop("HTTP_X_MEEPEARL_KEY")
        expect(self._preview(coded) == 401).to_equal(False)
        _only_keys_from_the_internet(True)
        expect(self._preview(coded)).to_equal(401)

    def _coded_at_home_too(self) -> Any:
        """A session of the code, with a key kept so as to turn it on."""
        _keep()
        return self._signed_in(INTERNET)

    def test_turning_it_on_ends_a_session_of_the_code_for_good(self) -> None:
        coded = self._coded_at_home_too()
        _only_keys_from_the_internet(True)
        expect(self._opens(coded)).to_equal(401)
        passkeys.set_only(False)
        expect(self._opens(coded)).to_equal(401)
        # At home it is a session of home, as when a code is done away with.
        coded.environ_base["REMOTE_ADDR"] = LOCAL
        expect(self._opens(coded)).to_equal(200)

    def test_it_stays_ended_after_a_restart(self) -> None:
        coded = self._coded_at_home_too()
        _only_keys_from_the_internet(True)
        passkeys.set_only(False)
        state.forget()
        auth.forget_code_seen()
        auth.forget_signed_out()
        expect(self._opens(coded)).to_equal(401)

    def test_removing_the_setting_file_brings_none_back(self) -> None:
        coded = self._coded_at_home_too()
        _only_keys_from_the_internet(True)
        state.remove(passkeys.ONLY_AS)
        expect(passkeys.only_from_internet()).to_equal(False)
        expect(self._opens(coded)).to_equal(401)

    def test_after_it_is_off_the_code_signs_in_again(self) -> None:
        _keep()
        old = self._signed_in(INTERNET)
        expect(self._opens(old)).to_equal(200)
        record = json.loads(none_throws(state.read(totp.KEPT_AS)))
        secret = record["secret"]
        _only_keys_from_the_internet(True)
        passkeys.set_only(False)
        # The code that served is not taken twice: let it be another one.
        record = json.loads(none_throws(state.read(totp.KEPT_AS)))
        record["last"] -= 1
        state.write(totp.KEPT_AS, json.dumps(record).encode("ascii"))
        auth.forget_code_seen()
        client = self._from(INTERNET)
        response = client.post(
            "/api/auth/login",
            json={"password": PASSWORD, "code": _code(secret, 30)},
            headers=self._at(client),
        )
        expect(response.status_code).to_equal(200)
        client.environ_base["HTTP_X_MEEPEARL_KEY"] = response.get_json()["page_key"]
        expect(self._opens(client)).to_equal(200)
        expect(self._opens(old)).to_equal(401)

    def test_sessions_of_a_key_and_of_home_are_untouched_by_on_and_off(self) -> None:
        mark = _keep()
        keyed = self._key_session(mark, INTERNET)
        home = self._signed_in(LOCAL)
        _only_keys_from_the_internet(True)
        expect(self._opens(keyed)).to_equal(200)
        expect(self._opens(home)).to_equal(200)
        passkeys.set_only(False)
        expect(self._opens(keyed)).to_equal(200)
        expect(self._opens(home)).to_equal(200)

    def test_a_session_signed_in_before_the_upgrade_is_not_answered_from_the_internet(
        self,
    ) -> None:
        coded = self._signed_in(INTERNET)
        expect(self._opens(coded)).to_equal(200)
        with self._held(coded) as held:
            held["code"] = auth.code_identity()
        expect(self._opens(coded)).to_equal(401)

    def test_an_unreadable_count_ends_every_session_of_the_code(self) -> None:
        coded = self._signed_in(INTERNET)
        expect(self._opens(coded)).to_equal(200)
        record = json.loads(none_throws(state.read(totp.KEPT_AS)))
        record["ended"] = "x"
        state.write(totp.KEPT_AS, json.dumps(record).encode("ascii"))
        expect(self._opens(coded)).to_equal(401)

    def test_an_unreadable_count_does_not_bring_back_a_session_stamped_with_one(
        self,
    ) -> None:
        _keep()
        self._signed_in(INTERNET)
        _only_keys_from_the_internet(True)
        passkeys.set_only(False)
        # The code signs in again, and the session carries a count above 0.
        record = json.loads(none_throws(state.read(totp.KEPT_AS)))
        secret = record["secret"]
        record["last"] -= 1
        state.write(totp.KEPT_AS, json.dumps(record).encode("ascii"))
        auth.forget_code_seen()
        stamped = self._from(INTERNET)
        response = stamped.post(
            "/api/auth/login",
            json={"password": PASSWORD, "code": _code(secret, 30)},
            headers=self._at(stamped),
        )
        expect(response.status_code).to_equal(200)
        stamped.environ_base["HTTP_X_MEEPEARL_KEY"] = response.get_json()["page_key"]
        expect(self._opens(stamped)).to_equal(200)
        record = json.loads(none_throws(state.read(totp.KEPT_AS)))
        expect(record["ended"] >= 1).to_equal(True)
        record["ended"] = "x"
        state.write(totp.KEPT_AS, json.dumps(record).encode("ascii"))
        _only_keys_from_the_internet(True)
        passkeys.set_only(False)
        expect(self._opens(stamped)).to_equal(401)


OTHER_HOME = "192.168.1.30"
BASE = "/api/auth/passkeys"


class _Keyed(_Setup):
    """A Meepearl with one access key kept, and the device that holds it."""

    def setUp(self) -> None:
        super().setUp()
        self.device = Authenticator()
        owner = self._signed_in()
        expect(self._register(owner, self.device).status_code).to_equal(200)
        # What the owner did to set it up is not what is looked at here.
        auth.forget_attempts()
        state.remove(journal.KEPT_AS)
        journal.forget()

    def _ask(self, client: Any) -> str:
        response = self._post(client, "/signin/start", {})
        expect(response.status_code).to_equal(200)
        return str(response.get_json()["challenge"])

    def _answer(
        self,
        challenge: str,
        device: Optional[Authenticator] = None,
        **given: Any,
    ) -> Dict[str, Any]:
        """What the page sends for *challenge*: *given* is how the device
        is made to sign it (origin, flags, kind) and what else is sent."""
        device = device or self.device
        how = {
            name: given.pop(name)
            for name in ("origin", "flags", "kind")
            if name in given
        }
        sent = device.get(challenge, **how)
        body: Dict[str, Any] = {
            "challenge": challenge,
            "id": b64(device.identifier),
            "client": b64(sent["client"]),
            "data": b64(sent["data"]),
            "signature": b64(sent["signature"]),
        }
        body.update(given)
        return body

    def _finish_with(self, client: Any, body: Any) -> Any:
        return self._post(client, "/signin/finish", body)

    def _sign_in_with_a_key(
        self, client: Any, device: Optional[Authenticator] = None, **given: Any
    ) -> Any:
        challenge = self._ask(client)
        return self._finish_with(client, self._answer(challenge, device, **given))

    def _refused(self, response: Any, code: str, status: int) -> Dict[str, Any]:
        expect(response.status_code).to_equal(status)
        body: Dict[str, Any] = response.get_json()
        expect(body["code"]).to_equal(code)
        return body

    def _opens(self, client: Any) -> int:
        return int(client.get("/api/settings", headers=self._at(client)).status_code)

    def _whats(self) -> List[str]:
        return [one["what"] for one in journal.entries()]

    def _as_time_passes(self) -> None:
        with auth._attempts_lock:
            auth._attempts.clear()


class StartTest(_Keyed):
    def test_the_options_are_those_of_a_key_found_by_the_device(self) -> None:
        response = self._post(self._from(LOCAL), "/signin/start", {})
        expect(response.status_code).to_equal(200)
        body = response.get_json()
        expect(sorted(body)).to_equal(
            [
                "allowCredentials",
                "challenge",
                "rpId",
                "timeout",
                "userVerification",
            ]
        )
        expect(body["rpId"]).to_equal(RP_ID)
        expect(body["timeout"]).to_equal(120000)
        expect(body["userVerification"]).to_equal("required")
        # Discoverable: the keys kept are not listed to whoever asks.
        expect(body["allowCredentials"]).to_equal([])
        expect(len(body["challenge"]) >= 22).to_equal(True)

    def test_they_are_the_same_with_and_without_keys(self) -> None:
        with_keys = self._post(self._from(INTERNET), "/signin/start", {}).get_json()
        passkeys.remove(passkeys.listed()[0]["id"])
        without = self._post(self._from(INTERNET), "/signin/start", {}).get_json()
        expect(sorted(with_keys)).to_equal(sorted(without))
        for name in with_keys:
            if name != "challenge":
                expect(with_keys[name]).to_equal(without[name])
        expect(len(with_keys["challenge"])).to_equal(len(without["challenge"]))

    def test_each_start_is_another_challenge(self) -> None:
        client = self._from(LOCAL)
        asked = {self._ask(client) for _ in range(3)}
        expect(len(asked)).to_equal(3)

    def test_the_challenge_is_one_that_serves_to_sign_in(self) -> None:
        challenge = self._ask(self._from(LOCAL))
        expect(passkeys.take_sign_in(challenge)).to_equal(True)

    def test_nothing_of_it_is_put_in_the_session(self) -> None:
        client = self._from(LOCAL)
        self._ask(client)
        with self._held(client) as held:
            expect(dict(held)).to_equal({})

    def test_the_place_and_where_from_are_kept_with_it(self) -> None:
        for address, internet in ((LOCAL, False), (INTERNET, True)):
            challenge = self._ask(self._from(address))
            place, apart, _ = passkeys._signing_in[challenge]
            expect(place).to_equal(address)
            expect(apart).to_equal(internet)

    def test_an_address_that_is_none_is_one_place_with_the_others(self) -> None:
        challenge = self._ask(self._from("not an address"))
        expect(passkeys._signing_in[challenge][0]).to_equal("others")

    def test_the_body_is_not_looked_at(self) -> None:
        client = self._from(LOCAL)
        for body in (None, [], "text", 5, {"challenge": 5}, {"id": ["x"]}):
            expect(self._post(client, "/signin/start", body).status_code).to_equal(200)

    def test_nobody_need_be_signed_in(self) -> None:
        owner = self._signed_in()
        expect(self._post(self._from(INTERNET), "/signin/start").status_code).to_equal(
            200
        )
        expect(self._post(owner, "/signin/start").status_code).to_equal(200)

    def test_a_token_is_asked_for_as_for_the_other_posts(self) -> None:
        client = self._from(LOCAL)
        with patch.dict(self.application.config, {"WTF_CSRF_ENABLED": True}):
            response = self._post(client, "/signin/start", {})
        expect(response.status_code).to_equal(400)
        expect(passkeys._signing_in).to_equal({})

    def test_what_is_kept_out_of_reach_shuts_it(self) -> None:
        with patch.object(auth, "out_of_reach", return_value=True):
            response = self._post(self._from(LOCAL), "/signin/start", {})
        self._refused(response, "state_unavailable", 503)
        expect(passkeys._signing_in).to_equal({})

    def test_with_no_password_nobody_signs_in_with_a_key(self) -> None:
        auth.clear_password()
        response = self._post(self._from(LOCAL), "/signin/start", {})
        self._refused(response, "password_not_set", 401)
        expect(passkeys._signing_in).to_equal({})

    def test_without_a_public_name_there_is_no_key_to_use(self) -> None:
        client = self._from(LOCAL)
        client.page_host = "localhost"  # type: ignore[attr-defined]
        with patch("mariner.config.get_public_name", return_value=None):
            response = self._post(client, "/signin/start", {})
        said = self._refused(response, "passkeys_unavailable", 409)
        # The configuration is read once, at start.
        expect("restart Meepearl" in said["description"]).to_equal(True)

    def test_opened_at_an_address_it_is_not_here(self) -> None:
        client = self._from(LOCAL)
        client.page_host = "192.168.1.20:5443"  # type: ignore[attr-defined]
        body = self._refused(
            self._post(client, "/signin/start", {}), "passkeys_not_here", 409
        )
        # Said as it is for making one, in words that do as well for using
        # one: where to go, and how.
        expect(RP_ID in body["description"]).to_equal(True)
        expect("HTTPS" in body["description"]).to_equal(True)
        expect("made" in body["description"]).to_equal(False)
        expect(" work " in body["description"]).to_equal(True)
        expect(passkeys._signing_in).to_equal({})

    def test_the_internet_closed_for_the_hour_gets_none_and_nothing_is_counted(
        self,
    ) -> None:
        for _ in range(auth.INTERNET_FAILURES_AN_HOUR):
            auth.claim_internet_attempt()
        asked = len(auth._internet_attempts)
        response = self._post(self._from(INTERNET), "/signin/start", {})
        self._refused(response, "sign_in_closed", 429)
        expect(int(response.headers["Retry-After"]) > 0).to_equal(True)
        expect(len(auth._internet_attempts)).to_equal(asked)
        expect(journal.entries()).to_equal([])
        expect(passkeys._signing_in).to_equal({})

    def test_the_local_network_is_asked_all_the_same(self) -> None:
        for _ in range(auth.INTERNET_FAILURES_AN_HOUR):
            auth.claim_internet_attempt()
        expect(self._post(self._from(LOCAL), "/signin/start", {}).status_code).to_equal(
            200
        )

    def test_an_address_that_must_wait_gets_none_and_nothing_is_counted(self) -> None:
        for _ in range(4):
            auth.claim_attempt(auth.count_of(LOCAL))
        before = dict(auth._attempts)
        response = self._post(self._from(LOCAL), "/signin/start", {})
        self._refused(response, "too_many_attempts", 429)
        expect(int(response.headers["Retry-After"]) > 0).to_equal(True)
        expect(auth._attempts).to_equal(before)
        expect(journal.entries()).to_equal([])

    def test_an_address_that_does_not_wait_is_not_counted_by_asking(self) -> None:
        for _ in range(10):
            self._ask(self._from(LOCAL))
        expect(auth._attempts).to_equal({})
        expect(auth._internet_attempts).to_equal([])

    def test_the_checks_come_in_their_order(self) -> None:
        for _ in range(auth.INTERNET_FAILURES_AN_HOUR):
            auth.claim_internet_attempt()
        for _ in range(4):
            auth.claim_attempt(auth.count_of(INTERNET))
        client = self._from(INTERNET)
        client.page_host = "192.168.1.20"  # type: ignore[attr-defined]
        # Not here, before the hour and the wait.
        self._refused(self._post(client, "/signin/start", {}), "passkeys_not_here", 409)
        client.page_host = RP_ID  # type: ignore[attr-defined]
        # The hour, before the wait.
        self._refused(self._post(client, "/signin/start", {}), "sign_in_closed", 429)
        with auth._attempts_lock:
            auth._internet_attempts.clear()
        self._refused(self._post(client, "/signin/start", {}), "too_many_attempts", 429)
        with patch("mariner.config.get_public_name", return_value=None):
            # No public name, before not being here.
            client.page_host = "192.168.1.20"  # type: ignore[attr-defined]
            self._refused(
                self._post(client, "/signin/start", {}), "passkeys_unavailable", 409
            )
            auth.clear_password()
            # No password, before no public name.
            self._refused(
                self._post(client, "/signin/start", {}), "password_not_set", 401
            )
            with patch.object(auth, "out_of_reach", return_value=True):
                self._refused(
                    self._post(client, "/signin/start", {}), "state_unavailable", 503
                )

    def test_a_flood_from_the_internet_does_not_push_out_one_asked_from_home(
        self,
    ) -> None:
        home = self._ask(self._from(LOCAL))
        for number in range(passkeys.SIGN_IN_AT_MOST + 8):
            self._ask(self._from(f"203.0.113.{number}"))
        expect(passkeys.take_sign_in(home)).to_equal(True)


class FinishTest(_Keyed):
    def _marked(self, client: Any) -> Any:
        with self._held(client) as held:
            return dict(held)

    def test_the_whole_sign_in_at_home(self) -> None:
        client = self._from(LOCAL)
        response = self._sign_in_with_a_key(client)
        expect(response.status_code).to_equal(200)
        body = response.get_json()
        expect(body["success"]).to_equal(True)
        expect(bool(body["csrf_token"])).to_equal(True)
        expect(bool(body["page_key"])).to_equal(True)
        # What was tried since the visit before, as a sign-in tells it.
        for name in (
            "wrong_since_last_visit",
            "wrong_codes_since_last_visit",
            "wrong_since_last_visit_or_more",
        ):
            expect(name in body).to_equal(True)
        expect(self._opens(client)).to_equal(200)

    def test_a_key_sign_in_without_the_password_in_place_is_unavailable(self) -> None:
        client = self._from(LOCAL)
        challenge = self._ask(client)
        body = self._answer(challenge)
        real_generation: Callable[[], Optional[str]] = auth.generation
        real_look: Callable[[], object] = auth._for_signing_in_with_a_key
        cannot_tell: List[bool] = [False]

        def look() -> Any:
            # The checks that come first still see the password in place.
            refused = real_look()
            cannot_tell[0] = True
            return refused

        def generation() -> Any:
            return None if cannot_tell[0] else real_generation()

        with patch.object(auth, "_for_signing_in_with_a_key", look), patch.object(
            auth, "generation", generation
        ):
            response = self._finish_with(client, body)
        self._refused(response, "state_unavailable", 503)
        expect(self._opens(client)).to_equal(401)

    def test_from_the_internet_a_key_is_enough_with_no_password_and_no_code(
        self,
    ) -> None:
        expect(auth.code_is_set()).to_equal(False)
        client = self._from(INTERNET)
        response = self._sign_in_with_a_key(client)
        expect(response.status_code).to_equal(200)
        expect(self._opens(client)).to_equal(200)
        expect(self.state_of_the(client)["signed_in"]).to_equal(True)

    def state_of_the(self, client: Any) -> Any:
        return client.get("/api/auth/state", headers=self._at(client)).get_json()

    def test_the_session_is_marked_with_the_key_and_holds_nothing_of_the_sign_in(
        self,
    ) -> None:
        client = self._from(INTERNET)
        challenge = self._ask(client)
        response = self._finish_with(client, self._answer(challenge))
        mark = _mark_kept(b64(self.device.identifier))
        held = self._marked(client)
        expect(held["with_key"]).to_equal(mark)
        expect(sorted(held)).to_equal(
            sorted(
                name
                for name in (
                    "auth",
                    "id",
                    "key",
                    "with_key",
                    "_permanent",
                    "csrf_token",
                )
                if name in held
            )
        )
        text = json.dumps(held)
        for secret in (challenge, b64(self.device.identifier)):
            expect(secret in text).to_equal(False)
        expect(response.get_json()["page_key"] in text).to_equal(False)

    def test_the_session_of_a_key_signed_in_from_the_internet_is_let_in_there(
        self,
    ) -> None:
        client = self._from(INTERNET)
        self._sign_in_with_a_key(client)
        client.environ_base["REMOTE_ADDR"] = "198.51.100.77"
        expect(self._opens(client)).to_equal(200)

    def test_the_count_and_the_time_it_was_used_are_kept(self) -> None:
        expect(passkeys.listed()[0]["last_used"]).to_equal(None)
        self._sign_in_with_a_key(self._from(LOCAL))
        expect(passkeys.listed()[0]["last_used"] is None).to_equal(False)
        expect(passkeys._read()["keys"][0]["count"]).to_equal(1)  # type: ignore[index]

    def test_the_key_that_is_kept_is_used_for_the_next_start(self) -> None:
        with patch.object(auth, "_use_the_key_that_is_kept") as used:
            self._sign_in_with_a_key(self._from(LOCAL))
        expect(used.call_count).to_equal(1)

    def test_a_key_that_does_not_count_signs_in_again_and_again(self) -> None:
        phone = Authenticator("eddsa", synced=True)
        owner = self._signed_in()
        expect(self._register(owner, phone, name="Synced").status_code).to_equal(200)
        for _ in range(3):
            client = self._from(LOCAL)
            expect(self._sign_in_with_a_key(client, phone).status_code).to_equal(200)

    def test_a_user_handle_that_is_the_one_kept_or_left_out_is_no_trouble(self) -> None:
        handle = b64(webauthn._from_b64(passkeys.user_id()))
        for given in (
            {"userHandle": handle},
            {"userHandle": None},
            {"userHandle": ""},
            {},
        ):
            with self.subTest(given=given):
                client = self._from(LOCAL)
                response = self._sign_in_with_a_key(client, None, **given)
                expect(response.status_code).to_equal(200)

    def test_with_no_password_a_key_signs_nobody_in(self) -> None:
        challenge = self._ask(self._from(LOCAL))
        auth.clear_password()
        client = self._from(LOCAL)
        response = self._finish_with(client, self._answer(challenge))
        self._refused(response, "password_not_set", 401)
        expect(journal.entries()).to_equal([])

    def test_what_is_kept_out_of_reach_shuts_it(self) -> None:
        challenge = self._ask(self._from(LOCAL))
        with patch.object(auth, "out_of_reach", return_value=True):
            response = self._finish_with(self._from(LOCAL), self._answer(challenge))
        self._refused(response, "state_unavailable", 503)
        expect(passkeys.take_sign_in(challenge)).to_equal(True)

    def test_without_a_public_name_it_is_unavailable_before_the_body_is_read(
        self,
    ) -> None:
        client = self._from(LOCAL)
        client.page_host = "localhost"  # type: ignore[attr-defined]
        with patch("mariner.config.get_public_name", return_value=None):
            response = self._finish_with(client, "not even an object")
        said = self._refused(response, "passkeys_unavailable", 409)
        expect("restart Meepearl" in said["description"]).to_equal(True)

    def test_opened_at_an_address_it_is_not_here_before_the_body_is_read(self) -> None:
        client = self._from(LOCAL)
        client.page_host = "localhost"  # type: ignore[attr-defined]
        response = self._finish_with(client, "not even an object")
        self._refused(response, "passkeys_not_here", 409)

    def test_a_token_is_asked_for_as_for_the_other_posts(self) -> None:
        client = self._from(LOCAL)
        challenge = self._ask(client)
        body = self._answer(challenge)
        with patch.dict(self.application.config, {"WTF_CSRF_ENABLED": True}):
            response = self._finish_with(client, body)
        expect(response.status_code).to_equal(400)
        expect(passkeys.take_sign_in(challenge)).to_equal(True)

    def test_the_code_is_not_asked_nor_is_its_being_locked(self) -> None:
        # A key suffices alone: neither a code set up nor too many wrong
        # ones with the right password stop it.
        _set_up()
        for _ in range(auth.WRONG_CODES_BEFORE_CLOSING):
            auth._count_wrong_codes()
        expect(auth.wrong_codes()).to_equal(auth.WRONG_CODES_BEFORE_CLOSING)
        response = self._sign_in_with_a_key(self._from(INTERNET))
        expect(response.status_code).to_equal(200)

    def test_a_success_from_the_internet_leaves_the_wrong_codes_counted(self) -> None:
        _set_up()
        for _ in range(4):
            auth._count_wrong_codes()
        self._sign_in_with_a_key(self._from(INTERNET))
        expect(auth.wrong_codes()).to_equal(4)

    def test_a_success_from_home_clears_them(self) -> None:
        _set_up()
        for _ in range(4):
            auth._count_wrong_codes()
        self._sign_in_with_a_key(self._from(LOCAL))
        expect(auth.wrong_codes()).to_equal(0)

    def test_a_success_clears_the_count_of_its_address(self) -> None:
        client = self._from(LOCAL)
        for _ in range(2):
            self._sign_in_with_a_key(client, kind="webauthn.create")
        expect(auth.count_of(LOCAL) in auth._attempts).to_equal(True)
        expect(self._sign_in_with_a_key(client).status_code).to_equal(200)
        expect(auth.count_of(LOCAL) in auth._attempts).to_equal(False)

    def test_a_success_from_the_internet_takes_back_its_place_in_the_hour(self) -> None:
        client = self._from(INTERNET)
        self._sign_in_with_a_key(client, kind="webauthn.create")
        expect(len(auth._internet_attempts)).to_equal(1)
        self._as_time_passes()
        expect(self._sign_in_with_a_key(client).status_code).to_equal(200)
        # The refused one stays; the one that succeeded is not counted.
        expect(len(auth._internet_attempts)).to_equal(1)

    def test_the_session_it_ends_is_signed_out(self) -> None:
        client = self._signed_in(LOCAL)
        before = self._marked(client)["id"]
        self._sign_in_with_a_key(client)
        expect(self._marked(client)["id"] == before).to_equal(False)

    def test_a_success_is_in_the_journal_with_where_it_was_from(self) -> None:
        for address, internet in ((LOCAL, False), (INTERNET, True)):
            self._sign_in_with_a_key(self._from(address))
            latest = journal.entries()[0]
            expect(latest["what"]).to_equal("passkey_signed_in")
            expect(latest["from"]).to_equal(address)
            expect(latest["internet"]).to_equal(internet)

    def test_a_success_is_told_in_the_log(self) -> None:
        with self.assertLogs("mariner.server.auth", level="WARNING") as logged:
            self._sign_in_with_a_key(self._from(LOCAL))
        expect(any(LOCAL in line for line in logged.output)).to_equal(True)


class RefusedTest(_Keyed):
    def _same_refusal(self, response: Any) -> Dict[str, Any]:
        return self._refused(response, "passkey_refused", 401)

    def test_an_answer_is_good_once_and_the_replay_is_refused(self) -> None:
        client = self._from(LOCAL)
        challenge = self._ask(client)
        body = self._answer(challenge)
        expect(self._finish_with(client, body).status_code).to_equal(200)
        again = self._finish_with(self._from(LOCAL), body)
        body = self._refused(again, "passkey_sign_in_expired", 409)
        expect("Start again" in body["description"]).to_equal(True)
        expect(self._whats()[0]).to_equal("passkey_refused")

    def test_an_answer_to_a_challenge_never_given(self) -> None:
        response = self._finish_with(
            self._from(LOCAL), self._answer(webauthn.new_challenge())
        )
        self._refused(response, "passkey_sign_in_expired", 409)
        expect(self._whats()).to_equal(["passkey_refused"])

    def test_an_answer_to_a_challenge_that_is_too_old(self) -> None:
        client = self._from(LOCAL)
        challenge = self._ask(client)
        place, internet, at = passkeys._signing_in[challenge]
        passkeys._signing_in[challenge] = (
            place,
            internet,
            at - passkeys.SIGN_IN_SECS - 1,
        )
        response = self._finish_with(client, self._answer(challenge))
        self._refused(response, "passkey_sign_in_expired", 409)

    def test_an_answer_to_the_challenge_of_a_registration(self) -> None:
        owner = self._signed_in()
        made = self._start(owner).get_json()["challenge"]
        response = self._finish_with(self._from(LOCAL), self._answer(made))
        self._refused(response, "passkey_sign_in_expired", 409)

    def test_a_key_that_is_not_kept(self) -> None:
        stranger = Authenticator("eddsa")
        response = self._sign_in_with_a_key(self._from(LOCAL), stranger)
        self._same_refusal(response)
        expect(self._whats()).to_equal(["passkey_refused"])

    def test_a_key_removed_after_the_start(self) -> None:
        client = self._from(LOCAL)
        challenge = self._ask(client)
        passkeys.remove(passkeys.listed()[0]["id"])
        response = self._finish_with(client, self._answer(challenge))
        self._same_refusal(response)

    def test_a_signature_by_another_device(self) -> None:
        # The same kind of device has the same identifier, and not the same key.
        other = Authenticator()
        response = self._sign_in_with_a_key(self._from(LOCAL), other)
        self._same_refusal(response)

    def test_another_origin(self) -> None:
        response = self._sign_in_with_a_key(
            self._from(LOCAL), origin="https://evil.example.org"
        )
        self._same_refusal(response)

    def test_plain_http(self) -> None:
        response = self._sign_in_with_a_key(self._from(LOCAL), origin=f"http://{RP_ID}")
        self._same_refusal(response)

    def test_a_page_in_a_frame_of_another(self) -> None:
        client = self._from(LOCAL)
        challenge = self._ask(client)
        self.device.count += 1
        said = Authenticator.client("webauthn.get", challenge, ORIGIN, crossOrigin=True)
        data = self.device.data(PRESENT | VERIFIED)
        signature = self.device._sign(data + hashlib.sha256(said).digest())
        body = {
            "challenge": challenge,
            "id": b64(self.device.identifier),
            "client": b64(said),
            "data": b64(data),
            "signature": b64(signature),
        }
        self._same_refusal(self._finish_with(client, body))

    def test_another_name(self) -> None:
        other = Authenticator(rp_id="other.example.org")
        other.key = self.device.key
        response = self._sign_in_with_a_key(self._from(LOCAL), other)
        self._same_refusal(response)

    def test_an_answer_for_creating_a_key(self) -> None:
        response = self._sign_in_with_a_key(self._from(LOCAL), kind="webauthn.create")
        self._same_refusal(response)

    def test_a_challenge_that_is_not_the_one_signed(self) -> None:
        client = self._from(LOCAL)
        challenge = self._ask(client)
        body = self._answer(webauthn.new_challenge())
        body["challenge"] = challenge
        self._same_refusal(self._finish_with(client, body))

    def test_a_user_that_was_not_checked_is_refused_as_any_other(self) -> None:
        # Seen before the signature is looked at: told apart, it would say
        # that the key named is one of those kept, to whoever named it.
        response = self._sign_in_with_a_key(self._from(LOCAL), flags=PRESENT)
        self._same_refusal(response)
        expect(self._whats()).to_equal(["passkey_refused"])

    def test_a_user_that_was_not_there_is_refused_as_any_other(self) -> None:
        response = self._sign_in_with_a_key(self._from(LOCAL), flags=VERIFIED)
        self._same_refusal(response)

    def test_what_the_authenticator_says_cut_short(self) -> None:
        response = self._sign_in_with_a_key(self._from(LOCAL), data=b64(b"short"))
        self._same_refusal(response)

    def test_a_key_kept_in_a_form_that_cannot_be_read(self) -> None:
        record = json.loads(state.read(webauthn.KEPT_AS) or b"")
        record["keys"][0]["key"] = b64(b"\x00 not a key")
        state.write(webauthn.KEPT_AS, json.dumps(record).encode("ascii"))
        response = self._sign_in_with_a_key(self._from(LOCAL))
        self._same_refusal(response)

    def test_a_user_handle_that_is_not_the_one_kept(self) -> None:
        foreign = b64(b"someone else entirely")
        response = self._sign_in_with_a_key(self._from(LOCAL), userHandle=foreign)
        self._same_refusal(response)

    def test_a_key_that_counts_backwards_is_journaled_as_such(self) -> None:
        client = self._from(LOCAL)
        expect(self._sign_in_with_a_key(client).status_code).to_equal(200)
        # A copy of it, which has not been used since the first sign-in.
        self.device.count = 0
        with self.assertLogs("mariner.server.auth", level="WARNING") as logged:
            response = self._sign_in_with_a_key(self._from(LOCAL))
        body = self._refused(response, "passkey_copied", 401)
        expect("there may be a copy" in body["description"]).to_equal(True)
        expect("Sign in another way" in body["description"]).to_equal(True)
        expect(self._whats()[0]).to_equal("passkey_copied")
        expect(
            any("copied" in line or "copy" in line for line in logged.output)
        ).to_equal(True)
        # Not turned off: the owner decides.
        expect(passkeys.count()).to_equal(1)
        expect(passkeys._read()["keys"][0]["count"]).to_equal(1)  # type: ignore[index]

    def _scenarios(self) -> List[Any]:
        def unknown(client: Any) -> Any:
            return self._sign_in_with_a_key(client, Authenticator("eddsa"))

        def wrong_user(client: Any) -> Any:
            return self._sign_in_with_a_key(client, userHandle=b64(b"someone else"))

        def other_origin(client: Any) -> Any:
            return self._sign_in_with_a_key(client, origin="https://evil.example.org")

        def other_device(client: Any) -> Any:
            return self._sign_in_with_a_key(client, Authenticator())

        def creating(client: Any) -> Any:
            return self._sign_in_with_a_key(client, kind="webauthn.create")

        def cut_short(client: Any) -> Any:
            return self._sign_in_with_a_key(client, data=b64(b"short"))

        def other_challenge(client: Any) -> Any:
            challenge = self._ask(client)
            body = self._answer(webauthn.new_challenge())
            body["challenge"] = challenge
            return self._finish_with(client, body)

        return [
            unknown,
            wrong_user,
            other_origin,
            other_device,
            creating,
            cut_short,
            other_challenge,
        ]

    def test_every_refusal_but_two_says_the_same_in_the_same_words(self) -> None:
        said = []
        for scenario in self._scenarios():
            with self.assertLogs("mariner.server.auth", level="WARNING"):
                response = scenario(self._from(LOCAL))
            said.append((response.status_code, response.get_json()))
            self._as_time_passes()
        expect(len(said)).to_equal(len(self._scenarios()))
        for one in said:
            expect(one).to_equal(said[0])
        expect(said[0][1]["code"]).to_equal("passkey_refused")
        expect(said[0][1]["description"]).to_equal("This access key was not accepted.")

    def test_which_check_failed_goes_to_the_log_and_not_to_the_answer(self) -> None:
        with self.assertLogs("mariner.server.auth", level="WARNING") as logged:
            response = self._sign_in_with_a_key(
                self._from(LOCAL), origin="https://evil.example.org"
            )
        text = response.get_data(as_text=True)
        expect("origin" in text.lower()).to_equal(False)
        expect(any("wrong_origin" in line for line in logged.output)).to_equal(True)
        expect(any(LOCAL in line for line in logged.output)).to_equal(True)
        with self.assertLogs("mariner.server.auth", level="WARNING") as logged:
            response = self._sign_in_with_a_key(
                self._from(LOCAL), Authenticator("eddsa")
            )
        expect(any("passkey_unknown" in line for line in logged.output)).to_equal(True)
        expect("unknown" in response.get_data(as_text=True)).to_equal(False)

    def test_a_refusal_leaves_nothing_in_the_session(self) -> None:
        client = self._from(LOCAL)
        self._sign_in_with_a_key(client, Authenticator("eddsa"))
        with self._held(client) as held:
            expect(dict(held)).to_equal({})

    def test_a_refused_key_signs_nobody_in(self) -> None:
        client = self._from(INTERNET)
        self._sign_in_with_a_key(client, Authenticator("eddsa"))
        expect(self._opens(client)).to_equal(401)

    def test_a_refused_try_has_used_up_its_challenge(self) -> None:
        client = self._from(LOCAL)
        challenge = self._ask(client)
        self._finish_with(client, self._answer(challenge, origin="https://x.test"))
        again = self._finish_with(client, self._answer(challenge))
        self._refused(again, "passkey_sign_in_expired", 409)

    def test_what_is_malformed_is_refused_before_anything_is_counted(self) -> None:
        client = self._from(INTERNET)
        challenge = self._ask(client)
        good = self._answer(challenge)
        bad: List[Any] = [
            [],
            "text",
            5,
            None,
            {},
            {**good, "challenge": 5},
            {**good, "id": None},
            {**good, "client": ["x"]},
            {**good, "data": 1},
            {**good, "signature": {"a": 1}},
            {**good, "client": "not base64 !!"},
            {**good, "id": "a+b/c="},
            {**good, "data": "="},
            {**good, "signature": "é"},
            {**good, "userHandle": 5},
            {**good, "userHandle": ["x"]},
            {**good, "userHandle": "not base64 !!"},
            {**good, "client": "A" * (100_000 + 1)},
            {**good, "userHandle": "A" * (100_000 + 1)},
        ]
        for body in bad:
            with self.subTest(body=str(body)[:60]):
                response = self._finish_with(client, body)
                self._refused(response, "malformed", 400)
        expect(auth._attempts).to_equal({})
        expect(auth._internet_attempts).to_equal([])
        expect(journal.entries()).to_equal([])
        # Nor is the challenge used up.
        expect(self._finish_with(client, good).status_code).to_equal(200)

    def test_what_is_nested_beyond_reason_is_malformed_too(self) -> None:
        client = self._from(LOCAL)
        response = client.post(
            BASE + "/signin/finish",
            data="[" * 200_000,
            content_type="application/json",
            headers=self._at(client),
        )
        self._refused(response, "malformed", 400)
        expect(auth._attempts).to_equal({})

    def test_what_is_too_long_is_not_read(self) -> None:
        client = self._from(LOCAL)
        challenge = self._ask(client)
        body = self._answer(challenge)
        body["data"] = "A" * (100_000 + 1)
        with patch("mariner.webauthn.asserted") as read:
            self._refused(self._finish_with(client, body), "malformed", 400)
        expect(read.called).to_equal(False)

    def test_refusals_count_toward_the_address(self) -> None:
        client = self._from(LOCAL)
        # Asked for before: an address that must wait is given none.
        waiting_for = self._ask(client)
        for _ in range(3):
            self._refused(
                self._sign_in_with_a_key(client, Authenticator("eddsa")),
                "passkey_refused",
                401,
            )
        self._refused(self._post(client, "/signin/start", {}), "too_many_attempts", 429)
        waiting = self._finish_with(
            client, self._answer(waiting_for, Authenticator("eddsa"))
        )
        self._refused(waiting, "too_many_attempts", 429)
        expect(int(waiting.headers["Retry-After"]) > 0).to_equal(True)
        # Even the right key waits, as the right password does.
        right = self._finish_with(client, self._answer(waiting_for))
        self._refused(right, "too_many_attempts", 429)

    def test_a_wait_does_not_use_up_the_challenge_nor_count(self) -> None:
        client = self._from(INTERNET)
        challenge = self._ask(client)
        for _ in range(3):
            self._sign_in_with_a_key(client, Authenticator("eddsa"))
        hour = len(auth._internet_attempts)
        self._refused(
            self._finish_with(client, self._answer(challenge)), "too_many_attempts", 429
        )
        expect(len(auth._internet_attempts)).to_equal(hour)
        self._as_time_passes()
        expect(self._finish_with(client, self._answer(challenge)).status_code).to_equal(
            200
        )

    def test_refusals_count_toward_the_hour_and_close_the_internet_to_keys_too(
        self,
    ) -> None:
        _set_up()
        client = self._from(INTERNET)
        # Asked for before: the Internet is given none once it is closed.
        challenge = self._ask(self._from("198.51.100.9"))
        for _ in range(auth.INTERNET_FAILURES_AN_HOUR):
            self._same_refusal(self._sign_in_with_a_key(client, Authenticator("eddsa")))
            self._as_time_passes()
        closed = self._finish_with(client, self._answer(challenge))
        self._refused(closed, "sign_in_closed", 429)
        # The password and the code too: the same gate.
        shut = self._from("198.51.100.9").post(
            "/api/auth/login",
            json={"password": PASSWORD, "code": "000000"},
            headers=self._at(client),
        )
        expect(shut.status_code).to_equal(429)
        expect(shut.get_json()["code"]).to_equal("sign_in_closed")
        # Said once in the journal and the log.
        expect(self._whats().count("sign_in_closed")).to_equal(1)

    def test_the_local_network_still_signs_in_with_a_key_then(self) -> None:
        for _ in range(auth.INTERNET_FAILURES_AN_HOUR):
            auth.claim_internet_attempt()
        client = self._from(LOCAL)
        expect(self._sign_in_with_a_key(client).status_code).to_equal(200)

    def test_the_checks_come_in_their_order(self) -> None:
        client = self._from(INTERNET)
        challenge = self._ask(client)
        good = self._answer(challenge)
        for _ in range(auth.INTERNET_FAILURES_AN_HOUR):
            auth.claim_internet_attempt()
        for _ in range(4):
            auth.claim_attempt(auth.count_of(INTERNET))
        # Malformed, before the hour and the wait.
        self._refused(self._finish_with(client, {"challenge": 5}), "malformed", 400)
        # The hour, before the wait.
        self._refused(self._finish_with(client, good), "sign_in_closed", 429)
        with auth._attempts_lock:
            auth._internet_attempts.clear()
        # The wait, before the challenge is looked at.
        self._refused(self._finish_with(client, good), "too_many_attempts", 429)
        expect(passkeys._signing_in.get(challenge) is None).to_equal(False)
        self._as_time_passes()
        # The challenge, before the key.
        unknown = self._answer(webauthn.new_challenge())
        self._refused(
            self._finish_with(client, unknown), "passkey_sign_in_expired", 409
        )
        # With no password, before everything but being shut.
        auth.clear_password()
        self._refused(
            self._finish_with(client, {"challenge": 5}), "password_not_set", 401
        )


class JournalTest(_Keyed):
    def test_what_can_be_noted_is_known(self) -> None:
        for what in ("passkey_signed_in", "passkey_refused", "passkey_copied"):
            expect(what in journal.WHATS).to_equal(True)

    def test_only_the_refusals_are_noise(self) -> None:
        expect("passkey_refused" in journal._NOISE).to_equal(True)
        expect("passkey_signed_in" in journal._NOISE).to_equal(False)
        expect("passkey_copied" in journal._NOISE).to_equal(False)

    def test_they_are_read_again_after_a_restart(self) -> None:
        self._sign_in_with_a_key(self._from(LOCAL), Authenticator("eddsa"))
        self._as_time_passes()
        self._sign_in_with_a_key(self._from(LOCAL))
        self.device.count = 0
        self._as_time_passes()
        self._sign_in_with_a_key(self._from(LOCAL))
        journal.forget()
        expect(self._whats()).to_equal(
            ["passkey_copied", "passkey_signed_in", "passkey_refused"]
        )

    def test_they_are_shown_to_whoever_is_signed_in(self) -> None:
        client = self._from(LOCAL)
        self._sign_in_with_a_key(client)
        listed = client.get("/api/auth/journal", headers=self._at(client)).get_json()
        expect(listed["entries"][0]["what"]).to_equal("passkey_signed_in")

    def _wrong_password_from(self, address: str) -> None:
        self._from(address).post(
            "/api/auth/login",
            json={"password": "not the one at all"},
            headers={"Host": RP_ID},
        )

    def test_a_sign_in_with_a_key_marks_a_visit(self) -> None:
        self._sign_in_with_a_key(self._from(LOCAL))
        for _ in range(2):
            self._wrong_password_from(OTHER_HOME)
        response = self._sign_in_with_a_key(self._from(LOCAL))
        expect(response.get_json()["wrong_since_last_visit"]).to_equal(2)

    def test_what_was_tried_in_the_meantime_is_told_at_the_next_visit_of_the_page(
        self,
    ) -> None:
        self._sign_in_with_a_key(self._from(LOCAL))
        self._wrong_password_from(OTHER_HOME)
        client = self._from(LOCAL)
        self._sign_in_with_a_key(client)
        told = client.get("/api/auth/journal", headers=self._at(client)).get_json()
        expect(told["wrong_since_last_visit"]).to_equal(1)

    def test_refused_keys_are_not_counted_as_wrong_passwords(self) -> None:
        self._sign_in_with_a_key(self._from(LOCAL))
        for _ in range(3):
            self._sign_in_with_a_key(self._from(OTHER_HOME), Authenticator("eddsa"))
        response = self._sign_in_with_a_key(self._from(LOCAL))
        expect(response.get_json()["wrong_since_last_visit"]).to_equal(0)
        expect(response.get_json()["wrong_codes_since_last_visit"]).to_equal(0)

    def test_a_flood_of_refusals_does_not_push_a_sign_in_out(self) -> None:
        self._sign_in_with_a_key(self._from(LOCAL))
        expect(self._whats()).to_equal(["passkey_signed_in"])
        places = (OTHER_HOME, "192.168.1.31")
        for number in range(journal.KEPT + 20):
            self._as_time_passes()
            self._sign_in_with_a_key(
                self._from(places[number % 2]), Authenticator("eddsa")
            )
        whats = self._whats()
        expect("passkey_signed_in" in whats).to_equal(True)
        expect(whats.count("passkey_refused") >= 1).to_equal(True)
        expect(len([one for one in whats if one == "passkey_refused"])).to_equal(
            journal.KEPT
        )

    def test_a_refusal_from_the_internet_is_noted_as_from_there(self) -> None:
        self._sign_in_with_a_key(self._from(INTERNET), Authenticator("eddsa"))
        latest = journal.entries()[0]
        expect(latest["what"]).to_equal("passkey_refused")
        expect(latest["internet"]).to_equal(True)
        expect(latest["from"]).to_equal(INTERNET)

    def test_a_refusal_in_a_row_from_one_place_is_one_line_with_how_many(self) -> None:
        for _ in range(3):
            self._sign_in_with_a_key(self._from(LOCAL), Authenticator("eddsa"))
        refused = [one for one in journal.entries() if one["what"] == "passkey_refused"]
        expect(len(refused)).to_equal(1)
        expect(refused[0]["count"]).to_equal(3)


ONLY: str = BASE + "/only"


class OnlyFromInternetRouteTest(_Keyed):
    """The setting "access keys only from the Internet", asked for from the
    page: who may change it, what it shuts, and what is written down."""

    def _only(self, client: Any, on: Any = True, **more: Any) -> Any:
        body: Dict[str, Any] = {"current": PASSWORD, "on": on}
        body.update(more)
        return client.post(ONLY, json=body, headers=self._at(client))

    def _by_the_key(self, address: str) -> Any:
        client = self._from(address)
        expect(self._sign_in_with_a_key(client).status_code).to_equal(200)
        return client

    def _listed(self, client: Any) -> Dict[str, Any]:
        response = self._get(client)
        expect(response.status_code).to_equal(200)
        body: Dict[str, Any] = response.get_json()
        return body

    def _told(self, client: Any) -> Dict[str, Any]:
        body: Dict[str, Any] = client.get(
            "/api/auth/state", headers=self._at(client)
        ).get_json()
        return body

    def _turned_on(self) -> None:
        passkeys.set_only(True)

    def _login(self, address: str, password: str = PASSWORD, **more: Any) -> Any:
        client = self._from(address)
        return client.post(
            "/api/auth/login",
            json={"password": password, **more},
            headers={"Host": RP_ID},
        )

    def test_a_passing_failure_reading_the_code_leaves_it_off_and_answers_an_error(
        self,
    ) -> None:
        client = self._signed_in()
        _set_up()
        with patch("os.open", side_effect=failing_once(os.open, totp.KEPT_AS)):
            response = self._only(client, True)
        expect(response.status_code).to_equal(500)
        expect(response.get_json()["code"]).to_equal(state.NOT_WRITTEN["code"])
        expect(passkeys.only_from_internet()).to_equal(False)

    # -- what it is at first, and how it is changed --

    def test_it_is_off_at_first_and_the_list_says_so(self) -> None:
        expect(passkeys.only_from_internet()).to_equal(False)
        expect(self._listed(self._signed_in())["only_from_internet"]).to_equal(False)

    def test_it_is_turned_on_from_home_with_the_password(self) -> None:
        client = self._signed_in()
        response = self._only(client, True)
        expect(response.status_code).to_equal(200)
        body = response.get_json()
        expect(body["only_from_internet"]).to_equal(True)
        expect(len(body["keys"])).to_equal(1)
        expect(passkeys.only_from_internet()).to_equal(True)
        expect(self._listed(client)["only_from_internet"]).to_equal(True)

    def test_the_answer_is_the_list_with_the_setting(self) -> None:
        client = self._signed_in()
        answered = self._only(client, True).get_json()
        listed = self._listed(client)
        for name in ("possible", "usable_here", "public_name", "address", "keys"):
            expect(answered[name]).to_equal(listed[name])
        expect(answered["only_from_internet"]).to_equal(listed["only_from_internet"])

    def test_it_is_turned_off_again_with_the_password(self) -> None:
        client = self._signed_in()
        self._only(client, True)
        response = self._only(client, False)
        expect(response.status_code).to_equal(200)
        expect(response.get_json()["only_from_internet"]).to_equal(False)
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_a_wrong_password_changes_nothing(self) -> None:
        client = self._signed_in()
        for was in (False, True):
            with self.subTest(was=was):
                if was:
                    self._turned_on()
                response = self._only(client, not was, current="not the one")
                expect(response.status_code).to_equal(401)
                expect(response.get_json()["code"]).to_equal("wrong_password")
                expect(passkeys.only_from_internet()).to_equal(was)
                passkeys.set_only(False)

    def test_no_password_is_refused_and_changes_nothing(self) -> None:
        client = self._signed_in()
        for was in (False, True):
            for body in ({"on": not was}, {"current": 5, "on": not was}):
                with self.subTest(was=was, body=body):
                    if was:
                        self._turned_on()
                    response = client.post(ONLY, json=body, headers=self._at(client))
                    expect(response.status_code).to_equal(400)
                    expect(response.get_json()["code"]).to_equal("password_missing")
                    expect(passkeys.only_from_internet()).to_equal(was)
                    passkeys.set_only(False)

    def test_an_on_that_is_not_true_or_false_is_malformed(self) -> None:
        client = self._signed_in()
        for odd in ("true", "yes", 1, 0, None, [True], {"on": True}):
            with self.subTest(odd=odd):
                response = self._only(client, odd)
                self._refused(response, "malformed", 400)
                expect(passkeys.only_from_internet()).to_equal(False)
        response = client.post(
            ONLY, json={"current": PASSWORD}, headers=self._at(client)
        )
        self._refused(response, "malformed", 400)
        for body in ([], "on", 5, None):
            response = client.post(ONLY, json=body, headers=self._at(client))
            expect(response.status_code).to_equal(400)
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_what_is_not_true_or_false_is_said_before_the_password_is_looked_at(
        self,
    ) -> None:
        client = self._signed_in()
        with patch.object(auth, "check_password") as looked_at:
            self._refused(self._only(client, "yes", current="no"), "malformed", 400)
        expect(looked_at.called).to_equal(False)

    # -- what it takes to turn it on --

    def test_it_is_not_turned_on_with_no_key_to_sign_in_with(self) -> None:
        client = self._signed_in()
        passkeys.remove(passkeys.listed()[0]["id"])
        body = self._refused(self._only(client, True), "passkeys_none", 409)
        expect(body["description"]).to_equal(
            "Add an access key first: with none, nobody could sign in from the "
            "Internet."
        )
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_nor_without_a_public_name(self) -> None:
        client = self._signed_in(host="localhost")
        with patch("mariner.config.get_public_name", return_value=None):
            said = self._refused(self._only(client, True), "passkeys_unavailable", 409)
        expect("restart Meepearl" in said["description"]).to_equal(True)
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_it_is_turned_off_all_the_same_without_a_public_name(self) -> None:
        client = self._signed_in(host="localhost")
        self._turned_on()
        with patch("mariner.config.get_public_name", return_value=None):
            expect(self._only(client, False).status_code).to_equal(200)
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_nor_from_the_internet_by_a_session_of_the_code(self) -> None:
        coded = self._signed_in(INTERNET)
        body = self._refused(self._only(coded, True), "passkey_session_needed", 409)
        expect(body["description"]).to_equal(
            "From the Internet, this would sign this page out: sign in with an "
            "access key first, or turn it on from the local network."
        )
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_it_is_turned_on_from_the_internet_by_a_session_of_a_key(self) -> None:
        client = self._by_the_key(INTERNET)
        response = self._only(client, True)
        expect(response.status_code).to_equal(200)
        expect(passkeys.only_from_internet()).to_equal(True)
        # The page that did it is not signed out.
        expect(self._opens(client)).to_equal(200)

    def test_it_is_turned_off_from_the_internet_by_a_session_of_a_key(self) -> None:
        client = self._by_the_key(INTERNET)
        self._only(client, True)
        response = self._only(client, False)
        expect(response.status_code).to_equal(200)
        expect(response.get_json()["only_from_internet"]).to_equal(False)
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_one_made_at_home_by_a_key_turns_it_on_from_the_internet(self) -> None:
        client = self._by_the_key(LOCAL)
        client.environ_base["REMOTE_ADDR"] = INTERNET
        expect(self._only(client, True).status_code).to_equal(200)

    def test_each_refusal_comes_in_its_order(self) -> None:
        coded = self._signed_in(INTERNET)
        # Neither the key nor the session is looked at before the value is.
        self._refused(self._only(coded, "x", current="no"), "malformed", 400)
        # The session is looked at before the password is.
        self._refused(
            self._only(coded, True, current="no"), "passkey_session_needed", 409
        )
        home = self._signed_in(LOCAL)
        passkeys.remove(passkeys.listed()[0]["id"])
        # The keys are looked at before the password is.
        self._refused(self._only(home, True, current="no"), "passkeys_none", 409)
        named = self._signed_in(host="localhost")
        with patch("mariner.config.get_public_name", return_value=None):
            # The public name before the keys.
            self._refused(
                self._only(named, True, current="no"), "passkeys_unavailable", 409
            )

    def test_one_not_signed_in_changes_nothing(self) -> None:
        for was in (False, True):
            with self.subTest(was=was):
                if was:
                    self._turned_on()
                response = self._only(self._from(LOCAL), not was)
                expect(response.status_code).to_equal(401)
                expect(response.get_json()["code"]).to_equal("login_required")
                expect(passkeys.only_from_internet()).to_equal(was)
                passkeys.set_only(False)

    def test_nor_by_a_session_that_the_setting_itself_does_not_let_in(self) -> None:
        coded = self._signed_in(INTERNET)
        self._turned_on()
        response = self._only(coded, False)
        expect(response.status_code).to_equal(401)
        expect(passkeys.only_from_internet()).to_equal(True)

    # -- what it shuts --

    def test_once_on_the_password_is_refused_from_the_internet(self) -> None:
        self._turned_on()
        for code_set in (False, True):
            with self.subTest(code_set=code_set):
                if code_set:
                    _set_up()
                response = self._login(INTERNET)
                body = self._refused(response, "passkeys_only", 403)
                expect(body["description"]).to_equal(
                    "From the Internet, you can sign in to Meepearl only with an "
                    "access key. Use one, or sign in from the local network."
                )

    def test_it_is_refused_before_the_password_is_looked_at_and_counts_nothing(
        self,
    ) -> None:
        _set_up()
        self._turned_on()
        auth.forget_attempts()
        journal_before = self._whats()
        attempts_before = dict(auth._attempts)
        for password in (PASSWORD, "not the one at all"):
            for code in ("000000", ""):
                with self.subTest(password=password, code=code), patch.object(
                    auth, "check_password"
                ) as looked_at, patch.object(
                    auth, "claim_attempt"
                ) as claimed, patch.object(
                    auth, "claim_internet_attempt"
                ) as claimed_from_outside, patch.object(
                    auth, "code_step"
                ) as code_looked_at:
                    response = self._login(INTERNET, password, code=code)
                    self._refused(response, "passkeys_only", 403)
                    expect(looked_at.called).to_equal(False)
                    expect(claimed.called).to_equal(False)
                    expect(claimed_from_outside.called).to_equal(False)
                    expect(code_looked_at.called).to_equal(False)
        expect(dict(auth._attempts)).to_equal(attempts_before)
        expect(auth._internet_attempts).to_equal([])
        expect(self._whats()).to_equal(journal_before)

    def test_a_flood_of_them_does_not_close_the_internet(self) -> None:
        self._turned_on()
        for _ in range(auth.INTERNET_FAILURES_AN_HOUR + 5):
            self._refused(self._login(INTERNET, "not the one"), "passkeys_only", 403)
        expect(auth.internet_closed_for()).to_equal(0)
        expect(self._whats()).to_equal([])
        # The key still opens.
        expect(self._sign_in_with_a_key(self._from(INTERNET)).status_code).to_equal(200)

    def test_it_comes_after_the_check_that_there_is_a_password(self) -> None:
        self._turned_on()
        auth.clear_password()
        response = self._login(INTERNET)
        self._refused(response, "password_not_set", 401)
        # And after the check that a password was sent as text.
        client = self._from(INTERNET)
        response = client.post(
            "/api/auth/login", json={"password": 5}, headers={"Host": RP_ID}
        )
        expect(response.status_code).to_equal(400)

    def test_once_on_the_password_still_signs_in_at_home(self) -> None:
        self._turned_on()
        response = self._login(LOCAL)
        expect(response.status_code).to_equal(200)
        client = self._signed_in(LOCAL)
        expect(self._opens(client)).to_equal(200)

    def test_a_wrong_password_at_home_is_still_counted(self) -> None:
        self._turned_on()
        response = self._login(LOCAL, "not the one at all")
        self._refused(response, "wrong_password", 401)
        expect(self._whats()).to_equal(["wrong_password"])

    def test_off_again_the_password_and_the_code_sign_in_from_the_internet(
        self,
    ) -> None:
        secret = _set_up()
        self._turned_on()
        self._refused(self._login(INTERNET), "passkeys_only", 403)
        passkeys.set_only(False)
        from mariner.tests.test_auth_code import _code

        response = self._login(INTERNET, code=_code(secret, 30))
        expect(response.status_code).to_equal(200)

    def test_once_on_sessions_of_the_code_are_not_let_in_even_when_it_is_off_again(
        self,
    ) -> None:
        coded = self._signed_in(INTERNET)
        expect(self._opens(coded)).to_equal(200)
        client = self._signed_in(LOCAL)
        expect(self._only(client, True).status_code).to_equal(200)
        expect(self._opens(coded)).to_equal(401)
        # At home they hold.
        coded.environ_base["REMOTE_ADDR"] = LOCAL
        expect(self._opens(coded)).to_equal(200)
        # And are not let in again, from outside, once it is off.
        coded.environ_base["REMOTE_ADDR"] = INTERNET
        expect(self._only(client, False).status_code).to_equal(200)
        expect(self._opens(coded)).to_equal(401)

    def test_turned_on_from_home_it_ends_the_sessions_of_the_code(self) -> None:
        coded = self._signed_in(INTERNET)
        home = self._signed_in(LOCAL)
        expect(self._only(home, True).status_code).to_equal(200)
        expect(self._opens(coded)).to_equal(401)
        expect(self._only(home, False).status_code).to_equal(200)
        expect(self._opens(coded)).to_equal(401)

    def test_a_code_sign_in_between_the_first_count_and_the_setting_is_ended(
        self,
    ) -> None:
        home = self._signed_in(LOCAL)
        secret: str = _set_up()
        late: Dict[str, Any] = {}
        real: Callable[[bool], None] = passkeys.set_only

        def sign_in_then_set(wanted: bool) -> None:
            # A sign-in with the code lands after the first count.
            record = json.loads(none_throws(state.read(totp.KEPT_AS)))
            record["last"] -= 1
            state.write(totp.KEPT_AS, json.dumps(record).encode("ascii"))
            auth.forget_code_seen()
            client = self._from(INTERNET)
            response = client.post(
                "/api/auth/login",
                json={"password": PASSWORD, "code": _code(secret, 30)},
                headers=self._at(client),
            )
            expect(response.status_code).to_equal(200)
            late["client"] = client
            real(wanted)

        with patch.object(passkeys, "set_only", side_effect=sign_in_then_set):
            expect(self._only(home, True).status_code).to_equal(200)
        expect(self._opens(late["client"])).to_equal(401)
        passkeys.set_only(False)
        expect(self._opens(late["client"])).to_equal(401)

    def test_the_page_that_turns_it_on_from_the_internet_with_a_key_stays_signed_in(
        self,
    ) -> None:
        coded = self._signed_in(INTERNET)
        client = self._by_the_key(INTERNET)
        expect(self._only(client, True).status_code).to_equal(200)
        expect(self._opens(client)).to_equal(200)
        expect(self._opens(coded)).to_equal(401)

    def test_a_session_of_the_code_that_turns_it_on_at_home_stays_signed_in_at_home(
        self,
    ) -> None:
        coded = self._signed_in(INTERNET)
        coded.environ_base["REMOTE_ADDR"] = LOCAL
        expect(self._only(coded, True).status_code).to_equal(200)
        expect(self._opens(coded)).to_equal(200)
        coded.environ_base["REMOTE_ADDR"] = INTERNET
        expect(self._opens(coded)).to_equal(401)

    def test_a_sign_in_that_crosses_turning_it_on_is_refused(self) -> None:
        secret = _set_up()
        client = self._from(INTERNET)
        # Off at the top of the sign-in, on by the time it is done.
        # (Looked at three times: at the top, before the code serves, at the end.)
        with patch.object(
            passkeys,
            "only_from_internet_if_told",
            side_effect=[False, False, True, True],
        ):
            response = client.post(
                "/api/auth/login",
                json={"password": PASSWORD, "code": _code(secret, 30)},
                headers=self._at(client),
            )
        self._refused(response, "passkeys_only", 403)
        with self._held(client) as held:
            expect(dict(held)).to_equal({})
        expect(self._opens(client)).to_equal(401)
        # The credentials were right, but nobody was signed in.
        expect("signed_in" in self._whats()).to_equal(False)

    def test_if_the_count_cannot_be_kept_at_first_nothing_is_turned_on(self) -> None:
        coded = self._signed_in(INTERNET)
        home = self._signed_in(LOCAL)
        before = self._whats()
        with patch.object(
            auth, "end_code_sessions", side_effect=OSError(30, "Read-only")
        ), self.assertLogs("mariner.server.auth", level="ERROR"):
            response = self._only(home, True)
        expect(response.status_code).to_equal(500)
        expect(response.get_json()["code"]).to_equal("state_not_written")
        expect(passkeys.only_from_internet()).to_equal(False)
        expect(self._opens(coded)).to_equal(200)
        expect(self._whats()).to_equal(before)

    def test_if_the_count_cannot_be_kept_afterwards_the_code_sessions_are_ended_still(
        self,
    ) -> None:
        coded = self._signed_in(INTERNET)
        home = self._signed_in(LOCAL)
        before = self._whats()
        real: Callable[[], None] = auth.end_code_sessions
        calls: List[int] = []

        def first_only() -> None:
            calls.append(1)
            if len(calls) > 1:
                raise OSError(30, "Read-only")
            real()

        with patch.object(
            auth, "end_code_sessions", side_effect=first_only
        ), self.assertLogs("mariner.server.auth", level="WARNING"):
            response = self._only(home, True)
        # It is on, which is what was asked: said so, the failure logged.
        expect(response.status_code).to_equal(200)
        expect(response.get_json()["only_from_internet"]).to_equal(True)
        expect(passkeys.only_from_internet()).to_equal(True)
        expect(self._opens(coded)).to_equal(401)
        # Turned off without asking again, they are not answered again.
        _only_keys_from_the_internet(False)
        expect(passkeys.only_from_internet()).to_equal(False)
        expect(self._opens(coded)).to_equal(401)
        expect(len(self._whats()) > len(before)).to_equal(True)

    def test_once_on_the_sessions_of_a_key_are_let_in_from_the_internet(self) -> None:
        client = self._by_the_key(INTERNET)
        self._only(client, True)
        other = self._by_the_key(INTERNET)
        expect(self._opens(other)).to_equal(200)
        expect(self._opens(client)).to_equal(200)

    # -- what holds it --

    def test_the_last_key_is_not_removed_while_it_is_on(self) -> None:
        client = self._signed_in()
        self._only(client, True)
        only_one = passkeys.listed()[0]["id"]
        response = self._post(client, "/remove", {"current": PASSWORD, "id": only_one})
        body = self._refused(response, "passkeys_only_last_key", 409)
        expect(body["description"]).to_equal(
            "This is the last access key, and only access keys can sign in from the "
            "Internet. Turn that off first, or add another key."
        )
        expect(passkeys.count()).to_equal(1)
        expect(passkeys.only_from_internet()).to_equal(True)

    def test_another_key_is_removed_while_it_is_on(self) -> None:
        client = self._signed_in()
        added = self._register(client, Authenticator("eddsa"), "Tablet")
        expect(added.status_code).to_equal(200)
        self._only(client, True)
        first = passkeys.listed()[0]["id"]
        response = self._post(client, "/remove", {"current": PASSWORD, "id": first})
        expect(response.status_code).to_equal(200)
        expect(response.get_json()["keys"][0]["name"]).to_equal("Tablet")
        expect(passkeys.only_from_internet()).to_equal(True)
        # Now it is the last.
        last = passkeys.listed()[0]["id"]
        response = self._post(client, "/remove", {"current": PASSWORD, "id": last})
        self._refused(response, "passkeys_only_last_key", 409)

    def test_the_last_key_goes_once_it_is_turned_off(self) -> None:
        client = self._signed_in()
        self._only(client, True)
        self._only(client, False)
        only_one = passkeys.listed()[0]["id"]
        response = self._post(client, "/remove", {"current": PASSWORD, "id": only_one})
        expect(response.status_code).to_equal(200)
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_nothing_turns_it_off_by_itself(self) -> None:
        client = self._signed_in()
        self._only(client, True)
        auth.set_password(NEW_PASSWORD)
        expect(passkeys.only_from_internet()).to_equal(True)
        auth.clear_password()
        expect(passkeys.only_from_internet()).to_equal(True)

    def test_the_settings_route_does_not_hold_it(self) -> None:
        client = self._signed_in()
        for name in (
            "only_from_internet",
            "passkeys_only",
            "access-keys-only",
            "access_keys_only",
        ):
            for value in (True, False):
                with self.subTest(name=name, value=value):
                    response = client.post(
                        "/api/settings",
                        json={name: value},
                        headers=self._at(client),
                    )
                    expect(response.status_code).to_equal(400)
                    expect(passkeys.only_from_internet()).to_equal(False)
        self._turned_on()
        shown = client.get("/api/settings", headers=self._at(client)).get_json()
        expect("only_from_internet" in shown["settings"]).to_equal(False)
        response = client.post("/api/settings", json={}, headers=self._at(client))
        expect(passkeys.only_from_internet()).to_equal(True)

    def test_the_password_is_not_chosen_from_the_internet_while_it_is_on(
        self,
    ) -> None:
        self._turned_on()
        client = self._from(INTERNET)
        for there_is_a_password in (True, False):
            with self.subTest(there_is_a_password=there_is_a_password):
                if not there_is_a_password:
                    auth.clear_password()
                response = client.post(
                    "/api/auth/setup",
                    json={"password": NEW_PASSWORD},
                    headers={"Host": RP_ID},
                )
                expect(response.status_code in (403, 409)).to_equal(True)
                expect(auth.has_password()).to_equal(there_is_a_password)

    def test_the_code_routes_are_not_open_from_the_internet_to_a_session_of_a_key(
        self,
    ) -> None:
        self._turned_on()
        client = self._by_the_key(INTERNET)
        for path in ("/code/start", "/code/confirm", "/code/remove"):
            with self.subTest(path=path):
                response = client.post(
                    "/api/auth" + path,
                    json={"current": PASSWORD, "code": "000000"},
                    headers=self._at(client),
                )
                self._refused(response, "local_network_only", 403)
        expect(auth.code_is_set()).to_equal(False)

    def test_the_code_is_not_a_way_in_from_the_internet_while_it_is_on(self) -> None:
        secret = _set_up()
        self._turned_on()
        from mariner.tests.test_auth_code import _code

        response = self._login(INTERNET, code=_code(secret, 30))
        self._refused(response, "passkeys_only", 403)

    # -- what the page is told --

    def test_the_page_is_told_whether_the_password_is_taken_here(self) -> None:
        for on in (False, True):
            for address, taken in ((LOCAL, True), (INTERNET, not on)):
                with self.subTest(on=on, address=address):
                    passkeys.set_only(on)
                    told = self._told(self._from(address))
                    expect(told["password_here"]).to_equal(taken)

    def test_and_so_it_is_when_signed_in(self) -> None:
        client = self._by_the_key(INTERNET)
        expect(self._told(client)["password_here"]).to_equal(True)
        self._only(client, True)
        expect(self._told(client)["password_here"]).to_equal(False)
        client.environ_base["REMOTE_ADDR"] = LOCAL
        expect(self._told(client)["password_here"]).to_equal(True)

    def test_the_page_is_told_when_the_setting_cannot_be_read_as_set(self) -> None:
        with patch.object(state, "exists", return_value=True):
            expect(self._told(self._from(INTERNET))["password_here"]).to_equal(False)
            expect(self._told(self._from(LOCAL))["password_here"]).to_equal(True)

    # -- what is written down --

    def test_a_change_is_written_in_the_journal(self) -> None:
        client = self._signed_in()
        journal.forget()
        state.remove(journal.KEPT_AS)
        with self.assertLogs("mariner.server.auth", level="WARNING") as logged:
            self._only(client, True)
        expect(
            any(
                "only access keys from the internet was turned on" in line.lower()
                for line in logged.output
            )
        ).to_equal(True)
        self._only(client, False)
        expect(self._whats()).to_equal(["passkeys_only_off", "passkeys_only_on"])
        latest = journal.entries()[0]
        expect(latest["from"]).to_equal(LOCAL)
        expect(latest["internet"]).to_equal(False)

    def test_what_is_noted_from_the_internet_says_so(self) -> None:
        client = self._by_the_key(INTERNET)
        self._only(client, True)
        latest = journal.entries()[0]
        expect(latest["what"]).to_equal("passkeys_only_on")
        expect(latest["internet"]).to_equal(True)

    def test_the_two_are_things_that_can_be_noted(self) -> None:
        for what in ("passkeys_only_on", "passkeys_only_off"):
            expect(what in journal.WHATS).to_equal(True)
            expect(what in journal._NOISE).to_equal(False)

    def test_nothing_is_written_when_the_value_is_the_same(self) -> None:
        client = self._signed_in()
        before = self._whats()
        with self.assertNoLogs("mariner.server.auth", level="WARNING"):
            expect(self._only(client, False).status_code).to_equal(200)
        expect(self._whats()).to_equal(before)
        self._only(client, True)
        written = self._whats()
        with self.assertNoLogs("mariner.server.auth", level="WARNING"):
            expect(self._only(client, True).status_code).to_equal(200)
        expect(self._whats()).to_equal(written)
        expect(written.count("passkeys_only_on")).to_equal(1)

    def test_nothing_is_written_when_it_is_refused(self) -> None:
        client = self._signed_in()
        before = self._whats()
        self._only(client, True, current="not the one")
        self._only(client, "x")
        expect(self._whats()).to_equal(before)

    def test_what_is_kept_cannot_be_written(self) -> None:
        client = self._signed_in()
        before = self._whats()
        with patch.object(
            state, "write", side_effect=OSError(30, "Read-only")
        ), self.assertLogs("mariner.server.auth", level="ERROR"):
            response = self._only(client, True)
        expect(response.status_code).to_equal(500)
        expect(response.get_json()["code"]).to_equal("state_not_written")
        expect(passkeys.only_from_internet()).to_equal(False)
        expect(self._whats()).to_equal(before)

    def test_nor_taken_away_when_what_is_kept_cannot_be_written(self) -> None:
        client = self._signed_in()
        self._only(client, True)
        before = self._whats()
        with patch.object(
            state, "remove", side_effect=OSError(30, "Read-only")
        ), self.assertLogs("mariner.server.auth", level="ERROR"):
            response = self._only(client, False)
        expect(response.status_code).to_equal(500)
        expect(response.get_json()["code"]).to_equal("state_not_written")
        expect(passkeys.only_from_internet()).to_equal(True)
        expect(self._whats()).to_equal(before)


class SignOutWithAKeyReadFailsTest(_Setup):
    """Signing out from the Internet of a session that came in with an
    access key, whichever read fails: never answered done while a copy of
    the cookie and of the page key still sign in."""

    def _key_session(self) -> Any:
        mark = _keep()
        client = self._signed_in(LOCAL)
        with self._held(client) as held:
            held["with_key"] = mark
        client.environ_base["REMOTE_ADDR"] = INTERNET
        return client

    def _copy_of(self, client: Any) -> Any:
        copy = self._from(INTERNET)
        copy.page_host = RP_ID  # type: ignore[attr-defined]
        with self._held(client) as held:
            kept = dict(held)
        with self._held(copy) as held:
            held.update(kept)
        copy.environ_base["HTTP_X_MEEPEARL_KEY"] = client.environ_base[
            "HTTP_X_MEEPEARL_KEY"
        ]
        return copy

    def _still_in(self, copy: Any) -> bool:
        return bool(
            copy.get("/api/auth/state", headers=self._at(copy)).get_json()["signed_in"]
        )

    def test_whichever_read_fails(self) -> None:
        fired = 0
        for k in range(1, 60):
            auth.forget_attempts()
            auth.forget_signed_out()
            state.remove(webauthn.KEPT_AS)
            client = self._key_session()
            copy = self._copy_of(client)
            fault = FailingAtRead(k, under=state.directory())
            with patch("os.open", side_effect=fault.around(os.open)):
                with patch("os.lstat", side_effect=fault.around(os.lstat)):
                    answered = client.post(
                        "/api/auth/logout", json={}, headers=self._at(client)
                    )
            if not fault.fired:
                break
            fired += 1
            with self.subTest(read=k):
                expect(answered.status_code == 200 and self._still_in(copy)).to_equal(
                    False
                )
        expect(fired > 0).to_equal(True)


class ChangePasswordWithAKeyReadFailsTest(_Setup):
    """Changing the password in a session that came in with an access key,
    whichever read of the keys fails: unchanged and 503, or changed and
    still signed in from the Internet."""

    NEW = "a new passphrase, long enough"

    def test_whichever_read_of_the_keys_fails(self) -> None:
        fired = 0
        for k in range(1, 30):
            auth.set_password(PASSWORD)
            auth.forget_attempts()
            state.remove(webauthn.KEPT_AS)
            mark = _keep()
            client = self._signed_in(LOCAL)
            with self._held(client) as held:
                held["with_key"] = mark
            client.environ_base["REMOTE_ADDR"] = INTERNET
            fault = FailingAtRead(k, names=[webauthn.KEPT_AS])
            with patch("os.open", side_effect=fault.around(os.open)):
                with patch("os.lstat", side_effect=fault.around(os.lstat)):
                    answered = client.post(
                        "/api/auth/password",
                        json={"current": PASSWORD, "new": self.NEW},
                        headers=self._at(client),
                    )
            if not fault.fired:
                break
            fired += 1
            with self.subTest(read=k):
                if answered.status_code == 200:
                    with self._held(client) as held:
                        expect(held.get("with_key")).to_equal(mark)
                else:
                    # Refused at the gate (401) or not readable (503).
                    expect(answered.status_code in (401, 503)).to_equal(True)
                    expect(auth.check_password(PASSWORD)).to_equal(True)
        expect(fired > 0).to_equal(True)
