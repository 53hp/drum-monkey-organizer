// Groove engine: makes new drum patterns from your Drum Monkey loop library.
// Works in Node (for testing) and inside the Max for Live device (v8).
// Expects a global/argument LOOPS array from export_data.py.

// Every drum sits on the first 12 notes, C1..B1 (36..47). perc2 shares F1 with perc.
var NOTE = { kick: 36, rim: 37, snare: 38, clap: 39, ghost: 40, perc: 41, chh: 42, shaker: 43,
  ride: 44, ltom: 45, ohh: 46, mtom: 47, perc2: 41 };
var PITCH_ROLE = {};
for (var r in NOTE) if (!PITCH_ROLE[NOTE[r]]) PITCH_ROLE[NOTE[r]] = r;

var BACKBONE = ['kick', 'snare', 'clap'];
var HATS = ['chh', 'ohh', 'ride'];
var PERC = ['perc', 'perc2', 'shaker', 'rim', 'ghost'];
var TOMS = ['ltom', 'mtom'];
var ROLES = BACKBONE.concat(HATS, PERC, TOMS);
var LOCK_GROUP = { kick: 'kick', snare: 'snare', clap: 'snare', chh: 'hats', ohh: 'hats', ride: 'hats',
  perc: 'perc', perc2: 'perc', shaker: 'perc', rim: 'perc', ghost: 'snare', ltom: 'perc', mtom: 'perc' };

// anchors give the kick/snare backbone, donors give hats and percussion
var STYLES = [
  { name: 'Organic Dance', anchors: ['House & Deep House', 'Dancehall & Afrobeats', 'Disco', 'Techno & Melodic Techno'],
    donors: ['Folk & Indie', 'Ambient & Downtempo', 'Dancehall & Afrobeats', 'House & Deep House', 'Latin', 'Ethnic', 'Funk'], swing: 62 },
  { name: 'House', anchors: ['House & Deep House', 'Disco'], donors: ['House & Deep House', 'Disco'], swing: 65 },
  { name: 'Techno', anchors: ['Techno & Melodic Techno', 'Big Room & Progressive House', 'Trance & Psytrance'],
    donors: ['Techno & Melodic Techno', 'Big Room & Progressive House'], swing: 0 },
  { name: 'Afro & Dancehall', anchors: ['Dancehall & Afrobeats', 'Reggaeton', 'Latin'],
    donors: ['Dancehall & Afrobeats', 'Latin', 'Reggaeton', 'Ethnic'], swing: 60 },
  { name: 'Folk & Indie', anchors: ['Folk & Indie', 'Country', 'Rock & Metal'], donors: ['Folk & Indie', 'Country'], swing: 0 },
  { name: 'Funk & Soul', anchors: ['Funk', 'Soul', 'Gospel', 'Jazz'], donors: ['Funk', 'Soul', 'Gospel', 'Jazz'], swing: 50 },
  { name: 'Hip Hop', anchors: ['Hip Hop & Rap', 'Lo-Fi'], donors: ['Hip Hop & Rap', 'Lo-Fi'], swing: 0 },
  { name: 'Trap & Future Bass', anchors: ['Future Bass & Melodic Trap', 'Trap', 'Dubstep'],
    donors: ['Future Bass & Melodic Trap', 'Trap', 'Dubstep'], swing: 0 },
  { name: 'Drum & Bass', anchors: ['Drum & Bass'], donors: ['Drum & Bass'], swing: 0 },
  { name: 'Ambient & Downtempo', anchors: ['Ambient & Downtempo', 'Lo-Fi', 'Synthwave & Synth-Pop'],
    donors: ['Ambient & Downtempo', 'Folk & Indie', 'Lo-Fi'], swing: 0 },
  { name: 'Synthwave & Pop', anchors: ['Synthwave & Synth-Pop', 'Disco', 'Big Room & Progressive House'],
    donors: ['Synthwave & Synth-Pop', 'Disco'], swing: 0 },
  { name: 'Everything', anchors: null, donors: null, swing: 30 }
];

