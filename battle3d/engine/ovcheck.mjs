// 画面の文字の自動検査。使い方: node engine/ovcheck.mjs <作品> [刻み秒=.25] [幅x高さ=2560x1440]
// 描く命令だけを記録し、文字と文字、文字と目印（点）の重なり、近すぎる文字、画面からのはみ出しを探して時刻の範囲で出す
// 刻み秒に 0（1コマずつ）を渡すと、文字が1コマでぱっと出る・消えるところも探す（場面の切り替わりは除く）
import { drawOverlay } from './overlay.js'; import { project } from './core.js'; import { loadFilm, canvasLib } from './load.mjs';
const { createCanvas } = canvasLib(), [name, st0 = '.25', size = '2560x1440'] = process.argv.slice(2), one = +st0 === 0, st = one ? 1 / 24 : +st0, [W, H] = size.split('x').map(Number), u = Math.min(W / 1920, H / 1080);
const { film, G } = await loadFilm(name), real = createCanvas(16, 16).getContext('2d'), hits = new Map(), add = (k, t) => { const h = hits.get(k); if (h && t - h.at(-1)[1] <= +st * 1.5) h.at(-1)[1] = t; else if (h) h.push([t, t]); else hits.set(k, [[t, t]]); };
let shade = 0, jump = [0, 0], prev = null, shot = null;
for (let t = 0; t < film.T; t += +st) { const S = film.scene(t, G), T = [], P = [], A = new Map(); let stack = [], ga = 1;
  const c = new Proxy(real, { get(o, k) { if (k === 'save') return () => { stack.push(ga); o.save(); }; if (k === 'restore') return () => { ga = stack.pop() ?? 1; o.restore(); };
    if (k === 'fillText') return (s, x, y) => { if (s) A.set(s, Math.max(A.get(s) || 0, ga)); if (!s || ga < .25) return; const m = o.measureText(s), w = m.width, a = o.textAlign, x0 = a === 'center' ? x - w / 2 : a === 'right' ? x - w : x, b = [x0, y - m.actualBoundingBoxAscent, x0 + w, y + m.actualBoundingBoxDescent]; if (!T.some(q => q.s === s && Math.abs(q.b[0] - b[0]) < 1 && Math.abs(q.b[1] - b[1]) < 1)) T.push({ s, b }); };
    if (k === 'arc') return (x, y, r) => { if (r < 8 * u && ga >= .25) P.push([x, y, r]); };
    if (['fill', 'stroke', 'fillRect', 'strokeRect', 'clearRect', 'clip'].includes(k)) return () => {}; const v = o[k]; return typeof v === 'function' ? v.bind(o) : v; }, set(o, k, v) { if (k === 'globalAlpha') ga = v; o[k] = v; return true; } });
  drawOverlay(c, W, H, S, q => project(S.cam, q, W, H)); const g = 2 * u;
  for (let i = 0; i < T.length; i++) { const a = T[i].b; if (a[0] < 6 * u || a[2] > W - 6 * u || a[1] < 4 * u || a[3] > H - 4 * u) add(`はみ出し「${T[i].s}」`, t);
    for (let j = i + 1; j < T.length; j++) { const b = T[j].b; if (Math.min(a[2], b[2]) - Math.max(a[0], b[0]) > -g && Math.min(a[3], b[3]) - Math.max(a[1], b[1]) > -g) add(`文字どうし「${T[i].s}」「${T[j].s}」`, t); }
    for (let j = i + 1; j < T.length; j++) { const b = T[j].b, gx = Math.max(a[0], b[0]) - Math.min(a[2], b[2]), oy = Math.min(a[3], b[3]) - Math.max(a[1], b[1]); if (gx > g && gx < 40 * u && oy > 8 * u) add(`横に近すぎる「${T[i].s}」「${T[j].s}」`, t); }
    for (const [x, y, r] of P) if (x + r > a[0] - 4 * u && x - r < a[2] + 4 * u && y + r > a[1] - 3 * u && y - r < a[3] + 3 * u) add(`文字と目印「${T[i].s}」`, t); }
  if (one) { const N = new Set(S.labels.map(l => l.text)); if (prev && S.shot === shot) for (const s of new Set([...A.keys(), ...prev.keys()])) { const d = (A.get(s) || 0) - (prev.get(s) || 0); if (Math.abs(d) > (N.has(s) ? .18 : .34)) add(`${d > 0 ? 'ぱっと出る' : 'ぱっと消える'}「${s}」`, t); } prev = A; shot = S.shot; }
  if (t && Math.abs(S.ui.shade - shade) > jump[0]) jump = [Math.abs(S.ui.shade - shade), t]; shade = S.ui.shade; }
for (const [k, v] of hits) console.log(k, v.map(([a, b]) => a === b ? a.toFixed(2) : a.toFixed(2) + '〜' + b.toFixed(2)).join(', ')); console.log('検査おわり', name, size, hits.size + '件', '下のぼかしの最大変化', jump.map(v => +v.toFixed(2)));
