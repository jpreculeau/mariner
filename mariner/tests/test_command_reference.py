"""The page of commands (docs/commands.rst) holds to the programs it describes.

Two programs: ``meepearl`` (mariner/cli.py) and ``meepearl-setup-pi``
(dist/scripts/meepearl-setup-pi). Neither is run here, nor imported: their
text is read. The sub-commands come from the syntax tree of ``main()``; the
options, the parts and the refusals come from the ``case`` arms and the
``echo ... usage 1`` lines of the script's ``parse_args``. The page, and the
usage text of each program, are held to them both ways.
"""

import ast
import pathlib
import re
from typing import Dict, List, Set, cast
from unittest import TestCase

from pyexpect import expect

from mariner.tests.test_certificate_docs import _flat, _section

ROOT: pathlib.Path = pathlib.Path(__file__).parent.parent.parent
CLI: str = (ROOT / "mariner" / "cli.py").read_text()
SCRIPT: str = (ROOT / "dist" / "scripts" / "meepearl-setup-pi").read_text()
PAGE: pathlib.Path = ROOT / "docs" / "commands.rst"
# The page in each language, and the titles of its sections (the French page
# has the headings of the English one, level for level).
PAGES = {"commands.rst": "en", "fr/commands.rst": "fr"}
TITLES = {
    "en": {
        "commands": "The commands",
        "keeps": "What the commands keep",
        "exits": "Exit statuses of meepearl",
        "options": "The options",
        "parts": "The parts",
        "refuses": "What the script refuses",
    },
    "fr": {
        "commands": "Les commandes",
        "keeps": "Ce que les commandes gardent",
        "exits": "Codes de sortie de meepearl",
        "options": "Les options",
        "parts": "Les parties",
        "refuses": "Ce que le script refuse",
    },
}
INDEX: pathlib.Path = ROOT / "docs" / "index.rst"

# As in test_config_reference.py: at the start of a word.
BANNED = (
    "vulnerab",
    "exploit",
    "flaw",
    "weakness",
    "bug",
    "was fixed",
    "fixed in",
)


# -- reading the programs ----------------------------------------------------


def _main_of_cli() -> ast.FunctionDef:
    for node in ast.parse(CLI).body:
        if isinstance(node, ast.FunctionDef) and node.name == "main":
            return node
    raise AssertionError("mariner/cli.py has no main()")


def dispatched() -> Set[str]:
    """The sub-commands main() answers: each ``arguments == ["name"]``."""
    found: Set[str] = set()
    for node in ast.walk(_main_of_cli()):
        if (
            isinstance(node, ast.Compare)
            and isinstance(node.left, ast.Name)
            and node.left.id == "arguments"
            and len(node.ops) == 1
            and isinstance(node.ops[0], ast.Eq)
            and isinstance(node.comparators[0], ast.List)
        ):
            words = [
                one.value
                for one in cast(ast.List, node.comparators[0]).elts
                if isinstance(one, ast.Constant)
            ]
            found.add(" ".join(["meepearl"] + words))
    return found


def starts_the_server_without_argument() -> bool:
    """``if not arguments:`` calls ``_serve()``."""
    for node in ast.walk(_main_of_cli()):
        if (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.UnaryOp)
            and isinstance(node.test.op, ast.Not)
            and isinstance(node.test.operand, ast.Name)
            and node.test.operand.id == "arguments"
        ):
            return any(
                isinstance(one, ast.Expr)
                and isinstance(one.value, ast.Call)
                and isinstance(one.value.func, ast.Name)
                and one.value.func.id == "_serve"
                for one in node.body
            )
    return False


def usage_of_cli() -> Set[str]:
    """The commands of ``_USAGE``: each line that starts with ``meepearl``."""
    for node in ast.parse(CLI).body:
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "_USAGE" for t in node.targets)
            and isinstance(node.value, ast.Constant)
        ):
            text = str(node.value.value)
            return {
                " ".join(match.split())
                for match in re.findall(
                    r"^(?:usage:)?\s*(meepearl(?: [a-z-]+)?)(?=\s{2,})",
                    text,
                    re.MULTILINE,
                )
            }
    raise AssertionError("mariner/cli.py has no _USAGE")


