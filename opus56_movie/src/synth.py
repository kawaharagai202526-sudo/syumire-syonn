"""楽器と効果音の合成（すべて数式から。録音素材は使わない）。"""
import numpy as np, numba as nb
from scipy.signal import butter, sosfilt, sosfiltfilt, fftconvolve, lfilter
SR = 48000
rng = np.random.default_rng(56)
NOTE = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}
def hz(n): return n if not isinstance(n, str) else 440 * 2 ** ((NOTE[n[:-1]] + 12 * (int(n[-1]) + 1) - 69) / 12)
def T(d): return np.arange(int(d * SR)) / SR
def noise(d): return rng.standard_normal(int(d * SR))
def filt(x, kind, f, order=2): return sosfilt(butter(order, np.asarray(f) / (SR / 2), kind, output='sos'), x)
def lp(x, f, o=2): return filt(x, 'low', f, o)
def hp(x, f, o=2): return filt(x, 'high', f, o)
def bp(x, a, b, o=2): return filt(x, 'band', (a, b), o)
def env(n, a, d): t = np.arange(n) / SR; return np.minimum(1, t / max(a, 1e-5)) * np.exp(-np.maximum(0, t - a) * 6.9078 / d)      # a 立ち上がり、d 60dB減衰
def modes(ms, d, a=.0004):
    """減衰する正弦波の重ね合わせ。ms = [(周波数, 強さ, 60dB減衰の秒数)…]"""
    t = T(d); y = np.zeros(len(t))
    for f, g, dc in ms:
        if f < SR * .46: m = min(len(t), int(dc * 1.25 * SR) + 1); y[:m] += g * np.sin(2 * np.pi * f * t[:m] + rng.uniform(0, .6)) * np.exp(-t[:m] * 6.9078 / dc)
    return y * np.minimum(1, t / a)
def fade(x, a=.003, b=.02): n, m = int(a * SR), int(b * SR); x = x.copy(); x[:n] *= np.linspace(0, 1, n); x[-m:] *= np.linspace(1, 0, m) ** 2; return x

# ---- 音板・鐘 ----
def bar(f, v=1., bright=1.):
    """木の音板（下に共鳴管）。硬い玉でたたくので、頭に「コッ」が入る"""
    f = hz(f); d = 1.9; k = (740 / f) ** .45; y = modes([(f, 1.0, 1.25 * k), (f * 1.0015, .35, 1.7 * k), (f * 3.98, .30 * bright * v ** .5, .34 * k), (f * 9.55, .13 * bright * v, .11), (f * 16.4, .05 * bright * v, .05), (f * 2.76, .05, .9 * k), (f * 5.40, .055 * bright, .75 * k)], d)
    c = noise(.05) * np.exp(-T(.05) * 520); y[:len(c)] += bp(c, 1800, 7800) * .55 * v * bright; b = modes([(410, .5, .05), (980, .35, .035)], .12); y[:len(b)] += b * .30 * v; return y * v
def glock(f, v=1., d=2.6): f = hz(f); k = (1500 / f) ** .4; y = modes([(f, 1, d * k), (f * 2.756, .42 * v, d * .42 * k), (f * 5.404, .20 * v, d * .18), (f * 8.93, .08 * v, d * .08), (f * 1.002, .3, d * 1.2 * k)], d * 1.3); c = noise(.02) * np.exp(-T(.02) * 900); y[:len(c)] += hp(c, 5000) * .15 * v; return y * v
def bell(f, v=1., d=4.): f = hz(f); return modes([(f * r, g, d * q) for r, g, q in ((.5, .28, 1.1), (1, 1, 1), (1.19, .30, .7), (1.5, .22, .5), (2.0, .55, .55), (2.51, .20, .32), (2.67, .17, .3), (3.01, .24, .26), (4.17, .12, .16), (5.43, .08, .1))], d * 1.1) * v

# ---- はじく弦 ----
@nb.njit(cache=True)
def _ks(ex, N, frac, g, b, n):
    y = np.zeros(n); buf = np.zeros(N + 2); p = 0; z1 = 0.; ap = 0.; xp = 0.; c = (1 - frac) / (1 + frac)
    for i in range(n):
        o = buf[p]; s = (1 - b) * o + b * z1; z1 = o; s *= g; a = c * s + xp - c * ap; xp = s; ap = a
        v = a + (ex[i] if i < len(ex) else 0.); y[i] = v; buf[p] = v; p += 1
        if p >= N: p = 0
    return y
