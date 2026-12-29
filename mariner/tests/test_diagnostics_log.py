import ast
import json
import logging
import re
from pathlib import Path
from typing import Iterator, List, Tuple, cast
from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

import mariner
from mariner.server import diagnostics

_LEVELS = {"warning", "error", "critical", "exception", "fatal", "warn"}


class ProblemNotesTest(TestCase):
    def setUp(self) -> None:
        self.notes = diagnostics.ProblemNotes()
        self.logger = logging.getLogger("mariner.tests.probe")
        self.logger.propagate = False
        self.logger.addHandler(self.notes)
        self.addCleanup(self.logger.removeHandler, self.notes)

    def test_the_pattern_of_a_message_is_kept_and_what_was_put_in_it_is_not(
        self,
    ) -> None:
        self.logger.warning(
            "Cannot reach %s for %s", "192.168.1.42", "someone@example.test"
        )

        (note,) = self.notes.recent()
        expect(note["what"]).to_equal("Cannot reach %s for %s")
        expect(note["level"]).to_equal("WARNING")
        expect(note["where"]).to_equal("mariner.tests.probe")
        expect(note["error"]).to_equal(None)
        expect("192.168" in json.dumps(note)).to_equal(False)
        expect("example" in json.dumps(note)).to_equal(False)

    def test_an_exception_is_kept_as_its_class_alone(self) -> None:
        try:
            raise ValueError("password is hunter2 on 10.0.0.7")
        except ValueError:
            self.logger.exception("Could not do it")

        (note,) = self.notes.recent()
        expect(note["error"]).to_equal("ValueError")
        expect(note["level"]).to_equal("ERROR")
        expect("hunter2" in json.dumps(note)).to_equal(False)

    def test_what_is_not_a_text_is_not_kept(self) -> None:
        self.logger.warning(OSError("10.0.0.7"))

        (note,) = self.notes.recent()
        expect("10.0.0.7" in json.dumps(note)).to_equal(False)

    def test_what_is_below_a_warning_is_left_out(self) -> None:
        self.logger.setLevel(logging.DEBUG)
        self.addCleanup(self.logger.setLevel, logging.NOTSET)
        self.logger.info("fine")
        self.logger.debug("fine")

        expect(self.notes.recent()).to_equal([])
        expect(self.notes.since_start).to_equal(0)

    def test_the_last_twenty_are_kept_newest_first_and_all_are_counted(self) -> None:
        for number in range(25):
            self.logger.warning("Problem number %d", number)
        self.logger.error("The last one")

        recent = self.notes.recent()
        expect(len(recent)).to_equal(20)
        expect(recent[0]["what"]).to_equal("The last one")
        expect(recent[1]["what"]).to_equal("Problem number %d")
        expect(self.notes.since_start).to_equal(26)

    def test_a_long_pattern_is_cut_short(self) -> None:
        self.logger.warning("x" * 1000)

        (note,) = self.notes.recent()
        expect(len(note["what"])).to_equal(200)


class InstallTest(TestCase):
    def test_noting_problems_is_set_up_once(self) -> None:
        mariner_logger = logging.getLogger("mariner")
        # Another test may have set it up already.
        self.enterContext(patch.object(mariner_logger, "handlers", []))
        before = list(mariner_logger.handlers)
        self.addCleanup(
            lambda: [
                mariner_logger.removeHandler(each)
                for each in mariner_logger.handlers
                if each not in before
            ]
        )

        diagnostics.note_problems()
        diagnostics.note_problems()

        added = [each for each in mariner_logger.handlers if each not in before]
        expect(len(added)).to_equal(1)
        expect(isinstance(added[0], diagnostics.ProblemNotes)).to_equal(True)
        expect(added[0].level).to_equal(logging.WARNING)


def _logging_calls() -> Iterator[Tuple[str, ast.Call, ast.expr]]:
    """Every call that says something at WARNING or above, with its pattern."""
    root = Path(mariner.__file__).parent
    for path in sorted(root.rglob("*.py")):
        # Nor what is not under the logger the notes are taken from.
        if {"tests", "vendor"} & set(path.relative_to(root).parts):
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (
                isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            ):
                continue
            receiver = node.func.value
            named = receiver.id if isinstance(receiver, ast.Name) else ""
            if "log" not in named.lower():
                continue
            where = f"{path.relative_to(root)}:{node.lineno}"
            method = cast(ast.Attribute, node.func).attr
            if method in _LEVELS and node.args:
                yield where, node, node.args[0]
            elif method == "log" and len(node.args) > 1:
                yield where, node, node.args[1]


class PatternsAreLiteralTest(TestCase):
    """The notes keep the pattern of a message and never what fills it in.

    That holds only while the pattern is written out in the code: a text
    built before it is passed on would carry its values into the notes.
    """

    def test_the_code_looks_at_what_it_is_meant_to(self) -> None:
        # Found in numbers, or the test below checks nothing.
        expect(len(list(_logging_calls())) > 100).to_equal(True)

    def test_what_was_not_written_here_is_not_in_the_notes(self) -> None:
        vendor = Path(mariner.__file__).parent / "vendor"
        named = {
            name
            for path in vendor.rglob("*.py")
            for name in re.findall(r"getLogger\((.*?)\)", path.read_text())
        }
        expect(len(named) > 5).to_equal(True)
        expect([name for name in named if not name.startswith('"pyhap.')]).to_equal([])

    def test_every_message_of_a_warning_or_above_is_a_literal_pattern(self) -> None:
        offenders: List[str] = [
            where
            for where, _, pattern in _logging_calls()
            if not (
                isinstance(pattern, ast.Constant) and isinstance(pattern.value, str)
            )
        ]

        expect(offenders).to_equal([])