def exit_of_the_unknown_command() -> bool:
    body = ast.get_source_segment(CLI, _main_of_cli()) or ""
    return "print(_USAGE, file=sys.stderr)\n    sys.exit(2)" in body


def _parse_args() -> str:
    return SCRIPT.split("parse_args() {", 1)[1].split("\n}\n", 1)[0]


def script_options() -> Set[str]:
    """The options a ``case`` arm of the parser matches (6 spaces in)."""
    options: Set[str] = set()
    for arm in re.findall(r"^      (-[-\w|]+)\)", _parse_args(), re.MULTILINE):
        options.update(arm.split("|"))
    return options


def script_parts() -> Set[str]:
    match = re.search(r"^\s+((?:\w+\|)+\w+\)) ONLY=", _parse_args(), re.MULTILINE)
    expect(match is not None).to_equal(True)
    assert match is not None
    return set(match.group(1).rstrip(")").split("|"))


def script_usage() -> str:
    return SCRIPT.split("cat <<'USAGE'\n", 1)[1].split("\nUSAGE\n", 1)[0]


def script_refusals() -> Set[str]:
    """What the parser says before ``usage 1``, up to the first variable."""
    found = set()
    for message in re.findall(
        r'echo "([^"]*)" >&2;?\s*usage 1', _parse_args(), re.MULTILINE
    ):
        found.add(message.split("$", 1)[0].strip())
    return found


# -- reading the page --------------------------------------------------------


def rows(section: str) -> List[Dict[str, str]]:
    """The rows of the list-table of *section*: first cell, second cell."""
    result = []
    for block in re.split(r"^   \* - ", section, flags=re.MULTILINE)[1:]:
        first, _, rest = block.partition("\n     - ")
        # a row ends at the first blank line: what follows is prose
        rest = rest.split("\n\n")[0]
        result.append({"first": _flat(first), "second": _flat(rest)})
    # the header row is the first
    return result[1:]


def literals(text: str) -> List[str]:
    return re.findall(r"``([^`]+)``", text)


def section_of(page: str, name: str) -> str:
    return _section(page, TITLES[PAGES[page]][name])


def page_commands(page: str = "commands.rst") -> Set[str]:
    found = set()
    for row in rows(section_of(page, "commands")):
        found.update(literals(row["first"]))
    return found


def page_options(page: str = "commands.rst") -> Set[str]:
    found: Set[str] = set()
    for row in rows(section_of(page, "options")):
        for one in literals(row["first"]):
            found.update(re.findall(r"(?<![\w-])--?[a-z][\w-]*", one))
    return found


def page_parts(page: str = "commands.rst") -> Set[str]:
    found = set()
    for row in rows(section_of(page, "parts")):
        found.update(literals(row["first"]))
    return found


def page_refusal_quotes(page: str = "commands.rst") -> Set[str]:
    found = set()
    for row in rows(section_of(page, "refuses")):
        found.update(literals(row["second"]))
    return found


def kept_as(source: str) -> str:
    match = re.search(r'^KEPT_AS = "([^"]+)"', source, re.MULTILINE)
    assert match is not None
    return match.group(1)


