"""The page of settings (docs/configuration.rst) holds to mariner/config.py.

The settings the code reads are found in the text of ``mariner/config.py``
(``collect``), not listed here; their defaults are what the getters give
with nothing configured. The page, and the ``config.toml`` the package
installs, are held to both ways: nothing the code reads is left out of the
page, and the page names nothing the code does not read.
"""

import ast
import os
import pathlib
import re
import tempfile
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, cast
from unittest import TestCase
from unittest.mock import patch

import toml
from pyexpect import expect

from mariner import config
from mariner.tests.test_certificate_docs import _flat

ROOT: pathlib.Path = pathlib.Path(__file__).parent.parent.parent
CONFIG_SOURCE: str = (ROOT / "mariner" / "config.py").read_text()
SETTINGS_SOURCE: str = (ROOT / "mariner" / "server" / "settings.py").read_text()
PAGE: pathlib.Path = ROOT / "docs" / "configuration.rst"
PAGE_FR: pathlib.Path = ROOT / "docs" / "fr" / "configuration.rst"
INDEX: pathlib.Path = ROOT / "docs" / "index.rst"
SHIPPED: pathlib.Path = ROOT / "config.toml"

Setting = Tuple[Optional[str], str]  # (section or None for the top, key)

# Functions of config.py that read the settings without being a getter, and
# why they need no entry of their own: they re-read keys the getters read.
READS_BUT_IS_NOT_A_GETTER = {
    "passed_over": "tells which files were passed over: reads no key",
    "ignored_settings": "re-reads keys the getters read, to log a wrong value",
}
# Getters that read no key of the file nor of the page: none today. A getter
# that does not read a setting has to be named here, with its reason.
GETTERS_THAT_READ_NO_SETTING: Dict[str, str] = {
    "get_vat_ml": "it is in the printer's profile, chosen on the page",
}

# What the Default column says in words where the getter's own default is
# nothing, an empty text, or computed from the machine: no value to show.
# One line each: why it is not a value.
DEFAULT_IN_WORDS: Dict[Setting, Tuple[str, str]] = {
    (
        "printer",
        "display_name",
    ): ("not set", "the getter gives None: no name is shown"),
    (
        "https",
        "certificate",
    ): ("not set", "None: Meepearl makes a certificate of its own"),
    ("https", "key"): ("not set", "None: goes with certificate"),
    ("printer", "address"): ("not set", "empty: only a network link has one"),
    ("internet", "public_name"): ("not set", "None: Meepearl has no name of its own"),
    (
        "sdcp",
        "machine_name",
    ): (
        "the printer's name, or Meepearl",
        "computed: the getter falls back on printer display_name, then Meepearl",
    ),
    (
        "sdcp",
        "firmware_version",
    ): ("empty: read from the printer", "'' means read from the printer"),
    (
        "sdcp",
        "resolution",
    ): ("empty: taken from a sliced file", "'' means derived from a file"),
    (
        "sdcp",
        "xyz_size",
    ): ("empty: taken from a sliced file", "'' means derived from a file"),
    (
        "sdcp",
        "internal_machine_name",
    ): ("empty: not sent", "'' means the field is not sent"),
    (
        "sdcp",
        "mainboard_id",
    ): (
        "not set: made from the computer",
        "None: identity.py derives it from the machine-id",
    ),
    (
        "sdcp",
        "history_path",
    ): (
        "not set: kept in the state folder",
        "None: the service keeps it in the state directory",
    ),
    ("resin", "price_per_litre"): (
        "not set: no cost is shown",
        "None: without a price no cost is made up",
    ),
    ("resin", "price_per_kg"): (
        "not set: no cost is shown",
        "None: without a price no cost is made up",
    ),
    ("resin", "currency"): (
        "not set: taken from the system locale",
        "it depends on the computer: none where its locale names no country",
    ),
}
# The same words on the French page (the setting and the value are not
# translated: only what says there is no value).
DEFAULT_IN_WORDS_FR: Dict[Setting, str] = {
    ("printer", "address"): "non défini",
    ("printer", "display_name"): "non défini",
    ("https", "certificate"): "non défini",
    ("https", "key"): "non défini",
    ("internet", "public_name"): "non défini",
    ("sdcp", "machine_name"): "le nom de l'imprimante, ou Meepearl",
    ("sdcp", "firmware_version"): "vide\u00a0: lue sur l'imprimante",
    ("sdcp", "resolution"): "vide\u00a0: tirée d'un fichier tranché",
    ("sdcp", "xyz_size"): "vide\u00a0: tiré d'un fichier tranché",
    ("sdcp", "internal_machine_name"): "vide\u00a0: non envoyé",
    ("sdcp", "mainboard_id"): "non défini\u00a0: fabriqué à partir du Raspberry Pi",
    ("sdcp", "history_path"): "non défini\u00a0: gardé dans le dossier d'état",
    ("resin", "price_per_litre"): "non défini\u00a0: aucun coût n'est montré",
    ("resin", "price_per_kg"): "non défini\u00a0: aucun coût n'est montré",
    ("resin", "currency"): "non défini\u00a0: pris dans la locale du système",
}
# Getters that give a unit other than the one the file is written in: what
# the page shows is the file's.
FILE_UNIT: Dict[Setting, Callable[[Any], Any]] = {
    # get_max_upload_bytes gives bytes; the key is in megabytes
    ("http", "max_upload_size_mb"): lambda value: value
    // (1024 * 1024),
}
BANNED = (
    "vulnerab",
    "exploit",
    "flaw",
    "weakness",
    "bug",
    "was fixed",
    "fixed in",
)


