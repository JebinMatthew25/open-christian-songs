"""Search keys: turn lyrics or a query into a rough phonetic key, so spellings meet.

The rules are data, kept per language in search-rules/<lang>.yaml. This file only
applies them. Apps use the keys in the export, and apply the same steps to queries.

    rules = load_rules('search-rules/ta.yaml')
    key = make_key(rules)
    key('இயேசுவின் நாமமே') == key('yesuvin naamam')   # 'yesuvin namame' vs 'yesuvin namam'
"""
import re
from pathlib import Path

import yaml


def load_rules(path):
    return yaml.safe_load(Path(path).read_text(encoding='utf-8'))


def rules_path(songs_dir, lang='ta'):
    """search-rules/<lang>.yaml next to the songs folder."""
    return Path(songs_dir).resolve().parent / 'search-rules' / f'{lang}.yaml'


def make_key(rules):
    s2l = rules['script_to_latin']
    vowels, signs, consonants, virama = s2l['vowels'], s2l['signs'], s2l['consonants'], s2l['virama']
    replacements = [tuple(r) for r in rules['replacements']]

    def to_latin(s):
        out = []; i = 0
        while i < len(s):
            ch = s[i]; nx = s[i + 1] if i + 1 < len(s) else ''
            if ch in consonants:
                if nx == virama: out.append(consonants[ch]); i += 2; continue
                if nx in signs: out.append(consonants[ch] + signs[nx]); i += 2; continue
                out.append(consonants[ch] + 'a'); i += 1; continue
            out.append(vowels.get(ch, ch)); i += 1
        return ''.join(out)

    def key(s):
        s = re.sub(r'[^a-z ]', ' ', to_latin(s or '').lower())
        for a, b in replacements: s = s.replace(a, b)
        s = re.sub(r'(.)\1+', r'\1', s)
        words = []
        for w in s.split():
            if w.startswith('iye'): w = 'ye' + w[3:]
            elif w.startswith('ie'): w = 'ye' + w[2:]
            if w.startswith('esu'): w = 'y' + w
            words.append(w)
        return ' '.join(words)

    return key
