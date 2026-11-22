import re, html, struct

def read_vlq(b, i):
    v = 0
    while True:
        c = b[i]; i += 1
        v = (v << 7) | (c & 0x7F)
        if not c & 0x80: return v, i

def parse_midi(data):
    """Return (ppq, tracks) where each track is a list of (abs_tick, raw_event_bytes, kind)."""
    assert data[:4] == b'MThd'
    hlen = struct.unpack('>I', data[4:8])[0]
    fmt, ntrk, ppq = struct.unpack('>HHH', data[8:14])
    i = 8 + hlen
    tracks = []
    while i < len(data) and data[i:i+4] == b'MTrk':
        tlen = struct.unpack('>I', data[i+4:i+8])[0]
        b = data[i+8:i+8+tlen]; i += 8 + tlen
        j = 0; t = 0; status = None; evs = []
        while j < len(b):
            d, j = read_vlq(b, j); t += d
            c = b[j]
            if c == 0xFF:
                typ = b[j+1]; ln, k = read_vlq(b, j+2)
                evs.append((t, ('meta', typ, bytes(b[k:k+ln])))); j = k + ln
            elif c in (0xF0, 0xF7):
                ln, k = read_vlq(b, j+1)
                evs.append((t, ('sysex', c, bytes(b[k:k+ln])))); j = k + ln
            else:
                if c & 0x80: status = c; j += 1
                n = 1 if (status & 0xF0) in (0xC0, 0xD0) else 2
                evs.append((t, ('ch', status, list(b[j:j+n])))); j += n
        tracks.append(evs)
    return fmt, ppq, tracks

def write_vlq(v):
    out = [v & 0x7F]; v >>= 7
    while v: out.append((v & 0x7F) | 0x80); v >>= 7
    return bytes(reversed(out))

def write_midi(fmt, ppq, tracks):
    out = b'MThd' + struct.pack('>IHHH', 6, fmt, len(tracks), ppq)
    for evs in tracks:
        body = b''; last = 0
        for t, ev in evs:
            body += write_vlq(t - last); last = t
            if ev[0] == 'meta': body += bytes([0xFF, ev[1]]) + write_vlq(len(ev[2])) + ev[2]
            elif ev[0] == 'sysex': body += bytes([ev[1]]) + write_vlq(len(ev[2])) + ev[2]
            else: body += bytes([ev[1]] + ev[2])
        out += b'MTrk' + struct.pack('>I', len(body)) + body
    return out

def metadata(data):
    s = data.decode('latin-1')
    m = re.search(r'<DrumMonkey .*?</DrumMonkey>', s, re.S)
    if not m: return None
    x = m.group(0)
    g = lambda pat: (lambda r: html.unescape(r.group(1)) if r else None)(re.search(pat, x))
    pads = [dict(id=html.unescape(a), cat=html.unescape(b), piece=html.unescape(c))
            for a, b, c in re.findall(r'<Pad id="([^"]*)" midiLineCategory="([^"]*)" kitPiece="([^"]*)"', x)]
    return dict(genre=g(r'genre="([^"]*)"'), length=g(r'patternLength="([^"]*)"'),
                swing=g(r'Swing="([^"]*)"'), preset=g(r'presetName="([^"]*)"'),
                pattern=g(r'currentPattern="([^"]*)"'), pads=pads)

def notes(tracks):
    out = []
    for evs in tracks:
        for t, ev in evs:
            if ev[0] == 'ch' and (ev[1] & 0xF0) == 0x90 and ev[2][1] > 0:
                out.append((t, ev[2][0], ev[2][1]))
    return sorted(out)
