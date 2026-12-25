// 名札ごとに、出したい時間のうち実際に見えている割合を調べる: node engine/labvis.mjs <作品>
import { drawOverlay } from './overlay.js'; import { project } from './core.js'; import { loadFilm, canvasLib } from './load.mjs';
const { createCanvas } = canvasLib(), [name] = process.argv.slice(2), W = 2560, H = 1440, real = createCanvas(16, 16).getContext('2d'), { film, G } = await loadFilm(name), R = new Map();
for (let t = 0; t < film.T; t += .125) { const S = film.scene(t, G), A = new Map(); let stack = [], ga = 1;
  const c = new Proxy(real, { get(o, k) { if (k === 'save') return () => { stack.push(ga); o.save(); }; if (k === 'restore') return () => { ga = stack.pop() ?? 1; o.restore(); }; if (k === 'fillText') return (s, x, y) => { A.set(s, Math.max(A.get(s) || 0, ga)); }; if (['fill', 'stroke', 'fillRect', 'strokeRect', 'clearRect', 'clip'].includes(k)) return () => {}; const v = o[k]; return typeof v === 'function' ? v.bind(o) : v; }, set(o, k, v) { if (k === 'globalAlpha') ga = v; o[k] = v; return true; } });
  drawOverlay(c, W, H, S, q => project(S.cam, q, W, H)); for (const l of S.labels) if (l.a > .5) { const k = S.shot + ' ' + l.text, r = R.get(k) || { want: 0, seen: 0, a: t, first: null, last: null }; r.want += .125; if ((A.get(l.text) || 0) > .5) { r.seen += .125; r.first ??= t; r.last = t; } R.set(k, r); } }
for (const [k, r] of R) if (r.seen < r.want * .75 || r.seen < 1.2) console.log(k.padEnd(28, '　'), `出したい ${r.want.toFixed(1)}秒 見える ${r.seen.toFixed(1)}秒`, `${r.a.toFixed(1)}〜`, r.first === null ? '（一度も見えない）' : `見えるのは ${r.first.toFixed(1)}〜${r.last.toFixed(1)}`);
console.log('名札の数', R.size);
