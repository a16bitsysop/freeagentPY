# pylint: skip-file
# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html
"""Sphinx configuration for the freeagent documentation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path("../../src").resolve()))  # so Sphinx can find the module
import freeagent

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = "freeagent"
copyright = "2025, Duncan Bellamy"  # noqa: A001 - Sphinx reads this variable by name
author = "Duncan Bellamy"
release = freeagent.__version__

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    "myst_parser",  # for using README.md in index.html
    "sphinx.ext.autodoc",
    "sphinx_autodoc_typehints",
]

templates_path = ["_templates"]
exclude_patterns = []

# Do not add filename to docs for modules
add_module_names = False
autodoc_inherit_docstrings = True

source_suffix = {
    ".rst": "restructuredtext",
    ".md": "markdown",
}

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = "furo"
