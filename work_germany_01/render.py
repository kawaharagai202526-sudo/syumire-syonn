#!/usr/bin/env python3
"""疑似3D（透視投影）で描く解説動画レンダラ（WW2ドイツ 第1回：ナチ党政権成立・ヒトラー首相就任）。
work_germany_33/render.py の仕組み（Cam・poly_clip・line_clip・fit_font・字幕・次回予告）を流用し、
内容は第1回専用（国内略図、名札、棒グラフ、内閣の丸の図、国会解散、次回予告）に作り直したもの。写真なし。
usage: render.py lines.json timings.json out.mp4 voice.wav [--frames a:b] [--png t1,t2,...]
"""
import sys, json, math, subprocess, os, wave, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops

W, H, FPS = 1080, 1920, 30
FONT = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
_fc = {}
def F(sz):
    if sz not in _fc: _fc[sz] = ImageFont.truetype(FONT, sz)
    return _fc[sz]

# ---------- 色（開戦前の国内略図なので陣営の色分けは使わない。ナチスのシンボル・国旗は描かない） ----------
SEA_TOP, SEA_BOT = (12, 28, 52), (22, 70, 96)
PLATE, GRID = (34, 46, 64), (50, 64, 86)
G_TOP, G_SIDE, G_LINE = (112, 120, 104), (62, 68, 58), (238, 234, 214)
GOLD = (255, 214, 102)
PRES, CHAN, NAZI, CONS, DIET = (140, 196, 244), (255, 214, 102), (160, 166, 178), (238, 236, 224), (168, 214, 170)
BAR1, BAR2 = (176, 182, 192), (118, 124, 136)        # 棒グラフ（グレー系のみ）
TOK_W, TOK_G = (236, 234, 222), (146, 152, 166)      # 内閣の丸：保守派＝白っぽい中立色、ナチ党＝灰
def mix(a, b, t): return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def lerp(a, b, t): return a + (b - a) * t
def ramp(t, a, b): return sm((t - a) / max(1e-6, b - a))
def win(t, a, b, fin=0.3, fout=0.3): return ramp(t, a, a + fin) * (1 - ramp(t, b - fout, b))

# ---------- 地図データ（経度,緯度）→ 地図座標（ベルリンが原点。東西は緯度52.5°付近の縮尺で縮める） ----------
BLN = (13.40, 52.52)
def M(lon, lat): return ((lon - BLN[0]) * 0.62, lat - BLN[1])
def MP(pts): return [M(*p) for p in pts]

# ドイツ国の国境（1933年1月ごろ・略図）。ザール地方（国際連盟の管理）・ダンツィヒ（自由都市）・メーメル地方は国境の外に置く。
# 東プロイセンはポーランド回廊で本土と切り離されている。
MAIN = MP([
 (8.67,54.90),(9.35,54.83),(9.95,54.81),(10.05,54.62),(10.2,54.45),(10.8,54.35),(11.0,54.15),(10.88,53.95),(11.4,53.98),
 (11.5,54.05),(12.1,54.18),(12.55,54.42),(13.0,54.42),(13.4,54.68),(13.8,54.4),(14.0,54.05),(14.3,53.93),(14.9,54.05),
 (15.57,54.18),(16.4,54.45),(16.85,54.58),(17.55,54.75),(17.95,54.77),
 (17.7,54.5),(17.45,54.2),(17.35,53.85),(17.4,53.6),(17.1,53.35),(16.95,53.1),(16.6,52.85),(16.1,52.55),(15.95,52.25),
 (16.15,51.85),(16.6,51.65),(17.2,51.5),(17.8,51.3),(18.2,51.0),(18.5,50.85),(18.75,50.6),(18.95,50.45),(18.85,50.28),
 (18.5,50.12),(18.1,49.97),(17.7,50.1),(17.4,50.22),(16.95,50.2),(16.6,50.1),(16.45,50.35),(16.15,50.5),(15.9,50.72),
 (15.4,50.8),(15.0,50.9),(14.7,50.85),(14.3,50.95),(13.9,50.85),(13.4,50.7),(12.9,50.45),(12.45,50.4),(12.2,50.28),
 (12.15,50.1),(12.35,49.95),(12.6,49.6),(12.95,49.3),(13.35,48.95),(13.8,48.75),(13.47,48.57),(13.0,48.2),(12.85,47.95),
 (13.05,47.7),(12.45,47.65),(12.1,47.62),(11.5,47.55),(10.95,47.4),(10.3,47.4),(10.0,47.5),(9.68,47.55),(9.17,47.66),
 (8.8,47.72),(8.45,47.6),(8.2,47.62),(7.6,47.57),(7.58,48.03),(7.8,48.57),(8.18,48.97),(7.95,49.04),(7.6,49.08),
 (7.4,49.12),(7.35,49.35),(7.12,49.6),(6.8,49.65),(6.45,49.55),(6.5,49.8),(6.2,50.1),(6.35,50.4),(6.0,50.75),(6.05,50.98),
 (6.2,51.2),(6.2,51.4),(5.95,51.8),(6.5,51.85),(6.85,52.05),(7.0,52.3),(7.05,52.6),(7.2,52.95),(7.2,53.3),(7.7,53.65),
 (8.15,53.52),(8.55,53.6),(8.7,53.87),(8.85,54.0),(8.65,54.3),(9.0,54.47),(8.7,54.65)])
EPRU = MP([(19.3,54.2),(19.8,54.45),(19.95,54.88),(20.5,54.97),(21.0,55.2),(21.15,55.28),(21.5,55.13),(21.9,55.07),(22.4,54.99),
 (22.8,54.88),(22.8,54.35),(22.8,54.1),(22.6,53.9),(22.5,53.7),(22.0,53.5),(21.4,53.35),(20.6,53.3),(20.2,53.38),(19.7,53.45),
 (19.1,53.5),(19.0,53.8),(19.2,54.05)])
BERLIN = M(*BLN)
WIL = (0.13, -0.07)          # ヴィルヘルム通り（大統領官邸・首相官邸）：ベルリン市内の位置は略図（実際より離して描く）
REI = (-0.13, 0.07)          # 国会議事堂
GER_C = M(10.6, 51.0)
PLATE_PTS = [(-40, -40), (40, -40), (40, 40), (-40, 40)]

# ---------- カメラ ----------
FPX = 1000.0
class Cam:
    def __init__(s, tx, ty, d, el, cy=None):
        s.tx, s.ty, s.d, s.el = tx, ty, d, el
        e = math.radians(el); s.c, s.s = math.cos(e), math.sin(e)
        s.C = (tx, ty - d * s.c, d * s.s); s.cy = H * 0.46 if cy is None else cy
    def p(s, x, y, z=0.0):
        vx, vy, vz = x - s.C[0], y - s.C[1], z - s.C[2]
        yc = vy * s.s + vz * s.c; zc = vy * s.c - vz * s.s
        if zc < 0.04: return None
        return (W / 2 + FPX * vx / zc, s.cy - FPX * yc / zc, zc)

def poly_clip(cam, pts, z=0.0, near=0.04):
    """カメラの手前側（近接面）で多角形を切り取ってから投影する（ズームしても地面が消えない）"""
    cs = []
    for x, y in pts:
        vx, vy, vz = x - cam.C[0], y - cam.C[1], z - cam.C[2]
        cs.append((vx, vy * cam.s + vz * cam.c, vy * cam.c - vz * cam.s))
    out = []; n = len(cs)
    for i in range(n):
        a, b = cs[i], cs[(i + 1) % n]; ain, bin_ = a[2] >= near, b[2] >= near
        if ain: out.append(a)
        if ain != bin_:
            u = (near - a[2]) / (b[2] - a[2]); out.append(tuple(a[k] + (b[k] - a[k]) * u for k in range(3)))
    if len(out) < 3: return None
    return [(W / 2 + FPX * vx / zc, cam.cy - FPX * yc / zc) for vx, yc, zc in out]

