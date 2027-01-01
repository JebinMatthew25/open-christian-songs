# Editing guide

How songs are brought in from songbooks and checked, and the choices we follow. The file
format is in [SPEC.md](SPEC.md); how to send a change is in [CONTRIBUTING.md](CONTRIBUTING.md).

## 1. Sources

- Every song says where its words came from (`sources`), and `notes` say anything a reader
  should know: what the book prints differently, why its `rights` are what they are.
- Songbooks and datasets we used are credited in [NOTICE.md](NOTICE.md) and the README.
- Prefer a source in modern Unicode Tamil (a typed e-book) over an old scan, and check it
  against the printed page where the text is unclear.

## 2. Rights

- `public_domain` only with a reason written in `notes`: the writer died 60 or more years
  ago (India), or the song was printed without a writer's name 60 or more years ago, with
  the book or source that shows it.
- Otherwise `unknown`, with what is known in `notes` (e.g. the book's own account of who
  translated its hymns). `copyrighted` when an owner is known.
- When adding a book's songs that we don't have: a writer who died by 1965 ->
  `public_domain` (the printed name must match the known writer exactly, initials
  included); no writer printed, or a writer whose death year we can't find -> `unknown`,
  with the writer credited as printed. A writer known to have died after 1965 ->
  `copyrighted`, with a `copyright` line and a note saying until when; a songbook hymn
  sung freely in churches is still included, credited, and the rights holders can ask for
  a change or removal.
- A recording's copyright is not the words' copyright: a ministry that recorded an old
  hymn does not make its words copyrighted.
- Anyone who holds the rights to a song can ask for it to be credited, linked or removed
  ([TAKEDOWN.md](TAKEDOWN.md)); we act promptly.

## 3. Faithful to the printed page

- The words are what the book prints: its spelling, spacing and punctuation, even where
  they look odd. Where the book's spelling is only a different style of the same word
  (எந்தன்/என்தன், நித்ய/நித்திய, grantha letters), a song we already had keeps its own.
- **Typing mistakes** in our text (a wrong, missing or extra letter, a missing joining
  letter ப் த் க் ச், words wrongly joined or split, stray quote marks) are corrected to the page.
- **Clear misprints in the book** (அல்லுலூயா, கீரிடத்தை) are corrected, and a note records
  exactly what the page prints: `Paamaalai 136 prints "அல்லுலூயா", a misprint; we have
  "அல்லேலூயா".` If the right word is not certain, we keep what is printed.
- Words are never modernised or reworded. In keerthanai and hymns the syllables follow the
  metre; changing யேசு to இயேசு or ஆரும் to யாரும் changes how the line is sung.

## 4. When our copy and the book differ

| Difference | What we do |
|---|---|
| 1–3 words worded differently | Keep ours; a note gives the book's line |
| 4 or more, or a verse worded differently | The book's version becomes its own song (a variant) |
| Verses the book has and ours lacks | Add them |
| Verses ours has and the book lacks | Keep them |
| Verse order | Follow the book |
| A verse with its own refrain | Give it its own chorus section |

**Variants** are separate files named after their source: `<song>-paamaalai.md`, with the
same title and `variant_of: <id of the song we had>`. The songbook number goes with the
version that book prints. A second translation printed in the same book is a variant too.

**The same song?** Two texts are one song only if every line of the first verse agrees
(spelling aside); songs that share their first two lines can be different hymns.

## 5. What we take from a songbook besides the words

- `books`: `Book name / number`. A number from an older edition goes in a note.
- `tune`: for hymns, the tune printed in the heading with its metre: `Surrey (9, 8, 9, 8, 8, 8)`;
  for keerthanai, the raga and tala: `முகாரி, சாபு தாளம்`.
- The heading (original hymn and tune, in English letters) goes in a note as printed.
- `topics`: from the book's contents, each section mapped to a topic in
  `tools/importers/book_sections.yaml`.
- `authors`: as the book prints them at the end of the song, in English letters.
- `glossary`: the meanings of hard words that the book prints as footnotes, one per entry,
  `word = meaning`, copied as printed.
- Lines the book prints with a hymn that are not sung are not lyrics, but are kept:
  a Bible verse printed above it gives `scripture` (the reference) and a note with the
  words as printed (e.g. the seven words from the cross, Paamaalai 115–121); notes such as
  "(252-254, 256 பாக்களும் பொருத்தமானவை)" become `The Paamaalai notes that hymns 252-254,
  256 are also suitable.`; a singing instruction is copied into a note as printed.

## 6. English-letter (`~`) lines

- Every Tamil line gets a `~` line. Imported songs get them from a fixed spelling rule
  (`romanize` in `tools/importers/csi_songbook.py`): Thaevaa, Yaesu, Karththar; each word
  capitalised; punctuation kept. A changed Tamil line gets its `~` line written again.
- Titles get `title_rom` the same way.

## 7. How a book is brought in and checked

1. A script lines our songs up with the book's text and lists the differences.
2. Readers compare each difference, or read the hymn, from images of the printed pages,
   copying exactly what is printed and noting anything doubtful.
3. A second check compares every line with an independent machine reading of the book;
   lines that do not agree are looked at again on the page.
4. Rules 3 and 4 above decide each difference; doubts that need the printed book are kept
   in a list for a person to settle.
5. `python -m tools.validate songs` must pass, and every change is one commit saying what
   was done and why.

The importers in `tools/importers/` (`mcruncher.py`, `csi_songbook.py`, `book_meta.py`) can be
run again: they add nothing twice and report what needs a person.
