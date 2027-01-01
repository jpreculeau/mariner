import pathlib
import re
from types import SimpleNamespace
from typing import List, Tuple, cast
from unittest import TestCase

from pyexpect import expect
from pyre_extensions import none_throws

from mariner import internet_check
from mariner.tests.test_certificate_docs import _flat, _section, _usage

ROOT: pathlib.Path = pathlib.Path(__file__).parent.parent.parent
SETUP: str = (ROOT / "dist" / "scripts" / "meepearl-setup-pi").read_text()
LOAD: str = (ROOT / "dist" / "scripts" / "firewall-load").read_text()
CHECK: str = (ROOT / "mariner" / "internet_check.py").read_text()
POSTRM: str = (ROOT / "dist" / "debian" / "meepearl.postrm").read_text()
CERTIFICATE = "A certificate from Let's Encrypt"
FIREWALL = "A firewall for the Internet"
CHECKING = "Checking from this computer"
TROUBLE = "The firewall part of the set-up script was refused or does not hold"
BEFORE = "Before the firewall is put on"
NOT_COVERED = "What the firewall does not cover"
# What the script prints, said again in the pages (one line of the script
# each, its echo and its quotes taken out).
SAID_BY_THE_SCRIPT = (
    "Another firewall manager (",
    "is in charge on this computer",
    "nftables is not installed",
    "sudo apt install nftables, then run this again.",
    "No trial is waiting to be confirmed",
    "The firewall is already kept: nothing waits to be confirmed.",
    "The 5-minute timer could not be started: the firewall was not loaded.",
    "sudo systemctl reset-failed meepearl-firewall-undo.timer",
    "A connection is open from",
    "new connections from there would be refused",
    "ssh -4 pi@192.168.1.20",
    "nft refused Meepearl's firewall rules.",
    "Meepearl's settings cannot be used as they are",
    "The firewall is kept: from addresses that are not local, only Meepearl's "
    "page answers.",
    "The firewall you had kept is on trial again, with the settings as they are now.",
    "Open a NEW ssh session to this computer, and in it run:",
    "Open it by this computer's local address (not its Internet one), and do not "
    "confirm from this session: it stays open whatever the firewall does.",
    "If the new session does not open, do nothing: after the 5 minutes the",
    "firewall is taken away by itself, and everything is as before.",
    "firewall is taken away by itself, the one you had kept too: there is then",
    "no firewall of Meepearl's. Find why the session did not open, then run this",
    "connection comes from: from a private address (10.x, 192.168.x, fd…) not",
    "under [internet] not_local, nothing is limited, as at home; from another",
    "A VPN interface (",
    "The firewall goes by the address a connection comes from",
    "Ports published by containers (Docker) are not covered by this firewall.",
    "browsers warn about it once more",
    "is off until the certificate part is run again",
    "The firewall you had kept is off now: run this again to put it back.",
)
SAID_BY_THE_CHECK = (
    "the firewall is kept but not loaded",
    "sudo systemctl restart",
    "journalctl -u",
    "After changing Meepearl's settings:",
)


def _script() -> str:
    """The script's text with each echo and its quotes taken out."""
    return _flat(re.sub(r'"\s*(?:>&2)?\s*\n\s*echo "', " ", SETUP))


def _page() -> str:
    return (ROOT / "docs" / "internet.rst").read_text()


def _new_sections() -> str:
    return "\n".join(
        (
            _section("internet.rst", FIREWALL),
            _section("internet.rst", CHECKING),
            _section("troubleshooting.rst", TROUBLE),
        )
    )


