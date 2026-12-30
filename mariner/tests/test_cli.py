import errno
import io
import json
import os
import re
import shutil
import subprocess
import stat
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Callable, Iterator, List, Tuple, Union
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner import cli, config, passwords, totp, webauthn
from mariner.server import journal, passkeys, state

_REAL_SERVICE_UID = cli._service_uid
# Taken before any test patches it: the commands read the settings with it.
_REAL_GET_STATE_DIRECTORY = config.get_state_directory


class CommandLineTest(TestCase):
    def setUp(self) -> None:
        # Each command reads the settings (to say what was passed over): not
        # kept for the next test.
        config._get_config.cache_clear()
        self.addCleanup(config._get_config.cache_clear)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.state = self.root / "state"
        patcher = patch(
            "mariner.config.get_state_directory", return_value=str(self.state)
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        # Never the folder in the home of whoever runs the tests.
        fallbacks = patch("mariner.config.STATE_FALLBACKS", [str(self.root / "own")])
        fallbacks.start()
        self.addCleanup(fallbacks.stop)
        # Whether or not the computer the tests run on has the service.
        service = patch.object(cli, "_runs_under_another_account", return_value=False)
        service.start()
        self.addCleanup(service.stop)
        # Nor does the account of the service decide which settings are read.
        no_service = patch("mariner.config.service_uid", return_value=None)
        no_service.start()
        self.addCleanup(no_service.stop)
        # The files of the temporary folder are the real user's, while
        # the commands are run with another euid.
        self.owner = os.stat(self.root).st_uid
        account = patch.object(cli, "_service_uid", return_value=self.owner)
        account.start()
        self.addCleanup(account.stop)
        cost = patch.object(passwords, "SCRYPT_N", 2**4)
        cost.start()
        self.addCleanup(cost.stop)
        self.out = io.StringIO()

    def _run(
        self,
        *arguments: str,
        typed: Tuple[Union[str, Callable[[], str]], ...] = (),
        euid: int = 1000,
    ) -> int:
        answers: Iterator[Union[str, Callable[[], str]]] = iter(typed)

        def answer(prompt: str = "") -> str:
            # What is typed may depend on what was shown.
            given = next(answers)
            return given() if callable(given) else given

        # Not as an administrator unless a test says so, whoever runs
        # the tests.
        with patch("os.geteuid", return_value=euid), patch.object(
            sys, "argv", ["meepearl", *arguments]
        ), patch("getpass.getpass", side_effect=answer), patch(
            "builtins.input", side_effect=answer
        ), patch.object(
            sys, "stdout", self.out
        ), patch.object(
            sys, "stderr", self.out
        ):
            try:
                cli.main()
            except SystemExit as stopped:
                return int(stopped.code or 0)
        return 0

    def test_with_nothing_asked_it_starts_mariner(self) -> None:
        with patch("mariner.cli._serve") as serve:
            expect(self._run()).to_equal(0)
        serve.assert_called_once_with()

    def test_a_command_says_first_what_the_settings_passed_over(self) -> None:
        # A drop-in that was skipped may be the one that names the folder
        # the command acts on: said before the command's own words.
        line = "/etc/meepearl/config.d/10-a.toml is not read: it is a link"
        with patch("mariner.config.passed_over", return_value=[line]):
            expect(self._run("reset-password")).to_equal(0)
        shown = self.out.getvalue().splitlines()
        expect(shown[0]).to_equal(line)
        expect(len(shown) > 1).to_equal(True)

    def test_a_command_says_nothing_extra_when_nothing_was_passed_over(self) -> None:
        with patch("mariner.config.passed_over", return_value=[]):
            self._run("reset-password")
        expect(self.out.getvalue().startswith("/etc/meepearl")).to_equal(False)
        expect("is not read" in self.out.getvalue()).to_equal(False)

    def test_starting_mariner_leaves_saying_it_to_the_log_of_the_server(self) -> None:
        # The server logs each such line once at start: not twice.
        line = "/etc/meepearl/config.d/10-a.toml is not read: it is a link"
        with patch("mariner.config.passed_over", return_value=[line]), patch(
            "mariner.cli._serve"
        ):
            self._run()
        expect(line in self.out.getvalue()).to_equal(False)

    def test_what_it_does_not_know_is_said_and_nothing_is_started(self) -> None:
        with patch("mariner.cli._serve") as serve:
            expect(self._run("--frobnicate")).to_equal(2)
        serve.assert_not_called()
        expect("reset-password" in self.out.getvalue()).to_equal(True)
        expect("set-password" in self.out.getvalue()).to_equal(True)

    def test_the_commands_do_not_load_the_server(self) -> None:
        # Run by an administrator: loading it makes folders, as that
        # account, where the service would then not use them.
        loaded = set(sys.modules)
        self._run("reset-password")
        self._run("set-password", typed=("long enough now!", "long enough now!"))
        new = {name for name in set(sys.modules) - loaded}
        expect(
            sorted(name for name in new if name.startswith("mariner.server"))
        ).to_equal([])

    def test_set_password_keeps_the_one_typed_twice(self) -> None:
        # Before the page is ever opened: nobody else gets to choose it.
        expect(
            self._run("set-password", typed=("long enough now!", "long enough now!"))
        ).to_equal(0)
        kept = self.state / "password"
        record = json.loads(kept.read_bytes())
        expect(passwords.matches(record, "long enough now!")).to_equal(True)
        expect(stat.S_IMODE(os.stat(kept).st_mode)).to_equal(0o600)
        expect(stat.S_IMODE(os.stat(self.state).st_mode)).to_equal(0o700)
        expect("long enough now!" in self.out.getvalue()).to_equal(False)

    def test_set_password_refuses_two_that_differ(self) -> None:
        expect(
            self._run("set-password", typed=("long enough now!", "long enough now?"))
        ).to_equal(1)
        expect((self.state / "password").exists()).to_equal(False)

    def test_set_password_says_why_one_is_not_taken(self) -> None:
        expect(self._run("set-password", typed=("short", "short"))).to_equal(1)
        expect("14 characters" in self.out.getvalue()).to_equal(True)

    def test_set_password_replaces_the_one_in_place(self) -> None:
        self._run("set-password", typed=("long enough now!", "long enough now!"))
        first = json.loads((self.state / "password").read_bytes())
        self._run(
            "set-password", typed=("another one, longer!", "another one, longer!")
        )
        second = json.loads((self.state / "password").read_bytes())
        expect(passwords.matches(second, "another one, longer!")).to_equal(True)
        # Whoever was signed in under the first no longer is.
        expect(second["generation"] == first["generation"]).to_equal(False)

    def test_the_file_is_given_to_the_account_the_folder_belongs_to(self) -> None:
        # Run with sudo, the file would be root's, and the service would
        # not take it.
        self.state.mkdir(mode=0o700)
        with patch("os.fchown") as chown:
            self._run(
                "set-password", typed=("long enough now!", "long enough now!"), euid=0
            )
        owner = os.stat(self.state)
        expect(chown.call_args[0][1:]).to_equal((owner.st_uid, owner.st_gid))

    def test_the_file_changes_hands_before_it_is_put_in_place(self) -> None:
        # Changed after, by its name, a link put there meanwhile would
        # hand over whatever it leads to.
        self.state.mkdir(mode=0o700)
        order = []
        real_replace = os.replace
        with patch("os.fchown", side_effect=lambda *a: order.append("owner")), patch(
            "os.chown"
        ) as by_name, patch(
            "os.replace",
            side_effect=lambda a, b, **named: (
                order.append("placed"),
                real_replace(a, b, **named),
            ),
        ):
            self._run(
                "set-password", typed=("long enough now!", "long enough now!"), euid=0
            )
        expect(order).to_equal(["owner", "placed"])
        by_name.assert_not_called()

    def test_a_folder_that_is_a_link_is_not_written_into(self) -> None:
        real = self.root / "real"
        real.mkdir()
        self.state.symlink_to(real)
        expect(
            self._run("set-password", typed=("long enough now!", "long enough now!"))
        ).to_equal(1)
        expect(list(real.iterdir())).to_equal([])

    def test_an_administrator_does_not_make_the_folder_of_the_service(self) -> None:
        # Made by root, the service would not use it, and its page would
        # stay shut.
        expect(
            self._run(
                "set-password", typed=("long enough now!", "long enough now!"), euid=0
            )
        ).to_equal(1)
        expect(self.state.exists()).to_equal(False)
        expect("start Meepearl once" in self.out.getvalue()).to_equal(True)

    def test_set_password_and_set_code_do_not_say_start_mariner_where_no_folder_can_be_made(  # noqa: E501
        self,
    ) -> None:
        # Starting Meepearl would not make the folder either.
        for command, typed in (
            ("set-password", ("long enough now!", "long enough now!")),
            ("set-code", ()),
        ):
            self.out = io.StringIO()
            # Run under the account Meepearl runs under.
            with patch(
                "mariner.config.state_directory_can_be_made", return_value=False
            ), patch.object(cli, "_service_uid", return_value=1000):
                expect(self._run(command, typed=typed)).to_equal(1)
            said = self.out.getvalue()
            expect("start Meepearl once" in said).to_equal(False)
            expect("Meepearl has no folder to read" in said).to_equal(True)
            expect(self.state.exists()).to_equal(False)

    def test_an_administrator_is_not_told_to_use_sudo(self) -> None:
        # Run as root where the account Meepearl runs under cannot be told.
        for command, typed in (
            ("set-password", ("long enough now!", "long enough now!")),
            ("set-code", ()),
        ):
            with self.subTest(command=command):
                self.out = io.StringIO()
                with patch.object(cli, "_service_uid", return_value=None):
                    expect(self._run(command, typed=typed, euid=0)).to_equal(1)
                said = self.out.getvalue()
                expect("start Meepearl once" in said).to_equal(True)
                expect("sudo" in said).to_equal(False)

    def test_what_this_account_cannot_make_says_nothing_of_what_the_service_can(
        self,
    ) -> None:
        # Meepearl runs under another account, which its service gives the
        # folder to at its first start: that this one cannot make it tells
        # nothing, and the advice stays to start Meepearl once.
        for euid in (1000, 0):
            for command, typed in (
                ("set-password", ("long enough now!", "long enough now!")),
                ("set-code", ()),
            ):
                with self.subTest(euid=euid, command=command):
                    self.out = io.StringIO()
                    with patch(
                        "mariner.config.state_directory_can_be_made",
                        return_value=False,
                    ), patch.object(cli, "_service_uid", return_value=999):
                        expect(self._run(command, typed=typed, euid=euid)).to_equal(1)
                    said = self.out.getvalue()
                    expect("start Meepearl once" in said).to_equal(True)
                    expect("Meepearl has no folder to read" in said).to_equal(False)
                    expect(self.state.exists()).to_equal(False)

    def test_setting_or_clearing_ends_what_was_signed_with_the_old_key(self) -> None:
        # At the next start of Meepearl: a copy of the folder made before
        # is then of no use.
        self.state.mkdir(mode=0o700)
        (self.state / "session.key").write_bytes(b"k" * 32)
        self._run("set-password", typed=("long enough now!", "long enough now!"))
        expect((self.state / "session.key").exists()).to_equal(False)
        (self.state / "session.key").write_bytes(b"k" * 32)
        self._run("reset-password")
        expect((self.state / "session.key").exists()).to_equal(False)

    def test_the_commands_do_not_load_the_server_in_a_process_of_their_own(
        self,
    ) -> None:
        import subprocess

        code = "\n".join(
            [
                "import sys",
                "from unittest.mock import patch",
                "from mariner import cli",
                "there = patch('mariner.config.get_state_directory',",
                f"    return_value={str(self.state)!r})",
                "apart = patch('mariner.config.STATE_FALLBACKS',",
                f"    [{str(self.root / 'own')!r}])",
                "asked = patch.object(sys, 'argv', ['meepearl', 'reset-password'])",
                "with there, apart, asked:",
                "    try:",
                "        cli.main()",
                "    except SystemExit:",
                "        pass",
                "loaded = any(m.startswith('mariner.server') for m in sys.modules)",
                "print('LOADED' if loaded else 'CLEAN')",
            ]
        )
        done = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=60,
            # Not the home of whoever runs the tests either.
            env={**os.environ, "HOME": str(self.root / "home")},
        )
        expect(done.stdout.strip().splitlines()[-1]).to_equal("CLEAN")

    def _home_folder(self) -> Path:
        own = self.root / "home-state"
        patcher = patch("mariner.config.STATE_FALLBACKS", [str(own)])
        patcher.start()
        self.addCleanup(patcher.stop)
        return own

    def test_set_password_keeps_it_where_mariner_will_read_it(self) -> None:
        # The folder asked for is not there yet and can be made: Meepearl
        # will make it and read there, not in the one a run by hand left
        # in the account's home.
        own = self._home_folder()
        own.mkdir(mode=0o700)
        expect(
            self._run("set-password", typed=("long enough now!", "long enough now!"))
        ).to_equal(0)
        expect((self.state / "password").exists()).to_equal(True)
        expect((own / "password").exists()).to_equal(False)

    def test_set_password_does_not_write_through_a_link(self) -> None:
        # Meepearl does not use a folder reached by a link: it reads in
        # the account's home, and so the password goes there.
        own = self._home_folder()
        (self.root / "real").mkdir()
        os.symlink(self.root / "real", self.root / "link")
        with patch(
            "mariner.config.get_state_directory",
            return_value=str(self.root / "link" / "state"),
        ):
            expect(
                self._run(
                    "set-password", typed=("long enough now!", "long enough now!")
                )
            ).to_equal(0)
        expect((own / "password").exists()).to_equal(True)
        expect((self.root / "real" / "state").exists()).to_equal(False)

    def test_set_password_does_not_write_into_a_folder_mariner_will_not_use(
        self,
    ) -> None:
        # There, and reached through a link: Meepearl refuses it and its
        # page stays shut. Saying "the password was set" would be false.
        (self.root / "real" / "state").mkdir(parents=True, mode=0o700)
        os.symlink(self.root / "real", self.root / "link")
        with patch(
            "mariner.config.get_state_directory",
            return_value=str(self.root / "link" / "state"),
        ):
            status = self._run(
                "set-password", typed=("long enough now!", "long enough now!")
            )
        expect(status).to_equal(1)
        expect("link" in self.out.getvalue()).to_equal(True)
        expect((self.root / "real" / "state" / "password").exists()).to_equal(False)

    def test_they_work_on_the_folder_mariner_fell_back_on(self) -> None:
        # Run by hand under an ordinary account, Meepearl keeps its
        # password in that account's home when it cannot make the folder
        # it was told. Clearing it elsewhere would do nothing, and say
        # that all is well.
        own = self._home_folder()
        blocked = self.root / "a-file"
        blocked.write_bytes(b"x")
        with patch(
            "mariner.config.get_state_directory", return_value=str(blocked / "state")
        ):
            expect(
                self._run(
                    "set-password", typed=("long enough now!", "long enough now!")
                )
            ).to_equal(0)
            expect((own / "password").exists()).to_equal(True)
            expect(self._run("reset-password")).to_equal(0)
            expect((own / "password").exists()).to_equal(False)
        expect(str(own) in self.out.getvalue()).to_equal(True)

    def test_reset_password_clears_a_copy_mariner_does_not_read(self) -> None:
        own = self._home_folder()
        own.mkdir(mode=0o700)
        (own / "password").write_bytes(b"{}")
        self.state.mkdir(mode=0o700)
        expect(self._run("reset-password")).to_equal(0)
        expect((own / "password").exists()).to_equal(False)

    def test_reset_password_says_where_it_looked(self) -> None:
        own = self._home_folder()
        expect(self._run("reset-password")).to_equal(0)
        said = self.out.getvalue()
        expect(str(self.state) in said and str(own) in said).to_equal(True)

    def test_reset_password_clears_it(self) -> None:
        self._run("set-password", typed=("long enough now!", "long enough now!"))
        expect(self._run("reset-password")).to_equal(0)
        expect((self.state / "password").exists()).to_equal(False)
        # It says which folder it acted on.
        expect(str(self.state) in self.out.getvalue()).to_equal(True)

    def test_reset_password_says_so_when_there_was_none(self) -> None:
        expect(self._run("reset-password")).to_equal(0)
        expect("no password" in self.out.getvalue().lower()).to_equal(True)

    def test_reset_password_says_so_when_it_may_not(self) -> None:
        self._run("set-password", typed=("long enough now!", "long enough now!"))
        with patch("os.unlink", side_effect=PermissionError("not yours")):
            expect(self._run("reset-password")).to_equal(1)
        expect("sudo" in self.out.getvalue()).to_equal(True)

    def test_reset_password_does_not_say_none_was_set_when_it_cannot_look(
        self,
    ) -> None:
        # The folder of the service, which this account may not enter.
        self._run("set-password", typed=("long enough now!", "long enough now!"))
        kept: str = passwords.kept_path(str(self.state))
        real: Callable[..., os.stat_result] = os.lstat

        def lstat(path: object, *more: object, **named: object) -> os.stat_result:
            if str(path) == kept:
                raise PermissionError("not yours")
            return real(path, *more, **named)  # type: ignore

        self.out = io.StringIO()
        with patch("os.lstat", side_effect=lstat):
            expect(self._run("reset-password")).to_equal(1)
        said = self.out.getvalue()
        expect("sudo" in said).to_equal(True)
        expect("no password" in said.lower()).to_equal(False)
        expect(os.path.exists(kept)).to_equal(True)

    def test_set_password_makes_no_folder_of_its_own_beside_the_service(
        self,
    ) -> None:
        # Meepearl runs under its own account, and has not started yet:
        # a password kept in this account's home would never be read.
        with patch.object(cli, "_runs_under_another_account", return_value=True):
            status = self._run(
                "set-password", typed=("long enough now!", "long enough now!")
            )
        expect(status).to_equal(1)
        expect("sudo" in self.out.getvalue()).to_equal(True)
        expect((self.root / "own").exists()).to_equal(False)
        expect(self.state.exists()).to_equal(False)

    def test_set_password_left_at_the_prompt_changes_nothing_and_says_so(
        self,
    ) -> None:
        self.state.mkdir(mode=0o700)
        for left in (EOFError(), KeyboardInterrupt()):
            self.out = io.StringIO()
            with patch.object(cli, "_folder_to_write", return_value=str(self.state)):
                with patch("mariner.cli.getpass.getpass", side_effect=left):
                    status = self._run_plain("set-password")
            expect(status).to_equal(1)
            expect("Nothing was changed" in self.out.getvalue()).to_equal(True)
        expect((self.state / "password").exists()).to_equal(False)

    def _run_plain(self, *arguments: str) -> int:
        with patch("os.geteuid", return_value=1000), patch.object(
            sys, "argv", ["meepearl", *arguments]
        ), patch.object(sys, "stdout", self.out), patch.object(sys, "stderr", self.out):
            try:
                cli.main()
            except SystemExit as stopped:
                return int(stopped.code or 0)
        return 0

    # -- the one-time code ---------------------------------------------------

    def _shown_secret(self) -> str:
        found = re.search(r"secret=([A-Z2-7]+)&", self.out.getvalue())
        assert found is not None
        return found.group(1)

    def _code_of_the_moment(self) -> str:
        return totp.code_at(self._shown_secret(), time.time()) or ""

    def test_set_code_shows_the_key_and_keeps_it_once_a_code_is_typed(self) -> None:
        # For who sets Meepearl up from a terminal, before any page is open.
        expect(self._run("set-code", typed=(self._code_of_the_moment,))).to_equal(0)
        secret = self._shown_secret()
        expect(totp.grouped(secret) in self.out.getvalue()).to_equal(True)
        kept = self.state / totp.KEPT_AS
        record = json.loads(kept.read_bytes())
        expect(record["secret"]).to_equal(secret)
        # The code that was typed has served.
        expect(isinstance(record["last"], int)).to_equal(True)
        expect(stat.S_IMODE(os.stat(kept).st_mode)).to_equal(0o600)

    def test_set_code_keeps_nothing_without_a_right_code(self) -> None:
        expect(self._run("set-code", typed=("000000", "111111", "222222"))).to_equal(1)
        expect((self.state / totp.KEPT_AS).exists()).to_equal(False)
        expect("Nothing was changed" in self.out.getvalue()).to_equal(True)

    def test_set_code_takes_a_second_try(self) -> None:
        expect(
            self._run("set-code", typed=("000000", self._code_of_the_moment))
        ).to_equal(0)
        expect((self.state / totp.KEPT_AS).exists()).to_equal(True)

    def test_set_code_left_at_the_prompt_changes_nothing(self) -> None:
        def leave() -> str:
            raise EOFError

        expect(self._run("set-code", typed=(leave,))).to_equal(1)
        expect((self.state / totp.KEPT_AS).exists()).to_equal(False)

    def test_reset_code_does_away_with_it(self) -> None:
        self._run("set-code", typed=(self._code_of_the_moment,))
        expect(self._run("reset-code")).to_equal(0)
        expect((self.state / totp.KEPT_AS).exists()).to_equal(False)
        expect("Internet" in self.out.getvalue()).to_equal(True)

    def test_reset_code_says_so_when_it_may_not_look(self) -> None:
        # Run without sudo: not "there was none", which would leave its
        # owner believing the code gone.
        with patch("os.lstat", side_effect=PermissionError("no")):
            expect(self._run("reset-code")).to_equal(1)
        expect("sudo" in self.out.getvalue()).to_equal(True)
        expect("no one-time code" in self.out.getvalue().lower()).to_equal(False)

    def test_set_code_shows_no_key_where_it_could_not_keep_it(self) -> None:
        # Else the phone is left with an account that opens nothing.
        self._run("set-password", typed=("long enough now!", "long enough now!"))
        os.chmod(self.state, 0o500)
        self.addCleanup(os.chmod, self.state, 0o700)
        if os.access(self.state, os.W_OK):
            self.skipTest("run by an account nothing is closed to")
        expect(self._run("set-code", typed=("000000",))).to_equal(1)
        expect("secret=" in self.out.getvalue()).to_equal(False)
        expect("sudo" in self.out.getvalue()).to_equal(True)

    def test_reset_code_says_so_when_there_was_none(self) -> None:
        expect(self._run("reset-code")).to_equal(0)
        expect("no one-time code" in self.out.getvalue().lower()).to_equal(True)

    def test_the_commands_for_the_code_are_named_in_the_usage(self) -> None:
        self._run("--frobnicate")
        expect("set-code" in self.out.getvalue()).to_equal(True)
        expect("reset-code" in self.out.getvalue()).to_equal(True)

    def test_the_version_is_said_alone(self) -> None:
        with patch.object(cli, "own_version", return_value="1.2.3"):
            cli_out = io.StringIO()
            with patch.object(sys, "argv", ["meepearl", "--version"]):
                with patch.object(sys, "stdout", cli_out):
                    cli.main()
        expect(cli_out.getvalue()).to_equal("meepearl 1.2.3\n")
        self._run("--frobnicate")
        expect("meepearl --version" in self.out.getvalue()).to_equal(True)

    def test_the_version_does_not_load_the_server(self) -> None:
        # Loading it takes time, and makes the folders it keeps things in.
        code = (
            "import sys; sys.argv = ['meepearl', '--version']; "
            "from mariner import cli; cli.main(); "
            "print([m for m in sys.modules"
            " if m == 'flask' or m.startswith('mariner.server')])"
        )
        done = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=60,
        )
        expect(done.returncode).to_equal(0)
        expect(done.stdout.splitlines()[1:]).to_equal(["[]"])

    # -- the access keys ---------------------------------------------------------

    def _keep_keys(self, aside: bool = True, only: bool = True) -> None:
        """A record of one key, and what goes with it, in the state folder."""
        self.state.mkdir(mode=0o700, exist_ok=True)
        state.forget()
        self.addCleanup(state.forget)
        one = {
            "id": "abc",
            "key": "k",
            "name": "Phone",
            "alg": webauthn.ALGORITHMS[0],
            "count": 1,
            "created": 1,
            "last_used": None,
        }
        record = json.dumps({"user": "u", "keys": [one]}).encode("ascii")
        for name, wanted in (
            (webauthn.KEPT_AS, True),
            (passkeys.SET_ASIDE_AS, aside),
            (passkeys.ONLY_AS, only),
        ):
            if wanted:
                (self.state / name).write_bytes(record)
                os.chmod(self.state / name, 0o600)

    def test_reset_passkeys_removes_the_keys_the_record_set_aside_and_the_setting(
        self,
    ) -> None:
        self._keep_keys()
        expect(self._run("reset-passkeys")).to_equal(0)
        expect((self.state / webauthn.KEPT_AS).exists()).to_equal(False)
        expect((self.state / passkeys.SET_ASIDE_AS).exists()).to_equal(False)
        expect((self.state / passkeys.ONLY_AS).exists()).to_equal(False)

    def test_reset_passkeys_names_what_it_has_in_common_with_the_server(self) -> None:
        # The command does not load the server, and so cannot import the names.
        expect(cli._SET_ASIDE_AS).to_equal(passkeys.SET_ASIDE_AS)
        expect(cli._ONLY_AS).to_equal(passkeys.ONLY_AS)

    def test_reset_passkeys_leaves_the_rest_as_reset_code_does(self) -> None:
        self._keep_keys()
        for name in (
            passwords.KEPT_AS,
            totp.KEPT_AS,
            "session.key",
            journal.KEPT_AS,
        ):
            (self.state / name).write_bytes(b"as it was")
        expect(self._run("reset-passkeys")).to_equal(0)
        for name in (
            passwords.KEPT_AS,
            totp.KEPT_AS,
            "session.key",
            journal.KEPT_AS,
        ):
            expect((self.state / name).read_bytes()).to_equal(b"as it was")

    def test_reset_passkeys_says_so_when_there_is_nothing_to_remove(self) -> None:
        self.state.mkdir(mode=0o700)
        expect(self._run("reset-passkeys")).to_equal(0)
        said = self.out.getvalue().lower()
        expect("no access key" in said).to_equal(True)
        expect(str(self.state) in said).to_equal(True)

    def test_reset_passkeys_says_what_it_did(self) -> None:
        self._keep_keys()
        self._run("reset-passkeys")
        said = self.out.getvalue()
        expect(f"(in {self.state})" in said).to_equal(True)
        expect("Internet" in said).to_equal(True)
        expect("password" in said).to_equal(True)
        expect("keep their own copy" in said).to_equal(True)

    def test_reset_passkeys_removes_the_setting_even_with_no_record_of_keys(
        self,
    ) -> None:
        # "Only access keys" on, the record gone: nobody could sign in from
        # the Internet.
        self._keep_keys(aside=False)
        (self.state / webauthn.KEPT_AS).unlink()
        expect(self._run("reset-passkeys")).to_equal(0)
        expect((self.state / passkeys.ONLY_AS).exists()).to_equal(False)

    def test_reset_passkeys_removes_a_record_set_aside_alone(self) -> None:
        self._keep_keys(only=False)
        (self.state / webauthn.KEPT_AS).unlink()
        expect(self._run("reset-passkeys")).to_equal(0)
        expect((self.state / passkeys.SET_ASIDE_AS).exists()).to_equal(False)

    def test_reset_passkeys_gives_the_internet_its_password_back(self) -> None:
        self._keep_keys(aside=False)
        mark = passkeys.mark_of("abc")
        expect(passkeys.count()).to_equal(1)
        expect(passkeys.only_from_internet()).to_equal(True)
        expect(passkeys.holds(mark)).to_equal(True)
        self._run("reset-passkeys")
        # No restart: the server reads these files at each use.
        expect(passkeys.count()).to_equal(0)
        expect(passkeys.only_from_internet()).to_equal(False)
        expect(passkeys.holds(mark)).to_equal(False)

    def test_reset_passkeys_removes_the_keys_before_the_setting(self) -> None:
        # Stopped between the two, the setting stays with no key: nobody
        # signs in from the Internet, the password still works at home.
        # The other way round, keys would be taken with the password allowed
        # again: harmless, but the safe state is the closed one.
        self._keep_keys()
        order: List[str] = []
        real: Callable[..., None] = os.unlink

        def unlink(path: object, *more: object, **named: object) -> None:
            order.append(os.path.basename(str(path)))
            real(path, *more, **named)  # type: ignore

        with patch("os.unlink", side_effect=unlink):
            self._run("reset-passkeys")
        expect(order).to_equal(
            [webauthn.KEPT_AS, passkeys.SET_ASIDE_AS, passkeys.ONLY_AS]
        )

    def test_reset_passkeys_stopped_after_the_keys_leaves_the_closed_state(
        self,
    ) -> None:
        self._keep_keys(aside=False)
        real: Callable[..., None] = os.unlink

        def unlink(path: object, *more: object, **named: object) -> None:
            if os.path.basename(str(path)) == passkeys.ONLY_AS:
                raise PermissionError("not yours")
            real(path, *more, **named)  # type: ignore

        with patch("os.unlink", side_effect=unlink):
            expect(self._run("reset-passkeys")).to_equal(1)
        said = self.out.getvalue()
        expect("sudo" in said).to_equal(True)
        # The keys went: it is not said that they could not be removed, but
        # that not all could, and what is left.
        expect("The access keys could not be removed" in said).to_equal(False)
        expect("Not everything could be removed" in said).to_equal(True)
        # Only what is left is named, not what went.
        expect(
            f"What is left, in {self.state}: {passkeys.ONLY_AS}." in said.splitlines()
        ).to_equal(True)
        expect("nobody signs in from the Internet" in said).to_equal(True)
        # Keys gone, setting still on: nobody signs in from the Internet,
        # the password still works at home.
        expect(passkeys.count()).to_equal(0)
        expect(passkeys.only_from_internet()).to_equal(True)
        expect("were removed" in said).to_equal(False)

    def test_reset_passkeys_stopped_at_the_record_says_it_could_not_remove_it(
        self,
    ) -> None:
        self._keep_keys(aside=False)
        real: Callable[..., None] = os.unlink

        def unlink(path: object, *more: object, **named: object) -> None:
            if os.path.basename(str(path)) == webauthn.KEPT_AS:
                raise PermissionError("not yours")
            real(path, *more, **named)  # type: ignore

        with patch("os.unlink", side_effect=unlink):
            expect(self._run("reset-passkeys")).to_equal(1)
        said = self.out.getvalue()
        expect("The access keys could not be removed" in said).to_equal(True)
        expect("Not everything" in said).to_equal(False)
        expect("sudo" in said).to_equal(True)

    def test_reset_passkeys_stopped_at_the_record_set_aside_says_what_is_left(
        self,
    ) -> None:
        self._keep_keys()
        real: Callable[..., None] = os.unlink

        def unlink(path: object, *more: object, **named: object) -> None:
            if os.path.basename(str(path)) == passkeys.SET_ASIDE_AS:
                raise PermissionError("not yours")
            real(path, *more, **named)  # type: ignore

        with patch("os.unlink", side_effect=unlink):
            expect(self._run("reset-passkeys")).to_equal(1)
        said = self.out.getvalue()
        expect("Not everything could be removed" in said).to_equal(True)
        expect(passkeys.SET_ASIDE_AS in said).to_equal(True)
        # The setting is left too, and said to be.
        expect(passkeys.ONLY_AS in said).to_equal(True)

    def test_reset_passkeys_stopped_with_the_setting_off_says_nothing_of_it(
        self,
    ) -> None:
        self._keep_keys(only=False)
        real: Callable[..., None] = os.unlink

        def unlink(path: object, *more: object, **named: object) -> None:
            if os.path.basename(str(path)) == passkeys.SET_ASIDE_AS:
                raise PermissionError("not yours")
            real(path, *more, **named)  # type: ignore

        with patch("os.unlink", side_effect=unlink):
            expect(self._run("reset-passkeys")).to_equal(1)
        said = self.out.getvalue()
        expect(
            f"What is left, in {self.state}: {passkeys.SET_ASIDE_AS}."
            in said.splitlines()
        ).to_equal(True)
        expect("nobody signs in from the Internet" in said).to_equal(False)

    def test_reset_passkeys_stopped_and_unable_to_look_says_so_without_a_traceback(
        self,
    ) -> None:
        self._keep_keys(aside=False)
        real_unlink: Callable[..., None] = os.unlink
        real_holds: Callable[[str, str], bool] = cli._holds
        stopped: List[bool] = []

        def unlink(path: object, *more: object, **named: object) -> None:
            if os.path.basename(str(path)) == webauthn.KEPT_AS:
                stopped.append(True)
                raise PermissionError("not yours")
            real_unlink(path, *more, **named)  # type: ignore

        def holds(folder: str, name: str) -> bool:
            if stopped:
                raise PermissionError("not yours either")
            return real_holds(folder, name)

        with patch("os.unlink", side_effect=unlink), patch.object(
            cli, "_holds", side_effect=holds
        ):
            expect(self._run("reset-passkeys")).to_equal(1)
        said = self.out.getvalue()
        expect("Not everything could be removed" in said).to_equal(True)
        expect("sudo" in said).to_equal(True)
        expect("were removed" in said).to_equal(False)

    def test_reset_passkeys_removed_but_unable_to_look_for_the_code_still_succeeds(
        self,
    ) -> None:
        self._keep_keys()
        real_holds: Callable[[str, str], bool] = cli._holds

        def holds(folder: str, name: str) -> bool:
            if name == totp.KEPT_AS:
                raise PermissionError("not yours")
            return real_holds(folder, name)

        with patch.object(cli, "_holds", side_effect=holds):
            expect(self._run("reset-passkeys")).to_equal(0)
        said = self.out.getvalue()
        expect(f"The access keys were removed (in {self.state})." in said).to_equal(
            True
        )
        expect(passkeys.count()).to_equal(0)
        expect(passkeys.only_from_internet()).to_equal(False)

    def test_reset_passkeys_says_what_wrong_codes_may_still_keep_closed(
        self,
    ) -> None:
        # Ten wrong codes close the password from the Internet until somebody
        # signs in from the local network: this command is no sign-in.
        self._keep_keys()
        self._keep_a_code()
        self._run("reset-passkeys")
        said = self.out.getvalue()
        expect("too many wrong one-time codes" in said).to_equal(True)
        expect("from the local network" in said).to_equal(True)

    def _keep_a_code(self) -> None:
        (self.state / totp.KEPT_AS).write_bytes(b"{}")

    def test_reset_passkeys_says_the_password_signs_in_again_with_a_code(
        self,
    ) -> None:
        self._keep_keys()
        self._keep_a_code()
        self._run("reset-passkeys")
        expect(
            "The password and the one-time code sign in from the Internet again."
            in self.out.getvalue()
        ).to_equal(True)

    def test_reset_passkeys_says_that_signed_out_browsers_stay_signed_out(
        self,
    ) -> None:
        self._keep_keys()
        self._keep_a_code()
        self._run("reset-passkeys")
        said = self.out.getvalue()
        line = "Browsers signed out when the setting was turned on stay signed out."
        expect(line in said).to_equal(True)
        again = said.index("sign in from the Internet again.")
        first = said.index("once from the local network first.")
        expect(again < first < said.index(line)).to_equal(True)

    def test_reset_passkeys_does_not_say_it_where_no_code_is_in_place(self) -> None:
        self._keep_keys()
        self._run("reset-passkeys")
        expect("stay signed out" in self.out.getvalue()).to_equal(False)

    def test_reset_passkeys_leaves_the_record_of_the_code_as_it_is(self) -> None:
        self._keep_keys()
        record = self.state / totp.KEPT_AS
        record.write_bytes(
            json.dumps({"secret": "JBSWY3DPEHPK3PXP", "last": 5, "ended": 3}).encode(
                "ascii"
            )
        )
        os.chmod(record, 0o600)
        before = record.read_bytes()
        expect(self._run("reset-passkeys")).to_equal(0)
        expect(record.read_bytes()).to_equal(before)
        expect(stat.S_IMODE(os.stat(record).st_mode)).to_equal(0o600)

    def test_reset_passkeys_says_when_no_code_is_in_place(self) -> None:
        self._keep_keys()
        self._run("reset-passkeys")
        said = self.out.getvalue()
        expect("sign in from the Internet again" in said).to_equal(False)
        expect("asks for a one-time code" in said).to_equal(True)
        expect("none is set up" in said).to_equal(True)
        expect("meepearl set-code" in said).to_equal(True)

    def test_reset_passkeys_does_not_say_what_it_did_not_change(self) -> None:
        # Keys kept, but "only access keys" was never turned on.
        self._keep_keys(only=False)
        self._keep_a_code()
        expect(self._run("reset-passkeys")).to_equal(0)
        said = self.out.getvalue()
        expect("sign in from the Internet again" in said).to_equal(False)
        expect("asks for a one-time code" in said).to_equal(False)
        expect("The access keys were removed" in said).to_equal(True)
        expect("keep their own copy" in said).to_equal(True)

    def test_reset_passkeys_says_so_when_it_may_not(self) -> None:
        self._keep_keys()
        with patch("os.unlink", side_effect=PermissionError("not yours")):
            expect(self._run("reset-passkeys")).to_equal(1)
        expect("sudo" in self.out.getvalue()).to_equal(True)
        expect((self.state / webauthn.KEPT_AS).exists()).to_equal(True)

    def test_reset_passkeys_says_so_when_it_may_not_look(self) -> None:
        # Not "there were none", which would leave its owner believing the
        # keys gone.
        with patch("os.lstat", side_effect=PermissionError("no")):
            expect(self._run("reset-passkeys")).to_equal(1)
        said = self.out.getvalue()
        expect("sudo" in said).to_equal(True)
        expect("no access key" in said.lower()).to_equal(False)

    def test_reset_passkeys_clears_a_copy_mariner_does_not_read(self) -> None:
        own = self._home_folder()
        own.mkdir(mode=0o700)
        (own / webauthn.KEPT_AS).write_bytes(b"{}")
        (own / passkeys.ONLY_AS).write_bytes(b"on\n")
        self.state.mkdir(mode=0o700)
        expect(self._run("reset-passkeys")).to_equal(0)
        expect((own / webauthn.KEPT_AS).exists()).to_equal(False)
        expect((own / passkeys.ONLY_AS).exists()).to_equal(False)
        expect(str(own) in self.out.getvalue()).to_equal(True)

    def test_reset_passkeys_says_where_it_looked(self) -> None:
        own = self._home_folder()
        expect(self._run("reset-passkeys")).to_equal(0)
        said = self.out.getvalue()
        expect(str(self.state) in said and str(own) in said).to_equal(True)

    def test_the_command_for_the_access_keys_is_named_in_the_usage(self) -> None:
        self._run("--frobnicate")
        expect("reset-passkeys" in self.out.getvalue()).to_equal(True)

    # -- one folder for the server and the commands -------------------------

    _GOOD = ("long enough now!", "long enough now!")

    def _server_reads(self, name: str) -> object:
        """What the server's own rule finds under *name*, as the server."""
        with patch("mariner.server.state._FALLBACKS", config.STATE_FALLBACKS):
            state.forget()
            self.addCleanup(state.forget)
            return state.read(name)

    def _old_ones(self, *names: str) -> Path:
        old = self.root / "own"
        old.mkdir(mode=0o700)
        for name in names:
            (old / name).write_bytes(b"old")
        return old

    def test_set_password_writes_where_the_server_reads(self) -> None:
        (self.root / "own").mkdir(mode=0o700)
        expect(self._run("set-password", typed=self._GOOD)).to_equal(0)
        found = self._server_reads("password")
        expect(found is not None).to_equal(True)
        record = json.loads(found)  # type: ignore
        expect(passwords.matches(record, "long enough now!")).to_equal(True)
        expect((self.root / "own" / "password").exists()).to_equal(False)

    def test_set_password_refuses_a_folder_of_another_account(self) -> None:
        self.state.mkdir(mode=0o700)
        (self.root / "own").mkdir(mode=0o700)
        with patch.object(cli, "_service_uid", return_value=self.owner + 1):
            expect(self._run("set-password", typed=self._GOOD)).to_equal(1)
        expect((self.state / "password").exists()).to_equal(False)
        expect((self.root / "own" / "password").exists()).to_equal(False)
        expect(str(self.state) in self.out.getvalue()).to_equal(True)
        expect("chown" in self.out.getvalue()).to_equal(True)

    def test_set_code_refuses_a_folder_of_another_account(self) -> None:
        self.state.mkdir(mode=0o700)
        (self.root / "own").mkdir(mode=0o700)
        with patch.object(cli, "_service_uid", return_value=self.owner + 1):
            expect(self._run("set-code", typed=("000000",))).to_equal(1)
        expect((self.state / totp.KEPT_AS).exists()).to_equal(False)
        expect((self.root / "own" / totp.KEPT_AS).exists()).to_equal(False)
        expect(str(self.state) in self.out.getvalue()).to_equal(True)
        expect("chown" in self.out.getvalue()).to_equal(True)
        expect("secret=" in self.out.getvalue()).to_equal(False)

    def test_set_password_clears_an_old_one_left_in_the_other_folder(self) -> None:
        self.state.mkdir(mode=0o700)
        old = self._old_ones("password", "session.key")
        expect(self._run("set-password", typed=self._GOOD)).to_equal(0)
        expect((self.state / "password").exists()).to_equal(True)
        expect(sorted(os.listdir(old))).to_equal([])
        expect(str(old) in self.out.getvalue()).to_equal(True)

    def test_set_code_clears_an_old_one_left_in_the_other_folder(self) -> None:
        self.state.mkdir(mode=0o700)
        old = self._old_ones(totp.KEPT_AS, "password")
        expect(self._run("set-code", typed=(self._code_of_the_moment,))).to_equal(0)
        expect((self.state / totp.KEPT_AS).exists()).to_equal(True)
        # Only what was set again.
        expect(os.listdir(old)).to_equal(["password"])
        expect(str(old) in self.out.getvalue()).to_equal(True)

    def test_set_password_says_so_when_the_old_one_cannot_be_removed(self) -> None:
        self.state.mkdir(mode=0o700)
        old = self._old_ones("password")
        real: Callable[..., None] = os.unlink

        def unlink(path, *arguments, **keywords):  # type: ignore
            if str(path) == str(old / "password"):
                raise PermissionError("no")
            return real(path, *arguments, **keywords)

        with patch("os.unlink", side_effect=unlink):
            expect(self._run("set-password", typed=self._GOOD)).to_equal(1)
        expect((self.state / "password").exists()).to_equal(True)
        expect((old / "password").exists()).to_equal(True)
        expect(str(old / "password") in self.out.getvalue()).to_equal(True)

    def test_set_password_writes_nothing_when_the_other_folder_cannot_be_looked_into(
        self,
    ) -> None:
        self.state.mkdir(mode=0o700)
        old = self._old_ones("password")
        real = os.lstat

        def lstat(path, *arguments, **keywords):  # type: ignore
            if str(path).startswith(str(old)):
                raise PermissionError("no")
            return real(path, *arguments, **keywords)

        with patch("os.lstat", side_effect=lstat):
            expect(self._run("set-password", typed=self._GOOD)).to_equal(1)
        expect((self.state / "password").exists()).to_equal(False)
        expect("sudo" in self.out.getvalue()).to_equal(True)

    def test_a_second_set_password_finds_nothing_left_to_clear(self) -> None:
        self.state.mkdir(mode=0o700)
        old = self._old_ones("password", "session.key")
        self._run("set-password", typed=self._GOOD)
        self.out = io.StringIO()
        expect(self._run("set-password", typed=self._GOOD)).to_equal(0)
        expect(str(old) in self.out.getvalue()).to_equal(False)

    # -- run by hand: no account of the service ---------------------------------

    def _owned_by(self, uid: int):  # type: ignore
        """The state folder seen as owned by *uid* (the tests may run as root)."""
        real = os.lstat
        real_fstat = os.fstat
        folder = os.lstat(self.state) if self.state.exists() else None

        def changed(found: os.stat_result) -> os.stat_result:
            values = list(found)
            values[stat.ST_UID] = uid
            return os.stat_result(values)

        def lstat(path, *arguments, **keywords):  # type: ignore
            found = real(path, *arguments, **keywords)
            if str(path) == str(self.state):
                return changed(found)
            return found

        def fstat(descriptor):  # type: ignore
            # The folder opened by its descriptor is seen the same way.
            found = real_fstat(descriptor)
            if folder is not None and (found.st_dev, found.st_ino) == (
                folder.st_dev,
                folder.st_ino,
            ):
                return changed(found)
            return found

        both = patch("os.lstat", side_effect=lstat)
        both_fstat = patch("os.fstat", side_effect=fstat)
        from contextlib import ExitStack

        class Both:
            def __enter__(self_inner):  # type: ignore
                self_inner.stack = ExitStack()
                self_inner.stack.enter_context(both)
                self_inner.stack.enter_context(both_fstat)

            def __exit__(self_inner, *details):  # type: ignore
                return self_inner.stack.__exit__(*details)

        return Both()

    def test_set_password_as_root_without_a_service_account_writes_in_the_folder_as_it_is(  # noqa: E501
        self,
    ) -> None:
        # Installed by hand: Meepearl runs under the owner's account (here
        # uid 1000), which cannot be known from root. The folder is kept
        # whoever owns it, and the file is given to the folder's owner.
        self.state.mkdir(mode=0o700)
        with patch.object(cli, "_service_uid", _REAL_SERVICE_UID), patch(
            "pwd.getpwnam", side_effect=KeyError("meepearl")
        ), self._owned_by(1000), patch("os.fchown") as chown:
            status = self._run("set-password", typed=self._GOOD, euid=0)
        expect(status).to_equal(0)
        record = json.loads((self.state / "password").read_bytes())
        expect(passwords.matches(record, "long enough now!")).to_equal(True)
        expect(chown.call_args[0][1]).to_equal(1000)
        expect("chown -R" in self.out.getvalue()).to_equal(False)

    def test_as_root_the_file_goes_to_the_owner_of_the_folder_opened(self) -> None:
        # The folder as its name shows it and the folder as it was opened
        # may differ (a swap in between): the file goes to the owner of
        # the one opened.
        self.state.mkdir(mode=0o700)
        real = os.lstat
        real_fstat = os.fstat
        opened = os.lstat(self.state)

        def as_named(found: os.stat_result, uid: int) -> os.stat_result:
            values = list(found)
            values[stat.ST_UID] = uid
            return os.stat_result(values)

        def lstat(path, *arguments, **keywords):  # type: ignore
            found = real(path, *arguments, **keywords)
            if str(path) == str(self.state):
                return as_named(found, 1111)
            return found

        def fstat(descriptor):  # type: ignore
            found = real_fstat(descriptor)
            if (found.st_dev, found.st_ino) == (opened.st_dev, opened.st_ino):
                return as_named(found, 2222)
            return found

        with patch("os.geteuid", return_value=0), patch(
            "os.lstat", side_effect=lstat
        ), patch("os.fstat", side_effect=fstat), patch("os.fchown") as chown:
            kept = cli._keep(str(self.state), "password", {"kept": True})
        expect(kept).to_equal(None)
        expect(chown.call_args[0][1]).to_equal(2222)

    def test_set_code_as_root_without_a_service_account_writes_in_the_folder_as_it_is(
        self,
    ) -> None:
        self.state.mkdir(mode=0o700)
        with patch.object(cli, "_service_uid", _REAL_SERVICE_UID), patch(
            "pwd.getpwnam", side_effect=KeyError("meepearl")
        ), self._owned_by(1000), patch("os.fchown"):
            status = self._run("set-code", typed=(self._code_of_the_moment,), euid=0)
        expect(status).to_equal(0)
        expect((self.state / totp.KEPT_AS).exists()).to_equal(True)

    def test_without_a_service_account_a_link_is_still_refused_for_root(self) -> None:
        (self.root / "real").mkdir(mode=0o700)
        self.state.symlink_to(self.root / "real")
        with patch.object(cli, "_service_uid", _REAL_SERVICE_UID), patch(
            "pwd.getpwnam", side_effect=KeyError("meepearl")
        ):
            status = self._run("set-password", typed=self._GOOD, euid=0)
        expect(status).to_equal(1)
        expect(list((self.root / "real").iterdir())).to_equal([])

    def test_a_folder_of_another_account_is_refused_to_an_account_without_a_service(
        self,
    ) -> None:
        # Not root, no service account: the folder must be this account's.
        self.state.mkdir(mode=0o700)
        with patch.object(cli, "_service_uid", _REAL_SERVICE_UID), patch(
            "pwd.getpwnam", side_effect=KeyError("meepearl")
        ), self._owned_by(1000):
            status = self._run("set-password", typed=self._GOOD, euid=1001)
        expect(status).to_equal(1)
        expect((self.state / "password").exists()).to_equal(False)

    def test_the_hint_never_names_root(self) -> None:
        self.state.mkdir(mode=0o700)
        (self.root / "own").mkdir(mode=0o700)
        root = SimpleNamespace(pw_name="root")
        # Every way to be refused: the service's uid is another's, is root's
        # (the account named for it is root), or no account of the service
        # exists and the command is not run by the folder's owner.
        cases = [(1005, 1000), (0, 1000), (None, 0)]
        for service, euid in cases:
            self.out = io.StringIO()
            with patch.object(cli, "_service_uid", return_value=service), patch(
                "pwd.getpwuid", return_value=root
            ), self._owned_by(1000), patch("os.fchown"):
                status = self._run("set-password", typed=self._GOOD, euid=euid)
            said = self.out.getvalue()
            # (None: root, no service account: accepted, nothing to hint.)
            expect(status).to_equal(0 if service is None else 1)
            expect("chown -R root" in said).to_equal(False)
            expect("root:root" in said).to_equal(False)

    # -- the resets clear every folder -----------------------------------------

    _KEYS: Tuple[str, str, str] = (
        webauthn.KEPT_AS,
        passkeys.SET_ASIDE_AS,
        passkeys.ONLY_AS,
    )

    def _records_in(self, folder: Path) -> List[str]:
        """What is in *folder*, but the journal that a reset adds a line to."""
        return sorted(one for one in os.listdir(folder) if one != "sign-ins")

    def _both(self, *names: str) -> Path:
        """*names* kept in the folder Meepearl reads and in the one it falls back on."""
        own = self.root / "own"
        for folder in (self.state, own):
            folder.mkdir(mode=0o700, exist_ok=True)
            for name in names:
                (folder / name).write_bytes(b"{}")
                # As the server wants it, or it reads nothing.
                os.chmod(folder / name, 0o600)
        return own

    def test_reset_password_clears_it_in_both_folders(self) -> None:
        own = self._both("password", "session.key")
        expect(self._run("reset-password")).to_equal(0)
        for folder in (self.state, own):
            expect(sorted(self._records_in(folder))).to_equal([])
        said = self.out.getvalue()
        expect(str(self.state) in said and str(own) in said).to_equal(True)

    def test_reset_code_clears_it_in_both_folders(self) -> None:
        own = self._both(totp.KEPT_AS)
        expect(self._run("reset-code")).to_equal(0)
        for folder in (self.state, own):
            expect(self._records_in(folder)).to_equal([])
        said = self.out.getvalue()
        expect(str(self.state) in said and str(own) in said).to_equal(True)

    def test_reset_passkeys_clears_them_in_both_folders(self) -> None:
        own = self._both(*self._KEYS)
        expect(self._run("reset-passkeys")).to_equal(0)
        for folder in (self.state, own):
            expect(self._records_in(folder)).to_equal([])
        said = self.out.getvalue()
        expect(str(self.state) in said and str(own) in said).to_equal(True)

    def test_reset_code_clears_a_copy_only_in_the_folder_mariner_does_not_read(
        self,
    ) -> None:
        self.state.mkdir(mode=0o700)
        own = self._old_ones(totp.KEPT_AS)
        expect(self._run("reset-code")).to_equal(0)
        expect(self._records_in(own)).to_equal([])
        said = self.out.getvalue()
        expect(str(own) in said).to_equal(True)
        expect(f"Meepearl reads {self.state}." in said).to_equal(True)

    def test_a_reset_leaves_nothing_the_server_could_read_later(self) -> None:
        self._both("password", "session.key", totp.KEPT_AS, *self._KEYS)
        for command in ("reset-password", "reset-code", "reset-passkeys"):
            expect(self._run(command)).to_equal(0)
        shutil.rmtree(self.state)
        with patch("mariner.config.state_directory_can_be_made", return_value=False):
            for name in ("password", totp.KEPT_AS, *self._KEYS):
                expect(self._server_reads(name)).to_equal(None)

    def test_reset_code_says_what_is_left_when_the_folder_of_mariner_cannot_be_written(
        self,
    ) -> None:
        own = self._both(totp.KEPT_AS)
        real: Callable[..., None] = os.unlink

        def unlink(path, *arguments, **keywords):  # type: ignore
            if str(path) == str(self.state / totp.KEPT_AS):
                raise PermissionError("no")
            return real(path, *arguments, **keywords)

        with patch("os.unlink", side_effect=unlink):
            expect(self._run("reset-code")).to_equal(1)
        said = self.out.getvalue()
        expect("sudo" in said and str(self.state) in said).to_equal(True)
        expect((self.state / totp.KEPT_AS).exists()).to_equal(True)
        expect(self._records_in(own)).to_equal([])

    def test_reset_password_changes_nothing_when_a_folder_cannot_be_looked_into(
        self,
    ) -> None:
        own: Path = self._both("password")
        real: Callable[[str, str], bool] = cli._holds

        def holds(folder: str, name: str) -> bool:
            if str(folder) == str(own):
                raise PermissionError("no")
            return real(folder, name)

        with patch.object(cli, "_holds", side_effect=holds):
            expect(self._run("reset-password")).to_equal(1)
        expect("sudo" in self.out.getvalue()).to_equal(True)
        expect((self.state / "password").exists()).to_equal(True)
        expect((own / "password").exists()).to_equal(True)

    def test_reset_password_says_the_page_stays_shut_when_the_folder_is_not_the_services(  # noqa: E501
        self,
    ) -> None:
        own = self._both("password")
        # Run by the account that owns the folders (not the service's): they
        # are not another account's, so the command may work in them.
        with patch.object(cli, "_service_uid", return_value=self.owner + 1):
            expect(self._run("reset-password", euid=self.owner)).to_equal(1)
        said = self.out.getvalue()
        expect((self.state / "password").exists()).to_equal(False)
        expect((own / "password").exists()).to_equal(False)
        expect("page stays shut" in said).to_equal(True)
        expect("chown" in said).to_equal(True)

    def test_every_reset_ends_with_1_when_the_folder_it_worked_in_is_not_the_services(
        self,
    ) -> None:
        for command, names in (
            ("reset-password", ("password",)),
            ("reset-code", (totp.KEPT_AS,)),
            ("reset-passkeys", (webauthn.KEPT_AS,)),
        ):
            self.state.mkdir(mode=0o700, exist_ok=True)
            for name in names:
                (self.state / name).write_bytes(b"{}")
                os.chmod(self.state / name, 0o600)
            self.out.seek(0)
            self.out.truncate()
            with patch.object(cli, "_service_uid", return_value=self.owner + 1):
                status = self._run(command, euid=self.owner)
            expect(status).to_equal(1)
            expect("sudo chown -R" in self.out.getvalue()).to_equal(True)

    def test_a_reset_makes_no_folder(self) -> None:
        for command in ("reset-password", "reset-code", "reset-passkeys"):
            expect(self._run(command)).to_equal(0)
            expect(self.state.exists()).to_equal(False)
            expect((self.root / "own").exists()).to_equal(False)

    def test_a_reset_says_when_mariner_has_not_made_its_folder_yet(self) -> None:
        self._old_ones(totp.KEPT_AS)
        expect(self._run("reset-code")).to_equal(0)
        said = self.out.getvalue()
        expect(
            f"Meepearl has not made {self.state} yet: nothing is set." in said
        ).to_equal(True)
        expect(self.state.exists()).to_equal(False)

    def test_a_second_reset_changes_nothing(self) -> None:
        self._both("password", "session.key", totp.KEPT_AS, *self._KEYS)
        for command in ("reset-password", "reset-code", "reset-passkeys"):
            expect(self._run(command)).to_equal(0)
            self.out = io.StringIO()
            expect(self._run(command)).to_equal(0)
            said = self.out.getvalue().lower()
            expect("no " in said and "was" in said and "removed" not in said).to_equal(
                True
            )
        for folder in (self.state, self.root / "own"):
            expect(self._records_in(folder)).to_equal([])

    def test_a_reset_run_as_root_chowns_only_the_journal_line_to_the_owner_of_the_folder(  # noqa: E501
        self,
    ) -> None:
        own = self._both("password", "session.key")
        with patch("os.fchown") as fchown, patch("os.chown") as chown:
            expect(self._run("reset-password", euid=0)).to_equal(0)
        expect(self._records_in(self.state) + self._records_in(own)).to_equal([])
        # The line added to the journal, in the folder Meepearl reads, is the
        # one thing given, to the owner of that folder.
        fchown.assert_called_once()
        folder = os.lstat(self.state)
        expect(fchown.call_args[0][1:]).to_equal((folder.st_uid, folder.st_gid))
        chown.assert_not_called()

    # -- a folder that is not Meepearl's own is left alone -----------------------

    def _victim(self, *names: str) -> Path:
        """A folder of someone else, with *names* in it, behind a link at ``own``."""
        victim = self.root / "victim"
        victim.mkdir(mode=0o700)
        for name in names:
            (victim / name).write_bytes(b"{}")
            os.chmod(victim / name, 0o600)
        (self.root / "own").symlink_to(victim)
        return victim

    def _left_alone(
        self, victim: Path, names: Tuple[str, ...], status: int, said: str
    ) -> None:
        expect(status).to_equal(1)
        expect(sorted(os.listdir(victim))).to_equal(sorted(names))
        out = self.out.getvalue()
        expect(str(self.root / "own") in out).to_equal(True)
        expect(said in out).to_equal(True)
        expect("remove them by hand" in out).to_equal(True)

    def test_reset_password_leaves_alone_a_folder_reached_through_a_link(self) -> None:
        victim = self._victim("password", "session.key")
        self.state.mkdir(mode=0o700)
        (self.state / "password").write_bytes(b"{}")
        status = self._run("reset-password")
        expect((self.state / "password").exists()).to_equal(False)
        self._left_alone(
            victim, ("password", "session.key"), status, "reached through a link"
        )

    def test_reset_code_leaves_alone_a_folder_reached_through_a_link(self) -> None:
        victim = self._victim(totp.KEPT_AS)
        self.state.mkdir(mode=0o700)
        (self.state / totp.KEPT_AS).write_bytes(b"{}")
        status = self._run("reset-code")
        expect((self.state / totp.KEPT_AS).exists()).to_equal(False)
        self._left_alone(victim, (totp.KEPT_AS,), status, "reached through a link")

    def test_reset_passkeys_leaves_alone_a_folder_reached_through_a_link(self) -> None:
        victim = self._victim(*self._KEYS)
        self.state.mkdir(mode=0o700)
        (self.state / webauthn.KEPT_AS).write_bytes(b"{}")
        status = self._run("reset-passkeys")
        expect((self.state / webauthn.KEPT_AS).exists()).to_equal(False)
        self._left_alone(victim, self._KEYS, status, "reached through a link")

    def test_set_password_leaves_alone_a_folder_reached_through_a_link(self) -> None:
        victim = self._victim("password", "session.key")
        self.state.mkdir(mode=0o700)
        status = self._run("set-password", typed=self._GOOD)
        expect((self.state / "password").exists()).to_equal(True)
        self._left_alone(victim, ("password", "session.key"), status, "was left alone")

    def test_set_code_leaves_alone_a_folder_reached_through_a_link(self) -> None:
        victim = self._victim(totp.KEPT_AS)
        self.state.mkdir(mode=0o700)
        status = self._run("set-code", typed=(self._code_of_the_moment,))
        expect((self.state / totp.KEPT_AS).exists()).to_equal(True)
        self._left_alone(victim, (totp.KEPT_AS,), status, "was left alone")

    def test_a_reset_leaves_alone_a_folder_of_another_account(self) -> None:
        own = self._both("password", "session.key")
        real = os.lstat

        def lstat(path, *arguments, **keywords):  # type: ignore
            found = real(path, *arguments, **keywords)
            if str(path) == str(own):
                values = list(found)
                values[stat.ST_UID] = 4242
                return os.stat_result(values)
            return found

        with patch("os.lstat", side_effect=lstat):
            status = self._run("reset-password")
        expect(status).to_equal(1)
        expect(sorted(os.listdir(own))).to_equal(["password", "session.key"])
        expect((self.state / "password").exists()).to_equal(False)
        expect("belongs to another account" in self.out.getvalue()).to_equal(True)

    def test_a_reset_says_that_the_rest_was_done_when_a_folder_is_left_alone(
        self,
    ) -> None:
        own = self._both("password", "session.key")
        with self._owned_by_another(own):
            status = self._run("reset-password")
        expect(status).to_equal(1)
        expect(
            "Everything else was done: only that folder was not touched."
            in self.out.getvalue()
        ).to_equal(True)

    def test_it_is_not_said_that_the_rest_was_done_when_a_removal_failed_too(
        self,
    ) -> None:
        own = self._both("password", "session.key")
        with self._owned_by_another(own), patch(
            "os.unlink", side_effect=PermissionError("not yours")
        ):
            status = self._run("reset-password")
        expect(status).to_equal(1)
        expect("belongs to another account" in self.out.getvalue()).to_equal(True)
        expect("Everything else was done" in self.out.getvalue()).to_equal(False)

    def _owned_by_another(self, folder: Path):  # type: ignore
        real = os.lstat

        def lstat(path, *arguments, **keywords):  # type: ignore
            found = real(path, *arguments, **keywords)
            if str(path) == str(folder):
                values = list(found)
                values[stat.ST_UID] = 4242
                return os.stat_result(values)
            return found

        return patch("os.lstat", side_effect=lstat)

    def test_set_password_leaves_alone_a_folder_of_another_account(self) -> None:
        # Passes at once: pins the owner check for the set path.
        own = self._both("password")
        (self.state / "password").unlink()
        with self._owned_by_another(own):
            status = self._run("set-password", typed=self._GOOD)
        expect(status).to_equal(1)
        record = json.loads((self.state / "password").read_bytes())
        expect(passwords.matches(record, "long enough now!")).to_equal(True)
        expect((own / "password").read_bytes()).to_equal(b"{}")
        expect("belongs to another account" in self.out.getvalue()).to_equal(True)
        expect("Everything else was done" in self.out.getvalue()).to_equal(True)

    def test_a_link_to_the_folder_worked_in_is_not_reported(self) -> None:
        self.state.mkdir(mode=0o700)
        (self.state / "password").write_bytes(b"{}")
        os.chmod(self.state / "password", 0o600)
        (self.root / "own").symlink_to(self.state)
        expect(self._run("reset-password")).to_equal(0)
        expect((self.state / "password").exists()).to_equal(False)
        expect("left alone" in self.out.getvalue()).to_equal(False)

    def test_a_password_reset_does_not_say_who_chooses_when_the_page_stays_shut(
        self,
    ) -> None:
        self._both("password")
        with patch.object(cli, "_service_uid", return_value=self.owner + 1):
            self._run("reset-password", euid=self.owner)
        said = self.out.getvalue()
        expect("page stays shut" in said).to_equal(True)
        expect("whoever opens" in said).to_equal(False)

    def test_a_linked_folder_is_reported_once(self) -> None:
        (self.root / "real").mkdir(mode=0o700)
        self.state.symlink_to(self.root / "real")
        own = self.root / "own"
        own.mkdir(mode=0o700)
        (own / "password").write_bytes(b"{}")
        expect(self._run("reset-password")).to_equal(1)
        said = self.out.getvalue()
        expect(said.count("reached through a link")).to_equal(1)
        expect("whoever opens" in said).to_equal(False)
        expect("remove them by hand" in said).to_equal(False)

    def test_a_reset_that_finds_nothing_does_not_invite_to_open_a_shut_page(
        self,
    ) -> None:
        # The folder Meepearl reads is reached through a link: nothing was
        # set anywhere, and the page is shut all the same.
        (self.root / "real").mkdir(mode=0o700)
        self.state.symlink_to(self.root / "real")
        expect(self._run("reset-password")).to_equal(1)
        said = self.out.getvalue()
        expect(said.count("reached through a link")).to_equal(1)
        expect("Open Meepearl's page" in said).to_equal(False)
        expect("meepearl set-password" in said).to_equal(False)
        expect("remove them by hand" in said).to_equal(False)
        expect("was left alone" in said).to_equal(False)

    def test_a_reset_that_finds_nothing_says_how_to_put_right_a_folder_of_another_account(  # noqa: E501
        self,
    ) -> None:
        self.state.mkdir(mode=0o700)
        with self._owned_by_another(self.state), patch.object(
            cli, "_service_uid", return_value=self.owner + 1
        ):
            status = self._run("reset-password")
        said = self.out.getvalue()
        expect(status).to_equal(1)
        expect("sudo chown -R" in said).to_equal(True)
        expect(said.count("belongs to another account")).to_equal(1)
        expect("Open Meepearl's page" in said).to_equal(False)
        expect("remove them by hand" in said).to_equal(False)
        expect("was left alone" in said).to_equal(False)

    def test_the_other_resets_that_find_nothing_say_why_the_page_is_shut_too(
        self,
    ) -> None:
        (self.root / "real").mkdir(mode=0o700)
        self.state.symlink_to(self.root / "real")
        for command in ("reset-code", "reset-passkeys"):
            self.out.seek(0)
            self.out.truncate()
            expect(self._run(command)).to_equal(1)
            said = self.out.getvalue()
            expect(said.count("reached through a link")).to_equal(1)
            expect("remove them by hand" in said).to_equal(False)

    def test_root_without_a_service_account_is_told_a_file_is_not_a_folder(
        self,
    ) -> None:
        # The folder Meepearl would read is a file: it is said so, and no
        # account is named, as there is none of the service.
        self.state.write_bytes(b"not a folder")
        self._old_ones(totp.KEPT_AS)
        with patch.object(cli, "_service_uid", _REAL_SERVICE_UID), patch(
            "pwd.getpwnam", side_effect=KeyError("meepearl")
        ):
            self._run("reset-code", euid=0)
        said = self.out.getvalue()
        expect("chown" in said).to_equal(False)
        expect("Give" in said).to_equal(False)
        expect(f"{self.state} is not a folder" in said).to_equal(True)

    # -- a reset is noted in the journal of sign-ins ---------------------------

    def _journal_of(self, folder: Path, entries: object = None) -> Path:
        folder.mkdir(mode=0o700, exist_ok=True)
        kept = folder / "sign-ins"
        if entries is not None:
            kept.write_bytes(entries if isinstance(entries, bytes) else json.dumps(entries).encode())  # type: ignore # noqa: E501
            os.chmod(kept, 0o600)
        return kept

    _TWO = [
        {
            "at": 1,
            "what": "signed_in",
            "from": "192.168.1.2",
            "internet": False,
            "n": 1,
        },
        {
            "at": 2,
            "what": "wrong_password",
            "from": "203.0.113.5",
            "internet": True,
            "n": 2,
        },  # noqa: E501
    ]

    def _kept_files(self, *names: str) -> None:
        self.state.mkdir(mode=0o700, exist_ok=True)
        for name in names:
            (self.state / name).write_bytes(b"{}")
            os.chmod(self.state / name, 0o600)

    def _noted(self, command: str, kind: str, name: str) -> None:
        self._kept_files(name)
        kept = self._journal_of(self.state, self._TWO)
        expect(self._run(command)).to_equal(0)
        found = json.loads(kept.read_bytes())
        expect(len(found)).to_equal(3)
        expect(found[-1]["what"]).to_equal(kind)
        expect(found[-1]["from"]).to_equal("terminal")
        expect(found[-1]["n"]).to_equal(3)
        expect(stat.S_IMODE(os.stat(kept).st_mode)).to_equal(0o600)
        # The server accepts the line.
        with patch("mariner.server.state._FALLBACKS", config.STATE_FALLBACKS):
            state.forget()
            journal.forget()
            self.addCleanup(state.forget)
            self.addCleanup(journal.forget)
            shown = journal.entries()
        expect(shown[0]["what"]).to_equal(kind)
        expect(len(shown)).to_equal(3)

    def test_reset_password_notes_it_in_the_journal(self) -> None:
        self._noted("reset-password", "password_reset_cli", "password")

    def test_reset_code_notes_it_in_the_journal(self) -> None:
        self._noted("reset-code", "code_reset_cli", totp.KEPT_AS)

    def test_reset_passkeys_notes_it_in_the_journal(self) -> None:
        self._noted("reset-passkeys", "passkeys_reset_cli", webauthn.KEPT_AS)

    def test_a_reset_with_nothing_to_remove_notes_nothing(self) -> None:
        self.state.mkdir(mode=0o700)
        expect(self._run("reset-password")).to_equal(0)
        expect((self.state / "sign-ins").exists()).to_equal(False)

    def test_a_journal_that_cannot_be_read_is_left_as_it_is(self) -> None:
        self._kept_files("password")
        kept = self._journal_of(self.state, b"garbage")
        expect(self._run("reset-password")).to_equal(0)
        expect(kept.read_bytes()).to_equal(b"garbage")
        expect(
            "This was not noted in Meepearl's journal of sign-ins"
            in self.out.getvalue()
        ).to_equal(
            True
        )  # noqa: E501

    def test_a_journal_that_is_not_a_list_of_entries_is_left_as_it_is(self) -> None:
        self._kept_files("password")
        kept = self._journal_of(self.state, b'{"a": 1}')
        self._run("reset-password")
        expect(kept.read_bytes()).to_equal(b'{"a": 1}')

    def test_a_journal_that_is_not_there_is_started(self) -> None:
        self._kept_files("password")
        expect(self._run("reset-password")).to_equal(0)
        found = json.loads((self.state / "sign-ins").read_bytes())
        expect(len(found)).to_equal(1)
        expect(found[0]["n"]).to_equal(1)

    def test_a_journal_that_cannot_be_written_is_said_and_changes_no_status(
        self,
    ) -> None:
        self._kept_files("password")
        with patch.object(
            cli, "_keep", side_effect=lambda d, n, r: OSError("disk full")
        ):
            status = self._run("reset-password")
        expect(status).to_equal(0)
        expect(
            "not noted in Meepearl's journal of sign-ins (disk full)"
            in self.out.getvalue()
        ).to_equal(
            True
        )  # noqa: E501

    def test_the_journal_is_noted_in_the_folder_mariner_reads_only(self) -> None:
        own = self._both("password")
        self._journal_of(self.state, self._TWO)
        self._journal_of(own, self._TWO)
        expect(self._run("reset-password")).to_equal(0)
        expect(len(json.loads((self.state / "sign-ins").read_bytes()))).to_equal(3)
        expect(len(json.loads((own / "sign-ins").read_bytes()))).to_equal(2)

    def _swapped_while_writing(self):  # type: ignore
        """At the moment the temporary file is made, the state folder is
        renamed aside and a link to ``victim`` put in its place."""
        real_open = os.open
        victim = self.root / "victim"
        victim.mkdir(mode=0o700, exist_ok=True)
        done: List[bool] = []

        def opened(path, flags, *arguments, **keywords):  # type: ignore
            if keywords.get("dir_fd") is not None and flags & os.O_CREAT and not done:
                done.append(True)
                os.rename(self.state, self.root / "aside")
                os.symlink(victim, self.state)
            return real_open(path, flags, *arguments, **keywords)

        return patch("os.open", side_effect=opened), victim

    def test_a_folder_swapped_for_a_link_while_writing_gets_nothing(self) -> None:
        self.state.mkdir(mode=0o700)
        swap, victim = self._swapped_while_writing()
        with swap:
            status = self._run("set-password", typed=self._GOOD)
        expect(os.listdir(victim)).to_equal([])
        # The record went where the open folder went: the one set aside. The
        # command still says "in <state>", a link by then: the race's residue.
        expect((self.root / "aside" / "password").exists()).to_equal(True)
        expect(status).to_equal(0)
        expect(
            f"The password was set (in {self.state})." in self.out.getvalue()
        ).to_equal(True)

    def test_the_journal_line_is_not_written_through_a_swapped_folder(self) -> None:
        self._kept_files("password")
        self._journal_of(self.state, self._TWO)
        swap, victim = self._swapped_while_writing()
        with swap:
            status = self._run("reset-password")
        expect(os.listdir(victim)).to_equal([])
        expect(status).to_equal(0)
        expect(
            len(json.loads((self.root / "aside" / "sign-ins").read_bytes()))
        ).to_equal(3)

    def test_the_temporary_file_is_gone_when_putting_it_in_place_fails(self) -> None:
        self.state.mkdir(mode=0o700)
        with patch("os.replace", side_effect=OSError("no room")):
            expect(self._run("set-password", typed=self._GOOD)).to_equal(1)
        expect("no room" in self.out.getvalue()).to_equal(True)
        expect(os.listdir(self.state)).to_equal([])

    def test_a_journal_far_too_big_is_left_as_it_is(self) -> None:
        self._kept_files("password")
        big = b" " * (2 * 1024 * 1024) + b"[]"
        kept = self._journal_of(self.state, big)
        expect(self._run("reset-password")).to_equal(0)
        expect(kept.read_bytes() == big).to_equal(True)
        expect(
            "This was not noted in Meepearl's journal of sign-ins"
            in self.out.getvalue()
        ).to_equal(True)

    def test_a_reset_that_removed_nothing_notes_nothing(self) -> None:
        self._kept_files("password")
        kept = self._journal_of(self.state, self._TWO)
        before = kept.read_bytes()
        with patch("os.unlink", side_effect=PermissionError("not yours")):
            expect(self._run("reset-password")).to_equal(1)
        expect(kept.read_bytes() == before).to_equal(True)

    def test_the_commands_name_the_kinds_the_server_knows(self) -> None:
        expect(cli._JOURNAL).to_equal(journal.KEPT_AS)
        for kind in (cli._PASSWORD_RESET, cli._CODE_RESET, cli._PASSKEYS_RESET):
            expect(kind in journal.WHATS).to_equal(True)

    def test_a_link_on_the_way_to_the_folder_is_refused_too(self) -> None:
        (self.root / "real").mkdir(mode=0o700)
        (self.root / "real" / "state").mkdir(mode=0o700)
        (self.root / "real" / "state" / "password").write_bytes(b"{}")
        (self.root / "way").symlink_to(self.root / "real")
        self.state.mkdir(mode=0o700)
        with patch("mariner.config.STATE_FALLBACKS", [str(self.root / "way/state")]):
            status = self._run("reset-password")
        expect(status).to_equal(1)
        expect((self.root / "real" / "state" / "password").exists()).to_equal(True)
        expect("reached through a link" in self.out.getvalue()).to_equal(True)

    def test_a_folder_of_root_is_worked_in_when_the_command_runs_as_root(self) -> None:
        own = self._old_ones("password")
        real = os.lstat

        def lstat(path, *arguments, **keywords):  # type: ignore
            found = real(path, *arguments, **keywords)
            if str(path) == str(own):
                values = list(found)
                values[stat.ST_UID] = 0
                return os.stat_result(values)
            return found

        with patch.object(cli, "_service_uid", return_value=self.owner + 1), patch(
            "os.lstat", side_effect=lstat
        ):
            status = self._run("reset-password", euid=0)
        expect(status).to_equal(0)
        expect(os.listdir(own)).to_equal([])
        expect("left alone" in self.out.getvalue()).to_equal(False)

    def test_as_root_a_file_that_is_a_folder_is_not_met_with_sudo(self) -> None:
        self.state.mkdir(mode=0o700)
        (self.state / totp.KEPT_AS).mkdir()
        expect(self._run("reset-code", euid=0)).to_equal(1)
        said = self.out.getvalue()
        expect("by hand" in said).to_equal(True)
        expect("sudo" in said).to_equal(False)

    def test_an_old_one_that_is_a_folder_is_not_said_to_be_used_again(self) -> None:
        self.state.mkdir(mode=0o700)
        old = self._old_ones()
        (old / "password").mkdir()
        expect(self._run("set-password", typed=self._GOOD)).to_equal(1)
        said = self.out.getvalue()
        expect("by hand" in said).to_equal(True)
        expect("would use it again" in said).to_equal(False)

    def test_a_permission_error_for_another_account_still_says_sudo(self) -> None:
        self._both(totp.KEPT_AS)
        with patch("os.unlink", side_effect=PermissionError("no")):
            expect(self._run("reset-code")).to_equal(1)
        expect("sudo" in self.out.getvalue()).to_equal(True)

    def test_as_root_without_a_service_account_it_does_not_say_what_it_cannot_know(
        self,
    ) -> None:
        with patch.object(cli, "_service_uid", _REAL_SERVICE_UID), patch(
            "pwd.getpwnam", side_effect=KeyError("meepearl")
        ):
            self._old_ones(totp.KEPT_AS)
            expect(self._run("reset-code", euid=0)).to_equal(0)
        said = self.out.getvalue()
        expect("cannot be told from here" in said).to_equal(True)
        expect("nothing is set" in said).to_equal(False)

    # -- the folder Meepearl reads is an ordinary file ---------------------------

    def _says_it_is_not_a_folder(self, said: str) -> None:
        expect(f"{self.state} is not a folder" in said).to_equal(True)
        expect("its page stays shut" in said).to_equal(True)
        expect("Remove it, or name a folder under [state]" in said).to_equal(True)
        expect("chown" in said).to_equal(False)
        expect("belongs to another account" in said).to_equal(False)
        expect("Give " in said).to_equal(False)
        expect("Open Meepearl's page" in said).to_equal(False)
        expect("meepearl set-password" in said).to_equal(False)

    def test_a_reset_that_finds_nothing_says_a_file_there_is_not_a_folder(
        self,
    ) -> None:
        self.state.write_bytes(b"not a folder")
        expect(self._run("reset-password")).to_equal(1)
        self._says_it_is_not_a_folder(self.out.getvalue())
        expect(self.state.read_bytes()).to_equal(b"not a folder")

    def test_a_reset_that_clears_the_spare_folder_says_a_file_is_not_a_folder(
        self,
    ) -> None:
        self.state.write_bytes(b"not a folder")
        own = self._old_ones("password", "session.key")
        expect(self._run("reset-password")).to_equal(1)
        self._says_it_is_not_a_folder(self.out.getvalue())
        expect(os.listdir(own)).to_equal([])

    def test_the_other_resets_say_a_file_is_not_a_folder_too(self) -> None:
        self.state.write_bytes(b"not a folder")
        for command in ("reset-code", "reset-passkeys"):
            self.out.seek(0)
            self.out.truncate()
            expect(self._run(command)).to_equal(1)
            self._says_it_is_not_a_folder(self.out.getvalue())

    def _says_a_file_cannot_keep_it(self, said: str) -> None:
        expect(f"{self.state} (it is not a folder)" in said).to_equal(True)
        expect("Remove it, or name a folder under [state]" in said).to_equal(True)
        expect("Nothing was changed." in said).to_equal(True)
        expect("sudo" in said).to_equal(False)

    def test_set_password_with_a_file_for_folder_says_what_to_do(self) -> None:
        self.state.write_bytes(b"not a folder")
        expect(self._run("set-password", typed=self._GOOD)).to_equal(1)
        self._says_a_file_cannot_keep_it(self.out.getvalue())
        expect(self.state.read_bytes()).to_equal(b"not a folder")

    def test_set_password_with_a_file_for_folder_asks_nothing(self) -> None:
        self.state.write_bytes(b"not a folder")
        expect(self._run("set-password")).to_equal(1)
        self._says_a_file_cannot_keep_it(self.out.getvalue())

    def test_set_code_with_a_file_for_folder_shows_no_key(self) -> None:
        self.state.write_bytes(b"not a folder")
        expect(self._run("set-code")).to_equal(1)
        said = self.out.getvalue()
        self._says_a_file_cannot_keep_it(said)
        expect("add an account with this key" in said).to_equal(False)
        expect("otpauth" in said).to_equal(False)
        expect(self.state.read_bytes()).to_equal(b"not a folder")

    def _spare_with_every_record(self) -> Path:
        return self._old_ones("access-keys", "access-keys-only", "one-time-code")

    def test_reset_passkeys_does_not_say_that_signing_in_works_where_the_page_is_shut(  # noqa: E501
        self,
    ) -> None:
        self.state.write_bytes(b"not a folder")
        own = self._spare_with_every_record()
        for name in os.listdir(own):
            os.chmod(own / name, 0o600)
        expect(self._run("reset-passkeys")).to_equal(1)
        said = self.out.getvalue()
        expect("its page stays shut" in said).to_equal(True)
        expect("delete it there" in said).to_equal(True)
        expect("sign in from the Internet again" in said).to_equal(False)
        expect("until it is, nobody signs in" in said).to_equal(False)

    def test_reset_code_does_not_speak_of_signing_in_where_the_page_is_shut(
        self,
    ) -> None:
        self.state.write_bytes(b"not a folder")
        own = self._spare_with_every_record()
        for name in os.listdir(own):
            os.chmod(own / name, 0o600)
        expect(self._run("reset-code")).to_equal(1)
        said = self.out.getvalue()
        expect("its page stays shut" in said).to_equal(True)
        expect("nobody signs in from the Internet" in said).to_equal(False)

    def test_a_reset_that_finds_nothing_does_not_look_in_a_file(self) -> None:
        self.state.write_bytes(b"not a folder")
        expect(self._run("reset-password")).to_equal(1)
        said = self.out.getvalue()
        expect("looked in" in said).to_equal(True)
        expect(f"looked in {self.root / 'own'})" in said).to_equal(True)
        expect(str(self.state) in said.split("looked in")[1].split(")")[0]).to_equal(
            False
        )

    # -- "Run this command with sudo." only to an account that is not root ------

    _FULL = OSError(errno.ENOSPC, "No space left on device")
    _FREE = "Free some space or put the folder right, then run this command again."

    def _set_code_that_cannot_keep_it(self, problem: object, euid: int) -> str:
        self.state.mkdir(mode=0o700)
        secret = "JBSWY3DPEHPK3PXP"
        with patch.object(totp, "new_secret", return_value=secret), patch.object(
            totp, "step_of", return_value=5
        ), patch.object(cli, "_keep", return_value=problem):
            expect(self._run("set-code", typed=("123456",), euid=euid)).to_equal(1)
        return self.out.getvalue()

    def _set_password_that_cannot_keep_it(self, problem: object, euid: int) -> str:
        self.state.mkdir(mode=0o700)
        with patch.object(cli, "_keep", return_value=problem):
            expect(self._run("set-password", typed=self._GOOD, euid=euid)).to_equal(1)
        return self.out.getvalue()

    def test_set_password_that_cannot_keep_it_does_not_say_sudo_to_root(self) -> None:
        said = self._set_password_that_cannot_keep_it(self._FULL, 0)
        expect("No space left on device" in said).to_equal(True)
        expect("sudo" in said).to_equal(False)
        expect(self._FREE in said).to_equal(True)
        expect(said.rstrip().endswith("Nothing was changed.")).to_equal(True)

    def test_set_password_that_cannot_keep_it_says_sudo_to_another_account(
        self,
    ) -> None:
        said = self._set_password_that_cannot_keep_it(
            PermissionError(errno.EACCES, "Permission denied"), 1000
        )
        expect("Run this command with sudo." in said).to_equal(True)
        expect(self._FREE in said).to_equal(False)
        expect(said.rstrip().endswith("Nothing was changed.")).to_equal(True)

    def test_set_password_on_a_full_card_does_not_say_sudo_to_another_account(
        self,
    ) -> None:
        said = self._set_password_that_cannot_keep_it(self._FULL, 1000)
        expect("No space left on device" in said).to_equal(True)
        expect("sudo" in said).to_equal(False)
        expect(self._FREE in said).to_equal(True)
        expect(said.rstrip().endswith("Nothing was changed.")).to_equal(True)

    def test_set_code_that_cannot_keep_it_does_not_say_sudo_to_root(self) -> None:
        said = self._set_code_that_cannot_keep_it(self._FULL, 0)
        expect("No space left on device" in said).to_equal(True)
        expect("sudo" in said).to_equal(False)
        expect(self._FREE in said).to_equal(True)
        expect(said.rstrip().endswith("Nothing was changed.")).to_equal(True)

    def test_set_code_that_cannot_keep_it_says_sudo_to_another_account(self) -> None:
        said = self._set_code_that_cannot_keep_it(
            PermissionError(errno.EPERM, "Operation not permitted"), 1000
        )
        expect("Run this command with sudo." in said).to_equal(True)
        expect(said.rstrip().endswith("Nothing was changed.")).to_equal(True)

    def test_set_code_on_a_full_card_does_not_say_sudo_to_another_account(self) -> None:
        said = self._set_code_that_cannot_keep_it(self._FULL, 1000)
        expect("sudo" in said).to_equal(False)
        expect(self._FREE in said).to_equal(True)
        expect(said.rstrip().endswith("Nothing was changed.")).to_equal(True)

    # -- where the service is installed, the commands read what it reads ---------

    def _installed_as_a_service(self) -> Path:
        """Set the scene of a computer where the package is installed.

        The settings of the service name ``self.state``; a decoy folder is
        named by a ``config.toml`` in the folder the command is run from.
        Returns the decoy.
        """
        # What the commands would read the settings with, not the patched name.
        real = patch("mariner.config.get_state_directory", _REAL_GET_STATE_DIRECTORY)
        real.start()
        self.addCleanup(real.stop)
        account = patch("mariner.config.service_uid", return_value=self.owner)
        account.start()
        self.addCleanup(account.stop)
        if self.owner != 0:
            # The service is not the account that runs the tests.
            other = patch.object(cli, "_runs_under_another_account", return_value=True)
            other.start()
            self.addCleanup(other.stop)
        etc = self.root / "etc"
        etc.mkdir()
        (etc / "config.toml").write_text(f'[state]\ndirectory = "{self.state}"\n')
        roothome = self.root / "roothome" / ".meepearl"
        roothome.mkdir(parents=True)
        for name, value in (
            ("PACKAGED_SETTINGS", str(etc / "config.toml")),
            ("HOME_SETTINGS", str(roothome / "config.toml")),
        ):
            settings = patch(f"mariner.config.{name}", value)
            settings.start()
            self.addCleanup(settings.stop)
        here = self.root / "cwd"
        here.mkdir()
        before = os.getcwd()
        os.chdir(here)
        self.addCleanup(os.chdir, before)
        decoy = self.root / "decoy"
        decoy.mkdir(mode=0o700)
        config._get_config.cache_clear()
        self.addCleanup(config._get_config.cache_clear)
        return decoy

    def test_as_root_a_config_left_in_the_current_folder_is_not_read_where_the_service_is_installed(  # noqa: E501
        self,
    ) -> None:
        decoy = self._installed_as_a_service()
        (self.root / "cwd" / "config.toml").write_text(
            f'[state]\ndirectory = "{decoy}"\n'
        )
        self.state.mkdir(mode=0o700)
        expect(self._run("set-password", typed=self._GOOD, euid=0)).to_equal(0)
        expect((self.state / "password").exists()).to_equal(True)
        expect(list(decoy.iterdir())).to_equal([])
        expect(str(self.state) in self.out.getvalue()).to_equal(True)

    def test_as_root_the_config_in_root_s_home_is_not_read_where_the_service_is_installed(  # noqa: E501
        self,
    ) -> None:
        decoy = self._installed_as_a_service()
        (self.root / "roothome" / ".meepearl" / "config.toml").write_text(
            f'[state]\ndirectory = "{decoy}"\n'
        )
        self.state.mkdir(mode=0o700)
        expect(self._run("set-password", typed=self._GOOD, euid=0)).to_equal(0)
        expect((self.state / "password").exists()).to_equal(True)
        expect(list(decoy.iterdir())).to_equal([])
        expect(str(self.state) in self.out.getvalue()).to_equal(True)

    def test_as_root_no_spare_folder_is_used_where_the_service_is_installed(
        self,
    ) -> None:
        self._installed_as_a_service()
        spare = self.root / "own"
        spare.mkdir(mode=0o700)
        expect(self._run("set-password", typed=self._GOOD, euid=0)).to_equal(1)
        said = self.out.getvalue()
        expect(f"There is no {self.state} yet" in said).to_equal(True)
        expect("start Meepearl once" in said).to_equal(False)
        expect(list(spare.iterdir())).to_equal([])
        expect(self.state.exists()).to_equal(False)

    def test_for_the_service_with_no_folder_it_says_to_run_the_setup_script(
        self,
    ) -> None:
        self._installed_as_a_service()
        for command, typed in (("set-password", self._GOOD), ("set-code", ())):
            with self.subTest(command=command):
                self.out = io.StringIO()
                expect(self._run(command, typed=typed, euid=0)).to_equal(1)
                said = " ".join(self.out.getvalue().split())
                expect(
                    f"There is no {self.state} yet: run sudo meepearl-setup-pi"
                    " --only password, which makes it and asks for the password."
                    in said
                ).to_equal(True)
                expect("start Meepearl once" in said).to_equal(False)
                expect(self.state.exists()).to_equal(False)

    def test_run_by_hand_with_no_folder_it_still_says_to_start_mariner_once(
        self,
    ) -> None:
        # No account of the service: Meepearl is run by hand, and the setup
        # script has no password to ask for there.
        for command, typed in (("set-password", self._GOOD), ("set-code", ())):
            with self.subTest(command=command):
                self.out = io.StringIO()
                expect(self._run(command, typed=typed, euid=0)).to_equal(1)
                said = self.out.getvalue()
                expect("start Meepearl once" in said).to_equal(True)
                expect("meepearl-setup-pi" in said).to_equal(False)

    def test_reset_password_as_root_does_not_clear_a_spare_folder_where_the_service_is_installed(  # noqa: E501
        self,
    ) -> None:
        self._installed_as_a_service()
        spare = self.root / "own"
        spare.mkdir(mode=0o700)
        (spare / "password").write_bytes(b"{}")
        os.chmod(spare / "password", 0o600)
        self.state.mkdir(mode=0o700)
        expect(self._run("reset-password", euid=0)).to_equal(0)
        said = self.out.getvalue()
        expect(f"No password was set (looked in {self.state})" in said).to_equal(True)
        expect(str(spare) in said).to_equal(False)
        expect((spare / "password").exists()).to_equal(True)

    def test_set_password_as_the_service_s_account_reads_the_packaged_settings(
        self,
    ) -> None:
        decoy = self._installed_as_a_service()
        (self.root / "cwd" / "config.toml").write_text(
            f'[state]\ndirectory = "{decoy}"\n'
        )
        self.state.mkdir(mode=0o700)
        status = self._run("set-password", typed=self._GOOD, euid=self.owner)
        expect(status).to_equal(0)
        expect((self.state / "password").exists()).to_equal(True)
        expect(list(decoy.iterdir())).to_equal([])

    def test_without_the_service_root_still_falls_back_on_its_home_folder(
        self,
    ) -> None:
        # A developer, run as root with no account of the service: as before.
        (self.root / "blocked").write_text("a file where a parent should be")
        real = patch(
            "mariner.config.get_state_directory",
            return_value=str(self.root / "blocked" / "state"),
        )
        real.start()
        self.addCleanup(real.stop)
        own = self.root / "own"
        own.mkdir(mode=0o700)
        with patch("mariner.config.service_uid", return_value=None), patch.object(
            cli, "_service_uid", _REAL_SERVICE_UID
        ), patch("pwd.getpwnam", side_effect=KeyError("meepearl")), patch("os.fchown"):
            status = self._run("set-password", typed=self._GOOD, euid=0)
        expect(status).to_equal(0)
        expect((own / "password").exists()).to_equal(True)

    def test_none_of_these_made_a_folder_in_the_places_never_made(self) -> None:
        # Run under the same fixtures: nothing made the folder of the service
        # or the one in the home of whoever runs the tests.
        from mariner.tests import leftovers

        for place, existed in leftovers.EXISTED_AT_START.items():
            expect(os.path.lexists(place)).to_equal(existed)

    # -- check-internet --------------------------------------------------------

    def _fake_surroundings(self, **changes: object) -> object:
        from mariner.tests.test_internet_check import Fakes

        fakes = Fakes()
        for key, value in changes.items():
            setattr(fakes, key, value)
        return fakes.surroundings()

    def test_check_internet_is_listed_in_the_usage(self) -> None:
        expect(self._run("--frobnicate")).to_equal(2)
        expect("check-internet" in self.out.getvalue()).to_equal(True)

    def test_check_internet_prints_the_lines_and_the_summary(self) -> None:
        with patch.object(
            cli, "_internet_surroundings", return_value=self._fake_surroundings()
        ):
            status = self._run("check-internet")
        lines = self.out.getvalue().splitlines()
        expect(status).to_equal(0)
        expect(lines[0].startswith("ok:")).to_equal(True)
        expect(lines[-1]).to_equal("Nothing left to do that can be seen from here.")

    def test_check_internet_returns_1_when_something_is_to_do(self) -> None:
        with patch.object(
            cli,
            "_internet_surroundings",
            return_value=self._fake_surroundings(name=None),
        ):
            status = self._run("check-internet")
        expect(status).to_equal(1)
        expect(self.out.getvalue().splitlines()[-1].endswith("to do.")).to_equal(True)

    def test_check_internet_does_not_load_the_server(self) -> None:
        code = (
            "import sys, mariner.cli; "
            "bad = [m for m in sys.modules "
            "if m == 'flask' or m.startswith('mariner.server')]; "
            "sys.exit(1 if bad else 0)"
        )
        done = subprocess.run(
            [sys.executable, "-I", "-c", code],
            env={"HOME": str(self.root)},
            cwd=str(self.root),
            capture_output=True,
            timeout=60,
        )
        expect(done.returncode).to_equal(0)

    def test_building_the_real_surroundings_makes_nothing(self) -> None:
        before = sorted(os.walk(self.root))
        surroundings = cli._internet_surroundings()
        expect(sorted(os.walk(self.root))).to_equal(before)
        expect(surroundings.https_port).to_equal(config.get_https_port())
        expect(surroundings.state_folder is None).to_equal(True)  # nothing there yet
