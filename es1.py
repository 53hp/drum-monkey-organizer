#!/usr/bin/env python3
"""Make a Korg Electribe ES-1 version of the organized loops, ready to record into the ES-1 over MIDI.

- Reads the organized loops (run organize.py first) and their kit list from _index.csv.
- Folds every drum onto the ES-1's 9 drum parts (see PARTS; set each ES-1 part to that note).
- Snaps every hit to the 16th-note grid (the ES-1 step grid). Use the ES-1's own swing instead.
- Cuts loops into 4-bar (64-step) patterns; an 8-bar loop gives part A and B, or only A
  when the second half is the same as the first.
- Writes to OUT/<Genre>/, plus _index.csv and ES-1 SETUP.txt. Rebuilds OUT every run.
"""
import csv, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dmparse import notes, parse_midi, write_midi

LOOPS = os.path.expanduser('~/Music/Drum Monkey Loops')
OUT = os.path.expanduser('~/Music/Drum Monkey Loops ES-1')
PPQ = 96
BARS = 4                     # ES-1 pattern length used here: 4 bars of 16 steps
CHANNEL = 10                 # MIDI channel in the file; Ableton uses the track's output channel anyway

# ES-1 part -> note it should be set to, and what plays on it (notes follow General MIDI).
PARTS = [
    ('Drum 1',  36, 'C1',  'Kick'),
    ('Drum 2',  38, 'D1',  'Snare (+ ghost snare)'),
    ('Drum 3',  39, 'D#1', 'Clap / snap'),
    ('Drum 4',  37, 'C#1', 'Rim (or a spare perc)'),
    ('Drum 5',  45, 'A1',  'Toms (low + mid)'),
    ('Drum 6A', 42, 'F#1', 'Closed hat'),
    ('Drum 6B', 46, 'A#1', 'Open hat'),
    ('Drum 7A', 41, 'F1',  'Perc'),
    ('Drum 7B', 43, 'G1',  'Shaker / ride / second perc'),
]

# Kit piece -> ES-1 notes it may take, in order. If all are already used by another drum,
# it shares the first one (louder hit wins when two land on the same step).
PREFS = {
    'KICK': [36], 'SNARE': [38], 'OFF SNARE': [38], 'CLAP': [39, 38], 'SNAP': [39, 38],
    'RIM': [37, 39], 'LOW TOM': [45], 'MID TOM': [45],
    'CLOSED HAT': [42], 'OPEN HAT': [46],
    'PERC': [41, 43, 37], 'SHAKER': [43, 41], 'RIDE': [43, 41, 42],
}
SHARED_OK = {'OFF SNARE', 'MID TOM'}   # these join their partner's part on purpose
ORDER = ['KICK', 'SNARE', 'CLOSED HAT', 'OPEN HAT', 'CLAP', 'SNAP', 'RIM', 'PERC', 'SHAKER',
         'RIDE', 'LOW TOM', 'MID TOM', 'OFF SNARE']


def plan(drums):
    """'KICK→36, PERC→41, ...' -> {organized note: ES-1 note}"""
    kit = []
    for part in filter(None, (d.strip() for d in drums.split(','))):
        piece, note = part.rsplit('→', 1)
        kit.append((piece.strip(), int(note)))
    if any(n == 38 for _, n in kit):   # whatever plays the snare note stays the snare
        kit = [('SNARE' if n == 38 else p, n) for p, n in kit]
    kit.sort(key=lambda pn: ORDER.index(pn[0]) if pn[0] in ORDER else len(ORDER))
    taken, out = set(), {}
    for piece, note in kit:
        prefs = PREFS.get(piece, [41, 43, 37])
        free = [n for n in prefs if n not in taken]
        es = prefs[0] if piece in SHARED_OK or not free else free[0]
        taken.add(es)
        out[note] = es
    return out


def safe(s):
    return re.sub(r'[/:\\]', '-', s).strip()


