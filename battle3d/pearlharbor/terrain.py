"""真珠湾の地形: 実測の標高（USGS 3DEP ほか）と衛星画像をもとに、現代の市街・埋め立てを取り除いて1941年のオアフ島に近づける。"""
import sys, os, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../tools')
from geo import *; from bake import *
LAT, LON = 21.3640, -157.9600; E = ENU(LAT, LON); OUT = '/home/user/work/world_ph'; TMP = '/home/user/work/data/ph'; os.makedirs(TMP, exist_ok=True)
# x0, z0, x1, z1, 標高の間隔, 色の間隔（m）。0=群島 1=オアフ周辺 2=オアフ島 3=真珠湾 4=ホイラー飛行場
PT = {0: (-480000, -480000, 480000, 480000, 600, 600), 1: (-76800, -62400, 62400, 62400, 100, 50), 2: (-35200, -41600, 34400, 13600, 20, 10), 3: (-5120, -3520, 5440, 6080, 5, 2.5), 4: (-9600, -14560, -6400, -11360, 5, 2.5)}
HOLE = {0: [1], 1: [2], 2: [3, 4], 3: [], 4: []}
DEEP = np.array([.0045, .0165, .0430], np.float32); REEF = np.array([.050, .185, .200], np.float32); HARB = np.array([.024, .060, .062], np.float32); MUD = np.array([.060, .078, .052], np.float32)
def coords(p, d, dt=np.float64): x0, z0, x1, z1, *_ = PT[p]; return np.meshgrid(np.arange(x0, x1 + d/2, d, dtype=dt), np.arange(z0, z1 + d/2, d, dtype=dt))
def lum(c): return c @ np.array([.2126, .7152, .0722], np.float32)
def chunks(f, X, Z, n=400): return np.concatenate([f(X[i:i+n], Z[i:i+n]) for i in range(0, X.shape[0], n)])
def drop(X, Z): return np.sqrt(np.maximum(6371000.**2 - X*X - Z*Z, 0)) - 6371000.
def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def geo_s(m): return lambda X, Z: m.sample(*E.inv(X, Z)[::-1])
class Dem: # 3DEP（1/3秒）。海と湾は 0 か欠測
    def __init__(s): s.a = np.load(f'{TMP}/dem.npy'); s.w = (~np.isfinite(s.a) | (s.a == 0)); s.h = np.where(s.w, 0, s.a)
    def __call__(s, X, Z, q='h'):
        la, lo = E.inv(X, Z); return bilinear(s.h if q == 'h' else s.w.astype(np.float32), (lo + 158.32) * 10800 - .5, (21.75 - la) * 10800 - .5)
def up(a, p, d, X, Z): return bilinear(a, (X - PT[p][0]) / d, (Z - PT[p][1]) / d)
def write(P, i, h, y, alb, water, foam=None):
    x0, z0, x1, z1, d, da = PT[i]; H = sum([[PT[j][k] for k in range(4)] for j in HOLE[i]], []) or [0, 0, 0, 0]
    P.put(f'patch{i}.h', y.astype(np.float32)); P.put(f'patch{i}.meta', np.array([x0, z0, d, x0, z0, da, *H], np.float32)); P.put(f'patch{i}.alb', enc_alb(alb, alb[..., 0] * 0 if foam is None else foam)); P.put(f'patch{i}.nao', nao(y, d, water.astype(np.float32), (1, 2, 3, 5, 8, 13, 21) if i else (1, 2, 3))); np.save(f'{TMP}/h{i}.npy', h.astype(np.float32)); np.save(f'{TMP}/w{i}.npy', water.astype(np.float32))
def edge(i, o, h, d, X, Z, n=30):
    ho = np.load(f'{TMP}/h{o}.npy'); v = up(ho, o, PT[o][4], X, Z); H, W = h.shape; jj, ii = np.mgrid[0:H, 0:W]; t = smooth(0, n, np.minimum(np.minimum(ii, W-1-ii), np.minimum(jj, H-1-jj))); return v * (1 - t) + h * t
