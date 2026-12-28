from typing import (
    Any,
    BinaryIO,
    Dict,
    Iterable,
    Iterator,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
)

class Image:
    def __init__(
        self, rows: Iterable[Sequence[int]], info: Mapping[str, Any]
    ) -> None: ...
    def write(self, outfile: BinaryIO, packed: bool = False) -> None: ...
    @property
    def info(self) -> Dict[str, Any]: ...

def from_array(
    rows: Iterable[Sequence[int]],
    mode: Optional[str] = None,
    info: Mapping[str, Any] = ...,
) -> Image: ...
def write_chunks(out: BinaryIO, chunks: Iterable[Tuple[bytes, bytes]]) -> None: ...

class Writer:
    def __init__(
        self,
        width: int = ...,
        height: int = ...,
        greyscale: bool = False,
        alpha: bool = False,
        bitdepth: int = 8,
        palette: Any = None,
        compression: int | None = None,
        interlace: bool = False,
        gamma: float | None = None,
        compression_level: int | None = None,
    ) -> None: ...
    def write(
        self,
        outfile: BinaryIO,
        rows: Iterable[Sequence[int]],
    ) -> None: ...

class Reader:
    def __init__(
        self,
        _guess: Any = None,
        filename: Optional[str] = None,
        file: Optional[BinaryIO] = None,
        bytes: Optional[bytes] = None,
    ) -> None: ...
    def asRGB8(self) -> Tuple[int, int, Iterable[Iterable[int]], Dict[str, Any]]: ...
    def asRGBA8(self) -> Tuple[int, int, Iterable[Iterable[int]], Dict[str, Any]]: ...
    def read(
        self, lenient: bool = False
    ) -> Tuple[int, int, Iterable[Sequence[int]], Dict[str, Any]]: ...
    def chunks(self) -> Iterator[Tuple[bytes, bytes]]: ...
    def preamble(self, lenient: bool = False) -> None: ...
    row_bytes: int
