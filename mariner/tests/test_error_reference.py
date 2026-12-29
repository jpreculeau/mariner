"""The page of error words (docs/errors.rst) holds to the server and to the page.

What an English reader sees when a request fails is decided in
frontend/src/lib/errors.ts (``errorText``) from an ``ApiError`` whose
``message`` is the answer's ``description`` (frontend/src/lib/api.ts,
``errorFrom``; the answer's ``title`` is kept but shown nowhere). In English:

* the server's own ``description`` is shown, for every code but those of
  ``NOT_WORDED_FOR_READERS``;
* the text of ``en.ts`` is shown for those, for ``network`` and for
  ``unknown``.

So the words of each row are taken from the Python sources, read as a syntax
tree (``ast``) and not as text: the sentences are built from several string
pieces, f-strings and conditions, which a regular expression cannot join
without guessing. The seven patterns of frontend/src/lib/i18n/codes.test.ts
are still run, as a cross-check that the tree misses no code they find.

Where a sentence has a part that changes (a file name, a number), the page
writes it in italics; only the words around it are held word for word.

Where codes are defined, found by grepping the whole of ``mariner/`` (not
the tests) for the patterns below and for ``get_code``:

* ``mariner/server/auth.py``, ``api.py``, ``app.py``, ``early.py``,
  ``https.py``, ``origin.py``, ``provenance.py``, ``refusals.py``,
  ``settings.py``, ``state.py``, ``passkeys.py``: answers of the web server;
* ``mariner/passwords.py``: ``PasswordNotAllowed``;
* ``mariner/exceptions.py``: ``get_code`` of the printer's failures;
* ``mariner/webauthn.py``: the reasons a browser's access key is refused,
  sent as ``passkey_<reason>`` (``auth.py``) for the functions that
  ``registered`` reaches (the others, ``wrong_signature`` and
  ``key_copied``, are only met when signing in, and are answered there as
  ``passkey_refused`` or ``passkey_copied``);
* ``frontend/src/lib/api.ts``: the codes the page makes itself
  (``upload_unanswered``, ``network``) and the 413 words of the web server.

``mariner/server/providers/sdcp`` answers slicers in SDCP's own numbers, not
with these codes; ``mariner/cli.py`` has none.
"""

import ast
import functools
import itertools
import pathlib
import re
from typing import Dict, List, Optional, Set, cast
from unittest import TestCase

from pyexpect import expect

from mariner.tests.test_certificate_docs import _flat

ROOT: pathlib.Path = pathlib.Path(__file__).parent.parent.parent
PAGE: pathlib.Path = ROOT / "docs" / "errors.rst"
PAGE_FR: pathlib.Path = ROOT / "docs" / "fr" / "errors.rst"
SITE = "https://jpreculeau.github.io/meepearl/"
INDEX: pathlib.Path = ROOT / "docs" / "index.rst"
I18N: pathlib.Path = ROOT / "frontend" / "src" / "lib" / "i18n"
ERRORS_TS: pathlib.Path = ROOT / "frontend" / "src" / "lib" / "errors.ts"
API_TS: pathlib.Path = ROOT / "frontend" / "src" / "lib" / "api.ts"
BANNED = (
    r"vulnerab",
    r"exploit",
    r"flaw",
    r"weakness",
    r"\bbug\b",
    r"was fixed",
    r"fixed in",
)
# The same patterns as codes.test.ts (serverCodes), in the same order.
PATTERNS = [
    r'"code":\s*"([a-z_]+)"',
    r'"code":\s*"([a-z_]+)" if [^\n]+ else "([a-z_]+)"',
    r'_refuse\(\s*"([a-z_]+)"',
    r'Refusal\(\s*"([a-z_]+)"',
    r'PasswordNotAllowed\(\s*"([a-z_]+)"',
    r'CannotMove\.\w+: \(\s*"([a-z_]+)"',
    r'Usage\.\w+: \(\s*"([a-z_]+)"',
]
# A part of a sentence that changes from one answer to the next.
VAR = "\x00"
# Said in the server's source, never answered: ``auth.py`` turns every reason
# a key is not known (``passkey_unknown``, ``passkey_wrong_user``) into
# ``passkey_refused`` (``_refuse_the_key``). test_the_codes_never_sent keeps
# this true.
NEVER_SENT = {"passkey_unknown", "passkey_wrong_user"}
# What the answer says for these is the words of an exception, not of a call.
FROM_EXCEPTION = {
    "print_in_progress": "PrintAlreadyRunning",
    "print_just_started": "PrintJustStarted",
}
# Other words of fr.ts the page shows for a code, besides ``error.<code>``:
# (prefix, key).
ALSO_SHOWN = {"wrong_password": [("signIn", "wrongEither")]}
# Said by the page with no code of the server's.
BY_THE_PAGE = {"network", "unknown"}