def line_clip(cam, pts, z=0.0, near=0.04):
    """折れ線をカメラの近接面で切り取って投影する（カメラの後ろに回った部分だけを捨て、途切れさせない）"""
    cs = []
    for x, y in pts:
        vx, vy, vz = x - cam.C[0], y - cam.C[1], z - cam.C[2]
        cs.append((vx, vy * cam.s + vz * cam.c, vy * cam.c - vz * cam.s))
    runs, cur = [], []
    def prj(c): return (W / 2 + FPX * c[0] / c[2], cam.cy - FPX * c[1] / c[2])
    for a, b in zip(cs, cs[1:]):
        ain, bin_ = a[2] >= near, b[2] >= near
        if not ain and not bin_:
            if len(cur) > 1: runs.append(cur)
            cur = []; continue
        if ain != bin_:
            u = (near - a[2]) / (b[2] - a[2]); c = tuple(a[k] + (b[k] - a[k]) * u for k in range(3))
        if ain:
            if not cur: cur.append(prj(a))
            cur.append(prj(b) if bin_ else prj(c))
            if not bin_:
                runs.append(cur); cur = []
        else:
            cur = [prj(c), prj(b)]
    if len(cur) > 1: runs.append(cur)
    return runs

def box_faces(cx, cy, cz, l, w, h, hd):
    ch, sh = math.cos(hd), math.sin(hd)
    def v(dx, dy, dz): return (cx + dx*ch - dy*sh, cy + dx*sh + dy*ch, cz + dz)
    hl, hw = l/2, w/2
    P = [v(-hl,-hw,0), v(hl,-hw,0), v(hl,hw,0), v(-hl,hw,0), v(-hl,-hw,h), v(hl,-hw,h), v(hl,hw,h), v(-hl,hw,h)]
    idx = [(0,1,2,3),(4,5,6,7),(0,1,5,4),(2,3,7,6),(1,2,6,5),(3,0,4,7)]
    return [[P[i] for i in f] for f in idx]

LIGHT = np.array([-0.4, -0.5, 0.8]); LIGHT /= np.linalg.norm(LIGHT)
def shade(face):
    a, b, c = np.array(face[0]), np.array(face[1]), np.array(face[2])
    n = np.cross(b - a, c - a); nn = np.linalg.norm(n)
    if nn == 0: return 0.6
    n /= nn
    return 0.5 + 0.5 * abs(float(n @ LIGHT))

def draw_box(dr, cam, cx, cy, cz, l, w, h, color, hd=0.0, fillalpha=None):
    items = []
    for f in box_faces(cx, cy, cz, l, w, h, hd):
        pr = [cam.p(*q) for q in f]
        if any(q is None for q in pr): continue
        items.append((sum(q[2] for q in pr) / 4, [(q[0], q[1]) for q in pr], shade(f)))
    items.sort(key=lambda t: -t[0])
    for _, pts, shd in items:
        c = tuple(min(255, int(color[i] * (0.45 + 0.75 * shd))) for i in range(3))
        if fillalpha is not None: c = c + (fillalpha,)
        dr.polygon(pts, fill=c, outline=mix(c[:3], (0, 0, 0), 0.5) + ((fillalpha,) if fillalpha is not None else ()))

def fit_font(s, size, maxw, lo=22):
    mdr = ImageDraw.Draw(Image.new('RGB', (4, 4)))
    while size > lo and mdr.textlength(s, font=F(size)) > maxw: size -= 2
    return size

def text(dr, xy, s, size, fill=(255, 255, 255), stroke=(8, 14, 26), sw=4, anchor='mm'):
    dr.text(xy, s, font=F(size), fill=fill, stroke_width=sw, stroke_fill=stroke, anchor=anchor)

