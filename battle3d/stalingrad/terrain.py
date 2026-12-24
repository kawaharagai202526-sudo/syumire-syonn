"""スターリングラードの地形: 実測の標高と衛星画像から、ダム湖・運河・現代の市街を取り除いて1942年に近づける。"""
import sys, os, time, json; sys.path.insert(0, os.path.dirname(__file__) + '/../tools')
from geo import *; from bake import *
E = ENU(48.7423, 44.5371); OUT = '/home/user/work/world_st'; TMP = '/home/user/work/data/st'; os.makedirs(TMP, exist_ok=True)
# x0, z0, x1, z1, 標高の間隔, 色の間隔（m）。内側の範囲は外側の格子8個分の線に合わせてある
PT = [(-1536000, -1536000, 1536000, 1536000, 2400, 1200), (-268800, -230400, 192000, 211200, 150, 100), (-140400, -105600, 30000, 75600, 50, 25), (-14000, -14400, 12400, 15200, 8, 4)]
# ダム湖ができる前の川筋（右岸沿いと仮定した推定）。km
DON_OLD = [(-74.3, 3), (-74.6, 7), (-78, 12), (-84, 20), (-90, 25.5), (-97, 30.5), (-104, 36), (-108.5, 42), (-112, 51), (-119, 57), (-123.5, 66), (-125, 78), (-127, 90), (-137, 97), (-150, 100.5), (-161, 104), (-171, 112), (-180, 121), (-186, 124)]
def meander(P, n=14): # 折れ線をなめらかにし、川らしい蛇行をつける
    P = np.array(P, float); Q = np.vstack([2*P[0]-P[1], P, 2*P[-1]-P[-2]]); t = np.arange(n)/n; o = [.5*((2*Q[i])+(Q[i+1]-Q[i-1])*u+(2*Q[i-1]-5*Q[i]+4*Q[i+1]-Q[i+2])*u*u+(3*Q[i]-Q[i-1]-3*Q[i+1]+Q[i+2])*u**3) for i in range(1, len(Q)-2) for u in t]+[P[-1]]; o = np.array(o); d = np.gradient(o, axis=0); L = np.hypot(*d.T); s = np.r_[0, np.cumsum(np.hypot(*np.diff(o, axis=0).T))]; nrm = np.c_[-d[:, 1], d[:, 0]]/L[:, None]; k = 2*np.pi; off = 1.35*np.sin(k*s/10.5+1.4*np.sin(k*s/33)) + .75*np.sin(k*s/4.7+1.1*np.sin(k*s/17)+1) + .5*np.sin(k*s/19); return o + nrm*(off*np.clip(s/4, 0, 1)*np.clip((s[-1]-s)/4, 0, 1))[:, None]
_up = np.array(json.load(open(os.path.dirname(os.path.abspath(__file__)) + '/don.json')))[::-1] # 上流側は don.py が実測から拾った川筋。下流の推定の線へ、向きをそろえてなめらかにつなぐ
_e = _up[-1]; _d = _up[-1] - _up[-12]; _d /= np.hypot(*_d); DON_OLD = np.vstack([_up[:-1], meander([tuple(_e), tuple(_e + _d * 1.6 + np.array([-.1, 1.0]))] + DON_OLD[2:])])
def coords(p, d): x0, z0, x1, z1, *_ = PT[p]; return np.meshgrid(np.arange(x0, x1 + d/2, d, dtype=np.float64), np.arange(z0, z1 + d/2, d, dtype=np.float64))
def lum(c): return c @ np.array([.2126, .7152, .0722], np.float32)
def chunks(f, X, Z, n=400): return np.concatenate([f(X[i:i+n], Z[i:i+n]) for i in range(0, X.shape[0], n)])
def geo_s(m): return lambda X, Z: m.sample(*E.inv(X, Z)[::-1])
def drop(X, Z): return np.sqrt(np.maximum(6371000.**2 - X*X - Z*Z, 0)) - 6371000.
def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def water_of(px): return (px[..., 2] > px[..., 1] * 1.0) & (px[..., 2] > px[..., 0] * 1.18) & (px.sum(-1) < 330)
def linedist(P, X, Z, d): # 折れ線までの距離。線を格子に打ってから距離変換する（近くだけ正しければよい）
    q = np.concatenate([a + (b - a) * np.linspace(0, 1, max(2, int(np.hypot(*(b - a)) / (d * .4))))[:, None] for a, b in zip(P[:-1], P[1:])]); i = np.round((q[:, 0] - X[0, 0]) / d).astype(int); j = np.round((q[:, 1] - Z[0, 0]) / d).astype(int); k = (i >= 0) & (j >= 0) & (i < X.shape[1]) & (j < X.shape[0]); m = np.ones(X.shape, bool); m[j[k], i[k]] = False
    return nd.distance_transform_edt(m).astype(np.float32) * d if k.any() else np.full(X.shape, 1e9, np.float32)
