"""Export the collection as one JSON file for apps.

  python -m tools.export dist/songs.zip        songs.json, zipped (what releases publish)
  python -m tools.export dist/songs.json       plain JSON

songs.json:
  format, export_version   what this file is; apps refuse an export_version they don't know
  spec                     song format version (SPEC.md)
  built, songs_count
  search_rules             {lang: rules}, from search-rules/; apps apply them to queries
  songs                    one object per song:
    id, title, title_rom, aka, translation_of, variant_of, authors, translators, artists,
    books, albums, topics, scripture, tune, youtube, rights, copyright      as in the song file
    glossary   [{word, meaning}], from the song file's "word = meaning" entries
    lang       always present: the song's languages, main language first
    sections   [{name, label, repeat, recall, lines: [{text, rom, meaning, repeat}]}]
               a section with recall: true repeats the earlier section of that name
    search     search keys made with search-rules/ (see tools/search_keys.py):
               title [keys of title, title_rom, aka], first (first line of the first
               verse), chorus (first line of the first chorus), lines [one per lyric line,
               in order, repeats not included]
Songs merged into another (merged_into) are left out.
"""
import datetime, json, sys, zipfile
from pathlib import Path

from tools.search_keys import load_rules, make_key, rules_path
from tools.validate import load_dir, to_json

EXPORT_VERSION = 1
FIELDS = ['id', 'title', 'title_rom', 'aka', 'lang', 'translation_of', 'variant_of', 'authors', 'translators',
          'artists', 'books', 'albums', 'topics', 'scripture', 'tune', 'glossary', 'youtube', 'rights', 'copyright']


def song_export(s, key):
    j = to_json(s); h = j['header']
    song = {k: h[k] for k in FIELDS if h.get(k)}
    if song.get('glossary'):
        song['glossary'] = [dict(zip(('word', 'meaning'), (x.strip() for x in g.split(' = ', 1)))) for g in song['glossary']]
    song['lang'] = h.get('lang') or [s.path.parent.name]  # main language first
    sections = []
    for sec in j['sections']:
        lines = []
        for l in sec['lines']:
            d = {'text': l['text']}
            if l.get('rom'): d['rom'] = ' '.join(l['rom'])
            if l.get('meaning'): d['meaning'] = l['meaning']
            if l.get('repeat', 1) > 1: d['repeat'] = l['repeat']
            lines.append(d)
        x = {'name': sec['name'], 'lines': lines}
        if sec.get('label'): x['label'] = sec['label']
        if sec['repeat'] > 1: x['repeat'] = sec['repeat']
        if sec.get('recall'): x['recall'] = True; x['lines'] = []
        sections.append(x)
    song['sections'] = sections
    first = [x for x in sections if not x.get('recall')]
    verse = next((x for x in first if x['name'][0] == 'v'), first[0] if first else None)
    chorus = next((x for x in first if x['name'][0] == 'c'), None)
    line_key = lambda l: key(l['text'] + ' ' + l.get('rom', ''))
    song['search'] = {
        'title': [k for k in [key(h['title']), key(h.get('title_rom') or '')] + [key(a) for a in h.get('aka') or []] if k],
        'first': line_key(verse['lines'][0]) if verse and verse['lines'] else '',
        'chorus': line_key(chorus['lines'][0]) if chorus and chorus['lines'] else '',
        'lines': [line_key(l) for x in first for l in x['lines']],
    }
    return song


def export(songs_dir):
    songs_dir = Path(songs_dir)
    rules = load_rules(rules_path(songs_dir))
    key = make_key(rules)
    songs = load_dir(songs_dir)
    errors = [e for s in songs for e in s.errors]
    if errors: sys.exit(f'{len(errors)} validation errors; run python -m tools.validate {songs_dir}')
    out = [song_export(s, key) for s in songs if 'merged_into' not in s.header]
    out.sort(key=lambda x: (x.get('title_rom') or x['title']).lower())
    return {'format': 'open-christian-songs', 'export_version': EXPORT_VERSION, 'spec': '1',
            'built': datetime.date.today().isoformat(), 'songs_count': len(out),
            'search_rules': {'ta': rules}, 'songs': out}


def main(dest, songs_dir='songs'):
    data = json.dumps(export(songs_dir), ensure_ascii=False, separators=(',', ':'))
    dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.suffix == '.zip':
        with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z: z.writestr('songs.json', data)
    else:
        dest.write_text(data, encoding='utf-8')
    print(f'{dest}: {len(data.encode()) // 1024} KB of JSON')


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    main(*sys.argv[1:])