def pluck(f, v=1., d=1.6, tone=.5, t60=2.2, pick=.18):
    f = hz(f); P = SR / f - .5 * tone; N = int(P - .3); fr = P - N; ex = noise(1.0 * P / SR + .0005); ex = lp(ex, min(14000, 1500 + 7000 * v * (1 - tone * .6) + f * 2), 1); k = max(1, int(pick * P)); ex = ex - np.r_[np.zeros(k), ex[:-k]] * .9; ex /= np.sqrt(np.mean(ex ** 2)) + 1e-9; y = _ks(ex * .5, N, fr, 10 ** (-3 / (f * t60)), .5 * tone, int(d * SR)); return y * v
_body = None
def body(x, k=1.):
    global _body
    if _body is None: _body = modes([(104, .5, .16), (196, .9, .14), (238, .6, .10), (392, .6, .08), (520, .45, .06), (780, .32, .05), (1150, .25, .035), (1720, .16, .03)], .22); _body /= np.sqrt(np.sum(_body ** 2))
    return x * .75 + fftconvolve(x, _body)[:len(x)] * .55 * k
def nylon(f, v=1., d=1.6): return fade(body(pluck(f, v, d, .62, 1.7, .22)), .0003, .06)
def pizz(f, v=1., d=.7): return fade(body(pluck(f, v, d, .80, .55, .30), 1.4), .0005, .08)
def bass(f, v=1., d=1.1):
    f = hz(f); y = pluck(f, v, d, .86, 1.5, .28); t = T(d); y = lp(y, 1500) * 1.1 + .55 * v * np.sin(2 * np.pi * f * t) * np.exp(-t * 3.6) * np.minimum(1, t / .004) + .22 * v * np.sin(4 * np.pi * f * t) * np.exp(-t * 5); return fade(np.tanh(y * 1.5) * .75, .0005, .08)

# ---- のばす音 ----
def saw_ens(f, d, v=1., a=.25, r=.5, fc=2400, voices=6, det=.0055, vib=.0035):
    """弦楽合奏ふう。倍音を足し合わせ、少しずつずれた音を重ねる（左右別）"""
    f = hz(f); n = int((d + r) * SR); t = np.arange(n) / SR; out = np.zeros((n, 2)); H = max(1, int(min(fc * 3.2, 9500) / f)); h = np.arange(1, H + 1); amp = h ** -1.0 / (1 + (h * f / fc) ** 4) ** .5
    for i in range(voices):
        q = f * (1 + det * (i / (voices - 1) * 2 - 1) + rng.normal(0, .0006)); ph = 2 * np.pi * (q * t + q * vib * np.sin(2 * np.pi * rng.uniform(4.6, 5.8) * t + rng.uniform(0, 6)) * np.minimum(1, t / .5) / (2 * np.pi * 5.2) * 1.) + rng.uniform(0, 6.28); s = np.sin(ph); c2 = 2 * np.cos(ph); y0 = np.zeros(n); y1 = s; acc = amp[0] * y1
        for k in range(1, H): y0, y1 = y1, c2 * y1 - y0; acc = acc + amp[k] * y1
        p = i / (voices - 1); out[:, 0] += acc * np.cos(p * np.pi / 2); out[:, 1] += acc * np.sin(p * np.pi / 2)
    e = np.minimum(1, t / a) ** 1.3 * np.where(t < d, 1, np.exp(-(t - d) * 6.9 / r)); return out * e[:, None] * v / voices * 1.6
def airpad(f, d, v=1., a=1.2, r=1.5):
    f = hz(f); n = int((d + r) * SR); t = np.arange(n) / SR; o = np.zeros((n, 2))
    for ch in range(2):
        for m, g in ((1, 1), (2, .35), (3, .16), (4, .07), (.5, .25)):
            for _ in range(3): q = f * m * (1 + rng.normal(0, .0016)); o[:, ch] += g / 3 * np.sin(2 * np.pi * q * t + rng.uniform(0, 6.28)) * (1 + .25 * np.sin(2 * np.pi * rng.uniform(.1, .35) * t + rng.uniform(0, 6)))
    e = np.minimum(1, t / a) ** 1.5 * np.where(t < d, 1, np.exp(-(t - d) * 6.9 / r)); return o * e[:, None] * v

