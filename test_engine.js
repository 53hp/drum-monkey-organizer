const {generate, STYLES} = require('./engine.js');
const loops = require('./loops.json');
const base = {variation: 40, density: 100, perc: 100, swing: 60, fills: 50, humanize: 30, locks: {}};
let problems = 0;
function check(notes, len, label) {
  for (const n of notes) {
    if (!(n.start_time >= 0 && n.start_time < len) || !(n.velocity >= 1 && n.velocity <= 127) || !Number.isInteger(n.pitch)) { problems++; console.log('BAD', label, n); break; }
  }
  const keys = new Set(notes.map(n => n.pitch + '@' + n.start_time)); if (keys.size !== notes.length) { problems++; console.log('DUP', label); }
}
// every style x many seeds x lengths x extreme knobs
const t0 = Date.now(); let count = 0;
STYLES.forEach((st, si) => {
  for (let seed = 0; seed < 20; seed++) for (const len of [4, 8, 16, 32, 6])
    for (const o of [{}, {variation: 0}, {variation: 100}, {density: 0}, {density: 200, perc: 200}, {perc: 0}, {fills: 0}, {fills: 100}, {swing: 100, humanize: 100}]) {
      const n = generate(loops, {...base, ...o, style: si, seed}, len, []); check(n, len, st.name + JSON.stringify(o)); count++;
    }
});
console.log(count, 'patterns in', Date.now() - t0, 'ms; problems:', problems);
// determinism
const a = JSON.stringify(generate(loops, {...base, style: 0, seed: 5}, 32, []));
const b = JSON.stringify(generate(loops, {...base, style: 0, seed: 5}, 32, []));
console.log('same seed same pattern:', a === b);
// variation 0 should reproduce an actual loop's kick lane
const v0 = generate(loops, {...base, style: 1, seed: 3, variation: 0, swing: 0, humanize: 0}, 32, []);
console.log('var0 notes', v0.length);
// locks
const existing = [{pitch: 36, start_time: 0.5, duration: .1, velocity: 99}, {pitch: 42, start_time: 0.25, duration: .1, velocity: 99}];
const L = generate(loops, {...base, style: 0, seed: 1, locks: {kick: 1}}, 16, existing);
console.log('locked kicks only existing:', JSON.stringify(L.filter(n => n.pitch === 36)));
// one sample per style for listening
const samples = STYLES.map((st, si) => ({name: st.name, notes: generate(loops, {...base, swing: st.swing, style: si, seed: 1}, 32, [])}));
require('fs').writeFileSync(process.argv[2], JSON.stringify(samples));
// quick stat: Organic Dance groove summary
const od = generate(loops, {...base, style: 0, seed: 2}, 32, []);
const by = {}; od.forEach(n => by[n.pitch] = (by[n.pitch] || 0) + 1); console.log('Organic Dance 8 bars hits per note:', by);
