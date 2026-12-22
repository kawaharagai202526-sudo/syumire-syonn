"""質感の画像づくり（写真は使わず、乱数の模様から作る）。どれも端がつながる。"""
import numpy as np, glob, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
FD = os.environ.get('OM_FONTS', os.path.dirname(os.path.abspath(__file__)) + '/../fonts')
def fnoise(h, w, sy, sx, seed, p=0):
    """横 sx・縦 sy 画素くらいの大きさのむら（平均0・標準偏差1）。p>0 なら細かい成分も混ぜる"""
    r = np.random.default_rng(seed); f = np.fft.rfft2(r.standard_normal((h, w))); fy = np.fft.fftfreq(h)[:, None] * sy; fx = np.fft.rfftfreq(w)[None] * sx; q = fy ** 2 + fx ** 2; a = np.exp(-q * 2) if p == 0 else 1 / (1 + q * 12) ** (p / 2); a[0, 0] = 0; o = np.fft.irfft2(f * a, (h, w)); return (o / o.std()).astype(np.float32)
def rgba(c, a=1.): c = np.clip(c, 0, 1); a = np.broadcast_to(np.asarray(a, np.float32), c.shape[:2]); return (np.dstack([c, a]) * 255 + .5).astype(np.uint8)
def lerp(a, b, t): return a + (b - a) * t[..., None]

def birch(w=4096, h=2048, seed=1, tone=1.):        # 102.4 x 51.2 cm
    y = np.arange(h)[:, None] / h; warp = fnoise(h, w, 260, 1500, seed) * .035 + fnoise(h, w, 60, 500, seed + 1) * .006; ph = (y + warp) * 2 * np.pi; ring = np.sin(ph * 26 + 2.2 * np.sin(ph * 5)) * .5 + .5; ring = ring ** 1.8
    fib = fnoise(h, w, 2.2, 260, seed + 2); fib2 = fnoise(h, w, 1.1, 60, seed + 3); cloud = fnoise(h, w, 180, 700, seed + 4); pore = (fnoise(h, w, 1.3, 26, seed + 5) > 2.35).astype(np.float32); pore = np.maximum(pore, np.roll(pore, 1, 1) * .8)
    k = .16 * ring + .055 * fib + .035 * fib2 + .06 * cloud + .22 * pore; k = np.clip(k + .10, 0, 1); a, b = np.array([.915, .795, .630]) * tone, np.array([.700, .520, .345]) * tone; return rgba(lerp(a, b, k), .72 + .16 * np.clip(-fib * .5 + .5, 0, 1))
def grain(w=2048, h=1024, seed=11):                # 塗った木: ほぼ白、かすかな木目
    fib = fnoise(h, w, 2.4, 240, seed); fib2 = fnoise(h, w, 1.2, 50, seed + 1); cl = fnoise(h, w, 120, 300, seed + 2); g = np.clip(.955 + .018 * fib + .012 * fib2 + .015 * cl, 0, 1); return rgba(np.dstack([g] * 3), np.clip(.8 + .1 * fib, .4, 1))
def ply(w=1024, h=128, seed=21):                   # 断面: 5枚の板の層（v=厚み 1周期）
    y = (np.arange(h) + .5) / h; wv = fnoise(h, w, 30, 260, seed) * .010; v = (y[:, None] + wv) % 1; lay = (np.floor(v * 7) % 2); e = np.abs((v * 7) % 1 - .5) * 2; fib = fnoise(h, w, 2, 40, seed + 1); pts = fnoise(h, w, 1.4, 1.6, seed + 2); a, b = np.array([.90, .775, .600]), np.array([.660, .475, .305]); k = lay * .75 + .05 * fib + .10 * pts * lay + .35 * (e > .90); return rgba(lerp(a, b, np.clip(k, 0, 1)), .5)
def plaster(n=2048, seed=31):                      # 90 x 90 cm の漆喰: 色と凹凸
    a = fnoise(n, n, 300, 300, seed); b = fnoise(n, n, 24, 30, seed + 1, 2.4); c = fnoise(n, n, 5, 5, seed + 2); tr = fnoise(n, n, 10, 130, seed + 3); hgt = .55 * b + .18 * c + .34 * tr
    g = 1 + .010 * a + .012 * b + .006 * c; base = np.array([.905, .885, .850]); col = rgba(base * g[..., None], .3); dx = np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1); dy = np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0); s = 2.2; nm = np.dstack([np.clip(-dx * s * .5 + .5, 0, 1), np.clip(-dy * s * .5 + .5, 0, 1), np.ones((n, n))]); return col, rgba(nm)
def felt(n=1024, seed=41): a = fnoise(n, n, 2, 2.4, seed); b = fnoise(n, n, 9, 9, seed + 1); g = np.clip(.88 + .06 * a + .035 * b, 0, 1); return rgba(np.dstack([g] * 3), .2)
def desk(w=4096, h=2048, seed=51):                 # 机: 明るいオークの長い板
    y = np.arange(h) / h; n = 5; bi = np.floor(y * n).astype(int); sh = np.random.default_rng(seed).uniform(-1, 1, n)[bi][:, None]; warp = fnoise(h, w, 120, 1700, seed) * .030; ph = (y[:, None] + warp + sh * .3) * 2 * np.pi; ring = (np.sin(ph * 38 + 2.5 * np.sin(ph * 7)) * .5 + .5) ** 1.6; fib = fnoise(h, w, 1.8, 200, seed + 1); pore = (fnoise(h, w, 1.2, 34, seed + 2) > 1.7).astype(np.float32)
    k = np.clip(.12 + .20 * ring + .06 * fib + .20 * pore + .09 * sh, 0, 1); gap = np.abs(y * n - np.round(y * n)) * h / n < 1.6; k = np.where(gap[:, None], 1.6, k); a, b = np.array([.80, .665, .50]), np.array([.56, .405, .265]); return rgba(np.clip(lerp(a, b, k), 0, 1), .75)
