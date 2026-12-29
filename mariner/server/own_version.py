import importlib.metadata
from functools import lru_cache


@lru_cache
def own_version() -> str:
    try:
        return importlib.metadata.version("mariner")
    except importlib.metadata.PackageNotFoundError:
        return "?"
