"""How often each file was printed, how that went, and when last.

Kept apart from the history, which holds the last prints only: a file printed
once a month would drop out of it. A file is known by its path, as the printer
is told it: one sliced again under the same name is the same model, and going
through what it holds would take a Pi Zero minutes.
"""

import json
import logging
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from mariner.server.files import KeptVersion

logger: logging.Logger = logging.getLogger(__name__)

# Beyond, those printed longest ago are forgotten.
MOST_FILES = 500

# The versions are kept with the counts, under what is no name of a file. A
# Meepearl that does not know them passes over it; it would not over one more
# field in the count of a file, and lose that count.
_BESIDE, _VERSIONS = "", "versions"

COMPLETED, STOPPED, UNKNOWN = "completed", "stopped", "unknown"


@dataclass(frozen=True)
class Ended:
    """A print of *filename* that ended."""

    filename: str
    outcome: str
    end_time: int
    # The name of its resin, where that was said.
    resin: Optional[str] = None
    # Which file it was when it began, where that is known.
    version: Optional[KeptVersion] = None


@dataclass
class Printed:
    """The prints of one file."""

    completed: int = 0
    stopped: int = 0
    # Those of which the end was not seen.
    unknown: int = 0
    last_outcome: str = UNKNOWN
    last_end_time: int = 0
    last_resin: Optional[str] = None

    @property
    def prints(self) -> int:
        return self.completed + self.stopped + self.unknown

    def add(self, ended: Ended) -> None:
        setattr(self, ended.outcome, getattr(self, ended.outcome) + 1)
        if ended.end_time >= self.last_end_time:
            self.last_end_time = ended.end_time
            self.last_outcome = ended.outcome
            self.last_resin = ended.resin


def _read(kept: object) -> Optional[Printed]:
    """What was kept of a file, or None if that is not what is written here."""
    if not isinstance(kept, dict):
        return None
    try:
        printed = Printed(**kept)
    except TypeError:
        return None
    counts = (
        printed.completed,
        printed.stopped,
        printed.unknown,
        printed.last_end_time,
    )
    if not all(type(count) is int and count >= 0 for count in counts):
        return None
    if printed.last_outcome not in (COMPLETED, STOPPED, UNKNOWN):
        return None
    if not (printed.last_resin is None or isinstance(printed.last_resin, str)):
        return None
    return printed


def beside(versions: Dict[str, KeptVersion]) -> Dict[str, object]:
    """What is written of *versions* beside the counts; nothing of none."""
    if not versions:
        return {}
    return {_BESIDE: {_VERSIONS: versions}}


def read_versions(counts: Dict[str, object]) -> Dict[str, KeptVersion]:
    """The versions kept beside *counts*, without what is not one."""
    kept = counts.get(_BESIDE)
    versions = kept.get(_VERSIONS) if isinstance(kept, dict) else None
    if not isinstance(versions, dict):
        return {}
    return {
        name: (one[0], one[1])
        for name, one in versions.items()
        if isinstance(one, (list, tuple))
        and len(one) == 2
        and all(type(n) is int for n in one)
    }


def moved_name(name: str, old: str, new: str) -> Optional[str]:
    """What the file *name* is called once *old*, it or a folder that holds
    it, is called *new*; None if it is neither."""
    if name == old:
        return new
    return new + name.removeprefix(old) if name.startswith(f"{old}/") else None


class PrintedFiles:
    """Not safe for threads by itself: the history calls it under its lock."""

    def __init__(self, path: Path, history: Iterable[Ended]) -> None:
        """*history*: the prints known already, for when nothing was kept."""
        self._path = path
        self._files: Dict[str, Printed] = {}
        # Which file it was that was last printed to its end under a name.
        self._versions: Dict[str, KeptVersion] = {}
        if not self._load():
            for ended in sorted(history, key=lambda one: one.end_time):
                self._add(ended)

    def _load(self) -> bool:
        try:
            kept = json.loads(self._path.read_bytes().decode("utf-8"))
        except FileNotFoundError:
            return False
        except (OSError, ValueError, RecursionError):
            logger.warning("Starting the counts of prints again: not readable")
            return False
        if not isinstance(kept, dict):
            return False
        for filename, entry in kept.items():
            printed = _read(entry)
            if printed is not None:
                self._files[filename] = printed
        self._versions = read_versions(kept)
        self._forget_the_oldest()
        return True

    def _add(self, ended: Ended) -> None:
        self._files.setdefault(ended.filename, Printed()).add(ended)
        if ended.outcome == COMPLETED and ended.version is not None:
            self._versions[ended.filename] = ended.version
        self._forget_the_oldest()

    def _forget_the_oldest(self) -> None:
        if len(self._files) > MOST_FILES:
            newest = sorted(
                self._files, key=lambda name: self._files[name].last_end_time
            )[-MOST_FILES:]
            self._files = {name: self._files[name] for name in newest}
        self._versions = {
            name: one for name, one in self._versions.items() if name in self._files
        }

    def note(self, ended: Ended) -> None:
        self._add(ended)
        self._save()

    def file_moved(self, old: str, new: str) -> None:
        moved = {
            name: moved_to
            for name in self._files
            for moved_to in [moved_name(name, old, new)]
            if moved_to is not None
        }
        for name, moved_to in moved.items():
            # What was printed under that name before is no longer there.
            self._files[moved_to] = self._files.pop(name)
            version = self._versions.pop(name, None)
            self._versions.pop(moved_to, None)
            if version is not None:
                self._versions[moved_to] = version
        if moved:
            self._save()

    def _save(self) -> None:
        being_written = self._path.with_suffix(".tmp")
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with open(being_written, "w", encoding="utf-8") as file:
                kept: Dict[str, object] = {
                    name: asdict(one) for name, one in self._files.items()
                }
                json.dump({**kept, **beside(self._versions)}, file)
                file.flush()
                # The printer is often switched off once its print is over, and
                # the computer with it.
                os.fsync(file.fileno())
            os.replace(being_written, self._path)
        except OSError as error:
            logger.warning("Could not keep the counts of prints: %s", error)

    def of(self, filename: str) -> Optional[Printed]:
        printed = self._files.get(filename)
        return Printed(**asdict(printed)) if printed else None

    def newest_first(self) -> List[Tuple[str, Printed]]:
        return sorted(
            ((name, Printed(**asdict(one))) for name, one in self._files.items()),
            key=lambda pair: pair[1].last_end_time,
            reverse=True,
        )

    def completed_versions(self) -> Dict[str, KeptVersion]:
        return dict(self._versions)
