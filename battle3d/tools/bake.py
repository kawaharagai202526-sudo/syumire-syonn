"""描画プログラム用データの書き出しと、地形から向き・空の見え方を求める共通部品。"""
import numpy as np, os, numba as nb
from scipy import ndimage as nd
class PackW:
    """配列を1つずつ .bin に書き、一覧(manifest.txt)は閉じるときに今あるものへ足す"""
    def __init__(s, d): s.d = d; os.makedirs(d, exist_ok=True); s.new = {}
    def put(s, k, a):
        a = np.ascontiguousarray(a); ty = {'f': 'f32', 'u': 'u8' if a.itemsize == 1 else 'u32', 'i': 'i32'}[a.dtype.kind]; a.tofile(f'{s.d}/{k}.bin.tmp'); os.replace(f'{s.d}/{k}.bin.tmp', f'{s.d}/{k}.bin'); s.new[k] = f'{k} {ty} {k}.bin {a.ndim} ' + ' '.join(map(str, a.shape))
    def close(s): m = f'{s.d}/manifest.txt'; L = {l.split()[0]: l.strip() for l in open(m)} if os.path.exists(m) else {}; L.update(s.new); open(m + '.tmp', 'w').write('\n'.join(L.values()) + '\n'); os.replace(m + '.tmp', m)
def rgba(r, g, b, a): q = lambda v: np.clip(np.nan_to_num(v) * 255 + .5, 0, 255).astype(np.uint32); return q(r) | q(g) << 8 | q(b) << 16 | q(a) << 24
def enc_alb(rgb, a): s = np.sqrt(np.clip(rgb, 0, 1)); return rgba(s[..., 0], s[..., 1], s[..., 2], a)
@nb.njit(parallel=True, fastmath=True, cache=True)
def _svf(y, dx, dirs, steps):
    H, W = y.shape; o = np.empty((H, W), np.float32)
    for j in nb.prange(H):
        for i in range(W):
            acc = 0.; c = y[j, i]
            for d in range(dirs.shape[0]):
                m = 0.
                for s in steps:
                    ii = int(i + dirs[d, 0] * s + .5); jj = int(j + dirs[d, 1] * s + .5)
                    if ii < 0 or jj < 0 or ii >= W or jj >= H: break
                    t = (y[jj, ii] - c) / (s * dx)
                    if t > m: m = t
                acc += 1. / (1. + m * m)
            o[j, i] = acc / dirs.shape[0]
    return o
def nao(y, dx, water, steps=(1, 2, 3, 5, 8, 13, 21), ndir=12):
    gz, gx = np.gradient(y, dx); n = 1 / np.sqrt(gx * gx + gz * gz + 1); a = np.arange(ndir) * 2 * np.pi / ndir + .2
    v = _svf(y.astype(np.float32), dx, np.stack([np.cos(a), np.sin(a)], 1), np.array(steps, float))
    f = 1 - np.clip(water * 1.5, 0, 1); return rgba((-gx * n * f + 1.00392) / 2, (-gz * n * f + 1.00392) / 2, np.clip(v, 0, 1) ** 1.2, water)
def fbm(shape, cell, seed=0, oct=5, gain=.5, wrap=False):
    """0..1 のむら（格子の間隔 cell 画素）"""
    r = np.random.default_rng(seed); o = np.zeros(shape, np.float32); a = 1.; tot = 0
    for k in range(oct):
        c = max(cell / 2 ** k, 1.); n = (int(np.ceil(shape[0] / c)) + 4, int(np.ceil(shape[1] / c)) + 4); g = r.random(n, dtype=np.float32)
        if wrap: g = np.tile(r.random((round(shape[0] / c), round(shape[1] / c)), dtype=np.float32), (2, 2))[:n[0], :n[1]]; g = np.pad(g, ((0, max(0, n[0] - g.shape[0])), (0, max(0, n[1] - g.shape[1]))), 'wrap')
        jj = np.arange(shape[0], dtype=np.float32) / c + (0 if wrap else 1.); ii = np.arange(shape[1], dtype=np.float32) / c + (0 if wrap else 1.)
        j0 = jj.astype(int); i0 = ii.astype(int); v = jj - j0; u = ii - i0; v = v * v * (3 - 2 * v); u = u * u * (3 - 2 * u); v = v[:, None]; u = u[None, :]
        o += a * ((g[np.ix_(j0, i0)] * (1 - u) + g[np.ix_(j0, i0 + 1)] * u) * (1 - v) + (g[np.ix_(j0 + 1, i0)] * (1 - u) + g[np.ix_(j0 + 1, i0 + 1)] * u) * v); tot += a; a *= gain
    o /= tot; return np.clip((o - .5) * 1.7 + .5, 0, 1)