def _sources() -> List[pathlib.Path]:
    return sorted(
        path
        for path in (ROOT / "mariner").rglob("*.py")
        if not {"tests", "vendor"} & set(path.relative_to(ROOT).parts)
    )


# -- the server, read as a syntax tree ---------------------------------------


class _Module:
    def __init__(self, path: pathlib.Path) -> None:
        self.path = path
        self.tree: ast.Module = ast.parse(path.read_text())
        self.constants: Dict[str, str] = {}
        self.functions: Dict[str, ast.FunctionDef] = {}
        self.parent: Dict[ast.AST, ast.AST] = {}
        for node in ast.walk(self.tree):
            for child in ast.iter_child_nodes(node):
                self.parent[child] = node
        for node in self.tree.body:
            if isinstance(node, ast.FunctionDef):
                self.functions[node.name] = node
            if (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                # Sentences first, so a constant may be built of another.
                if isinstance(node.value, ast.Constant):
                    name = cast(ast.Name, node.targets[0]).id
                    self.constants[name] = str(cast(ast.Constant, node.value).value)
        for node in self.tree.body:
            if (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, (ast.JoinedStr, ast.BinOp))
            ):
                made = self.words(node.value)
                if len(made) == 1:
                    self.constants[cast(ast.Name, node.targets[0]).id] = made[0]

    def function_of(self, node: ast.AST) -> Optional[ast.FunctionDef]:
        while node in self.parent:
            node = self.parent[node]
            if isinstance(node, ast.FunctionDef):
                return node
        return None

    def given_as(self, function: ast.FunctionDef, name: str) -> List[str]:
        """What the calls of *function*, in this module, give for *name*."""
        names = [argument.arg for argument in function.args.args]
        if name not in names:
            return []
        given: List[str] = []
        for node in ast.walk(self.tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == function.name
            ):
                at = names.index(name)
                if at < len(node.args) and isinstance(node.args[at], ast.Constant):
                    given.append(str(cast(ast.Constant, node.args[at]).value))
                else:
                    return []
        return given

    def words(self, node: ast.AST) -> List[str]:
        """Every sentence *node* can make; VAR stands for a part that changes."""
        if isinstance(node, ast.Constant):
            return [str(node.value)]
        if isinstance(node, ast.JoinedStr):
            parts = [
                (
                    self.words(part)
                    if isinstance(part, ast.Constant)
                    else self._shown(part)
                )
                for part in node.values
            ]
            return ["".join(one) for one in itertools.product(*parts)]
        if isinstance(node, ast.FormattedValue):
            return self._shown(node)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return [
                left + right
                for left in self.words(node.left)
                for right in self.words(node.right)
            ]
        if isinstance(node, ast.IfExp):
            return self.words(node.body) + self.words(node.orelse)
        if isinstance(node, ast.Name) and node.id in self.constants:
            return [self.constants[node.id]]
        return [VAR]

    def _shown(self, part: ast.AST) -> List[str]:
        value = part.value if isinstance(part, ast.FormattedValue) else part
        if isinstance(value, ast.Name):
            if value.id in self.constants:
                return [self.constants[value.id]]
            function = self.function_of(part)
            if function is not None:
                given = self.given_as(function, value.id)
                if given:
                    return given
        return [VAR]


def _exception_words(modules: Dict[str, _Module]) -> Dict[str, List[str]]:
    """class -> what its ``get_description`` says."""
    found: Dict[str, List[str]] = {}
    for node in ast.walk(modules["exceptions.py"].tree):
        if isinstance(node, ast.ClassDef):
            for method in node.body:
                if isinstance(method, ast.FunctionDef) and (
                    method.name == "get_description"
                ):
                    for inside in ast.walk(method):
                        if isinstance(inside, ast.Return) and inside.value:
                            found[node.name] = modules["exceptions.py"].words(
                                cast(ast.expr, inside.value)
                            )
    return found


