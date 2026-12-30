"""Import of mcruncher/worshipsongs-db-dev (an OpenLP sqlite database) into song files,
and updates from it later.

  python -m tools.importers.mcruncher path/to/songs.sqlite songs
      The first import (how the starting data was made). It overwrites the song files,
      including any edits made since: only use it on a fresh data folder.

  python -m tools.importers.mcruncher update path/to/worshipsongs-db-dev [songs]
      Bring in what changed in their repository since SYNCED (a clone with its history).
      Both versions are imported as above, into a temporary folder, and compared song by
      song (by mcruncher id): a new song is added; a changed field or lyrics replace ours
      only where ours is still what was imported, else they are listed for review; a song
      gone from theirs is listed, never deleted. SYNCED then names their latest commit.

Reads rights/authors.yaml and search-rules/ta.yaml next to the songs folder.
Writes a review report to stdout.
"""
import contextlib, io, json, re, sqlite3, shutil, subprocess, sys, tempfile, collections, unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from tools.search_keys import load_rules, make_key, rules_path

# their commit our songs were last brought up to date with (update rewrites this line)
SYNCED = '37818d1781c1b7a609d42dae0cfd08039be0e723'  # 2026-09-01

skel = None  # search-key function, set in main() from search-rules/ta.yaml

TAMIL = re.compile('[\u0B80-\u0BFF]')
REP = re.compile(r'\s*(?:[-–]\s*\(?\s*(\d)\s*\)?\s*[xX×]?|\(\s*[-–]?\s*[xX×]?\s*(\d)\s*[xX×]?\s*\)|[xX×]\s*(\d)|(\d)\s*[xX×]|\(\s*[xX×]\s*(\d)\s*\))\s*$')
BARE_REP = re.compile(r'^\s*[-–]?\s*\(?\s*(?:[xX×]\s*(\d)|(\d)\s*[xX×]?)\s*\)?\s*$')
YT = re.compile(r'https?://(?:www\.)?(?:youtube\.com|youtu\.be)/\S+')


def ta_line(line):
    """A line is Tamil when most of its letters are Tamil (romanized lines may contain a stray Tamil letter)."""
    t = len(TAMIL.findall(line)); l = len(re.findall(r'[A-Za-z]', line))
    return t > 0 and t >= l


def rep_count(line):
    m = REP.search(line)
    return next(g for g in m.groups() if g) if m else None


def add_repeat(out, n):
    """Put (xN) on the last lyric line in out, if it has none."""
    for i in range(len(out) - 1, -1, -1):
        if not out[i].startswith(('~ ', '= ')):
            if not re.search(r'\(x\d+\)$', out[i]): out[i] = out[i].rstrip() + f' (x{n})'
            return True
    return False
VNUM = re.compile(r'^\s*\d+\s*[.)]\s*(?=\D)')
TYPES = {'Verse': 'v', 'Chorus': 'c'}
report = collections.defaultdict(list)


YAML_PLAIN_BAD = re.compile(r'(: |\s#|^[\[\]{}*&!|>\'"%@`,?:-]|^\s|\s$|^(y|n|yes|no|true|false|on|off|null|~)$|^[-+.\d])', re.I)


def yaml_scalar(v):
    return json.dumps(v, ensure_ascii=False) if YAML_PLAIN_BAD.search(v) else v


def yaml_field(k, v):
    if isinstance(v, list):
        return f'{k}:\n' + ''.join(f'  - {yaml_scalar(x)}\n' for x in v)
    return f'{k}: {yaml_scalar(v)}\n'


def strip_bi(name):  # "Revival {எழுப்புதல்}" -> ("Revival", "எழுப்புதல்")
    m = re.match(r'^(.*?)\s*\{(.*)\}\s*$', name or '')
    return (m.group(1).strip(), m.group(2).strip()) if m else ((name or '').strip(), None)


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:60] or 'song'


def fix_repeat(line):
    m = REP.search(line)
    if not m: return line
    n = next(g for g in m.groups() if g)
    return line[:m.start()].rstrip() + f' (x{n})'


def sounds_like(a, b):
    import difflib
    return difflib.SequenceMatcher(None, skel(a).replace(' ', ''), skel(b).replace(' ', '')).ratio() >= 0.45


