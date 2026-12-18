import os
import tempfile
import unittest
from pathlib import Path
from typing import List
from unittest.mock import patch

from pyexpect import expect
from pyfakefs.fake_filesystem_unittest import TestCase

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
            os.path.expanduser("~/.mariner/config.toml"),
            contents='files_directory = "/from/home"\n',
        )
        self.fs.create_file(
            "/etc/mariner/config.toml", contents='files_directory = "/from/etc"\n'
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
        # So that `sudo mariner set-password` acts on what the service uses.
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
            os.path.expanduser("~/.mariner/config.toml"),
            contents="[http]\nport = 6001\n",
        )
        expect(
            config.settings_files(
                True,
                config.HERE_SETTINGS,
                config.HOME_SETTINGS,
                config.PACKAGED_SETTINGS,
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
        # package, runs Mariner by hand: their folders and settings stay
        # those of a Mariner run by hand, for the commands as for Mariner.
        from types import SimpleNamespace

        for uid, service in ((110, 110), (999, 999), (1000, None), (1001, None)):
            found = SimpleNamespace(pw_uid=uid)
            with patch("mariner.config.pwd.getpwnam", return_value=found):
                expect((uid, _REAL_SERVICE_UID())).to_equal((uid, service))
        with patch("mariner.config.pwd.getpwnam", side_effect=KeyError("mariner")):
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

        # Not in /tmp: any account can make a folder there before Mariner
        # does, and what is there is gone at each restart.
        expect(config.get_cache_directory()).to_equal("/var/cache/mariner")
        expect(config.get_state_directory()).to_equal("/var/lib/mariner")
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
            "/etc/mariner/config.toml",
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
            "/etc/mariner/config.toml",
            contents='[http]\nallowed_origins = ["https://printer.example.org"]\n',
        )
        expect(config.get_http_allowed_origins()).to_equal(
            ["https://printer.example.org"]
        )

    def test_one_address_of_mariner_s_page_can_be_given_alone(self) -> None:
        self.fs.create_file(
            "/etc/mariner/config.toml",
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
            "/etc/mariner/config.toml",
            contents="[uvtools]\nenabled = false\n[sdcp]\nenabled = false\n",
        )
        expect(config.get_uvtools_enabled()).to_equal(False)
        expect(config.get_sdcp_enabled()).to_equal(False)

    def test_a_switch_set_to_something_else_than_true_or_false_is_off(self) -> None:
        # Written "false" between quotes, it would otherwise count as on.
        self.fs.create_file(
            "/etc/mariner/config.toml",
            contents='[uvtools]\nenabled = "false"\n[sdcp]\nenabled = "no"\n',
        )
        expect(config.get_uvtools_enabled()).to_equal(False)
        expect(config.get_sdcp_enabled()).to_equal(False)

    def test_host_names_can_be_allowed(self) -> None:
        expect(config.get_http_allowed_hosts()).to_equal([])
        config._get_config.cache_clear()
        self.fs.create_file(
            "/etc/mariner/config.toml",
            contents='[http]\nallowed_hosts = ["printer.example.org", "*"]\n',
        )
        expect(config.get_http_allowed_hosts()).to_equal(["printer.example.org", "*"])
        self.fs.remove("/etc/mariner/config.toml")
        config._get_config.cache_clear()
        # One name given without the brackets is one name.
        self.fs.create_file(
            "/etc/mariner/config.toml",
            contents='[http]\nallowed_hosts = "printer.example.org"\n',
        )
        expect(config.get_http_allowed_hosts()).to_equal(["printer.example.org"])

    def test_an_upload_limit_that_makes_no_sense_is_the_default(self) -> None:
        for number, value in enumerate(("0", "-5", '"big"', "1.5", "true")):
            config._get_config.cache_clear()
            self.fs.create_file(
                "/etc/mariner/config.toml",
                contents=f"[http]\nmax_upload_size_mb = {value}\n",
            )
            expect(config.get_max_upload_bytes()).to_equal(2048 * 1024 * 1024)
            self.fs.remove("/etc/mariner/config.toml")

    def test_settings_that_are_passed_over_are_named(self) -> None:
        expect(config.ignored_settings()).to_equal([])
        config._get_config.cache_clear()
        self.fs.create_file(
            "/etc/mariner/config.toml",
            contents='[http]\nmax_upload_size_mb = "4096"\n'
            '[uvtools]\nenabled = "false"\n[sdcp]\nenabled = 1\n',
        )
        named = " ".join(config.ignored_settings())
        for setting in ("max_upload_size_mb", "[uvtools] enabled", "[sdcp] enabled"):
            expect(setting in named).to_equal(True)

    def test_can_customize_files_directory(self) -> None:
        self.fs.create_file(
            "/etc/mariner/config.toml",
            contents="""
files_directory = "/var/mariner"
            """,
        )
        expect(config.get_files_directory()).to_equal(Path("/var/mariner"))

    def test_an_account_with_no_home_at_all_reads_the_other_places(self) -> None:
        # No HOME, and an account the system has no line for.
        self.fs.create_file(
            "/etc/mariner/config.toml", contents='files_directory = "/srv/files"\n'
        )
        with patch(
            "pyfakefs.fake_pathlib.FakePath.expanduser",
            side_effect=RuntimeError("Could not determine home directory."),
        ):
            expect(config.get_files_directory()).to_equal(Path("/srv/files"))

    def test_reads_config_from_home_directory(self) -> None:
        self.fs.create_file(
            Path("~/.mariner/config.toml").expanduser(),
            contents="""
files_directory = "/home/mariner/files"
            """,
        )
        self.fs.create_file(
            "/etc/mariner/config.toml",
            contents="""
files_directory = "/var/mariner"
            """,
        )
        expect(config.get_files_directory()).to_equal(Path("/home/mariner/files"))

    def test_can_customize_printer_settings(self) -> None:
        self.fs.create_file(
            "/etc/mariner/config.toml",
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
            "/etc/mariner/config.toml",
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
            "/etc/mariner/config.toml",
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
            "/etc/mariner/config.toml",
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
            "/etc/mariner/config.toml",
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
            "/etc/mariner/config.toml",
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
            "/etc/mariner/config.toml",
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
            "/etc/mariner/config.toml",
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
                "/etc/mariner/config.toml", contents=f"[https]\nport = {given}\n"
            )
            expect(config.get_https_port()).to_equal(5443)
            expect("[https] port" in " ".join(config.ignored_settings())).to_equal(True)
            self.fs.remove("/etc/mariner/config.toml")

    def test_can_say_where_things_are_kept(self) -> None:
        self.fs.create_file(
            "/etc/mariner/config.toml",
            contents="""
[state]
directory = "/srv/mariner"

[sdcp]
history_path = "/srv/history.json"
            """,
        )
        expect(config.get_state_directory()).to_equal("/srv/mariner")
        expect(config.get_sdcp_history_path()).to_equal(Path("/srv/history.json"))

    def test_can_customize_cache_settings(self) -> None:
        self.fs.create_file(
            "/etc/mariner/config.toml",
            contents="""
[cache]
directory = "/dev/shm/mariner/"
            """,
        )
        expect(config.get_cache_directory()).to_equal("/dev/shm/mariner/")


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

    def _usable_when(self, answer: bool):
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
