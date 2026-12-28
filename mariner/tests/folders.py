"""What the tests do with the folders they make."""

import shutil
from pathlib import Path
from typing import Union


def remove_tree(folder: Union[Path, str], ignore_errors: bool = False) -> None:
    """``shutil.rmtree``, as a plain function: the type checker does not take
    the object it is for something that can be called later."""
    shutil.rmtree(folder, ignore_errors=ignore_errors)
