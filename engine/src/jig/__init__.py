"""Jig engine. See docs/ARCHITECTURE.md for module ownership and conventions."""

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _version

try:
    __version__ = _version("jig-cad")  # one source: `version` in engine/pyproject.toml
except PackageNotFoundError:  # a source tree that is not installed
    __version__ = "0.0.0+unknown"
