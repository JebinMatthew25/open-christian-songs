"""Details printed in the songbooks, added to the songs that carry their numbers.

  python -m tools.importers.book_meta [songs]

  - book_sections.yaml: each book's table of contents -> the song's `topics`.
  - keerthanai_headings.json: each Kristhava Keerthanaigal song's heading in the book
    (https://archive.org/details/tamil-christian-ebook-07_202302): its raga and tala -> `tune`
    (if it has none), its number in older editions -> a note, and the writer printed at its
    end. The writer is only reported when it differs from ours (names there are machine-read).
  - Paamaalai headings: see csi_songbook.add_headings.

Nothing is added twice. Writes a report to stdout.
"""
import json, re, sys, collections
from pathlib import Path
import yaml
from tools.importers.mcruncher import yaml_field

HERE = Path(__file__).parent
report = collections.defaultdict(list)


def numbers(spec):
    out = set()
    for part in str(spec).split(','):
        a, _, b = part.strip().partition('-')
        out |= set(range(int(a), int(b or a) + 1))
    return out


def sections():
    """book -> number -> [topic]"""
    data = yaml.safe_load((HERE / 'book_sections.yaml').read_text(encoding='utf-8'))
    out = {}
    for book, rows in data.items():
        m = out.setdefault(book, collections.defaultdict(list))
        for topic, _, spec in rows:
            for n in numbers(spec):
                if topic not in m[n]: m[n].append(topic)
    return out


def split(t):
    head, sep, body = t[4:].partition('\n---\n')
    return head, sep, body


def add_list_items(head, key, items, before=('scripture', 'tune', 'youtube', 'rights', 'copyright', 'license', 'ccli', 'sources', 'notes')):
    """add items to a list field of the header, creating it in its place if needed."""
    m = re.search(rf'^{key}:(?: (.+))?\n((?:  - .*\n)*)', head + '\n', re.M)
    if m:
        have = [yaml.safe_load(re.sub(r'^  - ', '', l)) for l in m.group(2).splitlines()] + ([yaml.safe_load(m.group(1))] if m.group(1) else [])
        have = [str(h) for h in have]
        new = [i for i in items if i not in have]
        if not new: return head, []
        block = yaml_field(key, have + new)
        return (head + '\n')[:m.start()] + block + (head + '\n')[m.end():].rstrip('\n'), new
    lines = head.split('\n')
    at = next((i for i, l in enumerate(lines) if re.match(rf'({"|".join(before)}):', l)), len(lines))
    lines[at:at] = yaml_field(key, items).rstrip('\n').split('\n')
    return '\n'.join(lines), items


def main(songs='songs'):
    secs = sections()
    heads = json.loads((HERE / 'keerthanai_headings.json').read_text(encoding='utf-8'))
    for p in sorted(Path(songs).glob('*/*.md')):
        t = p.read_text(encoding='utf-8')
        head, sep, body = split(t)
        changed = False
        for book, num in re.findall(r'^  - (.+?) / (\d+)$', head, re.M):
            n = int(num)
            if book in secs and secs[book].get(n):
                head, new = add_list_items(head, 'topics', secs[book][n])
                if new: changed = True; report['topics added'].append(f'{p.name}: {", ".join(new)}')
            if book == 'Kristhava Keerthanaigal' and num in heads:
                h = heads[num]
                if h['tune'] and not re.search(r'^tune:', head, re.M):
                    lines = head.split('\n')
                    at = next((i for i, l in enumerate(lines) if re.match(r'(youtube|rights|copyright|license|ccli|sources|notes):', l)), len(lines))
                    lines[at:at] = [yaml_field('tune', h['tune']).rstrip('\n')]
                    head = '\n'.join(lines); changed = True; report['tune (raga, tala) added'].append(p.name)
                if h['old'] and h['old'] != num:
                    head, new = add_list_items(head, 'notes', [f'Kristhava Keerthanaigal {num} was number {h["old"]} in older editions.'])
                    if new: changed = True
                if h['writer']:
                    report['writer printed in the book (compare with ours)'].append(
                        f'{num}: {h["writer"]}  |  ours: {", ".join(re.findall(r"^  - (.+)$", (re.search(r"^authors:\n((?:  - .*\n)*)", head + chr(10), re.M) or [None, ""])[1], re.M)) or "-"}  ({p.name})')
        if changed: p.write_text('---\n' + head + sep + body, encoding='utf-8')
    for k, v in report.items():
        print(f'## {k}: {len(v)}')
        for s in v: print('  ' + s)


if __name__ == '__main__':
    main(*sys.argv[1:])
