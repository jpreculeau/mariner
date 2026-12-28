"""`mariner check-internet`: every outside thing is a fake here.

Nothing opens a socket, resolves a name, or runs systemctl or nft: the
module is given functions, and the tests give it fakes (some of which raise
on anything they were not told to expect).
"""

import inspect
import os
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union
from unittest import TestCase
from unittest.mock import patch

from mariner import cli, internet_check, passwords, totp, webauthn
from mariner.internet_check import (
    OK,
    TODO,
    UNKNOWN,
    Handshake,
    Result,
    Surroundings,
)

NOW = 1_800_000_000.0
DAY = 86400.0
NAME = "printer.example.org"
GLOBAL_V6 = "2a01:e0a:1:2::5"
OTHER_V6 = "2a01:e0a:9::9"


class Fakes:
    """A healthy installation, to be spoiled one thing at a time."""

    def __init__(self) -> None:
        self.state: Optional[str] = "/state"
        self.held: Union[Set[str], Exception] = {passwords.KEPT_AS, totp.KEPT_AS}
        self.journal: Optional[List[Dict[str, Any]]] = []
        self.name: Optional[str] = NAME
        self.https = True
        self.drop_in = False
        self.listening = True
        self.handshake = Handshake("trusted", NOW + 60 * DAY)
        self.resolves: Any = ["93.184.216.34"]
        self.own: List[str] = ["fe80::1", "192.168.1.5"]
        self.commands: Dict[Tuple[str, ...], Any] = {
            ("systemctl", "is-enabled", "mariner3d-firewall.service"): (0, "enabled"),
            ("systemctl", "is-active", "mariner3d-firewall-undo.timer"): (
                3,
                "inactive",
            ),
            ("nft", "list", "table", "inet", "mariner3d"): (0, "table inet mariner3d"),
            ("systemctl", "is-enabled", "mariner3d-acme-renew.timer"): (0, "enabled"),
        }
        self.asked: List[Any] = []

    def surroundings(self) -> Surroundings:
        def connect(host: str, port: int) -> None:
            self.asked.append(("connect", host, port))
            if not self.listening:
                raise ConnectionRefusedError("no")

        def handshake(host: str, port: int, name: str) -> Handshake:
            self.asked.append(("handshake", host, port, name))
            return self.handshake

        def resolve(name: str) -> List[str]:
            self.asked.append(("resolve", name))
            if isinstance(self.resolves, Exception):
                raise self.resolves
            return list(self.resolves)

        def run(command: List[str]) -> Tuple[int, str]:
            self.asked.append(("run", tuple(command)))
            answer = self.commands.get(tuple(command))
            if isinstance(answer, Exception):
                raise answer
            if answer is None:
                raise FileNotFoundError(command[0])
            return answer

        def holds(folder: str, name: str) -> bool:
            self.asked.append(("holds", folder, name))
            held = self.held
            if isinstance(held, Exception):
                raise held
            return name in held

        def journal(folder: str) -> Optional[List[Dict[str, Any]]]:
            self.asked.append(("journal", folder))
            return self.journal

        return Surroundings(
            public_name=self.name,
            public_port=443,
            https_port=5443,
            https_enabled=self.https,
            drop_ins="/etc/mariner/config.d",
            state_folder=self.state,
            exists=lambda path: self.drop_in
            and path == "/etc/mariner/config.d/50-certificate.toml",
            connect=connect,
            handshake=handshake,
            resolve=resolve,
            own_addresses=lambda: self.own,
            run=run,
            now=lambda: NOW,
            holds=holds,
            read_journal=journal,
        )

    def command(self, *words: str, answer: Any) -> None:
        self.commands[tuple(words)] = answer


def first(results: List[Result]) -> Result:
    assert len(results) == 1, results
    return results[0]


def says(result: Result) -> str:
    return " ".join(result.lines)


class SettingsTest(TestCase):
    def test_a_name_that_is_set_is_ok_with_both_ports(self) -> None:
        results = internet_check.check_settings(Fakes().surroundings())
        self.assertEqual([r.status for r in results], [OK, OK])
        text = " ".join(says(r) for r in results)
        for needle in (NAME, "5443", "443"):
            self.assertIn(needle, text)

    def test_a_name_that_is_not_set_is_to_do_and_says_what_to_write_and_where(
        self,
    ) -> None:
        fakes = Fakes()
        fakes.name = None
        result = internet_check.check_settings(fakes.surroundings())[0]
        self.assertEqual(result.status, TODO)
        text = says(result)
        for needle in ("public_name", "[internet]", "/etc/mariner/config.d"):
            self.assertIn(needle, text)

    def test_https_that_is_off_is_to_do(self) -> None:
        fakes = Fakes()
        fakes.https = False
        results = internet_check.check_settings(fakes.surroundings())
        self.assertEqual(results[1].status, TODO)
        self.assertIn("HTTPS", says(results[1]))