# ---- 打楽器 ----
def kick(v=1., f0=150, f1=54, d=.34): t = T(d); f = f1 + (f0 - f1) * np.exp(-t * 38); y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11) + .25 * bp(noise(d), 900, 4500) * np.exp(-t * 330); return fade(np.tanh(y * 1.8) * .7 * v, .0005, .05)
def taiko(v=1., f=62, d=1.5): t = T(d); y = modes([(f * r, g, dc) for r, g, dc in ((1, 1, 1.1), (1.59, .55, .55), (2.14, .38, .4), (2.65, .25, .3), (3.16, .18, .22), (4.1, .1, .15))], d, .001) + .55 * np.sin(2 * np.pi * np.cumsum(f * (1 + 1.1 * np.exp(-t * 45))) / SR) * np.exp(-t * 7) + lp(noise(d), 2600) * np.exp(-t * 95) * .55; return np.tanh(y * 1.3) * .72 * v
def clap(v=1.): n = noise(.26); t = T(.26); e = sum(np.where(t >= o, np.exp(-(t - o) * 330), 0) for o in (0, .010, .021)) + np.where(t > .028, np.exp(-(t - .028) * 34), 0) * .75; return bp(n * e, 950, 5200) * .75 * v
def snap(v=1.): t = T(.12); return (bp(noise(.12), 1700, 5200) * np.exp(-t * 70) + modes([(2150, .5, .05), (1320, .3, .04)], .12)) * .55 * v
def shaker(v=1., d=.085): t = T(d); e = np.minimum(1, t / .012) * np.exp(-np.maximum(0, t - .012) * 62); return bp(noise(d), 5200, 13500) * e * .55 * v
def tamb(v=1.): d = .32; t = T(d); return (hp(noise(d), 6800) * np.exp(-t * 26) * .4 + modes([(f, .10, .22) for f in (5230, 6410, 7380, 8120, 9370, 10650)], d)) * v
def cymbal(v=1., d=3.2, lo=3200): t = T(d); y = hp(noise(d), lo) * (.6 * np.exp(-t * 2.4) + .8 * np.exp(-t * 22)) + modes([(f, .05, rng.uniform(.8, 2.4)) for f in rng.uniform(2600, 12500, 46)], d); return y * .55 * v
def swell(d, v=1., lo=2300): n = int(d * SR); t = np.arange(n) / SR; x = hp(noise(d), lo); k = np.clip(t / d, 0, 1) ** 2; return fade((lp(x, 4600)[:n] * (1 - k) + lp(x, 8200)[:n] * k) * np.exp((t - d) * 4.2) * .68 * v, .01, .006)      # ふくらむ息。終わりほど明るく、耳にささる高さは出さない
def snare(v=1.): d = .2; t = T(d); return (hp(noise(d), 1500) * np.exp(-t * 33) * .55 + modes([(188, .6, .10), (331, .35, .07)], d)) * .7 * v
def block(f=1050, v=1.): return (modes([(f, 1, .07), (f * 2.42, .4, .035), (f * .52, .25, .05)], .12, .0003) + bp(noise(.12), 1500, 6000) * np.exp(-T(.12) * 700) * .3) * v

