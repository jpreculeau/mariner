"""Making, listing and removing access keys, from the page."""

import errno
import json
import os
from pathlib import Path
from typing import (
    Any,
    Dict,
    Optional,
    Tuple,
)
from unittest.mock import patch

from pyexpect import expect

from mariner import passwords, webauthn
from mariner.server import auth, journal, passkeys, state
from mariner.tests.faults import FailingAtRead, failing_once
from mariner.tests.authenticator import ORIGIN, RP_ID, Authenticator, b64
from mariner.tests.test_auth import PASSWORD, _WithClient
from mariner.tests.test_auth_code import _code, _set_up

INTERNET = "203.0.113.5"
LOCAL = "192.168.1.20"
BASE = "/api/auth/passkeys"


class _Setup(_WithClient):
    def setUp(self) -> None:
        super().setUp()
        auth.set_password(PASSWORD)
        passkeys.forget_pending()
        for name, value in (
            ("get_public_name", RP_ID),
            ("get_public_port", 443),
            ("get_https_port", 5443),
        ):
            patcher = patch(f"mariner.config.{name}", return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _from(self, address: str) -> Any:
        client = self.application.test_client()
        client.environ_base["REMOTE_ADDR"] = address
        return client

    def _signed_in(self, address: str = LOCAL, host: str = RP_ID) -> Any:
        """A page opened at *host*, signed in there: a session belongs to
        the name the page was opened at, as a browser keeps cookies."""
        client = self._from(address)
        client.page_host = host
        body: Dict[str, Any] = {"password": PASSWORD}
        if address == INTERNET:
            body["code"] = _code(_set_up(), 30)
        response = client.post("/api/auth/login", json=body, headers=self._at(client))
        expect(response.status_code).to_equal(200)
        return client

    @staticmethod
    def _at(client: Any) -> Dict[str, str]:
        return {"Host": getattr(client, "page_host", RP_ID)}

    def _post(self, client: Any, path: str, body: Any = None) -> Any:
        return client.post(BASE + path, json=body, headers=self._at(client))

    def _get(self, client: Any, path: str = "") -> Any:
        return client.get(BASE + path, headers=self._at(client))

    def _held(self, client: Any) -> Any:
        return client.session_transaction(headers=self._at(client))

    def _start(self, client: Any, **more: Any) -> Any:
        body = {"current": PASSWORD, "name": "Phone", **more}
        return self._post(client, "/start", body)

    def _finish(self, client: Any, made: Dict[str, bytes], **more: Any) -> Any:
        body = {"client": b64(made["client"]), "attestation": b64(made["attestation"])}
        return self._post(client, "/finish", {**body, **more})

    def _register(
        self,
        client: Any,
        device: Optional[Authenticator] = None,
        name: str = "Phone",
        origin: str = ORIGIN,
    ) -> Any:
        options = self._start(client, name=name).get_json()
        made = (device or Authenticator()).create(options["challenge"], origin=origin)
        return self._finish(client, made)


class RegistrationTest(_Setup):
    def test_a_key_added_is_answered_so_when_the_list_cannot_be_read_after(
        self,
    ) -> None:
        client = self._signed_in()
        options = self._start(client, name="First").get_json()
        made = Authenticator().create(options["challenge"], origin=ORIGIN)
        with patch.object(
            passkeys, "listed", side_effect=OSError(errno.EIO, "I/O error")
        ):
            answered = self._finish(client, made)
        expect(answered.status_code).to_equal(200)
        expect([one["name"] for one in answered.get_json()["keys"]]).to_equal(["First"])
        expect(len(passkeys.listed())).to_equal(1)

    def test_registration_answers_unavailable_on_a_passing_failure_of_a_read(
        self,
    ) -> None:
        client = self._signed_in()
        self._register(client, Authenticator(), name="First")
        kept = self.root / "s" / webauthn.KEPT_AS
        before = kept.read_bytes()
        options = self._start(client, name="Second").get_json()
        made = Authenticator().create(options["challenge"])
        with patch("os.open", side_effect=failing_once(os.open, webauthn.KEPT_AS)):
            answered = self._finish(client, made)
        # A read that failed is "unavailable", not "could not be kept".
        expect(answered.status_code).to_equal(503)
        expect(answered.get_json()["code"]).to_equal("state_unavailable")
        expect(kept.read_bytes()).to_equal(before)
        expect(state.exists(passkeys.SET_ASIDE_AS)).to_equal(False)

    def test_the_whole_registration(self) -> None:
        client = self._signed_in()
        started = self._start(client)
        expect(started.status_code).to_equal(200)
        options = started.get_json()
        expect(options["rp"]["id"]).to_equal(RP_ID)
        expect(len(options["user"]["id"])).to_equal(22)
        expect(options["user"]["name"]).to_equal("meepearl")
        expect(options["pubKeyCredParams"]).to_equal(
            [
                {"type": "public-key", "alg": -7},
                {"type": "public-key", "alg": -8},
                {"type": "public-key", "alg": -257},
            ]
        )
        expect(options["excludeCredentials"]).to_equal([])
        expect(options["authenticatorSelection"]).to_equal(
            {"residentKey": "required", "userVerification": "required"}
        )
        expect(options["attestation"]).to_equal("none")
        expect(options["timeout"]).to_equal(120000)
        device = Authenticator()
        made = device.create(options["challenge"])
        finished = self._finish(client, made)
        expect(finished.status_code).to_equal(200)
        body = finished.get_json()
        expect(body["success"]).to_equal(True)
        expect(len(body["keys"])).to_equal(1)
        expect(body["keys"][0]["name"]).to_equal("Phone")
        expect(body["keys"][0]["id"]).to_equal(b64(device.identifier))
        expect(body["keys"][0]["last_used"]).to_equal(None)
        expect(passkeys.count()).to_equal(1)
        # The user the browser was given is the one that is kept.
        expect(passkeys.user_id()).to_equal(options["user"]["id"])

    def test_the_name_of_the_printer_is_the_name_the_browser_shows(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        expect(options["rp"]["name"]).to_equal("Meepearl")
        expect(options["user"]["displayName"]).to_equal("Meepearl")
        with patch("mariner.config.get_printer_display_name", return_value="Saturn"):
            options = self._start(client).get_json()
        expect(options["rp"]["name"]).to_equal("Saturn")
        expect(options["user"]["displayName"]).to_equal("Saturn")

    def test_a_key_already_kept_is_not_made_again(self) -> None:
        client = self._signed_in()
        self._register(client)
        options = self._start(client).get_json()
        expect(len(options["excludeCredentials"])).to_equal(1)
        expect(options["excludeCredentials"][0]["type"]).to_equal("public-key")
        expect(options["excludeCredentials"][0]["id"]).to_equal(
            passkeys.listed()[0]["id"]
        )

    def test_the_user_stays_the_same(self) -> None:
        client = self._signed_in()
        first = self._start(client).get_json()["user"]["id"]
        self._register(client)
        expect(self._start(client).get_json()["user"]["id"]).to_equal(
            passkeys.user_id()
        )
        expect(passkeys.user_id()).to_equal(
            json.loads(state.read(webauthn.KEPT_AS) or b"")["user"]
        )
        expect(len(first)).to_equal(22)

    def test_a_key_that_is_not_the_first_is_refused_when_it_is_the_same(self) -> None:
        client = self._signed_in()
        device = Authenticator()
        self._register(client, device)
        # The same device, which a browser would have refused already.
        again = self._register(client, device)
        expect(again.status_code).to_equal(409)
        expect(again.get_json()["code"]).to_equal("passkey_already_there")
        expect(passkeys.count()).to_equal(1)

    def test_a_name_is_cleaned_and_a_bad_one_refused(self) -> None:
        client = self._signed_in()
        options = self._start(client, name="  Laptop  ").get_json()
        made = Authenticator().create(options["challenge"])
        expect(self._finish(client, made).get_json()["keys"][0]["name"]).to_equal(
            "Laptop"
        )
        for given, expected in (("", "Access key"), ("   ", "Access key")):
            self._register(client, Authenticator("eddsa"), name=given)
            passkeys.remove(passkeys.listed()[-1]["id"])
        for bad in ("x" * 41, "a\nb"):
            refused = self._start(client, name=bad)
            expect(refused.status_code).to_equal(400)
            expect(refused.get_json()["code"]).to_equal("passkey_name_invalid")

    def test_no_name_at_all_is_the_default(self) -> None:
        client = self._signed_in()
        response = self._post(client, "/start", {"current": PASSWORD})
        expect(response.status_code).to_equal(200)
        made = Authenticator().create(response.get_json()["challenge"])
        keys = self._finish(client, made).get_json()["keys"]
        expect(keys[0]["name"]).to_equal("Access key")

    def test_a_name_that_is_not_text_is_malformed(self) -> None:
        client = self._signed_in()
        for bad in (5, ["a"], {"a": 1}, True):
            response = self._start(client, name=bad)
            expect(response.status_code).to_equal(400)
            expect(response.get_json()["code"]).to_equal("malformed")

    def test_the_other_kinds_of_key_are_taken(self) -> None:
        client = self._signed_in()
        for kind in ("es256", "eddsa", "rs256"):
            expect(self._register(client, Authenticator(kind)).status_code).to_equal(
                200
            )
        expect(passkeys.count()).to_equal(3)

    def test_ten_are_the_most_and_it_is_said_at_the_start(self) -> None:
        client = self._signed_in()
        for number in range(passkeys.MAX_KEYS):
            passkeys.add(
                {"id": f"k{number}", "key": "x", "alg": -7, "count": 0}, "K", "u"
            )
        full = self._start(client)
        expect(full.status_code).to_equal(409)
        expect(full.get_json()["code"]).to_equal("passkeys_full")

    def test_the_two_ports_of_the_page_are_both_taken(self) -> None:
        client = self._signed_in()
        expect(self._register(client, origin=f"https://{RP_ID}").status_code).to_equal(
            200
        )

    def test_it_is_written_down_in_the_journal(self) -> None:
        client = self._signed_in()
        self._register(client)
        latest = journal.entries()[0]
        expect(latest["what"]).to_equal("passkey_added")
        expect(latest["from"]).to_equal(LOCAL)
        expect(latest["internet"]).to_equal(False)

    def test_a_refused_one_is_not_in_the_journal(self) -> None:
        client = self._signed_in()
        self._register(client, origin="https://evil.example.org")
        expect([one["what"] for one in journal.entries()]).to_equal(["signed_in"])

    def test_what_is_kept_cannot_be_written(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        made = Authenticator().create(options["challenge"])
        with patch.object(
            state, "write", side_effect=OSError(30, "Read-only")
        ), self.assertLogs("mariner.server.auth", level="ERROR"):
            response = self._finish(client, made)
        expect(response.status_code).to_equal(500)
        expect(response.get_json()["code"]).to_equal("state_not_written")
        expect(passkeys.count()).to_equal(0)
        expect([one["what"] for one in journal.entries()]).to_equal(["signed_in"])


class RefusedAnswersTest(_Setup):
    def _refused(self, client: Any, made: Dict[str, bytes]) -> Any:
        response = self._finish(client, made)
        expect(response.status_code).to_equal(400)
        expect(passkeys.count()).to_equal(0)
        return response.get_json()

    def test_an_answer_made_for_another_origin(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        made = Authenticator().create(
            options["challenge"], origin="https://other.example.org"
        )
        said = self._refused(client, made)
        expect(said["code"].startswith("passkey_")).to_equal(True)
        expect(said["code"]).to_equal("passkey_wrong_origin")
        expect(bool(said["description"])).to_equal(True)

    def test_an_answer_to_another_challenge(self) -> None:
        client = self._signed_in()
        self._start(client)
        made = Authenticator().create(webauthn.new_challenge())
        expect(self._refused(client, made)["code"]).to_equal("passkey_wrong_challenge")

    def test_an_answer_without_the_user_shown(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        made = Authenticator().create(options["challenge"], flags=0x01)
        expect(self._refused(client, made)["code"]).to_equal(
            "passkey_user_not_verified"
        )

    def test_an_answer_made_for_another_name(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        made = Authenticator(rp_id="other.example.org").create(options["challenge"])
        expect(self._refused(client, made)["code"]).to_equal("passkey_wrong_site")

    def test_one_try_for_each_challenge(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        bad = Authenticator().create(options["challenge"], origin="https://x.test")
        self._finish(client, bad)
        good = Authenticator().create(options["challenge"])
        again = self._finish(client, good)
        expect(again.status_code).to_equal(409)
        expect(again.get_json()["code"]).to_equal("passkey_not_started")
        expect(passkeys.count()).to_equal(0)

    def test_the_same_answer_twice(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        made = Authenticator().create(options["challenge"])
        expect(self._finish(client, made).status_code).to_equal(200)
        again = self._finish(client, made)
        expect(again.status_code).to_equal(409)
        expect(again.get_json()["code"]).to_equal("passkey_not_started")
        expect(passkeys.count()).to_equal(1)

    def test_starting_again_replaces_what_was_kept(self) -> None:
        client = self._signed_in()
        first = self._start(client).get_json()
        second = self._start(client).get_json()
        expect(first["challenge"] == second["challenge"]).to_equal(False)
        old = Authenticator().create(first["challenge"])
        # Not the challenge in the session any more.
        expect(self._finish(client, old).get_json()["code"]).to_equal(
            "passkey_wrong_challenge"
        )

    def test_finishing_without_starting(self) -> None:
        client = self._signed_in()
        made = Authenticator().create(webauthn.new_challenge())
        response = self._finish(client, made)
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["code"]).to_equal("passkey_not_started")

    def test_a_key_started_before_the_keys_were_removed_is_not_kept(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        made = Authenticator().create(options["challenge"])
        # What ``meepearl reset-passkeys`` does to the record.
        state.remove(webauthn.KEPT_AS)
        response = self._finish(client, made)
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["code"]).to_equal("passkey_not_started")
        expect(passkeys.count()).to_equal(0)
        expect(state.exists(webauthn.KEPT_AS)).to_equal(False)

    def test_what_was_started_by_another_session_is_not_this_ones(self) -> None:
        client, other = self._signed_in(), self._signed_in()
        options = self._start(client).get_json()
        made = Authenticator().create(options["challenge"])
        expect(self._finish(other, made).get_json()["code"]).to_equal(
            "passkey_not_started"
        )

    def _age(self, client: Any, seconds: int) -> None:
        with self._held(client) as held:
            challenge = held["passkey"]
        name, user, at = passkeys._pending[challenge]
        passkeys._pending[challenge] = (name, user, at - seconds)

    def test_a_copy_of_the_cookie_taken_after_the_start_serves_once(self) -> None:
        # The session is a cookie the browser holds: taking the challenge
        # out of it is nothing to a copy made before. What is being made is
        # kept here, and given once.
        client = self._signed_in()
        options = self._start(client).get_json()
        with self._held(client) as held:
            copied = dict(held)
        made = Authenticator().create(options["challenge"])
        expect(self._finish(client, made).status_code).to_equal(200)

        with self._held(client) as held:
            held.clear()
            held.update(copied)
        again = Authenticator("eddsa").create(options["challenge"])
        response = self._finish(client, again)
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["code"]).to_equal("passkey_not_started")
        expect(passkeys.count()).to_equal(1)

    def test_a_copy_of_the_cookie_of_a_start_that_was_replaced_serves_nothing(
        self,
    ) -> None:
        client = self._signed_in()
        first = self._start(client).get_json()
        with self._held(client) as held:
            copied = dict(held)
        self._start(client)
        with self._held(client) as held:
            held.clear()
            held.update(copied)
        made = Authenticator().create(first["challenge"])
        expect(self._finish(client, made).get_json()["code"]).to_equal(
            "passkey_not_started"
        )

    def test_no_more_than_a_few_are_being_made_at_once(self) -> None:
        clients = [self._signed_in() for _ in range(passkeys.PENDING_AT_MOST + 1)]
        asked = [self._start(client).get_json() for client in clients]
        # The oldest gave way; the others are good yet.
        made = Authenticator().create(asked[0]["challenge"])
        expect(self._finish(clients[0], made).get_json()["code"]).to_equal(
            "passkey_not_started"
        )
        made = Authenticator().create(asked[-1]["challenge"])
        expect(self._finish(clients[-1], made).status_code).to_equal(200)

    def test_two_devices_started_before_any_key_is_kept_are_one_user_s(self) -> None:
        laptop, phone = self._signed_in(), self._signed_in()
        first = self._start(laptop).get_json()
        second = self._start(phone).get_json()
        expect(second["user"]["id"]).to_equal(first["user"]["id"])

    def test_a_challenge_older_than_three_minutes(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        self._age(client, 181)
        made = Authenticator().create(options["challenge"])
        response = self._finish(client, made)
        expect(response.status_code).to_equal(409)
        expect(response.get_json()["code"]).to_equal("passkey_not_started")
        expect(passkeys.count()).to_equal(0)

    def test_the_sentence_of_a_late_registration_follows_the_constant(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        self._age(client, passkeys.CHALLENGE_SECS + 1)
        made = Authenticator().create(options["challenge"])
        said = self._finish(client, made).get_json()["description"]
        expect("more than 3 minutes" in said).to_equal(True)
        expect("five" in said).to_equal(False)
        with patch.object(passkeys, "CHALLENGE_SECS", 120):
            options = self._start(client).get_json()
            self._age(client, 121)
            made = Authenticator().create(options["challenge"])
            said = self._finish(client, made).get_json()["description"]
        expect("more than 2 minutes" in said).to_equal(True)

    def test_the_sentences_say_their_numbers_where_the_page_looks_for_them(
        self,
    ) -> None:
        # The page reads the number out of these two sentences to say it in
        # its own words (frontend/src/lib/errors.ts): reworded without it,
        # the page would fall back on the sentence as it is.
        import re

        client = self._signed_in()
        with patch.object(passkeys, "MAX_KEYS", 0):
            full = self._start(client).get_json()
        expect(full["code"]).to_equal("passkeys_full")
        expect(re.search(r"(\d+) access keys", full["description"]) is None).to_equal(
            False
        )
        named = self._start(client, name="x" * (passkeys.NAME_AT_MOST + 1)).get_json()
        expect(named["code"]).to_equal("passkey_name_invalid")
        found = re.search(r"at most (\d+) characters", named["description"])
        expect(found is None).to_equal(False)
        expect(found.group(1)).to_equal(str(passkeys.NAME_AT_MOST))  # type: ignore

    def test_a_challenge_of_just_under_three_minutes_is_good(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        self._age(client, 179)
        made = Authenticator().create(options["challenge"])
        expect(self._finish(client, made).status_code).to_equal(200)

    def test_what_is_kept_in_the_session_is_not_taken_on_trust(self) -> None:
        client = self._signed_in()
        unknown = webauthn.new_challenge()
        for odd in ("text", 5, [], {"challenge": 5, "at": 0}, {}, unknown):
            with self._held(client) as held:
                held["passkey"] = odd
            made = Authenticator().create(webauthn.new_challenge())
            response = self._finish(client, made)
            expect(response.status_code).to_equal(409)
            expect(response.get_json()["code"]).to_equal("passkey_not_started")

    def test_what_an_older_mariner_left_in_the_session_does_not_stop_a_start(
        self,
    ) -> None:
        other = self._signed_in()
        self._start(other)
        client = self._signed_in()
        for odd in (["a"], {"challenge": "x", "at": 0}, 5):
            with self._held(client) as held:
                held["passkey"] = odd
            expect(self._start(client).status_code).to_equal(200)

    def test_what_is_not_base64_is_malformed(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        made = Authenticator().create(options["challenge"])
        for bad in ("not base64 !!", "a+b/c=", "=", "é"):
            self._start(client)
            response = self._post(
                client,
                "/finish",
                {"client": bad, "attestation": b64(made["attestation"])},
            )
            expect(response.status_code).to_equal(400)
            expect(response.get_json()["code"]).to_equal("malformed")

    def test_what_is_not_text_is_malformed(self) -> None:
        client = self._signed_in()
        for body in (
            {"client": 1, "attestation": "AAAA"},
            {"client": "AAAA"},
            {"attestation": "AAAA"},
            {"client": None, "attestation": None},
            {"client": ["AAAA"], "attestation": "AAAA"},
        ):
            self._start(client)
            response = self._post(client, "/finish", body)
            expect(response.status_code).to_equal(400)
            expect(response.get_json()["code"]).to_equal("malformed")

    def test_a_body_that_is_not_an_object_is_malformed(self) -> None:
        client = self._signed_in()
        for body in ([], "text", 5, None):
            self._start(client)
            response = self._post(client, "/finish", body)
            expect(response.status_code).to_equal(400)
            expect(response.get_json()["code"]).to_equal("malformed")

    def test_what_is_too_long_is_malformed_and_not_read(self) -> None:
        client = self._signed_in()
        self._start(client)
        with patch("mariner.webauthn.registered") as read:
            response = self._post(
                client, "/finish", {"client": "A" * 100_001, "attestation": "AAAA"}
            )
        expect(response.status_code).to_equal(400)
        expect(response.get_json()["code"]).to_equal("malformed")
        expect(read.called).to_equal(False)

    def test_just_what_is_allowed_is_read(self) -> None:
        client = self._signed_in()
        self._start(client)
        with patch(
            "mariner.webauthn.registered",
            side_effect=webauthn.Refused("malformed", "nope"),
        ) as read:
            response = self._post(
                client, "/finish", {"client": "A" * 100_000, "attestation": "AAAA"}
            )
        expect(read.called).to_equal(True)
        expect(response.get_json()["code"]).to_equal("passkey_malformed")

    def test_a_malformed_try_uses_up_the_challenge_too(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        self._post(client, "/finish", {"client": 1, "attestation": 2})
        made = Authenticator().create(options["challenge"])
        expect(self._finish(client, made).get_json()["code"]).to_equal(
            "passkey_not_started"
        )


class WhoMayTest(_Setup):
    def test_not_signed_in_nothing_is_answered(self) -> None:
        client = self._from(LOCAL)
        for answer in (
            self._get(client),
            self._start(client),
            self._post(client, "/finish", {"client": "a", "attestation": "b"}),
            self._post(client, "/remove", {"current": PASSWORD, "id": "x"}),
        ):
            expect(answer.status_code).to_equal(401)
            expect(answer.get_json()["code"]).to_equal("login_required")

    def test_with_no_password_it_says_so(self) -> None:
        auth.clear_password()
        response = self._get(self._from(LOCAL))
        expect(response.status_code).to_equal(401)
        expect(response.get_json()["code"]).to_equal("password_not_set")

    def test_when_what_is_kept_is_out_of_reach_it_is_shut(self) -> None:
        client = self._signed_in()
        with patch.object(auth, "out_of_reach", return_value=True):
            for answer in (self._get(client), self._start(client)):
                expect(answer.status_code).to_equal(503)

    def test_nothing_is_started_by_a_page_that_is_signed_out(self) -> None:
        client = self._signed_in()
        client.post("/api/auth/logout", json={}, headers=self._at(client))
        expect(self._start(client).status_code).to_equal(401)

    def test_a_token_is_asked_for_as_for_the_other_posts(self) -> None:
        client = self._signed_in()
        with patch.dict(self.application.config, {"WTF_CSRF_ENABLED": True}):
            response = self._start(client)
        expect(response.status_code).to_equal(400)
        expect(response.get_json()["code"] != "wrong_password").to_equal(True)
        expect(passkeys.count()).to_equal(0)

    def test_without_a_public_name_there_is_nothing_to_make(self) -> None:
        # Opened at a name Meepearl answers to all the same.
        client = self._signed_in(host="localhost")
        with patch("mariner.config.get_public_name", return_value=None):
            for answer in (
                self._post(client, "/start", {"current": PASSWORD}),
                self._post(client, "/finish", {"client": "a", "attestation": "b"}),
            ):
                expect(answer.status_code).to_equal(409)
                expect(answer.get_json()["code"]).to_equal("passkeys_unavailable")
                expect(answer.get_json()["description"]).to_equal(
                    "Access keys need a public name for Meepearl, written like "
                    "printer.example.org: no https://, no port, and not a "
                    "number such as 192.168.1.20. Set public_name under "
                    "[internet] in its configuration, then restart Meepearl."
                )
                # The configuration is read once, at start.
                expect("restart Meepearl" in answer.get_json()["description"]).to_equal(
                    True
                )
            listed = self._get(client)
        expect(listed.status_code).to_equal(200)
        expect(listed.get_json()["possible"]).to_equal(False)

    def test_opened_at_the_address_nothing_is_made(self) -> None:
        for host in ("192.168.1.20:5443", "192.168.1.20", "localhost"):
            client = self._signed_in(host=host)
            response = self._start(client)
            expect(response.status_code).to_equal(409)
            body = response.get_json()
            expect(body["code"]).to_equal("passkeys_not_here")
            # Which says where to go, and how.
            expect(RP_ID in body["description"]).to_equal(True)
            expect("HTTPS" in body["description"]).to_equal(True)
            response = self._post(
                client, "/finish", {"client": "a", "attestation": "b"}
            )
            expect(response.get_json()["code"]).to_equal("passkeys_not_here")

    def test_not_here_does_not_use_up_a_challenge(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        with patch("mariner.server.passkeys.usable_here", return_value=False):
            refused = self._post(client, "/finish", {"client": "a", "attestation": "b"})
        expect(refused.get_json()["code"]).to_equal("passkeys_not_here")
        made = Authenticator().create(options["challenge"])
        expect(self._finish(client, made).status_code).to_equal(200)

    def test_the_name_may_come_with_its_port_or_in_capitals(self) -> None:
        for host in (f"{RP_ID}:5443", RP_ID.upper(), f"{RP_ID}."):
            client = self._signed_in(host=host)
            expect(self._start(client).status_code).to_equal(200)

    def test_from_the_internet_with_the_code_it_is_allowed(self) -> None:
        client = self._signed_in(INTERNET)
        expect(self._register(client).status_code).to_equal(200)
        listed = self._get(client)
        expect(len(listed.get_json()["keys"])).to_equal(1)
        key = listed.get_json()["keys"][0]["id"]
        removed = self._post(client, "/remove", {"current": PASSWORD, "id": key})
        expect(removed.status_code).to_equal(200)
        expect(passkeys.count()).to_equal(0)
        what = [one["what"] for one in journal.entries()]
        expect(what[:2]).to_equal(["passkey_removed", "passkey_added"])
        expect(journal.entries()[0]["internet"]).to_equal(True)

    def test_from_the_internet_without_the_code_it_is_not(self) -> None:
        # A session of home, taken from outside.
        client = self._signed_in(LOCAL)
        client.environ_base["REMOTE_ADDR"] = INTERNET
        for answer in (self._get(client), self._start(client)):
            expect(answer.status_code).to_equal(401)
        expect(passkeys.count()).to_equal(0)

    def test_the_code_done_away_with_ends_it(self) -> None:
        client = self._signed_in(INTERNET)
        auth.remove_code()
        expect(self._start(client).status_code).to_equal(401)


class PasswordAskedTest(_Setup):
    def test_a_wrong_passphrase_at_the_start(self) -> None:
        client = self._signed_in()
        response = self._start(client, current="not the one at all")
        expect(response.status_code).to_equal(401)
        expect(response.get_json()["code"]).to_equal("wrong_password")
        with self._held(client) as held:
            expect("passkey" in held).to_equal(False)

    def test_none_given_at_the_start(self) -> None:
        client = self._signed_in()
        for body in ({}, {"name": "x"}, {"current": 5}, [], "text"):
            response = self._post(client, "/start", body)
            expect(response.status_code).to_equal(400)
            expect(response.get_json()["code"]).to_equal("password_missing")

    def test_it_counts_as_the_code_routes_count_it(self) -> None:
        client = self._signed_in()
        # Three are free; then the wait grows.
        for _ in range(3):
            expect(self._start(client, current="wrong one").status_code).to_equal(401)
        waiting = self._start(client, current="wrong one")
        expect(waiting.status_code).to_equal(429)
        expect(waiting.get_json()["code"]).to_equal("too_many_attempts")
        # Even the right one waits, as it does for the code's removal.
        expect(self._start(client).status_code).to_equal(429)
        expect(
            client.post(
                "/api/auth/code/remove",
                json={"current": PASSWORD},
                headers=self._at(client),
            ).status_code
        ).to_equal(429)

    def test_one_count_for_all_the_ways_of_asking_the_password(self) -> None:
        client = self._signed_in()
        for _ in range(2):
            self._start(client, current="wrong one")
        client.post(
            "/api/auth/code/remove",
            json={"current": "wrong one"},
            headers=self._at(client),
        )
        expect(self._start(client, current="wrong one").status_code).to_equal(429)

    def test_the_right_one_clears_the_count(self) -> None:
        client = self._signed_in()
        for _ in range(2):
            self._start(client, current="wrong one")
        expect(self._start(client).status_code).to_equal(200)
        for _ in range(3):
            expect(self._start(client, current="wrong one").status_code).to_equal(401)

    def test_a_wrong_passphrase_is_not_a_sign_in_of_the_journal(self) -> None:
        client = self._signed_in()
        self._start(client, current="wrong one")
        expect([one["what"] for one in journal.entries()]).to_equal(["signed_in"])

    def test_the_finish_does_not_ask_for_it_again(self) -> None:
        client = self._signed_in()
        options = self._start(client).get_json()
        made = Authenticator().create(options["challenge"])
        expect(self._finish(client, made).status_code).to_equal(200)


class ListTest(_Setup):
    def test_the_list_at_first(self) -> None:
        client = self._signed_in()
        response = self._get(client)
        expect(response.status_code).to_equal(200)
        expect(response.get_json()).to_equal(
            {
                "possible": True,
                "usable_here": True,
                "public_name": RP_ID,
                "address": f"https://{RP_ID}",
                "keys": [],
                "only_from_internet": False,
                "most": passkeys.MAX_KEYS,
                "name_at_most": passkeys.NAME_AT_MOST,
            }
        )

    def test_the_list_says_the_limits_the_page_uses(self) -> None:
        client = self._signed_in()
        body = self._get(client).get_json()
        expect(body["most"]).to_equal(10)
        expect(body["name_at_most"]).to_equal(40)
        with patch.object(passkeys, "MAX_KEYS", 3), patch.object(
            passkeys, "NAME_AT_MOST", 12
        ):
            body = self._get(client).get_json()
        expect(body["most"]).to_equal(3)
        expect(body["name_at_most"]).to_equal(12)

    def test_the_address_to_open_names_the_port_the_router_listens_on(self) -> None:
        client = self._signed_in(host="192.168.1.20:5443")
        with patch("mariner.config.get_public_port", return_value=8443):
            body = self._get(client).get_json()
        expect(body["address"]).to_equal(f"https://{RP_ID}:8443")

    def test_the_list_without_a_public_name(self) -> None:
        client = self._signed_in(host="localhost")
        with patch("mariner.config.get_public_name", return_value=None):
            response = self._get(client)
        expect(response.get_json()).to_equal(
            {
                "possible": False,
                "usable_here": False,
                "public_name": None,
                "address": None,
                "keys": [],
                "only_from_internet": False,
                "most": passkeys.MAX_KEYS,
                "name_at_most": passkeys.NAME_AT_MOST,
            }
        )

    def test_keys_are_listed_from_where_none_can_be_made(self) -> None:
        self._register(self._signed_in())
        response = self._get(self._signed_in(host="192.168.1.20:5443"))
        expect(response.status_code).to_equal(200)
        body = response.get_json()
        expect(body["usable_here"]).to_equal(False)
        expect(body["possible"]).to_equal(True)
        expect(len(body["keys"])).to_equal(1)

    def test_what_checks_a_signature_is_never_given(self) -> None:
        client = self._signed_in()
        self._register(client)
        raw = self._get(client).get_data(as_text=True)
        kept = json.loads(state.read(webauthn.KEPT_AS) or b"")
        for secret in (kept["keys"][0]["key"], kept["user"]):
            expect(secret in raw).to_equal(False)
        key = self._get(client).get_json()["keys"][0]
        expect(sorted(key)).to_equal(["created", "id", "last_used", "name"])
        expect(isinstance(key["created"], int)).to_equal(True)

    def test_the_order_is_the_order_they_were_made_in(self) -> None:
        client = self._signed_in()
        for kind, name in (("es256", "First"), ("eddsa", "Second"), ("rs256", "Third")):
            self._register(client, Authenticator(kind), name=name)
        names = [one["name"] for one in self._get(client).get_json()["keys"]]
        expect(names).to_equal(["First", "Second", "Third"])

    def test_a_record_that_cannot_be_read_is_an_empty_list(self) -> None:
        client = self._signed_in()
        state.write(webauthn.KEPT_AS, b"{")
        response = self._get(client)
        expect(response.status_code).to_equal(200)
        expect(response.get_json()["keys"]).to_equal([])


class RemoveTest(_Setup):
    def _one(self, client: Any) -> str:
        self._register(client)
        return str(passkeys.listed()[0]["id"])

    def test_a_key_is_removed_with_the_passphrase(self) -> None:
        client = self._signed_in()
        identifier = self._one(client)
        response = self._post(
            client, "/remove", {"current": PASSWORD, "id": identifier}
        )
        expect(response.status_code).to_equal(200)
        expect(response.get_json()).to_equal({"success": True, "keys": []})
        expect(passkeys.count()).to_equal(0)

    def test_the_others_are_kept_and_given(self) -> None:
        client = self._signed_in()
        self._register(client, Authenticator("es256"), name="A")
        self._register(client, Authenticator("eddsa"), name="B")
        first = passkeys.listed()[0]["id"]
        response = self._post(client, "/remove", {"current": PASSWORD, "id": first})
        expect([one["name"] for one in response.get_json()["keys"]]).to_equal(["B"])

    def test_a_wrong_passphrase_removes_nothing(self) -> None:
        client = self._signed_in()
        identifier = self._one(client)
        response = self._post(client, "/remove", {"current": "no", "id": identifier})
        expect(response.status_code).to_equal(401)
        expect(response.get_json()["code"]).to_equal("wrong_password")
        expect(passkeys.count()).to_equal(1)

    def test_a_key_that_is_not_kept(self) -> None:
        client = self._signed_in()
        self._one(client)
        response = self._post(client, "/remove", {"current": PASSWORD, "id": "nobody"})
        expect(response.status_code).to_equal(404)
        expect(response.get_json()["code"]).to_equal("passkey_not_found")
        expect(passkeys.count()).to_equal(1)

    def test_an_identifier_that_is_not_text(self) -> None:
        client = self._signed_in()
        self._one(client)
        for body in ({"current": PASSWORD}, {"current": PASSWORD, "id": 5}):
            response = self._post(client, "/remove", body)
            expect(response.status_code).to_equal(400)
            expect(response.get_json()["code"]).to_equal("malformed")
        expect(passkeys.count()).to_equal(1)

    def test_no_passphrase_is_a_malformed_request(self) -> None:
        client = self._signed_in()
        identifier = self._one(client)
        for body in ({"id": identifier}, [], "x", None):
            response = self._post(client, "/remove", body)
            expect(response.status_code).to_equal(400)
            expect(response.get_json()["code"]).to_equal("password_missing")
        expect(passkeys.count()).to_equal(1)

    def test_it_can_be_done_from_where_none_can_be_made(self) -> None:
        # A lost phone is put out of the page from the address at home.
        identifier = self._one(self._signed_in())
        at_home = self._signed_in(host="192.168.1.20")
        response = self._post(
            at_home, "/remove", {"current": PASSWORD, "id": identifier}
        )
        expect(response.status_code).to_equal(200)

    def test_it_can_be_done_when_the_public_name_is_gone(self) -> None:
        identifier = self._one(self._signed_in())
        client = self._signed_in(host="localhost")
        with patch("mariner.config.get_public_name", return_value=None):
            response = self._post(
                client, "/remove", {"current": PASSWORD, "id": identifier}
            )
        expect(response.status_code).to_equal(200)

    def test_it_is_in_the_journal(self) -> None:
        client = self._signed_in()
        identifier = self._one(client)
        self._post(client, "/remove", {"current": PASSWORD, "id": identifier})
        latest = journal.entries()[0]
        expect(latest["what"]).to_equal("passkey_removed")
        expect(latest["from"]).to_equal(LOCAL)

    def test_what_is_kept_cannot_be_written(self) -> None:
        client = self._signed_in()
        identifier = self._one(client)
        with patch.object(
            state, "write", side_effect=OSError(30, "Read-only")
        ), self.assertLogs("mariner.server.auth", level="ERROR"):
            response = self._post(
                client, "/remove", {"current": PASSWORD, "id": identifier}
            )
        expect(response.status_code).to_equal(500)
        expect(response.get_json()["code"]).to_equal("state_not_written")
        expect(passkeys.count()).to_equal(1)
        expect(journal.entries()[0]["what"]).to_equal("passkey_added")


class StateTest(_Setup):
    def _state(self, client: Any, host: str) -> Any:
        return client.get("/api/auth/state", headers={"Host": host}).get_json()

    def test_the_page_is_told_how_many_and_whether_it_is_the_place(self) -> None:
        client = self._from(LOCAL)
        told = self._state(client, RP_ID)
        # Whether any is kept, not how many: it is told to who is not signed in.
        expect(told["passkeys_set"]).to_equal(False)
        expect("passkeys" in told).to_equal(False)
        expect(told["passkeys_here"]).to_equal(True)
        told = client.get(
            "/api/auth/state", headers={"Host": "192.168.1.20"}
        ).get_json()
        expect(told["passkeys_here"]).to_equal(False)

    def test_the_count_follows_the_keys(self) -> None:
        client = self._signed_in()
        self._register(client)
        expect(self._state(client, RP_ID)["passkeys_set"]).to_equal(True)

    def test_without_a_public_name_it_is_not_here(self) -> None:
        with patch("mariner.config.get_public_name", return_value=None):
            told = self._state(self._from(LOCAL), "localhost")
        expect(told["passkeys_here"]).to_equal(False)

    def test_the_new_events_can_be_noted(self) -> None:
        for what in ("passkey_added", "passkey_removed"):
            expect(what in journal.WHATS).to_equal(True)


class ReadFailsAtEachStepTest(_Setup):
    """Whichever read of the password or of the keys fails, a route says
    "unavailable" (or what it says anyway), and never that something was
    not kept or an error page."""

    FILES: Tuple[str, str] = (passwords.KEPT_AS, webauthn.KEPT_AS)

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

    def test_removing_a_key(self) -> None:
        client = self._signed_in()

        def prepare() -> None:
            state.remove(webauthn.KEPT_AS)
            passkeys.add(
                {"id": "one", "key": "x", "alg": -7, "count": 0}, "Phone", "handle"
            )

        self._at_each_read(
            prepare,
            lambda: self._post(client, "/remove", {"current": PASSWORD, "id": "one"}),
        )

    def test_a_key_removed_is_answered_so_whichever_read_fails(self) -> None:
        client = self._signed_in()
        fired = 0
        for k in range(1, 40):
            state.remove(webauthn.KEPT_AS)
            for name in ("one", "two"):
                passkeys.add(
                    {"id": name, "key": "x", "alg": -7, "count": 0}, name, "handle"
                )
            fault = FailingAtRead(k, [webauthn.KEPT_AS])
            with patch("os.open", side_effect=fault.around(os.open)):
                with patch("os.lstat", side_effect=fault.around(os.lstat)):
                    answered = self._post(
                        client, "/remove", {"current": PASSWORD, "id": "one"}
                    )
            if not fault.fired:
                break
            fired += 1
            ids = [one["id"] for one in passkeys.listed()]
            with self.subTest(read=k):
                if "one" not in ids:
                    # Removed: said so, with the keys that are left.
                    expect(answered.status_code).to_equal(200)
                    expect([one["id"] for one in answered.get_json()["keys"]]).to_equal(
                        ["two"]
                    )
        expect(fired > 0).to_equal(True)

    def test_asking_what_to_sign_to_sign_in(self) -> None:
        client = self._from(LOCAL)
        client.page_host = RP_ID
        self._at_each_read(
            lambda: auth.forget_attempts(),
            lambda: self._post(client, "/signin/start", {}),
        )


class TurningOnlyKeysOnReadFailsTest(_Setup):
    """Turning "only keys from the Internet" on, whichever read fails: once
    it is on, the answer is never a refusal."""

    def test_it_is_never_answered_as_not_done_once_it_is_on(self) -> None:
        client = self._signed_in()
        _set_up()
        fired = 0
        for k in range(1, 60):
            state.remove(passkeys.ONLY_AS)
            state.remove(webauthn.KEPT_AS)
            passkeys.add(
                {"id": "one", "key": "x", "alg": -7, "count": 0}, "Phone", "handle"
            )
            fault = FailingAtRead(k, under=state.directory())
            with patch("os.open", side_effect=fault.around(os.open)):
                with patch("os.lstat", side_effect=fault.around(os.lstat)):
                    answered = self._post(
                        client, "/only", {"current": PASSWORD, "on": True}
                    )
            if not fault.fired:
                break
            fired += 1
            on = (Path(state.directory()) / passkeys.ONLY_AS).exists()
            with self.subTest(read=k):
                expect(on and answered.status_code in (500, 503)).to_equal(False)
                if on:
                    body = answered.get_json()
                    expect(body["only_from_internet"]).to_equal(True)
                    expect([one["id"] for one in body["keys"]]).to_equal(["one"])
        expect(fired > 0).to_equal(True)

    def test_it_is_never_answered_as_not_done_once_it_is_off(self) -> None:
        client = self._signed_in()
        _set_up()
        fired = 0
        for k in range(1, 60):
            state.remove(webauthn.KEPT_AS)
            passkeys.add(
                {"id": "one", "key": "x", "alg": -7, "count": 0}, "Phone", "handle"
            )
            passkeys.set_only(True)
            fault = FailingAtRead(k, under=state.directory())
            with patch("os.open", side_effect=fault.around(os.open)):
                with patch("os.lstat", side_effect=fault.around(os.lstat)):
                    answered = self._post(
                        client, "/only", {"current": PASSWORD, "on": False}
                    )
            if not fault.fired:
                break
            fired += 1
            off = not (Path(state.directory()) / passkeys.ONLY_AS).exists()
            with self.subTest(read=k):
                expect(off and answered.status_code in (500, 503)).to_equal(False)
                if off:
                    body = answered.get_json()
                    expect(body["only_from_internet"]).to_equal(False)
                    expect([one["id"] for one in body["keys"]]).to_equal(["one"])
        expect(fired > 0).to_equal(True)