def unblock(raw, title):
    """Tamil lines followed by a block of their romanized lines -> interleave them."""
    out = []; i = 0
    while i < len(raw):
        j = i
        while j < len(raw) and '{y}' in raw[j] and raw[j].rstrip().endswith('{/y}'): j += 1
        k = j
        while k < len(raw) and '{y}' not in raw[k]: k += 1
        n = j - i
        if n >= 2 and k - j == n and all(sounds_like(re.sub(r'\{/?y\}', '', raw[i + x]), raw[j + x]) for x in range(n)):
            for x in range(n): out += [raw[i + x], raw[j + x]]
            report['romanization written as a block after the Tamil lines (paired by position)'].append(title)
            i = k
        else:
            out.append(raw[i]); i += 1
    return out


def convert_section(text, song_is_ta, title, latin_lyrics=False):
    """Returns (lines_out, lang) where lines_out are OWL body lines."""
    out = []; raw = []
    for l in text.split('\n'):
        if not l.strip(): continue
        if not TAMIL.search(l) and len(l) > 60 and re.search(r'\S {2,}\S', l):  # double spaces used as line breaks
            raw += [x for x in re.split(r' {2,}', l) if x.strip()]
        else: raw.append(l)
    fixed = []
    for l in raw:
        if '{/y}' in l:
            a, b = l.replace('{y}', '').split('{/y}', 1)
            fixed.append(('{y}' + a + '{/y}' + b) if ta_line(a) else (a + b))
        else:
            l = l.replace('{y}', '')  # a {y} tag left open across lines in the source
            fixed.append(('{y}' + l + '{/y}') if ta_line(l) else l)
    raw = unblock(fixed, title)
    for i in range(len(raw) - 1 if not latin_lyrics else 0):  # romanization written before its Tamil line
        a, b = raw[i], raw[i + 1]
        nxt = raw[i + 2] if i + 2 < len(raw) else '{y}'
        if '{y}' not in a and '{y}' in b and b.endswith('{/y}') and sounds_like(b.replace('{y}', '').replace('{/y}', ''), a) \
                and ('{y}' in nxt or not sounds_like(b.replace('{y}', '').replace('{/y}', ''), nxt)):
            raw[i], raw[i + 1] = b, a
            report['romanization written before its Tamil line (swapped)'].append(f'{title}: {a}')
    has_ta = any('{y}' in l for l in raw) and not latin_lyrics
    if latin_lyrics: raw = [l.replace('{y}', '').replace('{/y}', '') for l in raw]
    lang = None if (has_ta or not song_is_ta) else 'en'
    prev_ta = False; first = True
    for l in raw:
        l = l.strip()
        mr = re.findall(r'\{r\}(.*?)\{/r\}', l)
        if mr:
            for note in mr:
                note = re.sub(r'^\(?\s*(means\s+)?|\)\s*$', '', note.strip())
                out.append('= ' + note)
            l = re.sub(r'\{r\}.*?\{/r\}', '', l).strip()
            if not l: continue
        if BARE_REP.match(l) and out:
            n = next(g for g in BARE_REP.match(l).groups() if g)
            add_repeat(out, n); report['repeat mark on its own line (applied to the line above)'].append(f'{title}: {l}')
            continue
        if '{y}' in l:
            m = re.match(r'^\{y\}(.*?)\{/y\}\s*(.*)$', l)
            ta, rom = (m.group(1), m.group(2)) if m else (l.replace('{y}', '').replace('{/y}', ''), '')
            if first and VNUM.match(ta): ta = VNUM.sub('', ta)
            first = False
            out.append(fix_repeat(ta.strip()))
            if rom:
                if rep_count(rom): add_repeat(out, rep_count(rom))
                out.append('~ ' + REP.sub('', rom).strip())
            prev_ta = not rom
        else:
            if has_ta:
                if prev_ta:
                    if first is False and VNUM.match(l): l = VNUM.sub('', l)
                    if rep_count(l): add_repeat(out, rep_count(l))
                    out.append('~ ' + REP.sub('', l).strip()); prev_ta = False
                elif out and out[-1].startswith('~ '):
                    report['romanization wrapped over 2+ lines (joined)'].append(f'{title}: {l}')
                    if rep_count(l): add_repeat(out, rep_count(l))
                    out.append('~ ' + REP.sub('', l).strip())
                else:
                    report['latin line without Tamil line above (kept as lyric)'].append(f'{title}: {l}')
                    out.append(fix_repeat(l))
            else:
                if first and VNUM.match(l): l = VNUM.sub('', l)
                first = False
                out.append(fix_repeat(l))
        if out and (out[-1][:1] in '~=>#\\' or out[-1] == '---') and not out[-1].startswith(('~ ', '> ')):
            out[-1] = '\\' + out[-1]
    if has_ta and prev_ta:
        pass
    n_ta = sum(1 for l in raw if '{y}' in l); n_rom = sum(1 for l in out if l.startswith('~ '))
    if has_ta and n_rom < n_ta:
        report['Tamil lines without romanization'].append(f'{title} ({n_ta - n_rom} lines)')
    return out, lang


