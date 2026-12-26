"""Printer profiles: what is true of every printer of one model.

One TOML file for each model, in ``mariner/profiles``: its brand and name,
the pixels of its screen, what it can print and, where its maker says so,
how much resin its vat holds. The one chosen tells slicers which printer
this is, and the page which files are for another.

A profile can also be imported from a file, which may come from anybody:
nothing is taken from it but these fields, each within its bounds.
"""

import json
import re
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Mapping

from flask import Blueprint, Response, jsonify, make_response, request

from mariner import config

_SHIPPED = Path(__file__).resolve().parent.parent / "profiles"
_LARGEST_FILE = 8 * 1024
_LONGEST_NAME = 64
_MOST_SOURCES = 8
_LONGEST_SOURCE = 300
_MOST_PIXELS = 100_000
_LONGEST_SIDE_MM = 5_000.0
_LARGEST_VAT_ML = 100_000.0

_PIXELS = re.compile(r"([0-9]{1,6})x([0-9]{1,6})")
_MM = r"([0-9]{1,4}(?:\.[0-9]{1,3})?)"
_VOLUME = re.compile(rf"{_MM}x{_MM}x{_MM}")
_SOURCE = re.compile(r"https://[!-~]+")


class NotAProfile(ValueError):
    pass


def _name(given: Any, field: str) -> str:
    # A name copied from a web page may come with spaces that do not break.
    name = given.replace("\u00a0", " ").strip() if isinstance(given, str) else ""
    # str.isprintable: no line break, no control or invisible character, which
    # could have the name read as something else.
    if not name or len(name) > _LONGEST_NAME or not name.isprintable():
        raise NotAProfile(
            f"{field} is a name of at most {_LONGEST_NAME} characters, all visible"
        )
    return name


def _resolution(given: Any) -> str:
    match = _PIXELS.fullmatch(given) if isinstance(given, str) else None
    if not match or not all(0 < int(n) <= _MOST_PIXELS for n in match.groups()):
        raise NotAProfile('resolution is written "WIDTHxHEIGHT", in pixels')
    return match[0]


def _xyz_size(given: Any) -> str:
    match = _VOLUME.fullmatch(given) if isinstance(given, str) else None
    if not match or not all(0 < float(n) <= _LONGEST_SIDE_MM for n in match.groups()):
        raise NotAProfile('xyz_size is written "XxYxZ", in millimetres')
    return match[0]


def _vat_ml(given: Any) -> float:
    if (
        isinstance(given, bool)
        or not isinstance(given, (int, float))
        or not 0 < given <= _LARGEST_VAT_ML
    ):
        raise NotAProfile("vat_ml is a number of millilitres")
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


_NEEDED = ("brand", "model", "resolution", "xyz_size")
_FIELDS = (*_NEEDED, "vat_ml", "sources")


def checked(given: Any) -> Dict[str, Any]:
    """*given* as a profile; NotAProfile if it is not one."""
    if not isinstance(given, Mapping):
        raise NotAProfile("a profile is a set of fields")
    if any(name not in _FIELDS for name in given):
        # Not said by its name, which came from the file.
        raise NotAProfile("it has a field that is not one of a profile")
    for name in _NEEDED:
        if name not in given:
            raise NotAProfile(f"{name} is missing")
    profile: Dict[str, Any] = {
        "brand": _name(given["brand"], "brand"),
        "model": _name(given["model"], "model"),
        "resolution": _resolution(given["resolution"]),
        "xyz_size": _xyz_size(given["xyz_size"]),
    }
    if given.get("vat_ml") is not None:
        profile["vat_ml"] = _vat_ml(given["vat_ml"])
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


@lru_cache(maxsize=None)
def _shipped() -> List[Dict[str, Any]]:
    found = [read(path.read_bytes()) for path in _SHIPPED.glob("*.toml")]
    return sorted(found, key=lambda p: (p["brand"].lower(), p["model"].lower()))


profiles_api = Blueprint("profiles", __name__, url_prefix="/api/profiles")


@profiles_api.route("", methods=["GET"])
def shipped() -> Response:
    return jsonify({"profiles": _shipped()})


@profiles_api.route("/read", methods=["POST"])
def read_file() -> Response:
    """What the file sent would set. Nothing is kept."""
    try:
        return jsonify({"profile": read(request.stream.read(_LARGEST_FILE + 1))})
    except NotAProfile as error:
        body = {
            "code": "profile_not_valid",
            "title": "Not A Printer Profile",
            "description": f"Nothing was changed: {error}.",
        }
        return make_response(jsonify(body), 400)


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
