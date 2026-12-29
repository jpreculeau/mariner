"""Whether the public name is ready for access keys."""

import socket
import threading
from typing import Any, List, Optional
from unittest.mock import MagicMock, patch

from pyexpect import expect

from mariner.internet_check import Handshake
from mariner.server import public_name
from mariner.tests.authenticator import RP_ID
from mariner.tests.test_auth_passkeys import _Setup

HERE = "192.168.1.20"


class PublicNameTest(_Setup):
    # pyre-ignore[13]: set by _asked, which each test calls first
    greeted: MagicMock

    def _asked(
        self,
        found: Any = (HERE,),
        shown: Handshake = Handshake("trusted", 1800000000.0),
        client: Optional[Any] = None,
    ) -> Any:
        side_effect = found if callable(found) else None
        with patch(
            "mariner.internet_check.real_resolve",
            side_effect=side_effect or [list(found)],
        ), patch(
            "mariner.internet_check.real_handshake", return_value=shown
        ) as greeted, patch(
            "mariner.server.certificate.addresses", return_value=[HERE]
        ):
            answered = self._get(client or self._signed_in(), "/name")
            self.greeted = greeted
        return answered

    def test_a_name_that_is_ready(self) -> None:
        expect(self._asked().get_json()).to_equal(
            {
                "name": RP_ID,
                "at_home": f"https://{RP_ID}:5443",
                "leads": "here",
                "this_computer": HERE,
                "certificate": "trusted",
                "certificate_ends": 1800000000.0,
            }
        )
        # Asked of itself, never of what the name leads to.
        self.greeted.assert_called_once_with("127.0.0.1", 5443, RP_ID)

    def test_where_the_name_leads(self) -> None:
        def fails(code: int) -> Any:
            def look(name: str) -> List[str]:
                raise socket.gaierror(code, "no")

            return look

        for found, leads in (
            (["203.0.113.9"], "elsewhere"),
            (["203.0.113.9", HERE], "here"),
            (["127.0.1.1"], None),
            (fails(socket.EAI_NONAME), "nowhere"),
            (fails(socket.EAI_AGAIN), None),
        ):
            with self.subTest(leads=leads, found=found):
                expect(self._asked(found).get_json()["leads"]).to_equal(leads)

    def test_a_slow_answer_is_not_waited_for_nor_asked_twice(self) -> None:
        go: threading.Event = threading.Event()
        asked: List[str] = []

        def slow(name: str) -> List[str]:
            asked.append(name)
            go.wait(5)
            return [HERE]

        self.addCleanup(go.set)
        client = self._signed_in()
        with patch.object(public_name, "_WAITS_SECS", 0.05):
            for _ in range(2):
                expect(self._asked(slow, client=client).get_json()["leads"]).to_equal(
                    None
                )
        expect(asked).to_equal([RP_ID])
        go.set()
        with public_name._looking:
            pass

    def test_without_a_name_nothing_is_looked_at(self) -> None:
        client = self._signed_in(host=HERE)
        with patch("mariner.config.get_public_name", return_value=None):
            expect(self._asked(client=client).get_json()).to_equal({"name": None})
        expect(self.greeted.called).to_equal(False)

    def test_only_for_who_is_signed_in(self) -> None:
        answered = self._asked(client=self._from(HERE))
        expect(answered.status_code).to_equal(401)
        expect(self.greeted.called).to_equal(False)


class ClosedTest(_Setup):
    def test_a_public_name_alone_opens_nothing(self) -> None:
        """Set for access keys at home, it does not make a stranger local."""
        for path in ("/api/print_status", "/api/settings", "/api/auth/passkeys/name"):
            for host in (RP_ID, RP_ID + ":5443"):
                with self.subTest(path=path, host=host):
                    answered = self._from("203.0.113.5").get(
                        path, headers={"Host": host}
                    )
                    expect(answered.status_code).to_equal(401)
