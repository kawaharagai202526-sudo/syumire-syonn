// 筋書き（film.js）が使う共通の道具。時刻 t だけで決まる計算なので、MP4用の書き出しでもブラウザでも同じ絵の並びになる。
// 座標: x=東 y=上 z=南（m）。機体・車両・船の模型は +x が前。
export const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, lerp = (a, b, t) => a + (b - a) * t, smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); }, ease = t => { t = clamp(t); return t * t * t * (t * (6 * t - 15) + 10); };
export const win = (t, a, b, fi = .5, fo = .5) => clamp((t - a) / fi) * clamp((b - t) / fo); // a〜b のあいだ1、両端でなめらかに0
export const rad = d => d * Math.PI / 180;
export const hash = n => { let x = Math.imul((n | 0) ^ 0x9E3779B9, 0x85EBCA6B); x ^= x >>> 13; x = Math.imul(x, 0xC2B2AE35); x ^= x >>> 16; return (x >>> 0) / 4294967296; };
export const rnd = (n, a = 0, b = 1) => a + (b - a) * hash(n);
export const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], len = a => Math.hypot(a[0], a[1], a[2]), norm = a => mul(a, 1 / (len(a) || 1)), mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
export const noise1 = (t, s = 0) => { const i = Math.floor(t), f = t - i, u = f * f * (3 - 2 * f); return lerp(hash(i * 7919 + s), hash((i + 1) * 7919 + s), u) * 2 - 1; };
// 時刻つきの点を、行きすぎのない滑らかな曲線でつなぐ。keys=[[t, ...値]]
export function track(keys, t) {
  const n = keys.length, d = keys[0].length - 1, o = new Array(d); if (t <= keys[0][0]) return keys[0].slice(1); if (t >= keys[n - 1][0]) return keys[n - 1].slice(1);
  let k = 0; while (t > keys[k + 1][0]) k++; const h = keys[k + 1][0] - keys[k][0], u = (t - keys[k][0]) / h, u2 = u * u, u3 = u2 * u;
  const sl = (i, c) => (keys[i + 1][c] - keys[i][c]) / (keys[i + 1][0] - keys[i][0]), m = (i, c) => { if (i === 0) return sl(0, c) * .0 + (n > 2 ? sl(0, c) * .6 : 0); if (i === n - 1) return n > 2 ? sl(n - 2, c) * .6 : 0; const a = sl(i - 1, c), b = sl(i, c); if (a * b <= 0) return 0; const q = 3 * Math.min(Math.abs(a), Math.abs(b)), w = (a * (keys[i + 1][0] - keys[i][0]) + b * (keys[i][0] - keys[i - 1][0])) / (keys[i + 1][0] - keys[i - 1][0]); return Math.sign(w) * Math.min(Math.abs(w), q); };
  for (let c = 1; c <= d; c++) o[c - 1] = (2 * u3 - 3 * u2 + 1) * keys[k][c] + (u3 - 2 * u2 + u) * h * m(k, c) + (-2 * u3 + 3 * u2) * keys[k + 1][c] + (u3 - u2) * h * m(k + 1, c); return o;
}
// 折れ線を滑らかに細かくする（km → m は k 倍）
export function curve(P, n = 10, k = 1) { const Q = [P[0].map((v, i) => 2 * v - P[1][i]), ...P, P[P.length - 1].map((v, i) => 2 * v - P[P.length - 2][i])], o = []; for (let i = 1; i < Q.length - 2; i++) for (let j = 0; j < n; j++) { const t = j / n, [a, b, c, d] = [Q[i - 1], Q[i], Q[i + 1], Q[i + 2]]; o.push(b.map((_, x) => k * .5 * (2 * b[x] + (c[x] - a[x]) * t + (2 * a[x] - 5 * b[x] + 4 * c[x] - d[x]) * t * t + (3 * b[x] - a[x] - 3 * c[x] + d[x]) * t * t * t))); } o.push(P[P.length - 1].map(v => v * k)); return o; }
export function measure(P) { const s = [0]; for (let i = 1; i < P.length; i++) s.push(s[i - 1] + Math.hypot(...P[i].map((v, c) => v - P[i - 1][c]))); return s; }
export function along(P, s, d) { let k = 0; d = clamp(d, 0, s[s.length - 1]); let lo = 0, hi = s.length - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (s[m] <= d) lo = m; else hi = m; } k = lo; const u = (d - s[k]) / Math.max(1e-9, s[k + 1] - s[k]), a = P[k], b = P[k + 1]; return { p: a.map((v, i) => lerp(v, b[i], u)), dir: Math.atan2(-(b[1] - a[1]), b[0] - a[0]) }; }
export const tintOf = (r, g, b) => (63 << 24 | b << 16 | g << 8 | r) >>> 0; // 128 が等倍
export class Scene {
  constructor(t, G) { this.t = t; this.G = G; this.inst = []; this.vol = []; this.light = []; this.stroke = []; this.labels = []; this.poly = null; this.ui = {}; this.env = {}; this.cam = null; }
  look(eye, at, fov = 40, roll = 0) { this.cam = { eye, at, fov, roll }; return this; }
  put(m, p, yaw = 0, o = {}) { this.inst.push({ m, p, yaw, pitch: o.pitch || 0, roll: o.roll || 0, s: o.s || 1, sv: o.sv, tint: o.tint || 0x3f808080, emis: o.emis || 0, burn: o.burn || 0, snow: o.snow ?? 1, seed: o.seed || 0, nosh: o.nosh ? 1 : 0, id: o.id }); return this; }
  ground(m, x, z, yaw, o = {}) { const G = this.G, y = G.y(x, z), e = o.L || 3, c = Math.cos(yaw), s = Math.sin(yaw), a = G.y(x + c * e, z - s * e), b = G.y(x - c * e, z + s * e), l = G.y(x - s * e * .6, z - c * e * .6), r = G.y(x + s * e * .6, z + c * e * .6); return this.put(m, [x, y + (o.up || 0), z], yaw, { ...o, pitch: Math.atan2(a - b, 2 * e) + (o.pitch || 0), roll: Math.atan2(r - l, 1.2 * e) * -1 + (o.roll || 0) }); }
  // 煙: kind=plume/oil/drift/bomb/blast/puff/splash, p=根もと, h=模型の高さ(m)
  smoke(kind, p, h, frame, o = {}) { this.vol.push({ kind, p, sx: h * (o.wide || 1), sy: h, f: frame, yaw: o.yaw || 0, sig: o.sig ?? 14, col: o.col || [.5, .48, .46], emis: o.emis || 0, ph: o.ph ?? .55, det: o.det ?? .5, fade: o.fade ?? 1, seed: o.seed || 0, sky: o.sky ?? .5, tilt: o.tilt || 0, tdir: o.tdir || 0 }); return this; }
  // 燃え続ける煙。150コマを、つなぎ目を重ねながら繰り返す
  fire(x, z, h, o = {}) { const t = this.t, age = t - (o.t0 ?? -1e4); if (age <= 0) return this; const kind = o.kind || 'plume', y = (o.y ?? this.G.y(x, z)) + (o.up || 0), n = 150, X = 24, L = n - X, rate = o.rate ?? 2.2, seed = o.seed ?? (x * 3 + z) | 0, ph = hash(seed) * L, grow = o.t0 === undefined ? 1 : ease(clamp(age / (o.rise ?? 14))), f = ph + (t + 1e4) * rate, a = f % L, H = h * (.25 + .75 * grow), q = { ...o, yaw: o.fix ? (o.yaw || 0) : (o.yaw || 0) + hash(seed + 1) * 6.28, seed: hash(seed + 2) * 50, fade: (o.fade ?? 1) * Math.min(1, age / 2) }; this.smoke(kind, [x, y, z], H, a + (a < X ? L : 0) * 0 + 0, { ...q, fade: q.fade * (a < X ? a / X : 1) }); if (a < X) this.smoke(kind, [x, y, z], H, a + L, { ...q, fade: q.fade * (1 - a / X) });
    if (o.glow) this.light.push({ p: [x, y + h * .025, z], r: h * .02, col: mul([1, .42, .12], o.glow * (.8 + .25 * noise1(t * 9, seed) + .15 * noise1(t * 23, seed + 5)) * grow) }); return this; }
  // 爆発。大きさ h(m)
  burst(ev, o = {}) { const a = this.t - ev.t; if (a < 0) return this; const kind = ev.kind || 'bomb', N = { bomb: 95, blast: 149, puff: 55, splash: 71 }[kind], rate = (ev.rate ?? { bomb: 17, blast: 13, puff: 16, splash: 13 }[kind]) * (ev.sp ?? 1), f = a * rate; if (f >= N) return this; const y = ev.y ?? this.G.y(ev.x, ev.z), fl = kind === 'splash' ? 0 : Math.exp(-a * 9); this.smoke(kind, [ev.x, y - (ev.h * .01), ev.z], ev.h, f, { yaw: hash(ev.t * 97 + ev.x | 0) * 6.28, sig: o.sig ?? (kind === 'splash' ? 16 : 22), col: o.col || (kind === 'splash' ? [.93, .95, .97] : [.36, .31, .26]), emis: kind === 'splash' ? 0 : (o.emis ?? 7), ph: .4, det: .8, fade: 1 - smooth(N * .55, N - 1, f), seed: hash(ev.x | 0) * 40, sky: kind === 'splash' ? .3 : .55, tilt: (o.tilt || 0) * a * .05, tdir: o.tdir || 0 }); if (fl > .02 && !o.dark) this.light.push({ p: [ev.x, y + ev.h * .16, ev.z], r: ev.h * .1, col: mul([1, .62, .28], (o.flash ?? 9) * ev.h * ev.h * .04 * fl) }); return this; }
  arrow(P, col, w, rev, o = {}) { if (rev <= 0) return this; this.stroke.push({ P, s: P.s || (P.s = measure(P)), col, w, rev, rev0: o.rev0 || 0, head: o.head ?? 2.7, headw: o.headw ?? 2.3, style: o.style ?? 2, glow: o.glow ?? .10, taper: o.taper ?? .5, a: o.a ?? .92 }); return this; }
  line(P, col, w, o = {}) { return this.arrow(P, col, w, o.rev ?? 1, { head: 0, headw: 1, style: 0, taper: 0, glow: .25, ...o }); }
  label(p, text, o = {}) { if ((o.a ?? 1) > .01) this.labels.push({ p, text, a: 1, kind: 'place', ...o }); return this; }
}
// カメラの向き・右・上
export function basis(c, asp = 16 / 9) { const f = norm(sub(c.at, c.eye)); let r = norm(cross(f, [0, 1, 0])), u = cross(r, f); if (c.roll) { const a = Math.cos(c.roll), b = Math.sin(c.roll), q = add(mul(r, a), mul(u, b)); u = add(mul(u, a), mul(r, -b)); r = q; } return { f, r, u, tan: Math.tan(rad(c.fov) / 2) }; } // fov は縦の画角（度）
export function project(c, p, W, H) { const b = c._b || (c._b = basis(c)), d = sub(p, c.eye), z = dot(d, b.f); if (z <= 0) return null; return [W / 2 + dot(d, b.r) / z / b.tan * H / 2, H / 2 - dot(d, b.u) / z / b.tan * H / 2, z]; }
export const sunDir = (az, el) => { const a = rad(az), e = rad(el); return [Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e)]; }; // 方位: 北0 東90
// 地面の高さ（外側の粗い格子と内側の細かい格子）
export class Ground { constructor(levels) { this.L = levels; } // {x0,z0,dx,nx,nz,h}
  h(x, z) { for (const g of this.L) { const u = (x - g.x0) / g.dx, v = (z - g.z0) / g.dx; if (u >= 0 && v >= 0 && u < g.nx - 1 && v < g.nz - 1) { const i = u | 0, j = v | 0, a = u - i, b = v - j, k = j * g.nx + i, h = g.h; return ((h[k] * (1 - a) + h[k + 1] * a) * (1 - b) + (h[k + g.nx] * (1 - a) + h[k + g.nx + 1] * a) * b) * (g.k || 1); } } return 0; }
  y(x, z) { return this.h(x, z) - (x * x + z * z) / 12742000; } }
