import errno
import logging
import os
import socket
import tempfile
import threading
from typing import Any, Callable, Dict, List, Optional, Set
from unittest import TestCase
from unittest.mock import MagicMock, call, patch

from pyexpect import expect

from mariner import server
from mariner.tests.logs import expect_warnings

# The check of the ports as written, before the set-up of the tests below
# stands in for it.
_PORTS_CHECKED: Optional[object] = getattr(server, "_check_ports_are_free", None)


class StartupTest(TestCase):
    def setUp(self) -> None:
        # Registered first, so looked at last.
        self.addCleanup(self._nothing_is_left_running, set(threading.enumerate()))
        # The ports of the machine the tests run on are not looked at: the
        # tests that do look at them say so.
        self.asked_on_the_boot_drive: MagicMock = MagicMock()
        if _PORTS_CHECKED is not None:
            checked = patch.object(server, "_check_ports_are_free")
            checked.start()
            self.addCleanup(checked.stop)
        # Without a certificate the page is served in the clear, and that is
        # said at WARNING at each start: ``self.warned`` holds it.
        self.warned = expect_warnings(self, "mariner.server")
        # Starting sets these for the web server: not for the tests that
        # run after these.
        for name in ("password_refusal", "plain_refusal", "UPLOAD_PREFIXES"):
            self.addCleanup(setattr, server.early, name, getattr(server.early, name))
        # Nor how much is logged: starting sets the level of what it names.
        for name in ("", "mariner", "waitress"):
            logger = logging.getLogger(name)
            self.addCleanup(logger.setLevel, logger.level)
        # Nor where temporary files go: starting sends them to the spool
        # directory, for the whole process.
        self.addCleanup(setattr, tempfile, "tempdir", tempfile.tempdir)
        # Nor what it sets for the application.
        kept = patch.dict(server.flask_app.config)
        kept.start()
        self.addCleanup(kept.stop)
        # Nothing is left running that would tell Home Assistant or others, or
        # ask the printer during the tests that run after these.
        for running in (
            server.home_assistant,
            server.mqtt,
            server.homekit,
            server.robots,
            server.thermometer,
            server.heating,
            server.fan,
            server.waiting,
            server.light,
            server.upkeep,
            server.cameras,
            server.timelapse,
            server.growth,
            server.arrival,
            server.dropped,
            server.supply,
        ):
            started = patch.object(running, "start")
            started.start()
            self.addCleanup(started.stop)
        # No certificate is looked for, nor made, unless a test says so.
        looked_for = patch.object(server.certificate, "in_use", return_value=None)
        self.certificate = looked_for.start()
        self.addCleanup(looked_for.stop)
        # Whatever the configuration of who runs the tests says.
        for name, value in (("get_http_host", "0.0.0.0"), ("get_http_port", 5050)):
            where = patch.object(server.config, name, return_value=value)
            where.start()
            self.addCleanup(where.stop)

    def _nothing_is_left_running(self, before: Set[threading.Thread]) -> None:
        left = [t.name for t in threading.enumerate() if t not in before]
        self.assertEqual(left, [], "started by a test, and still running")

    def test_unfinished_transfers_are_cleared_before_anything_else_runs(self) -> None:
        order: List[str] = []

        def record(name: str) -> Callable[..., Any]:
            def recorder(*args: Any, **kwargs: Any) -> Any:
                order.append(name)
                return recorder

            # Returning itself lets it stand in for a class whose instance
            # is then started, as CacheBootstrapper().start() is.
            recorder.start = lambda: None  # type: ignore[attr-defined]
            return recorder

        # Beside the others below: Python nests no more than twenty.
        for name, running in (
            ("waiting", server.waiting),
            ("growth", server.growth),
            ("arrival", server.arrival),
            ("dropped", server.dropped),
            ("supply", server.supply),
        ):
            started = patch.object(running, "start", side_effect=record(name))
            started.start()
            self.addCleanup(started.stop)

        with patch.object(
            server.logging, "basicConfig", side_effect=record("logging")
        ), patch.object(server.logging.getLogger(), "handlers", []), patch.object(
            server, "keep_requests_on_one_line", side_effect=record("log filter")
        ), patch.object(
            server.diagnostics, "note_problems"
        ), patch.object(
            server, "empty_cache", side_effect=record("cache emptied")
        ), patch.object(
            server, "remove_stale_scratch_files", side_effect=record("cleanup")
        ), patch.object(
            server, "CacheBootstrapper", side_effect=record("cache warm-up")
        ), patch.object(
            server, "start_providers", side_effect=record("providers")
        ), patch.object(
            server.home_assistant, "start", side_effect=record("Home Assistant")
        ), patch.object(
            server.following, "start", side_effect=record("following")
        ), patch.object(
            server.thermometer, "start", side_effect=record("thermometer")
        ), patch.object(
            server.heating, "start", side_effect=record("heating")
        ), patch.object(
            server.fan, "start", side_effect=record("fan")
        ), patch.object(
            server.light, "start", side_effect=record("light")
        ), patch.object(
            server.upkeep, "start", side_effect=record("upkeep")
        ), patch.object(
            server.cameras, "start", side_effect=record("cameras")
        ), patch.object(
            server.timelapse, "start", side_effect=record("timelapse")
        ), patch.object(
            server, "serve", side_effect=record("serve")
        ), patch.object(
            server.state, "session_key", return_value=b"k" * 32
        ), patch.object(
            server.auth, "clear_if_asked_on_the_boot_drive"
        ):
            server.main()

        # The cleanup comes after logging is set up, so it can report what it
        # removed, and before anything that reads or writes the files
        # directory: the cache warm-up walks it, the providers and the web
        # server can start transfers into it.
        self.assertEqual(
            order,
            [
                "logging",
                # Once the handlers exist, and before anything can be logged
                # about a request.
                "log filter",
                "cleanup",
                # What was remembered of files that are gone since goes
                # too; the warm-up reads again those that are there.
                "cache emptied",
                "cache warm-up",
                "providers",
                # Ready to pass on what is seen of a print from the first look.
                "Home Assistant",
                "following",
                "thermometer",
                "heating",
                "fan",
                "waiting",
                "light",
                "upkeep",
                "cameras",
                "timelapse",
                "growth",
                # Before what notices the files that came another way: it is
                # told of them.
                "arrival",
                "dropped",
                "supply",
                "serve",
            ],
        )

    def test_where_temporary_files_go_is_put_back_once_the_test_is_over(self) -> None:
        # Starting sends them to the spool directory for the whole process:
        # the tests that run after this one would write there.
        before = tempfile.tempdir
        spool = tempfile.mkdtemp()
        self.addCleanup(os.rmdir, spool)
        with patch.object(server.config, "get_spool_directory", return_value=spool):
            self._started()
        # Starting did move them: what is put back is not what was there
        # by chance.
        expect(tempfile.tempdir).to_equal(spool)
        self.doCleanups()
        expect(tempfile.tempdir).to_equal(before)

    def _started(self, **patches: Any) -> Any:
        with patch.object(server.logging, "basicConfig"), patch.object(
            server.logging.getLogger(), "handlers", []
        ), patch.object(server, "empty_cache"), patch.object(
            server, "remove_stale_scratch_files"
        ), patch.object(
            server, "CacheBootstrapper"
        ), patch.object(
            server, "start_providers"
        ), patch.object(
            server.following, "start"
        ), patch.object(
            server.state, "session_key", return_value=b"k" * 32
        ), patch.object(
            server.auth, "clear_if_asked_on_the_boot_drive"
        ) as self.asked_on_the_boot_drive, patch.object(
            server, "serve"
        ) as serve:
            server.main()
        return serve

    def test_the_web_server_asks_for_the_password_before_taking_a_body(self) -> None:
        # With the session the request's cookies make, as the application
        # itself would.
        with patch.object(server, "use_spool_directory"):
            self._started()
        with patch.object(server.sessions, "read", return_value={"held": 1}) as read:
            with patch.object(
                server.auth, "refusal", return_value={"code": "x"}
            ) as refusal:
                password_refusal = server.early.password_refusal
                assert password_refusal is not None
                answer = password_refusal(
                    "POST",
                    "/api/upload_file",
                    {"Cookie": "a=b", "X-Meepearl-Key": "the key"},
                    "203.0.113.5",
                )
        self.assertEqual(answer, {"code": "x"})
        read.assert_called_once_with(server.flask_app, "a=b", "the key")
        refusal.assert_called_once_with(
            "/api/upload_file", {"held": 1}, "the key", "POST", "203.0.113.5"
        )

    def test_a_password_that_is_lost_is_looked_for_on_the_boot_drive(self) -> None:
        with patch.object(server, "use_spool_directory"):
            self._started()
        self.asked_on_the_boot_drive.assert_called_once_with()

    def test_every_session_ends_when_what_was_signed_out_of_cannot_be_read(
        self,
    ) -> None:
        with patch.object(server, "use_spool_directory"), patch.object(
            server.auth, "signed_out_list_is_usable", return_value=False
        ), patch.object(
            server.state, "new_session_key", return_value=b"n" * 32
        ) as renewed, patch.object(
            server.auth, "start_signed_out_list_again"
        ) as again:
            with self.assertLogs("mariner.server", level="WARNING"):
                self._started()
        renewed.assert_called_once_with()
        again.assert_called_once_with()
        self.assertEqual(server.flask_app.config["SECRET_KEY"], b"n" * 32)

    def test_a_list_that_still_cannot_be_read_ends_every_session(self) -> None:
        # Looked at twice and still out of reach: Meepearl starts, and no
        # session from before is good, as with a damaged list.
        with patch.object(server, "use_spool_directory"), patch.object(
            server.auth,
            "signed_out_list_is_usable",
            side_effect=OSError(5, "Input/output error"),
        ), patch.object(
            server.state, "new_session_key", return_value=b"n" * 32
        ) as renewed, patch.object(
            server.state, "session_key_is_kept", return_value=True
        ), patch.object(
            server.auth, "start_signed_out_list_again"
        ) as again:
            with self.assertLogs("mariner.server", level="WARNING"):
                self._started()
        renewed.assert_called_once_with()
        again.assert_called_once_with()
        self.assertEqual(server.flask_app.config["SECRET_KEY"], b"n" * 32)

    def test_a_damaged_list_is_left_as_it_is_where_the_new_key_is_not_kept(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, "s")
            with patch.object(
                server.config, "get_state_directory", return_value=folder
            ):
                server.state.forget()
                self.addCleanup(server.state.forget)
                server.state.write(server.auth._SIGNED_OUT_AS, b"{ damaged")
                listed = os.path.join(folder, server.auth._SIGNED_OUT_AS)
                with open(listed, "rb") as file:
                    before = file.read()
                real: Callable[[Any, Any], None] = os.replace

                def not_the_key(source: Any, target: Any) -> Any:
                    if os.path.basename(str(target)) == "session.key":
                        raise OSError(5, "Input/output error")
                    return real(source, target)

                with patch.object(server, "use_spool_directory"), patch.object(
                    server.state, "session_key", wraps=server.state.session_key
                ), patch("os.replace", side_effect=not_the_key):
                    with self.assertLogs("mariner", level="WARNING"):
                        self._started()
                with open(listed, "rb") as file:
                    self.assertEqual(file.read(), before)

    def test_a_sign_out_does_not_replace_a_damaged_list_where_the_key_is_not_kept(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, "s")
            with patch.object(
                server.config, "get_state_directory", return_value=folder
            ):
                server.state.forget()
                self.addCleanup(server.state.forget)
                self.addCleanup(server.auth.forget_signed_out)
                server.state.write(server.auth._SIGNED_OUT_AS, b"{ damaged")
                listed = os.path.join(folder, server.auth._SIGNED_OUT_AS)
                with open(listed, "rb") as file:
                    before = file.read()
                real: Callable[[Any, Any], None] = os.replace

                def not_the_key(source: Any, target: Any) -> Any:
                    if os.path.basename(str(target)) == "session.key":
                        raise OSError(5, "Input/output error")
                    return real(source, target)

                with patch.object(server, "use_spool_directory"), patch(
                    "os.replace", side_effect=not_the_key
                ):
                    with self.assertLogs("mariner", level="WARNING"):
                        self._started()
                    noted = server.auth._note_signed_out("one")
                self.assertEqual(noted, server.auth._IN_MEMORY_ONLY)
                with open(listed, "rb") as file:
                    self.assertEqual(file.read(), before)
                # Refused for the rest of the process.
                self.assertIn("one", server.auth._signed_out_sessions())

    def test_a_damaged_list_is_emptied_where_the_new_key_is_kept(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, "s")
            with patch.object(
                server.config, "get_state_directory", return_value=folder
            ):
                server.state.forget()
                self.addCleanup(server.state.forget)
                server.state.write(server.auth._SIGNED_OUT_AS, b"{ damaged")
                with patch.object(server, "use_spool_directory"):
                    with self.assertLogs("mariner", level="WARNING"):
                        self._started()
                with open(os.path.join(folder, server.auth._SIGNED_OUT_AS), "rb") as f:
                    self.assertEqual(f.read(), b"{}")

    def test_sessions_are_signed_with_the_key_that_is_kept(self) -> None:
        # The same at every start: a page left open goes on working, and
        # whoever is signed in stays so.
        with patch.object(server, "use_spool_directory"):
            self._started()
        self.assertEqual(server.flask_app.config["SECRET_KEY"], b"k" * 32)

    def test_a_slicer_s_interface_that_is_off_is_sent_no_file(self) -> None:
        for running, expected in (
            (True, ("/api/upload_file", "/uvtools/upload/")),
            (False, ("/api/upload_file",)),
        ):
            with patch.object(
                server.config, "get_uvtools_enabled", return_value=running
            ), patch.object(server, "use_spool_directory"):
                self._started()
            self.assertEqual(server.early.UPLOAD_PREFIXES, expected)

    def test_the_web_server_takes_uploads_up_to_the_limit(self) -> None:
        # Left to itself it refuses anything over a gigabyte.
        with patch.object(
            server.config, "get_max_upload_bytes", return_value=3 * 1024**3
        ), patch.object(server, "use_spool_directory"):
            serve = self._started()
        self.assertEqual(
            serve.call_args.kwargs["max_request_body_size"], 3 * 1024**3 + 1024**2
        )

    def test_a_connection_that_says_nothing_is_not_kept_for_long(self) -> None:
        # There are only so many: held open and silent, they would keep
        # everyone else out for as long.
        with patch.object(server, "use_spool_directory"):
            serve = self._started()
        timeout = serve.call_args.kwargs["channel_timeout"]
        # Not so short that a phone that hesitates in the middle of an
        # upload loses it.
        self.assertGreaterEqual(timeout, 45)
        self.assertLessEqual(timeout, 90)

    def test_entries_that_can_match_nothing_are_said_at_start(self) -> None:
        with patch.object(
            server.origin, "unusable_entries", return_value=["an entry"]
        ), patch.object(server, "use_spool_directory"), self.assertLogs(
            "mariner.server", level="WARNING"
        ) as logs:
            self._started()
        self.assertTrue(any("an entry" in r.getMessage() for r in logs.records))

    def test_the_web_server_is_the_one_that_refuses_early(self) -> None:
        from mariner.server import early

        self.assertIs(server.serve, early.serve)

    def test_settings_passed_over_are_said_at_start(self) -> None:
        with patch.object(
            server.config, "ignored_settings", return_value=["one thing"]
        ), patch.object(server, "use_spool_directory"), self.assertLogs(
            "mariner.server", level="WARNING"
        ) as logs:
            self._started()
        self.assertTrue(any("one thing" in r.getMessage() for r in logs.records))

    def test_a_server_that_falls_while_serving_is_not_said_to_lack_a_port(
        self,
    ) -> None:
        # Else its owner looks for another program on the port.
        def fall(application: Any, once_listening: Any = None, **settings: Any) -> None:
            if once_listening is not None:
                once_listening()
            raise OSError(9, "Bad file descriptor")

        with patch.object(server, "use_spool_directory"), patch.object(
            server.logging, "basicConfig"
        ), patch.object(server.logging.getLogger(), "handlers", []), patch.object(
            server, "empty_cache"
        ), patch.object(
            server, "remove_stale_scratch_files"
        ), patch.object(
            server, "CacheBootstrapper"
        ), patch.object(
            server, "start_providers"
        ), patch.object(
            server.following, "start"
        ), patch.object(
            server.state, "session_key", return_value=b"k" * 32
        ), patch.object(
            server.auth, "clear_if_asked_on_the_boot_drive"
        ), patch.object(
            server, "serve", side_effect=fall
        ), self.assertLogs(
            "mariner.server", level="ERROR"
        ) as logged:
            with self.assertRaises(SystemExit):
                server.main()
        said = " ".join(logged.output)
        expect("cannot listen" in said).to_equal(False)
        expect("stopped" in said).to_equal(True)

    def test_the_web_server_takes_a_bounded_number_of_connections(self) -> None:
        # Each can hold an upload waiting on the drive.
        with patch.object(server, "use_spool_directory"):
            serve = self._started()
        # Only who is signed in gets a body taken in.
        self.assertLessEqual(serve.call_args.kwargs["connection_limit"], 64)
        # select() counts no further than a thousand: past it, all would end.
        self.assertTrue(serve.call_args.kwargs["asyncore_use_poll"])

    def test_uploads_wait_on_the_drive_not_in_memory(self) -> None:
        # The web server keeps an upload in a temporary file until it is
        # whole, and on current systems /tmp is memory.
        import tempfile

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(setattr, tempfile, "tempdir", tempfile.tempdir)
        with patch.object(
            server.config, "get_spool_directory", return_value=directory.name
        ):
            server.use_spool_directory()
        self.assertEqual(tempfile.gettempdir(), directory.name)

    def test_a_spool_directory_that_cannot_be_used_is_said_and_passed(self) -> None:
        import tempfile

        before = tempfile.gettempdir()
        self.addCleanup(setattr, tempfile, "tempdir", tempfile.tempdir)
        with patch.object(
            server.config, "get_spool_directory", return_value="/nonexistent/spool"
        ), self.assertLogs("mariner.server", level="WARNING"):
            server.use_spool_directory()
        self.assertEqual(tempfile.gettempdir(), before)

    def test_the_spool_directory_is_set_before_the_web_server_starts(self) -> None:
        order: List[str] = []
        with patch.object(
            server, "use_spool_directory", side_effect=lambda: order.append("spool")
        ):
            serve = self._started()
            serve.assert_called_once()
        self.assertEqual(order, ["spool"])

    def test_without_a_certificate_the_page_is_served_in_the_clear(self) -> None:
        with patch.object(server, "use_spool_directory"):
            serve = self._started()
        settings = serve.call_args.kwargs
        expect(settings["host"]).to_equal("0.0.0.0")
        expect(settings["port"]).to_equal(5050)
        expect(settings.get("tls")).to_equal(None)
        expect(server.flask_app.config["HTTPS_PORT"]).to_equal(None)
        expect(server.flask_app.config["SESSION_COOKIE_SECURE"]).to_equal(False)
        expect(server.flask_app.config["SESSION_COOKIE_NAME"]).to_equal(
            "mariner_session"
        )
        expect(server.early.plain_refusal).to_equal(None)

    def test_with_a_certificate_the_page_is_served_over_https_beside_the_clear(
        self,
    ) -> None:
        self.certificate.return_value = ("/c.pem", "/k.pem")
        with patch.object(server, "use_spool_directory"), patch.object(
            server.tls, "context", return_value="the context"
        ) as context:
            serve = self._started()
        context.assert_called_once_with("/c.pem", "/k.pem")
        settings = serve.call_args.kwargs
        expect(settings["listen"]).to_equal("0.0.0.0:5050 0.0.0.0:5443")
        expect("host" in settings or "port" in settings).to_equal(False)
        expect(settings["tls"]).to_equal("the context")
        expect(settings["tls_port"]).to_equal(5443)
        expect(server.flask_app.config["HTTPS_PORT"]).to_equal(5443)
        expect(server.flask_app.config["SESSION_COOKIE_SECURE"]).to_equal(True)
        expect(server.flask_app.config["SESSION_COOKIE_NAME"]).to_equal(
            "__Host-mariner_session"
        )

    def test_under_https_the_web_server_takes_no_body_for_the_page_in_the_clear(
        self,
    ) -> None:
        self.certificate.return_value = ("/c.pem", "/k.pem")
        with patch.object(server, "use_spool_directory"), patch.object(
            server.tls, "context"
        ):
            self._started()
        plain_refusal = server.early.plain_refusal
        assert plain_refusal is not None
        refused = plain_refusal("/api/upload_file", {"Host": "saturn.local:5050"})
        assert refused is not None
        expect(refused["code"]).to_equal("https_required")
        expect("https://saturn.local:5443" in refused["description"]).to_equal(True)
        expect(plain_refusal("/uvtools/upload/x.ctb", {"Host": "saturn"})).to_equal(
            None
        )

    def test_https_is_said_to_be_served_once_the_ports_are_had(self) -> None:
        # Not before: one of them may be taken.
        self.certificate.return_value = ("/c.pem", "/k.pem")
        with patch.object(server, "use_spool_directory"), patch.object(
            server.tls, "context"
        ):
            with self.assertNoLogs("mariner.server", level="INFO"):
                serve = self._started()
        with self.assertLogs("mariner.server", level="INFO") as logged:
            serve.call_args.kwargs["once_listening"]()
        expect("served over HTTPS on port 5443" in " ".join(logged.output)).to_equal(
            True
        )

    def test_an_address_of_the_newer_kind_is_listened_on_in_brackets(self) -> None:
        self.certificate.return_value = ("/c.pem", "/k.pem")
        with patch.object(server, "use_spool_directory"), patch.object(
            server.tls, "context"
        ), patch.object(server.config, "get_http_host", return_value="::"):
            serve = self._started()
        expect(serve.call_args.kwargs["listen"]).to_equal("[::]:5050 [::]:5443")

    def test_one_port_for_both_leaves_the_page_in_the_clear_and_says_so(
        self,
    ) -> None:
        self.certificate.return_value = ("/c.pem", "/k.pem")
        with patch.object(server, "use_spool_directory"), patch.object(
            server.tls, "context"
        ), patch.object(server.config, "get_https_port", return_value=5050):
            with self.assertLogs("mariner.server", level="ERROR"):
                serve = self._started()
        expect(serve.call_args.kwargs.get("tls")).to_equal(None)
        expect(server.flask_app.config["HTTPS_PORT"]).to_equal(None)

    def test_one_port_for_both_makes_no_certificate_for_nothing(self) -> None:
        self.certificate.return_value = ("/c.pem", "/k.pem")
        with patch.object(server, "use_spool_directory"), patch.object(
            server.tls, "context"
        ), patch.object(server.config, "get_https_port", return_value=5050):
            with self.assertLogs("mariner.server", level="ERROR") as logged:
                self._started()
        self.certificate.assert_not_called()
        expect("both 5050" in " ".join(logged.output)).to_equal(True)

    def test_a_port_that_is_taken_is_said_in_one_line(self) -> None:
        # Not by a page of the web server's inner workings.
        with patch.object(server, "use_spool_directory"), patch.object(
            server.logging, "basicConfig"
        ), patch.object(server.logging.getLogger(), "handlers", []), patch.object(
            server, "empty_cache"
        ), patch.object(
            server, "remove_stale_scratch_files"
        ), patch.object(
            server, "CacheBootstrapper"
        ), patch.object(
            server, "start_providers"
        ), patch.object(
            server.following, "start"
        ), patch.object(
            server.state, "session_key", return_value=b"k" * 32
        ), patch.object(
            server.auth, "clear_if_asked_on_the_boot_drive"
        ), patch.object(
            server, "serve", side_effect=OSError(98, "Address already in use")
        ):
            with self.assertLogs("mariner.server", level="ERROR") as logged:
                with self.assertRaises(SystemExit) as stopped:
                    server.main()
        # A code of its own: the service is not started again for it.
        expect(stopped.exception.code).to_equal(server.EXIT_PORT_TAKEN)
        said = " ".join(logged.output)
        expect("5050" in said and "Address already in use" in said).to_equal(True)

    def test_a_port_that_may_not_be_bound_stops_the_service_the_same_way(
        self,
    ) -> None:
        stopped = self._stopped_by(OSError(errno.EACCES, "Permission denied"))
        expect(stopped.exception.code).to_equal(server.EXIT_PORT_TAKEN)

    def test_a_failure_that_is_not_about_a_port_taken_keeps_its_code(self) -> None:
        stopped = self._stopped_by(OSError(errno.EADDRNOTAVAIL, "Cannot assign"))
        expect(stopped.exception.code).to_equal(1)

    def _stopped_by(self, error: OSError) -> Any:
        with patch.object(server, "use_spool_directory"), patch.object(
            server.logging, "basicConfig"
        ), patch.object(server.logging.getLogger(), "handlers", []), patch.object(
            server, "empty_cache"
        ), patch.object(
            server, "remove_stale_scratch_files"
        ), patch.object(
            server, "CacheBootstrapper"
        ), patch.object(
            server, "start_providers"
        ), patch.object(
            server.following, "start"
        ), patch.object(
            server.state, "session_key", return_value=b"k" * 32
        ), patch.object(
            server.auth, "clear_if_asked_on_the_boot_drive"
        ), patch.object(
            server, "serve", side_effect=error
        ), self.assertLogs(
            "mariner.server", level="ERROR"
        ):
            with self.assertRaises(SystemExit) as stopped:
                server.main()
        return stopped

    def test_the_code_of_a_port_taken_is_the_one_for_a_temporary_failure(self) -> None:
        # Named in sysexits.h; the service's unit file says it too.
        expect(server.EXIT_PORT_TAKEN).to_equal(os.EX_TEMPFAIL)
        expect(server.EXIT_PORT_TAKEN).to_equal(75)

    def test_the_restart_asked_from_the_page_ends_by_a_signal_not_by_a_code(
        self,
    ) -> None:
        # The service is started again after a signal; a code of its own
        # would keep it down.
        from mariner.server import settings

        with patch.object(settings.threading, "Timer") as timer:
            settings._stop_soon()
        stop = timer.call_args.args[1]
        with patch.object(settings.os, "kill") as kill, self.assertLogs(
            "mariner.server.settings", level="WARNING"
        ):
            stop()
        kill.assert_called_once_with(os.getpid(), settings.signal.SIGTERM)