def lin(px, g=1.25): return ((np.asarray(px, np.float32) / 255.) ** 2.2 * g).astype(np.float32)
def sea_from(px, w, d): # 浅いさんご礁の明るさを衛星画像から拾い、雲や白波は除く
    c = lin(px, 1.); g = nd.median_filter(c[..., 1], 5); r = nd.median_filter(c[..., 0], 5); k = np.clip((g - .030) / .16, 0, 1) * np.clip(1.25 - np.maximum(r / (g + 1e-3) - .45, 0) * 2.6, 0, 1); k = blur(k * w, 2) / (blur(w.astype(np.float32), 2) + 1e-3); return np.clip(k, 0, 1) ** .8
def sea_col(k): k = k[..., None]; return DEEP * (1 - k) + REEF * k
_T = {}
def wn(X, Z, cell, seed, oct=5):
    """場所の座標で決まるむら。分けて計算しても継ぎ目が出ない"""
    k = (seed, oct)
    if k not in _T: _T[k] = np.pad(fbm((1024, 1024), 64, seed, oct, .5, True), ((0, 1), (0, 1)), 'wrap')
    T = _T[k]; u = np.asarray(X, np.float64) * (64. / cell) % 1024.; v = np.asarray(Z, np.float64) * (64. / cell) % 1024.; i = u.astype(np.int32); j = v.astype(np.int32); i[i > 1023] = 1023; j[j > 1023] = 1023; a = (u - i).astype(np.float32); b = (v - j).astype(np.float32); return (T[j, i] * (1-a) + T[j, i+1] * a) * (1-b) + (T[j+1, i] * (1-a) + T[j+1, i+1] * a) * b
def fields(X, Z, seed, cell=(520, 300), slope=None):
    """さとうきび・パイナップル畑: 不ぞろいな四角の区画、赤土の農道、畝"""
    r = np.random.default_rng(seed); wx = 160 * np.sin(Z / 2100 + 1.3) + 90 * np.sin(Z / 870); wz = 170 * np.sin(X / 2300 + .4) + 80 * np.sin(X / 910 + 2); a = .42 + .22 * np.sin(X / 6100) + .20 * np.sin(Z / 5300 + 1); a = np.round(a * 3) / 3; ca, sa = np.cos(a), np.sin(a); u = ((X + wx) * ca + (Z + wz) * sa) / cell[0]; v = (-(X + wx) * sa + (Z + wz) * ca) / cell[1]
    iu = np.floor(u).astype(np.int64); u2 = u - iu; hsh = lambda i, j, k: ((np.sin(i * 127.1 + j * 311.7 + k * 74.7 + seed) * 43758.5453) % 1.).astype(np.float32); v = v + hsh(iu, iu * 0, 5) * 1.; iv = np.floor(v).astype(np.int64); v2 = v - iv; sp = hsh(iu, iv, 9); half = sp > .55; iu2 = iu * 2 + (half & (u2 > .5)); eu = np.where(half, np.minimum(np.abs(u2 - .5), np.minimum(u2, 1 - u2)), np.minimum(u2, 1 - u2)) * cell[0]; ev = np.minimum(v2, 1 - v2) * cell[1]; e = np.minimum(eu, ev); t = hsh(iu2, iv, 1); s = hsh(iu2, iv, 2)
    pal = np.array([[.098, .132, .046], [.122, .146, .056], [.084, .118, .042], [.142, .148, .070], [.110, .126, .062], [.092, .124, .048], [.132, .140, .064], [.168, .098, .060]], np.float32); c = pal[np.minimum((t * 7.9).astype(int), 7)] * (.88 + .24 * s)[..., None]; return c, e, np.cos(a), np.sin(a), t
def olddry(X, Z, seed): # 乾いた低地の草とやぶ（キアヴェ）
    a = wn(X, Z, 700, seed, 6)[..., None]; b = wn(X, Z, 90, seed + 1, 5)[..., None]; return ((np.array([.150, .138, .072], np.float32) * (1 - a) + np.array([.080, .098, .044], np.float32) * a) * (.72 + .56 * b)).astype(np.float32)
def modern(px): # 現代の市街・道路・ゴルフ場らしい所
    c = lin(px, 1.); mx = c.max(-1); mn = c.min(-1); sat = (mx - mn) / (mx + 1e-3); L = lum(c); g = ((L > .070) & (sat < .46)) | (L > .20); golf = (c[..., 1] > c[..., 0] * 1.35) & (c[..., 1] > .085); return (g | golf).astype(np.float32), ((L > .15) & (sat < .40)).astype(np.float32)
