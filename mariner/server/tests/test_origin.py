from typing import Dict, List
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.server import origin


def _refusal(headers: Dict[str, str], host: str = "192.168.1.20:5050") -> object:
    return origin.refusal_for({"Host": host, **headers})


class CrossSiteTest(TestCase):
    def test_a_request_from_the_page_itself_is_let_through(self) -> None:
        expect(_refusal({"Sec-Fetch-Site": "same-origin"})).to_equal(None)
        expect(_refusal({"Sec-Fetch-Site": " Same-Origin "})).to_equal(None)

    def test_an_address_typed_or_bookmarked_is_let_through(self) -> None:
        expect(_refusal({"Sec-Fetch-Site": "none"})).to_equal(None)

    def test_a_request_from_another_site_is_refused(self) -> None:
        # A page anywhere on the web, open in a browser on the same network,
        # could otherwise start, stop or delete: nothing asks who is asking.
        for site in ("cross-site", "same-site", "CROSS-SITE", "anything-else"):
            refusal = _refusal({"Sec-Fetch-Site": site})
            expect(refusal).different(None)
            expect(none_throws(refusal).code).to_equal("cross_site_request")

    def test_a_browser_that_only_says_where_the_page_is_from(self) -> None:
        # Older ones, which give the origin of the page with what it sends.
        expect(_refusal({"Origin": "http://192.168.1.20:5050"})).to_equal(None)
        expect(_refusal({"Origin": "HTTP://192.168.1.20:5050"})).to_equal(None)
        for elsewhere in (
            "http://evil.example",
            "http://192.168.1.20:8080",
            "http://192.168.1.20",
            "null",
            "",
        ):
            refusal = _refusal({"Origin": elsewhere})
            expect(none_throws(refusal).code).to_equal("cross_site_request")

    def test_the_default_port_may_be_left_out_on_either_side(self) -> None:
        expect(
            _refusal({"Origin": "http://meepearl.local"}, "meepearl.local:80")
        ).to_equal(None)
        expect(
            _refusal({"Origin": "http://meepearl.local:80"}, "meepearl.local")
        ).to_equal(None)
        expect(
            _refusal({"Origin": "https://meepearl.local"}, "meepearl.local:443")
        ).to_equal(None)

    def test_what_the_browser_says_of_the_site_counts_before_the_origin(self) -> None:
        # Behind the development server the two differ in port and the
        # request is still the page's own.
        headers = {"Sec-Fetch-Site": "same-origin", "Origin": "http://localhost:3000"}
        expect(_refusal(headers, "localhost:5050")).to_equal(None)

    def test_a_page_that_only_shows_where_it_was_followed_from(self) -> None:
        # A link followed or a picture loaded over plain HTTP: no word of
        # the site, but often the address of the page that asked.
        expect(_refusal({"Referer": "http://192.168.1.20:5050/files"})).to_equal(None)
        for elsewhere in ("http://evil.example/page", "http://192.168.1.20:8080/"):
            refusal = _refusal({"Referer": elsewhere})
            expect(none_throws(refusal).code).to_equal("cross_site_request")
        # What the browser says of the site still counts first.
        headers = {"Sec-Fetch-Site": "same-origin", "Referer": "http://x.example/"}
        expect(_refusal(headers)).to_equal(None)

    def test_an_origin_that_is_not_a_web_page_s_is_let_through(self) -> None:
        # A slicer built as a desktop application can give one of its own
        # kind. No page on the web can.
        for own in ("app://slicer", "file://", "chrome-extension://abcdef"):
            expect(_refusal({"Origin": own})).to_equal(None)

    def test_a_page_at_an_address_listed_as_mariner_s_is_let_through(self) -> None:
        # Behind a relay that asks Meepearl under another name or port than
        # the browser used. The whole address is listed: under the same
        # name, another port or https is another program's page.
        listed = ["https://Printer.lan:8443/", "http://printer.lan"]
        with patch.object(
            origin.config, "get_http_allowed_origins", return_value=listed
        ):
            for own in ("https://printer.lan:8443", "http://printer.lan"):
                expect(_refusal({"Origin": own}, "127.0.0.1:5050")).to_equal(None)
            expect(
                _refusal({"Referer": "http://printer.lan/files"}, "127.0.0.1:5050")
            ).to_equal(None)
            for other in (
                "http://printer.lan:8080",
                "https://printer.lan",
                "http://evil.example",
                "http://sub.printer.lan",
                # The same name and port, the other scheme.
                "http://printer.lan:8443",
                "https://printer.lan:80",
            ):
                refusal = _refusal({"Origin": other}, "127.0.0.1:5050")
                expect(none_throws(refusal).code).to_equal("cross_site_request")

    def test_a_relay_that_passes_the_name_on_without_a_port(self) -> None:
        # In front of Meepearl, serving the page over https: the browser
        # says https and no port, and so does the name passed on.
        with patch.object(
            origin.config,
            "get_http_allowed_hosts",
            return_value=["printer.example.org"],
        ):
            own = {"Origin": "https://printer.example.org"}
            expect(_refusal(own, "printer.example.org")).to_equal(None)
        expect(_refusal({"Origin": "http://printer.lan"}, "printer.lan")).to_equal(None)
        refusal = _refusal({"Origin": "https://printer.lan:8443"}, "printer.lan")
        expect(none_throws(refusal).code).to_equal("cross_site_request")

    def test_a_name_allowed_to_be_asked_for_is_not_thereby_a_friend(self) -> None:
        with patch.object(
            origin.config, "get_http_allowed_hosts", return_value=["printer.lan", "*"]
        ):
            refusal = _refusal({"Origin": "http://printer.lan:8080"}, "127.0.0.1:5050")
            expect(none_throws(refusal).code).to_equal("cross_site_request")

    def test_an_address_that_cannot_be_read_is_not_a_friend_s(self) -> None:
        # Refused as any other, not an error.
        for headers in ({"Origin": "http://[x"}, {"Referer": "http://[x/page"}):
            refusal = _refusal(headers, "192.168.1.20:5050")
            expect(none_throws(refusal).code).to_equal("cross_site_request")
        with patch.object(
            origin.config, "get_http_allowed_origins", return_value=["http://[x"]
        ):
            expect(
                _refusal({"Origin": "http://192.168.1.20:5050"}, "192.168.1.20:5050")
            ).to_equal(None)

    def test_a_program_that_is_not_a_browser_is_let_through(self) -> None:
        # Slicers and scripts send neither.
        expect(_refusal({})).to_equal(None)