class CommandReferenceTest(TestCase):
    def setUp(self) -> None:
        self.text = PAGE.read_text()

    # -- meepearl -------------------------------------------------------------

    def test_the_commands_are_found_in_the_code(self) -> None:
        # a guard against a reading that finds nothing and so agrees with an
        # empty page
        expect(len(dispatched()) >= 6).to_equal(True)
        expect(starts_the_server_without_argument()).to_equal(True)
        expect(exit_of_the_unknown_command()).to_equal(True)

    def test_every_command_main_answers_is_on_the_page(self) -> None:
        for page in PAGES:
            missing = sorted(dispatched() - page_commands(page))
            expect((page, "missing from the page", missing)).to_equal(
                (page, "missing from the page", [])
            )

    def test_the_page_lists_no_command_main_does_not_answer(self) -> None:
        for page in PAGES:
            extra = sorted(page_commands(page) - dispatched() - {"meepearl"})
            expect((page, "not answered by main()", extra)).to_equal(
                (page, "not answered by main()", [])
            )

    def test_every_command_is_in_the_usage_text_and_back(self) -> None:
        usage = usage_of_cli()
        expect(("not in _USAGE", sorted(dispatched() - usage))).to_equal(
            ("not in _USAGE", [])
        )
        expect(
            ("only in _USAGE", sorted(usage - dispatched() - {"meepearl"}))
        ).to_equal(("only in _USAGE", []))

    def test_the_bare_command_starts_mariner_and_is_on_the_page(self) -> None:
        for page in PAGES:
            expect((page, "meepearl" in page_commands(page))).to_equal((page, True))
        expect("meepearl" in usage_of_cli()).to_equal(True)

    def test_the_page_says_what_an_unknown_word_gives(self) -> None:
        section = _flat(section_of("commands.rst", "exits"))
        expect("status 2" in section).to_equal(True)
        section = _flat(section_of("fr/commands.rst", "exits"))
        expect("code 2" in section).to_equal(True)

    def test_the_files_named_are_those_of_the_modules(self) -> None:
        for page in PAGES:
            names = literals(section_of(page, "keeps"))
            for module in ("passwords", "totp", "webauthn"):
                name = kept_as((ROOT / "mariner" / f"{module}.py").read_text())
                expect((page, name, name in names)).to_equal((page, name, True))
            # the journal and the key of sessions, as the command line names them
            expect((page, "sign-ins" in names)).to_equal((page, True))
            expect((page, "session.key" in names)).to_equal((page, True))
        expect('_JOURNAL = "sign-ins"' in CLI).to_equal(True)
        expect('"session.key"' in CLI).to_equal(True)

    # -- meepearl-setup-pi --------------------------------------------------

    def test_the_options_are_found_in_the_script(self) -> None:
        expect(len(script_options()) >= 12).to_equal(True)
        expect(len(script_parts())).to_equal(5)
        expect(len(script_refusals()) >= 10).to_equal(True)

    def test_every_option_the_parser_matches_is_on_the_page(self) -> None:
        for page in PAGES:
            missing = sorted(script_options() - page_options(page))
            expect((page, "missing from the page", missing)).to_equal(
                (page, "missing from the page", [])
            )

    def test_the_page_lists_no_option_the_parser_does_not_match(self) -> None:
        for page in PAGES:
            extra = sorted(page_options(page) - script_options())
            expect((page, "not matched by the parser", extra)).to_equal(
                (page, "not matched by the parser", [])
            )

    def test_every_option_the_parser_matches_is_in_the_usage_text(self) -> None:
        usage = script_usage()
        for option in sorted(script_options()):
            found = re.search(r"(?<![\w-])" + re.escape(option) + r"(?![\w-])", usage)
            expect((option, found is not None)).to_equal((option, True))

    def test_the_parts_are_those_of_the_parser_and_of_the_usage_text(self) -> None:
        for page in PAGES:
            expect((page, "parts", sorted(page_parts(page)))).to_equal(
                (page, "parts", sorted(script_parts()))
            )
        flat = _flat(script_usage())
        for part in sorted(script_parts()):
            expect(
                (
                    part,
                    f"{part} (" in flat or f"{part} or" in flat or f" {part}" in flat,
                )
            ).to_equal((part, True))

    def test_every_refusal_of_the_parser_is_on_the_page(self) -> None:
        for page in PAGES:
            missing = sorted(script_refusals() - page_refusal_quotes(page))
            expect((page, "missing from the page", missing)).to_equal(
                (page, "missing from the page", [])
            )

    def test_every_refusal_quoted_is_in_the_text_of_the_script(self) -> None:
        # The script speaks English: the French page quotes it as it is.
        source = _flat(SCRIPT)
        for page in PAGES:
            for quote in sorted(page_refusal_quotes(page)):
                expect((page, quote, _flat(quote) in source)).to_equal(
                    (page, quote, True)
                )
            extra = sorted(page_refusal_quotes(page) - script_refusals())
            expect((page, "not refused", extra)).to_equal((page, "not refused", []))

    def test_the_conditions_of_the_refusals_are_those_of_the_parser(self) -> None:
        # What the page says of each combination, held to the test that the
        # parser makes for it.
        parser = _flat(_parse_args())
        for needle in (
            '"$CHECK" -eq 1 ] && { [ "$ONLY_GIVEN" -eq 1 ] || [ "$DRY_RUN" -eq 1 ]',
            '"$CONFIRM" -eq 1 ] && [ "$ONLY" != firewall ]',
            '"$UNDO" -eq 1 ] && [ "$ONLY" != firewall ] && [ "$ONLY" != certificate ]',
            '"$UNDO" -eq 1 ] && [ "$CONFIRM" -eq 1 ]',
            '[ -n "$CERT_FLAGS" ] && [ "$ONLY" != certificate ]',
            '[ -n "$USB_FLAGS" ] && [ "$ONLY" = firewall ]',
            '[ -n "$USB_FLAGS" ] && [ "$ONLY" = share ]',
        ):
            expect((needle, needle in parser)).to_equal((needle, True))
        flat = _flat(_section("commands.rst", "What the script refuses")).replace(
            "``", ""
        )
        for sentence in (
            "--check with any other option",
            "--confirm without --only firewall",
            "--undo with a part other than firewall, certificate or share",
            "--undo with --confirm",
            "--domain, --dns-provider, --email or --add-backports "
            "without --only certificate",
            "--size or --force with --only firewall",
            "--size or --force with --only share",
        ):
            expect((sentence, sentence in flat)).to_equal((sentence, True))

    def test_the_options_that_set_the_usb_part_are_named_as_the_script_does(
        self,
    ) -> None:
        # USB_FLAGS holds --size and --force; CERT_FLAGS the four of the
        # certificate part.
        for flag in ("--size", "--force"):
            expect(f'USB_FLAGS="$USB_FLAGS {flag}"' in SCRIPT).to_equal(True)
        for flag in ("--domain", "--dns-provider", "--email", "--add-backports"):
            expect(f'CERT_FLAGS="$CERT_FLAGS {flag}"' in SCRIPT).to_equal(True)

    # -- the page ------------------------------------------------------------

    def test_the_page_is_in_the_index_and_in_plain_words(self) -> None:
        index = INDEX.read_text()
        expect("   commands\n" in index).to_equal(True)
        expect(
            index.index("   commands\n") < index.index("   troubleshooting\n")
        ).to_equal(True)
        lowered = self.text.lower()
        for word in BANNED:
            expect((word, re.search(r"\b" + word, lowered) is not None)).to_equal(
                (word, False)
            )

    def test_the_page_points_to_the_pages_that_explain(self) -> None:
        for target in (
            ":doc:`password-and-settings`",
            ":doc:`internet`",
            ":doc:`https`",
            ":doc:`setup-script`",
            ":doc:`troubleshooting`",
        ):
            expect((target, target in self.text)).to_equal((target, True))
        for title in (
            "A certificate from Let's Encrypt",
            "A firewall for the Internet",
            "Checking from this computer",
            "Automated setup",
            "The one-time code",
            "Access keys",
            "A password that is lost",
        ):
            expect((title, f":ref:`{title}`" in _flat(self.text))).to_equal(
                (title, True)
            )
