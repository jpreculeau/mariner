"""Printer profiles: what is true of every printer of one model.

One TOML file for each model, in ``meepearl/profiles``: its brand and name,
the pixels of its screen, what it can print and, where that is known,
how much resin its vat holds and what it has of its own: a heater, a fan, a
light. The one chosen tells slicers which printer
this is, and the page which files are for another.

A profile can also be imported from a file, which may come from anybody:
nothing is taken from it but these fields, each within its bounds. Those that
somebody added are kept by ``printer_models``.
"""

import json
import re
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from flask import Blueprint, Response, jsonify, make_response, request

from mariner import config

# Beside this module, in the repository as in what is installed: Mariner has none.
_SHIPPED: Path = Path(__file__).resolve().parents[2] / "meepearl" / "profiles"
_LARGEST_FILE: int = 8 * 1024
_LONGEST_NAME = 64
_MOST_SOURCES = 8
_LONGEST_SOURCE = 300
_MOST_PIXELS = 100_000
_LONGEST_SIDE_MM = 5_000.0
_LARGEST_VAT_ML = 100_000.0

_PIXELS: re.Pattern[str] = re.compile(r"([0-9]{1,6})x([0-9]{1,6})")
_MM = r"([0-9]{1,4}(?:\.[0-9]{1,3})?)"
_VOLUME: re.Pattern[str] = re.compile(rf"{_MM}x{_MM}x{_MM}")
_SOURCE: re.Pattern[str] = re.compile(r"https://[!-~]+")


class NotAProfile(ValueError):
    """What is wrong, and with which field if it is one."""

    def __init__(self, why: str, field: Optional[str] = None) -> None:
        super().__init__(why)
        self.field = field


def _name(given: Any, field: str) -> str:
    # A name copied from a web page may come with spaces that do not break.
    name = given.replace("\u00a0", " ").strip() if isinstance(given, str) else ""
    # str.isprintable: no line break, no control or invisible character, which
    # could have the name read as something else.
    if not name or len(name) > _LONGEST_NAME or not name.isprintable():
        raise NotAProfile(
            f"{field} is a name of at most {_LONGEST_NAME} characters, all visible",
            field,
        )
    return name


def _resolution(given: Any) -> str:
    match = _PIXELS.fullmatch(given) if isinstance(given, str) else None
    if not match or not all(0 < int(n) <= _MOST_PIXELS for n in match.groups()):
        raise NotAProfile(
            'resolution is written "WIDTHxHEIGHT", in pixels', "resolution"
        )
    return match[0]


def _xyz_size(given: Any) -> str:
    match = _VOLUME.fullmatch(given) if isinstance(given, str) else None
    if not match or not all(0 < float(n) <= _LONGEST_SIDE_MM for n in match.groups()):
        raise NotAProfile('xyz_size is written "XxYxZ", in millimetres', "xyz_size")
    return match[0]


def _vat_ml(given: Any) -> float:
    if (
        isinstance(given, bool)
        or not isinstance(given, (int, float))
        or not 0.0 < given <= _LARGEST_VAT_ML
    ):
        raise NotAProfile("vat_ml is a number of millilitres", "vat_ml")
    return float(given)


def _sources(given: Any) -> List[str]:
    if (
        not isinstance(given, list)
        or len(given) > _MOST_SOURCES
        or not all(
            isinstance(one, str)
            and len(one) <= _LONGEST_SOURCE
            and _SOURCE.fullmatch(one)
            for one in given
        )
    ):
        raise NotAProfile(f"sources are at most {_MOST_SOURCES} https addresses")
    return list(given)


# What a printer may have of its own, and look after by itself.
BUILT_IN = ("heater", "fan", "light")


def _built_in(given: Any) -> List[str]:
    if not isinstance(given, list) or any(one not in BUILT_IN for one in given):
        raise NotAProfile(f"built_in is a list of these: {', '.join(BUILT_IN)}")
    return [one for one in BUILT_IN if one in given]


_NEEDED = ("brand", "model", "resolution", "xyz_size")
_FIELDS: Tuple[str, ...] = (*_NEEDED, "vat_ml", "built_in", "sources")