def _endings_of_a_file_in_use(api: _Module) -> List[str]:
    """How ``_abort_file_in_use`` ends its sentence: for an upload, or not."""
    function = api.functions["_abort_file_in_use"]
    for node in ast.walk(function):
        if isinstance(node, ast.AugAssign) and isinstance(node.value, ast.IfExp):
            return api.words(node.value)
    raise AssertionError("_abort_file_in_use no longer adds an ending")


def _reachable_from_registered(web: _Module) -> Set[str]:
    reached: Set[str] = set()
    todo = ["registered"]
    while todo:
        name = todo.pop()
        if name in reached or name not in web.functions:
            continue
        reached.add(name)
        for node in ast.walk(web.functions[name]):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                todo.append(node.func.id)
    return reached


@functools.lru_cache(maxsize=None)
def server_answers() -> Dict[str, Set[str]]:
    """code -> every sentence the server can answer with (VAR: a changing part)."""
    modules = {path.name: _Module(path) for path in _sources()}
    exceptions = _exception_words(modules)
    answers: Dict[str, Set[str]] = {}

    def add(code: str, words: List[str]) -> None:
        answers.setdefault(code, set()).update(words)

    endings = _endings_of_a_file_in_use(modules["api.py"])
    for module in modules.values():
        for node in ast.walk(module.tree):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", None) or getattr(
                    node.func, "attr", None
                )
                args = node.args
                if (
                    name in ("_refuse", "Refusal")
                    and len(args) >= 3
                    and isinstance(args[0], ast.Constant)
                ):
                    add(cast(ast.Constant, args[0]).value, module.words(args[2]))
                if (
                    name in ("PasswordNotAllowed", "Refused")
                    and module.path.name in ("passwords.py", "passkeys.py")
                    and len(args) >= 2
                    and isinstance(args[0], ast.Constant)
                ):
                    add(cast(ast.Constant, args[0]).value, module.words(args[1]))
                if name == "local_only" and isinstance(node.func, ast.Attribute):
                    # Asked by another module, in the words of provenance.py.
                    told = modules["provenance.py"].functions["local_only"]
                    for inside in ast.walk(told):
                        if isinstance(inside, ast.JoinedStr):
                            sentence = "".join(
                                module.words(
                                    part if isinstance(part, ast.Constant) else args[0]
                                )[0]
                                for part in inside.values
                            )
                            add("local_network_only", [sentence])
            if isinstance(node, ast.Dict):
                keys = {
                    key.value: value
                    for key, value in zip(node.keys, node.values)
                    if isinstance(key, ast.Constant)
                }
                if "code" in keys and "description" in keys:
                    code = keys["code"]
                    codes = (
                        [code.value]
                        if isinstance(code, ast.Constant)
                        else (
                            [
                                cast(ast.Constant, code.body).value,
                                cast(ast.Constant, code.orelse).value,
                            ]
                            if isinstance(code, ast.IfExp)
                            else []
                        )
                    )
                    for one in codes:
                        words = module.words(keys["description"])
                        if one in FROM_EXCEPTION:
                            words = exceptions[FROM_EXCEPTION[one]]
                        add(one, words)
                for key, value in zip(node.keys, node.values):
                    if (
                        isinstance(key, ast.Attribute)
                        and isinstance(key.value, ast.Name)
                        and key.value.id == "CannotMove"
                        and isinstance(value, ast.Tuple)
                        and isinstance(value.elts[0], ast.Constant)
                    ):
                        add(
                            cast(ast.Constant, value.elts[0]).value,
                            module.words(value.elts[2]),
                        )
                for key, value in zip(node.keys, node.values):
                    if (
                        isinstance(key, ast.Attribute)
                        and isinstance(key.value, ast.Name)
                        and key.value.id == "Usage"
                        and isinstance(value, ast.Tuple)
                    ):
                        sentence = module.words(value.elts[2])[0]
                        sentence = sentence.replace("{name}", VAR)
                        add(
                            value.elts[0].value,  # type: ignore[attr-defined]
                            [sentence + ending for ending in endings],
                        )
    # What a printer's failure is called, when it is not left to the default.
    for node in ast.walk(modules["exceptions.py"].tree):
        if isinstance(node, ast.FunctionDef) and node.name == "get_code":
            for inside in ast.walk(node):
                if isinstance(inside, ast.Return) and isinstance(
                    inside.value, ast.Constant
                ):
                    answers.setdefault(inside.value.value, set())
    # The reasons an access key is refused when it is made.
    web = modules["webauthn.py"]
    for name in _reachable_from_registered(web):
        for node in ast.walk(web.functions[name]):
            if (
                isinstance(node, ast.Call)
                and getattr(node.func, "id", None) == "Refused"
                and isinstance(node.args[0], ast.Constant)
                and node.args[0].value
            ):
                answers.setdefault(f"passkey_{node.args[0].value}", set())
    # _malformed and _not_supported make their Refused with a constant too.
    return answers


