"""Import of the Paamaalai and Keerthanai song list kept by the CSI Devakottai church app
(https://github.com/rajkumar171284/csi-devakottai-church-app, file songs.json).

  python -m tools.importers.csi_songbook path/to/songs.json [songs]

Their list has every song of both books (number and first line). It has the words only for
songs it judged public domain: the writer died by 1965, or the song was printed unsigned in
an old book (1861, 1898, 1942, 1944, 1950). Each such song names its writer or book in "by".

For each Paamaalai ("P") and Keerthanai ("K") song:
  - a song we already have (same first line) gets the book and number, nothing else;
  - a song we do not have, with words, is added: title, title_rom, book and number, writer,
    rights from WRITERS or BOOKS below, and the words in verses (blank line = new verse).
Songs without words, and their "O" list (other songs), are skipped. Then every song with a
Paamaalai number gets that hymn's heading (original hymn, tune, metre): see add_headings. Running it again adds
nothing twice. Reads search-rules/ta.yaml next to the songs folder. Writes a report to stdout.
"""
import hashlib, json, re, sys, collections
from datetime import date
from pathlib import Path
from tools.search_keys import load_rules, make_key, rules_path
from tools.importers.mcruncher import slug, yaml_field

SOURCE = 'https://github.com/rajkumar171284/csi-devakottai-church-app'
BOOK = {'P': 'Paamaalai', 'K': 'Kristhava Keerthanaigal'}
PD_YEAR = date.today().year - 61  # India: public domain 60 years after the writer's death

# their "by" -> (name in English letters, year died or None). Years are theirs.
WRITERS = {
    'வேதநாயகம் சாஸ்திரியார்': ('Vedhanayagam Sasthiriyar', 1864),
    'ஞா. சாமுவேல்': ('N. Samuel Iyer', 1927),
    'ஜான் பால்மர்': ('Y. Palmer', 1883),
    'வே. சந்தியாகு': ('V. Santhiyagu', 1929),
    'ஜி. சே. வேதநாயகம்': ('G. S. Vedhanayagam', 1932),
    'வே. மாசிலாமணி': ('V. Maasilaamani', 1932),
    'மரியான் உபதேசியார்': ('Mariyaan Upadhesiyaar', 1908),
    'சா. பரமானந்தம்': ('S. Paramaanandham', 1960),
    'ஹெச். ஏ. கிருஷ்ணபிள்ளை': ('H. A. Krishna Pillai', 1900),
    'தஞ்சை சத்தியநாதன்': ('Thanjai Sathiyanaathan', None),
    'தேவவரம் முன்ஷி': ('Devavaram Munshi', 1874),
    'பா. தாவீது': ('P. Dhaaveedhu', 1895),
    'த. ஐயாத்துரை பாகவதர்': ('T. Aiyaathurai Bhaagavathar', 1948),
    'ம. வேதமாணிக்கம்': ('M. Vedhamaanikkam', 1917),
    'காபிரியேல் உபதேசியார்': ('Gaabiriyael Upadhesiyaar', 1885),
    'தேவசகாயம் உபாத்தியாயர்': ('Dhaevasagaayam Upaaththiyaayar', 1900),
    'அ. வேதக்கண்': ('A. Vedhakkan', 1892),
    'அ. சவரிமுத்து போதகர்': ('A. Savarimuthu Poadhagar', None),
    'யோ. யாக்கோபு': ('Y. Yaakkobu', 1885),
    'ஆபிரகாம் பண்டிதர்': ('Abraham Pandithar', 1919),
    'வீரமாமுனிவர்': ('Veeramaamunivar (Constanzo Beschi)', 1747),
    'சற்குணம் வின்பிரட்': ('Sarkunam Winfred', 1879),
    'மதுரநாயகம் உபதேசியார்': ('Madhuranaayagam Upadhesiyaar', 1918),
    'எட்வர்ட் வெப்': ('Edward Webb', 1898),
    'தே. அ. ஞானாபரணம் பண்டிதர்': ('T. A. Gnaanaabharanam Pandithar', 1955),
    'சாண்ட்லர்': ('Chandler', 1934),
    'அருமைநாயகம் சட்டம்பிள்ளை': ('Arumainaayagam Sattampillai', 1918),
    'சா. ஈ. கிறிஸ்மஸ்': ('S. E. Christmas', 1904),
}
# their "by" for unsigned songs -> (what to note, year printed or None)
BOOKS = {
    'பழைய ஞானப்பாட்டு (1861 / 1898 புத்தகம்)': ('the old Gnaanappaattu hymn books of 1861 and 1898', 1898),
    '1942ல் அச்சிட்ட ஜெப புத்தகம்': ('a prayer book printed in 1942', 1942),
    '1944ல் மதுரையில் அச்சிட்ட கீத புத்தகம்': ('a hymn book printed in Madurai in 1944', 1944),
    'பாளையங்கோட்டைப் பாடல்': ('a Palayamkottai song', None),
    'யாழ்ப்பாணப் பாடல்': ('a Jaffna song', None),
    'எழுதியவர் பெயர் தெரியவில்லை': ('writer not known', None),
}

