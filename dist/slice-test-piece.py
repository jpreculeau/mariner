#!/usr/bin/env python3
"""Slice the Meepearl rook for the printers whose settings are published.

To be run by hand on a computer, never on the printer's own, when the rook or
a setting of frontend/src/lib/sliced-rook.json changes:

    dist/slice-test-piece.py <folder of UVtools>

It needs ``prusa-slicer`` (2.7 or later) and UVtools (7.2 or later, the
archive of its releases, unpacked): the first slices, for the screen that the
second describes, and the second writes the format of the printer. The files go to
``frontend/public/test-pieces/``. ``mariner/tests/test_test_pieces.py`` then
reads them back against these settings.
"""

import json
import pathlib
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
from typing import Any, Dict, Tuple

ROOT = pathlib.Path(__file__).parents[1]
PIECES = ROOT / "frontend/public/test-pieces"
ROOK = PIECES / "meepearl-rook.stl"
# What the screen of the printer and the lists of files show of it: drawn from
# the .stl, on black, 4 by 3 as the place for it in most formats.
PICTURE = ROOT / "dist/meepearl-rook.png"
LAYER_MM = 0.05
# In a .fdg, the places of the number of layers, of where their table is, and of
# the two delays with the light off: that of the bottom layers, and the other.
_FDG_LAYERS, _FDG_TABLE, _FDG_LIGHT_OFF = 8, 52, 124
_FDG_ROW = struct.Struct("<3f6I")
# Its settings for one layer, just before the image: the row of the table again,
# then the size of both, lift, lift speed, a second lift and its speed, retract
# speed, a second retract and its speed, three rests, brightness.
_FDG_LAYER = struct.Struct("<3f6II11f")

# By the name of the profile of the printer in meepearl/profiles, for a standard
# resin: times in seconds, lift in mm, speeds in mm a minute. The source is that
# of the times under the light. What it leaves out is:
# - for the Mars and the Mars 3, as in files that ChiTuBox made for a Mars Pro
#   and a Mars 3, stairs.ctb and bracket.ctb of mariner/file_formats/tests;
# - for the Mars 2, the Mars 2 Pro and the Saturn, the moves of their profiles in
#   UVtools, and the rest as in the file ELEGOO gives with the Saturn S;
# - for the others, as in their profiles in UVtools.
# UVtools gives a .ctb of version 3 no rest once the plate is down: 0 there.
#
# Nothing for the Photon, the LD-002R, the LD-002H and the E10 Mono: no times
# were found for a standard resin, and a guess would teach nothing.
SLICED: Dict[str, Dict[str, Any]] = json.loads(
    (ROOT / "frontend/src/lib/sliced-rook.json").read_text()
)


def file_of(profile: str) -> pathlib.Path:
    return PIECES / f"meepearl-rook-{profile}.{SLICED[profile]['ending']}"


def _screen(ini: str) -> Tuple[float, float]:
    [wide] = re.findall(r"^display_width = (\S+)", ini, re.M)
    [high] = re.findall(r"^display_height = (\S+)", ini, re.M)
    return float(wide), float(high)


def _printer(ini: str, told: Dict[str, Any]) -> str:
    """The printer *ini* of UVtools, with *told* in place of its own settings.

    PrusaSlicer has no room for these: UVtools reads them in the notes.
    """
    values = {
        "LightOffDelay": 0,
        "BottomLightOffDelay": 0,
        "BottomLiftHeight": told["lift"],
        "LiftHeight": told["lift"],
        "BottomLiftSpeed": told["bottom_lift_speed"],
        "LiftSpeed": told["lift_speed"],
        "BottomRetractSpeed": told["retract_speed"],
        "RetractSpeed": told["retract_speed"],
        "TransitionLayerCount": told["transition_layers"],
        "WaitTimeBeforeCure": told["rest"],
        "BottomWaitTimeBeforeCure": told["bottom_rest"],
        "BottomLightPWM": 255,
        "LightPWM": 255,
    }
    lines = [
        "PRINTER_VENDOR_PRUSA3D",
        "PRINTER_MODEL_SL1",
        f"FILEVERSION_{told['version']}",
        "START_CUSTOM_VALUES",
        *(f"{key}_{value}" for key, value in values.items()),
        "END_CUSTOM_VALUES",
    ]
    notes = "printer_notes = " + "\\n".join(lines)
    ini = re.sub(r"^printer_notes = .*$", lambda _: notes, ini, flags=re.M)
    return re.sub(
        r"^printer_settings_id = .*$",
        f"printer_settings_id = {told['printer'].upper()}",
        ini,
        flags=re.M,
    )