def river_mask(X, Z, px, d, minpx):
    """1942年の水面と、湖底だった土地（谷）の両方を返す"""
    w = water_of(nd.gaussian_filter(px, (.8, .8, 0))); lab, n = nd.label(w); sz = np.bincount(lab.ravel()); w = (sz >= minpx)[lab] & (lab > 0); x = X / 1000; z = Z / 1000
    lakeD = w & (x < -74) & (z > 9) & (x > -215) & (z < 160) & (x + z * -.0 < -76); lakeD &= ~((x < -183) & (z > 100)); canal = w & (x > -77) & (x < -5) & (z > 3) & (z < 60); lakeV = w & (z < -9.3) & (x > 3) & (x > (-z - 9) * .30 - 4)
    grow = lambda m, r: nd.binary_dilation(m, iterations=max(1, int(r / d))); w &= ~(grow(lakeD, 400) | canal | grow(lakeV, 400)); dd = linedist(DON_OLD * 1000, X, Z, d); wob = 1 + .3 * np.sin(z * 1.1) ; w |= dd < (np.where(z < 7, 215, 200) if d > 60 else 135) * wob
    if lakeV.any(): # ヴォルガ: 右岸（西岸）に沿って幅1.2km前後
        big = nd.binary_closing(lakeV, iterations=3); dl = nd.distance_transform_edt(~(~big & (X < np.where(big.any(1), np.where(big, X, 1e9).min(1), 1e9)[:, None] + 1))) * d; w |= big & (dl > 40) & (dl < 1180 + 260 * np.sin(z * .35) + 150 * np.sin(z * .9))
    return w, (lakeD | canal | lakeV | grow(lakeD, 300) | grow(canal, 200) | grow(lakeV, 200)) & ~w, dd
def steppe(shape, d, seed, X=None):
    """夏の終わりの草原: 枯れ草、耕地、裸地のむら"""
    a = fbm(shape, 2600 / d, seed, 6); b = fbm(shape, 420 / d, seed + 1, 5); c = fbm(shape, 60 / d, seed + 2, 4) if d < 30 else .5; m = np.clip(a * .6 + b * .4, 0, 1)[..., None]
    col = np.array([.205, .165, .095], np.float32) * (1 - m) + np.array([.150, .135, .075], np.float32) * m; return (col * (.80 + .30 * b[..., None] + .16 * (c if np.isscalar(c) else c[..., None]))).astype(np.float32)
def meadow(shape, d, seed):
    a = fbm(shape, 900 / d, seed, 6)[..., None]; b = fbm(shape, 160 / d, seed + 1, 5)[..., None]; col = np.array([.075, .092, .040], np.float32) * (1 - a) + np.array([.135, .130, .065], np.float32) * a; return (col * (.72 + .56 * b)).astype(np.float32)
def natural(px, d):
    px = np.asarray(px, np.float32)
    """衛星画像の色を、雲の影のむらを減らして夏の終わりの色へ寄せる"""
    c = (px / 255.) ** 2.2 * 1.35; L = lum(c) + 1e-4; a = blur(L, 2600 / d); b = blur(L, 26000 / d); c = c * ((b / a) ** .55)[..., None]; L = lum(c)[..., None]; g = c[..., 1:2] / (c.sum(-1, keepdims=True) + 1e-4); k = np.clip((g - .36) * 14, 0, 1); dry = L * np.array([1.26, .99, .56], np.float32); wet = L * np.array([.86, 1.08, .52], np.float32); t = dry * (1 - k) + wet * k; return (c * .30 + t * .70).astype(np.float32)
