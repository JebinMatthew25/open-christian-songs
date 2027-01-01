# Open Christian Songs (OCS) — Song Format, version 1

One song per file: `songs/<lang>/<name>.md`

- `<lang>` is the song's language: `ta`, `en`, `ml`, …
- `<name>` is just a label, e.g. `naan-yesuvin-pillai.md`. It can be renamed.

## Example

```markdown
---
spec: 1
id: OCS-01042
title: நான் இயேசுவின் பிள்ளை
title_rom: Naan Yesuvin Pillai
books:
  - Jebathoatta Jeyageethanggal / 176
topics:
  - praise
---

### c1
நான் இயேசுவின் பிள்ளை
~ Naan yaesuvin pillai
= I am Jesus' child
பயமே இல்லை (x2)
~ Payamey illai

### v1
தெரிந்து கொண்டார்
~ Therinthu kondaar

### c1
```

## Header

Required: `spec`, `id`, `title`. Everything else is optional.

| Key | Value |
|---|---|
| `spec` | `1` |
| `id` | Song id, e.g. `OCS-01042`. Leave empty for a new song; it is numbered after merge. Never changes. |
| `title` | Title in the song's own script |
| `title_rom` | Title in English letters |
| `aka` | Other names of the song |
| `lang` | Rarely needed: `[ta, en]` for a song that mixes Tamil and English lines, `ta-Latn` for Tamil typed only in English letters |
| `translation_of` | Id of the song this was translated from |
| `variant_of` | Id of the song this is a version of |
| `authors` | Writers, e.g. `Isaac Watts (words 1719)` |
| `translators` | Translators |
| `artists` | Singers or ministries |
| `books` | Songbooks, with the song's number if it has one: `Book name / 176` |
| `albums` | Recordings the song is on (cassettes, CDs): `Album name Vol. 3` |
| `topics` | What the song is about: `praise`, `prayer`, `burden-for-souls` |
| `scripture` | Bible references, e.g. `John 3:16` |
| `tune` | Tune name, or raga and tala |
| `glossary` | Meanings of hard words, one per line: `word = meaning` (e.g. as a songbook prints them in footnotes) |
| `youtube` | Links to recordings |
| `rights` | `public_domain`, `licensed`, `permission`, `copyrighted` or `unknown` (default) |
| `copyright` | Copyright notice as printed |
| `license` | Licence, e.g. `CC-BY-4.0` |
| `ccli` | CCLI number |
| `sources` | Where the lyrics came from |
| `notes` | Anything else |
| `merged_into` | Only in a leftover file after two songs were merged: the id of the song that remains |

**Writing values:**

- For several values, write one per line starting with `- ` (as `books` and `topics` above).
  A single value can stay on the same line: `topics: praise`.
- Put a value in quotes if it contains `: ` or ` #`:
  `notes: "Source: CSI Hymnal"`.

## Lyrics

| Write | Meaning |
|---|---|
| `### v1` | A section: `v` verse, `c` chorus, `p` pre-chorus, `b` bridge, `o` other, plus a number |
| `### c1` with nothing under it | Sing that section again |
| a line | A lyric line |
| `~ text` | How to say the line above, in English letters |
| `= text` | Meaning of the line above in English (`=ta text` for Tamil, etc.) |
| `(x2)` | Repeat the line (or the section, if written after the heading) |

Sections are sung in the order they appear. Don't type verse numbers like `1.`.
A long line's `~` may continue on the next line with another `~`.

## Rules

- `rights` is about the text in this file. A translation can be published only if its
  original can be too.
- First lines, search keys and indexes are generated automatically. Don't type them.
- Chords are not part of the song file.

---

## Appendix: for tool builders

- **Files**: UTF-8, NFC, LF line endings. The header is YAML front matter. Read every value
  as a string (no booleans, numbers or dates; e.g. PyYAML `BaseLoader`). List keys (`aka`,
  `authors`, `translators`, `artists`, `books`, `albums`, `topics`, `scripture`, `glossary`, `youtube`,
  `sources`, `notes`) also accept a single string. A `glossary` entry is split at its first ` = `.
- **Ids**: `OCS-` + 5 digits (more when needed). A workflow on the main branch assigns the
  next number to merged files with an empty `id`, one merge at a time. Imported songs keep
  their source numbers (mcruncher song 176 → `OCS-00176`); new numbers continue after the
  highest. A merged leftover file has only `spec`, `id` and `merged_into`, and no lyrics.
- **Credits**: `Name`, then optionally `(role year)` with role `words`, `music` or
  `words music`; life dates `(1674-1748)` are also accepted.
- **Books**: split at the last ` / `; the number may be missing.
- **Headings**: `### <code><number> [label] [(xN)]`, code one of `v c p b i e o` (`i`
  intro, `e` ending), number defaults to 1. A heading with no lines repeats the earlier
  section of the same name; it is an error if there is none. The same name with lines
  twice is an error.
- **Lines**: `~` and `=` lines must directly follow their lyric line. Consecutive `~` lines
  are shown as separate lines and joined with a space for search. `- 2`, `(2)`, `2x`,
  `x2` at the end of a line mean `(x2)`; tools rewrite them. A lyric line that would start
  with `~`, `=` or `#` is written with a leading `\`. `<!-- … -->` comments are ignored.
  Square brackets in lyrics are plain text.
- **Languages**: lyric lines use the folder language; in a `lang: [ta, en]` song a line's
  language is the script of most of its letters. `~` lines are `<lang>-Latn`.
- **Versioning**: readers refuse an unknown `spec` and ignore unknown keys; the repository
  validator rejects unknown keys. The export read by apps (`songs.json`) carries its own
  `export_version`.
- **Validator errors**: missing required keys, unknown keys, bad `id` or links, bad
  headings, `~`/`=` without a lyric line, invalid `rights`, YAML that does not parse,
  a song whose id is in `withdrawn.txt`. **Warning**: a song whose title matches a
  withdrawn song's title.
  **Warnings**: legacy Tamil font encoding, typed verse numbers, missing `rights`,
  possible duplicates.

---

## Future: chords (rough idea, to be worked out later)

Not part of version 1. A rough direction only; details may change.

Chords would live in separate **arrangement** files, never in the song file, because one
song can be played in many keys and ways:

```
songs/ta/naan-yesuvin-pillai.md            lyrics (unchanged)
arrangements/OCS-01042/sunday-team.md    one way of playing it
arrangements/OCS-01042/youth.md          another
```

An arrangement uses the same syntax as a song, plus chords:

```markdown
---
spec: 1
song: OCS-01042
name: Sunday team
key: G
capo: 0
tempo: 84
---

### i1 Intro
| G | D | Em | C |

### c1
[G]நான் இயேசுவின் [D]பிள்ளை
~ [G]Naan yaesuvin [D]pillai

### v1
{key: A}
[A]தெரிந்து கொண்டார்
```

- `[G]` chords on the lyric line, the `~` line, or both.
- `{key: A}` for a key change; `| G | D |` for chord-only lines.
- The validator would compare an arrangement's lyrics (chords removed) with the song and
  flag arrangements that no longer match after a correction.
- Exported as ChordPro.

---

## Changes

Each song file states the version it follows (`spec: 1`). Small, compatible changes are
listed here and keep the version. A change that existing files would break raises the
version: the previous text stays available as the git tag `spec-v<N>`, and a migration
updates every song in the same commit.

- **1** (2026-12) — current version: YAML header, `OCS-` ids, `~` romanization and `=`
  meaning lines, sections in sung order with empty headings to repeat.

