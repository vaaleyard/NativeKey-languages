#!/usr/bin/env python3
"""Builds one language pack and its manifest entry.

Usage:
    scripts/build_pack.py <code> <work dir> <output dir>

Downloads the FrequencyWords list and the OpenSubtitles text named in languages.json,
builds frequency.txt and next_words.txt, checks them, and writes <output dir>/<code>.zip
plus <output dir>/<code>.json, the pack's manifest entry. The zip is reproducible: the
same lists give the same bytes and the same sha256.
"""

import hashlib
import json
import pathlib
import shlex
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
FREQUENCY_URL = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/{0}/{0}_{1}.txt"
OPUS_URL = "https://object.pouta.csc.fi/OPUS-OpenSubtitles/v2018/mono/{0}.txt.gz"
SUBTITLE_LINES = 20_000_000
# Small languages have short lists; below these, a pack is not worth shipping.
MIN_WORDS = 1_000
MAX_WORDS = 50_000

NOTICE = """# {code}

`frequency.txt` is adapted from the 50k list of
[FrequencyWords](https://github.com/hermitdave/FrequencyWords) by Hermit Dave, built from
OpenSubtitles 2018 (`content/2018/{fw}/{fw}_{size}.txt`, first {max_words:,} words). Adaptation: lowercased,
NFC-normalized, words in another script or with letters foreign to the language dropped, spellings folded to the ones the keyboard types, entries with digits or symbols and duplicates removed; contraction fragments replaced by the contractions counted in the subtitles below, where contractions are common; spellings without accents or apostrophe dropped when the full one is ten times as common; counts dropped; one
word per line, most frequent first.

`next_words.txt` is built by `scripts/make_next_words.py` from the first {lines:,} lines of
the OpenSubtitles 2018 corpus in
[OPUS](https://opus.nlpl.eu/OpenSubtitles/corpus/version/OpenSubtitles) (`mono/{opus}.txt.gz`).
Subtitles come from [opensubtitles.org](https://www.opensubtitles.org/). Only counts of
adjacent words are kept, never the text; pairs are kept when both words are in
`frequency.txt` and occur at least three times; each word keeps its 25 most common next words, and pairs of common words seen at least 200 times the 10 that most often follow them.

P. Lison and J. Tiedemann (2016). OpenSubtitles2016: Extracting Large Parallel Corpora from
Movie and TV Subtitles. LREC 2016.

Both lists are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
"""


def run(command):
    subprocess.run(command, shell=True, check=True, executable="/bin/bash")


def check(directory):
    words = (directory / "frequency.txt").read_text(encoding="utf-8").splitlines()
    if len(words) < MIN_WORDS:
        sys.exit(f"frequency.txt has only {len(words)} words")
    data = (directory / "next_words.txt").read_bytes()
    lines = data.split(b"\n")
    if lines[-1] != b"":
        sys.exit("next_words.txt must end with a newline")
    keys = [line.split(b"\t", 1)[0] for line in lines[:-1]]
    if any(a >= b for a, b in zip(keys, keys[1:])):
        sys.exit("next_words.txt keys must rise strictly by UTF-8 bytes")
    return len(words), len(keys)


def main(code, work, output):
    language = next(entry for entry in json.loads((ROOT / "languages.json").read_text()) if entry["code"] == code)
    work = pathlib.Path(work) / code
    output = pathlib.Path(output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    fw, opus = language["frequencyWords"], language["opus"]
    fold = f"| python3 {ROOT}/scripts/fold.py {shlex.quote(json.dumps(language['fold']))} " if "fold" in language else ""
    size = language.get("frequencyList", "50k")
    run(f"curl -sSfL {FREQUENCY_URL.format(fw, size)} {fold}| python3 {ROOT}/scripts/make_frequency.py {shlex.quote(language.get('dropLetters', ''))} "
        f"> {work}/counts.txt")
    # head closes the pipe early on purpose, which makes curl and gunzip complain; only the
    # last command's status matters.
    run(f"set +o pipefail; curl -sSL {OPUS_URL.format(opus)} 2>/dev/null | gunzip -c 2>/dev/null "
        f"| head -n {SUBTITLE_LINES} {fold}"
        f"| python3 {ROOT}/scripts/make_next_words.py {work}/counts.txt {work}/frequency.txt {work}/next_words.txt")
    (work / "NOTICE.md").write_text(NOTICE.format(code=code, fw=fw, opus=opus, lines=SUBTITLE_LINES, size=size, max_words=MAX_WORDS), encoding="utf-8")
    words, next_words = check(work)

    pack = output / f"{code}.zip"
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in ["frequency.txt", "next_words.txt", "NOTICE.md"]:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, (work / name).read_bytes())

    entry = {
        "code": code,
        "version": language["version"],
        "file": pack.name,
        "size": pack.stat().st_size,
        "unpackedSize": sum((work / name).stat().st_size for name in ["frequency.txt", "next_words.txt", "NOTICE.md"]),
        "sha256": hashlib.sha256(pack.read_bytes()).hexdigest(),
        "words": words,
        "nextWords": next_words,
    }
    (output / f"{code}.json").write_text(json.dumps(entry, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(entry))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
