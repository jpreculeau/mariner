"""The rook that comes with Meepearl, sliced for some printers.

Nobody looks into these files before they are printed: they are read back
here, against the settings they were made with and the object itself.
"""

import io
import json
import math
import pathlib
import struct
import tomllib
from typing import Any, BinaryIO, Dict, List, Tuple
from unittest import TestCase

import png
from pyexpect import expect

from mariner.file_formats.ctb import CTBHeader, CTBParam
from mariner.file_formats.ctb_encrypted import (
    CTBEncryptedLayerDef,
    CTBLayerPointer,
    read_settings,
)
from mariner.file_formats.fdg import FDGHeader
from mariner.file_formats.layers import LayerReader
from mariner.file_formats.reading import read_struct
from mariner.file_formats.utils import get_file_format

ROOT: pathlib.Path = pathlib.Path(__file__).parents[2]
PIECES: pathlib.Path = ROOT / "frontend/public/test-pieces"
SLICED: Dict[str, Dict[str, Any]] = json.loads(
    (ROOT / "frontend/src/lib/sliced-rook.json").read_text()
)
LAYER_MM = 0.05
LAYERS = 506
# The version of the .ctb whose settings are encrypted.
_ENCRYPTED = 5

Triangle = Tuple[Tuple[float, float, float], ...]
Edge = Tuple[float, float, float, float]


def _file(profile: str) -> pathlib.Path:
    return PIECES / f"meepearl-rook-{profile}.{SLICED[profile]['ending']}"


def _profile(name: str) -> Dict[str, Any]:
    return tomllib.loads((ROOT / f"meepearl/profiles/{name}.toml").read_text())


def _rook() -> List[Triangle]:
    data = (PIECES / "meepearl-rook.stl").read_bytes()
    [count] = struct.unpack_from("<I", data, 80)
    found = (struct.unpack_from("<12f", data, 84 + 50 * i) for i in range(count))
    return [(one[3:6], one[6:9], one[9:12]) for one in found]


def _outline(rook: List[Triangle], height: float) -> List[Edge]:
    """Where the object is cut at *height*, each edge with the inside on its left."""
    edges = []
    for corners in rook:
        up = [corner[2] > height for corner in corners]
        if all(up) or not any(up):
            continue
        ends = {}
        for i in range(3):
            a, b = corners[i], corners[(i + 1) % 3]
            if up[i] != up[(i + 1) % 3]:
                part = (height - a[2]) / (b[2] - a[2])
                ends[up[i]] = (
                    a[0] + part * (b[0] - a[0]),
                    a[1] + part * (b[1] - a[1]),
                )
        (x1, y1), (x2, y2) = ends[False], ends[True]
        edges.append((x1, y1, x2, y2))
    return edges


def _moments(edges: List[Edge]) -> Tuple[float, float, float]:
    """The area inside, in mm2, and where its middle is."""
    area = x = y = 0.0
    for x1, y1, x2, y2 in edges:
        cross = x1 * y2 - x2 * y1
        area += cross / 2
        x += (x1 + x2) * cross / 6
        y += (y1 + y2) * cross / 6
    return abs(area), x / area, y / area


# What a printer reads for one layer: its height, how long it is lit, how long
# the light is off, and the other settings.
Step = Tuple[float, float, float, Dict[str, float]]

# These, for the formats that keep them before the image of the layer: the row of
# the table of layers again, then the size of both.
_BLOCK = struct.Struct("<3f6II11f")
_BLOCK_NAMES = (
    "lift_height",
    "lift_speed",
    "lift_height2",
    "lift_speed2",
    "retract_speed",
    "retract_height2",
    "retract_speed2",
    "rest_time_before_lift",
    "rest_time_after_lift",
    "rest_time_after_retract",
    "light_pwm",
)


def _steps(file: BinaryIO, table: int, count: int) -> List[Step]:
    steps: List[Step] = []
    for i in range(count):
        file.seek(table + 36 * i)
        row = struct.unpack("<3f6I", file.read(36))
        file.seek(row[3] - _BLOCK.size)
        again = _BLOCK.unpack(file.read(_BLOCK.size))
        expect(again[:5]).to_equal(row[:5])
        expect(again[9]).to_equal(_BLOCK.size + row[4])
        steps.append((row[0], row[1], row[2], dict(zip(_BLOCK_NAMES, again[10:]))))
    return steps


