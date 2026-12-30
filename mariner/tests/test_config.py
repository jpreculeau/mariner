import os
import tempfile
import unittest
from pathlib import Path
from typing import Callable, List
from unittest.mock import patch

from pyexpect import expect
from pyfakefs.fake_filesystem_unittest import TestCase
from pyfakefs.helpers import reset_ids, set_uid

from mariner import config

# The real one: the tests below run with another in its place.
_REAL_SERVICE_UID = config.service_uid


class ConfigurationTest(TestCase):
    def setUp(self) -> None:
        config._get_config.cache_clear()
        # What a test reads is not left for the next one.
        self.addCleanup(config._get_config.cache_clear)
        # Whether or not the computer the tests run on has the service.
        no_service = patch("mariner.config.service_uid", return_value=None)
        no_service.start()
        self.addCleanup(no_service.stop)
        self.setUpPyfakefs()

    # -- whose settings are read: the service's, or those of a run by hand ----

    def _three_settings_files(self) -> None:
        # Each names another folder, so that the one read can be told.
        here = Path(os.getcwd()) / "config.toml"
        self.fs.create_file(str(here), contents='files_directory = "/from/here"\n')
        self.fs.create_file(
            os.path.expanduser("~/.meepearl/config.toml"),
            contents='files_directory = "/from/home"\n',
        )
        self.fs.create_file(
            "/etc/meepearl/config.toml", contents='files_directory = "/from/etc"\n'
        )

    def _files_directory_as(self, euid: int, service: object) -> Path:
        config._get_config.cache_clear()
        self.addCleanup(config._get_config.cache_clear)
        with patch("os.geteuid", return_value=euid), patch(
            "mariner.config.service_uid", return_value=service
        ):
            return config.get_files_directory()

    def test_the_service_reads_the_packaged_settings_alone(self) -> None:
        self._three_settings_files()
        expect(self._files_directory_as(999, 999)).to_equal(Path("/from/etc"))

    def test_root_reads_the_packaged_settings_alone_where_the_service_is_installed(
        self,
    ) -> None:
        # So that `sudo meepearl set-password` acts on what the service uses.
        self._three_settings_files()
        expect(self._files_directory_as(0, 999)).to_equal(Path("/from/etc"))

    def test_root_without_the_service_still_reads_the_folder_it_runs_from_first(
        self,
    ) -> None:
        self._three_settings_files()
        expect(self._files_directory_as(0, None)).to_equal(Path("/from/here"))

    def test_another_account_reads_as_before_where_the_service_is_installed(
        self,
    ) -> None:
        self._three_settings_files()
        expect(self._files_directory_as(1000, 999)).to_equal(Path("/from/here"))

    def test_the_service_with_no_packaged_settings_reads_none(self) -> None:
        self.fs.create_file("config.toml", contents="[http]\nport = 6000\n")
        self.fs.create_file(
            os.path.expanduser("~/.meepearl/config.toml"),
            contents="[http]\nport = 6001\n",
        )
        expect(
            config.settings_files(
                True,
                config.HERE_SETTINGS,
                config.HOME_SETTINGS,
                config.PACKAGED_SETTINGS,
                config.DROP_INS,
                0,
            )
        ).to_equal([])
        config._get_config.cache_clear()
        self.addCleanup(config._get_config.cache_clear)
        with patch("os.geteuid", return_value=999), patch(
            "mariner.config.service_uid", return_value=999
        ):
            expect(config.get_http_port()).to_equal(5050)

    def test_who_reads_the_settings_of_the_service(self) -> None:
        for euid, service, reads in [
            (0, None, False),
            (1000, None, False),
            (0, 999, True),
            (999, 999, True),
            (1000, 999, False),
        ]:
            expect(config.runs_for_the_service(euid, service)).to_equal(reads)

    def test_the_account_of_the_service_is_one_nobody_signs_in_with(self) -> None:
        # The package makes a system account, numbered under 1000. Someone
        # whose own account has that name, on a computer without the
        # package, runs Meepearl by hand: their folders and settings stay
        # those of a Meepearl run by hand, for the commands as for Meepearl.
        from types import SimpleNamespace

        for uid, service in ((110, 110), (999, 999), (1000, None), (1001, None)):
            found = SimpleNamespace(pw_uid=uid)
            with patch("mariner.config.pwd.getpwnam", return_value=found):
                expect((uid, _REAL_SERVICE_UID())).to_equal((uid, service))
        with patch("mariner.config.pwd.getpwnam", side_effect=KeyError("meepearl")):
            expect(_REAL_SERVICE_UID()).to_equal(None)

    def test_the_service_has_no_spare_folder(self) -> None:
        expect(config.state_fallbacks(True)).to_equal([])
        with patch("mariner.config.STATE_FALLBACKS", ["/spare"]):
            expect(config.state_fallbacks(False)).to_equal(["/spare"])
            expect(config.state_fallbacks(True)).to_equal([])

    def test_default_values(self) -> None:
        expect(config.get_files_directory()).to_equal(Path("/mnt/usb_share"))

        expect(config.get_printer_display_name()).to_equal(None)
        expect(config.get_printer_serial_port()).to_equal("/dev/serial0")
        expect(config.get_printer_baudrate()).to_equal(115200)

        expect(config.get_http_host()).to_equal("0.0.0.0")
        expect(config.get_http_port()).to_equal(5050)

        # Not in /tmp: any account can make a folder there before Meepearl
        # does, and what is there is gone at each restart.
        expect(config.get_cache_directory()).to_equal("/var/cache/meepearl")
        expect(config.get_state_directory()).to_equal("/var/lib/meepearl")
        # Kept with what lasts, unless a place is named for it.
        expect(config.get_sdcp_history_path()).to_equal(None)

        expect(config.get_max_upload_bytes()).to_equal(2048 * 1024 * 1024)
        expect(config.get_spool_directory()).to_equal("/var/tmp")

        # The page is encrypted unless it is said not to be.
        expect(config.get_https_enabled()).to_equal(True)
        expect(config.get_https_port()).to_equal(5443)
        expect(config.get_https_certificate()).to_equal(None)
        expect(config.get_https_key()).to_equal(None)

    def test_can_customize_the_upload_limit_and_where_uploads_wait(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[http]
max_upload_size_mb = 300
spool_directory = "/srv/spool"
            """,
        )
        expect(config.get_max_upload_bytes()).to_equal(300 * 1024 * 1024)
        expect(config.get_spool_directory()).to_equal("/srv/spool")

    def test_addresses_of_mariner_s_page_can_be_listed(self) -> None:
        expect(config.get_http_allowed_origins()).to_equal([])
        config._get_config.cache_clear()
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents='[http]\nallowed_origins = ["https://printer.example.org"]\n',
        )
        expect(config.get_http_allowed_origins()).to_equal(
            ["https://printer.example.org"]
        )

    def test_one_address_of_mariner_s_page_can_be_given_alone(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents='[http]\nallowed_origins = "https://printer.example.org"\n',
        )
        expect(config.get_http_allowed_origins()).to_equal(
            ["https://printer.example.org"]
        )

    def test_slicer_interfaces_can_be_switched_off(self) -> None:
        expect(config.get_uvtools_enabled()).to_equal(True)
        expect(config.get_sdcp_enabled()).to_equal(True)
        config._get_config.cache_clear()
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="[uvtools]\nenabled = false\n[sdcp]\nenabled = false\n",
        )
        expect(config.get_uvtools_enabled()).to_equal(False)
        expect(config.get_sdcp_enabled()).to_equal(False)

    def test_a_switch_set_to_something_else_than_true_or_false_is_off(self) -> None:
        # Written "false" between quotes, it would otherwise count as on.
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents='[uvtools]\nenabled = "false"\n[sdcp]\nenabled = "no"\n',
        )
        expect(config.get_uvtools_enabled()).to_equal(False)
        expect(config.get_sdcp_enabled()).to_equal(False)

    def test_host_names_can_be_allowed(self) -> None:
        expect(config.get_http_allowed_hosts()).to_equal([])
        config._get_config.cache_clear()
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents='[http]\nallowed_hosts = ["printer.example.org", "*"]\n',
        )
        expect(config.get_http_allowed_hosts()).to_equal(["printer.example.org", "*"])
        self.fs.remove("/etc/meepearl/config.toml")
        config._get_config.cache_clear()
        # One name given without the brackets is one name.
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents='[http]\nallowed_hosts = "printer.example.org"\n',
        )
        expect(config.get_http_allowed_hosts()).to_equal(["printer.example.org"])

    def test_an_upload_limit_that_makes_no_sense_is_the_default(self) -> None:
        for number, value in enumerate(("0", "-5", '"big"', "1.5", "true")):
            config._get_config.cache_clear()
            self.fs.create_file(
                "/etc/meepearl/config.toml",
                contents=f"[http]\nmax_upload_size_mb = {value}\n",
            )
            expect(config.get_max_upload_bytes()).to_equal(2048 * 1024 * 1024)
            self.fs.remove("/etc/meepearl/config.toml")

    def test_settings_that_are_passed_over_are_named(self) -> None:
        expect(config.ignored_settings()).to_equal([])
        config._get_config.cache_clear()
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents='[http]\nmax_upload_size_mb = "4096"\n'
            '[uvtools]\nenabled = "false"\n[sdcp]\nenabled = 1\n',
        )
        named = " ".join(config.ignored_settings())
        for setting in ("max_upload_size_mb", "[uvtools] enabled", "[sdcp] enabled"):
            expect(setting in named).to_equal(True)

    def test_resin_prices_are_read_and_none_by_default(self) -> None:
        expect(config.get_resin_price_per_litre()).to_equal(None)
        expect(config.get_resin_price_per_kg()).to_equal(None)
        config._get_config.cache_clear()
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="[resin]\nprice_per_litre = 55\nprice_per_kg = 49.5\n",
        )
        expect(config.get_resin_price_per_litre()).to_equal(55.0)
        expect(config.get_resin_price_per_kg()).to_equal(49.5)
        expect(config.ignored_settings()).to_equal([])

    def test_a_resin_price_that_is_not_a_price_is_passed_over_and_named(self) -> None:
        for value in ('"40"', "true", "0", "-3", "inf", "nan"):
            config._get_config.cache_clear()
            self.fs.create_file(
                "/etc/meepearl/config.toml",
                contents=f"[resin]\nprice_per_litre = {value}\n"
                f"price_per_kg = {value}\n",
            )
            expect((value, config.get_resin_price_per_litre())).to_equal((value, None))
            expect((value, config.get_resin_price_per_kg())).to_equal((value, None))
            named = " ".join(config.ignored_settings())
            for setting in ("[resin] price_per_litre", "[resin] price_per_kg"):
                expect((value, setting in named)).to_equal((value, True))
            self.fs.remove("/etc/meepearl/config.toml")

    def test_resin_currency_follows_an_explicit_setting(self) -> None:
        config._get_config.cache_clear()
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents='[resin]\nprice_per_kg = 40\ncurrency = "gbp"\n',
        )
        # Written lower case, read as the ISO code.
        expect(config.get_resin_currency()).to_equal("GBP")

    def test_resin_currency_follows_the_system_locale_when_unset(self) -> None:
        # Only the locale variables are set, so /etc/default/locale (absent
        # here) and the rest of the environment do not sway the result.
        quiet = {"LC_ALL": "", "LC_MONETARY": ""}
        with patch.dict(os.environ, {**quiet, "LANG": "fr_FR.UTF-8"}):
            expect(config.get_resin_currency()).to_equal("EUR")
        with patch.dict(os.environ, {**quiet, "LANG": "en_GB.UTF-8"}):
            expect(config.get_resin_currency()).to_equal("GBP")

    def test_a_currency_that_is_not_one_is_passed_over_and_named(self) -> None:
        quiet = {"LC_ALL": "", "LC_MONETARY": "", "LANG": "fr_FR.UTF-8"}
        for value in ('"euros"', '"E1R"', '""', "12", "true"):
            config._get_config.cache_clear()
            self.fs.create_file(
                "/etc/meepearl/config.toml", contents=f"[resin]\ncurrency = {value}\n"
            )
            with patch.dict(os.environ, quiet):
                expect((value, config.get_resin_currency())).to_equal((value, "EUR"))
            named = " ".join(config.ignored_settings())
            expect((value, "[resin] currency" in named)).to_equal((value, True))
            self.fs.remove("/etc/meepearl/config.toml")

    def test_resin_currency_is_read_where_a_service_has_no_locale(self) -> None:
        self.fs.create_file(
            "/etc/default/locale", contents='# written by hand\nLANG="fr_FR.UTF-8"\n'
        )
        with patch.dict(os.environ, {"LC_ALL": "", "LC_MONETARY": "", "LANG": "C"}):
            expect(config.get_resin_currency()).to_equal("EUR")

    def test_a_locale_file_that_is_not_utf_8_does_no_harm(self) -> None:
        self.fs.create_file(
            "/etc/default/locale", contents=b"# \xe9\nLANG=fr_FR.ISO-8859-1\n"
        )
        with patch.dict(os.environ, {"LC_ALL": "", "LC_MONETARY": "", "LANG": ""}):
            expect(config.get_resin_currency()).to_equal("EUR")

    def test_the_locale_variables_are_ranked_as_the_system_ranks_them(self) -> None:
        self.fs.create_file("/etc/default/locale", contents="LC_ALL=pl_PL.UTF-8\n")
        ranked = [("LC_ALL", "en_GB", "GBP"), ("LC_MONETARY", "de_CH", "CHF")]
        ranked.append(("LANG", "fr_FR", "EUR"))
        for first in range(3):
            values = {name: "" for name, _, _ in ranked}
            values.update({name: place for name, place, _ in ranked[first:]})
            with patch.dict(os.environ, values):
                expect(config.get_resin_currency()).to_equal(ranked[first][2])

    def test_a_locale_with_no_place_leaves_it_to_the_next(self) -> None:
        values = {"LC_ALL": "C.UTF-8", "LC_MONETARY": "", "LANG": "ast_ES.UTF-8"}
        with patch.dict(os.environ, values):
            expect(config.get_resin_currency()).to_equal("EUR")

    def test_resin_currency_is_none_for_an_unknown_place(self) -> None:
        quiet = {"LC_ALL": "", "LC_MONETARY": ""}
        with patch.dict(os.environ, {**quiet, "LANG": "xx_ZZ.UTF-8"}):
            expect(config.get_resin_currency()).to_equal(None)
        with patch.dict(os.environ, {**quiet, "LANG": "C"}):
            expect(config.get_resin_currency()).to_equal(None)

    def test_can_customize_files_directory(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
files_directory = "/var/meepearl"
            """,
        )
        expect(config.get_files_directory()).to_equal(Path("/var/meepearl"))

    def test_an_account_with_no_home_at_all_reads_the_other_places(self) -> None:
        # No HOME, and an account the system has no line for.
        self.fs.create_file(
            "/etc/meepearl/config.toml", contents='files_directory = "/srv/files"\n'
        )
        with patch(
            "pyfakefs.fake_pathlib.FakePath.expanduser",
            side_effect=RuntimeError("Could not determine home directory."),
        ):
            expect(config.get_files_directory()).to_equal(Path("/srv/files"))

    def test_reads_config_from_home_directory(self) -> None:
        self.fs.create_file(
            Path("~/.meepearl/config.toml").expanduser(),
            contents="""
files_directory = "/home/meepearl/files"
            """,
        )
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
files_directory = "/var/meepearl"
            """,
        )
        expect(config.get_files_directory()).to_equal(Path("/home/meepearl/files"))

    def test_can_customize_printer_settings(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[printer]
display_name = "Elegoo Mars"
serial_port = "/dev/ttyUSB0"
baudrate = 9600
            """,
        )
        expect(config.get_printer_display_name()).to_equal("Elegoo Mars")
        expect(config.get_printer_serial_port()).to_equal("/dev/ttyUSB0")
        expect(config.get_printer_baudrate()).to_equal(9600)

    def test_can_customize_http_settings(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[http]
host = "127.0.0.1"
port = 80
            """,
        )
        expect(config.get_http_host()).to_equal("127.0.0.1")
        expect(config.get_http_port()).to_equal(80)

    def test_can_customize_https_settings(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[https]
enabled = false
port = 443
certificate = "/etc/ssl/printer.pem"
key = "/etc/ssl/private/printer.key"
            """,
        )
        expect(config.get_https_enabled()).to_equal(False)
        expect(config.get_https_port()).to_equal(443)
        expect(config.get_https_certificate()).to_equal("/etc/ssl/printer.pem")
        expect(config.get_https_key()).to_equal("/etc/ssl/private/printer.key")

    def test_https_settings_that_are_passed_over_are_named(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[https]
enabled = "no"
certificate = "/etc/ssl/printer.pem"
            """,
        )
        # Not switched off by something that is neither true nor false:
        # the page would go in the clear without anyone having said so.
        expect(config.get_https_enabled()).to_equal(True)
        said = " ".join(config.ignored_settings())
        expect("[https] enabled" in said).to_equal(True)
        # One without the other is of no use.
        expect(config.get_https_certificate()).to_equal(None)
        expect("[https] certificate" in said).to_equal(True)

    def test_the_public_name_and_port_are_read(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[internet]
public_name = "Saturn.Example.org."
public_port = 8443
            """,
        )
        expect(config.get_public_name()).to_equal("saturn.example.org")
        expect(config.get_public_port()).to_equal(8443)
        expect(config.ignored_settings()).to_equal([])

    def test_a_public_name_or_port_that_is_none_is_passed_over_and_named(
        self,
    ) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[internet]