class AnswersHereTest(TestCase):
    def test_a_connection_that_works_is_ok(self) -> None:
        fakes = Fakes()
        result = first(internet_check.check_it_answers(fakes.surroundings()))
        self.assertEqual(result.status, OK)
        self.assertIn(("connect", "127.0.0.1", 5443), fakes.asked)

    def test_a_connection_that_is_refused_is_to_do_with_the_command(self) -> None:
        fakes = Fakes()
        fakes.listening = False
        result = first(internet_check.check_it_answers(fakes.surroundings()))
        self.assertEqual(result.status, TODO)
        self.assertIn("sudo systemctl status mariner3d.service", says(result))

    def test_with_https_off_nothing_is_tried_on_the_https_port(self) -> None:
        fakes = Fakes()
        fakes.https = False
        result = first(internet_check.check_it_answers(fakes.surroundings()))
        self.assertEqual(result.status, UNKNOWN)
        self.assertEqual(fakes.asked, [])


class CertificateTest(TestCase):
    def check(self, fakes: Fakes, answers: bool = True) -> Result:
        return first(internet_check.check_certificate(fakes.surroundings(), answers))

    def test_a_trusted_certificate_is_ok_with_the_days_left(self) -> None:
        fakes = Fakes()
        result = self.check(fakes)
        self.assertEqual(result.status, OK)
        self.assertIn("60 days", says(result))
        self.assertIn(("handshake", "127.0.0.1", 5443, NAME), fakes.asked)

    def test_a_certificate_with_fewer_than_15_days_left_is_to_do(self) -> None:
        fakes = Fakes()
        fakes.handshake = Handshake("trusted", NOW + 14 * DAY + 100)
        result = self.check(fakes)
        self.assertEqual(result.status, TODO)
        self.assertIn("14 days", says(result))
        self.assertIn("renewal", says(result))

    def test_a_certificate_with_exactly_15_days_left_is_ok(self) -> None:
        fakes = Fakes()
        fakes.handshake = Handshake("trusted", NOW + 15 * DAY)
        self.assertEqual(self.check(fakes).status, OK)

    def test_a_certificate_that_is_not_trusted_names_the_setup_command(self) -> None:
        fakes = Fakes()
        fakes.handshake = Handshake("untrusted", None)
        result = self.check(fakes)
        self.assertEqual(result.status, TODO)
        self.assertIn(
            f"sudo mariner3d-setup-pi --only certificate --domain {NAME}",
            says(result),
        )

    def test_a_handshake_that_cannot_be_made_is_cannot_tell(self) -> None:
        fakes = Fakes()
        fakes.handshake = Handshake("unreachable", None)
        self.assertEqual(self.check(fakes).status, UNKNOWN)

    def test_without_a_name_it_is_cannot_tell_and_nothing_is_tried(self) -> None:
        fakes = Fakes()
        fakes.name = None
        self.assertEqual(self.check(fakes).status, UNKNOWN)
        self.assertEqual(fakes.asked, [])

    def test_when_mariner_does_not_answer_it_is_cannot_tell(self) -> None:
        fakes = Fakes()
        self.assertEqual(self.check(fakes, answers=False).status, UNKNOWN)
        self.assertEqual(fakes.asked, [])


class RenewalTest(TestCase):
    def test_without_the_drop_in_there_is_nothing_to_say(self) -> None:
        fakes = Fakes()
        self.assertEqual(internet_check.check_renewal(fakes.surroundings()), [])
        self.assertEqual([a for a in fakes.asked if a[0] == "run"], [])

    def test_a_timer_that_is_enabled_is_ok(self) -> None:
        fakes = Fakes()
        fakes.drop_in = True
        result = first(internet_check.check_renewal(fakes.surroundings()))
        self.assertEqual(result.status, OK)

    def test_a_timer_that_is_not_enabled_is_to_do(self) -> None:
        fakes = Fakes()
        fakes.drop_in = True
        fakes.command(
            "systemctl",
            "is-enabled",
            "mariner3d-acme-renew.timer",
            answer=(1, "disabled"),
        )
        result = first(internet_check.check_renewal(fakes.surroundings()))
        self.assertEqual(result.status, TODO)
        self.assertIn("mariner3d-acme-renew.timer", says(result))

    def test_without_systemctl_it_is_cannot_tell(self) -> None:
        fakes = Fakes()
        fakes.drop_in = True
        del fakes.commands[("systemctl", "is-enabled", "mariner3d-acme-renew.timer")]
        result = first(internet_check.check_renewal(fakes.surroundings()))
        self.assertEqual(result.status, UNKNOWN)