VOWELS = dict(zip('அஆஇஈஉஊஎஏஐஒஓஔ', ['a', 'aa', 'i', 'ee', 'u', 'oo', 'e', 'ae', 'ai', 'o', 'oa', 'au']))
SIGNS = dict(zip('ாிீுூெேைொோௌ', ['aa', 'i', 'ee', 'u', 'oo', 'e', 'ae', 'ai', 'o', 'oa', 'au']))
CONS = {'க': 'k', 'ங': 'ng', 'ச': 's', 'ஞ': 'gn', 'ட': 'd', 'ண': 'n', 'த': 'th', 'ந': 'n', 'ப': 'p',
        'ம': 'm', 'ய': 'y', 'ர': 'r', 'ல': 'l', 'வ': 'v', 'ழ': 'zh', 'ள': 'l', 'ற': 'r', 'ன': 'n',
        'ஜ': 'j', 'ஷ': 'sh', 'ஸ': 's', 'ஹ': 'h'}


def romanize(text, marks=False):
    """Tamil script -> English letters, in the spelling the mcruncher songs use (Thaevaa, Yaesu).
    marks: keep punctuation (for `~` lines), else letters only (for titles)."""
    out = []
    for word in text.split():
        syl = []  # (consonant or '', vowel or '')
        i = 0
        while i < len(word):
            ch = word[i]
            if ch in CONS:
                nxt = word[i + 1] if i + 1 < len(word) else ''
                if nxt == '்': syl.append((ch, '')); i += 2; continue
                if nxt in SIGNS: syl.append((ch, SIGNS[nxt])); i += 2; continue
                syl.append((ch, 'a')); i += 1
            elif ch in VOWELS: syl.append(('', VOWELS[ch])); i += 1
            else: syl.append(('', ch)); i += 1
        if len(syl) > 1 and syl[0] == ('', 'i') and syl[1][0] == 'ய': syl = syl[1:]  # இயேசு -> Yaesu
        HARD = {'க': 'k', 'ச': 'c', 'ட': 't', 'ப': 'p', 'ற': 't', 'த': 'th'}  # a doubled letter: the first of the two
        w = ''
        for k, (c, v) in enumerate(syl):
            prev = syl[k - 1][0] if k else ''
            prev_dead = k > 0 and syl[k - 1][1] == ''
            after_vowel = k > 0 and syl[k - 1][1] not in ('',) and syl[k - 1][1].isalpha()
            nxt = syl[k + 1][0] if k + 1 < len(syl) else ''
            if v == '' and c in HARD and nxt == c: w += HARD[c]; continue
            r = CONS.get(c, c)
            if c == 'க': r = 'k' if k == 0 or v == '' or prev_dead and prev != 'ங' else 'g'
            elif c == 'ச': r = 's' if k == 0 else 'ch' if v == '' or prev == 'ச' and prev_dead else 'j' if prev == 'ஞ' else 's'
            elif c == 'ட': r = 't' if v == '' or prev_dead and prev not in 'ணன' else 'd'
            elif c == 'ப': r = 'p' if k == 0 or v == '' or prev_dead and prev not in 'மனண' else 'b'
            elif c == 'ற': r = 'tr' if prev_dead and prev == 'ற' else 'dr' if prev == 'ன' else 'r'
            elif c == 'ஞ' and nxt == 'ச' and v == '': r = 'n'
            elif c == 'ன' and nxt == 'ற' and v == '': r = 'n'
            elif c == 'ங' and v == '': r = 'ng'
            w += r + v
        out.append(re.sub(r'[a-z]', lambda m: m.group().upper(), w, count=1))
    return ' '.join(out) if marks else re.sub(r'[^A-Za-z ]+', '', ' '.join(out)).strip()


