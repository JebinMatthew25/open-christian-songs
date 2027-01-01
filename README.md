# Open Christian Songs

An open collection of Christian song lyrics, Tamil and English to start (any language
welcome), as plain-text files anyone can read, correct and add to.

With thanks to **[mcruncher](https://github.com/mcruncher/worshipsongs-db-dev)** and
the [Worship Songs](https://github.com/mcruncher/worshipsongs-android) app team, whose
diligent work over many years is the source of the starting data, and to the
**[CSI Devakottai church app](https://github.com/rajkumar171284/csi-devakottai-church-app)**,
whose song list brought in the public-domain Paamaalai and Keerthanai songs, and to
S. K. Rajan (Dohnavur), whose e-books of the
[Paamaalai](https://archive.org/details/tamil-christian-ebook-01-pamalai) and the
[Kristhava Keerthanaigal](https://archive.org/details/tamil-christian-ebook-07_202302)
are the source of the Paamaalai hymns and the songbooks' details. The Paamaalai is
published by the Christian Literature Society (CLS), Chennai.

## Features

- **2,100+ songs** in `songs/<language>/`, one file per song: lyrics, romanized lines
  (Tamil in English letters), songbook numbers, authors and recordings
- **Search that forgives spelling**: `yesuvin naamam`, `yaesuvin namam` and
  `இயேசுவின் நாமமே` find the same song (rules in `search-rules/`)
- **One JSON file for apps**: every release publishes `songs.zip` (see below)

## Disclaimer

- **The lyrics belong to their authors and copyright holders.** This project claims no
  ownership of them. Each song credits its authors, songbooks and recordings where known.
- **For worship and personal use.** The collection is free and non-commercial: it exists
  so that people can find, read and sing these songs. Nothing here is sold.
- **Not affiliated with or endorsed by** any author, ministry, publisher or app named here.
- **Please support the original works**: buy the songbooks, use the official apps, and
  listen to the official recordings linked in each song.
- **Rights holders are welcome.** If a song of yours is here and you want it credited
  differently, linked to your official source, or removed, see [TAKEDOWN.md](TAKEDOWN.md).
  We act promptly and gladly.
- **Accuracy**: the lyrics were typed by volunteers and may contain mistakes.
  Corrections are welcome.

Details: [NOTICE.md](NOTICE.md).

## Add or fix a song

Open an issue with the **Add or fix a song** form, or edit a file and open a pull request.
See [CONTRIBUTING.md](CONTRIBUTING.md), the format in [SPEC.md](SPEC.md), and how songs are
checked against their songbooks in [EDITING.md](EDITING.md).

## Use the songs in an app

Download the latest release:
`https://github.com/JebinMatthew25/open-christian-songs/releases/latest/download/songs.zip`
It holds `songs.json`: every song with its sections and lines, plus ready-made search
keys and the search rules to apply to a user's query. The fields are described at the top
of `tools/export.py`.

Apps using it: [Christian Songs for KOReader](https://github.com/JebinMatthew25/christiansongs.koplugin) (Kindle, Kobo, Android and other e-readers).

## Repository

```
songs/          the songs, one file per song, by language
SPEC.md         the song file format
EDITING.md      how songs are taken from songbooks and checked
search-rules/   how spellings are matched in search, per language
rights/         sourced evidence behind each song's rights field
withdrawn.txt   songs removed after a takedown request
tools/
  validate.py   python -m tools.validate songs
  export.py     python -m tools.export dist/songs.zip
  search_keys.py
  importers/    imports: mcruncher/worshipsongs-db-dev (the starting data), and the
                Paamaalai and Keerthanai list of the CSI Devakottai church app
```

To bring in what mcruncher changed since we last did (the commit is kept in
`tools/importers/mcruncher.py` as `SYNCED`), clone their repository and run
`python -m tools.importers.mcruncher update path/to/worshipsongs-db-dev`. Their new
songs are added and their changes applied where our files still have what was imported;
a song we have edited in the same place is listed for review instead.

The Paamaalai and Keerthanai songs came from the church app's `songs.json`:
`python -m tools.importers.csi_songbook path/to/songs.json` adds songs we lack (with
`~` lines), adds book numbers and missing verses to songs we have, and reports anything
a person should check. Running it again adds nothing twice.

`python -m tools.importers.book_meta` adds what the songbooks print about each song: its
topic from the book's contents (`book_sections.yaml`), and for Kristhava Keerthanaigal the
raga and tala, and its number in older editions (`keerthanai_headings.json`).

The tools need Python 3 with PyYAML. Tool code is MIT licensed (`LICENSE`).
