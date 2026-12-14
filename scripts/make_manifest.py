#!/usr/bin/env python3
"""Joins the packs' entries into manifest.json.

Usage:
    scripts/make_manifest.py <output dir> <release tag>

Each pack downloads from releases/download/<release tag>/<file>.
"""

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main(output, release):
    output = pathlib.Path(output)
    order = [entry["code"] for entry in json.loads((ROOT / "languages.json").read_text())]
    packs = [json.loads((output / f"{code}.json").read_text()) for code in order]
    manifest = {"format": 1, "release": release, "packs": packs}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    for code in order:
        (output / f"{code}.json").unlink()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
