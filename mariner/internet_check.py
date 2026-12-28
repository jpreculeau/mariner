"""``mariner check-internet``: what can be seen from this computer of the way
Meepearl is open to the Internet, and what is left to do. Read-only.

Standard library only, and not the web application: this is run by whoever has
the computer in hand, and must not depend on it loading.

Every outside thing is given to the checks (see ``Surroundings``): the
resolver, the connection, the TLS handshake, the commands, the clock, the
folder and the reading of the journal of sign-ins. The real ones are made
here, but only the command line puts them together (``mariner.cli``): the
tests give fakes.

Nothing is sent but the look-up of the public name, which the system's
resolver makes as for any name. The TLS connection goes to 127.0.0.1, and no
request is made to any service, the resolver aside.
Nothing is made or written, and the owner's e-mail address (kept with the
certificate) is never read.

Each line starts with one of three words: ``ok:``, ``to do:`` or
``cannot tell from here:``.
"""

import ipaddress
import socket
import ssl
import subprocess
import textwrap
from typing import (
    Any,
    Callable,
    Dict,
    List,
    NamedTuple,
    Optional,
    Tuple,
    Union,
)

OK = "ok:"
TODO = "to do:"
UNKNOWN = "cannot tell from here:"
WORDS: Tuple[str, str, str] = (OK, TODO, UNKNOWN)

LOCAL_HOST = "127.0.0.1"
_SHARED_BY_PROVIDERS: Union[ipaddress.IPv4Network, ipaddress.IPv6Network] = (
    ipaddress.ip_network("100.64.0.0/10")
)
# What mariner.server.journal calls KEPT_AS and _WRONG, said again here (a test
# keeps them equal): this module does not load the application. The journal is
# a JSON list of entries with "at" (seconds), "what", "from" (an address) and
# "internet" (a bool).
JOURNAL_KEPT_AS = "sign-ins"
WRONG_PASSWORD = "wrong_password"
# Shown as it is kept by the files of mariner.passwords, .totp and .webauthn:
# their constants are used by the command line, which names the files.
CERTIFICATE_DROP_IN = "50-certificate.toml"
RENEW_TIMER = "mariner3d-acme-renew.timer"
FIREWALL_SERVICE = "mariner3d-firewall.service"
FIREWALL_TRIAL = "mariner3d-firewall-undo.timer"
FIREWALL_TABLE = ("inet", "mariner3d")
FEWEST_DAYS_LEFT = 15
RECENT_SECS: int = 30 * 60
_DAY = 86400.0
_LONGEST_ADDRESS = 64


class Result(NamedTuple):
    """One check's answer: a status and one or two plain lines."""

    status: str
    lines: Tuple[str, ...]

    def render(self) -> List[str]:
        """The lines to print: the word first, the second line under it."""
        shown = [f"{self.status} {self.lines[0]}"]
        shown.extend("    " + line for line in self.lines[1:])
        return shown


class Handshake(NamedTuple):
    """What a TLS handshake showed: ``trusted``, ``untrusted`` (the
    certificate is not one the system's authorities vouch for, for that name)
    or ``unreachable`` (nothing could be told)."""

    state: str
    not_after: Optional[float]


class Surroundings(NamedTuple):
    """The settings and every outside thing the checks use."""

    public_name: Optional[str]
    public_port: int
    https_port: int
    https_enabled: bool
    drop_ins: str
    # The folder Meepearl reads what it keeps in, or None where there is none
    # to look in from here.
    state_folder: Optional[str]
    exists: Callable[[str], bool]
    connect: Callable[[str, int], None]
    handshake: Callable[[str, int, str], Handshake]
    resolve: Callable[[str], List[str]]
    own_addresses: Callable[[], List[str]]
    # A command and its words: (exit code, what it said). Raises OSError where
    # it cannot be run (FileNotFoundError where the program is not there).
    run: Callable[[List[str]], Tuple[int, str]]
    now: Callable[[], float]
    # Whether the folder holds something under that name; raises
    # PermissionError where this account may not look.
    holds: Callable[[str, str], bool]
    # The entries of the journal of sign-ins kept in the folder; None where it
    # cannot be read, [] where there is none.
    read_journal: Callable[[str], Optional[List[Dict[str, Any]]]]


