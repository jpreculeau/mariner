"""Meepearl's firewall: what the nftables table says, from the settings."""

import io
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from typing import Any, Dict, Iterator, List, Optional, Tuple
from unittest import TestCase
from unittest.mock import _patch, patch

from pyexpect import expect

from mariner import config, firewall
from mariner.server import provenance

_ICMPV6 = (
    "\t\ticmpv6 type { nd-neighbor-solicit, nd-neighbor-advert, "
    "nd-router-advert } ip6 hoplimit 255 accept"
)
_V4 = "10.0.0.0/8, 127.0.0.0/8, 169.254.0.0/16, 172.16.0.0/12, 192.168.0.0/16"
_V6 = "::1/128, fc00::/7, fe80::/10"


def _table(
    port: int = 5443,
    local_v4: str = _V4,
    local_v6: str = _V6,
    not_local_v4: Optional[str] = None,
    not_local_v6: Optional[str] = None,
) -> str:
    def elements(these: Optional[str]) -> List[str]:
        return [] if these is None else [f"\t\telements = {{ {these} }}"]

    lines = [
        "# Meepearl's firewall, made from Meepearl's settings by",
        "# /usr/lib/mariner3d/firewall-load. Only this table is Meepearl's.",
        "# From addresses Meepearl takes for local: everything, as before.",
        "# From any other address: Meepearl's HTTPS port alone.",
        "table inet mariner3d",
        "delete table inet mariner3d",
        "table inet mariner3d {",
        "\t# Always local, plus [internet] local_networks.",
        "\tset local_v4 {",
        "\t\ttype ipv4_addr; flags interval; auto-merge;",
        *elements(local_v4),
        "\t}",
        "\tset local_v6 {",
        "\t\ttype ipv6_addr; flags interval; auto-merge;",
        *elements(local_v6),
        "\t}",
        "\t# [internet] not_local: never local, whatever they look like.",
        "\tset not_local_v4 {",
        "\t\ttype ipv4_addr; flags interval; auto-merge;",
        *elements(not_local_v4),
        "\t}",
        "\tset not_local_v6 {",
        "\t\ttype ipv6_addr; flags interval; auto-merge;",
        *elements(not_local_v6),
        "\t}",
        "",
        "\tchain input {",
        "\t\ttype filter hook input priority filter; policy accept;",
        '\t\tiif "lo" accept',
        "\t\tct state established,related accept",
        "\t\t# IPv6 needs these from the router, even from a global address;",
        "\t\t# hop limit 255 means they come from this very link.",
        _ICMPV6,
        "\t\t# A computer asking for its address has none yet.",
        "\t\tip saddr 0.0.0.0 udp dport 67 accept",
        "\t\tip saddr @not_local_v4 goto from_outside",
        "\t\tip6 saddr @not_local_v6 goto from_outside",
        "\t\tip saddr @local_v4 accept",
        "\t\tip6 saddr @local_v6 accept",
        "\t\tgoto from_outside",
        "\t}",
        "\tchain from_outside {",
        "\t\t# [https] port",
        f"\t\ttcp dport {port} accept",
        "\t\t# Refused with an answer, so that a computer at home that came by",
        "\t\t# another address than its local one tries that one at once.",
        "\t\tmeta l4proto tcp counter reject with tcp reset",
        "\t\tcounter reject with icmpx admin-prohibited",
        "\t}",
        "}",
    ]
    return "\n".join(lines) + "\n"


class _Settings:
    """Settings as the getters would give them, nothing read from a disk."""

    def __init__(
        self,
        port: int = 5443,
        local_networks: Optional[List[str]] = None,
        not_local: Optional[List[str]] = None,
        own_ipv6: Optional[List[str]] = None,
    ) -> None:
        self.patches: List["_patch[Any]"] = [
            patch.object(config, "get_https_port", return_value=port),
            patch.object(
                config, "get_local_networks", return_value=local_networks or []
            ),
            patch.object(config, "get_not_local", return_value=not_local or []),
            patch.object(provenance, "_own_ipv6", return_value=own_ipv6 or []),
        ]

    def __enter__(self) -> "_Settings":
        for one in self.patches:
            one.start()
        return self

    def __exit__(self, *_: object) -> None:
        for one in self.patches:
            one.stop()


