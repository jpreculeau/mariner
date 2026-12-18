"""Failures put in the way of one call, for tests."""

import errno
import os
from typing import Any, Callable


def failing_once(
    real: Callable[..., Any], target_name: str, err: int = errno.EMFILE
) -> Callable[..., Any]:
    """*real*, except that the first call on a path named *target_name*
    fails with *err*; every other call goes through."""
    fired = []

    def fake(path: Any, *args: Any, **kwargs: Any) -> Any:
        if not fired and os.path.basename(str(path)) == target_name:
            fired.append(1)
            raise OSError(err, os.strerror(err))
        return real(path, *args, **kwargs)

    return fake
