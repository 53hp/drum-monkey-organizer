// ---- Max for Live MIDI Generator glue (runs in v8.codebox) ----
inlets = 1;
outlets = 3; // 0: to live.miditool.out, 1: bang to live.miditool.in, 2: seed display

var P = { style: 0, seed: 1, variation: 40, density: 100, perc: 100, swing: 62, fills: 50, humanize: 30,
  locks: { kick: 0, snare: 0, hats: 0, perc: 0 } };
var ctx = null, isReady = false;
var inDict = new Dict(), ctxDict = new Dict(), outDict = new Dict();
var retrigger = new Task(function () { outlet(1, 'bang'); });

function changed() { if (isReady) { retrigger.cancel(); retrigger.schedule(20); } }

function ready(v) { isReady = !!v; }
function style(v) { P.style = v | 0; changed(); }
function seed(v) { P.seed = v | 0; changed(); }
function variation(v) { P.variation = +v; changed(); }
function density(v) { P.density = +v; changed(); }
function perc(v) { P.perc = +v; changed(); }
function swing(v) { P.swing = +v; changed(); }
function fills(v) { P.fills = +v; changed(); }
function humanize(v) { P.humanize = +v; changed(); }
function lock_kick(v) { P.locks.kick = v | 0; changed(); }
function lock_snare(v) { P.locks.snare = v | 0; changed(); }
function lock_hats(v) { P.locks.hats = v | 0; changed(); }
function lock_perc(v) { P.locks.perc = v | 0; changed(); }
function newseed() {
  P.seed = 1 + Math.floor(Math.random() * 99998);
  outlet(2, 'set', P.seed);
  changed();
}

function dictName(args) { return args[0] === 'dictionary' ? args[1] : args[0]; }

function context() {
  ctxDict.name = dictName(arrayfromargs(arguments));
  try { ctx = JSON.parse(ctxDict.stringify()); } catch (e) { ctx = null; }
}

function notes() {
  inDict.name = dictName(arrayfromargs(arguments));
  var existing = [];
  try { existing = JSON.parse(inDict.stringify()).notes || []; } catch (e) {}
  var start = 0, end = 16;
  if (ctx && ctx.clip) {
    start = ctx.clip.time_selection_start || 0;
    end = ctx.clip.time_selection_end || (start + 16);
  }
  var len = Math.max(0.25, end - start);
  var rel = existing.map(function (n) {
    return { pitch: n.pitch, start_time: n.start_time - start, duration: n.duration, velocity: n.velocity };
  });
  var out = generate(LOOPS, P, len, rel).map(function (n) {
    return { pitch: n.pitch, start_time: n.start_time + start, duration: n.duration, velocity: n.velocity,
      mute: 0, probability: 1, velocity_deviation: 0, release_velocity: 64 };
  });
  outDict.parse(JSON.stringify({ notes: out }));
  outlet(0, 'dictionary', outDict.name);
}