def server_codes() -> Set[str]:
    return set(server_answers()) - NEVER_SENT


def codes_by_pattern() -> Set[str]:
    found: Set[str] = set()
    for source in _sources():
        text = source.read_text()
        for pattern in PATTERNS:
            for match in re.finditer(pattern, text):
                found.update(one for one in match.groups() if one)
    return found


# -- what the page says itself ------------------------------------------------


def _unescape_ts(text: str) -> str:
    """A TypeScript string as it reads: ``\\u00a0`` is a no-break space."""
    return re.sub(
        r"\\(u[0-9a-fA-F]{4}|.)",
        lambda found: (
            chr(int(found.group(1)[1:], 16))
            if len(found.group(1)) == 5
            else found.group(1)
        ),
        text,
    )


def catalogue(name: str, prefix: str = "error") -> Dict[str, str]:
    text = (I18N / name).read_text()
    found = {}
    for match in re.finditer(
        rf"^  \"{prefix}\.(\w+)\":\s*"
        r"((?:(?:\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')\s*)+),?$",
        text,
        re.MULTILINE,
    ):
        pieces = re.findall(
            r"\"((?:[^\"\\]|\\.)*)\"|'((?:[^'\\]|\\.)*)'", match.group(2)
        )
        found[match.group(1)] = "".join(
            _unescape_ts(double or single) for double, single in pieces
        )
    return found


def not_worded() -> Set[str]:
    text = ERRORS_TS.read_text()
    block = text.split("NOT_WORDED_FOR_READERS = new Set([", 1)[1].split("]);", 1)[0]
    return set(re.findall(r'"([a-z_]+)"', block))


def made_by_the_page() -> Dict[str, str]:
    """code -> the words, for the answers api.ts makes without the server."""
    text = API_TS.read_text()
    found = {}
    for match in re.finditer(
        r'new ApiError\(\s*\d+,\s*"((?:[^"\\]|\\.)*)"\s*,\s*"([a-z_]+)"', text
    ):
        found[match.group(2)] = match.group(1)
    return found


def with_blanks(words: str) -> str:
    return re.sub(r"\{\w+\}", VAR, words)


def words_of_the_reader(code: str) -> Set[str]:
    """What an English reader sees for *code*: the sentences, VAR for a blank."""
    en = catalogue("en.ts")
    if code in not_worded() or code in BY_THE_PAGE:
        return {with_blanks(en[code])}
    words = set(server_answers().get(code, set()))
    words.update(
        with_blanks(one) for key, one in made_by_the_page().items() if key == code
    )
    return words


def words_of_the_french_reader(code: str) -> Set[str]:
    """What a French reader sees for *code*: the text of fr.ts, VAR for a
    blank. The page words every code itself in French (``errorText`` shows
    the server's own words in English only), so there is no other source.
    From the Internet a wrong password is worded ``signIn.wrongEither``
    (``PasswordForm.tsx``), a second sentence the reader may meet."""
    words = {with_blanks(catalogue("fr.ts")[code])}
    for prefix, key in ALSO_SHOWN.get(code, []):
        words.add(with_blanks(catalogue("fr.ts", prefix)[key]))
    return words


# -- the page ------------------------------------------------------------------

_ITALIC: re.Pattern[str] = re.compile(r"(?<![\\*])\*(?=\S)(.+?)(?<=[^\s\\])\*(?!\*)")