class SigningInTest(TestCase):
    def check(self, fakes: Fakes) -> Result:
        return first(internet_check.check_signing_in(fakes.surroundings()))

    def test_a_password_and_a_code_is_ok(self) -> None:
        self.assertEqual(self.check(Fakes()).status, OK)

    def test_a_password_and_an_access_key_is_ok(self) -> None:
        fakes = Fakes()
        fakes.held = {passwords.KEPT_AS, webauthn.KEPT_AS}
        self.assertEqual(self.check(fakes).status, OK)

    def test_a_password_alone_is_to_do_with_set_code(self) -> None:
        fakes = Fakes()
        fakes.held = {passwords.KEPT_AS}
        result = self.check(fakes)
        self.assertEqual(result.status, TODO)
        self.assertIn("sudo mariner set-code", says(result))
        self.assertIn("nobody", says(result))

    def test_a_code_without_a_password_is_to_do_with_set_password(self) -> None:
        fakes = Fakes()
        fakes.held = {totp.KEPT_AS}
        result = self.check(fakes)
        self.assertEqual(result.status, TODO)
        self.assertIn("set-password", says(result))

    def test_no_folder_to_look_in_is_cannot_tell(self) -> None:
        fakes = Fakes()
        fakes.state = None
        self.assertEqual(self.check(fakes).status, UNKNOWN)

    def test_a_folder_this_account_may_not_look_into_says_to_use_sudo(self) -> None:
        fakes = Fakes()
        fakes.held = PermissionError("no")
        result = self.check(fakes)
        self.assertEqual(result.status, UNKNOWN)
        self.assertIn("sudo", says(result))


class NameTest(TestCase):
    def check(self, fakes: Fakes) -> Tuple[List[Result], bool]:
        return internet_check.check_the_name(fakes.surroundings())

    def statuses(self, fakes: Fakes) -> List[str]:
        return [r.status for r in self.check(fakes)[0]]

    def test_a_public_ipv4_address_cannot_be_told_to_be_the_boxs(self) -> None:
        fakes = Fakes()
        results, own = self.check(fakes)
        self.assertEqual([r.status for r in results], [UNKNOWN])
        self.assertIn("mobile data", says(results[0]))
        self.assertFalse(own)

    def test_a_private_address_is_cannot_tell_for_a_local_dns_may_answer_so(
        self,
    ) -> None:
        for address in (
            "192.168.1.20",
            "127.0.1.1",
            "169.254.3.3",
            "fe80::1",
            "fd00::5",
        ):
            fakes = Fakes()
            fakes.resolves = [address]
            results, _ = self.check(fakes)
            self.assertEqual([r.status for r in results], [UNKNOWN], address)
            text = says(results[0])
            for needle in (
                f"{NAME} leads to {address} as seen from this computer",
                "a local DNS",
                "/etc/hosts",
                "mobile data",
                "your router's public address",
            ):
                self.assertIn(needle, text.replace("  ", " "), address)

    def test_a_reserved_range_is_cannot_tell(self) -> None:
        # A local DNS may answer with these, so the check cannot tell.
        for address in ("192.0.0.1", "192.0.0.9", "198.18.0.1", "198.19.255.254"):
            fakes = Fakes()
            fakes.resolves = [address]
            results, _ = self.check(fakes)
            self.assertEqual([r.status for r in results], [UNKNOWN], address)

    def test_an_answer_that_is_not_an_address_is_skipped(self) -> None:
        fakes = Fakes()
        fakes.resolves = ["not-an-address", "93.184.216.34"]
        results, _ = self.check(fakes)
        self.assertEqual([r.status for r in results], [UNKNOWN])
        self.assertIn("93.184.216.34", says(results[0]))

    def test_a_shared_address_of_a_provider_is_to_do(self) -> None:
        fakes = Fakes()
        fakes.resolves = ["100.64.1.2"]
        results, _ = self.check(fakes)
        self.assertEqual([r.status for r in results], [TODO])
        text = says(results[0])
        self.assertIn(f"{NAME} leads to 100.64.1.2, an address a provider", text)
        self.assertIn("a provider shares among its customers", text)
        self.assertIn("cannot be reached from the Internet", text)
        self.assertIn("It must lead to your router's public address.", text)

    def test_a_private_and_a_public_address_give_both_lines_and_no_to_do(self) -> None:
        fakes = Fakes()
        fakes.resolves = ["192.168.1.20", "93.184.216.34"]
        results, _ = self.check(fakes)
        self.assertEqual([r.status for r in results], [UNKNOWN, UNKNOWN])
        self.assertIn("192.168.1.20", says(results[0]))
        self.assertIn("93.184.216.34", says(results[1]))

    def test_a_private_address_does_not_make_the_exit_code_1(self) -> None:
        fakes = Fakes()
        fakes.resolves = ["192.168.1.20"]
        lines: List[str] = []
        code = internet_check.run(fakes.surroundings(), lines.append)
        self.assertEqual(code, 0)
        self.assertFalse(any(line.startswith(TODO) for line in lines))

    def test_a_shared_address_makes_the_exit_code_1(self) -> None:
        fakes = Fakes()
        fakes.resolves = ["100.64.1.2"]
        self.assertEqual(internet_check.run(fakes.surroundings(), lambda _: None), 1)

    def test_a_long_name_with_a_private_address_keeps_to_80_columns(self) -> None:
        fakes = Fakes()
        fakes.name = "a-rather-long-name-for-a-printer.at-home.example.org"
        fakes.resolves = ["fd12:3456:789a::1"]
        results, _ = self.check(fakes)
        for line in results[0].render():
            self.assertLessEqual(len(line), 80, line)
        self.assertIn(fakes.name, says(results[0]))

    def test_a_local_ipv6_address_is_noted_not_blamed(self) -> None:
        fakes = Fakes()
        fakes.resolves = ["93.184.216.34", "fd00::5"]
        self.assertNotIn(TODO, self.statuses(fakes))

    def test_a_global_ipv6_address_that_is_not_this_computers_is_to_do(self) -> None:
        fakes = Fakes()
        fakes.resolves = ["93.184.216.34", OTHER_V6]
        fakes.own = [GLOBAL_V6]
        results, own = self.check(fakes)
        todo = [r for r in results if r.status == TODO]
        self.assertEqual(len(todo), 1)
        self.assertIn("AAAA", says(todo[0]))
        self.assertFalse(own)

    def test_a_global_ipv6_address_that_is_this_computers_is_noted_not_blamed(
        self,
    ) -> None:
        fakes = Fakes()
        fakes.resolves = ["93.184.216.34", GLOBAL_V6]
        fakes.own = [GLOBAL_V6, "fe80::1"]
        results, own = self.check(fakes)
        self.assertNotIn(TODO, [r.status for r in results])
        self.assertTrue(own)

    def test_an_ipv6_address_is_compared_whatever_its_spelling(self) -> None:
        fakes = Fakes()
        fakes.resolves = ["2a01:0e0a:0001:0002:0:0:0:5"]
        fakes.own = ["2A01:E0A:1:2::5%eth0"]
        self.assertTrue(self.check(fakes)[1])

    def test_a_name_that_does_not_resolve_is_to_do(self) -> None:
        fakes = Fakes()
        fakes.resolves = OSError("Name or service not known")
        results, own = self.check(fakes)
        self.assertEqual([r.status for r in results], [TODO])
        self.assertIn(NAME, says(results[0]))
        self.assertFalse(own)

    def test_an_answer_with_no_address_is_to_do(self) -> None:
        fakes = Fakes()
        fakes.resolves = []
        self.assertEqual(self.statuses(fakes), [TODO])

    def test_without_a_name_it_is_cannot_tell_and_nothing_is_looked_up(self) -> None:
        fakes = Fakes()
        fakes.name = None
        results, _ = self.check(fakes)
        self.assertEqual([r.status for r in results], [UNKNOWN])
        self.assertEqual(fakes.asked, [])