def _read(path: pathlib.Path, version: int) -> Tuple[Dict[str, float], List[Step]]:
    """The settings of the whole print, and those of each layer, as stored."""
    with path.open("rb") as file:
        if path.suffix == ".fdg":
            fdg = read_struct(file, FDGHeader, 0, "header")
            told = vars(fdg) | {"light_off_delay": fdg.light_off_time}
            told["bottom_light_off_delay"] = fdg.bottom_light_off_time
            return told, _steps(file, fdg.layer_defs_offset, fdg.layer_count)
        if version == _ENCRYPTED:
            _, settings = read_settings(file)
            told = vars(settings) | {
                "version": version,
                "height_mm": settings.total_height_mm,
                "transitions": settings.transition_layer_count,
                "rest": settings.rest_time_after_retract,
            }
            steps: List[Step] = []
            for i in range(settings.layer_count):
                place = settings.layer_table_offset + i * CTBLayerPointer.get_size()
                pointer = read_struct(file, CTBLayerPointer, place, "layer")
                one = read_struct(
                    file, CTBEncryptedLayerDef, pointer.layer_offset, "layer"
                )
                steps.append(
                    (one.position_z, one.exposure_time, one.light_off_delay, vars(one))
                )
            return told, steps
        header = read_struct(file, CTBHeader, 0, "header")
        file.seek(header.slicer_offset)
        more = struct.unpack("<7f2I4B3I2fI3I", file.read(76))
        told = vars(header) | vars(
            read_struct(file, CTBParam, header.param_offset, "settings")
        )
        told["light_off_delay"] = header.layer_off_time
        told["bottom_light_off_delay"] = told["bottom_lift_off_time"]
        told["bottom_lift_height2"], told["lift_height2"] = more[0], more[2]
        told["retract_height2"] = more[4]
        told["rest"], told["transitions"] = more[16], more[18]
        if version == 4:
            file.seek(more[19])
            [told["bottom_retract_speed"]] = struct.unpack("<f", file.read(4))
        return told, _steps(file, header.layer_defs_offset, header.layer_count)


def _fdg_layer(path: pathlib.Path, number: int) -> List[Tuple[int, int, int]]:
    """Where a layer of a .fdg is lit: rows, and columns from and to."""
    with path.open("rb") as file:
        header = read_struct(file, FDGHeader, 0, "header")
        expect(header.encryption_seed).to_equal(0)
        file.seek(header.layer_defs_offset + 36 * number + 12)
        place, size = struct.unpack("<2I", file.read(8))
        file.seek(place)
        stored = file.read(size)
    wide = header.resolution_x
    lit: List[Tuple[int, int, int]] = []
    at = shade = 0
    for byte in stored:
        # A new shade, for one point; or how many more points have the last one.
        points = 1 if byte & 0x80 else byte
        shade = byte & 0x7F if byte & 0x80 else shade
        while points:
            row, column = divmod(at, wide)
            here = min(points, wide - column)
            if shade >= 0x40:
                lit.append((row, column, column + here))
            at += here
            points -= here
    expect(at).to_equal(wide * header.resolution_y)
    return lit