def page_rows(page: pathlib.Path = PAGE) -> Dict[str, List[str]]:
    """code -> the paragraphs of its words, as written (italics kept)."""
    found: Dict[str, List[str]] = {}
    for block in re.split(r"^   \* - ", page.read_text(), flags=re.MULTILINE)[1:]:
        cells = block.split("\n     - ")
        if len(cells) >= 2 and re.fullmatch(r"``[a-z_]+``", cells[1].strip()):
            lines = [
                line[7:] if line.startswith("       ") else line
                for line in cells[0].split("\n")
            ]
            paragraphs = [
                _squash(one)
                for one in re.split(r"\n\s*\n", "\n".join(lines))
                if one.strip()
            ]
            found[cells[1].strip().strip("`")] = paragraphs
    return found


def page_what_to_do(page: pathlib.Path = PAGE) -> Dict[str, str]:
    found = {}
    for block in re.split(r"^   \* - ", page.read_text(), flags=re.MULTILINE)[1:]:
        cells = block.split("\n     - ")
        if len(cells) >= 3 and re.fullmatch(r"``[a-z_]+``", cells[1].strip()):
            found[cells[1].strip().strip("`")] = _flat(cells[2])
    return found


def _unescape(text: str) -> str:
    return re.sub(r"\\(.)", r"\1", text)


def _squash(text: str) -> str:
    """The line breaks and runs of spaces of the source made one space. The
    no-break spaces of French typography stay: they are part of the words."""
    return re.sub(r"[ \t\r\n]+", " ", text).strip()


def _matches(paragraph: str, sentence: str) -> bool:
    """Whether the page's paragraph says *sentence*: word for word but for the
    italics, which stand for what changes."""
    pieces = _ITALIC.split(paragraph)
    # split() with one group alternates fixed text and italics
    fixed = pieces[0::2]
    pattern = ".+?".join(re.escape(_squash(_unescape(one))) for one in fixed)
    return re.fullmatch(pattern, _squash(sentence), re.DOTALL) is not None


def _italics(paragraph: str) -> int:
    return len(_ITALIC.split(paragraph)) // 2


def _problems_of(
    code: str, paragraphs: List[str], sentences: Optional[Set[str]] = None
) -> List[str]:
    if sentences is None:
        sentences = words_of_the_reader(code)
    problems = []
    for paragraph in paragraphs:
        same = [one for one in sentences if _matches(paragraph, one)]
        if not same:
            problems.append(f"not the words of the server: {paragraph!r}")
        elif _italics(paragraph) > max(one.count(VAR) for one in same):
            problems.append(f"an italic part where nothing changes: {paragraph!r}")
    for sentence in sorted(sentences):
        if not any(_matches(paragraph, sentence) for paragraph in paragraphs):
            problems.append(f"not said by the page: {sentence!r}")
    return problems


