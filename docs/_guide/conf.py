# Configuration of the guide that Meepearl carries with it: the same pages as
# the site, without its theme, for the page of Meepearl to show (see build.sh).

import pathlib
import runpy
import sys

_here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_here))

_site = runpy.run_path(str(_here.parent / "conf.py"))
globals().update({k: v for k, v in _site.items() if not k.startswith("_")})

extensions = ["sphinx.ext.autosectionlabel", "guide"]
templates_path = []
html_static_path = []
html_permalinks = False
html_theme = "basic"
# A picture made smaller would lead to itself, in a place the page does not have.
html_scaled_image_link = False

# For who changes Meepearl, not for who prints with it. The site has it, and
# its links are checked there: here they are left as text.
exclude_patterns = [*_site["exclude_patterns"], "_guide", "contributing.rst"]
suppress_warnings = ["toc.excluded", "ref.doc"]