class FirewallTest(TestCase):
    def check(self, fakes: Fakes, own_ipv6: bool = False) -> Result:
        return first(internet_check.check_firewall(fakes.surroundings(), own_ipv6))

    def test_enabled_with_its_table_is_ok(self) -> None:
        self.assertEqual(self.check(Fakes()).status, OK)

    def test_ok_says_what_to_run_after_changing_the_settings(self) -> None:
        self.assertEqual(
            self.check(Fakes()).lines,
            (
                "Meepearl's firewall is on and loaded.",
                "After changing Meepearl's settings: "
                "sudo mariner3d-setup-pi --only firewall",
            ),
        )

    def test_enabled_without_its_table_is_to_do_with_restart_and_journal(self) -> None:
        fakes = Fakes()
        fakes.command(
            "nft", "list", "table", "inet", "mariner3d", answer=(1, "No such file")
        )
        result = self.check(fakes)
        self.assertEqual(result.status, TODO)
        for needle in (
            "sudo systemctl restart mariner3d-firewall.service",
            "journalctl -u mariner3d-firewall.service",
        ):
            self.assertIn(needle, says(result))

    def test_a_trial_that_waits_is_to_do_with_the_confirm_command(self) -> None:
        fakes = Fakes()
        fakes.command(
            "systemctl",
            "is-active",
            "mariner3d-firewall-undo.timer",
            answer=(0, "active"),
        )
        result = self.check(fakes)
        self.assertEqual(result.status, TODO)
        self.assertIn("sudo mariner3d-setup-pi --only firewall --confirm", says(result))
        self.assertIn("ssh", says(result))

    def test_no_firewall_and_ipv6_of_this_computer_is_to_do(self) -> None:
        fakes = Fakes()
        fakes.command(
            "systemctl",
            "is-enabled",
            "mariner3d-firewall.service",
            answer=(1, "disabled"),
        )
        result = self.check(fakes, own_ipv6=True)
        self.assertEqual(result.status, TODO)
        self.assertIn("IPv6", says(result))
        self.assertIn("sudo mariner3d-setup-pi --only firewall", says(result))

    def test_no_firewall_without_ipv6_is_cannot_tell_and_says_what_it_guards(
        self,
    ) -> None:
        fakes = Fakes()
        fakes.command(
            "systemctl",
            "is-enabled",
            "mariner3d-firewall.service",
            answer=(1, "disabled"),
        )
        result = self.check(fakes)
        self.assertEqual(result.status, UNKNOWN)
        self.assertIn("sudo mariner3d-setup-pi --only firewall", says(result))

    def test_without_systemctl_it_is_cannot_tell(self) -> None:
        fakes = Fakes()
        fakes.commands.clear()
        self.assertEqual(self.check(fakes).status, UNKNOWN)

    def test_without_nft_it_is_cannot_tell(self) -> None:
        fakes = Fakes()
        del fakes.commands[("nft", "list", "table", "inet", "mariner3d")]
        self.assertEqual(self.check(fakes).status, UNKNOWN)

    def test_nft_refused_to_a_plain_account_is_cannot_tell_with_sudo(self) -> None:
        fakes = Fakes()
        fakes.command(
            "nft",
            "list",
            "table",
            "inet",
            "mariner3d",
            answer=(1, "Operation not permitted (you must be root)"),
        )
        result = self.check(fakes)
        self.assertEqual(result.status, UNKNOWN)
        self.assertIn("sudo", says(result))