# -- reading the code --------------------------------------------------------


class Collected:
    """What the text of config.py reads: ``reads`` by getter, the rest."""

    def __init__(self) -> None:
        self.reads: Dict[str, Set[Setting]] = {}
        self.page_keys: Dict[str, Set[str]] = {}
        self.problems: List[str] = []
        self.getters: List[str] = []
        self.touching: Set[str] = set()


def _is_root(node: ast.AST, roots: Set[str]) -> bool:
    if isinstance(node, ast.Name):
        return node.id in roots
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_get_config"
    )


def _literal(node: ast.AST) -> Optional[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _get_of(node: ast.AST) -> Optional[ast.expr]:
    """The expression a ``X.get(...)`` call is made on, else None."""
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "get"
        and node.args
    ):
        return node.func.value
    return None


def _first_literal(call: ast.AST) -> Optional[str]:
    """The literal first argument of a call, else None."""
    if isinstance(call, ast.Call) and call.args:
        return _literal(call.args[0])
    return None


def _names_in(node: ast.AST) -> Set[str]:
    return {one.id for one in ast.walk(node) if isinstance(one, ast.Name)}


def collect(source: str) -> Collected:
    """Find the settings a text like config.py reads, and what it cannot follow.

    A setting is read when the table of the file (``_get_config()``) or one
    of its sections is asked for a key with a literal name: ``.get("key")``,
    ``["key"]`` or ``"key" in``. A section is a variable set from
    ``_get_config().get("name")`` and used as a table, or a function that
    returns such a variable. A key given by a parameter (``_networks``) is
    followed to the calls that pass a literal. Whatever else is done with a
    table is written in ``problems``.
    """
    tree = ast.parse(source)
    functions = {
        one.name: one
        for one in ast.walk(tree)
        if isinstance(one, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    result: Collected = Collected()
    result.getters = sorted(name for name in functions if name.startswith("get_"))

    # Functions that return a section: `_https()` and the like.
    helpers: Dict[str, str] = {}
    name: str
    for name, function in functions.items():
        if name == "_get_config":
            continue
        roots: Set[str] = {
            target.id
            for one in ast.walk(function)
            if isinstance(one, ast.Assign) and _is_root(one.value, set())
            for target in one.targets
            if isinstance(target, ast.Name)
        }
        for one in ast.walk(function):
            if not isinstance(one, ast.Assign) or len(one.targets) != 1:
                continue
            target = one.targets[0]
            on = _get_of(one.value)
            section = _first_literal(one.value) if on is not None else None
            if (
                isinstance(target, ast.Name)
                and on is not None
                and section
                and _is_root(on, roots)
            ):
                returned: Set[str] = set()
                for ret in ast.walk(function):
                    if isinstance(ret, ast.Return) and ret.value is not None:
                        # the table itself: `return t`, `return t if ... else {}`
                        shown = ret.value
                        for part in (
                            [shown.body, shown.orelse]
                            if isinstance(shown, ast.IfExp)
                            else [shown]
                        ):
                            if isinstance(part, ast.Name):
                                returned.add(part.id)
                if target.id in returned:
                    helpers[name] = section

    direct: Dict[str, Set[Setting]] = {}
    parametrized: Dict[str, Tuple[str, int]] = {}
    calls: Dict[str, Set[str]] = {}
    passes: List[Tuple[str, str, int, ast.Call]] = []

    for name, function in functions.items():
        if name == "_get_config":
            continue
        if any(
            isinstance(one, ast.Name) and one.id in ("_get_config", "overrides")
            for one in ast.walk(function)
        ) or any(
            isinstance(one, ast.Name) and one.id in helpers
            for one in ast.walk(function)
        ):
            result.touching.add(name)
        if name in READS_BUT_IS_NOT_A_GETTER:
            continue
        found: Set[Setting] = set()
        direct[name] = found
        parents = {
            id(child): parent
            for parent in ast.walk(function)
            for child in ast.iter_child_nodes(parent)
        }
        calls[name] = {
            node.func.id
            for node in ast.walk(function)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in functions
        }
        params: List[str] = [argument.arg for argument in function.args.args]
        roots = set()
        for one in ast.walk(function):
            if isinstance(one, ast.Assign) and _is_root(one.value, set()):
                roots |= {t.id for t in one.targets if isinstance(t, ast.Name)}
        # variables set from a section: name -> section
        sections: Dict[str, str] = {}
        section_calls: Set[int] = set()
        for one in ast.walk(function):
            if (
                isinstance(one, ast.Assign)
                and len(one.targets) == 1
                and isinstance(one.targets[0], ast.Name)
            ):
                on = _get_of(one.value)
                key = _first_literal(one.value) if on is not None else None
                if on is not None and key and _is_root(on, roots):
                    sections[cast(ast.Name, one.targets[0]).id] = key
                    section_calls.add(id(one.value))

        def section_of(node: ast.AST) -> Optional[str]:
            if isinstance(node, ast.Name):
                return sections.get(node.id)
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in helpers
            ):
                return helpers[node.func.id]
            return None

        used_as_table: Set[str] = set()
        # (variable, problem): a variable only counts where it is a table
        maybe: List[Tuple[Optional[str], str]] = []

        def read(table: ast.AST, key_node: ast.AST, where: ast.AST) -> None:
            """A key asked of the root or of a section."""
            key = _literal(key_node)
            on_root = _is_root(table, roots)
            section = None if on_root else section_of(table)
            if not on_root and section is None:
                return
            if isinstance(table, ast.Name) and section:
                used_as_table.add(table.id)
            if key is not None:
                found.add((section, key))
            elif isinstance(key_node, ast.Name) and key_node.id in params:
                parametrized[name] = (section or "", params.index(key_node.id))
            else:
                result.problems.append(
                    f"{name}: a key that is not a name in the text "
                    f"(line {getattr(where, 'lineno', '?')})"
                )

        for node in ast.walk(function):
            on = _get_of(node)
            if on is not None and id(node) not in section_calls:
                read(on, node.args[0], node)  # type: ignore
                chained = parents.get(id(node))
                if _is_root(on, roots) and isinstance(
                    chained, (ast.Attribute, ast.Subscript)
                ):
                    result.problems.append(
                        f"{name}: a key of the settings is read as a table "
                        f"(line {cast(ast.Call, node).lineno})"
                    )
            if isinstance(node, ast.Subscript):
                read(node.value, node.slice, node)
            if (
                isinstance(node, ast.Compare)
                and len(node.ops) == 1
                and isinstance(node.ops[0], ast.In)
            ):
                read(node.comparators[0], node.left, node)
            # The page's changes: `overrides.get("name")`
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "get"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "overrides"
            ):
                page_key = _literal(node.args[0])
                if page_key is None:
                    result.problems.append(f"{name}: overrides read by a computed key")
                else:
                    result.page_keys.setdefault(name, set()).add(page_key)
            if isinstance(node, ast.Subscript) and (
                isinstance(node.value, ast.Name) and node.value.id == "overrides"
            ):
                page_key = _literal(node.slice)
                if page_key is None:
                    result.problems.append(f"{name}: overrides read by a computed key")
                else:
                    result.page_keys.setdefault(name, set()).add(page_key)
            # A table passed on, or asked something other than a key.
            if isinstance(node, ast.Attribute) and node.attr != "get":
                if _is_root(node.value, roots) or section_of(node.value):
                    maybe.append(
                        (
                            getattr(node.value, "id", None),
                            f"{name}: .{node.attr} on a table of the settings",
                        )
                    )
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in functions:
                    passes.append((name, node.func.id, len(node.args), node))
                if cast(ast.Name, node.func).id != "isinstance":
                    for argument in node.args:
                        if _is_root(argument, roots) or section_of(argument):
                            maybe.append(
                                (
                                    getattr(argument, "id", None),
                                    f"{name}: a table of the settings is "
                                    f"passed to {cast(ast.Name, node.func).id}()",
                                )
                            )
        for variable, problem in maybe:
            if variable is None or variable in roots or variable in used_as_table:
                result.problems.append(problem)
        # A section variable that is never asked for a key is a key itself:
        # `level = _get_config().get("log_level", "INFO")`.
        for one in ast.walk(function):
            if (
                isinstance(one, ast.Assign)
                and id(one.value) in section_calls
                and len(one.targets) == 1
                and isinstance(one.targets[0], ast.Name)
            ):
                variable = cast(ast.Name, one.targets[0]).id
                if variable not in used_as_table and name not in helpers:
                    found.add((None, sections[variable]))

    # A call that gives a literal to a function that reads a key by parameter.
    for caller, callee, _, call in passes:
        if callee in parametrized:
            section, index = parametrized[callee]
            if index >= len(call.args):
                result.problems.append(f"{caller}: {callee}() called without its key")
                continue
            key = _literal(call.args[index])
            if key is None:
                result.problems.append(
                    f"{caller}: {callee}() called with a computed key"
                )
            else:
                direct[caller].add((section or None, key))

    def reach(name: str, seen: Set[str]) -> Set[Setting]:
        if name in seen:
            return set()
        seen.add(name)
        total = set(direct.get(name, set()))
        for other in calls.get(name, set()):
            # another getter is a call, not a read of its own
            if other.startswith("_") and other in direct:
                total |= reach(other, seen)
        return total

    for getter in result.getters:
        result.reads[getter] = reach(getter, set())
    return result