def land(px, X, Z, h, w, d, seed=11):
    """衛星画像の自然の色を生かし、低い平らな土地の現代の市街だけを、畑・やぶ・古い町に描き直す"""
    c = lin(px, 1.32); L = lum(c)[..., None]; c = c * .72 + L * np.array([1.02, 1.08, .58], np.float32) * .28; gz, gx = np.gradient(blur(h, 60 / d), d); sl = np.hypot(gx, gz); ma, mh = modern(px); flat = np.clip((.17 - sl) * 14, 0, 1); lowf = flat * np.clip((330 - h) / 60, 0, 1); m = blur(nd.binary_closing(ma > .5, iterations=2).astype(np.float32), 45 / d); m = np.clip((m - .16) * 5, 0, 1) * lowf; mh = np.clip((blur(mh, 30 / d) - .22) * 5, 0, 1); m = np.maximum(m, mh * (1 - lowf)); del ma, mh; f, e, ca, sa, t = fields(X, Z, seed); n = wn(X, Z, 38, seed + 3, 4); f = f * (.84 + .32 * n[..., None]); road = np.clip(1 - (e - 3) / 5, 0, 1)[..., None] * .8; f = f * (1 - road) + np.array([.190, .118, .076], np.float32) * road
    if d < 6: # 畝
        q = (X * -sa + Z * ca) / 7.5; f = f * (1 + .10 * np.sin(q * 2 * np.pi))[..., None]
    dry = olddry(X, Z, seed + 7); shore = nd.distance_transform_edt(w < .5) * d; wet = np.clip(1 - shore / 260, 0, 1); wq = wn(X, Z, 420, seed + 9, 5); plain = smooth(-1500, -500, X) * smooth(7600, 6300, X) * smooth(900, 1700, Z + np.minimum(X, 2600) * .32); wq = wq - .55 * plain; kf = np.clip((wq - .30) * 9 - wet * 3, 0, 1) * np.clip((330 - h) / 60, 0, 1); lowl = f * kf[..., None] + dry * (1 - kf[..., None])
    hill = olddry(X, Z, seed + 17) * np.array([.72, .92, .70], np.float32); new = lowl * flat[..., None] + hill * (1 - flat[..., None])
    # ホノルルの町は当時もあった: 緑の多い低い家並み
    town = smooth(5600, 7400, X) * np.clip((X * .34 + 8600 - np.abs(Z - 6400 - (X - 8000) * .28) * 2.0) / 1500, 0, 1) * np.clip((150 - h) / 60, 0, 1) * np.clip((20500 - X) / 900, 0, 1); a = .32; bx = ((X * np.cos(a) + Z * np.sin(a)) / 95) % 1; bz = ((-X * np.sin(a) + Z * np.cos(a)) / 62) % 1; st = np.clip(1 - np.minimum(np.minimum(bx, 1 - bx) * 95, np.minimum(bz, 1 - bz) * 62) / 7, 0, 1); g1 = wn(X, Z, 26, seed + 21, 3); tc = np.where((g1 > .66)[..., None], np.array([.185, .168, .145], np.float32), np.array([.066, .088, .040], np.float32)) * (.8 + .4 * n[..., None]); tc = tc * (1 - .55 * st[..., None]) + np.array([.155, .146, .128], np.float32) * .55 * st[..., None]; new = new * (1 - town[..., None]) + tc.astype(np.float32) * town[..., None]; m = np.maximum(m, town); return c * (1 - m[..., None]) + new * m[..., None], town
def fix41(X, Z, w, h): # 1941年になかった埋め立て（空港の沖の滑走路、ケエヒの埋め立て、湾口東の土手など）を海へ戻す
    P = np.array([(60, 5150), (600, 5180), (1400, 5280), (2400, 5420), (3050, 5500), (3600, 5250), (4300, 4800), (5200, 4450), (6200, 4250), (7200, 4300), (8200, 4700), (9200, 5000)], float); zs = np.interp(X, P[:, 0], P[:, 1]) + (wn(X, Z, 520, 31, 5) - .5) * 190; q = (Z > zs) & (X > 60) & (X < 9200) & (Z < 9000) & (h < 6); return np.where(q, 1., w), q