public_name = "https://saturn.example.org/"
public_port = 70000
            """,
        )
        expect(config.get_public_name()).to_equal(None)
        expect(config.get_public_port()).to_equal(443)
        said = " ".join(config.ignored_settings())
        expect("[internet] public_name" in said).to_equal(True)
        expect("[internet] public_port" in said).to_equal(True)

    def test_nothing_is_said_of_the_internet_by_default(self) -> None:
        expect(config.get_local_networks()).to_equal([])
        expect(config.get_not_local()).to_equal([])
        expect(config.get_host_commands_from_internet()).to_equal(False)
        expect(config.get_public_name()).to_equal(None)
        expect(config.get_public_port()).to_equal(443)

    def test_can_say_what_is_local_and_what_is_not(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[internet]
local_networks = ["203.0.113.0/24"]
not_local = ["192.168.1.1", "127.0.0.0/8"]
host_commands = true
            """,
        )
        expect(config.get_local_networks()).to_equal(["203.0.113.0/24"])
        expect(config.get_not_local()).to_equal(["192.168.1.1", "127.0.0.0/8"])
        expect(config.get_host_commands_from_internet()).to_equal(True)
        expect(config.ignored_settings()).to_equal([])

    def test_internet_settings_that_are_passed_over_are_named(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[internet]
local_networks = ["203.0.113.0/24", "everything"]
not_local = "192.168.1.1"
host_commands = "yes"
            """,
        )
        # What can be read is used, the rest is said.
        expect(config.get_local_networks()).to_equal(["203.0.113.0/24"])
        expect(config.get_not_local()).to_equal([])
        # Not allowed by something that is neither true nor false.
        expect(config.get_host_commands_from_internet()).to_equal(False)
        said = " ".join(config.ignored_settings())
        expect("[internet] local_networks" in said).to_equal(True)
        expect("'everything'" in said).to_equal(True)
        expect("[internet] not_local" in said).to_equal(True)
        expect("[internet] host_commands" in said).to_equal(True)

    def test_a_port_for_https_that_is_not_one_is_the_default(self) -> None:
        for given in ('"abc"', "70000", "0", "true"):
            config._get_config.cache_clear()
            self.fs.create_file(
                "/etc/meepearl/config.toml", contents=f"[https]\nport = {given}\n"
            )
            expect(config.get_https_port()).to_equal(5443)
            expect("[https] port" in " ".join(config.ignored_settings())).to_equal(True)
            self.fs.remove("/etc/meepearl/config.toml")

    def test_can_say_where_things_are_kept(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[state]
directory = "/srv/meepearl"

[sdcp]
history_path = "/srv/history.json"
            """,
        )
        expect(config.get_state_directory()).to_equal("/srv/meepearl")
        expect(config.get_sdcp_history_path()).to_equal(Path("/srv/history.json"))

    def test_can_customize_cache_settings(self) -> None:
        self.fs.create_file(
            "/etc/meepearl/config.toml",
            contents="""
[cache]
directory = "/dev/shm/meepearl/"
            """,
        )
        expect(config.get_cache_directory()).to_equal("/dev/shm/meepearl/")


