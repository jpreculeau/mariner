"""dist/scripts/take-over: what the package mariner3d left becomes Meepearl's.

Run in a folder of its own, with stand-ins for what would change the system.
"""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional
from unittest import TestCase

from pyexpect import expect

ROOT: Path = Path(__file__).resolve().parents[2]
SCRIPT: Path = ROOT / "dist" / "scripts" / "take-over"

DROP_IN = """\
# Written by mariner3d-setup-pi --only certificate.
[https]
certificate = "/etc/mariner/tls/fullchain.pem"
key = "/etc/mariner/tls/privkey.pem"
"""
CONFIG = """\
files_directory = "/mnt/usb_share"
[https]
certificate = "/etc/mariner/printer.pem"
[state]
directory = "/var/lib/mariner"
[cache]
directory = "/srv/mariner"
[uvtools]
note = "/etc/mariner-2/x /var/lib/mariner3d-acme/y"
"""
# What the package keeps to know a config.toml that nobody changed.
SHIPPED = "usr/lib/meepearl/config.toml"
RULE = 'if (subject.user == "mariner" && refused.indexOf(action.id) >= 0) {}\n'

# What it leaves under each old name, and where that has to be afterwards.
LEFT: Dict[str, str] = {
    "etc/mariner/config.toml": CONFIG,
    "etc/mariner/config.d/50-certificate.toml": DROP_IN,
    "etc/mariner/config.d/60-mine.toml": "[http]\nport = 5001\n",
    "etc/mariner/tls/fullchain.pem": "chain",
    "etc/mariner/tls/privkey.pem": "key",
    "etc/mariner/printer.pem": "mine",
    "etc/mariner3d-acme/renew.conf": "DOMAIN=printer.example.org\n",
    "etc/mariner3d-acme/credentials/BOOKMYNAME_PASSWORD": "secret",
    "var/lib/mariner3d-acme/accounts/key": "account",
    "var/lib/mariner/password": "hash",
    "var/lib/mariner/timelapse/one.mp4": "video",
    "var/cache/mariner/preview": "made again",
    "var/lib/mariner3d-update/state": "{}",
    "etc/apt/sources.list.d/mariner3d-backports.sources": "Types: deb\n",
    "etc/polkit-1/rules.d/10-mariner3d-refused.rules": RULE,
    "etc/systemd/system/mariner3d.service.d/override.conf": (
        "[Unit]\nAfter=mariner-usb-gadget.service mariner3d-firewall.service\n"
        "[Service]\nUser=mariner\nGroup=mariner\n"
        "ReadWritePaths=/var/lib/mariner /home/me/prints\n"
        "ExecStart=\nExecStart=/usr/bin/mariner\n"
        "ExecStartPre=/usr/lib/mariner3d/x /opt/venvs/mariner3d/bin/python\n"
        "Environment=NOTE=mariner-2 HOME=/home/mariner\n"
    ),
    "etc/systemd/system/mariner3d-acme-renew.service.d/a.conf": (
        "[Service]\nReadWritePaths=/etc/mariner/tls\n"
    ),
}
AFTER: Dict[str, str] = {
    "etc/meepearl/config.toml": CONFIG.replace(
        "/etc/mariner/printer", "/etc/meepearl/printer"
    )
    .replace('"/var/lib/mariner"', '"/var/lib/meepearl"')
    .replace("mariner3d-acme", "meepearl-acme"),
    "etc/meepearl/config.d/50-certificate.toml": DROP_IN.replace(
        "/etc/mariner/", "/etc/meepearl/"
    ),
    "etc/meepearl/config.d/60-mine.toml": "[http]\nport = 5001\n",
    "etc/meepearl/tls/fullchain.pem": "chain",
    "etc/meepearl/tls/privkey.pem": "key",
    "etc/meepearl/printer.pem": "mine",
    "etc/meepearl-acme/renew.conf": "DOMAIN=printer.example.org\n",
    "etc/meepearl-acme/credentials/BOOKMYNAME_PASSWORD": "secret",
    "var/lib/meepearl-acme/accounts/key": "account",
    "var/lib/meepearl/password": "hash",
    "var/lib/meepearl/timelapse/one.mp4": "video",
    "etc/apt/sources.list.d/meepearl-backports.sources": "Types: deb\n",
    "etc/polkit-1/rules.d/10-meepearl-refused.rules": RULE.replace(
        "mariner", "meepearl"
    ),
    "etc/systemd/system/meepearl.service.d/override.conf": (
        "[Unit]\nAfter=meepearl-usb-gadget.service meepearl-firewall.service\n"
        "[Service]\nUser=meepearl\nGroup=meepearl\n"
        "ReadWritePaths=/var/lib/meepearl /home/me/prints\n"
        "ExecStart=\nExecStart=/usr/bin/meepearl\n"
        "ExecStartPre=/usr/lib/meepearl/x /opt/venvs/meepearl/bin/python\n"
        "Environment=NOTE=mariner-2 HOME=/home/mariner\n"
    ),
    "etc/systemd/system/meepearl-acme-renew.service.d/a.conf": (
        "[Service]\nReadWritePaths=/etc/meepearl/tls\n"
    ),
}
UNITS = (
    ("multi-user.target", "mariner-usb-gadget.service", "meepearl-usb-gadget.service"),
    ("multi-user.target", "mariner3d-firewall.service", "meepearl-firewall.service"),
    ("multi-user.target", "mariner3d.service", "meepearl.service"),
    ("timers.target", "mariner3d-acme-renew.timer", "meepearl-acme-renew.timer"),
)
STARTS: List[str] = [f"deb-systemd-invoke start {new}" for _, _, new in UNITS]


