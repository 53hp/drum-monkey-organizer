// Run the device's embedded script with fake Max objects, the way Live would drive it.
const fs = require('fs');
const raw = fs.readFileSync(process.argv[2]);
const n = raw.readUInt32LE(28); const pat = JSON.parse(raw.slice(32, 32 + n).toString('utf8').replace(/\0$/, ''));
const code = pat.patcher.boxes.map(b => b.box).find(b => b.maxclass === 'v8.codebox').code;
const store = {}; let outs = [];
class Dict { constructor(){ this.name = 'u' + Math.random().toString(36).slice(2); }
  parse(s){ store[this.name] = s; } stringify(){ return store[this.name]; } }
class Task { constructor(f){ this.f = f; } schedule(){ this.f(); } cancel(){} }
const sandbox = `var inlets, outlets; ${code}
return {ready, style, seed, variation, density, perc, swing, fills, humanize, lock_kick, newseed, context, notes};`;
const api = new Function('Dict', 'Task', 'outlet', 'arrayfromargs', sandbox)(Dict, Task,
  (...a) => outs.push(a), a => Array.from(a));
store.ctx = JSON.stringify({clip: {time_selection_start: 4, time_selection_end: 36}, grid: {interval: 0.25}});
store.in = JSON.stringify({notes: [{pitch: 36, start_time: 4.5, duration: .1, velocity: 99}]});
function run() { outs = []; api.context('dictionary', 'ctx'); api.notes('dictionary', 'in');
  const o = outs.find(x => x[1] === 'dictionary'); return JSON.parse(store[o[2]]).notes; }
api.ready(1);
let a = run(); console.log('notes:', a.length, 'first', a[0].start_time, 'last', a[a.length-1].start_time, 'keys', Object.keys(a[0]).join(','));
outs = []; api.swing(80); console.log('knob change asks Live to regenerate:', JSON.stringify(outs));
outs = []; api.newseed(); console.log('new seed:', JSON.stringify(outs.filter(x => x[1] === 'set')));
api.lock_kick(1); const L = run().filter(x => x.pitch === 36); console.log('locked kicks:', JSON.stringify(L));
console.log('controls:', pat.patcher.boxes.map(b => b.box).filter(b => b.presentation).map(b => b.varname || b.text).join(' | '));