def title_main(t):
    return re.sub(r'\s*\([^)]*\)\s*', ' ', t).strip()


def title_matches(ta, lat):
    import difflib
    a = skel(ta).replace(' ', ''); b = skel(lat).replace(' ', '')
    if not a or not b: return False
    return difflib.SequenceMatcher(None, a[:len(b)], b).ratio() >= 0.6 or difflib.SequenceMatcher(None, a, b).ratio() >= 0.45


def interleaved(root, title):
    """True when the Latin lines after Tamil lines are mostly English lyrics, not romanization."""
    import difflib
    pairs = []; saved = {k: list(v) for k, v in report.items()}
    for v in root.iter('verse'):
        lines, _ = convert_section(v.text or '', True, title)
        for a, b in zip(lines, lines[1:]):
            if ta_line(a) and b.startswith('~ '): pairs.append((a, b[2:]))
    report.clear(); report.update(saved)
    if not pairs: return False
    miss = sum(difflib.SequenceMatcher(None, skel(a).replace(' ', ''), skel(b).replace(' ', '')).ratio() < 0.45
               for a, b in pairs)
    return miss / len(pairs) > 0.3


RIGHTS = None
RIGHTS_FILE = None  # rights/authors.yaml next to the songs folder, set in main()


def rights_for(h, is_ta, bilingual, sid, title):
    """rights + notes for a song in a songbook, from rights/authors.yaml."""
    global RIGHTS
    if RIGHTS is None:
        import yaml
        RIGHTS = yaml.safe_load(RIGHTS_FILE.read_text())
    names = [re.sub(r'\s*\(.*', '', a) for a in dict(h).get('authors', [])]
    pd, cr = RIGHTS['public_domain'], RIGHTS['copyrighted']
    if any(n in cr for n in names):
        notes = [f'Copyrighted: {n}. {cr[n]["note"]} Source: {cr[n]["source"]}' for n in names if n in cr]
        report['rights: copyrighted (author evidence)'].append(f'{sid} {title}')
        return [('rights', 'copyrighted'), ('notes', notes)]
    if names and all(n in pd for n in names):
        notes = [f'Public domain: {n} died {pd[n]["died"]} (death year {pd[n]["confidence"]}'
                 + ('; author matched by name, please verify' if pd[n]['confidence'] != 'stated' else '')
                 + f'). Source: {pd[n]["source"]}' for n in names]
        if bilingual or (not is_ta and any(n not in ('W. Spencer Walton',) for n in names)):
            report['rights: unknown (translation of a public-domain text)'].append(f'{sid} {title}')
            return [('notes', ['Original author is public domain; the rights of this translation are unknown.'] + notes)]
        report['rights: public_domain (author died 1965 or earlier)'].append(f'{sid} {title}')
        return [('rights', 'public_domain'), ('notes', notes)]
    return []