def write(P, i, h, y, alb, water, extra=None):
    x0, z0, x1, z1, d, da = PT[i]; H = [0, 0, 0, 0] if i == 3 else [PT[i+1][k] for k in range(4)]; P.put(f'patch{i}.h', y.astype(np.float32)); P.put(f'patch{i}.meta', np.array([x0, z0, d, x0, z0, da, *H], np.float32)); P.put(f'patch{i}.alb', enc_alb(alb, alb[..., 0] * 0)); P.put(f'patch{i}.nao', nao(y, d, water.astype(np.float32), (1, 2, 3, 5, 8, 13, 21) if i else (1, 2, 3)))
    np.save(f'{TMP}/h{i}.npy', h.astype(np.float32)); np.save(f'{TMP}/w{i}.npy', water.astype(np.float32))
def edge(i, h, d, X, Z, n=30):
    """外側の地形と縁をぴったり合わせる"""
    ho = np.load(f'{TMP}/h{i-1}.npy'); px0, pz0, _, _, pd, _ = PT[i-1]; o = bilinear(ho, (X - px0) / pd, (Z - pz0) / pd); H, W = h.shape; jj, ii = np.mgrid[0:H, 0:W]; e = np.minimum(np.minimum(ii, W-1-ii), np.minimum(jj, H-1-jj)); t = smooth(0, n, e); return o * (1 - t) + h * t
def p0(P):
    d, da = PT[0][4:]; X, Z = coords(0, d); D = Mosaic('dem', 6, 8, 72, 34, 66); la, lo = E.inv(X, Z, 6); h = D.sample(lo, la); XA, ZA = coords(0, da); la, lo = E.inv(XA, ZA, 6); px = Mosaic('bm', 6, 8, 72, 34, 66).sample(lo, la); hA = D.sample(lo, la); casp = (lo > 42.6) & (lo < 56) & (la > 36) & (la < 52); w = np.where(casp, hA < -27.5, hA < -.5) & ~((lo > 3) & (lo < 7.5) & (la > 51) & (la < 53.6)); w |= (px[..., 2] > px[..., 0] * 1.35) & (px.sum(-1) < 210); w = nd.binary_opening(w, iterations=1); c = (px / 255.) ** 2.2 * 1.15; L = lum(c)[..., None]; c = c * .55 + L * np.array([1.12, 1.0, .72], np.float32) * .45
    wh = bilinear(blur(w.astype(np.float32), .7), (X - PT[0][0]) / da, (Z - PT[0][1]) / da); h = np.where(wh > .5, np.where(h < -15, -28., 0.), np.maximum(h, -27)); write(P, 0, h, h * 1. + drop(X, Z), c, np.clip((wh - .5) * 2 + .5, 0, 1))
