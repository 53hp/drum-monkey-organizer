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

ROLE = {36: 'kick', 35: 'kick', 37: 'rim', 38: 'snare', 39: 'clap', 40: 'ghost',
        42: 'chh', 44: 'chh', 46: 'ohh', 45: 'ltom', 41: 'ltom', 47: 'mtom', 48: 'mtom',
        51: 'ride', 59: 'ride', 56: 'perc', 54: 'perc', 75: 'perc2', 76: 'perc2', 77: 'perc2',
        70: 'shaker', 82: 'shaker'}


def main():
    rows = [r for r in csv.DictReader(open(os.path.join(LOOPS, '_index.csv'))) if r['status'] == 'ok']
    loops = []
    for r in rows:
        data = open(os.path.join(LOOPS, r['file']), 'rb').read()
        _, ppq, tracks = parse_midi(data)
        bars = int(r['bars'])
        step = ppq // 4
        roles = {}
        for t, p, v in notes(tracks):
            role = ROLE.get(p)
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