class StateDirectoriesTest(unittest.TestCase):
    """Which folder the state is read from, and written to."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = os.path.realpath(temporary.name)
        self.wanted = os.path.join(self.root, "wanted")
        self.own = os.path.join(self.root, "own")
        self.asked: List[str] = []
        patcher = patch.object(config, "get_state_directory", return_value=self.wanted)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _usable_when(self, answer: bool) -> Callable[[str], bool]:
        def usable(folder: str) -> bool:
            self.asked.append(folder)
            return answer

        return usable

    def test_the_folders_are_the_one_asked_for_then_the_fallbacks(self) -> None:
        expect(config.state_directories([self.own])).to_equal([self.wanted, self.own])
        with patch.dict(os.environ, {"HOME": self.root}):
            expect(config.state_directories(["~/x"])).to_equal(
                [self.wanted, os.path.join(self.root, "x")]
            )

    def test_the_folder_read_is_the_one_asked_for_when_it_is_there(self) -> None:
        os.mkdir(self.wanted)
        os.mkdir(self.own)

        found = config.state_directory_to_read([self.own], self._usable_when(True))

        expect(found).to_equal(self.wanted)
        expect(self.asked).to_equal([self.wanted])

    def test_no_folder_is_read_when_the_one_asked_for_is_there_and_not_usable(
        self,
    ) -> None:
        os.mkdir(self.wanted)
        os.mkdir(self.own)

        found = config.state_directory_to_read([self.own], self._usable_when(False))

        expect(found).to_equal(None)
        # No fallback is tried.
        expect(self.asked).to_equal([self.wanted])

    def test_no_folder_is_read_while_the_one_asked_for_can_still_be_made(
        self,
    ) -> None:
        os.mkdir(self.own)

        with patch.object(
            config, "state_directory_can_be_made", return_value=True
        ) as can_be_made:
            found = config.state_directory_to_read([self.own], self._usable_when(True))

        expect(found).to_equal(None)
        expect(self.asked).to_equal([])
        can_be_made.assert_called_once_with(self.wanted)

    def test_the_fallback_is_read_when_the_one_asked_for_cannot_be_made(
        self,
    ) -> None:
        os.mkdir(self.own)

        with patch.object(config, "state_directory_can_be_made", return_value=False):
            found = config.state_directory_to_read([self.own], self._usable_when(True))

        expect(found).to_equal(self.own)
        expect(self.asked).to_equal([self.own])

    def test_a_fallback_that_is_not_a_folder_is_not_read(self) -> None:
        with open(self.own, "w") as file:
            file.write("")

        with patch.object(config, "state_directory_can_be_made", return_value=False):
            found = config.state_directory_to_read(
                [self.own, os.path.join(self.root, "missing")],
                self._usable_when(True),
            )

        expect(found).to_equal(None)
        expect(self.asked).to_equal([])

    def test_the_folder_written_is_the_first_usable_one(self) -> None:
        other = os.path.join(self.root, "other")

        def usable(folder: str) -> bool:
            self.asked.append(folder)
            return folder == self.own

        found = config.state_directory_to_write([self.own, other], usable)

        expect(found).to_equal(self.own)
        expect(self.asked).to_equal([self.wanted, self.own])

    def test_no_folder_is_written_when_none_is_usable(self) -> None:
        found = config.state_directory_to_write([self.own], self._usable_when(False))

        expect(found).to_equal(None)
        expect(self.asked).to_equal([self.wanted, self.own])


FOLDER = "/etc/meepearl/config.d"


class DropInsTest(TestCase):
    """Files in /etc/meepearl/config.d, read after the packaged settings.

    An installation script puts its settings there so that the file the
    package ships, which the owner may have changed, is never edited.
    """

    def setUp(self) -> None:
        config._get_config.cache_clear()
        self.addCleanup(config._get_config.cache_clear)
        no_service = patch("mariner.config.service_uid", return_value=None)
        no_service.start()
        self.addCleanup(no_service.stop)
        # Not left to the umask of whoever runs the tests: the pretend system
        # takes the real one, so that what it makes is not open to a group.
        # (Put back after the pretend system is gone.)
        self.addCleanup(os.umask, os.umask(0o022))
        self.setUpPyfakefs()
        # What the tests make belongs to root, as what the package ships.
        set_uid(0)
        self.addCleanup(reset_ids)

    def _packaged(self, text: str = "") -> None:
        self.fs.create_file("/etc/meepearl/config.toml", contents=text)

    def _folder(self, mode: int = 0o755) -> None:
        if not os.path.isdir(FOLDER):
            self.fs.create_dir(FOLDER)
            # Not left to the umask of the pretend system.
            os.chmod(FOLDER, mode)

    def _drop_in(self, name: str, text: str, mode: int = 0o644) -> str:
        self._folder()
        path = f"{FOLDER}/{name}"
        self.fs.create_file(path, contents=text)
        os.chmod(path, mode)
        return path

    def _theirs(self, name: str) -> str:
        # A file that is not root's: one of the ways a drop-in is refused.
        path = self._drop_in(name, "")
        os.chown(path, 1000, 1000)
        return path

    def _read(self) -> object:
        config._get_config.cache_clear()
        return config._get_config()

    def _port(self) -> int:
        self._read()
        return config.get_http_port()

    def _passed_over(self) -> List[str]:
        self._read()
        return config.ignored_settings()

    # -- what a drop-in changes -------------------------------------------------

    def test_a_drop_in_sets_a_value_the_packaged_settings_do_not_have(self) -> None:
        self._packaged('log_level = "INFO"\n')
        self._drop_in("10-name.toml", "[internet]\npublic_name = 'a.example.org'\n")
        self._read()
        expect(config.get_public_name()).to_equal("a.example.org")
        expect(config.get_log_level()).to_equal("INFO")

    def test_a_drop_in_changes_one_key_of_a_table_and_the_others_stay(self) -> None:
        # Merged key by key: a drop-in that sets the port must not take the
        # host the packaged file gives away.
        self._packaged('[http]\nhost = "127.0.0.1"\nport = 5050\n')
        self._drop_in("10-port.toml", "[http]\nport = 6000\n")
        self._read()
        expect(config.get_http_port()).to_equal(6000)
        expect(config.get_http_host()).to_equal("127.0.0.1")

    def test_the_later_name_wins_where_two_drop_ins_set_the_same_key(self) -> None:
        self._packaged()
        self._drop_in("10-a.toml", "[http]\nport = 6001\n")
        self._drop_in("20-b.toml", "[http]\nport = 6002\n")
        expect(self._port()).to_equal(6002)

    def test_drop_ins_go_by_the_order_of_their_names_not_of_their_numbers(self) -> None:
        # Sorted as text: "9-x" comes after "10-a", as `ls` shows them.
        self._packaged()
        self._drop_in("9-x.toml", "[http]\nport = 6009\n")
        self._drop_in("10-a.toml", "[http]\nport = 6010\n")
        expect(self._port()).to_equal(6009)

    def test_an_array_is_replaced_not_added_to(self) -> None:
        self._packaged('[http]\nallowed_hosts = ["a.example.org"]\n')
        self._drop_in("10-hosts.toml", '[http]\nallowed_hosts = ["b.example.org"]\n')
        self._read()
        expect(config.get_http_allowed_hosts()).to_equal(["b.example.org"])

    def test_a_value_of_another_kind_replaces_a_table(self) -> None:
        # Not a table over a table: the later file wins whole.
        self._packaged("[http]\nport = 5050\n")
        self._drop_in("10-odd.toml", "http = 3\n")
        expect(self._read()).to_equal({"http": 3})

    def test_merging_leaves_what_it_was_given_as_it_was(self) -> None:
        base = {"a": {"b": 1, "c": 2}}
        over = {"a": {"b": 5}, "d": 1}
        expect(config._merged(base, over)).to_equal({"a": {"b": 5, "c": 2}, "d": 1})
        expect(base).to_equal({"a": {"b": 1, "c": 2}})
        expect(over).to_equal({"a": {"b": 5}, "d": 1})

    # -- what is passed over without a word ------------------------------------

    def test_what_is_not_a_drop_in_is_ignored_silently(self) -> None:
        self._packaged()
        self._drop_in(".hidden.toml", "[http]\nport = 6001\n")
        self._drop_in("x.toml.dpkg-old", "[http]\nport = 6002\n")
        self._drop_in("x.toml~", "[http]\nport = 6003\n")
        self._drop_in("notes.txt", "[http]\nport = 6004\n")
        self.fs.create_file(f"{FOLDER}/sub.toml/inside.toml", contents="a = 1\n")
        expect(self._port()).to_equal(5050)
        expect(config.ignored_settings()).to_equal([])

    # -- what is skipped, with a line, the rest being read ---------------------

    def _the_rest_is_read_and_one_line_says(self, bad: str, why: str) -> None:
        self._drop_in("90-fine.toml", "[http]\nport = 6090\n")
        lines = self._passed_over()
        expect(config.get_http_port()).to_equal(6090)
        expect(lines).to_equal([f"{bad} is not read: {why}"])

    def test_a_link_to_a_valid_file_elsewhere_is_not_read(self) -> None:
        self._packaged()
        self.fs.create_file("/elsewhere.toml", contents="[http]\nport = 6001\n")
        self._folder()
        self.fs.create_symlink(f"{FOLDER}/10-link.toml", "/elsewhere.toml")
        self._the_rest_is_read_and_one_line_says(
            f"{FOLDER}/10-link.toml", "it is a link"
        )

    def test_a_file_of_another_account_is_not_read(self) -> None:
        self._packaged()
        path = self._drop_in("10-theirs.toml", "[http]\nport = 6001\n")
        os.chown(path, 1000, 1000)
        self._the_rest_is_read_and_one_line_says(path, "it does not belong to root")

    def test_a_file_that_is_not_toml_is_not_read(self) -> None:
        self._packaged()
        path = self._drop_in("10-bad.toml", "this is = = not toml\n")
        self._drop_in("90-fine.toml", "[http]\nport = 6090\n")
        lines = self._passed_over()
        expect(config.get_http_port()).to_equal(6090)
        expect(len(lines)).to_equal(1)
        expect(lines[0].startswith(f"{path} is not read: it is not TOML (")).to_equal(
            True
        )

    def test_each_drop_in_is_opened_once(self) -> None:
        # Looked at and read through one open file, and that once: opened
        # again to be read, it could be another file than the one that
        # was looked at.
        self._packaged()
        self._drop_in("10-a.toml", "[http]\nport = 6001\n")
        self._drop_in("20-b.toml", "[http]\nmax_upload_size_mb = 9\n")
        opened: List[str] = []
        real: Callable[[str, int], object] = config._load_drop_in

        def counted(path: str, owner_uid: int) -> object:
            opened.append(path)
            return real(path, owner_uid)

        with patch("mariner.config._load_drop_in", side_effect=counted):
            self._read()
        expect(sorted(opened)).to_equal([f"{FOLDER}/10-a.toml", f"{FOLDER}/20-b.toml"])
        expect(config.get_http_port()).to_equal(6001)

    def test_what_a_bad_file_holds_does_not_reach_the_log_as_it_is(self) -> None:
        # The words of the error quote the file: what moves the cursor or
        # clears a screen is written out, not sent.
        self._packaged()
        self._drop_in("10-bad.toml", "[\x1b[2J]\n")
        lines = self._passed_over()
        expect(len(lines)).to_equal(1)
        expect("\x1b" in lines[0]).to_equal(False)
        expect("\n" in lines[0]).to_equal(False)
        expect("is not TOML" in lines[0]).to_equal(True)

    def test_a_file_that_cannot_be_opened_is_not_read(self) -> None:
        self._packaged()
        path: str = self._drop_in("10-locked.toml", "[http]\nport = 6001\n")
        real_open: Callable[..., int] = os.open

        def refuse(name: str, *arguments: object, **keywords: object) -> int:
            if name == path:
                raise PermissionError(13, "Permission denied")
            return real_open(name, *arguments, **keywords)  # type: ignore

        with patch("os.open", side_effect=refuse):
            self._the_rest_is_read_and_one_line_says(
                path, "it cannot be read ([Errno 13] Permission denied)"
            )

    # -- the folder itself -----------------------------------------------------

    def test_without_the_folder_nothing_is_read_and_nothing_said(self) -> None:
        self._packaged("[http]\nport = 6000\n")
        expect(self._port()).to_equal(6000)
        expect(config.ignored_settings()).to_equal([])

    def test_a_link_to_a_folder_is_not_read_from(self) -> None:
        self._packaged()
        self.fs.create_file("/else/10-a.toml", contents="[http]\nport = 6001\n")
        self.fs.create_symlink(FOLDER, "/else")
        expect(self._passed_over()).to_equal([f"{FOLDER} is not read: it is a link"])
        expect(config.get_http_port()).to_equal(5050)

    def test_a_file_in_place_of_the_folder_is_not_read_from(self) -> None:
        self._packaged()
        self.fs.create_file(FOLDER, contents="")
        expect(self._passed_over()).to_equal(
            [f"{FOLDER} is not read: it is not a folder"]
        )

    def test_a_folder_of_another_account_is_not_read_from(self) -> None:
        self._packaged()
        self._drop_in("10-a.toml", "[http]\nport = 6001\n")
        os.chown(FOLDER, 1000, 1000)
        expect(self._passed_over()).to_equal(
            [f"{FOLDER} is not read: it does not belong to root"]
        )
        expect(config.get_http_port()).to_equal(5050)

    def test_the_account_that_owns_the_settings_can_be_another_than_root(self) -> None:
        self._packaged()
        self._drop_in("10-a.toml", "[http]\nport = 6001\n")
        os.chown(FOLDER, 1000, 1000)
        os.chown(f"{FOLDER}/10-a.toml", 1000, 1000)
        accepted, lines = config._drop_ins(FOLDER, 1000)
        expect(accepted).to_equal([f"{FOLDER}/10-a.toml"])
        expect(lines).to_equal([])

    # -- whose settings have drop-ins ------------------------------------------

    def _with_a_drop_in(self) -> None:
        self._drop_in("10-a.toml", "[http]\nport = 6001\n")

    def test_a_config_toml_of_the_running_folder_has_no_drop_ins(self) -> None:
        self._packaged("[http]\nport = 6000\n")
        self._with_a_drop_in()
        self.fs.create_file("config.toml", contents="[http]\nport = 6002\n")
        expect(self._port()).to_equal(6002)

    def test_the_file_of_the_home_folder_has_no_drop_ins(self) -> None:
        self._packaged("[http]\nport = 6000\n")
        self._with_a_drop_in()
        self.fs.create_file(
            os.path.expanduser("~/.meepearl/config.toml"),
            contents="[http]\nport = 6003\n",
        )
        expect(self._port()).to_equal(6003)

    def test_the_packaged_file_as_the_one_read_by_hand_has_drop_ins(self) -> None:
        self._packaged("[http]\nport = 6000\n")
        self._with_a_drop_in()
        expect(self._port()).to_equal(6001)

    def test_the_service_reads_drop_ins_even_with_no_packaged_file(self) -> None:
        self._with_a_drop_in()
        config._get_config.cache_clear()
        with patch("os.geteuid", return_value=999), patch(
            "mariner.config.service_uid", return_value=999
        ):
            expect(config.get_http_port()).to_equal(6001)

    def test_the_service_does_not_read_a_config_toml_of_the_running_folder(
        self,
    ) -> None:
        self._packaged()
        self._with_a_drop_in()
        self.fs.create_file("config.toml", contents="[http]\nport = 6002\n")
        config._get_config.cache_clear()
        with patch("os.geteuid", return_value=999), patch(
            "mariner.config.service_uid", return_value=999
        ):
            expect(config.get_http_port()).to_equal(6001)

    def test_settings_files_names_the_drop_ins_after_the_packaged_file(self) -> None:
        self._packaged()
        self._with_a_drop_in()
        self._drop_in("20-b.toml", "")
        found = config.settings_files(
            True, "x", "y", config.PACKAGED_SETTINGS, FOLDER, 0
        )
        expect(found).to_equal(
            ["/etc/meepearl/config.toml", f"{FOLDER}/10-a.toml", f"{FOLDER}/20-b.toml"]
        )

    # -- what is said ----------------------------------------------------------

    def test_the_lines_come_first_among_those_the_log_at_start_gives(self) -> None:
        self._packaged()
        path = self._theirs("10-theirs.toml")
        self._drop_in("20-odd.toml", "[http]\nmax_upload_size_mb = 0\n")
        lines = self._passed_over()
        expect(len(lines)).to_equal(2)
        expect(lines[0]).to_equal(f"{path} is not read: it does not belong to root")
        expect("max_upload_size_mb" in lines[1]).to_equal(True)

    def test_a_line_is_given_once_however_often_it_is_asked_for(self) -> None:
        self._packaged()
        self._theirs("10-theirs.toml")
        self._read()
        config.ignored_settings()
        expect(len(config.ignored_settings())).to_equal(1)

    def test_the_lines_are_gone_once_the_file_is_put_right_and_the_cache_cleared(
        self,
    ) -> None:
        self._packaged()
        path = self._theirs("10-theirs.toml")
        expect(len(self._passed_over())).to_equal(1)
        os.chown(path, 0, 0)
        expect(self._passed_over()).to_equal([])

    # -- what must not happen --------------------------------------------------

    def test_a_bad_drop_in_never_stops_the_settings_from_answering(self) -> None:
        self._packaged()
        self._drop_in("10-bad.toml", "= = =")
        self._theirs("20-theirs.toml")
        self.fs.create_symlink(f"{FOLDER}/30-link.toml", "/nowhere.toml")
        self._read()
        expect(config.get_http_port()).to_equal(5050)
        expect(config.get_files_directory()).to_equal(Path("/mnt/usb_share"))
        expect(config.get_https_enabled()).to_equal(True)
        expect(len(config.ignored_settings())).to_equal(3)


class DropInsOnTheRealFilesystemTest(unittest.TestCase):
    """What the pretend filesystem cannot show faithfully: a pipe that would
    wait for a writer, a link as the system itself refuses to follow it.
    The files belong to whoever runs the tests, so that is who owns them."""

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = os.path.join(directory.name, "config.d")
        os.mkdir(self.folder)
        os.chmod(self.folder, 0o755)
        self.elsewhere = os.path.join(directory.name, "elsewhere.toml")
        with open(self.elsewhere, "w") as file:
            file.write("[http]\nport = 6001\n")
        os.chmod(self.elsewhere, 0o644)
        self.uid = os.getuid()

    def _write(self, name: str, text: str, mode: int = 0o644) -> str:
        path = os.path.join(self.folder, name)
        with open(path, "w") as file:
            file.write(text)
        os.chmod(path, mode)
        return path

    def test_a_pipe_named_like_a_drop_in_is_not_read_and_does_not_wait(self) -> None:
        # Opened for reading without O_NONBLOCK, it would wait for ever
        # for someone to write to it, and Meepearl would never start.
        pipe = os.path.join(self.folder, "10-pipe.toml")
        os.mkfifo(pipe, 0o644)
        good = self._write("20-good.toml", "")
        accepted, lines = config._drop_ins(self.folder, self.uid)
        expect(accepted).to_equal([good])
        expect(lines).to_equal([f"{pipe} is not read: it is not a file"])

    def test_no_file_is_left_open_whatever_was_found(self) -> None:
        # Meepearl runs for months: a file left open at each look would
        # one day be one too many.
        self._write("10-good.toml", "[http]\nport = 6001\n")
        self._write("20-bad.toml", "this is = = not toml\n")
        self._write("30-theirs.toml", "", mode=0o664)
        os.mkfifo(os.path.join(self.folder, "40-pipe.toml"), 0o644)
        os.symlink(self.elsewhere, os.path.join(self.folder, "50-link.toml"))
        with open(os.path.join(self.folder, "60-bytes.toml"), "wb") as file:
            file.write(b"\xff\xfe")
        before = len(os.listdir("/proc/self/fd"))
        for _ in range(20):
            config._drop_ins(self.folder, self.uid)
        expect(len(os.listdir("/proc/self/fd"))).to_equal(before)

    def test_a_link_to_a_valid_file_elsewhere_is_refused_by_the_system(self) -> None:
        link = os.path.join(self.folder, "10-link.toml")
        os.symlink(self.elsewhere, link)
        accepted, lines = config._drop_ins(self.folder, self.uid)
        expect(accepted).to_equal([])
        expect(lines).to_equal([f"{link} is not read: it is a link"])

    def test_a_link_to_a_folder_is_not_read_from(self) -> None:
        other = os.path.join(os.path.dirname(self.folder), "other")
        os.mkdir(other)
        os.chmod(other, 0o755)
        with open(os.path.join(other, "10-a.toml"), "w"):
            pass
        link = os.path.join(os.path.dirname(self.folder), "linked")
        os.symlink(other, link)
        accepted, lines = config._drop_ins(link, self.uid)
        expect(accepted).to_equal([])
        expect(lines).to_equal([f"{link} is not read: it is a link"])

    def test_a_file_the_group_can_write_is_not_read(self) -> None:
        path = self._write("10-group.toml", "", 0o664)
        expect(config._drop_ins(self.folder, self.uid)).to_equal(
            ([], [f"{path} is not read: accounts other than root can change it"])
        )

    def test_a_file_anyone_can_write_is_not_read(self) -> None:
        path = self._write("10-world.toml", "", 0o646)
        expect(config._drop_ins(self.folder, self.uid)).to_equal(
            ([], [f"{path} is not read: accounts other than root can change it"])
        )

    def test_a_folder_the_group_can_write_in_is_not_read_from(self) -> None:
        # Whoever can write there can add a file, whatever the files' own mode.
        self._write("10-a.toml", "")
        os.chmod(self.folder, 0o775)
        expect(config._drop_ins(self.folder, self.uid)).to_equal(
            ([], [f"{self.folder} is not read: accounts other than root can change it"])
        )

    def test_a_file_of_the_account_that_owns_the_settings_is_read(self) -> None:
        good = self._write("10-good.toml", "")
        expect(config._drop_ins(self.folder, self.uid)).to_equal(([good], []))