def p1(P):
    d, da = PT[1][4:]; X, Z = coords(1, d); h = chunks(geo_s(Mosaic('dem', 10, 40.5, 47.6, 46.6, 51.0)), X, Z); XA, ZA = coords(1, da); px = chunks(geo_s(Mosaic('s2', 10, 40.5, 47.6, 46.6, 51.0)), XA, ZA); w, bed, dd = river_mask(XA, ZA, px, da, 420); np.save(f'{TMP}/riv1.npy', np.stack([w, bed]))
    c = natural(px, da); m = meadow(c.shape[:2], da, 40); t = blur(bed.astype(np.float32), 1.5)[..., None]; c = c * (1 - t) + m * t; ww = blur(w.astype(np.float32), .6); wh = bilinear(ww, (X - PT[1][0]) / da, (Z - PT[1][1]) / da); bh = bilinear(blur(bed.astype(np.float32), 1.), (X - PT[1][0]) / da, (Z - PT[1][1]) / da); z = Z / 1000
    volga = (X > 3000) & (Z < -9300); lev = np.where(volga, -7.5 - (z + 9) * .035, 30.); h = np.where((bh > .3) | ((wh > .3) & ((h > 10) & volga | (X < -76000) & (Z > 9000))), np.minimum(h, lev + 4 + 3 * fbm(h.shape, 14, 3)), h); lo = nd.minimum_filter(h, 3); h = np.where(wh > .5, np.minimum(h, lo) - 1.5, h)
    h = nd.gaussian_filter(h, .6); XY = np.minimum(np.minimum(XA - PT[1][0], PT[1][2] - XA), np.minimum(ZA - PT[1][1], PT[1][3] - ZA)); t = smooth(0, 42000, XY)[..., None].astype(np.float32); px0 = (Mosaic('bm', 6, 8, 72, 34, 66)); o = chunks(geo_s(px0), XA, ZA); o = (o / 255.) ** 2.2 * 1.15; L = lum(o)[..., None]; o = o * .55 + L * np.array([1.12, 1.0, .72], np.float32) * .45; c = o * (1 - t) + c * t
    lf = blur(o, 220) / (blur(c, 220) + 1e-4); c = c * np.clip(lf, .6, 1.6) ** .85; c = o * (1 - t) + c * t; np.save(f'{TMP}/lf1.npy', (np.clip(lf[::20, ::20], .6, 1.6) ** .85).astype(np.float32))
    h = edge(1, h, d, X, Z); write(P, 1, h, h + drop(X, Z), c, np.clip((wh - .5) * 1.8 + .5, 0, 1)); np.save(f'{TMP}/alb1.npy', c.astype(np.float16))
def p2(P):
    d, da = PT[2][4:]; X, Z = coords(2, d); h = chunks(geo_s(Mosaic('dem', 12, 42.45, 45.0, 47.95, 49.80)), X, Z); h = nd.gaussian_filter(h, .7); XA, ZA = coords(2, da); px = chunks(geo_s(Mosaic('s2', 12, 42.45, 45.0, 47.95, 49.80)), XA, ZA); w, bed, dd = river_mask(XA, ZA, px, da, 6500)
    c = natural(px, da); m = meadow(c.shape[:2], da, 40); t = blur(bed.astype(np.float32), 3)[..., None]; c = c * (1 - t) + m * t; ww = blur(w.astype(np.float32), 1.); f = lambda a: bilinear(a, (X - PT[2][0]) / da, (Z - PT[2][1]) / da); wh = f(ww); bh = f(blur(bed.astype(np.float32), 2.)); z = Z / 1000; volga = (X > 3000) & (Z < -9300)
    lev = np.where(volga, -7.5 - (z + 9) * .035, np.where(X < -73000, 30., h)); h = np.where((bh > .3) | ((wh > .3) & ((h > 10) & volga | (X < -76000) & (Z > 9000))), np.minimum(h, lev + 4 + 3 * fbm(h.shape, 30, 3)), h); lo = nd.minimum_filter(h, 5); h = np.where(wh > .5, np.minimum(h, lo) - 1.5, h); h = nd.gaussian_filter(h, .6); h = edge(2, h, d, X, Z)
    c = c * bilinear(np.load(f'{TMP}/lf1.npy'), (XA - PT[1][0]) / 2000, (ZA - PT[1][1]) / 2000); a1 = np.load(f'{TMP}/alb1.npy').astype(np.float32); o = bilinear(a1, (XA - PT[1][0]) / 100, (ZA - PT[1][1]) / 100); XY = np.minimum(np.minimum(XA - PT[2][0], PT[2][2] - XA), np.minimum(ZA - PT[2][1], PT[2][3] - ZA)); t = smooth(0, 9000, XY)[..., None].astype(np.float32); c = o * (1 - t) + c * t; write(P, 2, h, h + drop(X, Z), c, np.clip((wh - .5) * 1.8 + .5, 0, 1)); np.save(f'{TMP}/alb2.npy', c.astype(np.float16))