def _result(status: str, *lines: str) -> Result:
    return Result(status, tuple(lines))


def _wrapped(status: str, text: str) -> Result:
    """One sentence in lines that fit 80 columns once rendered (the word on the
    first, four spaces on the others). A no-break space in the text keeps the
    two words either side of it on one line; it is printed as a plain space."""
    first = " " * (len(status) + 1)
    lines = textwrap.wrap(
        text,
        width=80,
        initial_indent=first,
        subsequent_indent="    ",
        break_long_words=False,
        break_on_hyphens=False,
    )
    rest = [line[4:] for line in lines[1:]]
    shown = (lines[0].lstrip(), *rest)
    return Result(status, tuple(line.replace("\u00a0", " ") for line in shown))


# -- 1. the settings ----------------------------------------------------------


def check_settings(env: Surroundings) -> List[Result]:
    results: List[Result] = []
    if env.public_name is None:
        results.append(
            _result(
                TODO,
                "no public name is set. In a file ending in .toml in",
                f"{env.drop_ins}, write: [internet] public_name = "
                '"printer.example.org"',
            )
        )
    else:
        results.append(_result(OK, f"the public name is {env.public_name}."))
    if env.https_enabled:
        results.append(
            _result(
                OK,
                f"HTTPS is on: Meepearl serves it on port {env.https_port}, "
                f"the public port is {env.public_port}.",
            )
        )
    else:
        results.append(
            _result(
                TODO,
                "HTTPS is off ([https] enabled = false): from the Internet the",
                "password would travel in the clear. Turn it on.",
            )
        )
    return results


# -- 2. Meepearl answers here ------------------------------------------------------


def check_it_answers(env: Surroundings) -> List[Result]:
    if not env.https_enabled:
        return [
            _result(
                UNKNOWN,
                f"nothing is tried on port {env.https_port}: HTTPS is off.",
            )
        ]
    try:
        env.connect(LOCAL_HOST, env.https_port)
    except OSError:
        return [
            _result(
                TODO,
                "Meepearl does not answer on this computer, on port "
                f"{env.https_port}:",
                "sudo systemctl status mariner3d.service",
            )
        ]
    return [
        _result(OK, f"Meepearl answers on this computer, on port {env.https_port}.")
    ]


# -- 3. the certificate ---------------------------------------------------------