class UnusableEntriesTest(TestCase):
    def _named(self, hosts: List[str], origins: List[str]) -> List[str]:
        with patch.object(
            origin.config, "get_http_allowed_hosts", return_value=hosts
        ), patch.object(
            origin.config, "get_http_allowed_origins", return_value=origins
        ):
            return origin.unusable_entries()

    def test_entries_that_work_are_not_named(self) -> None:
        hosts = ["good.example.org", "*", "My_Printer.Example.ORG.", "192.168.1.9"]
        origins = ["https://good.example.org:8443", "HTTP://printer.lan/"]
        expect(self._named(hosts, origins)).to_equal([])

    def test_names_that_can_match_nothing_are_named(self) -> None:
        hosts = [
            "evil.com:5000",
            "*.evil.com",
            "http://evil.com",
            "evil.com/",
            "exa mple.org",
            "user@host",
            "",
        ]
        named = self._named(hosts, [])
        expect(len(named)).to_equal(len(hosts))
        for entry, line in zip(hosts, named):
            expect(f"allowed_hosts entry {entry!r}" in line).to_equal(True)

    def test_an_address_among_the_names_is_not_needed(self) -> None:
        # Not wrong: Meepearl answers to any address as it is.
        for address in ("fe80::1", "[::1]", "10.0.0.7"):
            expect(self._named([address], [])).to_equal([])

    def test_addresses_that_can_match_nothing_are_named(self) -> None:
        origins = [
            "printer.example.org",
            "*",
            "http://",
            "https://printer.example.org:abc",
            "http://[x",
            "https://*.example.org",
            "https://a.example.org, https://b.example.org",
            "ftp://printer.example.org",
        ]
        named = self._named([], origins)
        expect(len(named)).to_equal(len(origins))
        for entry, line in zip(origins, named):
            expect(f"allowed_origins entry {entry!r}" in line).to_equal(True)


class BrowserTest(TestCase):
    def test_what_browsers_call_themselves(self) -> None:
        for agent in (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/153.0",
            "Mozilla/5.0 (Macintosh; rv:140.0) Gecko/20100101 Firefox/140.0",
            "  mozilla/4.0 (compatible)",
            "Opera/9.80 (Windows NT 6.1) Presto/2.12 Version/12.16",
        ):
            expect(origin.is_browser({"User-Agent": agent})).to_equal(True)

    def test_what_slicers_and_scripts_call_themselves(self) -> None:
        for headers in (
            {},
            {"User-Agent": ""},
            {"User-Agent": "UVtools/5.0"},
            {"User-Agent": "curl/8.5.0"},
            {"User-Agent": "python-requests/2.32"},
            {"User-Agent": "Not Mozilla/5.0"},
        ):
            expect(origin.is_browser(headers)).to_equal(False)