def main(db, outdir):
    global RIGHTS_FILE, skel
    skel = make_key(load_rules(rules_path(outdir)))
    out = Path(outdir); RIGHTS_FILE = out.resolve().parent / 'rights' / 'authors.yaml'; c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    books = {i: strip_bi(n)[0] for i, n in c.execute('select id,name from song_books')}
    topics = {i: strip_bi(n)[0] for i, n in c.execute('select id,name from topics')}
    authors = {i: strip_bi(n)[0] for i, n in c.execute('select id,display_name from authors')}
    sb = collections.defaultdict(list); st = collections.defaultdict(list); sa = collections.defaultdict(list)
    for b, s, e in c.execute('select songbook_id,song_id,entry from songs_songbooks'): sb[s].append((books[b], e))
    for s, t in c.execute('select song_id,topic_id from songs_topics'): st[s].append(topics[t])
    for a, s, typ in c.execute('select author_id,song_id,author_type from authors_songs'): sa[s].append((authors[a], typ))
    used = set(); ids = set(); books_all = set(books.values())
    for sid, title, alt, lyrics, order, copyright, comments, ccli in c.execute(
            'select id,title,alternate_title,lyrics,verse_order,copyright,comments,ccli_number from songs order by id'):
        meta = {}
        for k, v in re.findall(r'^(\w+)=(.*)$', comments or '', re.M): meta[k.lower().replace('tite', 'title')] = v.strip()
        is_ta = bool(TAMIL.search(lyrics)); lang = 'ta' if is_ta else 'en'
        i18n = meta.get('i18ntitle', '')
        tanglish = not is_ta and bool(TAMIL.search(i18n))  # Tamil song typed only in English letters
        root = ET.fromstring(lyrics.encode())
        latin_lyrics = is_ta and interleaved(root, title)
        if latin_lyrics: report['English and Tamil lines interleaved (English kept as lyrics, lang: [ta, en])'].append(f'{sid} {title}')
        secs = {}; seq = []
        for v in root.iter('verse'):
            code = TYPES.get(v.get('type'), v.get('type'))
            name = f'{code}{v.get("label") or 1}'
            lines, slang = convert_section(v.text or '', is_ta, title, latin_lyrics)
            num = v.get('label') or '1'
            vn = re.compile(rf'^(\\?(?:~ )?)\s*{re.escape(num)}\s*[.)]\s*(?=\D)')
            lines = [vn.sub(r'\1', l) if not l.startswith('= ') else l for l in lines]
            for i, l in enumerate(lines):
                if not l.startswith(('~ ', '= ')):
                    lines[i] = VNUM.sub('', l)
                    if i + 1 < len(lines) and lines[i + 1].startswith('~ '): lines[i + 1] = '~ ' + VNUM.sub('', lines[i + 1][2:])
                    break
            if name in secs:
                report['same section name split over slides (merged)'].append(f'{title}: {name}')
                secs[name] = (secs[name][0] + lines, secs[name][1]); continue
            secs[name] = (lines, slang); seq.append(name)
        for a, b in zip(seq, seq[1:]):  # romanized line stranded at the start of the next slide
            la, lb = secs[a][0], secs[b][0]
            while lb and la and ta_line(la[-1]) and not ta_line(lb[0]) \
                    and not lb[0].startswith(('~ ', '= ')) and sounds_like(la[-1], lb[0]):
                if rep_count(lb[0]): add_repeat(la, rep_count(lb[0]))
                la.append('~ ' + REP.sub('', lb.pop(0)).strip())
                report['romanized line moved back to its Tamil line in the previous section'].append(f'{sid} {title}')
        secs = {n: v for n, v in secs.items() if v[0]}
        seq = [n for n in seq if n in secs]
        order_list = (order or '').split() or seq
        missing = [n for n in order_list if n not in secs]
        if missing: report['verse_order names a missing section (skipped)'].append(f'{title}: {missing}')
        unused = [n for n in seq if n not in order_list]
        seqo = [n for n in order_list if n in secs]
        for u in unused:
            prev = seq[seq.index(u) - 1] if seq.index(u) else None
            if prev in seqo:
                # continuation parts (c2 after c1, o1 after v1) follow every occurrence;
                # a whole verse missing from the order is inserted once
                once = u[0] == 'v'
                res = []; placed = False
                for n in seqo:
                    res.append(n)
                    if n == prev and not (once and placed): res.append(u); placed = True
                seqo = res
                report['section not in verse_order (placed by guess, please review)'].append(
                    f'{sid} {title}: {u} after {prev}' + (' (once)' if once else ' (each time)'))
            else: seqo.append(u)
        last_other = max((i for i, n in enumerate(seqo) if n[0] != 'e'), default=-1)
        if any(n[0] == 'e' for n in seqo[:last_other]):  # 'ending' used as a per-verse refrain
            seqo = ['o' + n if n[0] == 'e' else n for n in seqo]
            secs = {('o' + n if n[0] == 'e' else n): v for n, v in secs.items()}
            report['"ending" sections used mid-song (renamed to o)'].append(f'{sid} {title}')
        if any(n[0] == 'o' for n in seqo):  # number 'other' sections in the order they are sung
            first = []
            for n in seqo:
                if n[0] == 'o' and n not in first: first.append(n)
            ren = {n: f'o{i + 1}' for i, n in enumerate(first)}
            secs = {ren.get(n, n): v for n, v in secs.items()}; seqo = [ren.get(n, n) for n in seqo]
        # identical sections written out in full -> repeat the first one
        same = {}
        for n in list(dict.fromkeys(seqo)):
            for m in same:
                if secs[m][0] == secs[n][0] and m[0] == n[0]:
                    same[n] = m; break
            else: same[n] = n
        dups = {n: m for n, m in same.items() if n != m}
        if dups:
            seqo = [dups.get(n, n) for n in seqo]
            report['identical section written out again (now a repeat heading)'].append(f'{sid} {title}: {dups}')
        body = []; done = set()
        for n in seqo:
            lines, slang = secs[n]
            body.append(f'### {n}')
            if n not in done: body += lines; done.add(n)
            body.append('')
        langs = {s for _, s in secs.values() if s} | ({'en'} if latin_lyrics else set())
        h = [('spec', '1'), ('id', f'OCS-{sid:05d}')]
        title = re.sub(r'\s+', ' ', title).strip(); aka = []
        if is_ta and i18n and TAMIL.search(i18n):
            i18n = re.sub(r'\s+', ' ', i18n).strip()
            latin_in_ta = re.findall(r'\(([^)\u0B80-\u0BFF]*[A-Za-z][^)\u0B80-\u0BFF]*)\)', i18n)
            i18n = re.sub(r'\s*\([^)\u0B80-\u0BFF]*[A-Za-z][^)\u0B80-\u0BFF]*\)\s*', ' ', i18n).strip()
            parts = [x.strip() for x in re.split(r'\s+/\s+|/', title_main(title)) if x.strip()]
            parts += re.findall(r'\(([^)]*)\)', title) + latin_in_ta
            rom = next((x for x in parts if title_matches(i18n, x)), None)
            aka = list(dict.fromkeys(x.strip() for x in parts if x.strip() and x is not rom and not title_matches(i18n, x)
                                     and len(re.findall(r'[A-Za-z]', x)) >= 4 and x.strip().lower() != 'bilingual'))
            h += [('title', i18n)]
            if rom: h.append(('title_rom', rom.strip()))
            else: report['title_rom left out (the source title is not its romanization)'].append(f'{sid} {i18n} / {title}')
        else:
            if is_ta: report['Tamil song without Tamil title'].append(title)
            h.append(('title', title))
        if tanglish:
            lang = 'ta'; h[-1] = ('title', re.sub(r'\s+', ' ', i18n).strip()); h.append(('title_rom', title))
            h.append(('lang', 'ta-Latn')); report['Tamil typed in English letters (lang: ta-Latn)'].append(f'{sid} {title}')
        elif langs: h.append(('lang', [lang] + sorted(langs)))
        if aka: h.append(('aka', aka))
        if alt: report['alternate_title not used (search strings; search handles spellings)'].append(f'{title} / {alt}')
        authors = []
        for name, typ in sa[sid]:
            name = re.sub(r'\s+', ' ', name).strip()
            if name.lower() in ('author unknown', 'unknown', 'anonymous', 'anon', 'anon.'): continue
            role = {'words': 'words', 'music': 'music'}.get(typ)
            authors.append(f'{name} ({role})' if role else name)
        if authors: h.append(('authors', authors))
        books = [f'{b} / {e.strip()}' if e.strip() else b for b, e in sb[sid]]
        albums = [re.sub(r'\s+(\d+)$', r' Vol. \1', re.sub(r'\s+', ' ', meta['album']).strip())] if meta.get('album') else []
        if books: h.append(('books', books))
        if albums: h.append(('albums', albums))
        song_topics = sorted({slug(t) for t in st[sid]} - {'english', 'bilingual'} - {slug(b) for b in books_all})
        if song_topics: h.append(('topics', song_topics))
        if meta.get('bibleref'): h.append(('scripture', [meta['bibleref']]))
        url = meta.get('mediaurl') or meta.get('medaiurl') or meta.get('mediarurl')
        if not url and YT.search(comments or ''): url = YT.search(comments).group(0)
        if url and 'youtu' in url: h.append(('youtube', [url]))
        if copyright: h.append(('copyright', copyright))
        if books or albums: h += rights_for(h, is_ta, bool(langs) or latin_lyrics, sid, title)
        if ccli: h.append(('ccli', ccli))
        src = [f'mcruncher:{sid}'] + ([url] if url and 'youtu' not in url else [])
        h.append(('sources', src))
        cues = [l for l in body if re.search(r'\s[-–—]+\s*[\u0B80-\u0BFF][^\s]*(\s[\u0B80-\u0BFF][^\s]*)?\s*$', l) and not l.startswith('~')]
        if cues: report['chorus cue typed at line end, kept as text (review)'].append(f'{sid} {title}: {cues[0]}')
        if not (order or '').strip() and sum(1 for n in seqo if n[0] == 'c') == 1 and sum(1 for n in seqo if n[0] == 'v') > 1:
            report['no verse order in source: chorus shown once (review)'].append(f'{sid} {title}')
        if meta.get('originalkey'): report['dropped originalKey (arrangement data)'].append(title)
        name = slug(title); base = name; k = 2
        while (lang, name) in used: name = f'{base}-{k}'; k += 1
        used.add((lang, name))
        body = [re.sub(r'[ \t]+', ' ', re.sub(r'\{/?[yr]\}', '', l)).strip() for l in body]
        body = [re.sub(r'\s*\.{2,}\s*(\(x\d+\))$', r' \1', re.sub(r'(?<=\S)\s+([,;:!?])', r'\1', l)) for l in body]
        body = [l for l in body if not (l.startswith('~') and not re.search(r'\w', l[1:]))]  # empty romanization
        p = out / lang / f'{name}.md'; p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(unicodedata.normalize('NFC', '---\n' + ''.join((f'{k}: {v}\n' if k == 'spec' else yaml_field(k, v)) for k, v in h)
                                           + '---\n\n' + '\n'.join(body).rstrip() + '\n'))
    for k, v in report.items():
        print(f'\n## {k}: {len(v)}'); [print('  -', x) for x in v[:5]]


