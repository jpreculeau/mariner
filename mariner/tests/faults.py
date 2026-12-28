"""Failures put in the way of one call, for tests."""

import errno
import os
from typing import Any, Callable, List, Optional, Set


def failing_once(
    real: Callable[..., Any], target_name: str, err: int = errno.EMFILE
) -> Callable[..., Any]:
    """*real*, except that the first call on a path named *target_name*
    fails with *err*; every other call goes through."""
    fired: List[int] = []

    def fake(path: Any, *args: Any, **kwargs: Any) -> Any:
        if not fired and os.path.basename(str(path)) == target_name:
            fired.append(1)
            raise OSError(err, os.strerror(err))
        return real(path, *args, **kwargs)

    return fake


class FailingAtRead:
    """Counts the reads (``os.open`` and ``os.lstat``) of files named in
    *names*, and fails the *k*-th of them with *err*; ``fired`` says
    whether it came to that. With *under*, every file in that folder
    counts, whatever its name."""

    def __init__(
        self, k: int, names: Any = (), err: int = errno.EIO, under: Any = None
    ) -> None:
        self.k = k
        self.names: Set[str] = set(names)
        self.under: Optional[str] = None if under is None else str(under)
        self.err = err
        self.seen = 0
        self.fired = False

    def around(self, real: Callable[..., Any]) -> Callable[..., Any]:
        def fake(path: Any, *args: Any, **kwargs: Any) -> Any:
            if os.path.basename(str(path)) in self.names or (
                self.under is not None and os.path.dirname(str(path)) == self.under
            ):
                self.seen += 1
                if self.seen == self.k:
                    self.fired = True
                    raise OSError(self.err, os.strerror(self.err))
            return real(path, *args, **kwargs)

        return fake
