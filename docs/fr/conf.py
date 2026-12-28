# Configuration of the French tree (docs/fr/): the English one's (../conf.py),
# with what is its own. Sphinx is run on this folder: the sources are here, the
# static files and the templates are shared with the English tree.

import pathlib
import runpy
from typing import Dict, List, Union

_docs: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent

globals().update(
    {
        name: value
        for name, value in runpy.run_path(str(_docs / "conf.py")).items()
        if not name.startswith("_")
    }
)

language = "fr"

# Not the English tree's exclusion of this folder: this folder is the source.
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

html_static_path = ["../_static"]
templates_path = ["../_templates"]

# The pages of the English tree, which is the folder above.
html_context: Dict[str, Union[List[str], str]] = {
    "other_language_name": "English",
    "other_language_dir": "../",
    "other_language_pages": sorted(page.stem for page in _docs.glob("*.rst")),
}
