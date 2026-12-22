"""文字を形にする（フォントの輪郭 → 多角形）。"""
import os, numpy as np
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
from shapely import affinity
FD = os.environ.get('OM_FONTS', os.path.dirname(os.path.abspath(__file__)) + '/../fonts')
_f = {}
def font(name):
    if name not in _f: f = TTFont(f'{FD}/{name}.ttf'); _f[name] = (f, f.getGlyphSet(), f.getBestCmap(), f['head'].unitsPerEm)
    return _f[name]
_g = {}
def glyph(name, ch, n=9):
    """1文字の輪郭（1em=1.0）と送り幅"""
    if (name, ch) in _g: return _g[name, ch]
    f, gs, cm, em = font(name); gn = cm[ord(ch)]; pen = DecomposingRecordingPen(gs); gs[gn].draw(pen); rings = []; cur = []; t = np.linspace(0, 1, n + 1)[1:, None]
    for op, a in pen.value:
        a = [np.array(p, float) if p is not None else None for p in a]
        if op == 'moveTo': cur = [a[0]]
        elif op == 'lineTo': cur.append(a[0])
        elif op == 'curveTo': p0 = cur[-1]; cur += list((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * a[0] + 3 * (1 - t) * t ** 2 * a[1] + t ** 3 * a[2])
        elif op == 'qCurveTo':
            if a[-1] is None: a = a[:-1]; cur = [(a[-1] + a[0]) / 2]; a = a + [cur[0]]      # 通過点のない閉曲線
            for i in range(len(a) - 1):
                p0 = cur[-1]; c = a[i]; e = a[i + 1] if i == len(a) - 2 else (a[i] + a[i + 1]) / 2; cur += list((1 - t) ** 2 * p0 + 2 * (1 - t) * t * c + t ** 2 * e)
        elif op in ('closePath', 'endPath'):
            if len(cur) > 2: rings.append(np.array(cur) / em)
            cur = []
    # 向きつき面積で、外側と穴を合成（非ゼロ規則）
    g = Polygon(); rs = sorted(rings, key=lambda r: -abs(Polygon(r).area)); sa = lambda r: np.sum(r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1]); s0 = np.sign(sa(rs[0])) if rs else 1
    for r in rs:
        p = Polygon(r).buffer(0); g = g.union(p) if np.sign(sa(r)) == s0 else g.difference(p)
    _g[name, ch] = (g.simplify(.0006), gs[gn].width / em); return _g[name, ch]
def layout(s, size, name='MPLUSRounded1c-800', track=0., prop=None):
    """[(文字, 形, x)…] と全体の幅。原点=1文字目の左・ベースライン"""
    x = 0; out = []
    for i, ch in enumerate(s):
        if ch == ' ': x += size * .3; continue
        g, w = glyph(name, ch); 
        if prop and ch in prop: w0 = w; w = prop[ch]; g = affinity.translate(g, (w - w0) / 2, 0)
        out.append((ch, affinity.translate(affinity.scale(g, size, size, origin=(0, 0)), x, 0), x)); x += (w + track) * size
    return out, x - track * size
def shape(s, size, name='MPLUSRounded1c-800', track=0., prop=None, center=True):
    l, w = layout(s, size, name, track, prop); g = unary_union([p for _, p, _ in l]); return affinity.translate(g, -w / 2, 0) if center else g
