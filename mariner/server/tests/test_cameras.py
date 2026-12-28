import http.client
import json
import pathlib
import random
import socket
import stat
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Union
from unittest import TestCase
from unittest.mock import patch

from freezegun import freeze_time
from freezegun.api import (
    FrozenDateTimeFactory,
    StepTickTimeFactory,
    TickingDateTimeFactory,
)
from pyexpect import expect

from mariner.server import cameras, state
from mariner.server.app import app
from mariner.server.cameras import NotValid
from mariner.server.outgoing import Problem
from mariner.server.tests.camera import PICTURE, NetworkCamera, camera_tool
from mariner.tests.logs import expect_warnings, messages

RIBBON = {"name": "Vat", "kind": "ribbon", "number": 0, "upside_down": False}


class CamerasTest(TestCase):
    def setUp(self) -> None:
        self.warned = expect_warnings(
            self, "mariner.server.cameras", "mariner.server.state"
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        for forget in (state.forget, cameras.forget):
            forget()
            self.addCleanup(forget)
        for replaced in (
            patch(
                "mariner.config.get_state_directory", return_value=str(self.root / "s")
            ),
            patch("mariner.config._get_config", return_value={}),
            patch("mariner.server.auth.let_in", return_value=True),
        ):
            self.enterContext(replaced)
        self.enterContext(patch.dict(app.config, WTF_CSRF_ENABLED=False))
        self.client = app.test_client()

    def _network(self, address: str, name: str = "Plate") -> None:
        cameras.add({"name": name, "kind": "network", "address": address})

    def _problem(self, camera: Any = None) -> str:
        with self.assertRaises(Problem) as raised:
            cameras.take(camera or cameras.cameras()[0])
        return raised.exception.code

    def _listed(self) -> List[Dict[str, Any]]:
        answer = self.client.get("/api/cameras")
        expect(answer.status_code).to_equal(200)
        listed: List[Dict[str, Any]] = answer.get_json()["cameras"]
        return listed

    # -- what is kept ---------------------------------------------------------

    def test_there_is_none_to_begin_with(self) -> None:
        expect(self._listed()).to_equal([])
        # Nobody looks at nothing: no thread is woken for it.
        expect(cameras._somebody.is_set()).to_equal(False)

    def test_what_is_added_is_kept_for_mariner_alone(self) -> None:
        self._network("http://camera.local/now.jpg?password=hidden")
        kept = state.directory() / "cameras.json"
        expect(stat.S_IMODE(kept.stat().st_mode)).to_equal(0o600)
        cameras.add(RIBBON)
        names = [camera["name"] for camera in cameras.cameras()]
        expect(names).to_equal(["Plate", "Vat"])

    def test_an_address_is_kept_as_it_is_asked(self) -> None:
        for given, kept in (
            ("camera.local/a.jpg", "http://camera.local/a.jpg"),
            (" http://CAMERA:81 ", "http://camera:81/"),
            ("https://10.0.0.7/a?b=c&d=%20", "https://10.0.0.7/a?b=c&d=%20"),
            ("http://[FE80::1]/a", "http://[fe80::1]/a"),
        ):
            expect(cameras._address(given)).to_equal(kept)

    def test_what_is_no_address_is_refused(self) -> None:
        for given in (
            "",
            "ftp://camera/a.jpg",
            "file:///etc/passwd",
            "http://",
            "http://a b/",
            "http://camera/é.jpg",
            "http://camera/a\r\nHost: b",
            "http://camera/a#b",
            "http://camera:port/",
            "http://-camera/",
            "http://user:pass@camera/a.jpg",
            "http://camera/" + "a" * 1000,
        ):
            with self.assertRaises(NotValid, msg=given):
                cameras._address(given)

    def test_what_is_no_camera_is_refused(self) -> None:
        network = {"name": "a", "kind": "network", "address": "camera.local"}
        for given in (
            None,
            [],
            {**network, "name": " "},
            {**network, "name": 3},
            {**network, "name": "a" * 41},
            {**network, "name": "a\nb"},
            {**network, "kind": "usb"},
            {**network, "address": None},
            {**RIBBON, "number": 4},
            {**RIBBON, "number": -1},
            {**RIBBON, "number": True},
            {**RIBBON, "number": "0; reboot"},
            {**RIBBON, "upside_down": 1},
        ):
            with self.assertRaises(NotValid, msg=str(given)):
                cameras.add(given)
        expect(cameras.cameras()).to_equal([])

    def test_there_are_so_many_at_most(self) -> None:
        for _ in range(cameras.MOST_CAMERAS):
            cameras.add(RIBBON)
        with self.assertRaises(NotValid):
            cameras.add(RIBBON)
        ids = {camera["id"] for camera in cameras.cameras()}
        expect(len(ids)).to_equal(cameras.MOST_CAMERAS)

    def test_what_is_damaged_is_no_camera_and_said_once(self) -> None:
        bad_number = json.dumps([{**RIBBON, "id": "a", "number": "x"}]).encode()
        for kept in (b"{", b"7", b"[7]", b'[{"name": "a"}]', bad_number):
            with state.keeping():
                state.write("cameras.json", kept)
            expect(cameras.cameras()).to_equal([])
        said = [line for line in messages(self.warned) if "cannot be read" in line]
        expect(len(said)).to_equal(1)

    def test_nothing_is_read_from_a_makeshift_folder(self) -> None:
        cameras.add(RIBBON)
        with patch("mariner.server.state.is_makeshift", return_value=True):
            expect(cameras.cameras()).to_equal([])

    # -- over the network -----------------------------------------------------

    def test_a_picture_is_taken_over_the_network(self) -> None:
        there = NetworkCamera(self)
        self._network(there.address + "?size=2&token=x")
        expect(cameras.take(cameras.cameras()[0])).to_equal(PICTURE)
        expect(there.asked).to_equal(["/now.jpg?size=2&token=x"])

    def test_a_redirection_is_not_followed(self) -> None:
        there, elsewhere = NetworkCamera(self), NetworkCamera(self)
        there.status, there.headers = 302, {"Location": elsewhere.address}
        self._network(there.address)
        expect(self._problem()).to_equal("failed")
        expect(elsewhere.asked).to_equal([])

    def test_what_goes_wrong_is_told_apart(self) -> None:
        there = NetworkCamera(self)
        self._network(there.address)
        for status, problem in ((401, "refused"), (403, "refused"), (404, "failed")):
            there.status = status
            expect(self._problem()).to_equal(problem)
        there.status = 200
        there.picture = b"<html>"
        expect(self._problem()).to_equal("not_a_picture")
        there.picture, there.length = PICTURE, len(PICTURE) + 1
        expect(self._problem()).to_equal("no_answer")
        there.picture = b""
        expect(self._problem()).to_equal("no_answer")

    def test_a_picture_too_large_is_not_held(self) -> None:
        there = NetworkCamera(self)
        self._network(there.address)
        with patch("mariner.server.cameras._LARGEST_PICTURE", len(PICTURE)):
            expect(cameras.take(cameras.cameras()[0])).to_equal(PICTURE)
        with patch("mariner.server.cameras._LARGEST_PICTURE", len(PICTURE) - 1):
            expect(self._problem()).to_equal("too_large")

    def test_nobody_there_is_said(self) -> None:
        with socket.socket() as taken:
            taken.bind(("127.0.0.1", 0))
            self._network(f"http://127.0.0.1:{taken.getsockname()[1]}/")
            expect(self._problem()).to_equal("unreachable")

    def test_nothing_is_asked_in_the_clear_over_the_internet(self) -> None:
        there = NetworkCamera(self)
        self._network(there.address)
        with patch("mariner.server.outgoing.is_near", return_value=False):
            expect(self._problem()).to_equal("not_secured")
        expect(there.asked).to_equal([])

    def test_one_that_drips_is_hung_up_on(self) -> None:
        there: NetworkCamera = NetworkCamera(self)
        over: threading.Event = threading.Event()
        self.addCleanup(over.set)

        def drip() -> None:
            # Each step is quick; the whole of it would never end.
            while not over.wait(0.05):
                there.write(b".")

        there.length = 100000
        there.meanwhile = drip
        self._network(there.address)
        with patch("mariner.server.cameras._PICTURE_SECS", 0.2):
            began = time.monotonic()
            expect(self._problem()).to_equal("no_answer")
        expect(time.monotonic() - began < 3).to_equal(True)

    def test_a_video_is_told_as_no_picture_at_once(self) -> None:
        there = NetworkCamera(self)
        over = threading.Event()
        self.addCleanup(over.set)
        there.picture, there.length = b"--frame\r\n" + PICTURE, -1
        there.meanwhile = lambda: over.wait(20)
        self._network(there.address)
        began = time.monotonic()
        expect(self._problem()).to_equal("not_a_picture")
        expect(time.monotonic() - began < 3).to_equal(True)

    def test_a_picture_cut_by_the_time_is_none(self) -> None:
        # Of a length it does not say, it would look like a whole one.
        there = NetworkCamera(self)
        over = threading.Event()
        self.addCleanup(over.set)
        there.length = -1
        there.meanwhile = lambda: over.wait(20)
        self._network(there.address)
        with patch("mariner.server.cameras._PICTURE_SECS", 0.2):
            expect(self._problem()).to_equal("no_answer")

    def test_time_that_ran_out_before_the_connection_counts(self) -> None:
        there = NetworkCamera(self)
        self._network(there.address)
        connect: Callable[[http.client.HTTPConnection], None] = cameras.connect

        def slowly(connection: Any) -> None:
            time.sleep(0.1)
            connect(connection)

        with patch("mariner.server.cameras._PICTURE_SECS", 0.01), patch(
            "mariner.server.cameras.connect", slowly
        ):
            expect(self._problem()).to_equal("no_answer")
        expect(there.asked).to_equal([])

    # -- on the ribbon --------------------------------------------------------

    def _tool(self, does: str) -> None:
        tool = camera_tool(self.root, does)
        self.enterContext(patch("mariner.server.cameras._STILL", tool))

    def test_a_picture_is_taken_by_the_camera_tool(self) -> None:
        # What it is given to write on, as octal for any shell.
        octal = "".join(f"\\{byte:03o}" for byte in PICTURE)
        self._tool(f"printf '{octal}'; nice >> \"{self.root}/asked\"")
        cameras.add({**RIBBON, "number": 1, "upside_down": True})
        cameras.add(RIBBON)
        for camera in cameras.cameras():
            expect(cameras.take(camera)).to_equal(PICTURE)
        first, gives_way, second, _ = (self.root / "asked").read_text().splitlines()
        expect("--camera 1 " in first and "--rotation 180 " in first).to_equal(True)
        expect("--camera 0 " in second and "--rotation 0 " in second).to_equal(True)
        expect(int(gives_way) >= 15).to_equal(True)

    def test_what_the_camera_tool_says_is_told_apart(self) -> None:
        cameras.add(RIBBON)
        for does, problem in (
            ("echo 'ERROR: *** no cameras available ***' >&2; exit 255", "no_camera"),
            ("echo 'selected camera is not available' >&2; exit 255", "no_camera"),
            ("echo 'out of memory' >&2; exit 255", "failed"),
            ("exit 0", "not_a_picture"),
        ):
            with patch("mariner.server.cameras._STILL", camera_tool(self.root, does)):
                expect(self._problem()).to_equal(problem)
        with patch("mariner.server.cameras._STILL", str(self.root / "none")):
            expect(self._problem()).to_equal("no_tool")
        with patch("subprocess.run", side_effect=OSError(12, "memory")):
            expect(self._problem()).to_equal("failed")

    def test_a_camera_tool_that_hangs_is_ended(self) -> None:
        cameras.add(RIBBON)
        self._tool("exec sleep 20")
        with patch("mariner.server.cameras._PICTURE_SECS", 0.2):
            began = time.monotonic()
            expect(self._problem()).to_equal("no_answer")
        expect(time.monotonic() - began < 5).to_equal(True)

    # -- while somebody looks -------------------------------------------------

    def test_pictures_are_taken_while_somebody_looks_and_then_forgotten(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            there = NetworkCamera(self)
            self._network(there.address)
            cameras.look()
            expect(there.asked).to_equal([])

            [one] = self._listed()
            expect((one["taken_at"], one["problem"])).to_equal((None, None))
            url = f"/api/cameras/{one['id']}/picture"
            answer = self.client.get(url)
            expect((answer.status_code, answer.get_json()["code"])).to_equal(
                (404, "no_picture")
            )
            expect(cameras._somebody.is_set()).to_equal(True)

            cameras.look()
            cameras.look()
            expect(len(there.asked)).to_equal(1)
            [one] = self._listed()
            expect(one["taken_at"]).to_equal(int(time.time()))
            answer = self.client.get(url)
            expect((answer.data, answer.mimetype)).to_equal((PICTURE, "image/jpeg"))
            expect(answer.headers["Cache-Control"]).to_equal("no-store")
            expect(answer.headers["X-Content-Type-Options"]).to_equal("nosniff")

            clock.tick(cameras.EVERY_SECS)
            cameras.look()
            expect(len(there.asked)).to_equal(2)

            clock.tick(cameras.LOOKED_WITHIN_SECS + 1)
            cameras.look()
            expect(len(there.asked)).to_equal(2)
            expect(self.client.get(url).status_code).to_equal(404)

    def test_the_pictures_are_not_taken_in_step_with_the_layers(self) -> None:
        # In step, a plate that moves would be at the same place in each. It is
        # seen on its way as often as it is: that is for how long it moves.
        moves = 8.0
        taken: List[float] = []
        clock: Union[FrozenDateTimeFactory, StepTickTimeFactory, TickingDateTimeFactory]
        with freeze_time("2026-01-01 12:00:00") as clock:
            began: float = time.time()

            def slow(camera: cameras.Camera) -> bytes:
                taken.append(time.time() - began)
                clock.tick(2.5)
                return PICTURE

            self._network("http://192.0.2.7/picture.jpg")
            random.seed(7)
            with patch.object(cameras, "take", slow):
                while len(taken) < 600:
                    cameras._looked_at = time.monotonic()
                    cameras.look()
                    clock.tick(1)
        between = [after - one for one, after in zip(taken, taken[1:])]
        expect(max(between) <= cameras.EVERY_SECS + 2.5 + 1).to_equal(True)
        for layer in range(10, 61):
            for start in range(layer):
                seen = sum((at + start) % layer < moves for at in taken)
                expect(seen > len(taken) * moves / layer / 2).to_equal(True)

    def test_a_camera_that_fails_holds_up_no_other_and_is_said_once(self) -> None:
        with freeze_time("2026-01-01 12:00:00") as clock:
            bad, good = NetworkCamera(self), NetworkCamera(self)
            bad.status = 401
            self._network(bad.address + "?password=hidden", "Bad")
            self._network(good.address, "Good")
            self._listed()
            for _ in range(3):
                cameras.look()
                clock.tick(cameras.EVERY_SECS)
                self._listed()
            first, second = self._listed()
            expect((first["taken_at"], first["problem"])).to_equal((None, "refused"))
            expect(second["problem"]).to_equal(None)
            expect(second["taken_at"] is None).to_equal(False)
        said = [line for line in messages(self.warned) if "no picture" in line]
        expect(said).to_equal(["The camera 'Bad' gives no picture: refused"])

    def test_the_picture_of_a_camera_removed_goes_with_it(self) -> None:
        there = NetworkCamera(self)
        self._network(there.address)
        [one] = self._listed()
        cameras.look()
        cameras.remove(one["id"])
        cameras.look()
        answer = self.client.get(f"/api/cameras/{one['id']}/picture")
        expect(answer.status_code).to_equal(404)

    def test_an_answer_never_waits_for_a_camera(self) -> None:
        cameras.add(RIBBON)
        with patch("mariner.server.cameras.take") as taken:
            [one] = self._listed()
            self.client.get(f"/api/cameras/{one['id']}/picture")
        expect(taken.called).to_equal(False)

    def test_the_thread_goes_on_whatever_happens(self) -> None:
        class Enough(BaseException):
            pass

        looks: List[int] = []

        def look() -> None:
            looks.append(1)
            if len(looks) == 3:
                raise Enough()
            raise ValueError("http://camera/?password=hidden")

        cameras.add(RIBBON)
        self._listed()
        with patch("mariner.server.cameras.look", look):
            with self.assertRaises(Enough):
                cameras._look_for_ever()
        said = messages(self.warned)
        expect(said).to_equal(["No picture was taken: ValueError"] * 2)

    def test_it_runs_in_a_thread_of_its_own(self) -> None:
        with patch("threading.Thread") as thread:
            cameras.start()
        expect(thread.call_args.kwargs["target"]).to_equal(cameras._look_for_ever)
        expect(thread.call_args.kwargs["daemon"]).to_equal(True)

    # -- setting up -----------------------------------------------------------

    def test_cameras_are_set_up_and_removed_from_the_page(self) -> None:
        url = "/api/cameras/settings"
        expect(self.client.get(url).get_json()).to_equal({"cameras": [], "most": 4})
        secret = "http://camera.local/a.jpg?user=me&password=hidden"
        given = {"name": "Plate", "kind": "network", "address": secret}
        answer = self.client.post(url, json=given)
        [one] = answer.get_json()["cameras"]
        camera_id = one.pop("id")
        shown = {
            "name": "Plate",
            "kind": "network",
            "address": "http://camera.local/a.jpg",
            "address_cut": True,
        }
        expect(one).to_equal(shown)
        [added] = self.client.post(url, json=RIBBON).get_json()["cameras"][1:]
        expect({**RIBBON, "id": added["id"]}).to_equal(added)
        for told in (*messages(self.warned), self.client.get(url).get_data(True)):
            expect("hidden" in told).to_equal(False)

        self.client.post(url + "/remove", json={"id": camera_id})
        left = [camera["name"] for camera in cameras.cameras()]
        expect(left).to_equal(["Vat"])
        # Gone already, or nothing said: nothing more goes.
        for body in ({"id": camera_id}, {"id": [1]}, [], None):
            answer = self.client.post(url + "/remove", json=body)
            expect(answer.status_code).to_equal(200)
        expect(len(cameras.cameras())).to_equal(1)
        said = [line for line in messages(self.warned) if "removed" in line]
        expect(len(said)).to_equal(1)

    def test_an_address_with_nothing_hidden_says_so(self) -> None:
        self._network("http://camera.local/a.jpg")
        [one] = self.client.get("/api/cameras/settings").get_json()["cameras"]
        expect(one["address_cut"]).to_equal(False)

    def test_what_cannot_be_kept_is_said(self) -> None:
        url = "/api/cameras/settings"
        answer = self.client.post(url, json={"name": "a"})
        expect((answer.status_code, answer.get_json()["code"])).to_equal(
            (400, "camera_not_valid")
        )
        with patch("mariner.server.state.write", side_effect=OSError(28, "full")):
            expect(self.client.post(url, json=RIBBON).status_code).to_equal(500)
        with patch("mariner.server.state.read", side_effect=OSError(5, "card")):
            expect(self.client.get("/api/cameras").status_code).to_equal(503)

    def test_they_are_set_up_from_the_local_network_alone(self) -> None:
        away = {"REMOTE_ADDR": "203.0.113.7"}
        for path in ("/api/cameras/settings", "/api/cameras/settings/remove"):
            answer = self.client.post(path, json={}, environ_overrides=away)
            expect((answer.status_code, answer.get_json()["code"])).to_equal(
                (403, "local_network_only")
            )
