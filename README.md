# NativeKey languages

Language packs for the NativeKey keyboard. The app downloads a pack when someone adds the
language and deletes it when they remove it; the keyboard itself never uses the network.

## Packs

Each Release holds:

- `manifest.json`: the release tag and, per pack, its code, version, zip size, unpacked
  size, sha256 and list sizes. The newest one is at
  `releases/latest/download/manifest.json`.
- `<code>.zip`: `frequency.txt` (one word per line, most frequent first), `next_words.txt`
  (a word or a pair of words, then the most common next words, tab-separated; sorted by UTF-8 key, with
  sentence starts on the line whose key is empty) and `NOTICE.md`.

The zips are reproducible: the same lists give the same sha256.

## Adding a language

Add an entry to `languages.json` with its code, the FrequencyWords and OPUS names, a
`version` (raise it to republish), and, if needed, a `fold` map of characters to the ones
the keyboard types. A push to `main` builds every pack and publishes a Release; so does
**Actions → Release packs → Run workflow**.

To build one pack locally:

    scripts/build_pack.py ro_RO work out

## License

The packs are under CC BY-SA 4.0; see `NOTICE.md`.