class PortsTakenTest(TestCase):
    """Starting with a port that another program holds."""

    def setUp(self) -> None:
        self.started: Dict[str, MagicMock] = {}
        self.logged: str = ""
        self.warned = expect_warnings(self, "mariner.server")
        for name in ("password_refusal", "plain_refusal", "UPLOAD_PREFIXES"):
            self.addCleanup(setattr, server.early, name, getattr(server.early, name))
        for name in ("", "mariner", "waitress"):
            logger = logging.getLogger(name)
            self.addCleanup(logger.setLevel, logger.level)
        self.addCleanup(setattr, tempfile, "tempdir", tempfile.tempdir)
        kept = patch.dict(server.flask_app.config)
        kept.start()
        self.addCleanup(kept.stop)
        looked_for = patch.object(server.certificate, "in_use", return_value=None)
        self.certificate = looked_for.start()
        self.addCleanup(looked_for.stop)
        # What another program does: listens, on a port the system picks.
        self.holder = socket.socket()
        self.addCleanup(self.holder.close)
        self.holder.bind(("127.0.0.1", 0))
        self.holder.listen(1)
        self.taken = self.holder.getsockname()[1]

    def _start(self, http: int, https: int = 0) -> Any:
        """Starts as the service does, with nothing that really serves."""
        names = (
            "empty_cache",
            "CacheBootstrapper",
            "start_providers",
            "serve",
            "remove_stale_scratch_files",
        )
        started = {}
        stack = []
        for name in names:
            one = patch.object(server, name)
            started[name] = one.start()
            stack.append(one)
            self.addCleanup(one.stop)
        for one in (
            patch.object(server, "use_spool_directory"),
            patch.object(server.logging, "basicConfig"),
            patch.object(server.logging.getLogger(), "handlers", []),
            patch.object(server.state, "session_key", return_value=b"k" * 32),
            patch.object(server.auth, "clear_if_asked_on_the_boot_drive"),
            patch.object(server.config, "get_http_host", return_value="127.0.0.1"),
            patch.object(server.config, "get_http_port", return_value=http),
            patch.object(server.config, "get_https_port", return_value=https),
        ):
            one.start()
            self.addCleanup(one.stop)
        self.started = started
        with self.assertLogs("mariner.server", level="ERROR") as logged:
            with self.assertRaises(SystemExit) as stopped:
                server.main()
        self.logged = " ".join(logged.output)
        return stopped.exception

    def _nothing_was_started(self) -> None:
        for name, one in self.started.items():
            if name != "remove_stale_scratch_files":
                one.assert_not_called()

    def test_a_port_in_use_ends_with_the_code_of_its_own_before_any_work(
        self,
    ) -> None:
        stopped = self._start(http=self.taken)
        expect(stopped.code).to_equal(server.EXIT_PORT_TAKEN)
        # The cache is not emptied, nor read again, for a start that goes
        # no further.
        self._nothing_was_started()
        expect(str(self.taken) in self.logged).to_equal(True)

    def test_the_port_of_https_in_use_ends_the_same_way(self) -> None:
        self.certificate.return_value = ("/c.pem", "/k.pem")
        # A port nobody listens on, kept for the time of the test so that
        # no other test is given it meanwhile: bound as the look at the
        # ports binds, which two can do at once.
        free = socket.socket()
        self.addCleanup(free.close)
        free.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        free.bind(("127.0.0.1", 0))
        http = free.getsockname()[1]
        with patch.object(server.tls, "context"):
            stopped = self._start(http=http, https=self.taken)
        expect(stopped.code).to_equal(server.EXIT_PORT_TAKEN)
        self._nothing_was_started()
        expect(str(self.taken) in self.logged).to_equal(True)

    def test_an_address_the_machine_does_not_have_is_left_to_the_web_server(
        self,
    ) -> None:
        # Not a port in use: it may be there once the network is up, and
        # the service is started again meanwhile.
        server._check_ports_are_free({"host": "192.0.2.1", "port": self.taken})

    def _an_ipv6_address(self, refused: bool) -> Any:
        """A socket of IPv6 as the look at the ports makes one.

        Made up: not every machine the tests run on has IPv6.
        """
        import errno

        made = MagicMock()
        if refused:
            made.bind.side_effect = OSError(errno.EADDRINUSE, "in use")
        found = [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::", 5050, 0, 0))]
        for one in (
            patch.object(server.socket, "getaddrinfo", return_value=found),
            patch.object(server.socket, "socket", return_value=made),
        ):
            one.start()
            self.addCleanup(one.stop)
        return made

    def test_every_address_is_looked_at_as_the_web_server_takes_it(self) -> None:
        # The web server takes an IPv6 address for IPv6 alone. Looked at
        # any other way, "::" would also stand for every IPv4 address, and
        # a port another program holds there would stop a start that the
        # web server makes without trouble.
        made = self._an_ipv6_address(refused=False)
        server._check_ports_are_free({"host": "::", "port": 5050})
        for_ipv6_alone = call.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        calls = made.mock_calls
        expect(for_ipv6_alone in calls).to_equal(True)
        bound = [one for one in calls if one[0] == "bind"][0]
        expect(calls.index(for_ipv6_alone) < calls.index(bound)).to_equal(True)

    def test_an_ipv6_address_is_written_as_it_is_set(self) -> None:
        self._an_ipv6_address(refused=True)
        with self.assertLogs("mariner.server", level="ERROR") as logged:
            with self.assertRaises(SystemExit):
                server._check_ports_are_free({"host": "::", "port": 5050})
        expect("[::]:5050" in " ".join(logged.output)).to_equal(True)

    def test_a_port_that_needs_rights_is_said_for_what_it_is(self) -> None:
        # No other program holds it: the advice is another one.
        import errno

        refused = OSError(errno.EACCES, "Permission denied")
        with self.assertLogs("mariner.server", level="ERROR") as logged:
            with self.assertRaises(SystemExit) as stopped:
                server._cannot_listen("0.0.0.0:443", refused)
        said = " ".join(logged.output)
        expect(stopped.exception.code).to_equal(server.EXIT_PORT_TAKEN)
        expect("1024" in said).to_equal(True)
        expect("Another program" in said).to_equal(False)
        in_use = OSError(errno.EADDRINUSE, "Address already in use")
        with self.assertLogs("mariner.server", level="ERROR") as logged:
            with self.assertRaises(SystemExit):
                server._cannot_listen("0.0.0.0:5000", in_use)
        expect("Another program" in " ".join(logged.output)).to_equal(True)


class QueueNoiseTest(TestCase):
    def test_the_web_server_s_line_for_each_waiting_request_is_said_now_and_then(
        self,
    ) -> None:
        # One for each request that waits its turn: under a crowd, by the
        # thousand, which pushes Meepearl's own lines out of the log.
        import logging

        quiet = server._NotAtEveryTask()

        def record(name: str, at: float) -> logging.LogRecord:
            made = logging.LogRecord(name, logging.WARNING, "", 0, "depth", None, None)
            made.created = at
            return made

        expect(quiet.filter(record("waitress.queue", 100.0))).to_equal(True)
        expect(quiet.filter(record("waitress.queue", 101.0))).to_equal(False)
        expect(quiet.filter(record("waitress.queue", 159.0))).to_equal(False)
        expect(quiet.filter(record("waitress.queue", 161.0))).to_equal(True)
        # Nor one for each request sent without the page's token, which
        # any stranger can send by the thousand.
        expect(quiet.filter(record("flask_wtf.csrf", 200.0))).to_equal(True)
        expect(quiet.filter(record("flask_wtf.csrf", 201.0))).to_equal(False)
        expect(quiet.filter(record("flask_wtf.csrf", 261.0))).to_equal(True)
        # Each of the two on its own count.
        expect(quiet.filter(record("waitress.queue", 222.0))).to_equal(True)
        # Nothing else is held back.
        expect(quiet.filter(record("waitress", 101.0))).to_equal(True)
        expect(quiet.filter(record("mariner.server", 101.0))).to_equal(True)