def p0(P):
    d, da = PT[0][4:]; X, Z = coords(0, d); D = Mosaic('dem', 8, -163.5, -152.6, 16.4, 26.2); h = chunks(geo_s(D), X, Z); px = chunks(geo_s(Mosaic('bm', 7, -163.5, -152.6, 16.4, 26.2)), X, Z); w = (h < 3.); w = nd.binary_opening(w, iterations=1); c = lin(px, 1.5); L = lum(c)[..., None]; c = np.where(w[..., None], DEEP, c * .7 + L * np.array([1.0, 1.05, .6], np.float32) * .3); h = np.where(w, 0, np.maximum(h, 4)); write(P, 0, h, h + drop(X, Z), c.astype(np.float32), w.astype(np.float32))
def p1(P):
    d, da = PT[1][4:]; X, Z = coords(1, d); h = chunks(geo_s(Mosaic('dem', 11, -158.75, -157.3, 20.75, 21.98)), X, Z); D = Dem(); wd = chunks(lambda a, b: D(a, b, 'w'), X, Z); la, lo = E.inv(X, Z); ins = (lo > -158.31) & (lo < -157.61) & (la > 21.23) & (la < 21.74); w = np.where(ins, wd > .5, h < 2.); XA, ZA = coords(1, da); px = chunks(geo_s(Mosaic('s2', 12, -158.75, -157.3, 20.75, 21.98)), XA, ZA); wa = bilinear(w.astype(np.float32), (XA - PT[1][0]) / d, (ZA - PT[1][1]) / d) > .5; ha = bilinear(np.where(w, 0, np.maximum(h, 1.5)), (XA - PT[1][0]) / d, (ZA - PT[1][1]) / d); c, _ = land(px, XA, ZA, ha, wa, da); k = sea_from(px, wa, da) * np.clip(1 - (nd.distance_transform_edt(wa) * da - 1500) / 2500, 0, 1); c = np.where(wa[..., None], sea_col(k), c); h = np.where(w, 0, np.maximum(h, 2.)); h = edge(1, 0, h, d, X, Z, 12); write(P, 1, h, h + drop(X, Z), c.astype(np.float32), blur(w.astype(np.float32), .5))
def part(i, r0, r1, D, mos): # 格子の行 r0..r1 ぶんの標高・水面・色・白波
    x0, z0, x1, z1, d, da = PT[i]; q = round(d / da); xs = np.arange(x0, x1 + d/2, d); X, Z = np.meshgrid(xs, z0 + np.arange(r0, r1) * d); f = lambda k: chunks(lambda a, b: D(a, b, k), X, Z); h = f('h').astype(np.float32); w = f('w').astype(np.float32); w, fx = fix41(X, Z, w, h); w = w.astype(np.float32); h = np.where(fx, 0, h).astype(np.float32)
    XA, ZA = np.meshgrid(np.arange(x0, x1 + da/2, da), z0 + np.arange(r0 * q, (r1 - 1) * q + 1) * da); g = lambda a: bilinear(a.astype(np.float32), (XA - x0) / d, (ZA - z0) / d - r0); px = chunks(geo_s(mos), XA, ZA); wa = blur(g(w), .8 if i > 2 else .5); ha = g(h); wb = wa > .5; c, town = land(px, XA, ZA, ha, wa, da); k = sea_from(px, wb, da); del px, town
    inh = (ZA < 3900) & (ZA > -4200) & (XA > -7600) & (XA < 3400); shore = (nd.distance_transform_edt(wb) * da).astype(np.float32); n = wn(XA, ZA, 300, 5); chan = np.clip((shore - 30) / 190, 0, 1); hc = MUD * (1 - chan[..., None]) + HARB * chan[..., None]; hc = hc * (.88 + .24 * n[..., None]); off = np.clip(1 - (shore - 1700) / 1800, 0, 1); near = np.clip(1 - shore / 900, 0, 1) * .55; k = np.where(g(fx) > .5, np.maximum(k * off, (.50 + .42 * n) * np.clip(1 - (shore - 700 - 500 * n) / 900, 0, 1)), np.maximum(k * off, near * (.4 + .8 * n)))
    gate = np.exp(-(((XA + 640 + (ZA - 5200) * -.10) / 170) ** 2)) * smooth(3400, 4300, ZA); k = k * (1 - .92 * gate); sc = sea_col(np.clip(k, 0, 1).astype(np.float32)); t = smooth(3500, 4500, ZA)[..., None].astype(np.float32); wc = np.where(inh[..., None], hc * (1 - t) + sc * t, sc).astype(np.float32); del hc, sc
    surf = np.exp(-((shore - 620 - 260 * n) / 38) ** 2) * (n > .42) * smooth(4700, 5600, np.where(ZA > 0, ZA, -ZA * .2)) + .85 * np.exp(-(shore / 9.) ** 2) * (~inh); wide = np.exp(-(((XA + 640 + (ZA - 5200) * -.10) / 520) ** 4)) * smooth(3400, 4300, ZA); surf = np.where(wb & ~inh, np.clip(surf, 0, 1) * (1 - wide) * (.4 + .6 * wn(XA, ZA, 60, 8, 3)), 0).astype(np.float32) # 浅瀬の沖の白波
    sand = np.clip(1 - nd.distance_transform_edt(~wb) * da / 26, 0, 1) * (~inh) * np.clip((8 - ha) / 4, 0, 1); c = c * (1 - sand[..., None]) + np.array([.46, .40, .30], np.float32) * sand[..., None]; c = np.where(wb[..., None], wc, c).astype(np.float32); return h, w, c, surf
