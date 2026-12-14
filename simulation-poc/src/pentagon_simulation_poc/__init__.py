"""PENTAGON isolated simulation proof of concept.

This package is a deterministic research worker. It is not connected to the
PENTAGON API, production data, external intelligence providers or live actions.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("pentagon-simulation-poc")
except PackageNotFoundError:
    __version__ = "0.1.0"

__all__ = ["__version__"]