# ---------------------------------------------------------------- updates

def split_song(text):
    """A song file -> ({key: block text}, key order, body)."""
    head, body = text.split('\n---\n', 1)
    blocks, order, key = {}, [], None
    for line in head.split('\n')[1:]:
        m = re.match(r'^(\w+):', line)
        if m: key = m.group(1); order.append(key); blocks[key] = ''
        if key: blocks[key] += line + '\n'
    return blocks, order, body


def by_source(folder):
    """{mcruncher id: [song files]} of a songs folder."""
    out = collections.defaultdict(list)
    for p in sorted(Path(folder).glob('*/*.md')):
        for sid in re.findall(r'^  - mcruncher:(\d+)$', p.read_text(), re.M): out[int(sid)].append(p)
    return out


def import_at(clone, commit, tmp, songs):
    """Their database at a commit, imported into tmp/<commit>/songs; returns {mcruncher id: file}."""
    root = Path(tmp) / commit; (root / 'songs').mkdir(parents=True)
    for d in ('rights', 'search-rules'): (root / d).symlink_to(Path(songs).resolve().parent / d)
    db = root / 'songs.sqlite'
    db.write_bytes(subprocess.run(['git', '-C', clone, 'show', f'{commit}:songs.sqlite'], check=True, capture_output=True).stdout)
    report.clear()
    with contextlib.redirect_stdout(io.StringIO()): main(db, root / 'songs')
    return {sid: ps[0] for sid, ps in by_source(root / 'songs').items()}


