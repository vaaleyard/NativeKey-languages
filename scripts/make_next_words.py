#!/usr/bin/env python3
"""Builds a frequency list and a next-word list from subtitle text.

Usage:
    scripts/make_next_words.py <"word count" list> <frequency.txt> <next_words.txt> < subtitles

scripts/build_pack.py runs it; the NativeKey repository keeps the same script in Scripts/.

The frequency list starts from FrequencyWords ("word count" per line), cleaned:
- FrequencyWords splits contractions ("don" and "'t"); the fragments go, and contractions
  counted in the subtitles ("don't") come in, scaled to FrequencyWords' counts.
- A spelling without its accents or apostrophe goes when the full one is at least
  FOLD_RATIO times as common: "nao" next to "não", "dont" next to "don't".
- Words with letters the language's common words never use go: "não" in English.
  Apostrophes stay only where contractions are at least CONTRACTION_SHARE of the words.
- Words in another script go. The most common FREQUENCY_SIZE remain, one per line.

Reads one subtitle line per input line, from the OpenSubtitles 2018 corpus in OPUS
(the same subtitles FrequencyWords counts), and counts which word follows which.
Only words directly next to each other count: punctuation between them breaks the
pair. Pairs with a word outside <frequency list> are dropped, which also drops
numbers, names and typos.

Each output line is a word followed by its most common next words, tab-separated
and most common first. Lines keyed by two words ("i don't") hold what follows that pair,
for pairs of common words (both among the TRIGRAM_WORDS most common) seen at least
TRIGRAM_CONTEXT times. The line with an empty first field holds sentence starts.
Words keep the casing they usually have mid-sentence ("I", "Paris").
"""

import collections
import re
import sys
import unicodedata

# The strip predicts three words; the rest favor matching words while one is typed. Rarer pairs are noise.
PER_WORD = 25
FREQUENCY_SIZE = 50_000
FOLD_RATIO = 10
CONTRACTION_SHARE = 0.005
TRIGRAM_WORDS = 1_000
TRIGRAM_CONTEXT = 200
PER_PAIR = 10
MIN_COUNT = 3
# Letters with inner apostrophes or hyphens, or a run of anything else. "don't" stays one
# token, so it is not mistaken for "don".
TOKEN = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*|[^\w\s]+|\w+")


def script(word):
    """CYRILLIC, LATIN, or None for a word that mixes scripts ("чeм" with a Latin e)."""
    scripts = {unicodedata.name(c, "").split(" ")[0] for c in word if c.isalpha()}
    return scripts.pop() if len(scripts) == 1 else None


def fold(word):
    """Without accents, apostrophes or case: "Não" and "nao", "don't" and "dont" meet."""
    decomposed = unicodedata.normalize("NFD", word.lower())
    return "".join(c for c in decomposed if c.isalpha() and not unicodedata.combining(c))


def read_counts(path):
    counts = collections.Counter()
    for line in open(path, encoding="utf-8"):
        parts = line.split()
        if len(parts) != 2 or not parts[1].isdigit():
            continue
        word = unicodedata.normalize("NFC", parts[0].lower()).replace("’", "'")
        if word.startswith("'") or not all(c.isalpha() or c in "'-" for c in word):
            continue
        counts[word] += int(parts[1])
    return counts


def clean(counts, contractions, sample):
    """The frequency list: FrequencyWords plus counted contractions, without the noise."""
    common = [w for w, _ in counts.most_common(100)]
    scale = sum(counts[w] for w in common) / max(1, sum(sample[w] for w in common))
    floor = counts.most_common(FREQUENCY_SIZE)[-1][1]
    # Letters only where the language's own common words use them ("não" leaves English),
    # and the apostrophe only where contractions are common ("don't" leaves Portuguese).
    # Decomposed, so Hangul syllables count by their jamo and "ã" by its tilde.
    alphabet = {c for w, _ in counts.most_common(1000) for c in unicodedata.normalize("NFD", w)} | {"-"}
    if sum(contractions.values()) >= CONTRACTION_SHARE * sum(sample.values()):
        alphabet.add("'")
    for word, n in contractions.items():
        if n * scale >= floor:
            counts[word] = max(counts[word], round(n * scale))
    language_script = collections.Counter(map(script, common)).most_common(1)[0][0]
    candidates = {
        w: n for w, n in counts.items()
        if script(w) == language_script and set(unicodedata.normalize("NFD", w)) <= alphabet
    }
    best = {}
    for word, n in candidates.items():
        key = fold(word)
        if n > candidates.get(best.get(key), 0):
            best[key] = word
    kept = [
        word for word, n in sorted(candidates.items(), key=lambda item: -item[1])
        if not (best[fold(word)] != word and candidates[best[fold(word)]] >= FOLD_RATIO * n)
    ]
    return kept[:FREQUENCY_SIZE]


def main(frequency_words_path, frequency_output, output_path):
    counts = read_counts(frequency_words_path)
    sample = collections.Counter()
    contractions = collections.Counter()
    pairs = collections.Counter()
    starts = collections.Counter()
    casings = collections.defaultdict(collections.Counter)
    triples = collections.Counter()
    common_words = {w for w, _ in counts.most_common(TRIGRAM_WORDS)}

    # One pass: pairs are counted for every candidate word (FrequencyWords' or a
    # contraction), then kept only when both words survive the cleaning.
    for number, line in enumerate(sys.stdin):
        # Rare triples are dropped now and then, or they would fill the memory.
        if number % 2_000_000 == 1_999_999:
            triples = collections.Counter({k: n for k, n in triples.items() if n > 1})
        line = unicodedata.normalize("NFC", line.strip().lstrip("-– ").strip())
        before = None
        previous = None
        sentence_start = True
        for token in TOKEN.findall(line):
            token = token.replace("’", "'")
            key = token.lower()
            sample[key] += 1
            if "'" in key:
                contractions[key] += 1
            elif key not in counts:
                before = None
                previous = None
                sentence_start = token in {".", "?", "!", "...", "?!", "!?"}
                continue
            if sentence_start:
                starts[key] += 1
            else:
                casings[key][token] += 1
            if previous:
                pairs[previous, key] += 1
                # Contractions are split in FrequencyWords, so they count as common here.
                if before and (before in common_words or "'" in before) and (previous in common_words or "'" in previous):
                    triples[before, previous, key] += 1
            before = previous
            previous = key
            sentence_start = False

    words = clean(counts, contractions, sample)
    with open(frequency_output, "w", encoding="utf-8") as out:
        out.write("\n".join(words) + "\n")
    rank = {word: r for r, word in enumerate(words)}
    starts = collections.Counter({w: n for w, n in starts.items() if w in rank})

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
        if a not in rank or b not in rank:
            continue
        if len(following[a]) < PER_WORD and predictable(b):
            following[a].append(display(b))

    context = collections.Counter()
    for (a, b, _), count in triples.items():
        context[a, b] += count
    for (a, b, c), count in sorted(triples.items(), key=lambda item: -item[1]):
        if count < MIN_COUNT:
            break
        key = f"{a} {b}"
        if context[a, b] >= TRIGRAM_CONTEXT and a in rank and b in rank and c in rank \
                and len(following[key]) < PER_PAIR and predictable(c):
            following[key].append(display(c))

    with open(output_path, "w", encoding="utf-8") as out:
        openers = [display(w) for w, _ in starts.most_common() if predictable(w)][:PER_WORD]
        out.write("\t".join([""] + openers) + "\n")
        for word in sorted(following):
            out.write("\t".join([word] + following[word]) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
