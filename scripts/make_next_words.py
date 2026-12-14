#!/usr/bin/env python3
"""Builds a next-word list from subtitle text.

Usage:
    curl -s https://object.pouta.csc.fi/OPUS-OpenSubtitles/v2018/mono/pt_br.txt.gz \\
        | gunzip | head -n 20000000 \\
        | Scripts/make_next_words.py Sources/NativeKeyCore/Frequency/pt_BR.txt \\
            Sources/NativeKeyCore/NextWords/pt_BR.txt

Reads one subtitle line per input line, from the OpenSubtitles 2018 corpus in OPUS
(the same subtitles FrequencyWords counts), and counts which word follows which.
Only words directly next to each other count: punctuation between them breaks the
pair. Pairs with a word outside <frequency list> are dropped, which also drops
numbers, names and typos.

Each output line is a word followed by its most common next words, tab-separated
and most common first. The line with an empty first field holds sentence starts.
Words keep the casing they usually have mid-sentence ("I", "Paris").
"""

import collections
import re
import sys
import unicodedata

# The strip predicts three words; the rest favor matching words while one is typed. Rarer pairs are noise.
PER_WORD = 10
MIN_COUNT = 3
# Letters with inner apostrophes or hyphens, or a run of anything else. "don't" stays one
# token, so it is not mistaken for "don".
TOKEN = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*|[^\w\s]+|\w+")


def script(word):
    """CYRILLIC, LATIN, or None for a word that mixes scripts ("чeм" with a Latin e)."""
    scripts = {unicodedata.name(c, "").split(" ")[0] for c in word if c.isalpha()}
    return scripts.pop() if len(scripts) == 1 else None


def main(frequency_path, output_path):
    rank = {}
    for line in open(frequency_path, encoding="utf-8"):
        rank.setdefault(line.strip(), len(rank))
    # The language's script, from its most common words; words in other scripts are dropped.
    language_script = collections.Counter(map(script, list(rank)[:100])).most_common(1)[0][0]
    rank = {word: r for word, r in rank.items() if script(word) == language_script}

    pairs = collections.Counter()
    starts = collections.Counter()
    casings = collections.defaultdict(collections.Counter)

    for line in sys.stdin:
        line = unicodedata.normalize("NFC", line.strip().lstrip("-– ").strip())
        previous = None
        sentence_start = True
        for token in TOKEN.findall(line):
            key = token.lower()
            if key not in rank:
                previous = None
                sentence_start = token in {".", "?", "!", "...", "?!", "!?"}
                continue
            if sentence_start:
                starts[key] += 1
            else:
                casings[key][token] += 1
            if previous:
                pairs[previous, key] += 1
            previous = key
            sentence_start = False

    def display(key):
        common = casings[key].most_common(1)
        return common[0][0] if common else key

    # A capital letter alone is usually an initial, unless the word is among the most
    # common ones, like English "I".
    def predictable(key):
        word = display(key)
        return not (len(word) == 1 and word.isupper() and rank[key] >= 100)

    following = collections.defaultdict(list)
    for (a, b), count in pairs.most_common():
        if count < MIN_COUNT:
            break
        if len(following[a]) < PER_WORD and predictable(b):
            following[a].append(display(b))

    with open(output_path, "w", encoding="utf-8") as out:
        openers = [display(w) for w, _ in starts.most_common() if predictable(w)][:PER_WORD]
        out.write("\t".join([""] + openers) + "\n")
        for word in sorted(following):
            out.write("\t".join([word] + following[word]) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
