#!/usr/bin/env python3
"""Organize Unison Drum Monkey MIDI exports by genre, remapped onto the first 12 drum notes (C1..B1).

- Reads every .mid in the Drum Monkey Exports folder (skips anything inside an `_ignore` folder).
- Drum Monkey writes Pad 1..8 on notes 60..67; the hidden block in each file says which drum each pad is.
- Writes copies to OUT/<Genre>/ with kick on 36 (C1), snare 38, hats 42/46, and every drum inside 36..47.
- Skips duplicates and files whose notes don't match their pad list (edited test drags).
- Never modifies or deletes the original exports. Safe to re-run: it rebuilds the output folder.
"""
import csv, glob, hashlib, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dmparse import metadata, notes, parse_midi, write_midi

EXPORTS = os.path.expanduser('~/Music/Unison/Unison Drum Monkey/Exports')
OUT = os.path.expanduser('~/Music/Drum Monkey Loops')

# The kit lives only on the first 12 notes, C1..B1 (36..47).
# These seven are filled first; the other five are used when a kit needs more slots.
PRIORITY = [36, 38, 40, 42, 44, 45, 46]          # C1 D1 E1 F#1 G#1 A1 A#1
EXTRA = [37, 39, 41, 43, 47]                     # C#1 D#1 F1 G1 B1
KIT = PRIORITY + EXTRA

# Preferred note per kit piece, then fallbacks if a kit has two of the same kind.
GM = {
    'KICK':       [36, 37],
    'RIM':        [37],
    'SNARE':      [38, 40],
    'CLAP':       [39],
    'SNAP':       [39],
    'OFF SNARE':  [40, 38],
    'LOW TOM':    [45, 41],
    'MID TOM':    [47, 43],
    'CLOSED HAT': [42, 44],
    'OPEN HAT':   [46, 44],
    'RIDE':       [44, 43],
    'SHAKER':     [43, 41],
    'PERC':       [41, 43, 47, 37, 39],
}
SPARE = KIT  # anything unknown or still colliding (a kit has at most 8 pads, so this never runs out)


def safe(s):
    return re.sub(r'[/:\\]', '-', s).strip()


def pad_map(pads, played):
    """Map Drum Monkey note (60 + pad index) -> GM note, for pads that actually play."""
    used, mapping = set(), {}
    # Drum Monkey tags some claps/rims/snaps with the "Snare" role. When the kit has no real
    # snare playing, put that drum on the snare note (38); otherwise it keeps its own note.
    has_snare = any(p['piece'] == 'SNARE' and 60 + i in played for i, p in enumerate(pads))
    for i, p in enumerate(pads):
        if not p['piece'] or 60 + i not in played:
            continue
        prefs = GM.get(p['piece'], [])
        if p['cat'] == 'Snare' and p['piece'] != 'SNARE' and not has_snare:
            prefs = [38] + prefs
        for n in prefs + SPARE:
            if n not in used:
                used.add(n); mapping[60 + i] = n
                break
    return mapping


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    seen, rows, counters = {}, [], {}
    files = [f for f in glob.glob(os.path.join(EXPORTS, '**', '*.mid'), recursive=True)
             if '/_ignore' not in f]
    files.sort(key=lambda f: os.path.getmtime(f))
    for f in files:
        src = os.path.relpath(f, EXPORTS)
        data = open(f, 'rb').read()
        meta = metadata(data)
        fmt, ppq, tracks = parse_midi(data)
        ns = notes(tracks)
        if not meta or not meta['genre']:
            rows.append(dict(status='skipped: no Drum Monkey info', source=src)); continue
        mapping = pad_map(meta['pads'], {p for _, p, _ in ns})
        stray = sorted({p for _, p, _ in ns} - set(mapping))
        if stray:
            rows.append(dict(status='skipped: notes do not match pads (edited?)', source=src,
                             genre=meta['genre'])); continue
        key = hashlib.md5(repr(ns).encode()).hexdigest()
        if key in seen:
            rows.append(dict(status='skipped: duplicate of ' + seen[key], source=src,
                             genre=meta['genre'])); continue

        bpm = (re.search(r'(\d+) BPM', os.path.basename(f)) or [None, '?'])[1]
        bars = (meta['length'] or '').split()[0] or '?'
        genre = safe(meta['genre'])
        counters[genre] = counters.get(genre, 0) + 1
        name = f"{genre} - {bpm} BPM - {bars} bars - {counters[genre]:02d}"

        new_tracks = []
        for evs in tracks:
            out = []
            for t, ev in evs:
                if ev[0] == 'ch' and (ev[1] & 0xF0) in (0x80, 0x90, 0xA0) and ev[2][0] in mapping:
                    ev = ('ch', ev[1], [mapping[ev[2][0]]] + ev[2][1:])
                elif ev[0] == 'meta' and ev[1] == 0x03:
                    ev = ('meta', 0x03, name.encode('latin-1', 'replace'))
                out.append((t, ev))
            new_tracks.append(out)

        os.makedirs(os.path.join(OUT, genre), exist_ok=True)
        dest = os.path.join(OUT, genre, name + '.mid')
        open(dest, 'wb').write(write_midi(fmt, ppq, new_tracks))
        seen[key] = src
        drums = ', '.join(f"{p['piece']}→{mapping[60+i]}" for i, p in enumerate(meta['pads'])
                          if 60 + i in mapping and any(n == 60 + i for _, n, _ in ns))
        rows.append(dict(status='ok', source=src, genre=meta['genre'], bpm=bpm, bars=bars,
                         swing=meta['swing'], file=os.path.relpath(dest, OUT), drums=drums))

    with open(os.path.join(OUT, '_index.csv'), 'w', newline='') as fh:
        w = csv.DictWriter(fh, ['status', 'genre', 'bpm', 'bars', 'swing', 'file', 'drums', 'source'])
        w.writeheader(); w.writerows(rows)

    ok = [r for r in rows if r['status'] == 'ok']
    print(f"{len(ok)} loops organized into {OUT}")
    for g in sorted(counters, key=lambda g: -counters[g]):
        print(f"  {counters[g]:3d}  {g}")
    for r in rows:
        if r['status'] != 'ok':
            print(f"  skipped {r['source']}: {r['status'][9:]}")


if __name__ == '__main__':
    main()