def title_of(line):
    """The first line, without a refrain cue ("- விசு") or end punctuation; a long one is cut
    after its first phrase (from 3 words) or at 6 words."""
    line = re.sub(r'\s*[-–]\s*\S{1,5}\s*$|\(x\d+\)', '', line).strip()
    words = line.split()
    if len(words) > 6:
        cut = next((i + 1 for i, w in enumerate(words) if i >= 2 and re.search(r'[,;!?]$', w)), 6)
        words = words[:min(cut, 6)]
    if len(words) >= 4 and re.search(r'[,;!?]$', words[-2]): words = words[:-1]  # "…ஞானத்திரவியமே; திரு"
    return re.sub(r'[\s,;:.\-–]+$', '', ' '.join(words))


def read_ours(songs):
    """first-line and title keys -> path, for the Tamil songs we have; and path -> (opening key, first line key)."""
    ours = {}; openings = {}
    for p in sorted(Path(songs).glob('ta/*.md')):
        t = p.read_text(encoding='utf-8')
        head, _, body = t[4:].partition('\n---\n')
        lyric = [l for l in body.splitlines() if l.strip() and not l.startswith(('#', '~', '=', '<!--'))]
        first = lyric[0] if lyric else ''
        openings[p] = (OPENING(lyric), skel(first).replace(' ', ''), TEXT(sung(body)))
        title = re.search(r'^title: (.*)$', head, re.M)
        for s in (first, title.group(1) if title else ''):
            k = KEY(s)
            if k: ours.setdefault(k, p)
    return ours, openings


def sung(body):
    """the lyric lines in the order sung: an empty section ("### c1" alone) repeats that section."""
    secs, order, name = {}, [], None
    for l in body.splitlines():
        m = re.match(r'^### (\w+)$', l)
        if m: name = m.group(1); order.append(name); secs.setdefault(name, []); continue
        if name and l.strip() and not l.startswith(('~', '=', '<!--', '#')): secs[name].append(l)
    return [l for n in order for l in secs[n]]


def OPENING(lines):
    """the opening (first 80 letters of the first four lines) as one key, for matching spellings that differ (ஏசு / இயேசு)."""
    return skel(' '.join(re.sub(r'\(x\d+\)|-', '', l) for l in lines[:4])).replace(' ', '')[:80]


def TEXT(lines):
    """the words of these lines as one key; a refrain cue at a line's end ("- விசு") is left out."""
    return skel(' '.join(re.sub(r'\(x\d+\)|-\s*\S{1,5}\s*$', '', l) for l in lines)).replace(' ', '')


def ratio(a, b):
    import difflib
    return difflib.SequenceMatcher(None, a, b).ratio()


def found(lines, text):
    """how much of these lines is in text, in order (spellings may differ a little)."""
    import difflib
    k = TEXT(lines)
    return sum(b.size for b in difflib.SequenceMatcher(None, k, text, autojunk=False).get_matching_blocks()) / max(1, len(k))


def line_in(line, text):
    """the longest unbroken part of the line found in text, as a share of the line."""
    import difflib
    k = TEXT([line])
    return difflib.SequenceMatcher(None, k, text, autojunk=False).find_longest_match(0, len(k), 0, len(text)).size / max(1, len(k))


def similar(key, openings):
    best = max(openings, key=lambda p: ratio(key, openings[p][0]), default=None)
    return best if best and ratio(key, openings[best][0]) >= 0.8 else None


