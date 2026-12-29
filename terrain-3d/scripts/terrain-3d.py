#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "rasterio>=1.4", "pillow>=10", "certifi"]
# ///
"""terrain-3d: a terrain and vegetation study around a coordinate, and a portable bicycle for the pages that
present it.

  region <latitude> <longitude> <new folder> [options]   build the study (terrain.obj, GeoTIFFs, study.json)
  bicycle copy <folder>                                  copy the bicycle modules into a page folder
  bicycle example | bicycle test                         run the bicycle example or its tests (needs Node)
  paths                                                  print where the plugin's pieces are
"""

import argparse
import filecmp
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import model_region  # noqa: E402

__version__ = "0.1.1"
PLUGIN = HERE.parent
BICYCLE = PLUGIN / "bicycle"
BICYCLE_MODULES = ("cycle-physics.js", "cyclist.js", "thumbstick.js")
BICYCLE_TESTS = ("test_cycle_physics.mjs", "test_thumbstick.mjs")


class T3Error(Exception):
    """A problem the person can fix; printed as one line."""


def _node():
    node = shutil.which("node")
    if not node:
        raise T3Error("Node is not installed. Install Node 20 or newer from https://nodejs.org and try again.")
    return node


def cmd_region(args, parser):
    model_region.run(args, parser)


def cmd_bicycle_copy(args, _parser):
    dest = Path(args.folder)
    dest.mkdir(parents=True, exist_ok=True)
    clashes = [n for n in BICYCLE_MODULES if (dest / n).exists() and not filecmp.cmp(BICYCLE / n, dest / n, False)]
    if clashes and not args.force:
        raise T3Error(f"{', '.join(clashes)} already in {dest} and different; add --force to replace them")
    for name in BICYCLE_MODULES:
        shutil.copyfile(BICYCLE / name, dest / name)
        print(dest / name)


def cmd_bicycle_example(_args, _parser):
    return subprocess.run([_node(), "example.mjs"], cwd=BICYCLE).returncode


def cmd_bicycle_test(_args, _parser):
    return subprocess.run([_node(), "--test", *BICYCLE_TESTS], cwd=BICYCLE).returncode


def cmd_paths(_args, _parser):
    print(f"plugin   {PLUGIN}")
    print(f"region   {HERE / 'model_region.py'}")
    print(f"bicycle  {BICYCLE}")


def build_parser():
    parser = argparse.ArgumentParser(prog="terrain-3d", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"terrain-3d {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    region = sub.add_parser("region", help="build a terrain and vegetation study around a WGS84 point",
                            description=model_region.__doc__)
    model_region.add_arguments(region)
    region.set_defaults(handler=cmd_region, parser=region)
    bike = sub.add_parser("bicycle", help="the portable bicycle simulation for a web page")
    bsub = bike.add_subparsers(dest="action", required=True)
    copy = bsub.add_parser("copy", help="copy cycle-physics.js, cyclist.js and thumbstick.js into a folder")
    copy.add_argument("folder")
    copy.add_argument("--force", action="store_true", help="replace different copies already there")
    copy.set_defaults(handler=cmd_bicycle_copy, parser=copy)
    for name, handler in (("example", cmd_bicycle_example), ("test", cmd_bicycle_test)):
        p = bsub.add_parser(name, help=f"run the bicycle {name} with Node")
        p.set_defaults(handler=handler, parser=p)
    paths = sub.add_parser("paths", help="print the plugin, region script and bicycle folders")
    paths.set_defaults(handler=cmd_paths, parser=paths)
    return parser


HANDLERS = {"region", "bicycle", "paths"}


def main(argv=None):
    # UTF-8 whatever the locale: on Windows a piped stream is cp1252, so a caller reading UTF-8 could not decode the
    # en dash in an error message.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:  # a replaced stream without reconfigure (some test captures)
            pass
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args, args.parser) or 0
    except T3Error as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