def main():
    rows = [r for r in csv.DictReader(open(os.path.join(LOOPS, '_index.csv'))) if r['status'] == 'ok']
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    index, total_hits, merged = [], 0, 0
    for r in rows:
        fmt, ppq, tracks = parse_midi(open(os.path.join(LOOPS, r['file']), 'rb').read())
        bpm = r['bpm']
        tempo = (60000000 // int(bpm)).to_bytes(3, 'big') if bpm.isdigit() else None
        mapping = plan(r['drums'])
        steps = int(r['bars']) * 16
        grid = {}                                       # (step, es note) -> velocity
        for t, p, v in notes(tracks):
            total_hits += 1
            s = int(round(t * 4 / ppq)) % steps
            k = (s, mapping[p])
            if k in grid:
                merged += 1
            grid[k] = max(v, grid.get(k, 0))

        chunks = []
        for c in range(0, steps, BARS * 16):
            hits = sorted((s - c, n, v) for (s, n), v in grid.items() if c <= s < c + BARS * 16)
            if hits and hits not in [h for _, h in chunks]:
                chunks.append((chr(ord('A') + c // (BARS * 16)), hits))
        base = os.path.splitext(os.path.basename(r['file']))[0].replace(f"{r['bars']} bars", f"{BARS} bars")
        for label, hits in chunks:
            name = base + (f' {label}' if len(chunks) > 1 else '')
            evs = [(0, ('meta', 0x03, name.encode('latin-1', 'replace')))]
            if tempo:
                evs.append((0, ('meta', 0x51, tempo)))
            evs.append((0, ('meta', 0x58, bytes([4, 2, 24, 8]))))
            on = 0x90 | (CHANNEL - 1)
            for s, n, v in hits:
                t = s * PPQ // 4
                evs.append((t, ('ch', on, [n, v])))
                evs.append((t + PPQ // 8, ('ch', on, [n, 0])))
            evs.sort(key=lambda e: (e[0], e[1][0] != 'meta', e[1][0] == 'ch' and e[1][2][1] > 0))
            evs.append((BARS * 16 * PPQ // 4, ('meta', 0x2F, b'')))
            genre = safe(r['genre'])
            os.makedirs(os.path.join(OUT, genre), exist_ok=True)
            dest = os.path.join(OUT, genre, name + '.mid')
            open(dest, 'wb').write(write_midi(0, PPQ, [evs]))
            parts = ', '.join(sorted({f"{pc}→{dict((p[1], p[0]) for p in PARTS)[mapping[n]]}"
                                      for pc, n in ((x.rsplit('→', 1)[0].strip(), int(x.rsplit('→', 1)[1]))
                                                    for x in r['drums'].split(',') if x.strip())}))
            index.append(dict(genre=r['genre'], bpm=bpm, swing=r['swing'], file=os.path.relpath(dest, OUT),
                              parts=parts, source=r['file']))

    with open(os.path.join(OUT, '_index.csv'), 'w', newline='') as fh:
        w = csv.DictWriter(fh, ['genre', 'bpm', 'swing', 'file', 'parts', 'source'])
        w.writeheader(); w.writerows(index)
    with open(os.path.join(OUT, 'ES-1 SETUP.txt'), 'w') as fh:
        fh.write('Set each ES-1 drum part to this MIDI note (Global mode), all on the same MIDI channel:\n\n')
        for part, n, name, what in PARTS:
            fh.write(f'  {part:8s} note {n}  ({name:3s})  {what}\n')
        fh.write(f'\nEvery file is {BARS} bars (64 steps), snapped to 16ths. 8-bar loops are split into A and B\n'
                 '(only A when both halves are the same). The original swing is in _index.csv:\n'
                 'dial it in with the ES-1 swing setting.\n')
    print(f"{len(index)} ES-1 patterns from {len(rows)} loops -> {OUT}")
    print(f"  {merged} of {total_hits} hits landed on a step another drum on the same part already had")


if __name__ == '__main__':
    main()