class LinkFollowerTest(TestCase):
    def test_what_follows_links_or_plays_media_is_not_a_slicer(self) -> None:
        # Not every program that loads an address a page gave it calls
        # itself a browser: players of sound and video, readers of feeds.
        # They say things a slicer has no cause to.
        for headers in (
            {"User-Agent": "AppleCoreMedia/1.0.0 (iPhone)", "Range": "bytes=0-1"},
            {"User-Agent": "Lynx/2.9", "Accept-Language": "en"},
            {"Icy-MetaData": "1"},
            # However the name of the header is written.
            {"icy-metadata": "1"},
            {"ACCEPT-LANGUAGE": "fr"},
            {"Purpose": "prefetch"},
            {"Sec-Purpose": "prefetch"},
        ):
            refusal = origin.browser_refusal(headers)
            expect(none_throws(refusal).code).to_equal("browser_not_served")

    def test_a_slicer_says_none_of_that(self) -> None:
        for headers in (
            {},
            {"User-Agent": "UVtools/5.0", "Accept": "*/*"},
            {"User-Agent": "curl/8.5.0", "Accept": "*/*"},
            {"Accept-Encoding": "gzip", "Connection": "keep-alive"},
        ):
            expect(origin.browser_refusal(headers)).to_equal(None)


class HostTest(TestCase):
    def test_addresses_and_names_of_a_local_network_are_let_through(self) -> None:
        for host in (
            "192.168.1.20:5050",
            "192.168.1.20",
            "10.0.0.7:5050",
            "[fe80::1]:5050",
            "[::1]",
            "localhost:5050",
            "meepearl:5050",
            "meepearl.local:5050",
            "MARINER.LOCAL",
            "printer.lan",
            "printer.home.arpa:5050",
            "printer.internal",
            "my_pi",
            "my_pi.local",
            "meepearl.local.:5050",
        ):
            expect(_refusal({}, host)).to_equal(None)

    def test_a_name_from_the_wider_web_is_refused(self) -> None:
        # A site can have its own name answer with the address of the
        # printer; the browser then takes its pages and Meepearl for one
        # site. The name it asks for gives it away.
        for host in (
            "evil.example",
            "evil.example:5050",
            "local.evil.example",
            "a.b",
            "evil.com",
            "meepearl.fritz.box",
        ):
            refusal = _refusal({"Sec-Fetch-Site": "same-origin"}, host)
            expect(none_throws(refusal).code).to_equal("host_not_allowed")
            expect("allowed_hosts" in none_throws(refusal).description).to_equal(True)

    def test_the_name_of_the_machine_is_let_through(self) -> None:
        with patch.object(origin.socket, "gethostname", return_value="Pi.Example.org"):
            expect(_refusal({}, "pi.example.org:5050")).to_equal(None)

    def test_names_can_be_added(self) -> None:
        with patch.object(
            origin.config,
            "get_http_allowed_hosts",
            return_value=["Printer.Example.org"],
        ):
            expect(_refusal({}, "printer.example.org:5050")).to_equal(None)
            expect(_refusal({}, "other.example.org")).different(None)

    def test_any_name_can_be_allowed(self) -> None:
        with patch.object(origin.config, "get_http_allowed_hosts", return_value=["*"]):
            expect(_refusal({}, "evil.example")).to_equal(None)

    def test_no_name_at_all_is_let_through(self) -> None:
        # Only a program written for the purpose leaves it out.
        expect(origin.refusal_for({})).to_equal(None)

    def test_a_name_that_is_not_one_is_refused(self) -> None:
        for host in (
            "evil.example\nX: y",
            "a b",
            "exa mple.local",
            "[::1",
            ":5050",
            "meepearl.local:80a",
            "[::1]x",
        ):
            expect(_refusal({}, host)).different(None)

    def test_the_name_comes_before_the_site(self) -> None:
        refusal = _refusal({"Sec-Fetch-Site": "cross-site"}, "evil.example")
        expect(none_throws(refusal).code).to_equal("host_not_allowed")


def none_throws(value: object) -> origin.Refusal:
    assert isinstance(value, origin.Refusal)
    return value


class SlicerPrefixTest(TestCase):
    def test_every_module_that_names_the_slicer_routes_agrees(self) -> None:
        from mariner.server import early, https, provenance

        expect(origin.SLICER_PREFIX).to_equal("/uvtools/")
        expect(origin.SLICER_PREFIXES).to_equal(("/uvtools/",))
        expect(origin.GUARDED_PREFIXES).to_equal(("/api/", "/uvtools/"))
        expect(early.UPLOAD_PREFIXES).to_equal(("/api/upload_file", "/uvtools/upload/"))
        expect(https._IN_THE_CLEAR).to_equal(("/uvtools/",))
        expect(provenance._FOR_SLICERS).to_equal("/uvtools")

    def test_it_is_where_the_provider_puts_its_routes(self) -> None:
        # The routes are put under the provider's name; what guards them
        # goes by the constant. The two must say the same.
        from mariner.server.providers.uvtools import UVToolsProvider

        expect(origin.SLICER_PREFIX).to_equal(f"/{UVToolsProvider().name}/")
