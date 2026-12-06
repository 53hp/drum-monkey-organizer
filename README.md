# Drum Monkey Organizer

Tools for making use of the MIDI loops exported from the Unison **Drum Monkey** plugin.

- **`organize.py`** sorts Drum Monkey's MIDI exports by genre and remaps them onto a standard drum layout (kick C1/36, snare 38, hats 42/46, everything within C1–B1). It skips duplicates and never touches the original exports.
- **`es1.py`** makes a Korg Electribe **ES-1** version: drums folded onto the ES-1's 9 parts, snapped to 16ths and cut into 4-bar patterns, ready to record into the ES-1 over MIDI.
- **`export_data.py` + `build_device.py`** build **Groove Engine**, a Max for Live MIDI Generator that plays back the organized loops by style (`engine.js` does the pattern logic, `loops.json` holds the loop data).

## Run

Needs Python 3 (and Node.js for `build_device.py`).

```bash
python3 organize.py       # sort and remap the exports
python3 es1.py            # optional: ES-1 patterns
python3 export_data.py    # loops -> loops.json
python3 build_device.py   # build Groove Engine.amxd into your Ableton User Library
```

Folder paths are set at the top of each script; change them to match where your Drum Monkey exports live.