def gobo(n=1024, seed=61):
    """窓の桟と、葉の影。R=窓, G,B=葉（ゆれる2枚）"""
    im = Image.new('L', (n, n), 0); d = ImageDraw.Draw(im); m = n * .055; cols, rows = 3, 4; W = (n - 2 * m) / cols; H = (n - 2 * m) / rows; g = n * .016
    for i in range(cols):
        for j in range(rows): d.rectangle([m + i * W + g, m + j * H + g, m + (i + 1) * W - g, m + (j + 1) * H - g], fill=255)
    win = np.asarray(im.filter(ImageFilter.GaussianBlur(n * .0038)), np.float32) / 255; r = np.random.default_rng(seed)
    def leaves(cx, cy, k, rad, sz, blur, lo, a0, sp):
        im = Image.new('L', (n, n), 255); d = ImageDraw.Draw(im)
        for b in range(k):
            a = a0 + r.uniform(-sp, sp); L = rad * r.uniform(.45, 1.1); x, y = cx + r.uniform(-.05, .05) * n, cy + r.uniform(-.05, .05) * n; nn = max(3, int(L / (sz * .42))); cv = r.uniform(-1.1, 1.1); sd = 1
            for i in range(nn):
                a += cv / nn + r.uniform(-.12, .12); x2, y2 = x + np.cos(a) * L / nn, y + np.sin(a) * L / nn; d.line([x, y, x2, y2], fill=0, width=max(1, int(n * .0020))); x, y = x2, y2; sd = -sd; s = sz * (1.05 - .45 * i / nn) * r.uniform(.65, 1.25); t = a + sd * r.uniform(.35, 1.25); wd = r.uniform(.20, .34); u = np.linspace(0, 1, 16); w = np.sin(np.pi * u ** .75) * s * wd; bend = r.uniform(-.25, .25)
                px = x + np.cos(t) * u * s - np.sin(t) * bend * s * u ** 2; py = y + np.sin(t) * u * s + np.cos(t) * bend * s * u ** 2; q = [(X - np.sin(t) * w_, Y + np.cos(t) * w_) for X, Y, w_ in zip(px, py, w)] + [(X + np.sin(t) * w_, Y - np.cos(t) * w_) for X, Y, w_ in list(zip(px, py, w))[::-1]]; d.polygon(q, fill=0)
        a = np.asarray(im.filter(ImageFilter.GaussianBlur(n * blur)), np.float32) / 255; return lo + (1 - lo) * a
    g1 = leaves(n * 1.0, n * .06, 10, n * .50, n * .072, .0040, .18, 2.6, .9) * leaves(n * .0, n * .62, 7, n * .30, n * .064, .0055, .28, -.2, .9); g2 = leaves(n * .97, n * .98, 8, n * .36, n * .066, .0060, .26, -2.3, .8)
    return rgba(np.dstack([win, g1, g2])[::-1])
def blue(n=128, seed=3, it=24):
    """となり同士が似ない乱数（青色雑音）: 高い周波数だけ残して順位づけ、を繰り返す"""
    r = np.random.default_rng(seed); a = r.random((n, n)); fy = np.fft.fftfreq(n)[:, None]; fx = np.fft.rfftfreq(n)[None]; q = np.sqrt(fx ** 2 + fy ** 2); f = 1 - np.exp(-(q / .30) ** 2 * 1.6)
    for _ in range(it): b = np.fft.irfft2(np.fft.rfft2(a) * f, (n, n)); o = np.empty(n * n); o[np.argsort(b.ravel())] = (np.arange(n * n) + .5) / (n * n); a = o.reshape(n, n)
    return (a * 256).astype(np.uint8)
def skin(txt='5.6', n=512, name='MPLUSRounded1c-900'):
    im = Image.new('L', (n, n), 0); d = ImageDraw.Draw(im); f = ImageFont.truetype(f'{FD}/{name}.ttf', int(n * .50)); b = d.textbbox((0, 0), txt, font=f); d.text((n / 2 - (b[0] + b[2]) / 2, n / 2 - (b[1] + b[3]) / 2), txt, fill=255, font=f); return np.asarray(im)
def code(files, cols=92, lines=420, cw=20, lh=42, seed=7, hl=None):
    """このフィルム自身のソースコードを、投影用の1枚の長い画像にする"""
    src = []
    for f in files: src += [f'// ===== {os.path.basename(f)} ====='] + open(f, encoding='utf8').read().split('\n')
    out = []
    for s in src:
        s = s.rstrip().replace('\t', '  '); 
        if not s: continue
        while len(s) > cols: out.append(s[:cols]); s = '    ' + s[cols:]
        out.append(s)
    return out[:lines], len(out)
