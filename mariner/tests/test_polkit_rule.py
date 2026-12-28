import json
import pathlib
import re
import shutil
import subprocess
from typing import Any, List, Optional, Sequence, Tuple
from unittest import TestCase

from pyexpect import expect
from mariner.tests.folders import remove_tree

ROOT: pathlib.Path = pathlib.Path(__file__).parent.parent.parent
RULE: pathlib.Path = ROOT / "dist" / "polkit" / "50-mariner3d.rules"
UPDATE_RULE: pathlib.Path = RULE.with_name("50-mariner3d-update.rules")

# What polkit does with the rule, played with a stand-in for its `polkit`
# object: the rules are collected, then each is asked about every
# (user, action) pair of the table given as the second argument.
HARNESS = """
const fs = require("fs");
const rules = [];
const polkit = {
  addRule: function (rule) { rules.push(rule); },
  Result: {
    YES: "yes", NO: "no", AUTH_SELF: "auth_self", AUTH_ADMIN: "auth_admin",
    AUTH_SELF_KEEP: "auth_self_keep", AUTH_ADMIN_KEEP: "auth_admin_keep",
    NOT_HANDLED: null,
  },
};
new Function("polkit", fs.readFileSync(process.argv[1], "utf8"))(polkit);
const pairs = JSON.parse(process.argv[2]);
const answers = pairs.map(function (pair) {
  const details = pair[2] || {};
  const action = { id: pair[1], lookup: function (key) { return details[key]; } };
  const answer = rules[0](action, { user: pair[0] });
  return answer === undefined ? null : answer;
});
console.log(JSON.stringify({ rules: rules.length, answers: answers }));
"""

GRANTED = [
    "org.freedesktop.login1.power-off",
    "org.freedesktop.login1.power-off-multiple-sessions",
    "org.freedesktop.login1.reboot",
    "org.freedesktop.login1.reboot-multiple-sessions",
]


def _ask(
    pairs: Sequence[Tuple[Any, ...]], rule: pathlib.Path = RULE
) -> Tuple[int, List[Optional[str]]]:
    node = shutil.which("node")
    assert node is not None, "node is needed to run the rule"
    done = subprocess.run(
        [node, "-e", HARNESS, str(rule), json.dumps(pairs)],
        capture_output=True,
        text=True,
    )
    expect((done.stderr, done.returncode)).to_equal(("", 0))
    answered: Any = json.loads(done.stdout)
    return answered["rules"], answered["answers"]


class PolkitRuleTest(TestCase):
    def test_the_service_account_may_stop_and_restart_the_computer(self) -> None:
        count, answers = _ask([("mariner", action) for action in GRANTED])
        expect(count).to_equal(1)
        expect(answers).to_equal(["yes"] * 4)

    def test_it_is_given_nothing_else(self) -> None:
        # Another request is left to the rules that follow and to the
        # system's defaults: a program that asked the system not to go
        # down keeps that, and suspending is not stopping.
        others = [
            "org.freedesktop.login1.power-off-ignore-inhibit",
            "org.freedesktop.login1.reboot-ignore-inhibit",
            "org.freedesktop.login1.halt",
            "org.freedesktop.login1.suspend",
            "org.freedesktop.login1.hibernate",
            "org.freedesktop.login1.set-wall-message",
            "org.freedesktop.systemd1.manage-units",
            "org.freedesktop.login1.power-offX",
            "xorg.freedesktop.login1.reboot",
        ]
        _, answers = _ask([("mariner", action) for action in others])
        expect(answers).to_equal([None] * len(others))

    def test_of_the_services_it_may_only_start_the_update(self) -> None:
        manage = "org.freedesktop.systemd1.manage-units"
        update = {"unit": "mariner3d-update.service", "verb": "start"}
        asked: List[Any] = [
            ("mariner", manage, update),
            ("pi", manage, update),
            ("mariner", manage, {**update, "verb": "stop"}),
            ("mariner", manage, {**update, "verb": "restart"}),
            ("mariner", manage, {**update, "unit": "ssh.service"}),
            ("mariner", manage, {**update, "unit": "mariner3d-update-resume.service"}),
            ("mariner", "org.freedesktop.systemd1.manage-unit-files", update),
        ]
        _, answers = _ask(asked, UPDATE_RULE)
        expect(answers).to_equal(["yes"] + [None] * 6)
        # Which is a file of its own, for the packages that have the service:
        # where there is none, the name is free for anything to take.
        _, answers = _ask(asked)
        expect(answers).to_equal([None] * 7)

    def test_nobody_else_is_given_it(self) -> None:
        users = ["root", "pi", "marinerx", "Meepearl", ""]
        _, answers = _ask([(user, GRANTED[0]) for user in users])
        expect(answers).to_equal([None] * len(users))

    def test_it_is_one_rule_that_grants_or_stays_silent(self) -> None:
        for rule in (RULE, UPDATE_RULE):
            text = rule.read_text()
            expect(text.count("polkit.addRule(")).to_equal(1)
            # It never refuses and never asks to authenticate: what it does
            # not grant is left to the rest of the system.
            expect("polkit.Result.NO" in text).to_equal(False)
            expect("AUTH_" in text).to_equal(False)
            expect(re.findall(r"polkit\.Result\.\w+", text)).to_equal(
                ["polkit.Result.YES"]
            )

    def test_it_is_written_in_the_javascript_polkit_understands(self) -> None:
        # polkit's interpreter is old: no arrow functions, let or const,
        # nor template strings.
        text = RULE.read_text() + UPDATE_RULE.read_text()
        for newer in ("=>", "let ", "const ", "`"):
            expect((newer, newer in text)).to_equal((newer, False))

    def test_it_says_in_plain_words_what_it_grants(self) -> None:
        for rule in (RULE, UPDATE_RULE):
            expect(rule.read_text().lstrip().startswith("//")).to_equal(True)


class RefusingRuleTest(TestCase):
    """The rule the documentation gives to take the right away again."""

    def _documented(self) -> pathlib.Path:
        import tempfile

        page = (ROOT / "docs" / "internet.rst").read_text()
        # Told to be a file read before the package's: the first rule
        # that answers is the one polkit goes by.
        expect("/etc/polkit-1/rules.d/10-mariner3d-refused.rules" in page).to_equal(
            True
        )
        block = page.split("10-mariner3d-refused.rules", 1)[1]
        block = block.split(".. code-block:: javascript\n", 1)[1]
        lines = []
        for line in block.splitlines()[1:]:
            if line.strip() and not line.startswith("   "):
                break
            lines.append(line[3:])
        folder = tempfile.mkdtemp()
        self.addCleanup(remove_tree, folder)
        written = pathlib.Path(folder) / "rule.js"
        written.write_text("\n".join(lines))
        return written

    def test_it_is_written_in_the_javascript_polkit_understands(self) -> None:
        text = self._documented().read_text()
        for newer in ("=>", "let ", "const ", "`"):
            expect((newer, newer in text)).to_equal((newer, False))

    def test_it_refuses_what_the_package_s_rule_gives(self) -> None:
        rule = self._documented()
        count, answers = _ask([("mariner", action) for action in GRANTED], rule)
        expect(count).to_equal(1)
        expect(answers).to_equal(["no"] * 4)

    def test_it_says_nothing_of_anyone_or_anything_else(self) -> None:
        rule = self._documented()
        pairs = [
            ("root", GRANTED[0]),
            ("pi", GRANTED[2]),
            ("mariner", "org.freedesktop.login1.suspend"),
            ("mariner", "org.freedesktop.systemd1.manage-units"),
        ]
        expect(_ask(pairs, rule)[1]).to_equal([None] * 4)