class SeenFromTheInternetTest(TestCase):
    def entry(
        self,
        ago: float,
        internet: bool,
        what: str = "wrong_password",
        address: str = "198.51.100.9",
    ) -> Dict[str, Any]:
        return {
            "at": int(NOW - ago),
            "what": what,
            "from": address,
            "internet": internet,
            "n": 1,
        }

    def check(self, fakes: Fakes) -> Result:
        return first(internet_check.check_seen_from_outside(fakes.surroundings()))

    def test_a_recent_wrong_password_seen_as_the_internet_is_ok(self) -> None:
        fakes = Fakes()
        fakes.journal = [self.entry(60, True)]
        result = self.check(fakes)
        self.assertEqual(result.status, OK)
        self.assertIn("198.51.100.9", says(result))

    def test_the_pair_not_local_is_never_split_by_the_wrapping(self) -> None:
        # Whatever the length of the address, the wrapped lines keep the
        # pair together and print plain spaces only.
        for length in range(1, 51):
            fakes = Fakes()
            fakes.journal = [self.entry(60, False, address="2001:db8:" + "a" * length)]
            lines = self.check(fakes).render()
            self.assertTrue(
                any("[internet] not_local" in line for line in lines), (length, lines)
            )
            self.assertFalse(any("\u00a0" in line for line in lines), length)

    def test_a_recent_wrong_password_taken_for_local_is_cannot_tell_with_not_local(
        self,
    ) -> None:
        fakes = Fakes()
        fakes.journal = [self.entry(60, False)]
        result = self.check(fakes)
        self.assertEqual(result.status, UNKNOWN)
        for needle in (
            "a sign-in from 198.51.100.9 was taken for local. If that was your",
            "the router passes connections on under its own",
            "not_local",
            "When the Internet looks local",
        ):
            self.assertIn(needle, says(result))

    def test_one_from_the_internet_wins_over_a_newer_local_one(self) -> None:
        fakes = Fakes()
        fakes.journal = [
            self.entry(600, True, address="203.0.113.7"),
            self.entry(300, True, address="198.51.100.8"),
            self.entry(30, False, address="192.168.1.9"),
        ]
        result = self.check(fakes)
        self.assertEqual(result.status, OK)
        self.assertIn("198.51.100.8", says(result))
        self.assertNotIn("192.168.1.9", says(result))
        assert fakes.journal is not None
        fakes.journal.reverse()
        self.assertEqual(self.check(fakes).status, OK)

    def test_a_wrong_password_typed_at_home_alone_does_not_make_the_exit_code_1(
        self,
    ) -> None:
        fakes = Fakes()
        fakes.journal = [self.entry(60, False)]
        lines: List[str] = []
        code = internet_check.run(fakes.surroundings(), lines.append)
        self.assertEqual(code, 0)
        self.assertFalse(any(line.startswith(TODO) for line in lines))

    def test_an_entry_dated_in_the_future_is_passed_over(self) -> None:
        fakes = Fakes()
        fakes.journal = [self.entry(-60, True)]
        result = self.check(fakes)
        self.assertEqual(result.status, UNKNOWN)
        self.assertIn("mobile data", says(result))
        fakes.journal = [self.entry(-60, True), self.entry(600, False)]
        self.assertIn("taken for local", says(self.check(fakes)))

    def test_an_address_holding_an_escape_character_is_shown_without_it(self) -> None:
        fakes = Fakes()
        fakes.journal = [self.entry(60, True, address="1.2.3.4\x1b[31m")]
        result = self.check(fakes)
        self.assertEqual(result.status, OK)
        self.assertNotIn("\x1b", says(result))
        self.assertIn("1.2.3.4[31m", says(result))

    def test_one_older_than_30_minutes_does_not_count(self) -> None:
        fakes = Fakes()
        fakes.journal = [self.entry(1801, True)]
        result = self.check(fakes)
        self.assertEqual(result.status, UNKNOWN)
        self.assertIn("mobile data", says(result))
        self.assertIn("wrong password", says(result))

    def test_one_at_exactly_30_minutes_still_counts(self) -> None:
        fakes = Fakes()
        fakes.journal = [self.entry(1800, True)]
        self.assertEqual(self.check(fakes).status, OK)

    def test_other_kinds_of_entry_do_not_count(self) -> None:
        fakes = Fakes()
        fakes.journal = [self.entry(10, True, what="signed_in")]
        self.assertEqual(self.check(fakes).status, UNKNOWN)

    def test_an_empty_journal_says_what_test_to_make(self) -> None:
        result = self.check(Fakes())
        self.assertEqual(result.status, UNKNOWN)
        self.assertIn(f"https://{NAME}/", says(result))
        self.assertIn("run this again", says(result))

    def test_a_journal_that_cannot_be_read_is_cannot_tell(self) -> None:
        fakes = Fakes()
        fakes.journal = None
        self.assertEqual(self.check(fakes).status, UNKNOWN)

    def test_entries_that_are_not_well_formed_are_passed_over(self) -> None:
        fakes = Fakes()
        fakes.journal = [
            {"what": "wrong_password"},
            {"at": "now", "what": "wrong_password", "from": "x", "internet": True},
            self.entry(5, True),
        ]
        self.assertEqual(self.check(fakes).status, OK)

    def test_no_folder_is_cannot_tell(self) -> None:
        fakes = Fakes()
        fakes.state = None
        self.assertEqual(self.check(fakes).status, UNKNOWN)

    def test_without_a_name_the_test_to_make_does_not_say_none(self) -> None:
        fakes = Fakes()
        fakes.name = None
        self.assertNotIn("None", says(self.check(fakes)))

    def test_the_names_it_reads_are_the_ones_the_application_writes(self) -> None:
        # Said again here, for the module does not load the application.
        from mariner.server import journal

        self.assertEqual(internet_check.JOURNAL_KEPT_AS, journal.KEPT_AS)
        self.assertEqual(internet_check.JOURNAL_KEPT_AS, cli._JOURNAL)
        self.assertEqual(internet_check.WRONG_PASSWORD, journal._WRONG)
        self.assertIn(internet_check.WRONG_PASSWORD, journal.WHATS)


