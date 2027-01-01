"""Validator for song files (the format is described in SPEC.md).

  python -m tools.validate songs              errors + warnings; exit 1 on errors
  python -m tools.validate --parse FILE       one song as JSON
"""
import json, re, sys, unicodedata
from pathlib import Path
import yaml

SPEC = '1'
LIST_KEYS = {'aka', 'authors', 'translators', 'artists', 'books', 'albums', 'topics', 'scripture', 'glossary',
             'youtube', 'sources', 'notes'}
STR_KEYS = {'spec', 'id', 'title', 'title_rom', 'translation_of', 'variant_of', 'rights',
            'copyright', 'license', 'ccli', 'tune', 'merged_into'}
RIGHTS = {'public_domain', 'licensed', 'permission', 'copyrighted', 'unknown'}
ID_RE = re.compile(r'^OCS-\d{5,}$')
LANG_RE = re.compile(r'^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$')
HEAD_RE = re.compile(r'^### (?P<code>[vcpbieo])(?P<num>\d+)?(?P<label> [^(]*?)?(?: \(x(?P<rep>\d+)\))?\s*$')
LINE_REP = re.compile(r'\s*\(x(\d+)\)$')
OLD_REP = re.compile(r'(?:\s-\s*\d|-\d|\(\d\)|\s[xX×]\s*\d|\d\s*[xX×])\s*$')
VNUM = re.compile(r'^\d+\s*[.)]\s*(?=\D)')
CREDIT_RE = re.compile(r'^(?P<name>[^()]+?)(?:\s+\((?P<info>[^()]*)\))?$')
TAMIL = re.compile('[\u0B80-\u0BFF]')
SCRIPTS = [('ta', TAMIL), ('ml', re.compile('[\u0D00-\u0D7F]')), ('hi', re.compile('[\u0900-\u097F]')),
           ('te', re.compile('[\u0C00-\u0C7F]')), ('kn', re.compile('[\u0C80-\u0CFF]')), ('Latn', re.compile('[A-Za-z]'))]


def line_lang(text, langs):
    """Language of a line in a bilingual song: the script of most of its letters."""
    counts = {code: len(rx.findall(text)) for code, rx in SCRIPTS}
    best = max(counts, key=counts.get)
    for l in langs:
        if (best == 'Latn' and l in ('en',)) or l.split('-')[0] == best: return l
    return langs[0]


class Song:
    def __init__(self, path):
        self.path = Path(path); self.errors = []; self.warnings = []; self.header = {}; self.sections = []
    def err(self, m, line=None): self.errors.append((line, m))
    def warn(self, m, line=None): self.warnings.append((line, m))


