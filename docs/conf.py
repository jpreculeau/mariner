# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Path setup --------------------------------------------------------------

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.
#
# import os
# import sys
# sys.path.insert(0, os.path.abspath('.'))


# -- Project information -----------------------------------------------------

import datetime
import pathlib
from typing import Dict, List, Union

project = "Meepearl"
# Luiz Ribeiro started this project and its documentation in 2020;
# Alejandro Mora has maintained it since. The end year follows the build.
copyright = (
    f"2020-{datetime.date.today().year}, "
    "Luiz Ribeiro, Alejandro Mora and contributors"
)
author = "Luiz Ribeiro and Alejandro Mora"


# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    "sphinx.ext.autosectionlabel",
    "sphinx_rtd_theme",
]

# Add any paths that contain templates here, relative to this directory.
templates_path = ["_templates"]

# The language of this tree. The French one, in fr/, has its own conf.py.
language = "en"

# The root document.
root_doc = "index"

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store", "fr"]

# What the template of the breadcrumbs (_templates/breadcrumbs.html) needs to
# link a page to the same page of the other language: the pages the other tree
# has, and where it is from the page. A page it does not have sends to its index.
html_context: Dict[str, Union[List[str], str]] = {
    "other_language_name": "Français",
    "other_language_dir": "fr/",
    "other_language_pages": sorted(
        page.stem for page in (pathlib.Path(__file__).parent / "fr").glob("*.rst")
    ),
}


# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
#
html_theme = "sphinx_rtd_theme"

# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builtin static files,
# so a file named "default.css" will overwrite the builtin "default.css".
html_static_path = ["_static"]
