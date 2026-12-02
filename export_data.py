#!/usr/bin/env python3
"""Export the organized loops as compact JSON for the Max for Live generator.

Each loop: {"g": genre, "b": bars, "sw": swing%, "r": {role: [step*128 + velocity, ...]}}
Steps are 16th notes from the start of the loop.
"""
import csv, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dmparse import notes, parse_midi

LOOPS = os.path.expanduser('~/Music/Drum Monkey Loops')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'loops.json')

# Drum Monkey kit piece (from the index's "drums" column) -> engine role
PIECE_ROLE = {'KICK': 'kick', 'RIM': 'rim', 'SNARE': 'snare', 'CLAP': 'clap', 'SNAP': 'clap',
              'OFF SNARE': 'ghost', 'LOW TOM': 'ltom', 'MID TOM': 'mtom', 'CLOSED HAT': 'chh',
              'OPEN HAT': 'ohh', 'RIDE': 'ride', 'SHAKER': 'shaker', 'PERC': 'perc'}


def note_roles(drums):
    """'KICK→36, PERC→41, PERC→43' -> {36: 'kick', 41: 'perc', 43: 'perc2'}"""
    out, perc_seen = {}, 0
    for part in filter(None, (d.strip() for d in drums.split(','))):
        piece, note = part.rsplit('→', 1)
        role = PIECE_ROLE.get(piece.strip())
        if role == 'perc':
            role = 'perc' if perc_seen == 0 else 'perc2'
            perc_seen += 1
        if int(note) == 38:  # a clap/rim standing in for the snare plays the snare lane
            role = 'snare'
        if role:
            out[int(note)] = role
    return out


def main():
    rows = [r for r in csv.DictReader(open(os.path.join(LOOPS, '_index.csv'))) if r['status'] == 'ok']
    loops = []
    for r in rows:
        data = open(os.path.join(LOOPS, r['file']), 'rb').read()
        _, ppq, tracks = parse_midi(data)
        bars = int(r['bars'])
        step = ppq // 4
        roles = {}
        role_of = note_roles(r['drums'])
        for t, p, v in notes(tracks):
            role = role_of.get(p)
            if not role:
                continue
            s = int(round(t / step)) % (bars * 16)
            lst = roles.setdefault(role, [])
            code = s * 128 + v
            if all(c // 128 != s for c in lst):  # one hit per step per role
                lst.append(code)
        for k in roles:
            roles[k].sort()
        loops.append({'g': r['genre'], 'b': bars, 'sw': int((r['swing'] or '0').rstrip('%') or 0), 'r': roles})
    json.dump(loops, open(OUT, 'w'), separators=(',', ':'))
    print(f"{len(loops)} loops -> {OUT} ({os.path.getsize(OUT) // 1024} KB)")


if __name__ == '__main__':
    main()