def chip(dr, xy, s, size, color, anchor='mm', alpha=255):
    f = F(size); bb = dr.textbbox(xy, s, font=f, anchor=anchor)
    pad = 12
    dr.rounded_rectangle((bb[0]-pad, bb[1]-pad//2-2, bb[2]+pad, bb[3]+pad//2+2), 12, fill=(10, 20, 36, 255), outline=tuple(color) + (255,), width=3)
    dr.text(xy, s, font=f, fill=(255, 255, 255, 255), anchor=anchor)
    return (bb[0]-pad, bb[1]-pad//2-2, bb[2]+pad, bb[3]+pad//2+2)

def new_layer(): 
    l = Image.new('RGBA', (W, H), (0, 0, 0, 0)); return l, ImageDraw.Draw(l)

def commit(img, layer, a=1.0, mask=None):
    if a <= 0.004: return img
    al = layer.getchannel('A')
    if mask is not None: al = ImageChops.multiply(al, mask)
    if a < 0.999: al = al.point(lambda v: int(v * a))
    layer.putalpha(al)
    return Image.alpha_composite(img, layer)

def arrow2d(dr, p0, p1, col, prog, width=9, head=28):
    if prog <= 0.01: return
    x0, y0 = p0; x1, y1 = p1
    L = math.hypot(x1 - x0, y1 - y0); ang = math.atan2(y1 - y0, x1 - x0)
    lc = L * prog; xe, ye = x0 + math.cos(ang) * lc, y0 + math.sin(ang) * lc
    body = max(0.0, lc - head * 0.6)
    xb, yb = x0 + math.cos(ang) * body, y0 + math.sin(ang) * body
    dr.line([p0, (xb, yb)], fill=(18, 22, 30, 255), width=width + 6); dr.line([p0, (xb, yb)], fill=tuple(col) + (255,), width=width)
    if lc > head:
        r = head
        pts = [(xe, ye), (xe - r * math.cos(ang) + r * 0.55 * math.sin(ang), ye - r * math.sin(ang) - r * 0.55 * math.cos(ang)),
               (xe - r * math.cos(ang) - r * 0.55 * math.sin(ang), ye - r * math.sin(ang) + r * 0.55 * math.cos(ang))]
        dr.polygon(pts, fill=tuple(col) + (255,), outline=(18, 22, 30, 255))

# ---------- 地図の描画 ----------
def draw_slab(dr, cam, pts, z1=0.07, lw=3):
    n = len(pts); quads = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        P = [cam.p(a[0], a[1], 0.0), cam.p(b[0], b[1], 0.0), cam.p(b[0], b[1], z1), cam.p(a[0], a[1], z1)]
        if any(p is None for p in P): continue
        quads.append((sum(p[2] for p in P) / 4, [(p[0], p[1]) for p in P]))
    quads.sort(key=lambda q: -q[0])
    for _, q in quads: dr.polygon(q, fill=G_SIDE)
    tp = poly_clip(cam, pts, z1)
    if tp: dr.polygon(tp, fill=G_TOP)
    for run in line_clip(cam, pts + [pts[0]], z1 + 0.002):
        dr.line(run, fill=(14, 20, 30), width=lw + 3, joint='curve'); dr.line(run, fill=G_LINE, width=lw, joint='curve')

def germany_mask(cam, z1=0.07):
    m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
    for pts in (MAIN, EPRU):
        tp = poly_clip(cam, pts, z1)
        if tp: d.polygon(tp, fill=255)
    return m

CITY_BLOCKS = []
_rnd = random.Random(7)
for _i in range(70):
    a = _rnd.uniform(0, 2 * math.pi); r = 0.95 * math.sqrt(_rnd.random())
    x, y = r * math.cos(a), r * math.sin(a)
    if math.hypot(x - WIL[0], y - WIL[1]) < 0.22 or math.hypot(x - REI[0], y - REI[1]) < 0.22 or math.hypot(x, y) < 0.12: continue
    CITY_BLOCKS.append((x, y, _rnd.uniform(0.05, 0.10), _rnd.uniform(0.05, 0.09), _rnd.uniform(0.02, 0.06)))
CITY_BLOCKS.sort(key=lambda b: -b[1])

def draw_map(img, cam):
    dr = ImageDraw.Draw(img)
    tp = poly_clip(cam, PLATE_PTS, 0.0)
    if tp: dr.polygon(tp, fill=PLATE)
    for lon in range(-2, 36, 2):                                  # 経緯線（2度ごと）
        for run in line_clip(cam, [M(lon, 36), M(lon, 70)], 0.002): dr.line(run, fill=GRID, width=1)
    for lat in range(36, 70, 2):
        for run in line_clip(cam, [M(-10, lat), M(40, lat)], 0.002): dr.line(run, fill=GRID, width=1)
    lw = int(max(3, min(6, 30 / cam.d + 1.5)))
    draw_slab(dr, cam, MAIN, 0.07, lw); draw_slab(dr, cam, EPRU, 0.07, lw)
    # ベルリン市街（拡大したとき）
    k = sm((8.0 - cam.d) / 3.0)
    if k > 0.02:
        ring = [(0.95 * math.cos(a / 40 * 2 * math.pi), 0.95 * math.sin(a / 40 * 2 * math.pi)) for a in range(40)]
        q = poly_clip(cam, ring, 0.075)
        if q: dr.polygon(q, fill=mix(G_TOP, (92, 100, 112), k), outline=mix(G_TOP, G_LINE, 0.4 * k))
        for x, y, w, d, h in CITY_BLOCKS:
            draw_box(dr, cam, x, y, 0.075, w, d, h, mix(G_TOP, (150, 158, 170), k))
    return dr

def draw_icons(dr, cam, show_rei=True, show_wil=True):
    """ヴィルヘルム通りの官邸と国会議事堂の簡単な立体アイコン（画面上の大きさがほぼ一定になるよう、カメラ距離に比例させる）"""
    u = cam.d * 0.034
    if show_wil:
        draw_box(dr, cam, WIL[0] - 0.4 * u, WIL[1], 0.075, 1.0 * u, 0.7 * u, 0.55 * u, (190, 198, 212))
        draw_box(dr, cam, WIL[0] + 0.7 * u, WIL[1] + 0.1 * u, 0.075, 0.8 * u, 0.6 * u, 0.42 * u, (170, 180, 196))
    if show_rei:
        draw_box(dr, cam, REI[0], REI[1], 0.075, 1.7 * u, 0.9 * u, 0.5 * u, (206, 200, 186))
        draw_box(dr, cam, REI[0], REI[1], 0.075 + 0.5 * u, 0.7 * u, 0.5 * u, 0.4 * u, (214, 208, 194))

# ---------- シナリオ・時間 ----------
class Scenario:
    def __init__(s, lines, timings):
        s.lines = {l['id']: l for l in lines}
        s.roles = {}
        s.tm = {t['id']: t for t in timings['lines']}
        s.total = timings['total_sec'] + 0.6
    def _i(s, i): return s.roles[i] if isinstance(i, str) else i
    def S(s, i): return s.tm[s._i(i)]['start']
    def E(s, i): return s.tm[s._i(i)]['end']

def load_env(path):
    w = wave.open(path); sr = w.getframerate(); n = w.getnframes(); ch = w.getnchannels()
    a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float64)
    if ch > 1: a = a.reshape(-1, ch).mean(1)
    hop = int(sr * 0.01); m = len(a) // hop
    env = np.abs(a[:m * hop]).reshape(m, hop).mean(1)
    return env

def silences(env, a, b, thr_ratio=0.03, minlen=0.08):
    thr = env.max() * thr_ratio; out = []; st = None
    for i in range(int(a / 0.01), min(len(env), int(b / 0.01))):
        if env[i] < thr:
            if st is None: st = i
        else:
            if st is not None and (i - st) * 0.01 >= minlen: out.append([st * 0.01, i * 0.01])
            st = None
    merged = []
    for s_, e_ in out:                           # 0.2秒以内に続く無音は1つにまとめる
        if merged and s_ - merged[-1][1] < 0.2: merged[-1][1] = e_
        else: merged.append([s_, e_])
    return merged

def build_screens(sc, timeline, env):
    """字幕の画面（timeline.json の subtitle_screens）の開始・終了時刻。画面の切れ目は、読み上げの息継ぎ（無音）に合わせる"""
    sc.screens = {}
    by_id = {s['id']: s for s in timeline['scenes']}
    for i in sc.lines:
        rows_list = by_id[i]['subtitle_screens'] if i in by_id else [sc.lines[i]['display']]
        n = len(rows_list); a0 = sc.S(i) - 0.05; b0 = sc.E(i) + 0.3
        wts = [sum(len(r) for r in rows) for rows in rows_list]; tot = sum(wts)
        starts = [a0]
        if n > 1:
            sil = silences(env, sc.S(i) + 0.4, sc.E(i) - 0.4) if env is not None else []
            acc = 0
            for k in range(n - 1):
                acc += wts[k]; target = sc.S(i) + acc / tot * (sc.E(i) - sc.S(i))
                best = None
                for s_, e_ in sil:
                    c = (s_ + e_) / 2; cost = abs(c - target) - 3 * (e_ - s_)
                    if c > starts[-1] + 0.8 and abs(c - target) < 0.3 * (sc.E(i) - sc.S(i)) and (best is None or cost < best[0]): best = (cost, c)
                starts.append(best[1] if best else target)
        ends = starts[1:] + [b0]
        sc.screens[i] = [(a, b, rows) for a, b, rows in zip(starts, ends, rows_list)]
    def scr_start(i, k): return sc.screens[i][k][0]
    sc.ss = scr_start

# ---------- カメラ ----------
OV = (0.50, -1.05, 11.0, 62, 830)          # ドイツ全体
def cam_keys(sc):
    S, E, ss = sc.S, sc.E, sc.ss
    BE = (0.0, 0.0, 3.2, 56, 960)
    return [
        (0.0, (0.50, -1.30, 14.0, 79, 830)),
        (S(1) + 0.2, (0.50, -1.30, 14.0, 79, 830)),
        (E(1) + 0.3, OV),
        (ss(2, 1), OV),
        (ss(2, 1) + 1.9, BE),
        (E(3), (0.0, 0.0, 3.0, 56, 960)),
        (E(4), (0.0, 0.0, 2.9, 56, 960)),
        (S(6), (0.0, 0.0, 2.9, 56, 980)),
        (E(6) - 1.0, (0.0, 0.0, 2.4, 54, 1060)),
        (S(7), (0.0, 0.0, 2.4, 54, 1060)),
        (E(7) + 0.1, (0.0, 0.0, 2.4, 54, 1060)),
        (S(8) + 0.5, (OV[0], OV[1], OV[2], OV[3], 600)),
        (sc.total, (OV[0], OV[1], OV[2], OV[3], 600)),
    ]

def camera(sc, t):
    ks = [sc._ck[0]]
    for tt, v in sc._ck[1:]: ks.append((max(tt, ks[-1][0] + 0.01), v))
    if t <= ks[0][0]: return Cam(*ks[0][1])
    for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
        if t <= t1:
            u = sm((t - t0) / (t1 - t0))
            return Cam(*[lerp(v0[k], v1[k], u) for k in range(5)])
    return Cam(*ks[-1][1])

# ---------- 地図に載せるもの ----------
def label_far(img, sc, t, cam):
    """ドイツ国・東プロイセン・ベルリンのラベル"""
    lay, d = new_layer()
    a_ger = win(t, 0.5, 7.5, 0.5, 0.5)
    if a_ger > 0.01:
        q = cam.p(*GER_C, 0.1)
        if q: text(d, (q[0], q[1]), 'ドイツ国', 54, (255, 255, 255), sw=5)
        q = cam.p(*M(20.9, 52.75), 0.1)                      # 輪郭から離して、島の南の海側に置く
        if q: text(d, (q[0], q[1]), '東プロイセン', 28, (225, 232, 240), sw=3)
    img = commit(img, lay, a_ger)
    lay, d = new_layer()
    q = cam.p(BERLIN[0], BERLIN[1], 0.1)
    kz = sm((8.0 - cam.d) / 4.0)                 # 拡大するほど、左下へ寄せる
    a_b = ramp(t, 0.6, 1.1) * (1 - ramp(t, sc.S(8) + 0.0, sc.S(8) + 0.5))
    if q and a_b > 0.01:
        r = 8 + 4 * (1 - kz)
        d.ellipse((q[0] - r, q[1] - r, q[0] + r, q[1] + r), fill=(255, 226, 140, 255), outline=(20, 20, 20, 255), width=3)
        chip(d, (q[0] + lerp(0, -96, kz), q[1] + lerp(46, 70, kz)), 'ベルリン', 28, GOLD)
    img = commit(img, lay, a_b)
    return img

def ripples(img, sc, t, cam):
    a = win(t, 7.7, sc.ss(2, 1) + 0.0, 0.4, 0.4)
    if a <= 0.01: return img
    lay, d = new_layer()
    for k in range(3):
        ph = ((t - 7.9) * 0.38 + k / 3.0) % 1.0
        r = 0.25 + ph * 2.9; al = int(235 * (1 - ph) ** 0.9 * ramp(t, 7.8, 8.4))
        pts = [(GER_C[0] + r * math.cos(i / 48 * 2 * math.pi), GER_C[1] + r * math.sin(i / 48 * 2 * math.pi)) for i in range(49)]
        for run in line_clip(cam, pts, 0.09):
            d.line(run, fill=(214, 220, 230, al), width=7, joint='curve')
    img = commit(img, lay, a, mask=germany_mask(cam))
    lay, d = new_layer()
    q = cam.p(GER_C[0], GER_C[1] - 0.35, 0.1)
    if q: chip(d, (q[0], q[1]), '世界恐慌', 34, (214, 220, 230))
    img = commit(img, lay, a * ramp(t, 8.2, 8.7))
    # 1929年10月 ニューヨークで株価暴落
    lay, d = new_layer()
    s_ = '1929年10月 ニューヨークで株価暴落'; fs = fit_font(s_, 36, W - 200)
    d.rounded_rectangle((70, 470, W - 70, 548), 18, fill=(10, 20, 36, 255), outline=(214, 220, 230, 255), width=3)
    d.text((W // 2, 509), s_, font=F(fs), fill=(255, 255, 255, 255), anchor='mm')
    q = cam.p(GER_C[0], GER_C[1] + 0.7, 0.1)
    if q:
        x0, y0 = W // 2, 552; x1, y1 = q[0], q[1] - 40
        L = math.hypot(x1 - x0, y1 - y0); n = int(L // 26)
        for i in range(n):
            u0, u1 = i / n, (i + 0.55) / n
            d.line([(lerp(x0, x1, u0), lerp(y0, y1, u0)), (lerp(x0, x1, u1), lerp(y0, y1, u1))], fill=(214, 220, 230, 255), width=5)
        ang = math.atan2(y1 - y0, x1 - x0); r = 20
        d.polygon([(x1 + r * math.cos(ang), y1 + r * math.sin(ang)), (x1 + r * 0.6 * math.cos(ang + 2.5), y1 + r * 0.6 * math.sin(ang + 2.5)), (x1 + r * 0.6 * math.cos(ang - 2.5), y1 + r * 0.6 * math.sin(ang - 2.5))], fill=(214, 220, 230, 255))
    img = commit(img, lay, a * ramp(t, 7.35, 7.85))
    return img

def plates(img, sc, t, cam):
    """名札（大統領・首相・ナチ党など）と矢印。ベルリンの近接図の上に、画面の座標で置く"""
    S, E, ss = sc.S, sc.E, sc.ss
    bq = cam.p(BERLIN[0], BERLIN[1], 0.1)
    if not bq or cam.d > 4.5: return img
    wq = cam.p(WIL[0], WIL[1], 0.3); rq = cam.p(REI[0], REI[1], 0.3)
    bx, by = bq[0], bq[1]
    yrow = by - 175
    XL, XR, XC = bx - 290, bx + 290, bx
    def leader(d, x, y, tq):
        d.line([(x, y + 28), (tq[0], tq[1] - 4)], fill=(18, 22, 30, 255), width=5); d.line([(x, y + 28), (tq[0], tq[1] - 4)], fill=(230, 226, 205, 255), width=2)
    def sublabel(d, x, y, s, col, size=26):
        d.text((x, y), s, font=F(size), fill=tuple(col) + (255,), anchor='mm', stroke_width=4, stroke_fill=(8, 14, 26, 255))
    # ---- 【2】後半：大統領→首相「支える」 ----
    a = win(t, ss(2, 1) + 1.7, ss(2, 1) + 4.3 - 0.0, 0.4, 0.35) if False else win(t, ss(2, 1) + 1.7, E(2) + 0.25, 0.4, 0.4)
    if a > 0.01:
        lay, d = new_layer()
        leader(d, XL, yrow, wq); leader(d, XR, yrow, wq)
        chip(d, (XL, yrow), '大統領', 34, PRES); chip(d, (XR, yrow), '首相', 34, CHAN)
        pr = ramp(t, ss(2, 1) + 2.3, ss(2, 1) + 3.0)
        arrow2d(d, (XL + 80, yrow), (XR - 70, yrow), PRES, pr)
        if pr > 0.5: sublabel(d, bx, yrow - 50, '支える', PRES, 30)
        chip(d, (bx + 190, by + 70), 'ヴィルヘルム通り', 26, (150, 184, 220))
        img = commit(img, lay, a)
    # ---- 【4】ナチ党→大統領「首相の就任を要求」（矢印は大統領の手前で止める） ----
    a = win(t, S(4) + 0.4, E(4) - 0.05, 0.4, 0.35)
    if a > 0.01:
        lay, d = new_layer()
        leader(d, XL, yrow, bq); leader(d, XR, yrow, wq)
        chip(d, (XL, yrow), 'ナチ党', 34, NAZI); chip(d, (XR, yrow), '大統領', 34, PRES)
        pr = ramp(t, S(4) + 1.0, S(4) + 2.2)
        arrow2d(d, (XL + 85, yrow), (XR - 100, yrow), NAZI, pr)
        if pr > 0.4: sublabel(d, bx, yrow - 54, '首相の就任を要求', (232, 236, 242), 28)
        if t > S(4) + 0.9: sublabel(d, XL, yrow - 52, 'ヒトラー', (232, 236, 242), 26)
        if t > S(4) + 2.4: sublabel(d, XR, yrow - 52, 'ヒンデンブルク', (232, 236, 242), 26)
        img = commit(img, lay, a)
    # ---- 【6】前半：パーペンら→（説得）→大統領→（任命）→首相 ----
    a = win(t, S(6) + 0.5, ss(6, 2) + 0.05, 0.4, 0.2)
    if a > 0.01:
        lay, d = new_layer()
        X1, X2, X3 = bx - 330, bx, bx + 330
        wq2 = wq
        leader(d, X2, yrow, wq2)
        chip(d, (X1, yrow), 'パーペンら', 30, CONS); chip(d, (X2, yrow), '大統領', 34, PRES)
        arrow2d(d, (X1 + 98, yrow), (X2 - 66, yrow), CONS, ramp(t, S(6) + 1.4, S(6) + 2.2))
        if t > S(6) + 1.7: sublabel(d, (X1 + X2) / 2 + 14, yrow - 50, '説得', CONS, 28)
        if t >= ss(6, 1) - 0.1:
            a2 = ramp(t, ss(6, 1) - 0.1, ss(6, 1) + 0.3)
            chip(d, (X3, yrow), '首相', 34, CHAN)
            arrow2d(d, (X2 + 66, yrow), (X3 - 62, yrow), PRES, ramp(t, ss(6, 1) + 0.2, ss(6, 1) + 0.9))
            if t > ss(6, 1) + 0.5: sublabel(d, (X2 + X3) / 2, yrow - 50, '任命（大統領）', PRES, 28)
            if t > ss(6, 1) + 0.5: sublabel(d, X3, yrow + 54, 'ヒトラー（ナチ党）', (232, 236, 242), 28)
        img = commit(img, lay, a)
    # ---- 【7】後半：大統領→国会「解散」 ----
    a = win(t, S(7) + 1.6, E(7) + 0.3, 0.4, 0.3)
    if a > 0.01:
        lay, d = new_layer()
        leader(d, XL, yrow, rq); leader(d, XR, yrow, wq)
        chip(d, (XL, yrow), '国会', 34, DIET); chip(d, (XR, yrow), '大統領', 34, PRES)
        s2 = ss(7, 1)
        pr = ramp(t, s2 - 0.3, s2 + 0.5)
        arrow2d(d, (XR - 80, yrow), (XL + 70, yrow), PRES, pr)
        if pr > 0.5: sublabel(d, bx, yrow - 52, '解散', PRES, 34)
        if t > s2 - 0.1:
            s_ = '2月1日 解散（ヒトラーの要請）'; fs = 32
            bb = d.textbbox((bx, by + 150), s_, font=F(fs), anchor='mm')
            d.rounded_rectangle((bb[0] - 18, bb[1] - 10, bb[2] + 18, bb[3] + 10), 14, fill=(10, 20, 36, 255), outline=GOLD + (255,), width=3)
            d.text((bx, by + 150), s_, font=F(fs), fill=(255, 240, 205, 255), anchor='mm')
        img = commit(img, lay, a)
    return img

def next_marker(img, sc, t, cam):
    """【8】国会議事堂の位置の点滅（次回のテーマ）"""
    a = ramp(t, sc.S(8) + 0.2, sc.S(8) + 0.7)
    if a <= 0.01: return img
    q = cam.p(REI[0], REI[1], 0.1)
    if not q: return img
    lay, d = new_layer()
    pulse = 0.5 + 0.5 * math.sin((t - sc.S(8)) * 2 * math.pi * 1.6)
    r = 22 + 10 * pulse
    d.ellipse((q[0] - r, q[1] - r, q[0] + r, q[1] + r), outline=GOLD + (int(120 + 135 * pulse),), width=6)
    d.ellipse((q[0] - 9, q[1] - 9, q[0] + 9, q[1] + 9), fill=GOLD + (255,), outline=(20, 20, 20, 255), width=2)
    chip(d, (q[0] - 90, q[1] - 70), '国会議事堂', 30, DIET)
    d.line([(q[0] - 40, q[1] - 48), (q[0] - 8, q[1] - 12)], fill=(246, 238, 208, 255), width=3)
    return commit(img, lay, a * (1 - ramp(t, sc.S(8) + 5.9, sc.S(8) + 6.3)))

def legend_layer(alpha):
    lay, dr = new_layer()
    x0, y0 = 50, 1256
    dr.rounded_rectangle((x0, y0, x0 + 600, y0 + 96), 14, fill=(8, 16, 30, 255), outline=(110, 150, 190, 255), width=2)
    yy = y0 + 28
    dr.rectangle((x0 + 18, yy - 13, x0 + 50, yy + 13), fill=G_TOP + (255,), outline=G_LINE + (255,), width=3)
    dr.text((x0 + 66, yy), 'ドイツ国の国境（1933年ごろ・略図）', font=F(27), fill=(255, 255, 255, 255), anchor='lm')
    dr.text((x0 + 18, y0 + 68), 'ベルリン市内の位置は略図です', font=F(25), fill=(205, 218, 232, 255), anchor='lm')
    return lay

# ---------- 3D パネル（棒グラフ・内閣の丸の図） ----------
def panel_bg(img, a, amax=240):
    if a <= 0.004: return img
    lay, d = new_layer(); d.rectangle((0, 0, W, H), fill=(4, 8, 18, int(amax * a)))
    return Image.alpha_composite(img, lay)

GCAM = Cam(0.0, -0.2, 8.0, 66, H * 0.52)
def bx_(v): return -3.0 + v * 0.1                       # 得票率(%) → 横の座標

def bar_chart(dr, cam, prog_july, show_line, prog_nov, t_now, mini=False, show_first=0.0):
    base = [(-3.35, -2.15), (3.35, -2.15), (3.35, 1.95), (-3.35, 1.95)]   # 枠。文字は枠線から離して置く
    q = poly_clip(cam, base, 0.0)
    if q: dr.polygon(q, fill=(16, 26, 44, 255), outline=(110, 150, 190, 255))
    sz = (30, 44, 30, 26, 32) if not mini else (24, 34, 24, 22, 26)   # 行ラベル, 値, 11月ラベル, 目盛り, 第一党
    DK = (18, 26, 42, 255)
    q0 = cam.p(bx_(0), -1.6, 0.0)
    if q0: dr.text((q0[0], q0[1]), '0%', font=F(sz[3]), fill=(200, 212, 228, 255), anchor='mm')
    # 7月の棒
    yc, wd, hh = 0.45, 0.95, 0.42
    v7 = 37.3 * prog_july
    if prog_july > 0.01:
        draw_box(dr, cam, (bx_(0) + bx_(v7)) / 2, yc, 0.0, bx_(v7) - bx_(0), wd, hh, BAR1)
        if prog_july >= 0.995:                       # 棒が伸び切ってから、最終値「37.3%」だけを棒の内側に出す（伸びる途中の値は出さない）
            qt = cam.p(bx_(37.3) - 0.1, yc - wd * 0.15, hh)
            if qt: dr.text((qt[0], qt[1] - 2), '37.3%', font=F(sz[1]), fill=DK, anchor='rm')
    ql = cam.p(bx_(0), yc + wd / 2, hh)
    s_ = 'ナチ党　1932年7月'
    if ql:
        dr.text((ql[0] + 4, ql[1] - 30), s_, font=F(sz[0]), fill=(255, 255, 255, 255), anchor='lm')
        if show_first > 0.5:
            tw = dr.textlength(s_, font=F(sz[0]))
            chip(dr, (ql[0] + 4 + tw + 90, ql[1] - 30), '第一党', sz[4], GOLD)
    # 50%の線（過半数）：床に敷いた帯
    if show_line > 0.01:
        yb0, yb1 = -1.85, 1.2
        yy1 = lerp(yb0, yb1, show_line)
        draw_box(dr, cam, bx_(50), (yb0 + yy1) / 2, 0.0, 0.07, max(0.01, yy1 - yb0), 0.12, GOLD)
        qa = cam.p(bx_(50), 1.55, 0.0)
        if qa and show_line > 0.9:
            s2 = '過半数（50%）'
            bb = dr.textbbox((qa[0], qa[1] + 0), s2, font=F(sz[0]), anchor='mm')
            dr.rounded_rectangle((bb[0] - 12, bb[1] - 8, bb[2] + 12, bb[3] + 8), 12, fill=(10, 20, 36, 255), outline=GOLD + (255,), width=3)
            dr.text((qa[0], qa[1]), s2, font=F(sz[0]), fill=(255, 240, 205, 255), anchor='mm')
    # 11月の棒（小さく）
    if prog_nov > 0.01:
        yc2, wd2, h2 = -0.95, 0.6, 0.26
        v11 = 33.1 * prog_nov
        draw_box(dr, cam, (bx_(0) + bx_(v11)) / 2, yc2, 0.0, bx_(v11) - bx_(0), wd2, h2, BAR2)
        qt = cam.p(bx_(33.1) + 0.2, yc2, h2)         # 数値は最初から「33.1%」で固定（棒の右の外側）
        na = int(255 * ramp(prog_nov, 0.15, 0.6))
        if qt and na > 0: dr.text((qt[0], qt[1]), '33.1%', font=F(sz[2] + 6), fill=(255, 255, 255, na), anchor='lm', stroke_width=3, stroke_fill=(8, 14, 26, na))
        ql = cam.p(bx_(0), yc2 + wd2 / 2, h2)
        if ql: dr.text((ql[0] + 4, ql[1] - 26), 'ナチ党　1932年11月', font=F(sz[2]), fill=(225, 232, 242, 255), anchor='lm')

def graph_panel(img, sc, t):
    S3, E3, ss = sc.S(3), sc.E(3), sc.ss
    bg = ramp(t, S3 - 0.18, S3 + 0.22) * (1 - ramp(t, E3 + 0.7, E3 + 1.05))
    img = panel_bg(img, bg)
    ck = ramp(t, S3 + 0.2, S3 + 0.5) * (1 - ramp(t, E3 + 0.55, E3 + 0.85))
    if ck > 0.01:
        lay, d = new_layer()
        d.text((W // 2, 505), 'ナチ党の得票率（国会選挙）', font=F(42), fill=(255, 255, 255, 255), anchor='mm')
        pj = ramp(t, S3 + 0.6, S3 + 3.2)
        line = ramp(t, ss(3, 1) + 0.15, ss(3, 1) + 0.85)
        pn = ramp(t, ss(3, 1) + 0.85, ss(3, 1) + 1.35)
        bar_chart(d, GCAM, pj, line, pn, t, show_first=ramp(t, S3 + 3.2, S3 + 3.6))
        d.text((W // 2, 1325), '他の党は省略。数字は資料により0.1ポイントほどの差があります。', font=F(fit_font('他の党は省略。数字は資料により0.1ポイントほどの差があります。', 26, W - 100, 20)), fill=(190, 204, 222, 255), anchor='mm')
        img = commit(img, lay, ck)
    return img

# 内閣の丸の図
CCAM = Cam(0.0, 0.0, 7.2, 50, H * 0.51)
TBL = (3.1, 1.75)
def make_tokens():
    """白い丸（保守派・無所属ほか）は8個だけ、大きさは灰と同じ。総数は断定せず、文字で「多数」と添える。"""
    toks = []
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8
        toks.append([2.3 * math.cos(a), 1.3 * math.sin(a)])
    toks += [[-0.6, 0.3], [0.6, 0.3], [0.0, -0.5]]      # 灰の3つ（三角形）
    return toks
TOKS = make_tokens()
GRAY3 = [8, 9, 10]
WHITE_PT = TOKS[4]                                   # 札の引き出し線の先（白い丸のひとつ）
TOKR, TOKH = 0.34, 0.2

def draw_token(dr, cam, x, y, g, top, side):
    r = TOKR * (0.55 + 0.45 * g); h = TOKH * g
    pb = cam.p(x, y, 0.0); pt = cam.p(x, y, h)
    if not pb or not pt or g < 0.03: return
    q1 = cam.p(x + r, y, 0.0); q2 = cam.p(x, y + r, 0.0); q3 = cam.p(x, y - r, 0.0)
    rx = abs(q1[0] - pb[0]); ry = abs(q2[1] - q3[1]) / 2
    rt = rx * pt[2] / pb[2] if False else rx
    ol = mix(top, (0, 0, 0), 0.5)
    dr.ellipse((pb[0] - rx, pb[1] - ry, pb[0] + rx, pb[1] + ry), fill=side + (255,))
    dr.polygon([(pt[0] - rx, pt[1]), (pt[0] + rx, pt[1]), (pb[0] + rx, pb[1]), (pb[0] - rx, pb[1])], fill=side + (255,))
    dr.ellipse((pt[0] - rx, pt[1] - ry, pt[0] + rx, pt[1] + ry), fill=top + (255,), outline=ol + (255,), width=2)

def table_mask(cam):
    m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
    q = poly_clip(cam, [(-TBL[0], -TBL[1]), (TBL[0], -TBL[1]), (TBL[0], TBL[1]), (-TBL[0], TBL[1])], 0.0)
    if q: d.polygon(q, fill=255)
    return m

def cabinet_tokens(img, cam, gscale, white_start, gray_mode, t, gray_t0, a):
    """内閣の机の上に丸を並べる。gray_mode: 'recolor'（白→灰の色替え）／'pop'（灰が順に立ち上がる）"""
    lay, d = new_layer()
    tb = [(-TBL[0], -TBL[1]), (TBL[0], -TBL[1]), (TBL[0], TBL[1]), (-TBL[0], TBL[1])]
    # 机の厚み（手前の面）と天板
    f0, f1 = cam.p(-TBL[0], -TBL[1], 0.0), cam.p(TBL[0], -TBL[1], 0.0)
    g0, g1 = cam.p(-TBL[0], -TBL[1], -0.22), cam.p(TBL[0], -TBL[1], -0.22)
    if f0 and f1 and g0 and g1: d.polygon([f0[:2], f1[:2], g1[:2], g0[:2]], fill=(10, 16, 28, 255), outline=(110, 150, 190, 255))
    q = poly_clip(cam, tb, 0.0)
    if q: d.polygon(q, fill=(24, 36, 58, 255), outline=(150, 184, 220, 255))
    # 丸（奥から手前の順）
    order = sorted(range(len(TOKS)), key=lambda i: -TOKS[i][1])
    for i in order:
        x, y = TOKS[i]
        dist = math.hypot(x, y * 1.3)
        g = ramp(t, white_start + 0.04 * dist + 0.35 * ((i * 37) % 11) / 11.0, white_start + 0.04 * dist + 0.35 * ((i * 37) % 11) / 11.0 + 0.5)
        top, side = TOK_W, mix(TOK_W, (40, 44, 52), 0.55)
        if i in GRAY3:
            k = GRAY3.index(i)
            if gray_mode == 'recolor':
                m_ = ramp(t, gray_t0, gray_t0 + 0.6)
                top, side = mix(TOK_W, TOK_G, m_), mix(mix(TOK_W, TOK_G, m_), (30, 34, 42), 0.5)
            elif gray_mode == 'pop':
                g = ramp(t, gray_t0 + 0.32 * k, gray_t0 + 0.32 * k + 0.45)
                top, side = TOK_G, mix(TOK_G, (30, 34, 42), 0.5)
                if g < 0.99:                                   # 立ち上がる前は白い丸（同じ位置の保守派の丸）が見える
                    gw = ramp(t, white_start + 0.04 * dist, white_start + 0.04 * dist + 0.5)
                    draw_token(d, cam, x, y, gw, TOK_W, mix(TOK_W, (40, 44, 52), 0.55))
                    g = g
        draw_token(d, cam, x, y, g, top, side)
    img_layer = lay
    return img_layer

def cabinet_panel(img, sc, t, which):
    S5, E5, S6, E6, ss = sc.S(5), sc.E(5), sc.S(6), sc.E(6), sc.ss
    if which == 5:
        bg = ramp(t, S5 - 0.2, S5 + 0.2) * (1 - ramp(t, E5 + 0.0, E5 + 0.35))
        ck = ramp(t, S5 + 0.15, S5 + 0.45) * (1 - ramp(t, E5 - 0.25, E5 + 0.05))
        cam = Cam(0.0, 0.0, lerp(9.4, 8.2, ramp(t, S5, E5)), 56, H * 0.51)
    else:
        bg = ramp(t, ss(6, 2) - 0.2, ss(6, 2) + 0.15) * (1 - ramp(t, E6 + 0.15, E6 + 0.5))
        ck = ramp(t, ss(6, 2) + 0.0, ss(6, 2) + 0.3) * (1 - ramp(t, E6 - 0.05, E6 + 0.25))
        cam = Cam(0.0, 0.0, 8.2, 56, H * 0.51)
    img = panel_bg(img, bg)
    if ck <= 0.01: return img
    if which == 5:
        lay = cabinet_tokens(img, cam, 1.0, S5 + 0.5, 'recolor', t, ss(5, 1) + 0.1, ck)
    else:
        lay = cabinet_tokens(img, cam, 1.0, ss(6, 2) - 0.05, 'pop', t, ss(6, 2) + 0.25, ck)
    d = ImageDraw.Draw(lay)
    # 机の外にはみ出した丸を切る（端を枠で切る＝数えられない群れ）
    lay.putalpha(ImageChops.multiply(lay.getchannel('A'), ImageChops.lighter(table_mask(cam), _table_front_mask(cam))))
    d = ImageDraw.Draw(lay)
    d.text((W // 2, 560), '内閣', font=F(54), fill=(255, 255, 255, 255), anchor='mm', stroke_width=4, stroke_fill=(8, 14, 26, 255))
    yb = 1290
    if which == 5:
        a1 = ramp(t, S5 + 1.3, S5 + 1.7); a2 = ramp(t, ss(5, 1) + 0.5, ss(5, 1) + 0.9)
        wt = cam.p(WHITE_PT[0], WHITE_PT[1], 0.2); gt = cam.p(TOKS[GRAY3[1]][0], TOKS[GRAY3[1]][1], 0.2)
        if a1 > 0.01 and wt:
            L2 = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d2 = ImageDraw.Draw(L2)
            d2.line([(300, yb - 30), (wt[0], wt[1])], fill=(18, 22, 30, 255), width=7); d2.line([(300, yb - 30), (wt[0], wt[1])], fill=(246, 238, 208, 255), width=3)
            chip(d2, (300, yb), '保守派など（多数）', 32, CONS)
            L2.putalpha(L2.getchannel('A').point(lambda v: int(v * a1))); lay = Image.alpha_composite(lay, L2)
        if a2 > 0.01 and gt:
            L2 = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d2 = ImageDraw.Draw(L2)
            d2.line([(790, yb - 30), (gt[0], gt[1])], fill=(18, 22, 30, 255), width=7); d2.line([(790, yb - 30), (gt[0], gt[1])], fill=(246, 238, 208, 255), width=3)
            chip(d2, (790, yb), 'ナチ党（少数）', 32, NAZI)
            L2.putalpha(L2.getchannel('A').point(lambda v: int(v * a2))); lay = Image.alpha_composite(lay, L2)
    else:
        t0 = ss(6, 2) + 0.3                          # 字幕「ナチ党の閣僚は首相を含め3人」の直後に、灰3つと札を出す
        a1 = ramp(t, t0 + 0.3, t0 + 0.7); a2 = ramp(t, t0 + 0.15, t0 + 0.55)
        gt = cam.p(TOKS[GRAY3[1]][0], TOKS[GRAY3[1]][1], 0.2); wt = cam.p(WHITE_PT[0], WHITE_PT[1], 0.2)
        if a1 > 0.01 and wt:
            L2 = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d2 = ImageDraw.Draw(L2)
            d2.line([(300, yb - 30), (wt[0], wt[1])], fill=(18, 22, 30, 255), width=7); d2.line([(300, yb - 30), (wt[0], wt[1])], fill=(246, 238, 208, 255), width=3)
            chip(d2, (300, yb), '保守派・無所属ほか（多数）', 28, CONS)
            L2.putalpha(L2.getchannel('A').point(lambda v: int(v * a1))); lay = Image.alpha_composite(lay, L2)
        if a2 > 0.01 and gt:
            L2 = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d2 = ImageDraw.Draw(L2)
            d2.line([(800, yb - 30), (gt[0], gt[1])], fill=(18, 22, 30, 255), width=7); d2.line([(800, yb - 30), (gt[0], gt[1])], fill=(246, 238, 208, 255), width=3)
            chip(d2, (800, yb), 'ナチ党 3人（首相を含む）', 30, NAZI)
            L2.putalpha(L2.getchannel('A').point(lambda v: int(v * a2))); lay = Image.alpha_composite(lay, L2)
            # 首相の札
            gq = cam.p(TOKS[GRAY3[1]][0], TOKS[GRAY3[1]][1], 0.13)
            L3 = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d3 = ImageDraw.Draw(L3)
            gq0 = cam.p(TOKS[GRAY3[2]][0], TOKS[GRAY3[2]][1], 0.13)
            chip(d3, (gq0[0], gq0[1] + 70), '首相', 28, CHAN)                       # 手前の灰の丸（首相）の真下に札
            d3.line([(gq0[0], gq0[1] + 46), (gq0[0], gq0[1] + 16)], fill=(246, 238, 208, 255), width=3)
            L3.putalpha(L3.getchannel('A').point(lambda v: int(v * a2))); lay = Image.alpha_composite(lay, L3)
    return commit(img, lay, ck)

def _table_front_mask(cam):
    m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
    f0, f1 = cam.p(-TBL[0], -TBL[1], 0.0), cam.p(TBL[0], -TBL[1], 0.0)
    g0, g1 = cam.p(-TBL[0], -TBL[1], -0.22), cam.p(TBL[0], -TBL[1], -0.22)
    if f0 and f1 and g0 and g1: d.polygon([f0[:2], f1[:2], g1[:2], g0[:2]], fill=255)
    return m

# 【7】の小さな棒グラフの再掲
def mini_card(img, sc, t):
    S7 = sc.S(7); ss = sc.ss
    bg = ramp(t, S7 + 0.05, S7 + 0.3) * (1 - ramp(t, ss(7, 1) - 0.0, ss(7, 1) + 0.3))
    if bg <= 0.01: return img
    lay, d = new_layer()                      # 先に不透明なカードの背景だけを出す（内容は別レイヤー）
    d.rounded_rectangle((60, 430, W - 60, 800), 24, fill=(10, 18, 34, 255), outline=(120, 170, 210, 255), width=3)
    img = commit(img, lay, bg)
    ck = ramp(t, S7 + 0.3, S7 + 0.6) * (1 - ramp(t, ss(7, 1) - 0.3, ss(7, 1) + 0.0))
    if ck <= 0.01: return img
    lay, d = new_layer()
    cam = Cam(1.0, -0.2, 13.2, 68, 660)
    bar_chart(d, cam, 1.0, 1.0, 0.0, t, mini=True, show_first=0.0)
    chip(d, (W - 215, 640), '任命（大統領）', 34, PRES)
    d.text((W - 215, 580), '首相就任は', font=F(30), fill=(235, 240, 248, 255), anchor='mm')
    # カードの外にはみ出さないよう、カードの形で切る
    m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).rounded_rectangle((64, 434, W - 64, 796), 22, fill=255)
    return commit(img, lay, ck, mask=m)

# ---------- 次回予告 ----------
def next_card(img, sc, t):
    a = ramp(t, sc.S(8) + 0.55, sc.S(8) + 0.8)
    if a <= 0.01: return img
    lay, d = new_layer()
    d.rounded_rectangle((70, 790, W - 70, 1290), 30, fill=(10, 22, 42, 255), outline=GOLD + (255,), width=5)
    d.text((W // 2, 840), '次回予告（%s）' % sc.next_when, font=F(42), fill=(255, 226, 140, 255), anchor='mm')
    d.text((W // 2, 906), sc.next_no, font=F(56), fill=(255, 255, 255, 255), anchor='mm')
    d.text((W // 2, 984), sc.next_title, font=F(fit_font(sc.next_title, 66, W - 200)), fill=(255, 255, 255, 255), anchor='mm')
    y = 1050
    if sc.credit: d.text((W // 2, y), sc.credit, font=F(32), fill=(205, 218, 232, 255), anchor='mm'); y += 48
    nc = sc.notice_close
    if nc:
        rows = nc.split('\n')
        d.rounded_rectangle((100, y + 4, W - 100, y + 24 + 56 * len(rows)), 16, fill=(40, 30, 10, 255), outline=GOLD + (255,), width=3)
        for k_, r in enumerate(rows):
            d.text((W // 2, y + 36 + 56 * k_), r, font=F(fit_font(r, 32, W - 260, 28)), fill=(255, 240, 205, 255), anchor='mm')
    return commit(img, lay, a)

# ---------- 字幕・タイトル ----------
def line_at(sc, t):
    for i in sc.lines:
        if sc.S(i) - 0.05 <= t <= sc.E(i) + 0.35: return i
    return None

def draw_sub(img, rows):
    lay, d = new_layer()
    size = 62
    size = min([size] + [fit_font(r_, size, W - 150, 44) for r_ in rows])      # 1行が枠からはみ出さないよう文字を少し縮める
    lh = size + 16; h = lh * len(rows) + 40
    y0 = 1500 - h // 2
    d.rounded_rectangle((50, y0, W - 50, y0 + h), 22, fill=(4, 10, 22, 205), outline=(110, 150, 190, 255), width=3)
    for k, r in enumerate(rows):
        d.text((W // 2, y0 + 20 + lh * k + lh // 2), r, font=F(size), fill=(255, 255, 255, 255), anchor='mm')
    return Image.alpha_composite(img, lay)

def date_chip(sc, t):
    out = None
    for lid, tx in sc.chips:
        a = sc.S(lid) - 0.1 if lid != 1 else 0.0
        nxt = [l for l in sorted(sc.lines) if l > lid]
        b = sc.S(nxt[0]) - 0.1 if nxt else 1e9
        if a <= t < b:
            if '／' in tx and len(sc.screens[lid]) > 1:                 # 画面ごとに分ける（例：1929年〜／1930年〜）
                parts = tx.split('／'); k = 0
                for kk, (sa, sb, _) in enumerate(sc.screens[lid]):
                    if t >= sa - 0.05: k = kk
                out = parts[min(k, len(parts) - 1)]
            else: out = tx
    return out

def overlays(sc, t, img):
    img = img.convert('RGBA')
    # 次回予告の板が出る間は、タイトル枠と日付チップを同時に薄くして、透けて見えないようにする
    kt = 1 - ramp(t, sc.S(8) + 0.45, sc.S(8) + 0.9)
    lay, d = new_layer()
    d.rounded_rectangle((60, 150, W - 60, 330), 24, fill=(6, 14, 28, 235), outline=(120, 170, 210, 255), width=3)
    d.text((W // 2, 200), sc.series, font=F(38), fill=(190, 215, 240, 255), anchor='mm')
    d.text((W // 2, 275), sc.theme, font=F(fit_font(sc.theme, 84, W - 160)), fill=(255, 255, 255, 255), anchor='mm', stroke_width=2, stroke_fill=(10, 20, 40, 255))
    img = commit(img, lay, kt)
    ch = date_chip(sc, t)
    if ch and kt > 0.01:
        lay, d = new_layer()
        f = F(34); bb = d.textbbox((W // 2, 385), ch, font=f, anchor='mm')
        d.rounded_rectangle((bb[0] - 18, bb[1] - 8, bb[2] + 18, bb[3] + 8), 14, fill=(12, 24, 44, 255), outline=GOLD + (255,), width=2)
        d.text((W // 2, 385), ch, font=f, fill=(255, 226, 140, 255), anchor='mm')
        img = commit(img, lay, kt)
    # 動画の最初の注意書き（約0.5〜5.5秒）
    if sc.notice_open:
        k = min(ramp(t, 0.35, 0.65), 1 - ramp(t, 5.25, 5.6))
        if k > 0.01:
            lay, d = new_layer()
            head, _, rest = sc.notice_open.partition('。')
            rows = [head + '。', rest] if rest else [sc.notice_open]
            fs = min(fit_font(r_, 34, W - 130, 30) for r_ in rows)
            mdr = ImageDraw.Draw(Image.new('RGB', (4, 4)))
            tw = int(max(mdr.textlength(r_, font=F(fs)) for r_ in rows))
            x0 = max(30, (W - tw) // 2 - 30)
            lh = fs + 8; h = lh * len(rows) + 24
            d.rounded_rectangle((x0, 420, W - x0, 420 + h), 16, fill=(40, 30, 10, 255), outline=GOLD + (255,), width=3)
            for k_, r_ in enumerate(rows):
                d.text((W // 2, 420 + 12 + lh * k_ + lh // 2), r_, font=F(fs), fill=(255, 240, 205, 255), anchor='mm')
            img = commit(img, lay, k)
    return img

def render(sc, t):
    cam = camera(sc, t)
    img = Image.new('RGB', (W, H)); img.paste(Image.fromarray(BG), (0, 0))
    draw_map(img, cam)
    dr = ImageDraw.Draw(img)
    d_ = cam.d
    if d_ < 6.0:                                             # 官邸と国会議事堂のアイコン
        draw_icons(dr, cam, show_rei=True, show_wil=True)
    img = img.convert('RGBA')
    img = label_far(img, sc, t, cam)
    img = ripples(img, sc, t, cam)
    img = plates(img, sc, t, cam)
    img = next_marker(img, sc, t, cam) if t > sc.S(8) else img
    # 凡例（パネルや次回予告の板が出ている間は消す）
    cover = max(ramp(t, sc.S(3) - 0.18, sc.S(3) + 0.22) * (1 - ramp(t, sc.E(3) + 0.7, sc.E(3) + 1.05)),
                ramp(t, sc.S(5) - 0.2, sc.S(5) + 0.2) * (1 - ramp(t, sc.E(5), sc.E(5) + 0.35)),
                ramp(t, sc.ss(6, 2) - 0.3, sc.ss(6, 2) + 0.1) * (1 - ramp(t, sc.E(6) + 0.15, sc.E(6) + 0.5)),
                ramp(t, sc.S(8) + 0.0, sc.S(8) + 0.4))
    img = commit(img, legend_layer(1.0), (1 - cover) * ramp(t, 0.6, 1.0))
    # パネル（背景→内容の順に重ねる）
    img = graph_panel(img, sc, t)
    img = cabinet_panel(img, sc, t, 5)
    img = cabinet_panel(img, sc, t, 6)
    img = mini_card(img, sc, t)
    img = next_card(img, sc, t)
    img = overlays(sc, t, img)
    i = line_at(sc, t)
    if i is not None:
        scr = sc.screens[i]; cur = scr[0]
        for a, b, rows in scr:
            if t >= a - 0.02: cur = (a, b, rows)
        img = draw_sub(img, cur[2])
    return img.convert('RGB')

BG = None
def make_bg():
    g = np.zeros((H, W, 3), dtype=np.uint8)
    for y in range(H):
        t = y / H
        g[y, :, :] = [int(SEA_TOP[i] * (1 - t) + SEA_BOT[i] * t) for i in range(3)]
    return g

# ---------- メイン ----------
def build_scenario(lines_path, timings_path, voice_path):
    meta = json.load(open(lines_path, encoding='utf-8'))
    tm = json.load(open(timings_path, encoding='utf-8'))
    sc = Scenario(meta['lines'], tm)
    sc.roles = meta['roles']
    sc.series, sc.theme = meta['series'], meta['theme']
    sc.next_title, sc.next_no, sc.next_when = meta['next_title'], meta['next_no'], meta.get('next_when', '来週土曜')
    sc.credit = meta.get('credit', ''); sc.credit2 = meta.get('credit2', '')
    sc.notice_open = meta.get('notice_open', ''); sc.notice_close = meta.get('notice_close', '')
    sc.chips = [tuple(x) for x in meta['date_chips']]
    tlp = os.path.join(os.path.dirname(os.path.abspath(lines_path)), 'timeline.json')
    timeline = json.load(open(tlp, encoding='utf-8'))
    env = load_env(voice_path) if os.path.exists(voice_path) else None
    build_screens(sc, timeline, env)
    sc._ck = cam_keys(sc)
    return sc

if __name__ == '__main__':
    lines_path, timings_path, out, voice = sys.argv[1:5]
    BG = make_bg()
    sc = build_scenario(lines_path, timings_path, voice)
    opts = sys.argv[5:]
    if opts and opts[0] == '--png':
        for ts in opts[1].split(','):
            render(sc, float(ts)).save(f'{out}_{float(ts):05.2f}.png')
        sys.exit(0)
    nfr = int(math.ceil(sc.total * FPS))
    a, b = 0, nfr
    if opts and opts[0] == '--frames':
        a, b = map(int, opts[1].split(':'))
    cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'veryfast', '-crf', '20', out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(a, b):
        p.stdin.write(render(sc, fi / FPS).tobytes())
    p.stdin.close(); p.wait()