COLLECTED: Collected = collect(CONFIG_SOURCE)


def _all_settings(collected: Collected) -> Dict[Setting, List[str]]:
    """Each setting of the file, with the getters that read it."""
    settings: Dict[Setting, List[str]] = {}
    for getter, found in collected.reads.items():
        for one in sorted(found, key=lambda pair: (pair[0] or "", pair[1])):
            settings.setdefault(one, []).append(getter)
    return settings


# -- the defaults, from the getters ------------------------------------------


def _render(value: Any) -> str:
    """A value as the TOML file writes it."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, pathlib.Path):
        return _render(str(value))
    if isinstance(value, str):
        return '"' + value + '"'
    if isinstance(value, list):
        return "[" + ", ".join(_render(one) for one in value) + "]"
    raise AssertionError(f"no way to show {value!r}")


def _defaults(
    settings: Dict[Setting, List[str]],
) -> Dict[Setting, Any]:
    """What each getter gives with an empty configuration; one value each."""
    home = tempfile.mkdtemp()
    with patch.dict(os.environ, {"HOME": home}), patch.object(
        config, "_get_config", return_value={}
    ), patch.object(config, "overrides", {}), patch.object(
        # Not that of the computer the tests run on.
        config,
        "_locale_territory",
        return_value=None,
    ):
        out: Dict[Setting, Any] = {}
        for setting, getters in settings.items():
            given = [getattr(config, getter)() for getter in getters]
            if setting in FILE_UNIT:
                given = [FILE_UNIT[setting](one) for one in given]
            rendered = {repr(one) for one in given}
            assert len(rendered) == 1, (setting, getters, given)
            out[setting] = given[0]
    assert os.listdir(home) == [], "the defaults made something under HOME"
    os.rmdir(home)
    return out


# -- reading the page -------------------------------------------------------

NAME: re.Pattern[str] = re.compile(r"^``(?:\[(\w+)\] )?(\w+)``$")


class Entry:
    def __init__(
        self, section: Optional[str], key: str, default: str, text: str
    ) -> None:
        self.section: Optional[str] = section
        self.key: str = key
        self.default: str = default
        self.text: str = text


def _rows(text: str, header: str = "Setting") -> List[List[str]]:
    """The rows of the ``list-table`` whose first header is *header*."""
    rows: List[List[str]] = []
    inside = False
    current: Optional[List[str]] = None
    for line in text.splitlines():
        if line.startswith(".. list-table::"):
            inside = False
            current = None
        if line.startswith("   * - "):
            cells = [line.removeprefix("   * - ")]
            if cells[0] == header:
                inside = True
            if inside:
                current = cells
                rows.append(current)
            else:
                current = None
        elif inside and current is not None and line.startswith("     - "):
            current.append(line.removeprefix("     - "))
        elif inside and current is not None and line.startswith("       "):
            current[-1] += " " + line.strip()
        elif line.strip() and not line.startswith(" "):
            current = None
            inside = False
    return [row for row in rows if row[0] != header]


def _entries(text: str, header: str = "Setting") -> List[Entry]:
    found = []
    for row in _rows(text, header):
        assert len(row) == 3, f"an entry is Setting, Default, What it does: {row}"
        match = NAME.match(row[0])
        assert match, f"cannot read the name of an entry: {row[0]!r}"
        found.append(Entry(match.group(1), match.group(2), row[1], row[2]))
    return found


def _plain(cell: str) -> str:
    return re.sub(r"^``(.*)``$", r"\1", cell)


def _shipped() -> Dict[Setting, Any]:
    loaded = toml.loads(SHIPPED.read_text())
    out: Dict[Setting, Any] = {}
    for key, value in loaded.items():
        if isinstance(value, dict):
            for inner, inner_value in value.items():
                out[(key, inner)] = inner_value
        else:
            out[(None, key)] = value
    return out


def _shipped_section_order() -> List[Optional[str]]:
    order: List[Optional[str]] = [None]
    for line in SHIPPED.read_text().splitlines():
        match = re.match(r"^\[(\w+)\]\s*$", line)
        if match and match.group(1) not in order:
            order.append(match.group(1))
    return order


def _name(setting: Setting) -> str:
    return f"[{setting[0]}] {setting[1]}" if setting[0] else setting[1]


class SourceCollectorTest(TestCase):
    """What the collector understands, and what it refuses to guess."""

    def test_every_getter_yields_a_setting_or_is_named_as_one_that_does_not(
        self,
    ) -> None:
        silent = [
            getter
            for getter in COLLECTED.getters
            if not COLLECTED.reads[getter] and not COLLECTED.page_keys.get(getter)
        ]
        expect(sorted(silent)).to_equal(sorted(GETTERS_THAT_READ_NO_SETTING))

    def test_nothing_in_config_py_is_read_in_a_way_the_collector_cannot_follow(
        self,
    ) -> None:
        expect(COLLECTED.problems).to_equal([])

    def test_no_function_reads_the_settings_unseen(self) -> None:
        known = set(COLLECTED.getters) | {
            name for name in COLLECTED.touching if name.startswith("_")
        }
        unseen = sorted(COLLECTED.touching - known - set(READS_BUT_IS_NOT_A_GETTER))
        expect(unseen).to_equal([])
        for name in READS_BUT_IS_NOT_A_GETTER:
            expect((name, name in COLLECTED.touching)).to_equal((name, True))

    def test_a_chained_read_is_not_guessed(self) -> None:
        added = CONFIG_SOURCE.replace(
            "def get_http_host() -> str:\n",
            "def get_http_host() -> str:\n"
            '    _get_config().get("http", {}).get("new_key")\n',
        )
        expect(len(collect(added).problems)).to_equal(1)

    def test_a_new_literal_key_is_found_in_a_copy_of_the_text(self) -> None:
        added = CONFIG_SOURCE.replace(
            'http_config.get("host", default_host)',
            'http_config.get("host", default_host) + http_config.get("new_key", "")',
        )
        before = _all_settings(COLLECTED)
        after = _all_settings(collect(added))
        expect(sorted(set(after) - set(before))).to_equal([("http", "new_key")])

    def test_a_new_getter_that_reads_nothing_is_found(self) -> None:
        added = CONFIG_SOURCE + "\n\ndef get_new() -> int:\n    return 1\n"
        found = collect(added)
        silent = [g for g in found.getters if not found.reads[g]]
        expect("get_new" in silent).to_equal(True)

    def test_a_key_that_is_computed_is_not_guessed(self) -> None:
        added = CONFIG_SOURCE + (
            "\n\ndef get_new() -> int:\n"
            '    name = "a" + "b"\n'
            "    return _get_config().get(name)\n"
        )
        expect(len(collect(added).problems)).to_equal(1)

    def test_a_whole_table_handed_on_is_not_guessed(self) -> None:
        added = CONFIG_SOURCE + (
            "\n\ndef get_new() -> int:\n" "    return len(_get_config())\n"
        )
        expect(len(collect(added).problems)).to_equal(1)

    def test_the_collector_finds_what_is_known_to_be_there(self) -> None:
        found = set(_all_settings(COLLECTED))
        for known in (
            (None, "files_directory"),
            (None, "log_level"),
            ("http", "port"),
            ("https", "certificate"),
            ("internet", "local_networks"),
            ("sdcp", "history_path"),
        ):
            expect((known, known in found)).to_equal((known, True))


class DefaultsTest(TestCase):
    def test_the_defaults_are_asked_of_the_getters_and_made_nothing_of(self) -> None:
        defaults = _defaults(_all_settings(COLLECTED))
        expect(defaults[("http", "port")]).to_equal(5050)
        expect(defaults[("https", "enabled")]).to_equal(True)
        expect(defaults[("sdcp", "poll_interval_secs")]).to_equal(3.0)

    def test_what_is_said_in_words_is_not_a_value_of_the_getter(self) -> None:
        defaults = _defaults(_all_settings(COLLECTED))
        for setting in DEFAULT_IN_WORDS:
            expect((setting, setting in defaults)).to_equal((setting, True))
            expect((setting, defaults[setting] in (None, "", "Meepearl"))).to_equal(
                (setting, True)
            )
        # and what is a value is not said in words
        for setting, value in defaults.items():
            if value is None or value == "":
                expect((setting, setting in DEFAULT_IN_WORDS)).to_equal((setting, True))


class PageChecks:
    """What holds of the page in each language; a subclass says which page."""

    path: pathlib.Path = PAGE
    # pyre-ignore[13]: pyre does not see a mixin's setUp as a constructor
    text: str
    # pyre-ignore[13]: pyre does not see a mixin's setUp as a constructor
    entries: List[Entry]
    # pyre-ignore[13]: pyre does not see a mixin's setUp as a constructor
    found: Dict[Setting, List[str]]
    # pyre-ignore[13]: pyre does not see a mixin's setUp as a constructor
    defaults: Dict[Setting, Any]
    header = "Setting"
    shipped_says = "The file Meepearl installs sets"

    def in_words(self, setting: Setting) -> str:
        return DEFAULT_IN_WORDS[setting][0]

    def setUp(self) -> None:
        self.text = self.path.read_text()
        self.entries = _entries(self.text, self.header)
        self.found = _all_settings(COLLECTED)
        self.defaults = _defaults(self.found)

    def _by_setting(self) -> Dict[Setting, Entry]:
        by: Dict[Setting, Entry] = {}
        for entry in self.entries:
            setting = (entry.section, entry.key)
            assert setting not in by, f"{_name(setting)} has two entries"
            by[setting] = entry
        return by

    def test_every_setting_the_code_reads_has_one_entry(self) -> None:
        documented = {(e.section, e.key) for e in self.entries}
        expect(sorted(map(_name, set(self.found) - documented))).to_equal([])
        self._by_setting()

    def test_no_entry_documents_a_setting_the_code_does_not_read(self) -> None:
        documented = {(e.section, e.key) for e in self.entries}
        expect(sorted(map(_name, documented - set(self.found)))).to_equal([])

    def test_each_default_is_what_the_getter_gives(self) -> None:
        by = self._by_setting()
        for setting, value in self.defaults.items():
            shown = _plain(by[setting].default)
            if setting in DEFAULT_IN_WORDS:
                expect((setting, shown)).to_equal((setting, self.in_words(setting)))
            else:
                expect((setting, shown)).to_equal((setting, _render(value)))

    def test_every_entry_says_what_it_does(self) -> None:
        for entry in self.entries:
            expect((entry.key, len(entry.text.split()) >= 8)).to_equal(
                (entry.key, True)
            )

    def test_sections_come_in_the_order_of_the_shipped_file(self) -> None:
        seen: List[Optional[str]] = []
        for entry in self.entries:
            if entry.section not in seen:
                seen.append(entry.section)
        shipped = _shipped_section_order()
        expect(seen).to_equal(
            [one for one in shipped if one in seen]
            + [one for one in seen if one not in shipped]
        )
        # the entries of a section stay together
        for position, section in enumerate(seen):
            run = [e.section for e in self.entries]
            first = run.index(section)
            last = len(run) - 1 - run[::-1].index(section)
            between = set(run[first : last + 1])  # noqa: E203
            expect((section, between)).to_equal((section, {section}))

    def test_every_key_the_shipped_file_sets_is_documented(self) -> None:
        by = self._by_setting()
        for setting in _shipped():
            expect((_name(setting), setting in by)).to_equal((_name(setting), True))

    def test_the_page_says_where_the_shipped_file_differs_from_the_default(
        self,
    ) -> None:
        by = self._by_setting()
        for setting, value in _shipped().items():
            default = self.defaults[setting]
            differs = _render(value) != (
                _render(default) if default is not None else None
            )
            says = self.shipped_says in by[setting].text
            expect((_name(setting), says)).to_equal((_name(setting), differs))
            if differs:
                expect(
                    (_name(setting), f"``{_render(value)}``" in by[setting].text)
                ).to_equal((_name(setting), True))

    def test_commented_examples_of_the_shipped_file_are_not_taken_for_settings(
        self,
    ) -> None:
        set_by_the_file = set(_shipped())
        commented = {
            ("printer", "display_name"),
            ("http", "allowed_hosts"),
            ("https", "port"),
            ("internet", "host_commands"),
        }
        expect(commented & set_by_the_file).to_equal(set())
        by = self._by_setting()
        for setting in commented:
            expect((self.shipped_says in by[setting].text)).to_equal(False)


class PageTest(PageChecks, TestCase):
    def test_the_page_says_where_the_files_are_and_how_they_are_merged(self) -> None:
        flat = _flat(self.text)
        for path in (
            config.PACKAGED_SETTINGS,
            config.DROP_INS,
            config.HERE_SETTINGS,
            config.HOME_SETTINGS,
            "sudo systemctl restart meepearl",
            "sudo nano /etc/meepearl/config.toml",
        ):
            expect((path, path in flat)).to_equal((path, True))
        for word in ("order of their names", "belong to root", "valid TOML"):
            expect((word, word in flat)).to_equal((word, True))

    def test_no_page_advises_a_port_under_1024(self) -> None:
        # Meepearl is given no right to listen below 1024: it stops, code 75.
        for page in sorted((ROOT / "docs").glob("**/*.rst")):
            ports = re.findall(r"^\s*port = (\d+)", page.read_text(), re.MULTILINE)
            expect((page.name, [one for one in ports if int(one) < 1024])).to_equal(
                (page.name, [])
            )
        expect(
            "1024 or above" in _flat((ROOT / "docs" / "https.rst").read_text())
        ).to_equal(True)

    def test_the_page_says_which_changes_wait_for_a_restart(self) -> None:
        tree = ast.parse(SETTINGS_SOURCE)
        waiting: List[str] = []
        pages: List[str] = []
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                if cast(ast.Name, node.targets[0]).id == "_READ_AT_START":
                    waiting = list(ast.literal_eval(node.value))
                if cast(ast.Name, node.targets[0]).id == "_SWITCHES":
                    pages = list(ast.literal_eval(node.value))
        expect(waiting).to_equal(["uvtools_enabled", "sdcp_enabled"])
        flat = _flat(self.text)
        others = {
            "printer_display_name",
            "printer_link",
            "printer_profile",
            "stir_before_print",
            "stir_after_hours",
        }
        for name in set(waiting) | set(pages) | others:
            expect((name, f"``{name}``" in flat)).to_equal((name, True))
        # the keys the getters read from the page are the page's own
        names = set().union(*COLLECTED.page_keys.values())
        expect(sorted(names)).to_equal(sorted(set(pages) | others))
        expect("go on with the old value" in flat).to_equal(True)

    def test_the_page_is_in_the_index_and_in_plain_words(self) -> None:
        expect("   configuration\n" in INDEX.read_text()).to_equal(True)
        lowered = self.text.lower()
        for word in BANNED:
            # at the start of a word: "debug" is a value of log_level
            expect((word, re.search(r"\b" + word, lowered) is not None)).to_equal(
                (word, False)
            )


class FrenchPageTest(PageChecks, TestCase):
    path: pathlib.Path = PAGE_FR
    header = "Réglage"
    shipped_says = "Le fichier qu'installe Meepearl règle"

    def in_words(self, setting: Setting) -> str:
        return DEFAULT_IN_WORDS_FR[setting]

    def test_the_french_page_has_the_entries_of_the_english_one_in_its_order(
        self,
    ) -> None:
        english = _entries(PAGE.read_text())
        expect(len(english) > 30).to_equal(True)
        expect([(e.section, e.key) for e in self.entries]).to_equal(
            [(e.section, e.key) for e in english]
        )

    def test_a_default_that_is_a_value_is_the_same_as_in_english(self) -> None:
        for french, english in zip(self.entries, _entries(PAGE.read_text())):
            if (french.section, french.key) not in DEFAULT_IN_WORDS:
                expect((french.key, french.default)).to_equal(
                    (english.key, english.default)
                )

    def test_what_the_entry_names_in_literals_is_the_same_as_in_english(
        self,
    ) -> None:
        def literals(cell: str) -> List[str]:
            return re.findall(r"``([^`]+)``", cell)

        for french, english in zip(self.entries, _entries(PAGE.read_text())):
            expect((french.key, literals(french.text))).to_equal(
                (english.key, literals(english.text))
            )