def parse(path):
    s = Song(path); raw = Path(path).read_bytes()
    if raw.startswith(b'\xef\xbb\xbf'): s.err('file starts with a BOM'); raw = raw[3:]
    try: text = raw.decode('utf-8')
    except UnicodeDecodeError: s.err('not valid UTF-8'); return s
    if '\r' in text: s.warn('CRLF line endings')
    if unicodedata.normalize('NFC', text) != text: s.warn('text is not NFC')
    lines = unicodedata.normalize('NFC', text.replace('\r\n', '\n')).split('\n')
    if lines[0].strip() != '---': s.err('missing opening ---', 1); return s
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), None)
    if end is None: s.err('missing closing --- after header'); return s

    try: h = yaml.load('\n'.join(lines[1:end]), Loader=yaml.BaseLoader) or {}
    except yaml.YAMLError as e:
        s.err(f'header is not valid YAML (quote values containing ": " or " #"): {str(e).splitlines()[0]}'); return s
    if not isinstance(h, dict): s.err('header must be "key: value" lines'); return s
    if 'schema_version' in h: s.err('this is an OWL 1.0 file — migrate it to spec 2'); return s
    for k, v in h.items():
        if k in LIST_KEYS:
            v = [v] if isinstance(v, str) else v
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                s.err(f'"{k}" must be text or a list of text'); continue
            s.header[k] = [x.strip() for x in v if x.strip()]
        elif k in STR_KEYS:
            if not isinstance(v, str): s.err(f'"{k}" must be a single value'); continue
            s.header[k] = v.strip()
        elif k == 'lang':
            v = [v] if isinstance(v, str) else v
            s.header[k] = [x.strip() for x in v]
        else: s.err(f'unknown header key "{k}"')

    cur = None; lyric = None; in_cmt = False
    for n in range(end + 1, len(lines)):
        ln = lines[n].rstrip(); no = n + 1
        if in_cmt:
            if '-->' in ln: in_cmt = False
            continue
        if ln.strip().startswith('<!--'):
            in_cmt = '-->' not in ln; continue
        if not ln.strip(): continue
        if ln.startswith('#'):
            m = HEAD_RE.match(ln)
            if not m: s.err(f'bad heading {ln!r} (use ### v1, ### c1, …)', no); cur = None; continue
            cur = {'name': m['code'] + str(int(m['num'] or 1)), 'label': (m['label'] or '').strip() or None,
                   'repeat': int(m['rep'] or 1), 'lines': [], 'line_no': no}
            s.sections.append(cur); lyric = None; continue
        if cur is None: s.err('text before the first ### heading', no); continue
        if ln.startswith('~'):
            if not lyric: s.err('"~" line not directly after a lyric line', no)
            else: lyric.setdefault('rom', []).append(ln[1:].strip())
            continue
        if ln.startswith('='):
            m = re.match(r'^=(\S*)\s+(.+)$', ln)
            if not m or (m.group(1) and not LANG_RE.match(m.group(1))):
                s.err(f'"=" line must be "= text" or "=ta text": {ln!r}', no); continue
            lg = m.group(1) or 'en'
            if not lyric: s.err('"=" line not directly after a lyric line', no)
            elif lg in lyric.setdefault('meaning', {}): s.err(f'two "={lg}" lines for one lyric line', no)
            else: lyric['meaning'][lg] = m.group(2).strip()
            continue
        if ln.startswith('\\'): ln = ln[1:]
        lyric = {'text': ln.strip(), 'line_no': no}
        if (m := LINE_REP.search(lyric['text'])):
            lyric['repeat'] = int(m.group(1)); lyric['text'] = lyric['text'][:m.start()]
        elif OLD_REP.search(lyric['text']): s.warn(f'repeat mark — write (x2): {lyric["text"]!r}', no)
        if VNUM.match(lyric['text']) and not cur['lines']: s.warn(f'typed verse number: {lyric["text"]!r}', no)
        cur['lines'].append(lyric)

    seen = set()
    for sec in s.sections:
        if sec['lines']:
            if sec['name'] in seen: s.err(f'{sec["name"]} has lyrics twice — use a new number', sec['line_no'])
            seen.add(sec['name'])
        elif sec['name'] in seen: sec['recall'] = True
        else: s.err(f'empty heading {sec["name"]} matches no earlier section', sec['line_no'])
    return s