def _run(argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = firewall.main(argv)
    return status, out.getvalue(), err.getvalue()


class RulesTest(TestCase):
    def test_rules_are_exact_for_default_settings(self) -> None:
        with _Settings():
            expect(firewall.rules()).to_equal(_table())

    def test_https_port_comes_from_settings(self) -> None:
        with _Settings(port=8443):
            text = firewall.rules()
        expect(text).to_equal(_table(port=8443))
        expect("tcp dport 8443 accept" in text).to_equal(True)
        expect("5443" in text).to_equal(False)

    def test_what_is_refused_gets_an_answer(self) -> None:
        with _Settings():
            text = firewall.rules()
        lines = text.splitlines()
        # The accept, its two comment lines, the two refusals, the two braces.
        expect(lines.index("\t\ttcp dport 5443 accept")).to_equal(len(lines) - 7)
        expect(lines[-4:]).to_equal(
            [
                "\t\tmeta l4proto tcp counter reject with tcp reset",
                "\t\tcounter reject with icmpx admin-prohibited",
                "\t}",
                "}",
            ]
        )
        expect(text.index("with tcp reset") < text.index("icmpx admin")).to_equal(True)
        expect("drop" in text).to_equal(False)

    def test_a_computer_without_an_address_reaches_the_dhcp_port_alone(self) -> None:
        with _Settings():
            lines = firewall.rules().splitlines()
            expect(firewall.opens("0.0.0.0")).to_equal(False)
        dhcp = lines.index("\t\tip saddr 0.0.0.0 udp dport 67 accept")
        expect(lines[dhcp - 1]).to_equal(
            "\t\t# A computer asking for its address has none yet."
        )
        expect(dhcp > lines.index(_ICMPV6)).to_equal(True)
        expect(
            dhcp < lines.index("\t\tip saddr @not_local_v4 goto from_outside")
        ).to_equal(True)
        expect(
            dhcp < lines.index("\t\tip6 saddr @not_local_v6 goto from_outside")
        ).to_equal(True)

    def test_local_networks_added_and_collapsed(self) -> None:
        with _Settings(
            local_networks=["192.168.1.0/24", "100.64.0.0/10", "2001:db8:1::/48"]
        ):
            text = firewall.rules()
        expect(text).to_equal(
            _table(
                local_v4=(
                    "10.0.0.0/8, 100.64.0.0/10, 127.0.0.0/8, 169.254.0.0/16, "
                    "172.16.0.0/12, 192.168.0.0/16"
                ),
                local_v6="::1/128, 2001:db8:1::/48, fc00::/7, fe80::/10",
            )
        )
        expect("192.168.1.0/24" in text).to_equal(False)

    def test_not_local_goes_to_outside_sets(self) -> None:
        with _Settings(not_local=["192.168.1.1", "fd00::5", "192.168.1.1/32"]):
            text = firewall.rules()
            expect(text).to_equal(
                _table(not_local_v4="192.168.1.1/32", not_local_v6="fd00::5/128")
            )
            expect(firewall.opens("192.168.1.1")).to_equal(False)
            expect(firewall.opens("fd00::5")).to_equal(False)
            expect(firewall.opens("192.168.1.2")).to_equal(True)

    def test_an_empty_set_has_no_elements_line(self) -> None:
        with _Settings():
            text = firewall.rules()
        expect(text.count("elements")).to_equal(2)
        expect("elements = { }" in text).to_equal(False)
        expect(
            "{\n\t\ttype ipv4_addr; flags interval; auto-merge;\n\t}" in text
        ).to_equal(True)

    def test_a_hostile_setting_never_reaches_the_text(self) -> None:
        hostile = [
            "10.1.0.0/16 } ; flush ruleset ; {",
            "1.2.3.0/24\n\t\tip saddr 0.0.0.0/0 accept",
            "8.8.8.8 accept",
            "everything",
        ]
        # The settings reader refuses them, as it does for the rest of Meepearl.
        fake = {"internet": {"local_networks": hostile, "not_local": hostile}}
        with patch.object(config, "_get_config", return_value=fake):
            expect(config.get_local_networks()).to_equal([])
            with patch.object(provenance, "_own_ipv6", return_value=[]):
                text = firewall.rules()
        expect(text).to_equal(_table())
        for word in ("flush", "0.0.0.0/0", "8.8.8.8", "1.2.3.0"):
            expect(word in text).to_equal(False)
        # And were one to get through, only what ipaddress reads is written.
        with _Settings(local_networks=["1.2.3.0/24; flush ruleset", "5.6.7.0/24"]):
            expect(firewall.rules()).to_equal(
                _table(
                    local_v4=(
                        "5.6.7.0/24, 10.0.0.0/8, 127.0.0.0/8, 169.254.0.0/16, "
                        "172.16.0.0/12, 192.168.0.0/16"
                    )
                )
            )


_GRID = [
    "127.0.0.1",
    "10.2.3.4",
    "172.16.0.9",
    "172.32.0.1",
    "192.168.1.20",
    "192.168.1.1",
    "169.254.9.9",
    "100.64.0.3",
    "100.127.255.255",
    "203.0.113.5",
    "198.51.100.7",
    "8.8.8.8",
    "::1",
    "fe80::1",
    "fe80::1%eth0",
    "fd12:3456::1",
    "fd00::5",
    "2001:db8::1",
    "2001:db8:1::7",
    "2a01:e0a:1:2::9",
    "::ffff:192.168.1.20",
    "::ffff:203.0.113.5",
    "not an address",
    "",
]
_CONFIGURATIONS: Dict[str, Dict[str, List[str]]] = {
    "default": {},
    "added": {
        "local_networks": ["100.64.0.0/10", "203.0.113.0/24", "2001:db8:1::/48"],
    },
    "removed": {
        "not_local": ["192.168.1.1", "127.0.0.0/8", "fd00::/8", "10.2.0.0/16"],
    },
    "both": {
        "local_networks": ["198.51.100.0/24", "2a01:e0a:1:2::/64"],
        "not_local": ["198.51.100.7", "2a01:e0a:1:2::9", "fe80::/10"],
    },
}


def _grid() -> Iterator[Tuple[str, Dict[str, List[str]], str]]:
    for name, given in _CONFIGURATIONS.items():
        for address in _GRID:
            yield name, given, address


class LooserThanMarinerTest(TestCase):
    def test_every_address_opened_is_local_to_mariner(self) -> None:
        opened = 0
        for name, given, address in _grid():
            with _Settings(
                local_networks=given.get("local_networks"),
                not_local=given.get("not_local"),
                own_ipv6=["2a01:e0a:1:2::1"],
            ):
                if firewall.opens(address):
                    opened += 1
                    expect((name, address, provenance.is_local(address))).to_equal(
                        (name, address, True)
                    )
        # Not vacuous: a good many are opened.
        expect(opened > 40).to_equal(True)

    def test_global_ipv6_is_not_opened(self) -> None:
        # Meepearl takes the Pi's own /64 for local; the firewall leaves it out.
        with _Settings(own_ipv6=["2a01:e0a:1:2::1"]):
            expect(provenance.is_local("2a01:e0a:1:2::9")).to_equal(True)
            expect(firewall.opens("2a01:e0a:1:2::9")).to_equal(False)
            expect(firewall.opens("2001:db8::1")).to_equal(False)
            text = firewall.rules()
        expect("2a01" in text).to_equal(False)
        expect("2001" in text).to_equal(False)


class CommandTest(TestCase):
    def test_rules_command_prints_the_rules(self) -> None:
        with _Settings():
            status, out, err = _run(["rules"])
        expect((status, out, err)).to_equal((0, _table(), ""))

    def test_local_command_exit_status(self) -> None:
        with _Settings(not_local=["192.168.1.1"]):
            expect(_run(["local", "192.168.1.20"])[0]).to_equal(0)
            expect(_run(["local", "192.168.1.20", "::1", "10.0.0.1"])[0]).to_equal(0)
            expect(_run(["local", "192.168.1.20", "8.8.8.8"])[0]).to_equal(1)
            expect(_run(["local", "8.8.8.8", "192.168.1.20"])[0]).to_equal(1)
            expect(_run(["local", "192.168.1.1"])[0]).to_equal(1)
            expect(_run(["local", "nonsense"])[0]).to_equal(1)
            expect(_run(["local"])[0]).to_equal(1)

    def test_anything_else_is_usage_and_exit_2(self) -> None:
        for argv in ([], ["nothing"], ["rules", "extra"], ["--help"]):
            status, out, err = _run(argv)
            expect((argv, status, out)).to_equal((argv, 2, ""))
            expect("usage" in err.lower()).to_equal(True)

    def test_bad_settings_make_no_rules(self) -> None:
        for getter in ("get_https_port", "get_local_networks", "get_not_local"):
            with _Settings(), patch.object(
                config, getter, side_effect=ValueError("bad toml")
            ):
                status, out, err = _run(["rules"])
            expect((getter, status, out)).to_equal((getter, 1, ""))
            expect(len(err.strip().splitlines())).to_equal(1)


class PageCommandTest(TestCase):
    """`page`: the scheme and the port a browser on the local network is
    given, from the getters the server itself uses."""

    def _page(
        self, https: bool, https_port: int, http_port: int
    ) -> Tuple[int, str, str]:
        with patch.object(
            config, "get_https_enabled", return_value=https
        ), patch.object(
            config, "get_https_port", return_value=https_port
        ), patch.object(
            config, "get_http_port", return_value=http_port
        ):
            return _run(["page"])

    def test_https_on_gives_the_https_port(self) -> None:
        expect(self._page(True, 5443, 5000)).to_equal((0, "https 5443\n", ""))

    def test_https_on_with_another_port(self) -> None:
        expect(self._page(True, 8443, 5000)).to_equal((0, "https 8443\n", ""))

    def test_https_off_gives_the_http_port(self) -> None:
        expect(self._page(False, 5443, 5000)).to_equal((0, "http 5000\n", ""))

    def test_equal_ports_give_the_page_in_the_clear_as_the_server_does(self) -> None:
        # The server serves the page without HTTPS on the [http] port when
        # [https] port is the same: the address given must be that one.
        expect(self._page(True, 5000, 5000)).to_equal((0, "http 5000\n", ""))

    def test_https_port_clashes_only_when_https_is_on(self) -> None:
        for https, same, clash in (
            (False, True, False),
            (True, True, True),
            (True, False, False),
        ):
            with patch.object(
                config, "get_https_enabled", return_value=https
            ), patch.object(config, "get_https_port", return_value=5000), patch.object(
                config, "get_http_port", return_value=5000 if same else 5001
            ):
                expect((https, same, firewall.https_port_clashes())).to_equal(
                    (https, same, clash)
                )

    def test_the_port_of_the_settings_as_packaged(self) -> None:
        # The settings the package installs: [http] port = 5000, HTTPS on.
        packaged = {"http": {"port": 5000}}
        with patch.object(config, "_get_config", return_value=packaged):
            expect(_run(["page"])).to_equal((0, "https 5443\n", ""))
        off = {"http": {"port": 5000}, "https": {"enabled": False}}
        with patch.object(config, "_get_config", return_value=off):
            expect(_run(["page"])).to_equal((0, "http 5000\n", ""))
        with patch.object(config, "_get_config", return_value={}):
            expect(_run(["page"])).to_equal((0, "https 5443\n", ""))
        bare = {"https": {"enabled": False}}
        with patch.object(config, "_get_config", return_value=bare):
            expect(_run(["page"])).to_equal((0, "http 5050\n", ""))

    def test_it_takes_no_argument(self) -> None:
        status, out, err = _run(["page", "extra"])
        expect((status, out)).to_equal((2, ""))
        expect("usage" in err.lower()).to_equal(True)

    def test_unreadable_settings_print_nothing_and_exit_1(self) -> None:
        # (the HTTP port is read only when HTTPS is off)
        for getter, https in (
            ("get_https_enabled", True),
            ("get_https_port", True),
            ("get_http_port", False),
        ):
            with patch.object(
                config, "get_https_enabled", return_value=https
            ), patch.object(config, getter, side_effect=ValueError("bad toml")):
                status, out, err = _run(["page"])
            expect((getter, status, out)).to_equal((getter, 1, ""))
            expect(len(err.strip().splitlines())).to_equal(1)


def _written(internet: object) -> Any:
    return patch.object(config, "_get_config", return_value={"internet": internet})


class CheckCommandTest(TestCase):
    """`check`: every network written in the settings is read, or it says
    which is not (the getters drop such entries without a word)."""

    def test_no_setting_at_all_is_fine(self) -> None:
        with _written({}):
            expect(_run(["check"])).to_equal((0, "", ""))
        with patch.object(config, "_get_config", return_value={}):
            expect(_run(["check"])).to_equal((0, "", ""))

    def test_readable_entries_are_fine(self) -> None:
        given = {
            "local_networks": ["192.168.1.0/24", "100.64.0.0/10", "2001:db8::/32"],
            "not_local": ["192.168.1.1", "fd00::5", "10.1.2.3/8"],
        }
        with _written(given):
            expect(_run(["check"])).to_equal((0, "", ""))

    def test_each_unreadable_entry_is_named_on_its_own_line(self) -> None:
        given = {
            "local_networks": ["192.168.1.0/24", "everything", "10.0.0.0/33"],
            "not_local": ["8.8.8.8", "a b", 5, True],
        }
        with _written(given):
            status, out, err = _run(["check"])
        expect((status, out)).to_equal((1, ""))
        expect(err.splitlines()).to_equal(
            [
                "[internet] local_networks: 'everything'",
                "[internet] local_networks: '10.0.0.0/33'",
                "[internet] not_local: 'a b'",
                "[internet] not_local: 5",
                "[internet] not_local: True",
            ]
        )

    def test_a_value_that_is_not_a_list_is_named_whole(self) -> None:
        with _written({"local_networks": "192.168.1.0/24", "not_local": {"a": 1}}):
            status, _, err = _run(["check"])
        expect(status).to_equal(1)
        expect(err.splitlines()).to_equal(
            [
                "[internet] local_networks: '192.168.1.0/24' (a list is needed)",
                "[internet] not_local: {'a': 1} (a list is needed)",
            ]
        )

    def test_what_is_printed_is_one_safe_line_per_entry(self) -> None:
        nasty = "x\n\x1b[31mred\r\ny"
        with _written({"local_networks": [nasty, "10.0.0.0/8"], "not_local": []}):
            _, _, err = _run(["check"])
        expect(len(err.splitlines())).to_equal(1)
        expect("\\x1b" in err).to_equal(True)
        expect(set(err) & {"\x1b", "\r"}).to_equal(set())

    def test_the_other_settings_are_not_its_business(self) -> None:
        with _written({"public_name": 5, "host_commands": "yes"}):
            expect(_run(["check"])).to_equal((0, "", ""))

    def test_settings_that_cannot_be_read_are_said_in_one_line(self) -> None:
        with patch.object(config, "_get_config", side_effect=ValueError("bad toml")):
            status, out, err = _run(["check"])
        expect((status, out)).to_equal((1, ""))
        expect(len(err.strip().splitlines())).to_equal(1)
        expect("bad toml" in err).to_equal(True)

    def test_check_takes_no_argument(self) -> None:
        with _written({}):
            status, out, err = _run(["check", "extra"])
        expect((status, out)).to_equal((2, ""))
        expect("usage" in err.lower()).to_equal(True)


class WithoutTheWebApplicationTest(TestCase):
    def test_the_rules_are_made_without_the_web_application(self) -> None:
        # At boot, as root, before the network: an error anywhere in the web
        # application must not leave the computer without its table. `-I`
        # keeps the working folder and the environment out of it; the package
        # is found as it is in any virtualenv, by the project's own path file.
        code = (
            "import sys, mariner.firewall; "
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
            expect((done.returncode, done.stdout.strip())).to_equal((0, "[]"))
            expect(os.listdir(home)).to_equal([])