class TheRouterTest(TestCase):
    def test_the_module_says_router_and_never_box(self) -> None:
        self.assertEqual(
            re.findall(r".*\bbox\b.*", inspect.getsource(internet_check)), []
        )

    def test_it_is_always_cannot_tell_and_gives_the_rule_to_have(self) -> None:
        result = first(internet_check.check_the_router(Fakes().surroundings()))
        self.assertEqual(result.status, UNKNOWN)
        text = says(result)
        for needle in ("TCP", "443", "5443"):
            self.assertIn(needle, text)


class RunTest(TestCase):
    def lines(self, fakes: Fakes) -> Tuple[int, List[str]]:
        said: List[str] = []
        code = internet_check.run(fakes.surroundings(), said.append)
        return code, said

    def test_every_line_starts_with_one_of_the_three_words(self) -> None:
        for spoil in (lambda f: None, self._spoil_everything):
            fakes = Fakes()
            spoil(fakes)
            _, lines = self.lines(fakes)
            body = lines[:-1]
            for line in body:
                if line.startswith("    "):
                    continue  # the second line of a check, under its word
                self.assertTrue(line.startswith(internet_check.WORDS), repr(line))
            self.assertTrue(
                any(line.startswith(w) for line in body for w in internet_check.WORDS)
            )

    def test_no_line_is_longer_than_80_columns(self) -> None:
        for spoil in (lambda f: None, self._spoil_everything):
            fakes = Fakes()
            spoil(fakes)
            for line in self.lines(fakes)[1]:
                self.assertLessEqual(len(line), 80, line)

    def _spoil_everything(self, fakes: Fakes) -> None:
        fakes.name = None
        fakes.https = False
        fakes.drop_in = True
        fakes.held = set()
        fakes.listening = False
        fakes.journal = [
            {
                "at": int(NOW - 5),
                "what": "wrong_password",
                "from": "198.51.100.9",
                "internet": False,
                "n": 1,
            }
        ]
        fakes.commands.clear()

    def test_the_exit_code_is_0_when_nothing_is_to_do(self) -> None:
        fakes = Fakes()
        fakes.journal = [
            {
                "at": int(NOW - 5),
                "what": "wrong_password",
                "from": "198.51.100.9",
                "internet": True,
                "n": 1,
            }
        ]
        code, lines = self.lines(fakes)
        self.assertEqual(code, 0)
        self.assertEqual(lines[-1], "Nothing left to do that can be seen from here.")

    def test_the_exit_code_is_1_only_when_something_is_to_do(self) -> None:
        fakes = Fakes()
        fakes.held = {passwords.KEPT_AS}
        code, lines = self.lines(fakes)
        self.assertEqual(code, 1)
        self.assertEqual(lines[-1], "1 thing to do.")
        fakes = Fakes()
        fakes.resolves = ["100.64.0.1"]
        fakes.listening = False
        code, lines = self.lines(fakes)
        self.assertEqual(code, 1)
        self.assertEqual(lines[-1], "2 things to do.")

    def test_cannot_tell_alone_does_not_make_the_exit_code_1(self) -> None:
        # The healthy fakes already hold several of them.
        code, lines = self.lines(Fakes())
        self.assertTrue(any(line.startswith(UNKNOWN) for line in lines))
        self.assertFalse(any(line.startswith(TODO) for line in lines))
        self.assertEqual(code, 0)

    def test_the_checks_come_in_the_order_of_the_brief(self) -> None:
        fakes = Fakes()
        fakes.drop_in = True
        _, lines = self.lines(fakes)
        text = "\n".join(lines)
        order = [
            "public name",
            "answers on this computer",
            "certificate",
            "renew",
            "signing in",
            "name",
            "firewall",
            "Internet",
            "router",
        ]
        at = -1
        for word in order:
            found = text.lower().find(word.lower(), at + 1)
            self.assertGreater(found, at, word)
            at = found

    def test_a_name_that_is_not_set_stops_no_other_check(self) -> None:
        fakes = Fakes()
        fakes.name = None
        code, lines = self.lines(fakes)
        text = "\n".join(lines)
        self.assertEqual(code, 1)
        self.assertIn("public_name", text)
        # checks 2, 5, 7, 9 still said their word
        self.assertIn(("connect", "127.0.0.1", 5443), fakes.asked)
        self.assertTrue(any(a[0] == "holds" for a in fakes.asked))
        self.assertTrue(any(a[0] == "run" for a in fakes.asked))
        self.assertIn("TCP", text)
        self.assertNotIn("None", text)

    def test_a_check_that_raises_does_not_stop_the_others(self) -> None:
        fakes = Fakes()
        env = fakes.surroundings()

        def boom(*_: Any) -> Any:
            raise RuntimeError("surprise")

        env = env._replace(read_journal=boom)
        said: List[str] = []
        code = internet_check.run(env, said.append)
        text = "\n".join(said)
        self.assertIn("TCP", text)  # the last check still spoke
        self.assertTrue(any(one.startswith(UNKNOWN) for one in said))
        self.assertEqual(code, 0)


