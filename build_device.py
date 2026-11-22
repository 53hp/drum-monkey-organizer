#!/usr/bin/env python3
"""Build the Groove Engine Max for Live MIDI Generator (.amxd) and install it in the User Library."""
import json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.expanduser('~/Music/Ableton/User Library/MIDI Tools/Max Generators/Groove Engine.amxd')
sys.path.insert(0, HERE)
import subprocess  # noqa: E402
STYLE_NAMES = json.loads(subprocess.check_output(['node', '-e', "console.log(JSON.stringify(require('./engine.js').STYLES.map(s => s.name)))"], cwd=HERE))

boxes, lines = [], []
_n = [0]


def box(maxclass, rect, text=None, pres=None, nin=1, nout=1, otypes=None, **attrs):
    _n[0] += 1
    b = {'id': f'obj-{_n[0]}', 'maxclass': maxclass, 'numinlets': nin, 'numoutlets': nout,
         'patching_rect': rect}
    if otypes is not None:
        b['outlettype'] = otypes
    elif nout:
        b['outlettype'] = [''] * nout
    if text is not None:
        b['text'] = text
    if pres is not None:
        b['presentation'] = 1
        b['presentation_rect'] = pres
    b.update(attrs)
    boxes.append({'box': b})
    return b['id']


def link(a, b, outlet=0, inlet=0):
    lines.append({'patchline': {'source': [a, outlet], 'destination': [b, inlet]}})


def param(longname, shortname, ptype, mmin=0, mmax=100, initial=0, unitstyle=0, enum=None):
    v = {'parameter_longname': longname, 'parameter_shortname': shortname, 'parameter_type': ptype,
         'parameter_mmin': mmin, 'parameter_mmax': mmax, 'parameter_initial': [initial],
         'parameter_initial_enable': 1, 'parameter_unitstyle': unitstyle}
    if enum:
        v['parameter_enum'] = enum
    return {'valueof': v}


code = ('var LOOPS = ' + open(os.path.join(HERE, 'loops.json')).read() + ';\n\n'
        + open(os.path.join(HERE, 'engine.js')).read() + '\n\n'
        + open(os.path.join(HERE, 'glue.js')).read())

# --- core objects (outside the visible panel) ---
mt_in = box('newobj', [200, 20, 95, 20], 'live.miditool.in', nout=2)
p_notes = box('newobj', [200, 60, 85, 20], 'prepend notes')
p_ctx = box('newobj', [300, 60, 95, 20], 'prepend context')
js = box('v8.codebox', [200, 420, 300, 120], nout=3, code=code, filename='none', fontname='Menlo',
         fontsize=10.0, saved_object_attributes={'parameter_enable': 0})
mt_out = box('newobj', [200, 560, 100, 20], 'live.miditool.out', nout=0, otypes=[])
link(mt_in, p_notes, 0); link(mt_in, p_ctx, 1)
link(p_notes, js); link(p_ctx, js)
link(js, mt_out, 0); link(js, mt_in, 1)

thisdev = box('newobj', [520, 20, 85, 20], 'live.thisdevice', nout=3)
dly = box('newobj', [520, 50, 60, 20], 'delay 200', nin=2)
rdy = box('message', [520, 80, 50, 20], 'ready 1', nin=2)
link(thisdev, dly); link(dly, rdy); link(rdy, js)

seed_set = box('newobj', [520, 580, 70, 20], 'prepend set')
link(js, seed_set, 2)


def control(maxclass, msg, rect, pres, sattrs, nout, **extra):
    c = box(maxclass, rect, pres=pres, nout=nout, saved_attribute_attributes={'valueof': sattrs['valueof']},
            varname=sattrs['valueof']['parameter_longname'], parameter_enable=1, **extra)
    p = box('newobj', [rect[0], rect[1] + 60, 90, 20], 'prepend ' + msg)
    link(c, p); link(p, js)
    return c


# --- panel (152 x 147) ---
GRAY = {'fontname': 'Ableton Sans Medium', 'fontsize': 9.0}
style_menu = control('live.menu', 'style', [20, 200, 100, 15], [1, 2, 100, 15],
                     param('Style', 'Style', 2, 0, len(STYLE_NAMES) - 1, 0, 0, STYLE_NAMES), 3,
                     otypes=['', '', 'float'])

new_btn = box('live.text', [130, 200, 40, 15], pres=[104, 2, 46, 15], nout=2, otypes=['', ''],
              text='New', texton='New', mode=0, varname='New', parameter_enable=1,
              saved_attribute_attributes={'valueof': {'parameter_longname': 'New', 'parameter_shortname': 'New',
                                                      'parameter_type': 2, 'parameter_mmax': 1,
                                                      'parameter_enum': ['val1', 'val2']}})
