#!/usr/bin/env python3
"""Adapts a FrequencyWords list into a NativeKey frequency list.

Usage:
    scripts/make_frequency.py [letters to drop] < list > frequency.txt

    curl -s https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/ro/ro_50k.txt \\
        | scripts/make_frequency.py > frequency.txt

Reads "word count" lines, most frequent first. Writes "word count" lines in the same order,
for scripts/make_next_words.py to finish the list:
lowercased, NFC-normalized, without entries that hold digits or symbols, and without
duplicates. Inner apostrophes and hyphens stay ("aujourd'hui", "c-a"). Words in another
script than the list's own, taken from its 100 most common words, are dropped too: Serbian
subtitles mix Latin and Cyrillic. Words with any of the optional letters to drop go as well:
Ukrainian subtitles mix in Russian words, which "ыэъё" give away.
"""

import collections

import re
import sys
import unicodedata

WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")


def script(word):
    """CYRILLIC, LATIN, GREEK…, or None for a word that mixes scripts."""
    scripts = {unicodedata.name(c, "").split(" ")[0] for c in word if c.isalpha()}
    return scripts.pop() if len(scripts) == 1 else None


def main(drop=""):
    seen = set()
    words = []
    counts = {}
    for line in sys.stdin:
        fields = line.split()
        if not fields:
            continue
        word = unicodedata.normalize("NFC", fields[0].lower())
        if WORD.fullmatch(word) and word not in seen and not any(c in drop for c in word):
            seen.add(word)
            words.append(word)
            counts[word] = fields[1] if len(fields) > 1 else "1"
    own = collections.Counter(map(script, words[:100])).most_common(1)[0][0]
    for word in words:
        if script(word) == own:
            print(word, counts[word])


if __name__ == "__main__":
    if len(sys.argv) > 2:
        sys.exit(__doc__)
    main(*sys.argv[1:])
