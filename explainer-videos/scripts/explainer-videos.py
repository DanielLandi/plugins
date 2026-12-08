#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = [
#   "pyyaml>=6.0",
# ]
# ///
"""explainer-videos: narrated explainer videos from a topic. Run `--help` for the commands."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # the plugin folder is replaced on update: never write into it
sys.path.insert(0, str(Path(__file__).resolve().parent))

from explainer.cli import main  # noqa: E402

sys.exit(main())