class FirewallDocumentationTest(TestCase):
    def test_the_two_sections_stand_after_the_certificate_before_the_load(
        self,
    ) -> None:
        lines = _page().splitlines()
        at = {
            title: lines.index(title)
            for title in (
                CERTIFICATE,
                "The router, and the one-time code",
                FIREWALL,
                CHECKING,
                "Under load",
                "When the Internet looks local",
            )
        }
        expect(at[CERTIFICATE] < at["The router, and the one-time code"]).to_equal(True)
        expect(at["The router, and the one-time code"] < at[FIREWALL]).to_equal(True)
        expect(at[FIREWALL] < at[CHECKING] < at["Under load"]).to_equal(True)
        for title in (FIREWALL, CHECKING):
            expect(lines[at[title] + 1]).to_equal("-" * len(title))

    def test_the_commands_are_written_exactly(self) -> None:
        section = _section("internet.rst", FIREWALL)
        for command in (
            "sudo meepearl-setup-pi --only firewall",
            "sudo meepearl-setup-pi --only firewall --confirm",
            "sudo meepearl-setup-pi --only firewall --undo",
            "sudo apt install nftables",
            "sudo nft list table inet meepearl",
            "ssh -4 pi@192.168.1.20",
        ):
            expect((command, command in section)).to_equal((command, True))
        checking = _section("internet.rst", CHECKING)
        for command in ("meepearl check-internet", "sudo meepearl-setup-pi --check"):
            expect((command, command in checking)).to_equal((command, True))
        going_back = _section("internet.rst", "Going back")
        expect(
            "sudo meepearl-setup-pi --only certificate --undo" in going_back
        ).to_equal(True)

    def test_every_form_of_the_usage_is_in_the_page(self) -> None:
        forms = [
            re.sub(r"\s*\[--dry-run\]", "", line.strip())
            for line in _usage().splitlines()
            if line.strip().startswith("sudo meepearl-setup-pi")
            and (
                "--only firewall" in line
                or "--only certificate --undo" in line
                or line.strip().endswith("--check")
            )
        ]
        expect(len(forms)).to_equal(5)  # the form with --check counts too
        text = _flat(_page())
        for form in forms:
            expect((form, form in text)).to_equal((form, True))

    def test_what_the_pages_quote_is_what_the_script_prints(self) -> None:
        said = _script()
        pages = _flat(_new_sections() + _section("internet.rst", "Going back"))
        for quote in SAID_BY_THE_SCRIPT:
            expect((quote, quote in said)).to_equal((quote, True))
            expect((quote, quote in pages)).to_equal((quote, True))
        for quote in SAID_BY_THE_CHECK:
            expect((quote, quote in _flat(CHECK))).to_equal((quote, True))
            expect((quote, quote in pages)).to_equal((quote, True))
        trouble = _flat(_section("troubleshooting.rst", TROUBLE))
        for quote in SAID_BY_THE_SCRIPT[:11]:
            expect((quote, quote in trouble)).to_equal((quote, True))

    def test_the_block_the_pages_show_is_what_the_script_prints_line_by_line(
        self,
    ) -> None:
        body = SETUP.split("say_firewall_next() {", 1)[1].split("\n}\n", 1)[0]
        printed = re.findall(r'^  echo "(.*)"$', body, re.M)
        printed.append(
            none_throws(re.search(r'else\n    echo "(.*)"\n', body)).group(1)
        )
        expect(len(printed)).to_equal(7)
        for page in ("internet.rst", "fr/internet.rst"):
            lines = (ROOT / "docs" / page).read_text().splitlines()
            first = next(n for n, line in enumerate(lines) if printed[0] in line)
            shown = []
            for line in lines[first:]:
                if not line.strip():
                    break
                shown.append(line)
            indent = len(shown[0]) - len(shown[0].lstrip())
            expect((page, [line[indent:] for line in shown])).to_equal((page, printed))
        # The VPN message is quoted in a sentence, not in a block: the same lines,
        # joined, with the name of the interface the script shows.
        vpn_block = SETUP.split("tailscale*|wg*|tun*|zt*)", 1)[1].split(";;", 1)[0]
        vpn = _flat(" ".join(re.findall(r'echo "(.*?)" >&2', vpn_block)))
        vpn = vpn.replace("$name", "tailscale0")
        for page in ("internet.rst", "fr/internet.rst"):
            expect((page, vpn in _flat((ROOT / "docs" / page).read_text()))).to_equal(
                (page, True)
            )

    def test_the_phrase_the_troubleshooting_quotes_is_one_the_script_prints(
        self,
    ) -> None:
        phrase = "the firewall is not kept"
        expect(phrase in _script()).to_equal(True)
        english = _flat(_section("troubleshooting.rst", TROUBLE))
        expect(f'The script says "{phrase}".' in english).to_equal(True)
        french = _flat(_section("fr/troubleshooting.rst", FRENCH_TROUBLE))
        expect(f"Le script dit « {phrase} »" in french).to_equal(True)

    def test_what_the_pages_and_the_changelog_say_of_the_check_is_what_it_prints(
        self,
    ) -> None:
        changelog = (ROOT / "CHANGELOG.md").read_text()
        bullet = next(
            line
            for line in changelog.splitlines()
            if "`meepearl check-internet`" in line
        )
        pages = _flat(
            _page()
            + (ROOT / "docs" / "commands.rst").read_text()
            + (ROOT / "docs" / "fr" / "internet.rst").read_text()
        )
        for word in internet_check.WORDS:
            expect((word, f"`{word}`" in bullet)).to_equal((word, True))
            expect((word, f"``{word}``" in pages)).to_equal((word, True))

        def run(command: List[str]) -> Tuple[int, str]:
            return (
                (3, "")
                if "is-active" in command
                else (1 if "nft" in command else 0, "")
            )

        env = SimpleNamespace(run=run)
        shown = _flat(
            " ".join(
                internet_check.check_firewall(cast(internet_check.Surroundings, env))[
                    0
                ].render()
            )
        )
        expect(
            f'"{shown}"' in _flat(_section("troubleshooting.rst", TROUBLE))
        ).to_equal(True)

    def test_the_checks_before_anything_is_changed_are_told(self) -> None:
        section = _flat(_section("internet.rst", BEFORE))
        for sentence in (
            "ufw",
            "firewalld",
            "own session",
            "``[internet] local_networks``",
            "a VPN",
            "A visit of Meepearl's own page from outside does not stop it.",
            "Nothing was changed.",
        ):
            expect((sentence, sentence in section)).to_equal((sentence, True))
        expect("A connection is open from" in _script()).to_equal(True)
        expect("Nothing was changed." in _script()).to_equal(True)

    def test_the_three_cases_of_an_open_connection_are_told_as_the_script_says(
        self,
    ) -> None:
        advice = (
            "If it is not yours (a visitor from the Internet), do not add it: wait "
            "until it has closed, or close the router's forwarding of that port, "
            "then run this again."
        )
        expect(advice in _script()).to_equal(True)
        before = _flat(_section("internet.rst", BEFORE))
        trouble = _flat(_section("troubleshooting.rst", TROUBLE))
        for name, text in (("internet", before), ("troubleshooting", trouble)):
            expect(
                (name, "Three cases are named" in text or "three cases" in text)
            ).to_equal((name, True))
            for sentence in (
                "a visitor from the Internet",
                "wait until it has closed",
                "the router's forwarding of that port",
            ):
                expect((name, sentence, sentence in text)).to_equal(
                    (name, sentence, True)
                )

    def test_the_difference_with_what_is_local_is_stated(self) -> None:
        section = _flat(_section("internet.rst", FIREWALL))
        for sentence in (
            "``local_networks``",
            "``not_local``",
            "by its IPv6 Internet address",
            "are treated as the Internet by the firewall",
            "refused at once",
        ):
            expect((sentence, sentence in section)).to_equal((sentence, True))

    def test_the_trial_is_told_in_the_order_of_the_script(self) -> None:
        section = _section("internet.rst", "The trial of the firewall")
        steps = [_flat(step) for step in re.split(r"^#\. ", section, flags=re.M)[1:]]
        expect(len(steps)).to_equal(4)
        for step, word in zip(
            steps, ("put aside", "timer", "table is loaded", "what to do next")
        ):
            expect((word, word in step)).to_equal((word, True))
        body = SETUP.split("phase_firewall() {", 1)[1].split("\n}\n", 1)[0]
        at = [
            body.index(marker)
            for marker in (
                "disable --now meepearl-firewall.service",
                "systemd-run --unit=meepearl-firewall-undo",
                'run "$load" try',
            )
        ]
        expect(at).to_equal(sorted(at))
        main = SETUP.split("main() {", 1)[1]
        expect(main.index("phase_firewall; fi") < main.index("say_what_next")).to_equal(
            True
        )
        text = _flat(section)
        for sentence in (
            "Open a NEW ssh session to this computer, and in it run:",
            "Open it by this computer's local address (not its Internet one), "
            "and do not confirm from this session: it stays open whatever the "
            "firewall does.",
            "If the new session does not open, do nothing: after the 5 minutes "
            "the firewall is taken away by itself, and everything is as before.",
            "the firewall is taken away by itself, the one you had kept too: "
            "there is then no firewall of Meepearl's.",
            "also when the trial was of a firewall you had kept",
            "run the firewall part again and confirm it",
        ):
            expect((sentence, sentence in text)).to_equal((sentence, True))
        expect("only a kept one comes back" in text).to_equal(False)
        expect("Without that" in text).to_equal(False)
        expect(LOAD.index("try") > 0 and SETUP.index("--on-active=5min") > 0).to_equal(
            True
        )

    def test_the_vpn_is_told_by_the_address_as_the_script_says(self) -> None:
        for name in (_flat(_section("internet.rst", FIREWALL)),):
            for sentence in (
                "goes by the address",
                "not under [internet] not_local, nothing is limited, as at home",
                "(such as 100.x)",
                "Meepearl's page alone",
            ):
                expect((sentence, sentence in name)).to_equal((sentence, True))
        expect("goes by the address" in _script()).to_equal(True)
        message = re.search(
            r"A VPN interface \(\$name\).*? local_networks\.", _script()
        )
        said = none_throws(message).group(0).replace("$name", "tailscale0")
        for page, title in (
            ("internet.rst", FIREWALL),
            ("fr/internet.rst", "Un pare-feu pour Internet"),
        ):
            expect((page, said in _flat(_section(page, title)))).to_equal((page, True))
        local = _flat(_section("internet.rst", "What is local"))
        expect("Left as it is, the VPN is treated as the Internet" in local).to_equal(
            False
        )
        expect("100.x" in local or "Tailscale" in local).to_equal(True)

    def test_the_other_pages_say_where_the_confirmation_is_made(self) -> None:
        readme = _flat((ROOT / "README.md").read_text())
        setup = _flat((ROOT / "docs" / "setup-script.rst").read_text())
        expect(
            "kept with `--only firewall --confirm` from a new ssh session" in readme
        ).to_equal(True)
        expect(
            "kept with ``--only firewall --confirm`` from a new ssh session" in setup
        ).to_equal(True)
        expect("from addresses that are not local" in readme + setup).to_equal(True)

    def test_the_sentences_made_exact_in_the_page(self) -> None:
        firewall = _flat(_section("internet.rst", FIREWALL))
        for sentence in (
            "from the local addresses (see `What is local`_), except those under "
            "``not_local``, everything goes as before",
            "so that most programs try the local address at once",
            "Among what it checks, and what to do when it refuses:",
            "It also checks that the package is complete, that the system is "
            "Debian 13, that nftables and systemd-run are installed, and that it "
            "can read the open connections.",
            "(or the file under ``/etc/meepearl/config.d`` that holds it)",
            "``nft flush ruleset``",
            "``meepearl check-internet`` then says that the firewall is kept but "
            "not loaded.",
            "The firewall may stay marked as kept, and a later installation of "
            "the package would then load it again at the next start: run "
            "``--undo`` before removing if you do not want that.",
            "(which removes Meepearl itself too) forgets it.",
        ):
            expect((sentence, sentence in firewall)).to_equal((sentence, True))
        expect("The script checks everything it can" in firewall).to_equal(False)
        expect("**The command**" in _section("internet.rst", FIREWALL)).to_equal(False)
        expect("The command of the firewall\n" in _page()).to_equal(True)
        going_back = _flat(_section("internet.rst", "Going back"))
        for sentence in (
            "sudo systemctl try-restart meepearl",
            "The script restarts Meepearl only if that file was there, and only "
            "when Meepearl is running.",
            "the restart is needed only if the file was there",
        ):
            expect((sentence, sentence in going_back)).to_equal((sentence, True))
        expect("run systemctl try-restart meepearl.service" in SETUP).to_equal(True)

    def test_the_table_of_what_is_put_in_place_lists_the_four_things(self) -> None:
        section = _section("internet.rst", FIREWALL)
        for thing in (
            "/usr/lib/meepearl/firewall-load",
            "meepearl-firewall.service",
            "meepearl-firewall-undo.service",
            "inet meepearl",
        ):
            expect((thing, f"``{thing}``" in section)).to_equal((thing, True))
        expect("list-table" in section).to_equal(True)
        expect("/usr/lib/meepearl/firewall-load" in SETUP).to_equal(True)
        expect("inet meepearl" in LOAD).to_equal(True)
        for unit in ("meepearl-firewall", "meepearl-firewall-undo"):
            path = ROOT / "dist" / "debian" / f"meepearl.{unit}.service"
            expect((unit, path.exists())).to_equal((unit, True))

    def test_what_it_does_not_cover_is_what_the_code_does(self) -> None:
        section = _flat(_section("internet.rst", NOT_COVERED))
        for sentence in (
            "Ports published by containers",
            "other tables are left as they are",
            "systemctl stop meepearl-firewall",
            "sudo apt remove meepearl",
            "``sudo apt purge meepearl``",
        ):
            expect((sentence, sentence in section)).to_equal((sentence, True))
        expect("Connections that come through a VPN" in section).to_equal(False)
        expect("nft delete table inet meepearl" in POSTRM).to_equal(True)
        expect(
            "ExecStop=/usr/lib/meepearl/firewall-load off"
            in (ROOT / "dist/debian/meepearl.meepearl-firewall.service").read_text()
        ).to_equal(True)

    def test_the_check_names_its_three_words_and_its_end(self) -> None:
        section = _flat(_section("internet.rst", CHECKING))
        expect(internet_check.WORDS).to_equal(
            ("ok:", "to do:", "cannot tell from here:")
        )
        for word in internet_check.WORDS:
            expect((word, f"``{word}``" in section)).to_equal((word, True))
        for sentence in (
            "It only looks.",
            "ends with 1 when something is to do, or when it cannot run, with 0 "
            "otherwise.",
            "Nothing is sent but the look-up of the public name, which the system "
            "makes as for any name; the only connection is to this computer "
            "itself.",
            "mobile data",
            "whether the router forwards",
        ):
            expect((sentence, sentence in section)).to_equal((sentence, True))
        looked_at = _section("internet.rst", "What the check looks at")
        expect(
            len(re.findall(r"^\d\. ", looked_at, re.M)) or looked_at.count("#.")
        ).to_equal(9)
        expect("Nothing is sent but the look-up of the public name" in CHECK).to_equal(
            True
        )

    def test_what_the_check_looks_at_says_what_the_check_says(self) -> None:
        section = _flat(_section("internet.rst", "What the check looks at"))
        for sentence in (
            "a local DNS, or a line of ``/etc/hosts``, may answer so inside the home",
            "``cannot tell from here:``",
            "An address that a provider shares among its customers is to do",
            "if any wrong password of the last 30 minutes was seen as coming from "
            "the Internet",
            "If every recent wrong password was taken for local, it is ``cannot "
            "tell from here:``",
            "If the name leads to this computer's own IPv6 address and no "
            "firewall is kept, that is to do.",
            "After changing Meepearl's settings",
        ):
            expect((sentence, sentence in section)).to_equal((sentence, True))
        expect("sudo meepearl-setup-pi --only firewall" in section).to_equal(True)
        expect("After changing Meepearl's settings: " in CHECK).to_equal(True)
        expect("a provider shares among " in CHECK).to_equal(True)

    def test_the_page_about_local_points_to_the_check(self) -> None:
        section = _section("internet.rst", "When the Internet looks local")
        expect(f":ref:`{CHECKING}`" in section).to_equal(True)

    def test_the_certificate_way_back_leads_with_the_command(self) -> None:
        section = _flat(_section("internet.rst", "Going back"))
        command = "sudo meepearl-setup-pi --only certificate --undo"
        expect(section.index(command) < section.lower().index("by hand")).to_equal(True)
        for sentence in (
            "browsers warn about it once more",
            "signing in with an access key",
            "``public_name``",
            "``/etc/meepearl/config.toml``",
            "forwarding rule",
        ):
            expect((sentence, sentence in section)).to_equal((sentence, True))

    def test_the_troubleshooting_page_has_its_entries(self) -> None:
        section = _section("troubleshooting.rst", TROUBLE)
        titles = re.findall(r"^(.+)\n~+$", section, re.M)
        for entry in (
            "A connection is open from",
            "Another firewall manager",
            "nftables is not installed",
            "No trial is waiting to be confirmed",
            "The 5-minute timer could not be started",
            "The firewall is kept but not loaded",
            "A program at home hangs or is refused when it uses the computer's name",
        ):
            among = any(entry in title for title in titles)
            expect((entry, among)).to_equal((entry, True))
        flat = _flat(section)
        for sentence in (
            "the computer was restarted, or none was started",
            "only if your provider gives you a prefix that never changes",
            "only your own /64",
            "ssh -4 pi@192.168.1.20",
        ):
            expect((sentence, sentence in flat)).to_equal((sentence, True))
        expect(":ref:`A firewall for the Internet`" in section).to_equal(True)
        expect("sudo systemctl restart meepearl-firewall.service" in section).to_equal(
            True
        )

    def test_the_other_pages_mention_the_part(self) -> None:
        readme = (ROOT / "README.md").read_text()
        setup = (ROOT / "docs" / "setup-script.rst").read_text()
        for name, text in (("README.md", readme), ("setup-script", setup)):
            expect((name, "--only firewall" in text)).to_equal((name, True))
            expect((name, "--check" in text)).to_equal((name, True))
        expect(f":ref:`{FIREWALL}`" in setup).to_equal(True)
        expect("internet.html" in readme).to_equal(True)

    def test_the_changelog_has_the_bullets_among_the_features_of_the_unreleased(
        self,
    ) -> None:
        lines: List[str] = (ROOT / "CHANGELOG.md").read_text().splitlines()
        unreleased_ends: int = [
            n for n, line in enumerate(lines) if line.startswith("## ") and n > 0
        ][0]

        def heading_of(needle: str) -> str:
            found = [
                n
                for n, line in enumerate(lines)
                if line.startswith("- ") and needle in line
            ]
            expect((needle, len(found) >= 1)).to_equal((needle, True))
            expect((needle, found[0] < unreleased_ends)).to_equal((needle, True))
            above = [line for line in lines[: found[0]] if line.startswith("### ")]
            return above[-1]

        features = "### \U0001f680 Features"
        needles = (
            "--only firewall",
            "meepearl check-internet",
            "--only certificate --undo",
        )
        for needle in needles:
            expect((needle, heading_of(needle))).to_equal((needle, features))
        # The certificate's own bullet stays where it was.
        expect(heading_of("--only certificate --domain")).to_equal(
            "### \U0001f41b Bug Fixes"
        )
        # After the last bullet of the features, in the order they were written.
        heading = lines.index(features)
        end = next(
            n for n in range(heading + 1, len(lines)) if lines[n].startswith("### ")
        )
        bullets = [line for line in lines[heading:end] if line.startswith("- ")]
        expect(len(bullets) > 3).to_equal(True)
        for bullet, needle in zip(bullets[-3:], needles):
            expect((needle, needle in bullet)).to_equal((needle, True))

    def test_the_new_texts_keep_to_the_wording_of_the_project(self) -> None:
        text = _new_sections().lower()
        for word in ("drop", "vulnerab", "exploit", "attack"):
            expect((word, word in text)).to_equal((word, False))
        expect(re.search(r"\bbox\b", text)).to_equal(None)


