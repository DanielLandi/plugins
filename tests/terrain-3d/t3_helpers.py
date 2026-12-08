"""Shared bits for the terrain-3d tests: where the plugin is and its command line, loaded from its file."""
import importlib.util
import sys

from conftest import REPO

T3 = REPO / "terrain-3d"
ENTRY = T3 / "scripts" / "terrain-3d.py"


def load_cli():
    if "terrain3d_cli" not in sys.modules:
        spec = importlib.util.spec_from_file_location("terrain3d_cli", ENTRY)
        module = importlib.util.module_from_spec(spec)
        sys.modules["terrain3d_cli"] = module
        spec.loader.exec_module(module)
    return sys.modules["terrain3d_cli"]