RAV = {'dolgiy': ([(1.32, .93), (.85, .78), (.3, .92), (-.35, 1.0), (-1.1, .8), (-1.9, .55)], 9, 42), 'krutoy': ([(1.02, 1.42), (.6, 1.38), (.1, 1.5), (-.5, 1.62), (-1.1, 1.55)], 8, 36), 'banny': ([(1.98, -.42), (1.45, -.75), (.8, -.95), (.1, -1.35), (-.6, -1.6)], 9, 42), 'tsaritsa': ([(-1.0, 5.05), (-1.7, 4.75), (-2.5, 4.35), (-3.6, 4.0), (-4.9, 3.75), (-6.5, 3.3), (-8.5, 3.2)], 12, 75)}
def p3(P):
    import rasterio; d, da = PT[3][4:]; X, Z = coords(3, d); la, lo = E.inv(X, Z)
    with rasterio.open('/home/user/work/data/cop_N48_00_E044.tif') as f: a = f.read(1); T = f.transform
    a[a < -7.95] = -12.; west = nd.binary_opening(a > -900, iterations=1); op = nd.grey_opening(nd.gaussian_filter(a, .6), size=(7, 5)); op = nd.gaussian_filter(op, 1.3); s = nd.gaussian_filter(a, .8); h0 = bilinear(s, (lo - T.c) / T.a - .5, (la - T.f) / T.e - .5); h1 = bilinear(op, (lo - T.c) / T.a - .5, (la - T.f) / T.e - .5); x = X / 1000; z = Z / 1000; raw = bilinear(a, (lo - T.c) / T.a - .5, (la - T.f) / T.e - .5)
    w = raw < -9.2; lab, n = nd.label(w); sz = np.bincount(lab.ravel()); w = (sz > 9000)[lab] & (lab > 0); lake = (raw > 13.5) & (raw < 16.5) & (z < -9.2) & (x > 7.5) | (z < -9.0) & (z > -10.4) & (x > 8.6) & (x < 12.4) # ダムと湖
    shore_w = np.where(lake, X, 1e9).min(1); shore_w = nd.median_filter(shore_w, 41); jN = int((-9200 - PT[3][1]) / d); r = w[jN]; xs = X[jN][r]; xl = xs.min(); shore_w = np.where(Z[:, 0] < -9300, np.minimum(shore_w, xl + (-9300 - Z[:, 0]) * .33), 1e9); sw = nd.gaussian_filter1d(np.where(shore_w > 1e8, xl, shore_w), 30)[:, None]; wn = (z < -9.0) & (X > sw) & (X < sw + 1250 + 180 * np.sin(z * 1.7)); w = np.where(z < -9.2, wn, w | (wn & (z < -9.0)))
    bridge = (z > 1.7) & (z < 3.1) & (x > .2) & (x < 2.4); w = np.where(bridge, nd.binary_closing(w, iterations=22), w); w = nd.binary_closing(w, iterations=2); land = nd.distance_transform_edt(~w) * d; dw = nd.distance_transform_edt(w) * d; right = X < np.interp(Z, [-14400, -9000, -4000, 0, 2000, 5000, 7500, 11000, 15200], [9000, 8200, 5300, 3300, 1900, 300, -1800, -4600, -5000]) # 右岸か
    h = np.where(right, h1, np.minimum(h0, h1 + 2.5)); h = np.where(lake & ~w, -4.5 + 3.5 * fbm(h.shape, 60, 9), h); h = np.where((z < -9.2) & (X > sw) & ~w, np.minimum(h, -2. + 3.5 * fbm(h.shape, 60, 9)), h)
    for k, (pts, dep, wd) in RAV.items(): # 埋められた谷を掘りもどす
        q, s_ = polydist(np.array(pts) * 1000, X.astype(np.float32), Z.astype(np.float32)); q = q + (fbm(h.shape, 14, 77, 4) - .5) * 40; h = h - dep * np.exp(-(q / wd) ** 2) * smooth(1., .82, s_)
    WL = -9.5; bn = 45 + 30 * fbm(h.shape, 60, 21); t = smooth(bn, bn + 75, land); beach = WL + np.minimum(land * .055, 3.2); h = np.where(right & (land < 260), beach * (1 - t) + np.maximum(h, beach) * t, np.where(land < 120, np.minimum(h, WL + .3 + land * .05), np.maximum(h, WL + 1.2)))
    g = fbm(h.shape, 26, 33, 6) - .5; gz, gx = np.gradient(nd.gaussian_filter(h, 3), d); sl = np.hypot(gx, gz); h = h + g * np.clip(sl * 9, 0, 1) * 5.5 + (fbm(h.shape, 9, 34, 3) - .5) * .7; h = np.where(w, WL - np.minimum(dw * .03, 3) * 0, h); h = edge(3, h, d, X, Z, 40)
    del a, h0, h1, s, op, raw, lab, la, lo, dw, g, gx, gz; XA, ZA = coords(3, da); px = chunks(geo_s(Mosaic('s2', 14, 44.33, 44.72, 48.595, 48.885)), XA, ZA); XA = XA.astype(np.float32); ZA = ZA.astype(np.float32); c = natural(px, da); f = lambda a: bilinear(a.astype(np.float32), (XA - PT[3][0]) / d, (ZA - PT[3][1]) / d); R = f(blur(right.astype(np.float32), 2)); WA = f(w); LA = f(land); SL = f(sl); hA = f(h); lakeA = f(lake & ~w)
    mx = px.max(-1); sat = (mx - px.min(-1)) / (mx + 1); urb = nd.binary_dilation(nd.binary_opening((sat < .24) & (mx > 62), iterations=1), iterations=5); urb = blur(urb.astype(np.float32), 5)[..., None]; me = meadow(c.shape[:2], da, 60); del px, mx, sat; east = c * (1 - urb) + me * urb; del urb; east = east * (1 - lakeA[..., None]) + me * lakeA[..., None]
    st = steppe(c.shape[:2], da, 70); cav = f(nd.gaussian_filter(h, 14) - h); gr = np.clip(cav * .22, 0, 1)[..., None]; st = st * (1 - gr) + me * 1.05 * gr; er = np.clip((SL - .20) * 4, 0, 1)[..., None] * (.55 + .45 * fbm(c.shape[:2], 20, 71, 4)[..., None]); st = st * (1 - er) + np.array([.300, .245, .165], np.float32) * er; e = np.minimum(np.minimum(XA - PT[3][0], 1e9), np.minimum(ZA - PT[3][1], PT[3][3] - ZA)); k = smooth(0, 2600, e)[..., None].astype(np.float32); west = c * (1 - k) + st * k
    del st, me, gr, er, k; c = np.where(R[..., None] > .5, west, east); del west, east; sand = np.clip(1 - (LA + 24 * (fbm(c.shape[:2], 30, 72, 4) - .5)) / 55, 0, 1)[..., None] * (WA < .5)[..., None]; c = c * (1 - sand) + np.array([.36, .31, .22], np.float32) * (.8 + .4 * fbm(c.shape[:2], 12, 73, 4)[..., None]) * sand
    a2 = np.load(f'{TMP}/alb2.npy').astype(np.float32); o = bilinear(a2, (XA - PT[2][0]) / 25, (ZA - PT[2][1]) / 25); XY = np.minimum(np.minimum(XA - PT[3][0], PT[3][2] - XA), np.minimum(ZA - PT[3][1], PT[3][3] - ZA)); t = smooth(0, 900, XY)[..., None].astype(np.float32); c = o * (1 - t) + c * t
    write(P, 3, h, h + drop(X, Z), c, blur(w.astype(np.float32), .8)); np.save(f'{TMP}/alb3.npy', c.astype(np.float16)); np.save(f'{TMP}/right3.npy', right); np.save(f'{TMP}/land3.npy', land.astype(np.float32))
if __name__ == '__main__':
    for k in (sys.argv[1] if len(sys.argv) > 1 else '0123'): t = time.time(); P = PackW(OUT); globals()['p' + k](P); P = PackW(OUT) if False else P; P.close(); print('patch', k, round(time.time() - t, 1), 's', flush=True)