def _run(*command: object) -> None:
    subprocess.run([str(part) for part in command], check=True, stdout=sys.stderr)


def _as_chitubox(fdg: bytes, told: Dict[str, Any]) -> bytes:
    """The .fdg that UVtools wrote, with what it leaves out or writes otherwise.

    As in stairs.fdg of mariner/file_formats/tests, which ChiTuBox made: no delay
    with the light off, where UVtools writes how long the plate moves, and the
    settings of each layer before its image, which UVtools announces only.
    """
    [count] = struct.unpack_from("<I", fdg, _FDG_LAYERS)
    [table] = struct.unpack_from("<I", fdg, _FDG_TABLE)
    images = table + count * _FDG_ROW.size
    start = bytearray(fdg[:images])
    struct.pack_into("<2f", start, _FDG_LIGHT_OFF, 0, 0)
    parts = []
    at = images
    for i in range(count):
        place = table + i * _FDG_ROW.size
        row = list(_FDG_ROW.unpack_from(fdg, place))
        end = row[3] + row[4]
        image = fdg[row[3] : end]
        row[3] = at + _FDG_LAYER.size
        _FDG_ROW.pack_into(start, place, *row)
        size = _FDG_LAYER.size + len(image)
        speed = told["bottom_lift_speed" if i < told["bottom_layers"] else "lift_speed"]
        moves = (told["lift"], speed, 0, 0, told["retract_speed"], 0, 0)
        parts += [_FDG_LAYER.pack(*row, size, *moves, 0, 0, 0, 255), image]
        at += size
    return bytes(start) + b"".join(parts)


def cut(profile: str, uvtools: pathlib.Path, folder: pathlib.Path) -> None:
    told = SLICED[profile]
    ini = (
        uvtools / "Assets/PrusaSlicer/printer" / f"{told['uvtools']}.ini"
    ).read_text()
    wide, high = _screen(ini)
    printer, print_, sliced = (
        folder / f"{profile}.{ending}" for ending in ("printer.ini", "ini", "sl1")
    )
    printer.write_text(_printer(ini, told))
    print_.write_text(f"""layer_height = {LAYER_MM}
initial_layer_height = {LAYER_MM}
exposure_time = {told['exposure']}
initial_exposure_time = {told['bottom_exposure']}
faded_layers = {told['bottom_layers']}
supports_enable = 0
pad_enable = 0
""")
    _run(
        *("prusa-slicer", "--export-sla", "--load", printer, "--load", print_),
        *("--center", f"{wide / 2},{high / 2}", "-o", sliced, ROOK),
    )
    # Without one, UVtools puts the first layer in its place: a white disc.
    with zipfile.ZipFile(sliced, "a") as archive:
        archive.write(PICTURE, "thumbnail/thumbnail800x600.png")
    _run(
        *(uvtools / "UVtoolsCmd", "--no-progress", "convert"),
        *(sliced, told["kind"], file_of(profile)),
    )
    if told["ending"] == "fdg":
        file_of(profile).write_bytes(_as_chitubox(file_of(profile).read_bytes(), told))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as folder:
        for profile in SLICED:
            cut(profile, pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(folder))
