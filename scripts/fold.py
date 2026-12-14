#!/usr/bin/env python3
"""Replaces characters on stdin with the ones a language's keyboard types.

Usage:
    scripts/fold.py '<JSON object of replacements>' < in > out

Romanian subtitles often use the cedilla letters ş and ţ, while the keyboard types the
comma-below ș and ț; folding them keeps one spelling per word.
"""

import json
import sys


def main(replacements):
    table = str.maketrans(json.loads(replacements))
    for line in sys.stdin:
        sys.stdout.write(line.translate(table))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