def same_song(x, p, openings):
    """A song we have with the same first words: is it this one? With their words: their first
    verse is in ours, every line of it (two songs can share their first two lines). Without:
    the whole first line."""
    if x.get('w'):
        first = sections(x['w'])[0][1]
        return found(first, openings[p][2]) >= 0.7 and all(line_in(l, openings[p][2]) >= 0.4 for l in first)
    words = re.sub(r'[^\u0B80-\u0BFF ]', ' ', x['ta']).split()
    t = skel(' '.join(words)).replace(' ', '')
    return ratio(t, openings[p][0][:len(t)]) >= (0.8 if len(words) >= 3 else 0.9)


def KEY(s):
    s = re.sub(r'\(x\d+\)|[^\u0B80-\u0BFF ]', ' ', s or '')
    return skel(' '.join(s.split()[:3])).replace(' ', '') if s.strip() else ''


def add_book(p, book):
    t = p.read_text(encoding='utf-8')
    if re.search(r'^  - ' + re.escape(book) + r'$', t, re.M): return False
    head, sep, body = t[4:].partition('\n---\n')
    if re.search(r'^books:\n', head, re.M):
        head = re.sub(r'^(books:\n(?:  - .*\n)*)', lambda m: m.group(1) + f'  - {book}\n', head + '\n', count=1, flags=re.M).rstrip('\n')
    elif re.search(r'^books: (.+)$', head, re.M):
        head = re.sub(r'^books: (.+)$', lambda m: f'books:\n  - {m.group(1)}\n  - {book}', head, count=1, flags=re.M)
    else:
        lines = head.split('\n')
        at = next((i for i, l in enumerate(lines) if re.match(r'(albums|topics|scripture|tune|youtube|rights|copyright|license|ccli|sources|notes):', l)), len(lines))
        lines[at:at] = ['books:', f'  - {book}']
        head = '\n'.join(lines)
    p.write_text('---\n' + head + sep + body, encoding='utf-8')
    return True


def rights_of(by):
    m = re.match(r'^(.*?)\s*\((?:சுமார்\s*)?\d{4}\s*[–-]\s*(\d{4})\)$', by)
    name, died = (m.group(1), int(m.group(2))) if m else (by, None)
    m2 = re.match(r'^(.*?)\s*\((\d{4})ல் இறந்தார்\)$', by)
    if m2: name, died = m2.group(1), int(m2.group(2))
    m3 = re.match(r'^(.*?)\s*\(\d{4}ல் போதகரானார்\)$', by)
    if m3: name = m3.group(1)
    if name in WRITERS:
        en, year = WRITERS[name]
        died = died or year
        if died and died <= PD_YEAR:
            return [en], 'public_domain', f'Public domain: {en} died {died} (per the church app\'s list; please verify).'
        if m3: return [en], 'unknown', f'{en} became a pastor in 1858 (per the church app\'s list); death year not known.'
        return [en], 'unknown', None
    if by in BOOKS:
        what, year = BOOKS[by]
        if year and year <= PD_YEAR:
            return [], 'public_domain', f'Public domain: printed without a writer\'s name in {what} (per the church app\'s list).'
        return [], 'unknown', f'From {what} (per the church app\'s list).'
    report['writer not in WRITERS or BOOKS (rights left unknown)'].append(by)
    return [], 'unknown', None


LABEL = re.compile(r'^\s*\((.*)\)\s*$')
SECTION = {'பல்லவி': 'c', 'Refrain': 'c', 'அனுபல்லவி': 'p'}  # (சரணங்கள்), (சரணம்), (2ம் பாகம்): verses follow


def lyric_lines(words):
    return [l for l in (words or '').split('\n') if l.strip() and not LABEL.match(l)]


def first_line(words):
    return next(iter(lyric_lines(words)), '')


def sections(words):
    """[(kind, lines)]: blank line = new section; a "(பல்லவி)" line makes the next one the chorus, and so on."""
    out = []; kind = 'v'
    for b in re.split(r'\n\s*\n', words.strip()):
        lines = [l.strip() for l in b.split('\n') if l.strip()]
        while lines and LABEL.match(lines[0]):
            kind = SECTION.get(LABEL.match(lines[0]).group(1).strip(), 'v'); lines.pop(0)
        if lines: out.append((kind, lines))
        kind = 'v'
    return out


