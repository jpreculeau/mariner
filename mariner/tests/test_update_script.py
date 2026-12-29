"""Tests of `dist/scripts/update`, the program that updates Meepearl as root.

It is never run as it is: it is loaded as a module, with folders of the test in
place of those of the system, and nothing it would run is run but `openssl`,
with a key made for the test. The packages, dpkg, apt and systemd are those of
`_System`, which can lose its power at any command.
"""

import hashlib
import http.server
import importlib.machinery
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect
from mariner.tests.folders import remove_tree

SCRIPT: pathlib.Path = (
    pathlib.Path(__file__).parent.parent.parent / "dist" / "scripts" / "update"
)
HERE = ("trixie", "arm64")
LATEST = "latest/download"


def _load() -> Any:
    loader = importlib.machinery.SourceFileLoader("mariner3d_update", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    with patch("sys.dont_write_bytecode", True):
        loader.exec_module(module)
    return module


class PowerCut(BaseException):
    """The power goes off: nothing of the program runs from there on."""


def _openssl(*arguments: str) -> None:
    subprocess.run(["openssl", *arguments], check=True, capture_output=True)


class _System:
    """A computer with Meepearl installed, and the releases it can see."""

    def __init__(self, base: pathlib.Path, update: Any) -> None:
        self.update = update
        self.real_run: Callable[..., Tuple[int, str]] = update.run
        self.base = base
        self.version = "2.0.0-1+trixie"
        # What dpkg says of it: "ii " is whole.
        self.status = "ii "
        self.releases: Dict[str, bytes] = {}
        self.ran: List[str] = []
        self.off_at: Optional[int] = None
        self.at_rest = True
        # Versions that do not start, and those that dpkg fails to install.
        self.broken: List[str] = []
        self.refused: List[str] = []
        self.also_touched = ""
        self.restarts = 0
        self.crashes = False

    def publish(self, version: str, latest: bool = True, key: str = "key") -> None:
        name = f"mariner3d_{version}-1+trixie_arm64.deb"
        content = f"{version}-1+trixie".encode() * 100
        lines = ["mariner3d-update 1", f"version {version}"]
        for codename in ("bookworm", "trixie"):
            lines.append(
                f"package {codename} arm64 {len(content)}"
                f" {hashlib.sha256(content).hexdigest()}"
            )
        self.publish_list(version, "\n".join(lines) + "\n", latest, key)
        self.releases[f"download/v{version}/{name}"] = content

    def publish_list(
        self, version: str, text: str, latest: bool = True, key: str = "key"
    ) -> None:
        signed, signature = self.base / "signed", self.base / "signature"
        signed.write_text(text)
        private = str(self.base / f"{key}.private")
        _openssl(
            *("pkeyutl", "-sign", "-rawin", "-inkey", private),
            *("-in", str(signed), "-out", str(signature)),
        )
        for where in [f"download/v{version}"] + ([LATEST] if latest else []):
            self.releases[f"{where}/mariner3d-update.txt"] = text.encode()
            self.releases[f"{where}/mariner3d-update.txt.sig"] = signature.read_bytes()

    def fetch(self, address: str, to: pathlib.Path, most: int) -> None:
        self._maybe_off(f"fetch {address}")
        content = self.releases.get(address.partition("/releases/")[2])
        if content is None:
            raise self.update.Refused("none")
        if len(content) > most:
            raise self.update.Refused("unreachable")
        to.write_bytes(content)

    def _maybe_off(self, what: str) -> None:
        self.ran.append(what)
        off_at = self.off_at
        if off_at is not None and len(self.ran) > off_at:
            raise PowerCut()

    def run(self, command: List[str], secs: float = 60) -> Tuple[int, str]:
        said = " ".join(command)
        if command[0] == "openssl":
            return self.real_run(command, secs)
        self._maybe_off(said)
        if said == "dpkg --print-architecture":
            return 0, "arm64\n"
        if said.startswith("dpkg --compare-versions"):
            numbers = [
                tuple(map(int, one.partition("-")[0].partition("~")[0].split(".")))
                for one in (command[2], command[4])
            ]
            return (0 if numbers[0] > numbers[1] else 1), ""
        if command[0] == "dpkg-query":
            status = "Status" in command[3]
            return 0, (self.status if status else "") + self.version
        if command[0] == "dpkg-deb":
            version = pathlib.Path(command[-1]).read_bytes().decode()
            return 0, f"mariner3d {version[:len(version) // 100]} arm64"
        if command[0] == "apt-get":
            return 0, f"Inst mariner3d\n{self.also_touched}Conf mariner3d\n"
        if command[0] == "dpkg":
            version = pathlib.Path(command[-1]).name.split("_")[1]
            if version in self.refused:
                self.status = "iF "
                return 1, ""
            # Half way, neither one nor the other is there.
            self.status = "iHR"
            self._maybe_off("(unpacking)")
            self.version, self.status = version, "ii "
            return 0, ""
        if said == "systemctl restart mariner3d.service":
            if self.status == "ii " and self.version not in self.broken:
                self.answer("up")
            return 0, ""
        if said.startswith("systemctl show"):
            self.restarts += self.crashes
            return 0, str(self.restarts)
        if said.startswith("systemctl"):
            return 0, ""
        raise AssertionError(said)

    def answer(self, word: str) -> None:
        asked = json.loads((self.update.STORE / "state").read_text())["asked"]
        self.update.ANSWER.write_text(f"{word} {asked}")

    def wait_for(self, holds: Any, secs: float) -> bool:
        state = json.loads((self.update.STORE / "state").read_text())
        if state["phase"] == "asking" and self.at_rest:
            self.answer("rest")
        return bool(holds())


class UpdateScriptTest(TestCase):
    keys: pathlib.Path

    @classmethod
    def setUpClass(cls) -> None:
        cls.keys = pathlib.Path(tempfile.mkdtemp(prefix="mariner-update-keys-"))
        cls.addClassCleanup(remove_tree, cls.keys)
        for name in ("key", "spare", "other"):
            private = str(cls.keys / f"{name}.private")
            _openssl("genpkey", "-algorithm", "ed25519", "-out", private)
            public = str(cls.keys / f"{name}.pem")
            _openssl("pkey", "-in", private, "-pubout", "-out", public)
        # What a hardware key makes, such as a YubiKey.
        private = str(cls.keys / "hardware.private")
        _openssl(
            *("genpkey", "-algorithm", "EC", "-out", private),
            *("-pkeyopt", "ec_paramgen_curve:P-256"),
        )
        public = str(cls.keys / "hardware.pem")
        _openssl("pkey", "-in", private, "-pubout", "-out", public)

    def setUp(self) -> None:
        self.update = _load()
        base = pathlib.Path(tempfile.mkdtemp(prefix="mariner-update-test-"))
        self.addCleanup(remove_tree, base)
        for name in ("keys", "store", "tmp"):
            (base / name).mkdir()
        for path in self.keys.iterdir():
            shutil.copy(path, base)
        for name in ("key.pem", "spare.pem"):
            shutil.copy(self.keys / name, base / "keys")
        self.system = system = _System(base, self.update)
        self.real_fetch = self.update.fetch
        for name, value in {
            "KEYS": base / "keys",
            "STORE": base / "store",
            "ANSWER": base / "answer",
            "FRONTEND_LOCK": base / "lock-frontend",
            "run": system.run,
            "fetch": system.fetch,
            "wait_for": system.wait_for,
            "_codename": lambda: "trixie",
        }.items():
            setattr(self.update, name, value)
        for patched in (
            patch.object(self.update.time, "sleep"),
            patch.object(self.update.os, "sync"),
            patch.object(self.update.tempfile, "tempdir", str(base / "tmp")),
            patch("builtins.print"),
        ):
            patched.start()
            self.addCleanup(patched.stop)
        system.publish("2.0.0", latest=False)
        system.publish("2.1.0")

    def _state(self) -> Tuple[str, str]:
        state = json.loads((self.update.STORE / "state").read_text())
        return state["phase"], state["version"]

    def _is_untouched(self, phase: str) -> None:
        expect(self._state()[0]).to_equal(phase)
        expect((self.system.version, self.system.status)).to_equal(
            ("2.0.0-1+trixie", "ii ")
        )
        expect(any("--install" in line for line in self.system.ran)).to_equal(False)
        expect((self.update.STORE / "under-way").exists()).to_equal(False)

    def test_a_newer_version_is_put_in_place(self) -> None:
        expect(self.update.main(["install"])).to_equal(0)
        expect(self._state()).to_equal(("done", "2.1.0"))
        expect(self.system.version).to_equal("2.1.0-1+trixie")
        # Kept, to come back to it from the next one: not fetched again.
        self.system.publish("2.2.0")
        self.system.ran.clear()
        expect(self.update.main(["install"])).to_equal(0)
        expect(self.system.version).to_equal("2.2.0-1+trixie")
        expect(
            [line for line in self.system.ran if "fetch" in line and "2.1.0" in line]
        ).to_equal([])
        expect(sorted(p.name for p in self.update.STORE.iterdir())).to_equal(
            ["current", "lock", "state"]
        )

    def _cut_at(self, what: str, times: int = 1) -> None:
        """The power goes off the *times*-th time the file of the update that
        *what* names is about to be written or taken away."""
        real: Callable[[pathlib.Path], None] = self.update.settle
        left: List[int] = [times]

        def settle(path: pathlib.Path) -> None:
            real(path)
            state = json.loads((self.update.STORE / "state").read_text())
            left[0] -= state["phase"] == what
            if left[0] == 0:
                raise PowerCut()

        with patch.object(self.update, "settle", settle):
            with self.assertRaises(PowerCut):
                self.update.main(["install"])

    def test_cut_once_it_was_over_it_says_how_it_ended(self) -> None:
        # Said, and the mark still there.
        self._cut_at("done")
        expect((self.update.STORE / "under-way").exists()).to_equal(True)
        self.system.ran.clear()
        expect(self.update.main(["resume"])).to_equal(0)
        expect(self._state()).to_equal(("done", "2.1.0"))
        expect(any("--install" in line for line in self.system.ran)).to_equal(False)
        expect((self.update.STORE / "under-way").exists()).to_equal(False)

        self.setUp()
        self.system.broken = ["2.1.0-1+trixie"]
        self._cut_at("undone")
        self.update.main(["resume"])
        expect(self._state()).to_equal(("undone", "2.0.0"))
        expect((self.update.STORE / "under-way").exists()).to_equal(False)

    def test_nothing_else_installs_meanwhile(self) -> None:
        lock: pathlib.Path = self.update.FRONTEND_LOCK
        lock.touch()
        # Another process: a lock of this one would not keep it off.
        holds = "import fcntl,sys;f=open(sys.argv[1],'w');fcntl.lockf(f,fcntl.LOCK_EX);"
        holds += "print(1,flush=True);sys.stdin.read()"
        with subprocess.Popen(
            [sys.executable, "-c", holds, str(lock)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as other:
            assert other.stdout is not None and other.stdin is not None
            other.stdout.readline()
            self.update.main(["install"])
            assert other.stdin is not None
            other.stdin.close()
        self._is_untouched("failed")
        tries: str = (
            "import fcntl,sys;fcntl.lockf(open(sys.argv[1],'w'),"
            "fcntl.LOCK_EX|fcntl.LOCK_NB)"
        )
        kept_off: List[bool] = []
        real: Callable[..., Tuple[int, str]] = self.system.run

        def run(command: List[str], secs: float = 60) -> Tuple[int, str]:
            if "--install" in command:
                tried = subprocess.run(
                    [sys.executable, "-c", tries, str(lock)], capture_output=True
                )
                kept_off.append(tried.returncode != 0)
            return real(command, secs)

        self.update.run = run
        self.update.main(["install"])
        expect((self._state()[0], kept_off)).to_equal(("done", [True]))
        # And dpkg, started by the one that holds it, is told so.
        code, said = self.system.real_run(["env"])
        expect("DPKG_FRONTEND_LOCKED=1" in said.splitlines()).to_equal(True)

    def test_what_dpkg_refused_to_begin_with_is_left_as_it_was(self) -> None:
        real: Callable[..., Tuple[int, str]] = self.system.run

        def run(command: List[str], secs: float = 60) -> Tuple[int, str]:
            if "--install" in command:
                self.system.ran.append("refused")
                return 2, ""
            return real(command, secs)

        self.update.run = run
        self.update.main(["install"])
        expect(self._state()).to_equal(("undone", "2.0.0"))
        expect(self.system.ran.count("refused")).to_equal(1)

    def test_left_half_way_it_is_tried_again(self) -> None:
        self.system.refused = ["2.1.0-1+trixie", "2.0.0-1+trixie"]
        self.update.main(["install"])
        expect(self._state()[0]).to_equal("broken")
        self.system.refused = []
        expect(self.update.main(["resume"])).to_equal(0)
        expect(self._state()).to_equal(("done", "2.1.0"))

    def test_kept_back_from_going_on_it_leaves_its_mark(self) -> None:
        self.system.off_at = 10**6
        with patch.object(self.update, "finish", side_effect=PowerCut()):
            with self.assertRaises(PowerCut):
                self.update.main(["install"])
        with patch.object(self.update, "_is_had", return_value=False):
            expect(self.update.main(["resume"])).to_equal(1)
        expect(self._state()).to_equal(("installing", "2.1.0"))
        expect((self.system.version, self.system.status)).to_equal(
            ("2.0.0-1+trixie", "ii ")
        )
        expect(self.update.main(["resume"])).to_equal(0)
        expect(self._state()).to_equal(("done", "2.1.0"))

    def test_the_mark_goes_once_a_version_is_whole(self) -> None:
        # Whole, and neither starts: installing them again would not help.
        self.system.broken = ["2.1.0-1+trixie", "2.0.0-1+trixie"]
        self.update.main(["install"])
        expect(self._state()[0]).to_equal("broken")
        expect((self.update.STORE / "under-way").exists()).to_equal(False)

    def test_what_is_kept_is_the_version_in_place_and_signed(self) -> None:
        self.update.main(["install"])
        expect(self.system.version).to_equal("2.1.0-1+trixie")
        # Put in place by hand since: the one kept is no way back to it.
        self.system.publish("2.1.1", latest=False)
        self.system.publish("2.2.0")
        self.system.version = "2.1.1-1+trixie"
        self.system.broken = ["2.2.0-1+trixie"]
        self.update.main(["install"])
        expect(self._state()).to_equal(("undone", "2.1.1"))
        folder = self.update.STORE / "current"
        expect(self.update.kept(folder) is None).to_equal(False)
        (folder / "list.sig").write_bytes(bytes(64))
        expect(self.update.kept(folder)).to_equal(None)

    def test_mariner_can_read_what_is_told(self) -> None:
        self.update.main(["install"])
        mode = (self.update.STORE / "state").stat().st_mode
        expect(oct(mode & 0o777)).to_equal("0o644")

    def test_the_way_back_is_checked_again_before_it_is_taken(self) -> None:
        self.system.broken = ["2.1.0-1+trixie"]
        real_write: Callable[[pathlib.Path, Dict[str, str]], None] = self.update.write

        def write(path: pathlib.Path, content: Dict[str, str]) -> None:
            real_write(path, content)
            if path.name == "under-way":
                (deb,) = (self.update.STORE / "current").glob("*.deb")
                deb.write_bytes(b"x" + deb.read_bytes()[1:])

        with patch.object(self.update, "write", write):
            self.update.main(["install"])
        expect(self._state()[0]).to_equal("broken")
        expect(sum("--install" in line for line in self.system.ran)).to_equal(1)

    def test_up_is_up_and_in_place(self) -> None:
        self.system.publish("2.1.0")
        real: Callable[..., Tuple[int, str]] = self.system.run

        def run(command: List[str], secs: float = 60) -> Tuple[int, str]:
            done = real(command, secs)
            if command[:2] == ["systemctl", "is-active"]:
                self.system.status = "iU "
            return done

        self.update.run = run
        package = self.update.parse_list(
            self.system.releases[f"{LATEST}/mariner3d-update.txt"].decode()
        )[1]
        self.system.version = package.deb_version
        expect(self.update.is_up(package)).to_equal(False)

    def test_the_lock_is_for_root_alone(self) -> None:
        with self.update.alone():
            mode = (self.update.STORE / "lock").stat().st_mode
            expect(oct(mode & 0o777)).to_equal("0o600")

    def test_the_configuration_asks_nothing(self) -> None:
        self.update.main(["install"])
        (line,) = [line for line in self.system.ran if "--install" in line]
        expect("--force-confdef --force-confold" in line).to_equal(True)

    def test_a_version_that_does_not_start_is_undone(self) -> None:
        for how in ("broken", "refused"):
            setattr(self.system, how, ["2.1.0-1+trixie"])
            expect(self.update.main(["install"])).to_equal(0)
            expect(self._state()).to_equal(("undone", "2.0.0"))
            expect((self.system.version, self.system.status)).to_equal(
                ("2.0.0-1+trixie", "ii ")
            )
            setattr(self.system, how, [])
        self.system.crashes = True
        self.update.main(["install"])
        expect(self._state()[0]).to_equal("broken")

    def test_the_power_may_go_off_at_any_moment(self) -> None:
        moments = 0
        while True:
            self.setUp()
            self.system.off_at = moments
            try:
                self.update.main(["install"])
                break
            except PowerCut:
                pass
            self.system.off_at = None
            if (self.update.STORE / "under-way").exists():
                expect(self.update.main(["resume"])).to_equal(0)
                expect(self._state()).to_equal(("done", "2.1.0"))
            expect(self.system.status).to_equal("ii ")
            # And the next time, it goes through.
            self.update.main(["install"])
            expect(self.system.version).to_equal("2.1.0-1+trixie")
            moments += 1
        expect(moments > 20).to_equal(True)

    def test_the_new_one_unreadable_after_a_power_cut_the_old_one_is_back(self) -> None:
        self.system.off_at = 10**6
        real: Callable[..., Tuple[int, str]] = self.system.run

        def cut(command: List[str], secs: float = 60) -> Tuple[int, str]:
            if "--install" in command:
                self.system.status = "iHR"
                raise PowerCut()
            return real(command, secs)

        self.update.run = cut
        with self.assertRaises(PowerCut):
            self.update.main(["install"])
        self.update.run = real
        (deb,) = (self.update.STORE / "next").glob("*.deb")
        deb.write_bytes(deb.read_bytes()[:-1] + b"x")
        self.update.main(["resume"])
        expect(self._state()).to_equal(("undone", "2.0.0"))
        expect(self.system.status).to_equal("ii ")

    def test_only_what_a_key_of_the_package_signed(self) -> None:
        self.system.publish("2.1.0", key="other")
        expect(self.update.main(["install"])).to_equal(1)
        self._is_untouched("untrusted")
        self.system.publish("2.1.0", key="spare")
        expect(self.update.main(["check"])).to_equal(0)
        listed = f"{LATEST}/mariner3d-update.txt"
        right = self.system.releases[listed + ".sig"]
        for wrong in (b"", right[:-1], bytes(64), right[:-1] + bytes([right[-1] ^ 1])):
            self.system.releases[listed + ".sig"] = wrong
            self.update.main(["install"])
            self._is_untouched("untrusted")
        self.system.releases[listed + ".sig"] = right
        self.system.releases[listed] = self.system.releases[listed].replace(
            b"2.1.0", b"2.9.0"
        )
        self.update.main(["install"])
        self._is_untouched("untrusted")

    def test_a_hardware_key_can_have_signed(self) -> None:
        self.system.publish("2.1.0", key="hardware")
        expect(self.update.main(["install"])).to_equal(1)
        self._is_untouched("untrusted")
        shutil.copy(self.keys / "hardware.pem", self.update.KEYS)
        # Its signatures are not all of one length: from 70 to 72 bytes, mostly.
        for _ in range(12):
            self.system.publish("2.1.0", key="hardware")
            expect(self.update.main(["check"])).to_equal(0)
        listed = f"{LATEST}/mariner3d-update.txt"
        right = self.system.releases[listed + ".sig"]
        for wrong in (right[:-1], right[:-1] + bytes([right[-1] ^ 1]), right + right):
            self.system.releases[listed + ".sig"] = wrong
            expect(self.update.main(["install"])).to_equal(1)
            expect(self.system.version).to_equal("2.0.0-1+trixie")
        self.system.releases[listed + ".sig"] = right
        expect(self.update.main(["install"])).to_equal(0)
        expect(self.system.version).to_equal("2.1.0-1+trixie")

    def test_with_no_key_nothing_is_looked_for(self) -> None:
        for key in self.update.KEYS.iterdir():
            key.unlink()
        expect(self.update.main(["check"])).to_equal(1)
        expect(self.system.ran).to_equal([])
        expect(self.update.main(["install"])).to_equal(1)
        self._is_untouched("no_key")
        expect(self.system.ran).to_equal([])

    def test_a_package_that_is_not_the_one_named(self) -> None:
        name = "download/v2.1.0/mariner3d_2.1.0-1+trixie_arm64.deb"
        right = self.system.releases[name]
        for wrong in (right[:-1], b"x" + right[1:]):
            self.system.releases[name] = wrong
            self.update.main(["install"])
            self._is_untouched("untrusted")

    def test_a_list_that_says_something_else_of_the_file(self) -> None:
        listed = f"{LATEST}/mariner3d-update.txt"
        right = self.system.releases[listed].decode()
        size = len("2.1.0-1+trixie") * 100
        self.system.publish_list("2.1.0", right.replace(f" {size} ", f" {size + 1} "))
        self.update.main(["install"])
        self._is_untouched("untrusted")
        # Signed as 2.1.0, and it is another version inside.
        name = "download/v2.1.0/mariner3d_2.1.0-1+trixie_arm64.deb"
        inside = b"1.0.0-1+trixie" * 100
        was = hashlib.sha256(self.system.releases[name]).hexdigest()
        self.system.publish_list(
            "2.1.0", right.replace(was, hashlib.sha256(inside).hexdigest())
        )
        self.system.releases[name] = inside
        self.update.main(["install"])
        self._is_untouched("untrusted")
        self.system.publish_list("2.1.0", right.replace(" arm64 ", " armhf "))
        self.update.main(["install"])
        self._is_untouched("not_for_here")

    def test_never_an_older_one_nor_the_same(self) -> None:
        for version in ("2.0.0", "1.9.9"):
            self.system.publish(version)
            expect(self.update.main(["install"])).to_equal(0)
            self._is_untouched("none")

    def test_not_while_the_printer_is_busy(self) -> None:
        self.system.at_rest = False
        # An answer to another question is none.
        self.update.ANSWER.write_text("rest 0123")
        expect(self.update.main(["install"])).to_equal(1)
        self._is_untouched("not_at_rest")

    def test_what_stands_for_the_answer_is_not_followed(self) -> None:
        secret = self.system.base / "secret"
        secret.write_text("rest abc")
        self.update.ANSWER.symlink_to(secret)
        expect(self.update.answered("rest abc")).to_equal(False)
        self.update.ANSWER.unlink()
        self.update.os.mkfifo(self.update.ANSWER)
        expect(self.update.answered("rest abc")).to_equal(False)

    def test_not_without_a_way_back(self) -> None:
        self.system.version = "2.0.0~dev56-1+trixie"
        self.update.main(["install"])
        expect(self._state()[0]).to_equal("no_way_back")
        self.system.version = "2.0.0-1+trixie"
        # The list of another version, signed all the same.
        for name in ("mariner3d-update.txt", "mariner3d-update.txt.sig"):
            self.system.releases[f"download/v2.0.0/{name}"] = self.system.releases[
                f"download/v2.1.0/{name}"
            ]
        self.update.main(["install"])
        self._is_untouched("no_way_back")
        for name in [n for n in self.system.releases if "v2.0.0" in n]:
            del self.system.releases[name]
        self.update.main(["install"])
        self._is_untouched("no_way_back")

    def test_not_when_other_packages_would_change(self) -> None:
        self.system.also_touched = "Inst python3.13\n"
        self.update.main(["install"])
        self._is_untouched("needs_more")
        (line,) = [line for line in self.system.ran if line.startswith("apt-get")]
        expect(" -s --no-remove " in line).to_equal(True)

    def test_not_without_room(self) -> None:
        with patch.object(self.update.shutil, "disk_usage") as usage:
            usage.return_value.free = 1000
            self.update.main(["install"])
        self._is_untouched("no_space")

    def test_one_at_a_time(self) -> None:
        with self.update.alone():
            expect(self.update.main(["install"])).to_equal(1)
            # What Meepearl's service asks for each time it starts.
            expect(self.update.main(["resume"])).to_equal(0)
        expect(self.system.ran).to_equal([])

    def test_lists_that_are_none(self) -> None:
        sha = "0" * 64
        good = f"mariner3d-update 1\nversion 2.1.0\npackage trixie arm64 9 {sha}\n"
        expect(self.update.parse_list(good)[0].file_name).to_equal(
            "mariner3d_2.1.0-1+trixie_arm64.deb"
        )
        for wrong in (
            "",
            good[:-1],
            good + "\n",
            good.replace("update 1", "update 2"),
            good.replace("2.1.0", "2.1.0/../x"),
            good.replace("2.1.0", "2.1"),
            good.replace("trixie", "../x"),
            good.replace(" 9 ", " 0 "),
            good.replace(" 9 ", " -9 "),
            good.replace(" 9 ", " 999999999 "),
            good.replace(sha, sha[:-1]),
            good.replace("package", "remove"),
        ):
            with self.assertRaises((self.update.Refused, IndexError)):
                self.update.parse_list(wrong)

    def test_it_takes_nothing_from_who_asks(self) -> None:
        for wrong in ([], ["install", "2.1.0"], ["--help"]):
            expect(self.update.main(wrong)).to_equal(2)
        expect(self.system.ran).to_equal([])


class MakeListTest(TestCase):
    """The list as it is made for a release, read by what installs it."""

    TOOL: pathlib.Path = SCRIPT.parent.parent / "make-update-list"

    def _make(self, folder: pathlib.Path) -> Any:
        return subprocess.run(
            [sys.executable, str(self.TOOL), "2.1.0", str(folder)], capture_output=True
        )

    def test_what_it_makes_is_read(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mariner-update-test-") as name:
            folder = pathlib.Path(name)
            expect(self._make(folder).returncode).to_equal(1)
            for codename in ("bookworm", "trixie"):
                deb = folder / f"mariner3d_2.1.0-1+{codename}_arm64.deb"
                deb.write_bytes(codename.encode())
            expect(self._make(folder).returncode).to_equal(0)
            packages = _load().parse_list((folder / "mariner3d-update.txt").read_text())
            expect([package.file_name for package in packages]).to_equal(
                sorted(path.name for path in folder.glob("*.deb"))
            )
            (folder / "mariner3d_2.0.0-1+trixie_arm64.deb").touch()
            expect(self._make(folder).returncode).to_equal(1)

    def test_no_private_key_is_kept_with_the_public_ones(self) -> None:
        for path in (SCRIPT.parent.parent / "update-keys").iterdir():
            expect((path.name, "PRIVATE" in path.read_text())).to_equal(
                (path.name, False)
            )


class FetchTest(TestCase):
    def setUp(self) -> None:
        self.update = _load()
        base = pathlib.Path(tempfile.mkdtemp(prefix="mariner-update-test-"))
        self.addCleanup(remove_tree, base)
        self.to = base / "file"

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                moved = self.path == "/moved"
                found = self.path in ("/file", "/short", "/slow")
                self.send_response(302 if moved else 200 if found else 404)
                if moved:
                    self.send_header("Location", f"http://{self.headers['Host']}/file")
                size = 20 if self.path == "/short" else 10 if found else 0
                self.send_header("Content-Length", str(size))
                self.end_headers()
                for one in b"0123456789" if found else b"":
                    self.wfile.write(bytes([one]))
                    if self.path == "/slow":
                        time.sleep(0.1)

            def log_message(self, *_: Any) -> None:
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        serving = threading.Thread(target=server.serve_forever, args=(0.05,))
        serving.start()
        self.addCleanup(serving.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.there = f"http://127.0.0.1:{server.server_port}"

    def _refused(self, path: str, most: int = 10) -> str:
        with self.assertRaises(self.update.Refused) as raised:
            self.update.fetch(self.there + path, self.to, most)
        return str(raised.exception)

    def test_what_is_fetched(self) -> None:
        self.update.fetch(self.there + "/file", self.to, 10)
        expect(self.to.read_bytes()).to_equal(b"0123456789")
        expect(self._refused("/nothing")).to_equal("none")
        expect(self._refused("/file", 9)).to_equal("unreachable")

    def test_one_that_never_ends_is_given_up(self) -> None:
        with patch.object(self.update, "MOST_FETCH_SECS", 0.2):
            began = time.monotonic()
            expect(self._refused("/slow")).to_equal("unreachable")
            expect(time.monotonic() - began < 0.8).to_equal(True)

    def test_never_sent_to_a_place_without_encryption(self) -> None:
        expect(self._refused("/moved")).to_equal("unreachable")
        expect(self.update.RELEASES.startswith("https://")).to_equal(True)


class PackagingTest(TestCase):
    """What the program counts on, in the package that carries it."""

    DEBIAN: pathlib.Path = SCRIPT.parent.parent / "debian"

    def _unit(self, name: str) -> List[str]:
        path = self.DEBIAN / f"mariner3d.{name}.service"
        return path.read_text().splitlines()

    def test_what_the_package_carries(self) -> None:
        # Nothing of the folder it is started from, nor of the environment.
        expect(SCRIPT.read_text().splitlines()[0]).to_equal("#!/usr/bin/python3 -I")
        carried = (self.DEBIAN / "mariner3d.install").read_text().splitlines()
        for line in (
            "scripts/update usr/lib/mariner3d/",
            "update-keys usr/lib/mariner3d/",
        ):
            expect((line, line in carried)).to_equal((line, True))

    def test_the_two_services(self) -> None:
        for name, what in (
            ("mariner3d-update", "install"),
            ("mariner3d-update-resume", "resume"),
        ):
            unit = self._unit(name)
            for line in (
                f"ExecStart=/usr/lib/mariner3d/update {what}",
                "StateDirectory=mariner3d-update",
                # For Meepearl to read in it.
                "StateDirectoryMode=0755",
                "PrivateTmp=true",
            ):
                expect((name, line, line in unit)).to_equal((name, line, True))
        # Each start of Meepearl asks for it.
        condition = "ConditionPathExists=/var/lib/mariner3d-update/under-way"
        resumes = self._unit("mariner3d-update-resume")
        for line in (condition, "StartLimitIntervalSec=1h", "StartLimitBurst=3"):
            expect((line, line in resumes)).to_equal((line, True))