def update(clone, songs='songs'):
    latest = subprocess.run(['git', '-C', clone, 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()
    if latest == SYNCED: return print(f'Up to date with {latest[:7]}.')
    ours = by_source(songs)
    taken = {m for p in Path(songs).glob('*/*.md') for m in re.findall(r'^id: (OCS-\d+)$', p.read_text(), re.M)}
    out = collections.defaultdict(list)
    with tempfile.TemporaryDirectory() as tmp:
        old, new = import_at(clone, SYNCED, tmp, songs), import_at(clone, latest, tmp, songs)
        for sid in sorted(set(old) | set(new)):
            if sid not in new:
                out['gone from theirs (kept here, please review)'] += [str(p) for p in ours.get(sid, [])] or [f'mcruncher:{sid}']
                continue
            n_text = new[sid].read_text()
            if sid not in old:
                if sid in ours: continue  # already here
                blocks, _, _ = split_song(n_text)
                sid_id = blocks['id'].split(': ')[1].strip()
                if sid_id in taken:  # their number is used here by a song of our own: the next free one
                    sid_id = 'OCS-%05d' % (max(int(t[4:]) for t in taken) + 1)
                    n_text = n_text.replace(blocks['id'], f'id: {sid_id}\n', 1)
                taken.add(sid_id)
                p = Path(songs) / new[sid].parent.name / new[sid].name
                k = 2
                while p.exists(): p = p.with_name(f'{new[sid].stem}-{k}.md'); k += 1
                p.parent.mkdir(parents=True, exist_ok=True); p.write_text(n_text)
                out['added'].append(f'{p}  {sid_id}')
                continue
            o_text = old[sid].read_text()
            if o_text == n_text: continue
            ob, _, obody = split_song(o_text); nb, norder, nbody = split_song(n_text)
            for path in ours.get(sid, []):
                text = path.read_text(); yb, yorder, ybody = split_song(text)
                applied, review = [], []
                for k in [k for k in dict.fromkeys(list(ob) + list(nb)) if k != 'id' and ob.get(k) != nb.get(k)]:
                    if yb.get(k) == nb.get(k): continue  # already so here
                    if yb.get(k) != ob.get(k): review.append(k); continue
                    if k in nb and k in yb: text = text.replace(yb[k], nb[k], 1)
                    elif k in nb:  # a new field: after the one before it in theirs (else first)
                        before = next((yb[b] for b in reversed(norder[:norder.index(k)]) if b in yb), None)
                        text = text.replace(before, before + nb[k], 1) if before else text.replace('---\n', '---\n' + nb[k], 1)
                    else: text = text.replace(yb[k], '', 1)
                    yb = split_song(text)[0]
                    applied.append(k)
                if obody != nbody and ybody != nbody:
                    if ybody == obody: text = text.split('\n---\n', 1)[0] + '\n---\n' + nbody; applied.append('lyrics')
                    else: review.append('lyrics')
                if applied: path.write_text(text); out['updated'].append(f'{path}: {", ".join(applied)}')
                if review: out['changed there and here (please review)'].append(f'{path}: {", ".join(review)}  (theirs: mcruncher:{sid})')
            if not ours.get(sid): out['changed there, not here (please review)'].append(f'mcruncher:{sid}')
    me = Path(__file__); me.write_text(re.sub(r"^SYNCED = .*$", f"SYNCED = '{latest}'  # " + subprocess.run(
        ['git', '-C', clone, 'log', '-1', '--format=%ad', '--date=short'], capture_output=True, text=True).stdout.strip(),
        me.read_text(), count=1, flags=re.M))
    print(f'Updated from {SYNCED[:7]} to {latest[:7]}.')
    for k, v in out.items():
        print(f'\n## {k}: {len(v)}'); [print('  -', x) for x in v]


if __name__ == '__main__':
    if sys.argv[1] == 'update': update(*sys.argv[2:])
    else: main(sys.argv[1], sys.argv[2])