def checked(given: Any) -> Dict[str, Any]:
    """*given* as a profile; NotAProfile if it is not one."""
    if not isinstance(given, Mapping):
        raise NotAProfile("a profile is a set of fields")
    if any(name not in _FIELDS for name in given):
        # Not said by its name, which came from the file.
        raise NotAProfile("it has a field that is not one of a profile")
    for name in _NEEDED:
        if name not in given:
            raise NotAProfile(f"{name} is missing", name)
    profile: Dict[str, Any] = {
        "brand": _name(given["brand"], "brand"),
        "model": _name(given["model"], "model"),
        "resolution": _resolution(given["resolution"]),
        "xyz_size": _xyz_size(given["xyz_size"]),
    }
    if given.get("vat_ml") is not None:
        profile["vat_ml"] = _vat_ml(given["vat_ml"])
    if given.get("built_in"):
        profile["built_in"] = _built_in(given["built_in"])
    if given.get("sources"):
        profile["sources"] = _sources(given["sources"])
    return profile


def read(raw: bytes) -> Dict[str, Any]:
    """The profile in a file; NotAProfile if there is none."""
    if len(raw) > _LARGEST_FILE:
        raise NotAProfile("the file is too large for a profile")
    try:
        # A mark some editors put first is not part of what they were given.
        given = tomllib.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise NotAProfile("the file is not written as a profile") from None
    return checked(given)


def name_of(profile: Mapping[str, Any]) -> Tuple[str, str]:
    """What tells it from another: its brand and model, however written."""
    brand, model = (
        " ".join(profile[part].casefold().split()) for part in ("brand", "model")
    )
    return (brand, model)


def _in_order(text: str) -> List[Tuple[int, int, str]]:
    """What to sort *text* by: "Mars 9" comes before "Mars 10"."""
    # Digits as str.isdecimal has them, which int reads; no more than a name.
    return [
        (0, int(part), "") if part.isdecimal() else (1, 0, part)
        for part in re.split(r"(\d+)", text)
        if part
    ]


def in_order(found: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """By brand, then by model."""
    return sorted(found, key=lambda one: [_in_order(part) for part in name_of(one)])


@lru_cache(maxsize=None)
def shipped() -> List[Dict[str, Any]]:
    """Those that come with Meepearl."""
    return in_order(read(path.read_bytes()) for path in _SHIPPED.glob("*.toml"))


def built_in() -> List[str]:
    """What the printer in use has of its own."""
    held: List[str] = (config.get_printer_profile() or {}).get("built_in", [])
    return held


def not_valid(error: NotAProfile) -> Response:
    body = {
        "code": "profile_not_valid",
        "title": "Not A Printer Profile",
        "description": f"Nothing was changed: {error}.",
        "field": error.field,
    }
    return make_response(jsonify(body), 400)


profiles_api = Blueprint("profiles", __name__, url_prefix="/api/profiles")


@profiles_api.route("/read", methods=["POST"])
def read_file() -> Response:
    """What the file sent would set. Nothing is kept."""
    try:
        return jsonify({"profile": read(request.stream.read(_LARGEST_FILE + 1))})
    except NotAProfile as error:
        return not_valid(error)


@profiles_api.route("/chosen.toml", methods=["GET"])
def export() -> Response:
    profile = config.get_printer_profile()
    if profile is None:
        body = {
            "code": "profile_not_chosen",
            "title": "No Printer Profile",
            "description": "No profile is chosen, so there is none to export.",
        }
        return make_response(jsonify(body), 404)
    name = re.sub(r"[^a-z0-9]+", "-", f"{profile['brand']} {profile['model']}".lower())
    # Text, numbers and lists of text are written in TOML as they are in JSON.
    written = (
        f"{field} = {json.dumps(value, ensure_ascii=False)}\n"
        for field, value in profile.items()
    )
    response = make_response("".join(written))
    response.headers["Content-Type"] = "application/toml; charset=utf-8"
    response.headers["Content-Disposition"] = (
        f'attachment; filename="{name.strip("-") or "printer"}.toml"'
    )
    return response