def with_rom(lines):
    """each lyric line followed by its `~` line in English letters."""
    return [z for l in lines for z in (l, '~ ' + romanize(l, marks=True))]


def verses(words):
    out = []; count = collections.Counter()
    for kind, lines in sections(words):
        count[kind] += 1
        out.append(f'### {kind}{count[kind]}'); out += with_rom(lines); out.append('')
    return '\n'.join(out)


def add_missing_verses(p, x, book, text):
    """Their verses that our copy of the song lacks are added at its end, if they come after
    every verse we share (else only reported: where they go needs a person)."""
    secs = sections(x['w'])
    have = [found(lines, text) >= 0.7 for _, lines in secs]
    missing = [i for i, h in enumerate(have) if not h]
    if not missing: return
    last = max((i for i, h in enumerate(have) if h), default=-1)
    if min(missing) < last:
        report['verses only in their copy, in the middle (not added, check)'].append(f'{book} {p.name}: their verses {[i + 1 for i in missing]}')
        return
    t = p.read_text(encoding='utf-8')
    count = collections.Counter(m.group(1) for m in re.finditer(r'^### ([a-z])(\d+)$', t, re.M))
    nums = {k: max([int(n) for kk, n in re.findall(r'^### ([a-z])(\d+)$', t, re.M) if kk == k], default=0) for k in count}
    add = []
    tail = re.search(r'^### (\w+)\s*\Z', t, re.M)  # the song ends by repeating a section: so do its new verses
    for i in missing:
        kind, lines = secs[i]
        nums[kind] = nums.get(kind, 0) + 1
        add += [f'### {kind}{nums[kind]}', f'<!-- from {book}, as printed in the church app\'s list -->'] + with_rom(lines) + ['']
        if tail: add += [f'### {tail.group(1)}', '']
    p.write_text(t.rstrip('\n') + '\n\n' + '\n'.join(add), encoding='utf-8')
    report['verses added from their copy to ours'].append(f'{book} {p.name}: their verses {[i + 1 for i in missing]}')


HEADINGS = Path(__file__).with_name('paamaalai_headings.json')  # from the Paamaalai e-book, see add_headings


def add_headings(songs):
    """Each Paamaalai hymn is headed by its original hymn and tune (in English letters) and its
    metre: "O dass ich tausend Zungen hatte / Surrey. Bavarian Supplement 38", "9, 8, 9, 8, 8, 8".
    paamaalai_headings.json holds these, read from the text of the e-book at
    https://archive.org/details/tamil-christian-ebook-01-pamalai (letters like ä read as a).
    With two parts, the second is the tune: it goes in `tune`. The heading goes in a note."""
    if not HEADINGS.exists(): return
    heads = json.loads(HEADINGS.read_text(encoding='utf-8'))
    for p in sorted(Path(songs).glob('ta/*.md')):
        t = p.read_text(encoding='utf-8')
        m = re.search(r'^  - Paamaalai / (\d+)$', t, re.M)
        if not m or m.group(1) not in heads or 'Paamaalai heads it' in t: continue
        h = heads[m.group(1)]; parts = h['heading'].split(' / ')
        head, sep, body = t[4:].partition('\n---\n')
        note = f'Paamaalai heads it: "{h["heading"]}" (the original hymn, then its tune)' if len(parts) == 2 \
            else f'Paamaalai heads it: "{h["heading"]}" (original hymn or tune)'
        note += f', metre {h["metre"]}.' if h['metre'] else '.'
        if not re.search(r'^tune:', head, re.M) and len(parts) == 2:
            lines = head.split('\n')
            at = next((i for i, l in enumerate(lines) if re.match(r'(youtube|rights|copyright|license|ccli|sources|notes):', l)), len(lines))
            lines[at:at] = [yaml_field('tune', (f'{parts[1]} ({h["metre"]})' if h['metre'] else parts[1])).rstrip('\n')]
            head = '\n'.join(lines)
        if re.search(r'^notes:\n', head, re.M):
            head = re.sub(r'^(notes:\n(?:  - .*\n)*)', lambda mm: mm.group(1) + yaml_field('x', [note]).split('\n', 1)[1], head + '\n', count=1, flags=re.M).rstrip('\n')
        else:
            lines = head.split('\n')
            at = next((i for i, l in enumerate(lines) if re.match(r'(sources|merged_into):', l)), len(lines))
            lines[at:at] = yaml_field('notes', [note]).rstrip('\n').split('\n')
            head = '\n'.join(lines)
        p.write_text('---\n' + head + sep + body, encoding='utf-8')
        report['Paamaalai heading added'].append(p.name)


