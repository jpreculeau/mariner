import math
import pathlib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Sequence, Tuple

import png

from mariner.file_formats.reading import MalformedFile


_INFORMATIVE = ("volume_ml", "weight_g", "exposure_secs", "bottom_exposure_secs")


@dataclass(frozen=True)
class SlicedModelFile(ABC):
    filename: str
    bed_size_mm: Tuple[float, float, float]
    height_mm: float
    layer_height_mm: float
    layer_count: int
    resolution: Tuple[int, int]
    print_time_secs: int
    end_byte_offset_by_layer: Sequence[int]
    slicer_version: str
    printer_name: str
    # The slicer's estimate of resin used by the whole print; 0 when the
    # file does not say.
    volume_ml: float = 0.0
    weight_g: float = 0.0
    # How long a layer is exposed, and the first ones; 0 when the file does
    # not say.
    exposure_secs: float = 0.0
    bottom_exposure_secs: float = 0.0
    bottom_layers: int = 0

    def __post_init__(self) -> None:
        # Not a number, or without end: nothing can be worked out from such
        # a measure, and it cannot be written in an answer.
        measures = (*self.bed_size_mm, self.height_mm, self.layer_height_mm)
        if not all(math.isfinite(measure) for measure in measures):
            raise MalformedFile("a measure of the model is not a number")
        # The resin and the exposure are only informative: whatever the file holds
        # that is not a quantity, it reads as none, and is not refused.
        for name in _INFORMATIVE:
            value = getattr(self, name)
            if not (math.isfinite(value) and value > 0):
                object.__setattr__(self, name, 0.0)

    @classmethod
    @abstractmethod
    def read(self, path: pathlib.Path) -> "SlicedModelFile": ...

    @classmethod
    @abstractmethod
    def read_preview(cls, path: pathlib.Path) -> png.Image: ...