class SafetyTest(TestCase):
    def test_nothing_reaches_the_network(self) -> None:
        # The injected functions are the only way out; anything else raises.
        fakes = Fakes()
        fakes.drop_in = True
        fakes.resolves = ["93.184.216.34", GLOBAL_V6]
        fakes.own = [GLOBAL_V6]

        def forbidden(*_: Any, **__: Any) -> Any:
            raise AssertionError("the network was used")

        with patch("socket.socket", forbidden), patch(
            "socket.create_connection", forbidden
        ), patch("socket.getaddrinfo", forbidden), patch(
            "socket.gethostbyname", forbidden
        ), patch(
            "ssl.create_default_context", forbidden
        ), patch(
            "subprocess.run", forbidden
        ), patch(
            "subprocess.Popen", forbidden
        ), patch(
            "urllib.request.urlopen", forbidden
        ):
            internet_check.run(fakes.surroundings(), lambda line: None)
        for asked in fakes.asked:
            if asked[0] in ("connect", "handshake"):
                self.assertEqual(asked[1], "127.0.0.1")
            if asked[0] == "run":
                self.assertIn(asked[1][0], ("systemctl", "nft"))
            if asked[0] == "resolve":
                self.assertEqual(asked[1], NAME)

    def test_the_real_connectors_only_go_to_127_0_0_1(self) -> None:
        seen: List[Any] = []

        class Raw:
            def __enter__(self) -> "Raw":
                return self

            def __exit__(self, *_: Any) -> None:
                return None

        def connect(address: Tuple[str, int], timeout: float = 0) -> Raw:
            seen.append(address)
            return Raw()

        with patch("socket.create_connection", connect):
            internet_check.real_connect("127.0.0.1", 5443)
        self.assertEqual(seen, [("127.0.0.1", 5443)])
        with patch("socket.create_connection", connect), patch(
            "ssl.create_default_context"
        ) as context:
            context.return_value.wrap_socket.side_effect = OSError("stop")
            answer = internet_check.real_handshake("127.0.0.1", 5443, NAME)
        self.assertEqual(answer.state, "unreachable")
        self.assertEqual(seen[-1], ("127.0.0.1", 5443))

    def test_the_real_handshake_calls_a_name_that_does_not_fit_untrusted(self) -> None:
        import ssl

        class Raw:
            def __enter__(self) -> "Raw":
                return self

            def __exit__(self, *_: Any) -> None:
                return None

        with patch("socket.create_connection", lambda *a, **k: Raw()), patch(
            "ssl.create_default_context"
        ) as context:
            context.return_value.wrap_socket.side_effect = ssl.SSLCertVerificationError(
                1, "hostname mismatch"
            )
            answer = internet_check.real_handshake("127.0.0.1", 5443, NAME)
        self.assertEqual(answer.state, "untrusted")

    def test_the_email_is_never_printed(self) -> None:
        address = "owner.secret@example.net"
        with tempfile.TemporaryDirectory() as folder:
            for name, text in (
                ("renew.conf", f"email = {address}\n"),
                ("sign-ins", f'[{{"from": "{address}"}}]'),
                ("50-certificate.toml", f'# {address}\npublic_name = "{NAME}"\n'),
            ):
                with open(os.path.join(folder, name), "w") as file:
                    file.write(text)
            fakes = Fakes()
            fakes.state = folder
            fakes.drop_in = True
            seen_paths: List[str] = []
            real_open: Callable[..., Any] = open

            def watching(path: Any, *a: Any, **k: Any) -> Any:
                seen_paths.append(str(path))
                return real_open(path, *a, **k)

            said: List[str] = []
            with patch("builtins.open", watching):
                internet_check.run(fakes.surroundings(), said.append)
            self.assertNotIn(address, "\n".join(said))
            self.assertEqual(
                [p for p in seen_paths if p.startswith(folder)], []
            )  # nor are those files opened: only the injected reader looks

    def test_no_file_or_folder_is_made(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            empty = os.path.join(home, "state")
            os.mkdir(empty)
            fakes = Fakes()
            fakes.state = empty
            fakes.drop_in = True
            env = fakes.surroundings()
            env = env._replace(
                holds=lambda folder, name: os.path.lexists(os.path.join(folder, name)),
                read_journal=lambda folder: None,
            )
            before = sorted(os.walk(home))
            internet_check.run(env, lambda line: None)
            self.assertEqual(sorted(os.walk(home)), before)
            self.assertEqual(os.listdir(empty), [])

    def test_the_module_loads_without_the_web_application(self) -> None:
        code = (
            "import sys, mariner.internet_check; "
            "bad = [m for m in sys.modules "
            "if m == 'flask' or m.startswith('mariner.server')]; "
            "print(bad); sys.exit(1 if bad else 0)"
        )
        with tempfile.TemporaryDirectory() as home:
            done = subprocess.run(
                [sys.executable, "-I", "-c", code],
                env={"HOME": home},
                cwd=home,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual((done.returncode, done.stdout.strip()), (0, "[]"))
            self.assertEqual(os.listdir(home), [])


class HandshakeWithLocalServerTest(TestCase):
    """A real handshake with a server on this computer. Its certificate is made
    here and is the only one trusted, so the name asked for is the only thing
    that can make the handshake fail."""

    SERVED = "served.example.net"

    @classmethod
    def setUpClass(cls) -> None:
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.cert = os.path.join(folder.name, "cert.pem")
        key = os.path.join(folder.name, "key.pem")
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "ec",
                "-pkeyopt",
                "ec_paramgen_curve:prime256v1",
                "-nodes",
                "-days",
                "3650",
                "-subj",
                f"/CN={cls.SERVED}",
                "-addext",
                f"subjectAltName=DNS:{cls.SERVED}",
                "-keyout",
                key,
                "-out",
                cls.cert,
            ],
            check=True,
            capture_output=True,
        )
        cls.server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        cls.server_context.load_cert_chain(cls.cert, key)

    def serve_once(self) -> int:
        listener: socket.socket = socket.create_server(("127.0.0.1", 0))
        port = listener.getsockname()[1]

        def answer() -> None:
            with listener:
                conn, _ = listener.accept()
                with conn:
                    try:
                        self.server_context.wrap_socket(conn, server_side=True).close()
                    except OSError:
                        pass

        threading.Thread(target=answer, daemon=True).start()
        return port

    def handshake(self, port: int, name: str) -> Handshake:
        real: Callable[[], ssl.SSLContext] = ssl.create_default_context

        def trusting_only_the_served_certificate() -> ssl.SSLContext:
            context = real()
            context.load_verify_locations(self.cert)
            return context

        with patch("ssl.create_default_context", trusting_only_the_served_certificate):
            return internet_check.real_handshake("127.0.0.1", port, name)

    def test_a_name_the_certificate_carries_is_trusted(self) -> None:
        answer = self.handshake(self.serve_once(), self.SERVED)
        self.assertEqual(answer.state, "trusted")

    def test_a_name_the_certificate_does_not_carry_does_not_match(self) -> None:
        answer = self.handshake(self.serve_once(), NAME)
        self.assertEqual(answer.state, "untrusted")


class OwnAddressesTest(TestCase):
    def test_the_real_list_reads_the_kernels_table_and_nothing_else(self) -> None:
        table = (
            "20010db8000100000000000000000005 02 40 00 80 eth0\n"
            "fe800000000000000000000000000001 02 40 20 80 eth0\n"
            "00000000000000000000000000000001 01 80 10 80 lo\n"
        )
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "if_inet6")
            with open(path, "w") as file:
                file.write(table)
            found = internet_check.own_addresses_from(path)
        self.assertIn("2001:db8:1::5", found)
        self.assertIn("fe80::1", found)

    def test_a_table_that_is_missing_is_an_empty_list(self) -> None:
        self.assertEqual(internet_check.own_addresses_from("/nonexistent/if_inet6"), [])