def check(s, folder, ids):
    h = s.header
    if 'merged_into' in h:
        if set(h) - {'spec', 'id', 'merged_into'} or s.sections:
            s.err('a merged_into file has only spec, id and merged_into')
    else:
        if not h.get('title'): s.err('missing "title"')
        if not s.sections: s.err('no lyrics')
    if not h.get('spec'): s.err('missing "spec"')
    elif h['spec'] != SPEC: s.err(f'unknown spec version {h["spec"]!r}')
    if not h.get('id'): s.warn('no id yet (assigned after merge)')
    elif not ID_RE.match(h['id']): s.err(f'id must look like OCS-01042, not {h["id"]!r}')
    langs = h.get('lang') or [folder]
    if langs[0].split('-')[0] != folder: s.err(f'folder "{folder}" does not match lang "{langs[0]}"')
    for k in ('translation_of', 'variant_of', 'merged_into'):
        if h.get(k) and h[k] not in ids: s.err(f'{k} points to unknown id {h[k]}')
    r = h.get('rights', 'unknown')
    if r not in RIGHTS: s.err(f'rights must be one of {", ".join(sorted(RIGHTS))}')
    if 'rights' not in h and 'merged_into' not in h: s.warn('no rights (treated as unknown)')
    for v in h.get('glossary', []):
        if ' = ' not in v: s.err(f'glossary entry {v!r} needs "word = meaning"')
    for k in ('authors', 'translators', 'artists'):
        for v in h.get(k, []):
            if not CREDIT_RE.match(v): s.err(f'cannot read {k} entry {v!r} — write "Name (words 1719)"')
    main = langs[0]
    lyr = [l['text'] for x in s.sections for l in x['lines']]
    if main == 'ta' and len(langs) == 1 and lyr and sum(bool(TAMIL.search(t)) for t in lyr) / len(lyr) < 0.5:
        s.warn('few Tamil lines in a ta song: legacy font encoding? (lang: ta-Latn for romanized lyrics)')
    if main == 'ta' and h.get('title') and not TAMIL.search(h['title']) and TAMIL.search(' '.join(lyr)):
        s.warn('title is in English letters: write it in Tamil script, and the romanized form as title_rom')
    if main.endswith('-Latn') and any('rom' in l for x in s.sections for l in x['lines']):
        s.err('"~" lines are not used when the lyrics are already in English letters')


def read_withdrawn(path):
    """withdrawn.txt: '<id> | <song title> | <artist> | <date>' per line; # starts a comment."""
    out = []
    if Path(path).exists():
        for line in Path(path).read_text(encoding='utf-8').splitlines():
            line = line.split('#', 1)[0].strip()
            if not line: continue
            parts = [p.strip() for p in line.split('|')]
            out.append({'id': parts[0], 'title': parts[1] if len(parts) > 1 else ''})
    return out


def load_dir(root):
    files = sorted(Path(root).rglob('*.md')); songs = [parse(p) for p in files]; ids = {}
    for s in songs:
        i = s.header.get('id')
        if i and i in ids: s.err(f'id {i} also used by {ids[i].path}')
        elif i: ids[i] = s
    for s in songs:
        if not s.errors or s.header: check(s, s.path.parent.name, ids)
    # songs removed after a takedown request must not come back
    withdrawn = read_withdrawn(Path(root).resolve().parent / 'withdrawn.txt')
    if withdrawn:
        from tools.search_keys import load_rules, make_key, rules_path
        key = make_key(load_rules(rules_path(root)))
        w_ids = {w['id'] for w in withdrawn}
        w_titles = {key(w['title']): w for w in withdrawn if w['title']}
        for s in songs:
            h = s.header
            if h.get('id') in w_ids:
                s.err(f'{h["id"]} was withdrawn after a takedown request (withdrawn.txt)')
            else:
                for t in (h.get('title'), h.get('title_rom')):
                    w = t and w_titles.get(key(t))
                    if w:
                        s.warn(f'title matches withdrawn song {w["id"]} "{w["title"]}": is this the same song?')
                        break
    return songs


def to_json(s):
    langs = s.header.get('lang') or [s.path.parent.name]
    for sec in s.sections:
        for l in sec['lines']:
            l.pop('line_no', None)
            if len(langs) > 1: l['lang'] = line_lang(l['text'], langs)
        sec.pop('line_no', None)
    return {'header': s.header, 'sections': s.sections}


if __name__ == '__main__':
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help'):
        sys.exit(__doc__)
    if args[0] == '--parse':
        print(json.dumps(to_json(parse(args[1])), ensure_ascii=False, indent=1))
    else:
        songs = load_dir(args[0]); ne = nw = 0
        for s in songs:
            for line, m in s.errors: ne += 1; print(f'ERROR {s.path}:{line or ""} {m}')
            for line, m in s.warnings: nw += 1; print(f'warn  {s.path}:{line or ""} {m}')
        print(f'{len(songs)} songs, {ne} errors, {nw} warnings', file=sys.stderr)
        sys.exit(1 if ne else 0)