function rng(seed) { // mulberry32
  var a = (seed >>> 0) || 1;
  return function () {
    a = (a + 0x6D2B79F5) | 0;
    var t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function pick(R, arr) { return arr[Math.floor(R() * arr.length)]; }
function clamp(v, lo, hi) { return v < lo ? lo : v > hi ? hi : v; }

function pool(loops, genres) {
  if (!genres) return loops.slice();
  var out = loops.filter(function (l) { return genres.indexOf(l.g) >= 0; });
  return out.length ? out : loops.slice();
}

// role lane of a loop, tiled to `steps`: array of velocities (0 = no hit)
function lane(loop, role, steps) {
  var src = loop.r[role] || [], len = loop.b * 16, out = new Array(steps);
  for (var i = 0; i < steps; i++) out[i] = 0;
  for (var rep = 0; rep * len < steps; rep++)
    for (var j = 0; j < src.length; j++) {
      var s = Math.floor(src[j] / 128) + rep * len;
      if (s < steps) out[s] = src[j] % 128;
    }
  return out;
}

// per-role probability of a hit on each of 16 steps across a pool, split into normal bars and fill bars
function profile(loops) {
  var p = {};
  ROLES.forEach(function (role) {
    var hit = [new Array(16).fill(0), new Array(16).fill(0)], bars = [0, 0], vel = new Array(16).fill(0), vn = new Array(16).fill(0);
    loops.forEach(function (l) {
      for (var b = 0; b < l.b; b++) bars[(b % 4 === 3) ? 1 : 0]++;
      (l.r[role] || []).forEach(function (c) {
        var s = Math.floor(c / 128), b = Math.floor(s / 16), k = (b % 4 === 3) ? 1 : 0;
        hit[k][s % 16]++; vel[s % 16] += c % 128; vn[s % 16]++;
      });
    });
    p[role] = {
      prob: hit.map(function (h, k) { return h.map(function (x) { return bars[k] ? x / bars[k] : 0; }); }),
      vel: vel.map(function (v, i) { return vn[i] ? v / vn[i] : 90; })
    };
  });
  return p;
}

var _cache = {};
function styleData(loops, si) {
  if (_cache[si]) return _cache[si];
  var st = STYLES[si] || STYLES[0];
  var anchors = pool(loops, st.anchors), donors = pool(loops, st.donors);
  return (_cache[si] = { st: st, anchors: anchors, donors: donors, prof: profile(donors.concat(anchors)) });
}

/**
 * opts: style (index), seed, variation 0-100, density 0-200, perc 0-200, swing 0-100,
 *       fills 0-100 (50 = as recorded), humanize 0-100, locks {kick,snare,hats,perc}
 * len: length in beats. existing: [{pitch,start_time,...}] relative to selection start (kept for locked groups)
 * returns notes [{pitch,start_time,duration,velocity}] relative to selection start
 */
function generate(loops, opts, len, existing) {
  var D = styleData(loops, opts.style | 0);
  var R = rng((opts.seed | 0) * 7919 + (opts.style | 0) * 104729 + 1);
  var steps = Math.max(1, Math.round(len * 4));
  var v = clamp(opts.variation, 0, 100) / 100;
  var dens = clamp(opts.density, 0, 200) / 100;
  var percAmt = clamp(opts.perc, 0, 200) / 100;
  var fills = clamp(opts.fills, 0, 100) / 100;
  var hum = clamp(opts.humanize, 0, 100) / 100;
  var locks = opts.locks || {};

  var anchor = pick(R, D.anchors);
  var grid = {};

  // 1. backbone from the anchor (rarely from another anchor at high variation)
  var bbSource = (R() < v * 0.35) ? pick(R, D.anchors) : anchor;
  BACKBONE.forEach(function (role) { grid[role] = lane(bbSource, role, steps); });
  // keep snare role and clap role from fighting: if the source has neither, borrow from anchor
  if (!grid.snare.some(Boolean) && !grid.clap.some(Boolean)) grid.snare = lane(anchor, 'snare', steps);

  // 2. hats and percussion: each group may come from a donor loop
  function groupSource(chance) { return R() < chance ? pick(R, D.donors) : anchor; }
  var hatSrc = groupSource(v * 0.8);
  HATS.forEach(function (role) { grid[role] = lane(hatSrc, role, steps); });
  var percSrc = groupSource(v * 0.9);
  var percSrc2 = groupSource(v * 0.6);
  ['perc', 'shaker'].forEach(function (role) { grid[role] = lane(percSrc, role, steps); });
  ['perc2', 'rim'].forEach(function (role) { grid[role] = lane(percSrc2, role, steps); });
  grid.ghost = lane(bbSource, 'ghost', steps);
  TOMS.forEach(function (role) { grid[role] = lane(anchor, role, steps); });

  // 3. step mutations from the style's probability map (more with variation)
  var P = D.prof;
  ROLES.forEach(function (role) {
    var isBB = BACKBONE.indexOf(role) >= 0;
    var mut = v * (isBB ? 0.12 : 0.3);
    if (!mut) return;
    var g = grid[role], has = g.some(Boolean);
    if (!has && !isBB) return; // don't invent whole new lanes here
    for (var s = 0; s < steps; s++) {
      if (R() >= mut) continue;
      var k = (Math.floor(s / 16) % 4 === 3) ? 1 : 0, p = P[role].prob[k][s % 16];
      if (isBB && s % 4 === 0 && role === 'kick' && g[s]) continue; // keep kicks on the beat
      g[s] = (R() < p) ? Math.round(P[role].vel[s % 16]) : 0;
    }
  });

  // 4. density (all) and percussion amount (perc lanes)
  function thin(role, amount, protect) {
    var g = grid[role];
    if (amount < 1) {
      for (var s = 0; s < steps; s++) if (g[s] && !(protect && protect(s)) && R() > amount) g[s] = 0;
    } else if (amount > 1) {
      var extra = amount - 1, k;
      for (var s2 = 0; s2 < steps; s2++) {
        if (g[s2]) continue;
        k = (Math.floor(s2 / 16) % 4 === 3) ? 1 : 0;
        var p = P[role].prob[k][s2 % 16];
        if (R() < p * extra * 0.9) g[s2] = Math.round(P[role].vel[s2 % 16] * (0.7 + R() * 0.25));
      }
    }
  }
  var onBeat = function (s) { return s % 4 === 0; };
  var backbeat = function (s) { return s % 16 === 4 || s % 16 === 12; };
  thin('kick', Math.min(dens, 1.4), onBeat);
  thin('snare', Math.min(dens, 1.3), backbeat);
  thin('clap', Math.min(dens, 1.3), backbeat);
  HATS.forEach(function (r) { thin(r, dens); });
  PERC.forEach(function (r) { thin(r, dens * percAmt); });
  // lots of perc but none in the source: borrow a shaker/perc lane from a donor
  if (percAmt > 1.2 && !grid.perc.some(Boolean) && !grid.shaker.some(Boolean)) {
    var d = pick(R, D.donors);
    grid.shaker = lane(d, 'shaker', steps); grid.perc = lane(d, 'perc', steps);
  }
  if (percAmt === 0) PERC.forEach(function (r) { grid[r] = grid[r].map(function () { return 0; }); });

  // 5. fills on the last beat of every 4th bar
  for (var bar = 3; bar * 16 < steps; bar += 4) {
    var start = bar * 16 + 12;
    if (start + 3 >= steps) break;
    if (fills < 0.5) {
      if (R() < (0.5 - fills) * 2) // replace fill with the groove of bar 1
        ['snare', 'clap', 'kick', 'ltom', 'mtom', 'ghost'].forEach(function (role) {
          for (var i = 0; i < 4; i++) grid[role][start + i] = grid[role][12 + i];
        });
    } else if (fills > 0.5 && R() < (fills - 0.5) * 2) {
      var type = R();
      if (type < 0.5) { // snare roll building up
        var roll = fills > 0.8 ? 1 : 2;
        for (var j = 0; j < 4; j += roll) grid.snare[start + j] = Math.round(70 + j * 12 + R() * 10);
      } else if (type < 0.8) { // toms down
        grid.mtom[start] = 100; grid.mtom[start + 1] = 95; grid.ltom[start + 2] = 105; grid.ltom[start + 3] = 110;
      } else { // borrow a donor's fill beat
        var fd = pick(R, D.donors), fl = fd.b * 16, from = (fd.b >= 4 ? 3 * 16 : (fd.b - 1) * 16) + 12;
        ['snare', 'clap', 'kick', 'ltom', 'mtom'].forEach(function (role) {
          var src = lane(fd, role, fl);
          for (var i = 0; i < 4; i++) if (src[from + i]) grid[role][start + i] = src[from + i];
        });
      }
      if (fills > 0.85 && start + 4 < steps) grid.ohh[start + 3] = grid.ohh[start + 3] || 90;
    }
  }

  // 6. locked groups keep what is already in the clip
  var out = [];
  var lockedRoles = {};
  ROLES.forEach(function (role) { if (locks[LOCK_GROUP[role]]) lockedRoles[role] = true; });
  (existing || []).forEach(function (n) {
    var role = PITCH_ROLE[n.pitch];
    if (role && lockedRoles[role] && n.start_time >= 0 && n.start_time < len)
      out.push({ pitch: n.pitch, start_time: n.start_time, duration: n.duration, velocity: n.velocity });
  });

  // 7. render with swing and humanize
  var sw = clamp(opts.swing, 0, 100) / 100;
  ROLES.forEach(function (role) {
    if (lockedRoles[role]) return;
    var g = grid[role];
    for (var s = 0; s < steps; s++) {
      if (!g[s]) continue;
      var t = s * 0.25;
      if (s % 2 === 1) t += sw * 0.25 / 3;                       // 16th swing, 100% = triplet feel
      if (hum) t += (R() - 0.5) * hum * 0.02;                     // up to ~10 ms either way at 120 BPM
      var vel = g[s];
      if (hum) vel += (R() - 0.5) * hum * 30;
      t = clamp(t, 0, len - 0.001);
      out.push({ pitch: NOTE[role], start_time: Math.round(t * 10000) / 10000, duration: 0.125,
        velocity: Math.round(clamp(vel, 1, 127)) });
    }
  });
  // roles that share a note (perc/perc2) can land on the same spot: keep the louder hit
  var seen = {};
  out = out.filter(function (n) {
    var k = n.pitch + '@' + n.start_time, prev = seen[k];
    if (!prev) { seen[k] = n; return true; }
    if (n.velocity > prev.velocity) prev.velocity = n.velocity;
    return false;
  });
  out.sort(function (a, b) { return a.start_time - b.start_time || a.pitch - b.pitch; });
  return out;
}

if (typeof module !== 'undefined') module.exports = { generate: generate, STYLES: STYLES, NOTE: NOTE };