FRENCH_TROUBLE = (
    "La partie pare-feu du script d'installation a été refusée ou ne tient pas"
)
# The two the script prints and the English page says in its own words about
# going back: the French page does not quote them.
NOT_QUOTED_IN_FRENCH = (
    "browsers warn about it once more",
    "is off until the certificate part is run again",
)


class FrenchFirewallDocumentationTest(TestCase):
    """The French pages quote what the script and the check print, in English.
    The commands, the names and the blocks are held by the parity test."""

    def test_what_the_pages_quote_is_what_the_script_prints(self) -> None:
        pages = _flat(
            "\n".join(
                (
                    _section("fr/internet.rst", "Un pare-feu pour Internet"),
                    _section("fr/internet.rst", "Vérifier depuis le Raspberry Pi"),
                    _section("fr/troubleshooting.rst", FRENCH_TROUBLE),
                )
            )
        )
        for quote in SAID_BY_THE_SCRIPT:
            if quote not in NOT_QUOTED_IN_FRENCH:
                expect((quote, quote in pages)).to_equal((quote, True))
        for quote in SAID_BY_THE_CHECK:
            expect((quote, quote in pages)).to_equal((quote, True))
        trouble = _flat(_section("fr/troubleshooting.rst", FRENCH_TROUBLE))
        for quote in SAID_BY_THE_SCRIPT[:11]:
            expect((quote, quote in trouble)).to_equal((quote, True))
