"""Backend of the Vanessa tab in the Hermes dashboard.

The dashboard imports this one file by its path, outside the plugin package,
so it loads its sibling ``api`` package the same way and hands over the router.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_NAME = "vanessa_dashboard_api"


def _load_api() -> object:
    folder = Path(__file__).resolve().parent / "api"
    spec = importlib.util.spec_from_file_location(
        _NAME, folder / "__init__.py", submodule_search_locations=[str(folder)]
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {folder}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[_NAME] = module
    spec.loader.exec_module(module)
    return importlib.import_module(f"{_NAME}.routes")


router = _load_api().router