class ErrorReferenceTest(TestCase):
    def test_what_is_collected_is_found(self) -> None:
        # Else the others would pass by finding nothing.
        expect(len(server_codes()) > 55).to_equal(True)
        expect(len(catalogue("en.ts")) > 70).to_equal(True)
        for known in ("wrong_password", "file_in_use", "printer_busy"):
            expect(known in server_codes()).to_equal(True)
        expect(not_worded() >= {"printer_error", "internal_error"}).to_equal(True)

    def test_the_tree_misses_no_code_the_patterns_of_the_interface_find(self) -> None:
        expect(("missed", sorted(codes_by_pattern() - set(server_answers())))).to_equal(
            ("missed", [])
        )

    def test_the_codes_never_sent_are_not_answered(self) -> None:
        text = (ROOT / "mariner" / "server" / "auth.py").read_text()
        for code in NEVER_SENT:
            expect((code, f'_refuse(\n            "{code}"' in text)).to_equal(
                (code, False)
            )
            expect((code, f'"code": "{code}"' in text)).to_equal((code, False))

    def test_every_code_the_server_can_send_is_on_the_page(self) -> None:
        wanted = server_codes() | made_by_the_page().keys() & set(catalogue("en.ts"))
        wanted |= BY_THE_PAGE
        expect(("missing", sorted(wanted - set(page_rows())))).to_equal(("missing", []))

    def test_the_page_has_no_code_the_server_cannot_send(self) -> None:
        possible = server_codes() | BY_THE_PAGE | made_by_the_page().keys()
        expect(("unknown", sorted(set(page_rows()) - possible))).to_equal(
            ("unknown", [])
        )

    def test_a_row_says_the_words_the_server_sends(self) -> None:
        for code, paragraphs in sorted(page_rows().items()):
            if code in not_worded() or code in BY_THE_PAGE:
                continue
            expect((code, _problems_of(code, paragraphs))).to_equal((code, []))

    def test_a_row_not_worded_by_the_server_says_the_words_of_en_ts(self) -> None:
        shown = 0
        for code, paragraphs in sorted(page_rows().items()):
            if code not in not_worded() and code not in BY_THE_PAGE:
                continue
            shown += 1
            expect((code, _problems_of(code, paragraphs))).to_equal((code, []))
        # Those of the list the server can send, and network and unknown.
        expect(shown).to_equal(len(not_worded() & server_codes()) + len(BY_THE_PAGE))

    def test_the_codes_not_worded_for_readers_are_all_on_the_page(self) -> None:
        expect(("absent", sorted(not_worded() - set(page_rows())))).to_equal(
            ("absent", [])
        )
        expect(not_worded() <= server_codes()).to_equal(True)

    def test_network_and_unknown_say_what_en_ts_says(self) -> None:
        en = catalogue("en.ts")
        page = " ".join(PAGE.read_text().split())
        for code in sorted(BY_THE_PAGE):
            for piece in with_blanks(en[code]).split(VAR):
                expect(
                    (code, _flat(_unescape_all(piece)) in _flat(_unescape_all(page)))
                ).to_equal((code, True))

    def test_every_code_has_french_words_too(self) -> None:
        en, fr = catalogue("en.ts"), catalogue("fr.ts")
        on_the_page = set(page_rows())
        expect(("not in fr.ts", sorted(on_the_page - set(fr)))).to_equal(
            ("not in fr.ts", [])
        )
        expect(("parity", sorted(set(en) ^ set(fr)))).to_equal(("parity", []))

    def test_every_row_says_what_to_do(self) -> None:
        for code, what in sorted(page_what_to_do().items()):
            expect((code, len(what) > 12)).to_equal((code, True))
            expect((code, ":doc:`" in what or ":ref:`" in what)).to_equal((code, True))

    def test_the_french_page_has_the_codes_of_the_english_page_in_its_order(
        self,
    ) -> None:
        expect(len(page_rows()) > 60).to_equal(True)
        expect(list(page_rows(PAGE_FR))).to_equal(list(page_rows()))

    def test_a_french_row_says_the_words_of_fr_ts(self) -> None:
        for code, paragraphs in sorted(page_rows(PAGE_FR).items()):
            problems = _problems_of(code, paragraphs, words_of_the_french_reader(code))
            expect((code, problems)).to_equal((code, []))

    def test_a_french_row_says_what_to_do_and_names_what_the_english_one_names(
        self,
    ) -> None:
        english, french = page_what_to_do(), page_what_to_do(PAGE_FR)
        expect(sorted(french)).to_equal(sorted(english))
        for code, what in sorted(french.items()):
            expect((code, len(what) > 12)).to_equal((code, True))
            expect(
                (code, ":doc:`" in what or ":ref:`" in what or SITE in what)
            ).to_equal((code, True))
            # the commands, settings and files are written as they are
            expect((code, re.findall(r"``([^`]+)``", what))).to_equal(
                (code, re.findall(r"``([^`]+)``", english[code]))
            )

    def test_the_page_is_in_the_index_after_commands(self) -> None:
        index = INDEX.read_text()
        expect("   commands\n   errors\n" in index).to_equal(True)

    def test_the_prose_is_in_plain_words(self) -> None:
        text = PAGE.read_text()
        # Without the words quoted from the server: its first two cells.
        kept = []
        for block in re.split(r"^   \* - ", text, flags=re.MULTILINE):
            cells = block.split("\n     - ")
            kept.append(" ".join(cells[2:]) if len(cells) > 2 else cells[0])
        prose = _flat(" ".join(kept)).lower()
        for word in BANNED:
            expect((word, re.search(word, prose) is not None)).to_equal((word, False))


def _unescape_all(text: str) -> str:
    return _ITALIC.sub(lambda found: found.group(1), _unescape(text))
