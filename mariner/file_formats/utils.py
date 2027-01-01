import os
from typing import Mapping, Set, Type

from mariner.file_formats import SlicedModelFile
from mariner.file_formats.ctb import CTBFile
from mariner.file_formats.cbddlp import CBDDLPFile
from mariner.file_formats.fdg import FDGFile
from mariner.file_formats.goo import GooFile
from mariner.file_formats.photon import PhotonFile
from mariner.file_formats.sl1 import SL1File
from mariner.file_formats.ctb_encrypted import check_encrypted
import logging

logger: logging.Logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

EXTENSION_TO_FILE_FORMAT: Mapping[str, Type[SlicedModelFile]] = {
    ".ctb": CTBFile,
    ".cbddlp": CBDDLPFile,
    ".fdg": FDGFile,
    ".photon": PhotonFile,
    ".goo": GooFile,
    ".sl1": SL1File,
    # The same, sliced for the SL1S.
    ".sl1s": SL1File,
}


class UnsupportedFileFormat(ValueError):
    """The name does not end in the extension of a format Meepearl reads."""


def get_file_extension(filename: str) -> str:
    _, extension = os.path.splitext(filename)
    return extension.lower()


def get_file_format(filename: str) -> Type[SlicedModelFile]:
    """The parser for *filename*, chosen by its extension.

    A ``.ctb`` file is opened to tell the encrypted variant from the plain
    one. Raises UnsupportedFileFormat for any other extension than the
    supported ones.
    """
    file_format = EXTENSION_TO_FILE_FORMAT.get(get_file_extension(filename))
    if file_format is None:
        raise UnsupportedFileFormat(filename)
    if file_format is CTBFile:
        file_format = check_encrypted(filename)
    return file_format


def get_supported_extensions() -> Set[str]:
    return set(EXTENSION_TO_FILE_FORMAT.keys())