report = collections.defaultdict(list)
skel = None


def main(src, songs='songs'):
    global skel
    skel = make_key(load_rules(rules_path(songs)))
    raw = Path(src).read_bytes()
    data = json.loads(raw)
    sha = hashlib.sha256(raw).hexdigest()[:12]
    ours, openings = read_ours(songs)
    taken = sorted(int(m) for p in Path(songs).glob('*/*.md') for m in re.findall(r'^id: OCS-(\d+)$', p.read_text(encoding='utf-8'), re.M))
    next_id = (taken[-1] if taken else 0) + 1
    added_here = {}; matched = {}
    for x in data:
        if x.get('b') not in BOOK or not x.get('n'): continue
        book = f'{BOOK[x["b"]]} / {x["n"]}'
        first = first_line(x.get('w'))
        p = next((ours[k] for k in (KEY(first), KEY(x.get('ta'))) if k and k in ours), None)
        if p and not same_song(x, p, openings):
            report['same first words as a song we have, but a different song (kept apart)'].append(f'{book} {x["ta"]} != {p.name}')
            p = None
        if not p and x.get('w'):
            p = similar(OPENING(lyric_lines(x['w'])), openings)
            if p and not same_song(x, p, openings): p = None
            if p: report['matched by a similar opening (check)'].append(f'{x["ta"]} = {p.name}')
        if p and (p, x['b']) in matched:  # two numbers of one book on one song: "போற்றும் போற்றும்" starts two
            report['two numbers matched one song (second left out, check)'].append(f'{book} {x["ta"]} = {p.name} ({matched[p, x["b"]]})')
            continue
        if p:
            matched[p, x['b']] = book
            if add_book(p, book): report['book number added to a song we have'].append(f'{book}: {p.name}')
            if x.get('w'): add_missing_verses(p, x, book, openings[p][2])
            continue
        if not x.get('w'): continue
        k = OPENING(lyric_lines(x['w']))
        if k in added_here:  # the same song in both books
            add_book(added_here[k], book); report['same song in both books'].append(f'{book}: {added_here[k].name}'); continue
        authors, rights, note = rights_of(x.get('by', ''))
        title = title_of(first)
        rom = romanize(title)
        head = {'spec': 1, 'id': f'OCS-{next_id:05d}', 'title': title, 'title_rom': rom}
        next_id += 1
        if authors: head['authors'] = authors
        head['books'] = [book]
        head['topics'] = ['keerthanaigal' if x['b'] == 'K' else 'hymns']
        head['rights'] = rights
        notes = [n for n in (note, f'Words from the church app\'s list ({SOURCE}, songs.json sha256 {sha}). '
                 f'Its words were typed from digital copies and may have mistakes: please check against the printed book.') if n]
        head['notes'] = notes
        head['sources'] = [f'csi-devakottai-church-app:{x["b"]}{x["n"]}']
        text = '---\n' + ''.join(yaml_field(k, v) if isinstance(v, list) else f'{k}: {v}\n' if k in ('spec',) else yaml_field(k, str(v)) for k, v in head.items()) + '---\n\n' + verses(x['w'])
        name = slug(rom); q = Path(songs) / 'ta' / f'{name}.md'; n = 2
        while q.exists(): q = q.with_name(f'{name}-{n}.md'); n += 1
        q.write_text(text, encoding='utf-8')
        added_here[k] = q
        report[f'added ({rights})'].append(f'{book}: {q.name}')
    add_headings(songs)
    for k, v in report.items():
        print(f'## {k}: {len(v)}')
        for s in v[:400]: print('  ' + s)


if __name__ == '__main__':
    main(*sys.argv[1:])