def check_certificate(env: Surroundings, answers: bool = True) -> List[Result]:
    name = env.public_name
    if name is None:
        return [_result(UNKNOWN, "the certificate: no public name to check it for.")]
    if not env.https_enabled or not answers:
        return [
            _result(
                UNKNOWN,
                "the certificate is not looked at: Meepearl does not answer in HTTPS.",
            )
        ]
    shown = env.handshake(LOCAL_HOST, env.https_port, name)
    if shown.state == "unreachable":
        return [_result(UNKNOWN, f"the certificate for {name} could not be looked at.")]
    if shown.state != "trusted":
        return [
            _result(
                TODO,
                f"no certificate a browser trusts for {name}. To get one:",
                f"sudo mariner3d-setup-pi --only certificate --domain {name}",
            )
        ]
    if shown.not_after is None:
        return [_result(OK, f"the certificate is trusted for {name}.")]
    days = int((shown.not_after - env.now()) // _DAY)
    if days < FEWEST_DAYS_LEFT:
        return [
            _result(
                TODO,
                f"the certificate for {name} has {days} days left: the renewal",
                f"should have run. sudo systemctl status {RENEW_TIMER}",
            )
        ]
    return [_result(OK, f"the certificate is trusted for {name}, {days} days left.")]


# -- 4. the renewal -------------------------------------------------------------


def check_renewal(env: Surroundings) -> List[Result]:
    if not env.exists(env.drop_ins.rstrip("/") + "/" + CERTIFICATE_DROP_IN):
        return []
    try:
        code, _ = env.run(["systemctl", "is-enabled", RENEW_TIMER])
    except OSError:
        return [_result(UNKNOWN, "whether the certificate renews: no systemctl here.")]
    if code == 0:
        return [_result(OK, "the certificate renews by itself (timer enabled).")]
    return [
        _result(
            TODO,
            "the certificate will not renew by itself: its timer is not enabled.",
            f"sudo systemctl enable --now {RENEW_TIMER}",
        )
    ]


# -- 5. signing in from outside -------------------------------------------------


def check_signing_in(env: Surroundings) -> List[Result]:
    # The names of the files are those of the modules that keep them.
    from mariner import passwords, totp, webauthn

    folder = env.state_folder
    if folder is None:
        return [
            _result(
                UNKNOWN,
                "no folder of Meepearl's to look in from here: if no password",
                "is set yet, run: sudo mariner set-password",
            )
        ]
    try:
        has_password = env.holds(folder, passwords.KEPT_AS)
        has_second = env.holds(folder, totp.KEPT_AS) or env.holds(
            folder, webauthn.KEPT_AS
        )
    except PermissionError:
        return [
            _result(
                UNKNOWN,
                f"this account may not look into {folder}.",
                "Run this command with sudo.",
            )
        ]
    if has_password and has_second:
        return [
            _result(
                OK, "signing in from the Internet: a password, and a code or a key."
            )
        ]
    if not has_password:
        return [
            _result(
                TODO,
                "no password is set: sudo mariner set-password",
                "Until then nobody signs in from the Internet.",
            )
        ]
    return [
        _result(
            TODO,
            "no one-time code and no access key: sudo mariner set-code",
            "Until then nobody signs in from the Internet with the password.",
        )
    ]


# -- 6. the name ------------------------------------------------------------------


def _address(text: str) -> Optional[Any]:
    try:
        return ipaddress.ip_address(text.split("%", 1)[0])
    except ValueError:
        return None


def check_the_name(env: Surroundings) -> Tuple[List[Result], bool]:
    """What the name leads to; and whether it leads to this very computer over
    IPv6 (for the firewall's sake)."""
    name = env.public_name
    if name is None:
        return [_result(UNKNOWN, "the name: no public name to look up.")], False
    try:
        found = [one for one in map(_address, env.resolve(name)) if one is not None]
    except OSError:
        found = []
    if not found:
        return (
            [
                _result(
                    TODO,
                    f"{name} does not lead anywhere: make an A record (and no",
                    "other) with the public address of your router, at your registrar.",
                )
            ],
            False,
        )
    own = [one for one in map(_address, env.own_addresses()) if one is not None]
    results: List[Result] = []
    own_ipv6 = False
    public_v4: List[str] = []
    for one in found:
        if one in _SHARED_BY_PROVIDERS:
            results.append(
                _wrapped(
                    TODO,
                    f"{name} leads to {one}, an address a provider shares among "
                    "its customers: it cannot be reached from the Internet. It "
                    "must lead to your router's public address.",
                )
            )
        elif one.is_private or one.is_loopback or one.is_link_local:
            results.append(
                _wrapped(
                    UNKNOWN,
                    f"{name} leads to {one} as seen from this computer: a local "
                    "DNS, or /etc/hosts, may answer so inside the home. Check "
                    "from a phone on mobile data that it leads to your router's "
                    "public address.",
                )
            )
        elif not one.is_global:
            results.append(
                _result(
                    TODO,
                    f"{name} leads to {one}, which is not a public address:",
                    "it must lead to the public address of your router.",
                )
            )
        elif one.version == 4:
            public_v4.append(str(one))
        elif one in own:
            own_ipv6 = True
        else:
            results.append(
                _result(
                    TODO,
                    f"{name} has an AAAA record ({one}) that is not this",
                    "computer's: visitors over IPv6 would go elsewhere. Remove "
                    "it or point it here.",
                )
            )
    if public_v4:
        results.append(
            _result(
                UNKNOWN,
                f"whether {name} leads to your router.",
                f"It leads to {', '.join(public_v4)}: see the router's page, or open",
                "the name from a phone on mobile data.",
            )
        )
    return results, own_ipv6


# -- 7. the firewall --------------------------------------------------------------

_REFUSED = ("not permitted", "permission denied", "must be root")


def check_firewall(env: Surroundings, own_ipv6: bool = False) -> List[Result]:
    try:
        trial, _ = env.run(["systemctl", "is-active", FIREWALL_TRIAL])
        enabled, _ = env.run(["systemctl", "is-enabled", FIREWALL_SERVICE])
    except OSError:
        return [_result(UNKNOWN, "the firewall: no systemctl here to ask.")]
    if trial == 0:
        return [
            _result(
                TODO,
                "a trial of the firewall waits and will be undone: confirm it",
                "from a new ssh session: sudo mariner3d-setup-pi --only firewall "
                "--confirm",
            )
        ]
    if enabled != 0:
        if own_ipv6:
            return [
                _result(
                    TODO,
                    "this computer is reachable over IPv6 without the router in",
                    "between, with all it serves: put the firewall on:",
                    "sudo mariner3d-setup-pi --only firewall",
                )
            ]
        return [
            _result(
                UNKNOWN,
                "whether the router forwards more than Meepearl's port (a firewall",
                "guards against that: sudo mariner3d-setup-pi --only firewall)",
            )
        ]
    try:
        code, said = env.run(["nft", "list", "table", *FIREWALL_TABLE])
    except OSError:
        return [_result(UNKNOWN, "whether the firewall is loaded: no nft here.")]
    if code == 0:
        return [
            _result(
                OK,
                "Meepearl's firewall is on and loaded.",
                "After changing Meepearl's settings: "
                "sudo mariner3d-setup-pi --only firewall",
            )
        ]
    if any(one in said.lower() for one in _REFUSED):
        return [
            _result(
                UNKNOWN,
                "whether the firewall is loaded: nft refuses this account.",
                "Run this command with sudo.",
            )
        ]
    return [
        _result(
            TODO,
            "the firewall is kept but not loaded: sudo systemctl restart",
            f"{FIREWALL_SERVICE} and see: journalctl -u {FIREWALL_SERVICE}",
        )
    ]


# -- 8. seen as coming from the Internet ---------------------------------------


def _printable(address: str) -> str:
    return "".join(c for c in address if c.isprintable())[:_LONGEST_ADDRESS]


def _recent_wrong_passwords(
    entries: List[Dict[str, Any]], now: float
) -> List[Dict[str, Any]]:
    """The wrong passwords of the last 30 minutes (one dated in the future
    never counts), oldest first."""
    wrong = [
        one
        for one in entries
        if isinstance(one, dict)
        and one.get("what") == WRONG_PASSWORD
        and isinstance(one.get("at"), int)
        and not isinstance(one.get("at"), bool)
        and isinstance(one.get("from"), str)
        and isinstance(one.get("internet"), bool)
        and 0 <= now - one["at"] <= RECENT_SECS
    ]
    return sorted(wrong, key=lambda one: one["at"])


def check_seen_from_outside(env: Surroundings) -> List[Result]:
    folder = env.state_folder
    if folder is None:
        return [_result(UNKNOWN, "no folder of Meepearl's to read its sign-ins in.")]
    entries = env.read_journal(folder)
    if entries is None:
        return [
            _result(
                UNKNOWN,
                "the journal of sign-ins could not be read from here.",
                "Run this command with sudo.",
            )
        ]
    recent = _recent_wrong_passwords(entries, env.now())
    if not recent:
        where = f"https://{env.public_name}/" if env.public_name else "the public name"
        return [
            _result(
                UNKNOWN,
                "whether visitors are seen as coming from the Internet.",
                "Test: from a phone on mobile data (not your Wi-Fi), open",
                f"{where}, type a wrong password once,",
                "then run this again.",
            )
        ]
    from_outside = [one for one in recent if one["internet"]]
    if from_outside:
        address = _printable(from_outside[-1]["from"])
        return [
            _result(
                OK,
                f"Meepearl saw a sign-in from {address} as coming from the Internet.",
            )
        ]
    address = _printable(recent[-1]["from"])
    return [
        _wrapped(
            UNKNOWN,
            f"a sign-in from {address} was taken for local. If that was your "
            "phone on mobile data, the router passes connections on under its "
            'own address: see "When the Internet looks local" in the docs '
            "([internet]\u00a0not_local).",
        )
    ]


# -- 9. the router ------------------------------------------------------------


def check_the_router(env: Surroundings) -> List[Result]:
    return [
        _result(
            UNKNOWN,
            "whether your router forwards the port. The rule to have:",
            f"TCP {env.public_port} -> this computer, port {env.https_port}, "
            "that port alone.",
        )
    ]


# -- all of them ----------------------------------------------------------------


def _safely(check: Callable[[], Any], what: str) -> Any:
    try:
        return check()
    except Exception as error:  # one check failing must not stop the others
        return [_result(UNKNOWN, f"{what}: the check failed ({type(error).__name__}).")]


def run(env: Surroundings, say: Callable[[str], Any] = print) -> int:
    """Say each check's lines, then a summary. 1 if something is to do."""
    results: List[Result] = []
    results += _safely(lambda: check_settings(env), "the settings")
    answers = _safely(lambda: check_it_answers(env), "the answer here")
    results += answers
    results += _safely(
        lambda: check_certificate(env, answers[0].status == OK), "the certificate"
    )
    results += _safely(lambda: check_renewal(env), "the renewal")
    results += _safely(lambda: check_signing_in(env), "signing in")
    name = _safely(lambda: check_the_name(env), "the name")
    if isinstance(name, list):
        name = (name, False)
    results += name[0]
    results += _safely(lambda: check_firewall(env, name[1]), "the firewall")
    results += _safely(lambda: check_seen_from_outside(env), "the sign-ins")
    results += _safely(lambda: check_the_router(env), "the router")
    for one in results:
        for line in one.render():
            say(line)
    todo = sum(1 for one in results if one.status == TODO)
    if todo:
        say(f"{todo} thing to do." if todo == 1 else f"{todo} things to do.")
        return 1
    say("Nothing left to do that can be seen from here.")
    return 0


# -- the real ones, put together by the command line ---------------------------

_TIMEOUT_SECS = 5


def real_connect(host: str, port: int) -> None:
    with socket.create_connection((host, port), timeout=_TIMEOUT_SECS):
        pass


def real_handshake(host: str, port: int, name: str) -> Handshake:
    """A TLS handshake with *host*, asking for *name*, checked against the
    system's authorities and the name. Only ever to the computer itself."""
    try:
        context = ssl.create_default_context()
        with socket.create_connection((host, port), timeout=_TIMEOUT_SECS) as raw:
            with context.wrap_socket(raw, server_hostname=name) as secured:
                certificate = secured.getpeercert() or {}
    except ssl.SSLCertVerificationError:
        return Handshake("untrusted", None)
    except (OSError, ssl.SSLError, ValueError):
        return Handshake("unreachable", None)
    ends = certificate.get("notAfter")
    try:
        not_after = ssl.cert_time_to_seconds(ends) if isinstance(ends, str) else None
    except ValueError:
        not_after = None
    return Handshake("trusted", None if not_after is None else float(not_after))


def real_resolve(name: str) -> List[str]:
    """The addresses (A and AAAA) the system's resolver gives for *name*."""
    found = socket.getaddrinfo(name, None, type=socket.SOCK_STREAM)
    return sorted({str(one[4][0]) for one in found})


IF_INET6 = "/proc/net/if_inet6"


def own_addresses_from(path: str = IF_INET6) -> List[str]:
    """This computer's IPv6 addresses, from the kernel's table (nothing is
    sent), and its IPv4 ones are not needed."""
    try:
        with open(path) as file:
            rows = file.read().splitlines()
    except OSError:
        return []
    found: List[str] = []
    for row in rows:
        words = row.split()
        if not words or len(words[0]) != 32:
            continue
        try:
            found.append(str(ipaddress.IPv6Address(bytes.fromhex(words[0]))))
        except ValueError:
            continue
    return found


def real_run(command: List[str]) -> Tuple[int, str]:
    try:
        done = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=15,
        )
    except subprocess.TimeoutExpired as error:
        raise TimeoutError(str(error)) from error
    return done.returncode, done.stdout or ""
