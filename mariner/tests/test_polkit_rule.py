import json
import pathlib
import re
import shutil
import subprocess
from typing import Any, List, Optional, Tuple
from unittest import TestCase

from pyexpect import expect

ROOT = pathlib.Path(__file__).parent.parent.parent
RULE = ROOT / "dist" / "polkit" / "50-mariner3d.rules"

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
  const answer = rules[0]({ id: pair[1] }, { user: pair[0] });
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


def _ask(pairs: List[Tuple[str, str]]) -> Tuple[int, List[Optional[str]]]:
    node = shutil.which("node")
    assert node is not None, "node is needed to run the rule"
    done = subprocess.run(
        [node, "-e", HARNESS, str(RULE), json.dumps(pairs)],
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

    def test_nobody_else_is_given_it(self) -> None:
        users = ["root", "pi", "marinerx", "Mariner", ""]
        _, answers = _ask([(user, GRANTED[0]) for user in users])
        expect(answers).to_equal([None] * len(users))

    def test_it_is_one_rule_that_grants_or_stays_silent(self) -> None:
        text = RULE.read_text()
        expect(text.count("polkit.addRule(")).to_equal(1)
        # It never refuses and never asks to authenticate: what it does
        # not grant is left to the rest of the system.
        expect("polkit.Result.NO" in text).to_equal(False)
        expect("AUTH_" in text).to_equal(False)
        expect(re.findall(r"polkit\.Result\.\w+", text)).to_equal(["polkit.Result.YES"])

    def test_it_is_written_in_the_javascript_polkit_understands(self) -> None:
        # polkit's interpreter is old: no arrow functions, let or const,
        # nor template strings.
        text = RULE.read_text()
        for newer in ("=>", "let ", "const ", "`"):
            expect((newer, newer in text)).to_equal((newer, False))

    def test_it_says_in_plain_words_what_it_grants(self) -> None:
        expect(RULE.read_text().lstrip().startswith("//")).to_equal(True)