# ---- 効果音の部品 ----
def wood(v=1., s=1., d=.5): return (modes([(92 * s, .9, .22), (148 * s, .8, .17), (233 * s, .6, .12), (371 * s, .45, .08), (610 * s, .3, .05), (1240 * s, .15, .03)], d) + bp(noise(d), 300, 3500) * np.exp(-T(d) * 160) * .55) * v
def thwack(v=1., s=1.): d = .3; return (bp(noise(d), 380 * s, 3800 * s, 1) * np.exp(-T(d) * 36) * .8 + bp(noise(d), 900, 6500, 1) * np.exp(-T(d) * 210) * .7 + modes([(430 * s, .8, .12), (705 * s, .7, .09), (1130 * s, .5, .06), (1820 * s, .3, .04)], d)) * .6 * v      # 小さなスピーカーでも聞こえる中音の一撃
def felt(v=1., d=.3): return (modes([(110, 1, .12), (172, .6, .09), (290, .25, .05)], d, .002) + lp(noise(d), 900) * np.exp(-T(d) * 70) * .5) * v
def rail(v=1., d=.7): return (modes([(1130, .45, .30), (1986, .55, .38), (3120, .45, .28), (4760, .35, .20), (6910, .2, .12), (420, .25, .08)], d, .0003) + hp(noise(d), 3000) * np.exp(-T(d) * 420) * .4) * v
def key(v=1.): d = .09; return (bp(noise(d), 1200, 6500) * np.exp(-T(d) * 210) + modes([(310, .8, .03), (780, .5, .02), (2900, .25, .012)], d)) * .8 * v
def whoosh(d, v=1., f0=350, f1=1600, peak=.5):
    n = int(d * SR); t = np.arange(n) / n; x = noise(d + .01)[:n]; B = 24; o = np.zeros(n); w = np.interp(t, [0, peak, 1], [0, 1, 0]) ** 1.6; c = f0 * (f1 / f0) ** np.sin(np.pi * np.clip(t, 0, 1) * .5); fs = np.geomspace(f0 * .6, f1 * 1.7, 9)
    for a, b in zip(fs[:-1], fs[1:]): m = np.sqrt(a * b); o += bp(x, a, min(b, 20000), 1) * np.exp(-(np.log(c / m) / .42) ** 2)
    return o * w * v

# ---- 部屋の響き ----
def reverb_ir(t60, d, pre=.012, lo=180, hi=7500, seed=1):
    r = np.random.default_rng(seed); n = int(d * SR); t = np.arange(n) / SR; ir = np.zeros((n, 2)); ed = [(lo, 500, 1.05), (500, 1500, 1.0), (1500, 4000, .78), (4000, hi, .5)]
    for c in range(2):
        x = r.standard_normal(n)
        for a, b, k in ed: ir[:, c] += bp(x, a, b, 1) * np.exp(-t * 6.9 / (t60 * k))
        for _ in range(9): i = int(r.uniform(.004, .045) * SR); ir[i, c] += r.choice([-1, 1]) * r.uniform(2, 5) * np.exp(-i / SR * 30)
    p = int(pre * SR); ir = np.vstack([np.zeros((p, 2)), ir]); return ir / np.sqrt(np.sum(ir ** 2, 0)).mean()
def rev(x, ir): return np.stack([fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in (0, 1)], 1)
class Bus:
    def __init__(s, d): s.x = np.zeros((int(d * SR), 2)); s.n = len(s.x)
    def add(s, t, y, g=1., pan=0.):
        i = int(round(t * SR)); y = np.asarray(y)
        if y.ndim == 1: a = (np.clip(pan, -1, 1) + 1) * np.pi / 4; y = np.stack([y * np.cos(a), y * np.sin(a)], 1) * 1.2
        if i < 0: y = y[-i:]; i = 0
        m = min(len(y), s.n - i)
        if m > 0: s.x[i:i + m] += y[:m] * g
def limiter(x, ceil=.89, look=.004, rel=.08):
    """先読みリミッター"""
    from scipy.signal import resample_poly; u = np.max(np.abs(resample_poly(x, 4, 1, axis=0)), 1); p = np.maximum(np.max(np.abs(x), 1), u[:len(x) * 4].reshape(-1, 4).max(1)); n = int(look * SR); from_ = np.minimum(1, ceil / np.maximum(p, 1e-9)); from scipy.ndimage import minimum_filter1d, uniform_filter1d; g = minimum_filter1d(from_, 2 * n + 1); g = _rel(g, np.exp(-1 / (rel * SR))); g = uniform_filter1d(g, n); return x * g[:, None]
@nb.njit(cache=True)
def _rel(g, k):
    o = np.empty_like(g); s = 1.
    for i in range(len(g)): s = g[i] if g[i] < s else s * k + g[i] * (1 - k); o[i] = s
    return o