sel = box('newobj', [130, 240, 35, 20], 'sel 1', nin=2, nout=2, otypes=['bang', ''])
nmsg = box('message', [130, 270, 55, 20], 'newseed', nin=2)
link(new_btn, sel); link(sel, nmsg); link(nmsg, js)

seedbox = control('live.numbox', 'seed', [600, 580, 50, 15], None,
                  param('Seed', 'Seed', 1, 0, 99999, 1, 0), 2, otypes=['', 'float'])
link(seed_set, seedbox)

dials = [('Variation', 'Var', 'variation', 40), ('Density', 'Dens', 'density', 100), ('Perc', 'Perc', 'perc', 100),
         ('Swing', 'Swing', 'swing', 62), ('Fills', 'Fills', 'fills', 50), ('Humanize', 'Human', 'humanize', 30)]
for i, (longname, short, msg, init) in enumerate(dials):
    col, row = i % 3, i // 3
    mmax = 200 if msg in ('density', 'perc') else 100
    control('live.dial', msg, [20 + i * 60, 320, 44, 47], [2 + col * 50, 20 + row * 48, 48, 47],
            param(longname, short, 1, 0, mmax, init, 5), 2, otypes=['', 'float'], showname=1, shownumber=1)

for i, (name, msg) in enumerate([('Kick', 'lock_kick'), ('Snare', 'lock_snare'), ('Hats', 'lock_hats'),
                                 ('Perc', 'lock_perc')]):
    t = box('live.text', [20 + i * 50, 440, 36, 15], pres=[2 + i * 37.5, 120, 35, 15], nout=2, otypes=['', ''],
            text=name, texton='● ' + name, mode=1, varname='Lock ' + name, parameter_enable=1,
            saved_attribute_attributes={'valueof': {'parameter_longname': 'Lock ' + name,
                                                    'parameter_shortname': 'Lock ' + name, 'parameter_type': 2,
                                                    'parameter_mmax': 1, 'parameter_enum': ['off', 'on'],
                                                    'parameter_initial': [0], 'parameter_initial_enable': 1}})
    p = box('newobj', [20 + i * 50, 480, 90, 20], 'prepend ' + msg)
    link(t, p); link(p, js)

box('live.comment', [20, 520, 40, 15], 'lock = keep what is in the clip', pres=[2, 134, 148, 13], nout=0, otypes=[], fontsize=8.0,
    textjustification=1)

patcher = {
    'patcher': {
        'fileversion': 1,
        'appversion': {'major': 9, 'minor': 0, 'revision': 0, 'architecture': 'x64', 'modernui': 1},
        'classnamespace': 'box', 'rect': [100.0, 100.0, 900.0, 700.0], 'openrect': [0.0, 0.0, 152.0, 147.0],
        'bglocked': 0, 'openinpresentation': 1, 'default_fontsize': 10.0, 'default_fontface': 0,
        'default_fontname': 'Arial Bold', 'gridonopen': 1, 'gridsize': [8.0, 8.0], 'gridsnaponopen': 1,
        'objectsnaponopen': 1, 'statusbarvisible': 2, 'toolbarvisible': 1, 'boxanimatetime': 500,
        'enablehscroll': 1, 'enablevscroll': 1, 'devicewidth': 0.0,
        'description': 'Drum pattern generator trained on your Drum Monkey loops', 'digest': '', 'tags': '',
        'style': '', 'subpatcher_template': '', 'assistshowspatchername': 0,
        'boxes': boxes, 'lines': lines, 'dependency_cache': [], 'latency': 0, 'is_mpe': 0,
        'minimum_live_version': '', 'minimum_max_version': '', 'platform_compatibility': 0,
        'project': {'version': 1, 'creationdate': 3590052493, 'modificationdate': 3590052493,
                    'viewrect': [25.0, 124.0, 300.0, 500.0], 'autoorganize': 1, 'hideprojectwindow': 1,
                    'showdependencies': 1, 'autolocalize': 0, 'contents': {'patchers': {}}, 'layout': {},
                    'searchpath': {}, 'detailsvisible': 0, 'amxdtype': 1851877223, 'readonly': 0,
                    'devpathtype': 0, 'devpath': '.', 'sortmode': 0, 'viewmode': 0, 'includepackages': 0},
        'autosave': 0,
    }
}

body = json.dumps(patcher, indent=1).encode('utf-8') + b'\n\x00'
data = b'ampf' + struct.pack('<I', 4) + b'nagg' + b'meta' + struct.pack('<I', 4) + struct.pack('<I', 0) \
    + b'ptch' + struct.pack('<I', len(body)) + body
os.makedirs(os.path.dirname(DEST), exist_ok=True)
open(DEST, 'wb').write(data)
print(f"wrote {DEST} ({len(data) // 1024} KB)")
