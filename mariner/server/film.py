"""The pictures of a timelapse, and the video made of them.

The pictures of a print are kept in a folder of its own, named after its place
in the history, until the video is made and was found to be whole. A video is
kept for as long as its print is in the history.
"""

import contextlib
import logging
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Callable, List, Optional

from mariner.server import state

logger: logging.Logger = logging.getLogger(__name__)

PICTURES_PER_SEC = 25
# Left free on the drive, whatever is wanted: Meepearl is not alone on it.
SPARED_BYTES: int = 500 * 1024 * 1024
# With fewer pictures there is nothing to see.
FEWEST_PICTURES = 10

_FFMPEG, _FFPROBE = "ffmpeg", "ffprobe"
# In lines and in columns: what a video takes of memory while it is made goes
# with both, and a Pi Zero has little.
_LONGEST_SIDE = 1280
# A picture comes from another device: one that would unfold to more is
# passed over.
_MOST_PIXELS = 16_000_000
# Far longer than a Pi Zero takes for a minute of video.
_LONGEST_SECS = 3600.0
# The same for one picture made small.
_SMALL_SECS = 60.0
# As the history names a print.
_NAME: re.Pattern[str] = re.compile(r"[0-9a-f]{32}")


def _place() -> Path:
    return state.directory() / "timelapse"


def _folder() -> Path:
    folder = _place()
    folder.mkdir(mode=0o700, exist_ok=True)
    return folder


def has_room() -> bool:
    return shutil.disk_usage(_folder()).free > SPARED_BYTES


def keep_picture(name: str, picture: bytes) -> Path:
    folder = _folder() / name
    folder.mkdir(mode=0o700, exist_ok=True)
    number = len(list(folder.glob("*.jpg")))
    whole = folder / f"{number:06d}.jpg"
    # Under another name until it is whole: the video needs them all.
    being_written = whole.with_suffix(".tmp")
    being_written.write_bytes(picture)
    # An empty one is what a power cut would leave otherwise.
    _written(being_written)
    being_written.replace(whole)
    return whole


def to_be_made() -> List[str]:
    """The prints there are pictures of."""
    return sorted(
        entry.name
        for entry in _folder().iterdir()
        if _NAME.fullmatch(entry.name) and entry.is_dir() and not entry.is_symlink()
    )


def video_of(name: str) -> Optional[Path]:
    if state.is_makeshift() or not _NAME.fullmatch(name):
        return None
    # Only looked at: nothing is made for the sake of an answer.
    video = _place() / f"{name}.mp4"
    return video if video.is_file() else None


def forget_all_but(names: List[str]) -> None:
    """Remove what belongs to prints that left the history."""
    for entry in _folder().iterdir():
        name = entry.name.partition(".")[0]
        if not _NAME.fullmatch(name) or name in names:
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()


def can_be_made() -> bool:
    return all(shutil.which(tool) is not None for tool in (_FFMPEG, _FFPROBE))


def _carried_out(
    command: List[str],
    go_on: Callable[[], bool],
    folder: Optional[Path] = None,
    given: Optional[bytes] = None,
    within: Optional[float] = None,
) -> Optional[bytes]:
    """What *command* wrote, run in *folder* and *given* that to read; None if
    it failed or was not to go on."""
    end = time.monotonic() + (_LONGEST_SECS if within is None else within)
    process = subprocess.Popen(
        ["nice", "-n", "19", *command],
        cwd=folder,
        stdin=subprocess.DEVNULL if given is None else subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    # Short of memory, the system is to stop this, never Meepearl.
    with contextlib.suppress(OSError):
        Path(f"/proc/{process.pid}/oom_score_adj").write_text("1000")
    try:
        while time.monotonic() < end and go_on():
            try:
                written, _ = process.communicate(given, timeout=1.0)
            except subprocess.TimeoutExpired:
                # It goes on with what it was given.
                given = None
                continue
            return written if process.returncode == 0 else None
        return None
    finally:
        process.kill()
        process.communicate()


def small_grey(picture: bytes, width: int, height: int) -> Optional[bytes]:
    """*picture*, a JPEG file, squeezed to that size: a byte of grey for each
    point, row after row. None if it cannot be read."""
    command = [_FFMPEG, "-v", "error", "-threads", "1"]
    # Nothing but what it is given: neither a file nor an address.
    command += ["-protocol_whitelist", "pipe", "-max_pixels", str(_MOST_PIXELS)]
    command += ["-f", "image2pipe", "-c:v", "mjpeg", "-i", "pipe:0"]
    command += ["-frames:v", "1"]
    command += ["-vf", f"scale={width}:{height}:flags=area,format=gray"]
    command += ["-f", "rawvideo", "pipe:1"]
    made = _carried_out(command, lambda: True, given=picture, within=_SMALL_SECS)
    return made if made is not None and len(made) == width * height else None


def _written(path: Path) -> None:
    """Wait until *path*, a file or a folder, is on the drive."""
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def make(name: str, go_on: Callable[[], bool]) -> bool:
    """Make the video of the pictures of *name*, then remove these. Whether
    that is done: if not, they are still there."""
    pictures = (_folder() / name).resolve()
    video = _folder() / f"{name}.mp4"
    if video.is_file():
        # Made already: only their removal was cut short.
        shutil.rmtree(pictures)
        return True
    for picture in pictures.glob("*.jpg"):
        # The video would end there.
        if picture.stat().st_size == 0:
            picture.unlink()
    count = len(list(pictures.glob("*.jpg")))
    if count < FEWEST_PICTURES:
        shutil.rmtree(pictures)
        return True
    being_made = _folder().resolve() / f"{name}.part"
    command = [_FFMPEG, "-nostdin", "-v", "error", "-y", "-threads", "1"]
    command += [
        "-max_pixels",
        str(_MOST_PIXELS),
        "-f",
        "image2",
        "-pattern_type",
        "glob",
        "-c:v",
        "mjpeg",
    ]
    command += ["-framerate", str(PICTURES_PER_SEC), "-i", "*.jpg"]
    # An even number of lines and columns, as the format asks.
    size = f"'min({_LONGEST_SIDE},iw)':'min({_LONGEST_SIDE},ih)'"
    keeps = "force_original_aspect_ratio=decrease:force_divisible_by=2"
    command += ["-vf", f"scale={size}:{keeps},format=yuv420p"]
    # Without looking ahead, which would hold dozens of pictures in memory,
    # and with a ceiling: about 1 MB for each second at most.
    command += ["-c:v", "libx264", "-preset", "superfast", "-crf", "23"]
    command += ["-rc-lookahead", "0", "-bf", "0"]
    command += ["-maxrate", "8M", "-bufsize", "8M"]
    command += ["-threads", "2", "-movflags", "+faststart", "-f", "mp4"]
    try:
        if _carried_out([*command, str(being_made)], go_on, pictures) is None:
            return False
        asked = ["-select_streams", "v", "-count_frames"]
        asked += ["-show_entries", "stream=nb_read_frames", "-of", "csv=p=0"]
        found = _carried_out([_FFPROBE, "-v", "error", *asked, str(being_made)], go_on)
        # Read to its end, and with (nearly) every picture in it: one that
        # was cut short on its way is not worth losing the others.
        if found is None or not found.strip().isdigit():
            return False
        if int(found) < 0.9 * count:
            return False
        # On the drive before the pictures go: the power may be cut just after
        # a print.
        _written(being_made)
        os.replace(being_made, video)
        _written(video.parent)
    finally:
        being_made.unlink(missing_ok=True)
    shutil.rmtree(pictures)
    return True