def fine(P, i, step=460, m=140):
    x0, z0, x1, z1, d, da = PT[i]; q = round(d / da); nx, nz = round((x1 - x0) / d) + 1, round((z1 - z0) / d) + 1; D = Dem(); la, lo = E.inv(np.array([[x0, x1], [x0, x1]]), np.array([[z0, z0], [z1, z1]])); mos = Mosaic('s2', 14, lo.min() - .01, lo.max() + .01, la.min() - .01, la.max() + .01); H = np.zeros((nz, nx), np.float32); W = H.copy(); C = np.lib.format.open_memmap(f'{TMP}/base{i}.npy', 'w+', np.float16, ((nz - 1) * q + 1, (nx - 1) * q + 1, 3)); F = np.lib.format.open_memmap(f'{TMP}/foam{i}.npy', 'w+', np.float16, C.shape[:2])
    for a in range(0, nz, step):
        b = min(nz, a + step); r0, r1 = max(0, a - m), min(nz, b + m); h, w, c, s = part(i, r0, r1, D, mos); H[a:b] = h[a-r0:b-r0]; W[a:b] = w[a-r0:b-r0]; A, B = a * q, min(b * q, C.shape[0]); C[A:B] = c[A - r0*q:B - r0*q]; F[A:B] = s[A - r0*q:B - r0*q]; print('  ', i, a, b, flush=True); del h, w, c, s
    del mos; import base; X, Z = coords(i, d, np.float32); h = np.where(W > .5, 0., np.maximum(H, .9)); h = nd.gaussian_filter(h, .5); h = np.where(W > .5, 0., np.maximum(h, .6)); W0 = W; h, W = base.shape(i, h, W, X, Z); base.paint(i, C, F, W, (W < .5) & (W0 > .5)); h = edge(i, 1 if i == 2 else 2, h, d, X, Z, 24).astype(np.float32); finish(P, i, h, W, C, F)
def finish(P, i, h, w, C, F):
    """色を少しずつ詰めて書き出す（メモリを使いすぎないように）"""
    x0, z0, x1, z1, d, da = PT[i]; X, Z = coords(i, d, np.float32); y = (h + np.sqrt(6371000.**2 - X.astype(np.float64)**2 - Z.astype(np.float64)**2) - 6371000.).astype(np.float32); del X, Z; H = sum([[PT[j][k] for k in range(4)] for j in HOLE[i]], []) or [0, 0, 0, 0]; P.put(f'patch{i}.h', y); P.put(f'patch{i}.meta', np.array([x0, z0, d, x0, z0, da, *H], np.float32)); P.put(f'patch{i}.alb', np.concatenate([enc_alb(np.asarray(C[k:k+400], np.float32), np.asarray(F[k:k+400], np.float32)) for k in range(0, C.shape[0], 400)])); P.put(f'patch{i}.nao', nao(y, d, w.astype(np.float32))); np.save(f'{TMP}/h{i}.npy', h); np.save(f'{TMP}/w{i}.npy', w)
if __name__ == '__main__':
    P = PackW(OUT)
    for k in (sys.argv[1] if len(sys.argv) > 1 else '01234'):
        t0 = time.time(); {'0': p0, '1': p1}[k](P) if k in '01' else fine(P, int(k)); P.close(); print('patch', k, round(time.time() - t0, 1), 's', flush=True)