class _Computer:
    def __init__(self) -> None:
        self.base = Path(tempfile.mkdtemp(prefix="meepearl-take-over-"))
        self.root: Path = self.base / "root"
        self.bin: Path = self.base / "bin"
        self.said: Path = self.base / "calls"
        for folder in ("etc/meepearl/config.d", "run/systemd/system"):
            (self.root / folder).mkdir(parents=True)
        # As the package has just put it there.
        self.put("etc/meepearl/config.toml", "# as shipped\n")
        self.put(SHIPPED, "# as shipped\n")
        self.bin.mkdir()
        wants = f'"{self.root}/etc/systemd/system'
        self.stub(
            "systemctl",
            '[ "$1" = enable ] || exit 0\n'
            'case "$2" in *.timer) t=timers.target ;; *) t=multi-user.target ;; esac\n'
            f'mkdir -p {wants}/$t.wants"\nln -sf "/lib/$2" {wants}/$t.wants/$2"',
        )
        for name in ("deb-systemd-invoke", "usermod", "groupmod"):
            self.stub(name, "exit 0")
        self.stub("dpkg-query", "exit 1")
        self.stub("id", "exit 1")
        self.stub("getent", "exit 0")

    def stub(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text(f'#!/bin/sh\necho "{name} $*" >> "{self.said}"\n{body}\n')
        path.chmod(0o755)

    def put(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def leave_everything(self) -> None:
        for name, text in LEFT.items():
            self.put(name, text)
        for target, old, _ in UNITS:
            link = self.root / "etc/systemd/system" / f"{target}.wants" / old
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(f"/usr/lib/systemd/system/{old}")

    def run(self, *arguments: str, **more: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run(
            ["sh", str(SCRIPT), *arguments],
            env={
                "PATH": f"{self.bin}:/usr/sbin:/usr/bin:/sbin:/bin",
                "MEEPEARL_ROOT": str(self.root),
                **more,
            },
            capture_output=True,
            text=True,
        )

    def calls(self, *of: str) -> List[str]:
        lines = self.said.read_text().splitlines() if self.said.exists() else []
        return [line for line in lines if not of or line.split()[0] in of]

    def files(self) -> Dict[str, str]:
        return {
            str(path.relative_to(self.root)): path.read_text()
            for path in sorted(self.root.rglob("*"))
            if path.is_file() and not path.is_symlink() and path != self.root / SHIPPED
        }

    def switched_on(self) -> List[str]:
        links = (self.root / "etc/systemd/system").glob("*.wants/*")
        return sorted(link.name for link in links)


class TakeOverTest(TestCase):
    def setUp(self) -> None:
        self.computer = _Computer()
        self.addCleanup(shutil.rmtree, self.computer.base)

    def _all_is_there(self) -> None:
        expect(self.computer.files()).to_equal(AFTER)
        expect(self.computer.switched_on()).to_equal(sorted(new for *_, new in UNITS))
        for gone in ("etc/mariner", "var/lib/mariner", "etc/mariner3d-acme"):
            expect((gone, (self.computer.root / gone).exists())).to_equal((gone, False))

    ACTING = ("systemctl", "deb-systemd-invoke", "groupmod", "usermod")

    def test_everything_is_taken_over(self) -> None:
        self.computer.leave_everything()
        secret = "etc/mariner3d-acme/credentials/BOOKMYNAME_PASSWORD"
        (self.computer.root / secret).chmod(0o600)
        (self.computer.root / "var/lib/mariner").chmod(0o700)
        done = self.computer.run()
        expect((done.returncode, done.stderr)).to_equal((0, ""))
        self._all_is_there()
        # The firewall is there before the page is.
        expect(self.computer.calls("deb-systemd-invoke")).to_equal(STARTS)
        for name, mode in (
            (secret.replace("mariner3d", "meepearl"), 0o600),
            ("var/lib/meepearl", 0o700),
        ):
            found = (self.computer.root / name).stat().st_mode & 0o777
            expect((name, found)).to_equal((name, mode))

    def test_a_second_run_changes_nothing(self) -> None:
        self.computer.leave_everything()
        self.computer.run()
        self.computer.said.unlink()
        done = self.computer.run()
        expect((done.returncode, done.stdout, done.stderr)).to_equal((0, "", ""))
        expect(self.computer.calls(*self.ACTING)).to_equal([])
        self._all_is_there()

    def test_a_power_cut_at_any_point_loses_nothing(self) -> None:
        # Each command that changes something, in turn, is the one where the
        # power goes off: before it, or just after it.
        for when in ("before", "after"):
            cut, happened = 0, True
            while happened:
                cut += 1
                computer = _Computer()
                try:
                    computer.leave_everything()
                    self._cut_at(computer, cut, when)
                    done = computer.run()
                    happened = (computer.base / "cut").exists()
                    expect((when, cut, done.returncode == 0)).to_equal(
                        (when, cut, not happened)
                    )
                    self._power_is_back(computer)
                    done = computer.run()
                    expect((when, cut, done.returncode, done.stderr)).to_equal(
                        (when, cut, 0, "")
                    )
                    expect((when, cut, computer.files())).to_equal((when, cut, AFTER))
                    expect((when, cut, computer.switched_on())).to_equal(
                        (when, cut, sorted(new for *_, new in UNITS))
                    )
                finally:
                    shutil.rmtree(computer.base)
            expect(cut > 15).to_equal(True)

    CHANGING = ("mv", "sed", "rm", "rmdir", "systemctl")

    def _cut_at(self, computer: _Computer, cut: int, when: str) -> None:
        for name in self.CHANGING:
            stand_in = computer.bin / name
            real = shutil.which(name, path="/usr/bin:/bin")
            if name == "systemctl":
                stand_in.rename(computer.bin / "real-systemctl")
                real = str(computer.bin / "real-systemctl")
            acts = f'{real} "$@"'
            stand_in.write_text(
                f'#!/bin/sh\necho x >> "{computer.base}/count"\n'
                f'if [ "$(wc -l < "{computer.base}/count")" -ne {cut} ]; then'
                f" {acts}; exit $?; fi\n"
                f'touch "{computer.base}/cut"\n'
                + (f"{acts}\n" if when == "after" else "")
                + "kill -9 $PPID\n"
            )
            stand_in.chmod(0o755)

    def _power_is_back(self, computer: _Computer) -> None:
        for name in self.CHANGING:
            (computer.bin / name).unlink()
        (computer.bin / "real-systemctl").rename(computer.bin / "systemctl")

    def test_settings_nobody_changed_give_way_to_those_of_meepearl(self) -> None:
        self.computer.put("etc/mariner/config.toml", "as mariner3d has it\n")
        self.computer.stub(
            "dpkg-query",
            "echo ' /etc/mariner/other 0123'\n"
            "echo ' /etc/mariner/config.toml '$(printf 'as mariner3d has it\\n'"
            " | md5sum | cut -d ' ' -f 1)",
        )
        done = self.computer.run()
        expect((done.returncode, done.stderr)).to_equal((0, ""))
        # Left for the purge of that package to take away.
        expect(self.computer.files()).to_equal(
            {
                "etc/mariner/config.toml": "as mariner3d has it\n",
                "etc/meepearl/config.toml": "# as shipped\n",
            }
        )
        self.computer.put("etc/mariner/config.toml", "changed\n")
        self.computer.run()
        expect(self.computer.files()).to_equal(
            {"etc/meepearl/config.toml": "changed\n"}
        )

    def test_the_settings_rpm_put_aside_are_taken_too(self) -> None:
        self.computer.put("etc/mariner/config.toml.rpmsave", "changed\n")
        self.computer.run()
        expect(self.computer.files()).to_equal(
            {"etc/meepearl/config.toml": "changed\n"}
        )

    def test_what_is_meepearls_already_is_not_written_over(self) -> None:
        self.computer.put("var/lib/mariner/password", "old")
        self.computer.put("var/lib/meepearl/password", "new")
        self.computer.put("etc/mariner/config.d/a.toml", "old")
        self.computer.put("etc/meepearl/config.d/a.toml", "new")
        self.computer.put("etc/mariner/config.toml", "old")
        self.computer.put("etc/meepearl/config.toml", "changed since")
        before = self.computer.files()
        done = self.computer.run()
        expect(done.returncode).to_equal(0)
        expect(done.stderr.count("is left where it is")).to_equal(3)
        # Left without a word on what follows, it would be taken as used.
        expect(done.stderr.count("does not use what is left there")).to_equal(1)
        expect("Coming from Mariner" in done.stderr).to_equal(True)
        expect(self.computer.files()).to_equal(before)

    def test_a_folder_that_holds_nothing_is_not_in_the_way(self) -> None:
        self.computer.put("var/lib/mariner/password", "old")
        (self.computer.root / "var/lib/meepearl").mkdir(parents=True)
        self.computer.run()
        name = "var/lib/meepearl/password"
        expect(self.computer.files().get(name)).to_equal("old")

    def test_the_state_that_is_a_link_stays_one(self) -> None:
        self.computer.put("srv/disk/password", "old")
        (self.computer.root / "var/lib").mkdir(parents=True)
        (self.computer.root / "var/lib/mariner").symlink_to("../../srv/disk")
        done = self.computer.run()
        expect((done.returncode, done.stderr)).to_equal((0, ""))
        now = self.computer.root / "var/lib/meepearl"
        expect((now.is_symlink(), (now / "password").read_text())).to_equal(
            (True, "old")
        )

    def test_settings_behind_a_link_are_said_not_to_be_taken(self) -> None:
        self.computer.put("srv/settings/config.toml", "changed\n")
        (self.computer.root / "etc/mariner").symlink_to("../srv/settings")
        before = self.computer.files()
        done = self.computer.run()
        expect((done.returncode, self.computer.files())).to_equal((0, before))
        expect("/etc/mariner is a link to ../srv/settings" in done.stderr).to_equal(
            True
        )
        self.computer.put("srv/one.toml", 'directory = "/var/lib/mariner"\n')
        (self.computer.root / "etc/mariner").unlink()
        folder = self.computer.root / "etc/mariner/config.d"
        folder.mkdir(parents=True)
        (folder / "one.toml").symlink_to("/srv/one.toml")
        done = self.computer.run()
        expect("one.toml is a link" in done.stderr).to_equal(True)

    def test_only_what_was_switched_on_is(self) -> None:
        wants = self.computer.root / "etc/systemd/system/multi-user.target.wants"
        wants.mkdir(parents=True)
        (wants / "mariner3d.service").symlink_to("/nowhere")
        (wants / "ssh.service").symlink_to("/nowhere")
        self.computer.run()
        expect(self.computer.switched_on()).to_equal(
            ["meepearl.service", "ssh.service"]
        )
        expect(self.computer.calls("deb-systemd-invoke")).to_equal(
            ["deb-systemd-invoke start meepearl.service"]
        )

    def test_a_unit_that_does_not_start_does_not_stop_the_rest(self) -> None:
        self.computer.leave_everything()
        self.computer.stub("deb-systemd-invoke", "exit 1")
        done = self.computer.run()
        expect(done.returncode).to_equal(0)
        expect(done.stderr.count("did not start; see: journalctl -u ")).to_equal(4)
        expect(self.computer.calls("deb-systemd-invoke")).to_equal(STARTS)

    def test_with_nothing_left_by_mariner_nothing_is_done(self) -> None:
        before = self.computer.files()
        done = self.computer.run()
        expect((done.returncode, done.stdout, done.stderr)).to_equal((0, "", ""))
        expect(self.computer.files()).to_equal(before)
        expect(self.computer.calls(*self.ACTING)).to_equal([])

    # -- the account -----------------------------------------------------------

    def _accounts(self, mariner: Optional[int], meepearl: Optional[int]) -> None:
        lines = "".join(
            f'[ "$2" = {name} ] && echo {uid} && exit 0\n'
            for name, uid in (("mariner", mariner), ("meepearl", meepearl))
            if uid is not None
        )
        self.computer.stub("id", f"{lines}exit 1")

    def test_the_account_is_renamed_and_keeps_its_number(self) -> None:
        self._accounts(993, None)
        done = self.computer.run("account")
        expect((done.returncode, done.stderr)).to_equal((0, ""))
        # The package mariner3d goes without stopping its service, and an
        # account that runs something is not renamed. The drive is left alone.
        expect(self.computer.calls("systemctl", "groupmod", "usermod")).to_equal(
            [
                "systemctl stop mariner3d-acme-renew.timer"
                " mariner3d-acme-renew.service mariner3d.service",
                "groupmod -n meepearl mariner",
                "usermod -l meepearl -c Meepearl daemon mariner",
            ]
        )

    def test_a_cut_between_the_group_and_the_account_is_made_up_for(self) -> None:
        self._accounts(993, None)
        self.computer.stub("getent", "exit 2")
        self.computer.run("account")
        expect(self.computer.calls("groupmod")).to_equal([])
        expect(len(self.computer.calls("usermod"))).to_equal(1)

    def test_the_account_of_a_person_is_left_alone(self) -> None:
        for mariner, meepearl in ((1000, None), (0, None), (993, 992), (None, None)):
            self._accounts(mariner, meepearl)
            done = self.computer.run("account")
            expect((mariner, done.returncode, done.stderr)).to_equal((mariner, 0, ""))
        expect(self.computer.calls("groupmod", "usermod")).to_equal([])
        # What runs under it is stopped all the same: it holds the ports.
        stops = [one for one in self.computer.calls("systemctl") if " stop " in one]
        expect(len(stops)).to_equal(3)

    def test_who_signs_in_as_mariner_is_told_of_the_drive(self) -> None:
        self._accounts(1000, 990)
        self.computer.stub("getent", 'echo "mariner:x:1000:"')
        self.computer.put("piusb.bin", "")
        self.computer.put(
            "etc/fstab", "/piusb.bin /mnt/usb_share vfat gid=1000,x 0 2\n"
        )
        self.computer.put("var/lib/mariner/password", "old")
        said = " ".join(self.computer.run().stderr.split())
        expect("replace gid=1000 by gid=990" in said).to_equal(True)
        expect("restart the computer" in said).to_equal(True)
        # Once, not at each upgrade.
        expect(self.computer.run().stderr).to_equal("")

    def test_an_account_in_use_stops_the_installation_and_says_what_to_do(self) -> None:
        self._accounts(993, None)
        self.computer.stub("usermod", "exit 8")
        done = self.computer.run("account")
        expect(done.returncode).to_equal(1)
        expect("sudo dpkg --configure -a" in done.stderr).to_equal(True)
        expect("sudo dnf reinstall meepearl" in done.stderr).to_equal(True)

    # -- the script itself -----------------------------------------------------

    def test_it_takes_nothing_else_and_no_other_root_under_sudo(self) -> None:
        expect(self.computer.run("files").returncode).to_equal(2)
        self.computer.leave_everything()
        before = self.computer.files()
        done = self.computer.run(SUDO_USER="somebody")
        expect((done.returncode, "for tests only" in done.stderr)).to_equal((1, True))
        expect(self.computer.files()).to_equal(before)

    def test_it_is_plain_sh(self) -> None:
        for command in (["sh", "-n"], ["shellcheck", "-s", "sh"]):
            done = subprocess.run(
                [*command, str(SCRIPT)], capture_output=True, text=True
            )
            expect((command, done.stdout, done.returncode)).to_equal((command, "", 0))
        expect(os.access(SCRIPT, os.X_OK)).to_equal(True)

    def test_the_packages_run_it_each_time(self) -> None:
        postinst = (ROOT / "dist" / "debian" / "meepearl.postinst").read_text()
        # Not at the first installation alone: a Mariner put back, then
        # Meepearl again, is one that dpkg takes for an upgrade.
        account = postinst.index("\n  /usr/lib/meepearl/take-over account\n")
        made = postinst.index("    adduser \\\n")
        rest = postinst.index("\n  /usr/lib/meepearl/take-over\n")
        expect(account < made < rest < postinst.index("#DEBHELPER#")).to_equal(True)
        installed = (ROOT / "dist" / "debian" / "meepearl.install").read_text()
        expect("scripts/take-over usr/lib/meepearl/\n" in installed).to_equal(True)
        rules = (ROOT / "dist" / "debian" / "rules").read_text()
        expect("0755 debian/meepearl/usr/lib/meepearl/take-over" in rules).to_equal(
            True
        )
        spec = (ROOT / "dist" / "rpm" / "meepearl.spec").read_text()
        after = spec.split("%posttrans\n", 1)[1].split("\n\n%", 1)[0]
        expect("lib/meepearl/take-over account || exit 1" in after).to_equal(True)
        # The group may be there already, and useradd refuses to make it again.
        expect("useradd -r -g meepearl" in after).to_equal(True)
        for text in (installed, spec):
            expect(SHIPPED.split("/")[-1] in text).to_equal(True)
        expect("../config.toml usr/lib/meepearl/\n" in installed).to_equal(True)
        expect("_prefix}/lib/meepearl/config.toml" in spec).to_equal(True)

    # -- what is said and asked of it -------------------------------------------

    def test_who_had_the_original_is_told_what_to_do_and_when(self) -> None:
        # The original package depends on its repository's keyring: purged
        # while it is still there, the keyring would take it along, with the
        # settings. So the file is installed first, the rest is removed after.
        page = (ROOT / "docs" / "upgrading-and-uninstalling.rst").read_text()
        section = page.split("\nComing from Mariner\n---", 1)[1]
        section = section.split("\nUndoing the firewall", 1)[0]
        at = 0
        for said in (
            "Do it when no print is under way",
            "tar -czf mariner-backup.tar.gz /etc/mariner /var/lib/mariner",
            "/etc/systemd/system/mariner3d.service.d",
            "/etc/polkit-1/rules.d/10-mariner3d-refused.rules",
            "install Meepearl as :ref:`Installing it` says",
            "sudo dpkg --configure -a",
            "is left where it is",
            "sudo apt install --reinstall ./meepearl_",
            "sudo meepearl set-password",
            "sudo apt purge mariner3d",
            "sudo apt purge alejandro-md-keyring",
            "sudo apt install ./mariner3d_",
            "sudo mv /etc/meepearl*",
            "sudo mv /var/lib/meepearl*",
            "sudo apt purge meepearl",
            "sudo tar -xzf mariner-backup.tar.gz -C /",
            "sudo systemctl enable mariner3d-firewall",
            "sudo systemctl enable mariner3d-acme-renew.timer",
            "sudo reboot",
            "-v mariner-state:/var/lib/meepearl",
        ):
            # Each one after the one before it.
            expect((said, said in section[at:])).to_equal((said, True))
            at = section.index(said, at)
        for path in (ROOT / "docs" / "install.rst", ROOT / "README.md"):
            text = path.read_text()
            expect((path.name, "Coming from Mariner" in text)).to_equal(
                (path.name, True)
            )
            expect((path.name, "mariner3d" in text)).to_equal((path.name, True))

    def test_it_takes_the_place_of_the_package_of_mariner(self) -> None:
        # Both would hold the serial port and give the printer a drive. It is
        # not that package either: nothing that asks for it is given this one.
        control = (ROOT / "dist" / "debian" / "control").read_text()
        for field in ("Conflicts", "Replaces"):
            found = re.findall(rf"^{field}: (.*)$", control, re.M)
            expect((field, found)).to_equal((field, ["mariner3d"]))
        expect("Provides:" in control).to_equal(False)
        spec = (ROOT / "dist" / "rpm" / "meepearl.spec").read_text()
        for tag in ("Obsoletes", "Conflicts"):
            found = re.findall(rf"^{tag}:\s+(.*)$", spec, re.M)
            expect((tag, found)).to_equal((tag, ["mariner3d"]))