class SlicedRookTest(TestCase):
    def test_each_is_for_a_printer_that_meepearl_knows(self) -> None:
        for profile, told in SLICED.items():
            with self.subTest(profile):
                known = _profile(profile)
                expect(told["printer"]).to_equal(f"{known['brand']} {known['model']}")
                sliced = get_file_format(str(_file(profile))).read(_file(profile))
                pixels = sorted(int(side) for side in known["resolution"].split("x"))
                size = sorted(float(side) for side in known["xyz_size"].split("x")[:2])
                expect(sorted(sliced.resolution)).to_equal(pixels)
                for made_for, side in zip(sorted(sliced.bed_size_mm[:2]), size):
                    expect(made_for).close_to(side, 0.01)
                expect(sliced.printer_name).to_equal(told["printer"].upper())

    def test_no_file_is_left_without_its_settings(self) -> None:
        there = {path.name for path in PIECES.glob("meepearl-rook-*-*")}
        expect(there).to_equal({_file(profile).name for profile in SLICED})

    def test_each_has_the_settings_that_were_published(self) -> None:
        for profile, told in SLICED.items():
            with self.subTest(profile):
                found, steps = _read(_file(profile), told["version"])
                bottom, faded = told["bottom_layers"], told["transition_layers"]
                wanted = {
                    "version": told["version"],
                    "layer_height_mm": LAYER_MM,
                    "height_mm": LAYERS * LAYER_MM,
                    "layer_count": LAYERS,
                    "light_pwm": 255,
                    "bottom_light_pwm": 255,
                    "light_off_delay": 0,
                    "bottom_light_off_delay": 0,
                    "bottom_lift_height": told["lift"],
                    "lift_height": told["lift"],
                    "bottom_lift_speed": told["bottom_lift_speed"],
                    "lift_speed": told["lift_speed"],
                    "retract_speed": told["retract_speed"],
                }
                if told["version"] in (4, _ENCRYPTED):
                    wanted["bottom_retract_speed"] = told["retract_speed"]
                if told["ending"] == "ctb":
                    wanted |= {
                        "transitions": faded,
                        "rest": told["rest"],
                        "bottom_lift_height2": 0,
                        "lift_height2": 0,
                        "retract_height2": 0,
                    }
                else:
                    # The header has no room for the others.
                    expect(faded).to_equal(0)
                for name, value in wanted.items():
                    expect((name, round(found[name], 3))).to_equal((name, value))

                sliced = get_file_format(str(_file(profile))).read(_file(profile))
                expect(sliced.bottom_layers).to_equal(bottom)
                expect(round(sliced.exposure_secs or 0, 3)).to_equal(told["exposure"])
                expect(round(sliced.bottom_exposure_secs or 0, 3)).to_equal(
                    told["bottom_exposure"]
                )

                # What the printer goes by, layer after layer.
                expect(len(steps)).to_equal(LAYERS)
                less = (told["bottom_exposure"] - told["exposure"]) / (faded + 1)
                for i, (height, exposure, off, more) in enumerate(steps):
                    after = min(max(i + 1 - bottom, 0), faded + 1)
                    expect(height).close_to((i + 1) * LAYER_MM, 0.001)
                    expect(exposure).close_to(
                        told["bottom_exposure"] - after * less, 0.03
                    )
                    expect(off).to_equal(0)
                    first = "bottom_" if i < bottom else ""
                    for name, value in {
                        "lift_height": told["lift"],
                        "lift_speed": told[f"{first}lift_speed"],
                        "lift_height2": 0,
                        "retract_speed": told["retract_speed"],
                        "retract_height2": 0,
                        "rest_time_before_lift": 0,
                        "rest_time_after_lift": 0,
                        "rest_time_after_retract": told[f"{first}rest"],
                        "light_pwm": 255,
                    }.items():
                        expect((i, name, round(more[name], 3))).to_equal(
                            (i, name, value)
                        )

    def test_the_settings_of_a_layer_are_where_chitubox_has_them(self) -> None:
        samples = ROOT / "mariner/file_formats/tests"
        for name, version in (("stairs.fdg", 2), ("stairs.ctb", 3)):
            with self.subTest(name):
                found, steps = _read(samples / name, version)
                last = steps[-1][3]
                expect(found["version"]).to_equal(version)
                for one in ("lift_height", "lift_speed", "retract_speed"):
                    expect(last[one]).to_equal(found[one])
                expect(last["light_pwm"]).to_equal(255)

    def test_its_layers_are_those_of_the_object(self) -> None:
        rook = _rook()
        cuts = {
            number: _moments(_outline(rook, (number + 0.5) * LAYER_MM))
            for number in (0, 120, 250, 380, 450, 504)
        }
        middle = [
            (
                min(c[axis] for t in rook for c in t)
                + max(c[axis] for t in rook for c in t)
            )
            / 2
            for axis in (0, 1)
        ]
        for profile, told in SLICED.items():
            with self.subTest(profile):
                path = _file(profile)
                sliced = get_file_format(str(path)).read(path)
                wide, high = sliced.resolution
                side = math.sqrt(
                    sliced.bed_size_mm[0] * sliced.bed_size_mm[1] / (wide * high)
                )
                for number, (area, x, y) in cuts.items():
                    if told["ending"] == "fdg":
                        lit = _fdg_layer(path, number)
                    else:
                        with path.open("rb") as file:
                            spans = LayerReader(file, path).layer(number).spans
                        lit = [(span.row, span.start, span.end) for span in spans]
                    points = sum(end - start for _, start, end in lit)
                    twice_col = sum(
                        (end - start) * (start + end) for _, start, end in lit
                    )
                    twice_row = sum(
                        (end - start) * (2 * row + 1) for row, start, end in lit
                    )
                    expect(points * side**2).close_to(area, 0.1)
                    # In the middle of the screen, columns and rows both going the
                    # other way, as in the file ELEGOO gives. With one of them
                    # alone, what is printed would be its own reflection.
                    across = (wide - twice_col / points) / 2 * side
                    along = (high - twice_row / points) / 2 * side
                    expect(across).close_to(x - middle[0], 0.02)
                    expect(along).close_to(y - middle[1], 0.02)

    def test_its_picture_is_the_rook_in_the_colours_of_the_figurine(self) -> None:
        # Turquoise with a pearl on top, on black: not the first layer, which is
        # what a file made without a picture shows.
        for profile in SLICED:
            with self.subTest(profile=profile):
                path = _file(profile)
                picture = get_file_format(str(path)).read_preview(path)
                written = io.BytesIO()
                picture.write(written)
                read = png.Reader(bytes=written.getvalue()).read()
                width: int = read[0]
                height: int = read[1]
                rows: List[bytes] = [bytes(row) for row in read[2]]

                def at(across: float, down: float) -> Tuple[int, ...]:
                    first = 3 * int(across * width)
                    return tuple(rows[int(down * height)][first + i] for i in range(3))

                expect([at(0, 0), at(0.99, 0.99)]).to_equal([(0, 0, 0)] * 2)
                red, green, blue = at(0.5, 0.88)
                expect(green > 2 * red and blue > 2 * red).to_equal(True)
                expect(min(at(0.5, 0.13)) > 20).to_equal(True)
