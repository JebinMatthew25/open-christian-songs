# Contributing

Thank you for helping. Each song is one file; adding or fixing a song touches only that file.

## Add or fix a song

- **Easiest:** open an issue with the **Add or fix a song** form and paste the lyrics.
  A maintainer turns it into a song file.
- **Directly:** edit or add a file under `songs/<lang>/` on GitHub and open a pull request.
  The format is described in [SPEC.md](SPEC.md).
  Leave `id` empty for a new song; it is numbered after merge.

Checks run on every pull request. To check your changes yourself: `python -m tools.validate songs`.

## Please

- Type lyrics as printed in a songbook or as sung; say where they came from (`sources`).
- Add romanized (`~`) lines if you can; they help people who cannot read the script.
- Write `=` meaning lines in your own words; do not copy published translations.
- Fill in `rights` only if you know it; otherwise leave it out (it means `unknown`).
- Do not add a song listed in `withdrawn.txt`.
- Bringing in or checking songs from a songbook: follow [EDITING.md](EDITING.md).

By contributing you agree that your own additions (metadata, romanizations, meanings,
corrections) are dedicated to the public domain under CC0 1.0, as described in
[NOTICE.md](NOTICE.md).