def blur(a, s):
    """大きなぼかしは縮小してからかける"""
    a = np.asarray(a, np.float32); f = int(s // 3)
    if f < 2: return nd.gaussian_filter(a, (s, s) + (0,) * (a.ndim - 2), truncate=3)
    H, W = a.shape[:2]; ph, pw = -H % f, -W % f; q = np.pad(a, ((0, ph), (0, pw)) + ((0, 0),) * (a.ndim - 2), 'edge'); q = q.reshape((H + ph) // f, f, (W + pw) // f, f, *a.shape[2:]).mean((1, 3)); q = nd.gaussian_filter(q, (s / f, s / f) + (0,) * (a.ndim - 2), truncate=3, mode='nearest')
    y = np.clip((np.arange(H) + .5) / f - .5, 0, q.shape[0] - 1.001); x = np.clip((np.arange(W) + .5) / f - .5, 0, q.shape[1] - 1.001); j = y.astype(int); i = x.astype(int); v = (y - j).astype(np.float32); u = (x - i).astype(np.float32); sh = (1,) * (a.ndim - 2); r = q[:, i] * (1 - u).reshape(1, -1, *sh) + q[:, i + 1] * u.reshape(1, -1, *sh); o = np.empty_like(a)
    for k in range(0, H, 512): e = slice(k, min(H, k + 512)); o[e] = r[j[e]] * (1 - v[e]).reshape(-1, 1, *sh) + r[j[e] + 1] * v[e].reshape(-1, 1, *sh)
    return o
def common(P):
    """波・雲・ノイズの共通の表"""
    n = 512; r = np.random.default_rng(5); kx = np.fft.fftfreq(n) * n; KX, KZ = np.meshgrid(kx, kx); k = np.hypot(KX, KZ); th = np.arctan2(KZ, KX); k[0, 0] = 1
    amp = k ** -1.9 * np.exp(-(3.2 / k) ** 2) * np.exp(-(k / 170) ** 2) * (.12 + np.cos(th) ** 2 * (np.cos(th) > -.3)); amp[0, 0] = 0
    f = amp * np.exp(2j * np.pi * r.random((n, n))); sx = np.fft.ifft2(1j * KX * f).real; sz = np.fft.ifft2(1j * KZ * f).real; q = np.sqrt((sx ** 2 + sz ** 2).mean()) * 3.; P.put('wave', rgba(sx / q * .5 + .50196, sz / q * .5 + .50196, sx * 0, sx * 0))
    a = [fbm((512, 512), c, s, 7, .52, True) for c, s in ((128, 1), (64, 2), (32, 3), (128, 4))]; eq = lambda x: (np.argsort(np.argsort(x.ravel())) / x.size).reshape(x.shape); P.put('noise2', rgba(eq(a[0]), eq(a[1]), a[2], a[3]))
    m = 64; g = np.mgrid[0:m, 0:m, 0:m].astype(np.float32); tot = np.zeros((m,) * 3, np.float32); wsum = 0
    for c, w in ((16, 1.), (8, .55), (4, .3)):
        q = m // c; L = r.random((q,) * 3, dtype=np.float32); p = g / c; i = p.astype(int); f = p - i; f = f * f * (3 - 2 * f); v = 0
        for a_ in (0, 1):
            for b_ in (0, 1):
                for c_ in (0, 1): v = v + L[(i[0]+a_) % q, (i[1]+b_) % q, (i[2]+c_) % q] * (f[0] if a_ else 1-f[0]) * (f[1] if b_ else 1-f[1]) * (f[2] if c_ else 1-f[2])
        pts = r.random((q, q, q, 3), dtype=np.float32); best = np.full((m,) * 3, 9., np.float32); p = g / c; i = p.astype(int)
        for a_ in (-1, 0, 1):
            for b_ in (-1, 0, 1):
                for c_ in (-1, 0, 1):
                    I = (i[0]+a_, i[1]+b_, i[2]+c_); t = pts[I[0] % q, I[1] % q, I[2] % q]; best = np.minimum(best, (I[0]+t[..., 0]-p[0])**2 + (I[1]+t[..., 1]-p[1])**2 + (I[2]+t[..., 2]-p[2])**2)
        tot += w * (.5 * v + .5 * (1 - np.sqrt(best))); wsum += w
    tot /= wsum; lo, hi = np.percentile(tot, [1, 99]); P.put('noise3', (np.clip((tot - lo) / (hi - lo), 0, 1) * 255).astype(np.uint8))
def polydist(pts, X, Z):
    """折れ線までの距離と、線に沿った位置(0..1)"""
    pts = np.asarray(pts, np.float32); d = np.full(X.shape, 1e12, np.float32); s = np.zeros(X.shape, np.float32); L = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    for k in range(len(pts) - 1):
        a, b = pts[k], pts[k + 1]; v = b - a; t = np.clip(((X - a[0]) * v[0] + (Z - a[1]) * v[1]) / max(v @ v, 1e-9), 0, 1); q = (X - a[0] - v[0] * t) ** 2 + (Z - a[1] - v[1] * t) ** 2; m = q < d; d[m] = q[m]; s[m] = (L[k] + t * np.hypot(*v))[m] / L[-1]
    return np.sqrt(d), s
