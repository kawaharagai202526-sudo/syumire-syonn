#!/usr/bin/env python3
"""疑似3D（透視投影）の解説動画レンダラ（大東亜戦争 第1回：満州事変・柳条湖事件）。
work_germany_33/render.py（地図・名札・凡例・結果パネルなどの共通の仕組み）を流用し、満州の地図と動きをこの回用に作り直したもの。
usage: render.py lines.json timings.json out.mp4 voice.wav [--frames a:b] [--png t1,t2,...]
"""
import sys, json, math, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FONT = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
_fc = {}
def F(sz):
    if sz not in _fc: _fc[sz] = ImageFont.truetype(FONT, sz)
    return _fc[sz]

# ---------- 色（日本側＝朱系／中国側＝青系。旗や国籍マークは描かない） ----------
SEA_TOP, SEA_BOT = (12, 28, 52), (22, 70, 96)
LAND_TOP, LAND_SIDE, LAND_LINE = (96, 110, 82), (56, 66, 50), (150, 165, 125)
WATER, WATER_LINE, RIVER = (30, 78, 112), (90, 150, 190), (86, 150, 205)
C_JP, C_CN = (150, 88, 76), (84, 110, 150)          # 地図の塗り色（落ち着いた色）
JP, CN = (226, 88, 62), (96, 160, 240)               # 部隊アイコン・名札の色（塗り色より鮮やか）
GOLD = (255, 214, 102)
NEUT = (205, 210, 200)
def mix(a, b, t): return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def lerp(a, b, t): return a + (b - a) * t

# ---------- 地図データ（経度,緯度）→ 地図座標 ----------
def M(lon, lat): return ((lon - 124.0) * 0.74, lat - 42.0)
def MP(pts): return [M(*p) for p in pts]

LAND_BASE = MP([(112, 28), (134, 28), (134, 54), (112, 54)])
# 海（黄海・渤海・日本海を1つの多角形に。中国側の海岸→朝鮮半島→ロシア沿海の順）
OCEAN = MP([(120.7,28.0),(121.5,28.6),(121.6,29.3),(122.0,29.9),(121.7,30.2),(121.0,30.35),(121.35,30.8),(121.95,31.05),(121.95,31.6),
 (121.4,32.1),(121.1,32.6),(120.9,33.1),(120.4,34.0),(119.4,34.8),(119.3,35.4),(120.2,36.05),(120.7,36.15),(121.4,36.7),(122.4,37.0),
 (122.6,37.4),(122.2,37.55),(121.4,37.65),(120.75,37.8),(120.3,37.65),(119.95,37.2),(119.3,37.1),(118.9,37.3),(119.1,37.75),(118.5,38.0),
 (117.6,38.5),(117.7,39.0),(118.4,39.15),(119.1,39.35),(119.75,39.95),(120.3,40.3),(121.1,40.85),(121.9,41.0),(122.25,40.65),(122.3,40.3),
 (121.9,39.75),(121.55,39.2),(121.25,38.85),(121.9,38.9),(122.6,39.5),(123.4,39.7),(124.3,39.9),(124.7,39.65),(125.2,39.45),(125.2,38.65),
 (125.7,38.1),(126.2,37.7),(126.6,37.2),(126.45,36.6),(126.4,35.7),(126.4,34.9),(126.8,34.4),(127.4,34.5),(127.8,34.8),(128.5,34.9),
 (129.1,35.1),(129.4,36.0),(129.4,37.0),(128.9,37.75),(128.3,38.4),(127.6,39.0),(127.5,39.5),(128.2,40.2),(129.2,40.9),(129.8,41.8),
 (130.4,42.3),(130.9,42.35),(131.2,42.8),(132.0,43.2),(132.9,42.8),(133.8,43.3),(134.0,43.5),(134.0,28.0)])
ISLANDS = [MP([(129.7,33.2),(130.0,33.7),(130.9,33.9),(131.7,33.6),(131.9,32.6),(131.3,31.4),(130.6,31.2),(130.2,32.0)]),           # 九州（略図）
           MP([(130.9,34.0),(131.8,34.7),(133.0,35.5),(134.0,35.7),(134.0,34.2),(133.0,34.3),(132.0,33.9)])]                        # 本州西部（略図）
# 中国側（1931年の中華民国。東北＝張学良の東北軍の支配地域を含む）
CHINA = MP([(112,28),(112,43.7),(113.8,44.6),(115.6,45.6),(116.7,46.6),(118.2,47.7),(119.7,47.9),(117.5,49.6),(119.0,49.9),(120.2,50.2),(120.4,51.8),
 (121.6,52.9),(122.4,53.45),(124.3,53.1),(125.9,52.0),(127.0,50.8),(127.5,50.25),(128.7,49.6),(130.3,48.9),(132.0,47.8),(133.2,48.1),(134.3,48.4),
 (135.1,48.4),(134.7,47.4),(134.2,46.8),(133.5,45.9),(132.5,45.0),(131.2,44.4),(130.6,43.3),(130.65,42.3),(130.4,42.7),(129.8,42.95),
 (129.1,42.45),(128.5,42.05),(128.1,41.98),(128.2,41.4),(127.5,41.55),(126.9,41.8),(126.2,41.1),(125.4,40.5),(124.4,40.1),(124.35,39.95),
 (124.0,39.5),(124.0,28)])
KLT = MP([(121.4,39.5),(122.8,39.5),(122.8,38.4),(120.9,38.4),(120.9,39.1)])     # 関東州（旅順・大連。日本の租借地）
RIVERS = {
 'yalu': MP([(128.1,42.0),(128.2,41.4),(127.5,41.55),(126.9,41.8),(126.2,41.1),(125.4,40.5),(124.4,40.1),(124.35,39.95)]),
 'amur': MP([(122.4,53.45),(124.3,53.1),(125.9,52.0),(127.0,50.8),(127.5,50.25),(128.7,49.6),(130.3,48.9),(132.0,47.8),(133.2,48.1),(134.3,48.4),(135.1,48.4)]),
 'argun': MP([(117.5,49.6),(119.0,49.9),(120.2,50.2),(120.4,51.8),(121.6,52.9),(122.4,53.45)]),
}
MOUNTS = MP([(121.5,52.2),(120.9,50.6),(120.2,49.0),(119.8,47.4),(119.7,45.6),(119.2,43.8),(128.3,43.4),(129.2,44.4),(128.6,45.6),(129.2,48.6),(129.8,47.6),(130.4,46.9)])
# 都市（キー, 表示名, 経度, 緯度）
CITYPOS = {'lushun': (121.25, 38.85), 'dalian': (121.6, 38.92), 'mukden': (123.43, 41.80), 'changchun': (125.32, 43.88), 'yingkou': (122.23, 40.67),
           'jilin': (126.55, 43.85), 'qiqihar': (123.95, 47.35), 'jinzhou': (121.13, 41.10), 'harbin': (126.65, 45.75), 'shanghai': (121.47, 31.23),
           'sinuiju': (124.4, 40.1)}
# 鉄道（略図）
SMR = [(121.25,38.85),(121.55,38.95),(121.95,39.5),(122.15,40.0),(122.35,40.4),(122.7,40.85),(122.99,41.1),(123.17,41.27),(123.43,41.80),
       (123.85,42.3),(124.05,42.55),(124.35,43.17),(124.82,43.5),(125.32,43.88)]
SMR_YK = [(122.35,40.4),(122.23,40.67)]
RAIL_JL = [(125.32,43.88),(125.95,43.9),(126.55,43.85)]
RAIL_JZ = [(123.43,41.80),(122.85,41.95),(122.25,41.55),(121.65,41.2),(121.13,41.10)]
RAIL_HB = [(125.32,43.88),(125.6,44.4),(126.0,45.0),(126.3,45.4),(126.65,45.75)]
# 柳条湖付近（拡大図。略図）
PBLAST = (123.493, 41.875)                                       # 柳条湖（爆破地点・満鉄線上）
def enu(e_km, n_km):
    """爆破地点（柳条湖）を原点にした、東・北への距離（km）→ 経度・緯度（北緯41.9度付近の略算）"""
    return (PBLAST[0] + e_km / 82.85, PBLAST[1] + n_km / 111.2)
RAIL_U = (0.531, 0.848)                                          # 爆破地点付近の満鉄線の向き（東・北）
RAIL_N = (0.848, -0.531)                                         # 線路から見て東側（線路に直角）
def rail_xy(a, b): return (a * RAIL_N[0] + b * RAIL_U[0], a * RAIL_N[1] + b * RAIL_U[1])   # a＝線路から東へ(km)、b＝線路に沿って北東へ(km)
# 北大営：線路の東側。西端（線路に平行な辺）は爆破地点から直角に約800m。東〜北東に広がる（略図）
CAMP = [enu(*rail_xy(0.8, 0.0)), enu(*rail_xy(0.8, 2.6)), enu(*rail_xy(2.4, 2.6)), enu(*rail_xy(2.4, 0.0))]
CAMP_FOOT = enu(*rail_xy(0.8, 0.0))                              # 爆破地点から北大営の西端へ下ろした足
MUK = (123.43, 41.80)                                            # 奉天（市街の中心）

# 部隊の動き
KWA = (121.55, 39.2)                                            # 関東軍（旅順側に配置）
NEA = (123.20, 42.35)                                            # 東北軍（略図）
SOV_ARROW = [(128.7,47.3),(128.8,48.6),(128.9,49.8),(129.0,50.9)]
ARR_JILIN = [(125.32,43.88),(125.95,43.9),(126.55,43.85)]
ARR_KOREA = [CITYPOS['sinuiju'],(123.95,40.8),(123.6,41.5)]      # 新義州（鴨緑江の朝鮮側）から
ARR_QQ = [(125.32,43.88),(124.0,44.6),(123.1,45.6),(123.55,46.4),(123.8,46.8)]   # 矢印はチチハルの点（123.95,47.35）の手前で止める

def trim_pts(pts, f):
    """折れ線の先頭から、全長の f（0〜1）の位置までを返す"""
    if f >= 0.9999: return list(pts)
    if f <= 0: return [pts[0]]
    ls = [math.hypot(b[0]-a[0], b[1]-a[1]) for a, b in zip(pts, pts[1:])]
    want = sum(ls) * f; out = [pts[0]]
    for (a, b), l in zip(zip(pts, pts[1:]), ls):
        if want >= l: out.append(b); want -= l
        else:
            u = want / max(l, 1e-9); out.append((lerp(a[0], b[0], u), lerp(a[1], b[1], u))); break
    return out

# ---------- カメラ ----------
FPX = 1000.0
class Cam:
    def __init__(s, tx, ty, d, el):
        s.tx, s.ty, s.d, s.el = tx, ty, d, el
        e = math.radians(el); s.c, s.s = math.cos(e), math.sin(e)
        s.C = (tx, ty - d * s.c, d * s.s); s.cy = H * 0.46; s.u = d * 0.02
    def p(s, x, y, z=0.0):
        vx, vy, vz = x - s.C[0], y - s.C[1], z - s.C[2]
        yc = vy * s.s + vz * s.c; zc = vy * s.c - vz * s.s
        if zc < 0.02 * max(0.1, s.d): return None
        return (W / 2 + FPX * vx / zc, s.cy - FPX * yc / zc, zc)

# ---------- 描画ヘルパ ----------
def text(dr, xy, s, size, fill=(255,255,255), stroke=(8,14,26), sw=4, anchor='mm'):
    dr.text(xy, s, font=F(size), fill=fill, stroke_width=sw, stroke_fill=stroke, anchor=anchor)

def chip(dr, xy, s, size, color, anchor='mm', sub=None, subsize=None):
    """名札。s の後ろに sub（小さな2行目）を付けられる"""
    f = F(size); rows = [(s, f)]
    if sub: rows.append((sub, F(subsize or max(24, size - 4))))
    tw = [dr.textlength(r, font=ff) for r, ff in rows]
    lh = [size + 6] + [(subsize or max(24, size - 4)) + 6] * (len(rows) - 1)
    bw, bh = max(tw) + 24, sum(lh) + 8
    cx, cy = xy
    if anchor == 'lm': cx += bw / 2
    elif anchor == 'rm': cx -= bw / 2
    x0, y0 = cx - bw / 2, cy - bh / 2
    dr.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 12, fill=(10, 20, 36), outline=color, width=3)
    yy = y0 + 4
    for (r, ff), h in zip(rows, lh):
        dr.text((cx, yy + h / 2), r, font=ff, fill=(255, 255, 255) if r is s else (225, 232, 240), anchor='mm'); yy += h
    return (x0, y0, x0 + bw, y0 + bh)

def poly_clip(cam, pts, z=0.0, near=None):
    """カメラの手前側（近接面）で多角形を切り取ってから投影する（ズームしても地面が消えない）"""
    near = near or 0.02 * max(0.1, cam.d)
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

def line_clip(cam, pts, z=0.0, near=None):
    """折れ線をカメラの近接面で切り取って投影する"""
    near = near or 0.02 * max(0.1, cam.d)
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

def gpoly(dr, cam, pts, fill=None, outline=None, z=0.0):
    p = poly_clip(cam, pts, z)
    if p: dr.polygon(p, fill=fill, outline=outline)

def gline(dr, cam, pts, color, width, outline=None, z=0.0):
    for run in line_clip(cam, pts, z):
        if len(run) > 1:
            if outline: dr.line(run, fill=outline, width=width + 4, joint='curve')
            dr.line(run, fill=color, width=width, joint='curve')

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

def draw_block(dr, cam, x, y, w, d, h, color, hd=0.0):
    faces = box_faces(x, y, 0.0, w, d, h, hd)
    items = []
    for f in faces:
        pr = [cam.p(*q) for q in f]
        if any(q is None for q in pr): continue
        items.append((sum(q[2] for q in pr) / 4, [(q[0], q[1]) for q in pr], shade(f)))
    items.sort(key=lambda t: -t[0])
    for _, pts, shd in items:
        c = tuple(min(255, int(color[i] * (0.45 + 0.75 * shd))) for i in range(3))
        dr.polygon(pts, fill=c, outline=mix(c, (0, 0, 0), 0.5))

def draw_troop(dr, cam, x, y, color, n=3, sc=1.0, hd=0.0):
    """部隊アイコン：小さな箱を並べたもの（画面上でほぼ一定の大きさ）。兵器は描かない"""
    w, dd, h = 0.022 * cam.d * sc, 0.014 * cam.d * sc, 0.011 * cam.d * sc
    offs = [(-1, 0), (0, 0), (1, 0), (-0.5, -1), (0.5, -1), (-0.5, 1), (0.5, 1)][:n] if n <= 3 else [(-1,0),(0,0),(1,0),(-0.5,-1),(0.5,-1)][:n]
    pts = [(x + ox * w * 1.25, y + oy * dd * 1.4) for ox, oy in offs]
    pts.sort(key=lambda p: -p[1])
    for px, py in pts: draw_block(dr, cam, px, py, w, dd, h, color, hd)

def draw_arrow(dr, cam, pts_ll, color, width=8, f=1.0, dashed=False, head=True):
    pts = trim_pts(MP(pts_ll), f)
    if len(pts) < 2: return
    sp = [cam.p(x, y, cam.u * 0.3) for x, y in pts]
    if any(q is None for q in sp): return
    sp = [q[:2] for q in sp]
    if dashed:
        for a, b in zip(sp, sp[1:]):
            dd = math.hypot(b[0]-a[0], b[1]-a[1]); k = max(1, int(dd // 24))
            for m in range(k):
                t0, t1 = m / k, (m + 0.58) / k
                seg = [(lerp(a[0], b[0], t0), lerp(a[1], b[1], t0)), (lerp(a[0], b[0], t1), lerp(a[1], b[1], t1))]
                dr.line(seg, fill=(18, 22, 30), width=width + 4); dr.line(seg, fill=color, width=width)
    else:
        dr.line(sp, fill=(18, 22, 30), width=width + 4, joint='curve'); dr.line(sp, fill=color, width=width, joint='curve')
    if head:
        a, b = sp[-2], sp[-1]; ang = math.atan2(b[1]-a[1], b[0]-a[0]); r = 14 + width * 2
        dr.polygon([(b[0]+r*math.cos(ang), b[1]+r*math.sin(ang)), (b[0]+r*0.65*math.cos(ang+2.5), b[1]+r*0.65*math.sin(ang+2.5)), (b[0]+r*0.65*math.cos(ang-2.5), b[1]+r*0.65*math.sin(ang-2.5))], fill=color, outline=(18, 22, 30))

# ---- 日本語の折り返し（単語の途中で折らない） ----
PROTECT = ['大東亜戦争','満州事変','柳条湖事件','南満州鉄道','関東軍','北大営','中国軍','日本軍','日本政府','主要都市','第一次上海事変','来週金曜','満州','奉天','占領','爆破','参謀','武力','計画','発表','証言','方針','戦後','爆破されました','占領されました','広がりました','決めました','しわざ','翌日','分かっています','おさえる','備え','鉄道','線路','来週','金曜','上海事変','次回','一部']
def wrap(s, n=16):
    if len(s) <= n: return [s]
    forb = set()
    for w in PROTECT:
        k = s.find(w)
        while k >= 0:
            for j in range(k + 1, k + len(w)): forb.add(j)
            k = s.find(w, k + 1)
    mid = len(s) / 2
    for n2 in range(n, n + 5):
        best = None
        for i in range(3, len(s) - 2):
            if i in forb or s[i] in '、。」）' or s[i-1] in '「（': continue
            if i > n2 or len(s) - i > n2: continue
            sc_ = abs(i - mid) - (4 if s[i-1] in '、。' else 0) - (1.5 if s[i-1] in 'はがをにでとのも' and s[i] not in 'はがをにでとのも' else 0)
            if best is None or sc_ < best[0]: best = (sc_, i)
        if best: return [s[:best[1]], s[best[1]:]]
    return [s[:n], s[n:]]

# ---------- シナリオ ----------
class Scenario:
    def __init__(s, lines, timings):
        s.lines = {l['id']: l for l in lines}
        s.roles = {}
        s.tm = {t['id']: t for t in timings['lines']}
        s.total = timings['total_sec'] + 0.6
    def _i(s, i): return s.roles[i] if isinstance(i, str) else i
    def S(s, i): return s.tm[s._i(i)]['start']
    def E(s, i): return s.tm[s._i(i)]['end']
    def prog(s, i, t, lo=0.0, hi=1.0):
        a, b = s.S(i), s.E(i)
        return sm(((t - a) / max(1e-6, b - a) - lo) / (hi - lo))
    def lin(s, i, t, lo=0.0, hi=1.0):
        a, b = s.S(i), s.E(i)
        return max(0.0, min(1.0, ((t - a) / max(1e-6, b - a) - lo) / (hi - lo)))

def ramp(t, a, b): return max(0.0, min(1.0, (t - a) / max(1e-6, b - a)))

# ---------- カメラの動き ----------
def camera(sc, t):
    S, E = sc.S, sc.E
    PB = (PBLAST[0] - 0.0, PBLAST[1] + 0.012)
    keys = [  # (時刻, 経度, 緯度, 距離d, 仰角, 補間 's'=なめらか 'l'=直線)
        (0.0,  126.0, 45.3, 27.0, 62, 'l'),
        (S('bg'), 125.5, 44.4, 20.5, 58, 'l'),
        (S('ev') - 0.3, 125.3, 44.1, 19.0, 57, 'l'),
        (S('ev') + 5.9, PB[0], PB[1], 0.14, 50, 's'),
        (S('mil') + 1.6, PB[0], PB[1], 0.14, 50, 'l'),
        (S('mil') + 4.0, 123.8, 42.4, 5.2, 55, 's'),
        (S('gov') - 0.2, 124.7, 41.9, 10.8, 55, 's'),
        (E('gov'), 124.8, 42.0, 10.8, 55, 'l'),
        (S('res') + 1.4, 124.8, 42.1, 10.8, 55, 'l'),
        (S('res') + 3.6, 124.8, 42.1, 10.8, 55, 'l'),
        (sc.total - 1.4, 121.9, 33.95, 7.0, 56, 's'),
        (sc.total + 5.0, 121.9, 33.95, 7.0, 56, 'l'),
    ]
    ks = [keys[0]]
    for k in keys[1:]:
        ks.append((max(k[0], ks[-1][0] + 0.01),) + k[1:])
    for a, b in zip(ks, ks[1:]):
        if t <= b[0]:
            u = (t - a[0]) / max(1e-6, b[0] - a[0]); u = sm(u) if b[5] == 's' else u
            lon, lat = lerp(a[1], b[1], u), lerp(a[2], b[2], u)
            d = math.exp(lerp(math.log(a[3]), math.log(b[3]), u)); el = lerp(a[4], b[4], u)
            tx, ty = M(lon, lat)
            return Cam(tx, ty, d, el)
    k = ks[-1]; tx, ty = M(k[1], k[2]); return Cam(tx, ty, k[3], k[4])

# ---------- 時刻によって変わる状態 ----------
def occ(sc, key, t):
    """都市が日本側の色になっている度合い（0〜1）"""
    S, E = sc.S, sc.E
    ev = {'mukden': S('mil') + 2.0, 'changchun': S('mil') + 4.4, 'yingkou': S('mil') + 5.1, 'jilin': S('gov') + 1.6, 'qiqihar': S('gov') + 4.5,
          'jinzhou': S('res') - 0.2, 'harbin': S('res') + 0.25}
    if key in ('lushun', 'dalian'): return 1.0
    if key not in ev: return 0.0
    return sm((t - ev[key]) / (0.8 if key in ('mukden','changchun','yingkou','jilin','qiqihar') else 0.6))

def night(sc, t):
    S = sc.S
    a = 0.38 * (1 - sm((t - (S('bg') - 0.3)) / 1.2))
    b = 0.38 * sm((t - (S('ev') + 0.4)) / 1.6) * (1 - sm((t - (S('mil') + 1.4)) / 1.0))
    return max(a, b)

def rail_prog(sc, name, t):
    S, E = sc.S, sc.E
    if name == 'smr': return ramp(t, S('bg') + 0.5, E('bg') - 0.6)
    if name == 'jl': return ramp(t, S('gov') + 0.4, S('gov') + 1.6)
    if name == 'jz': return ramp(t, S('res') - 0.7, S('res') - 0.1)
    if name == 'hb': return ramp(t, S('res') - 0.2, S('res') + 0.4)
    return 0.0

BG = None
def make_bg():
    g = np.zeros((H, W, 3), dtype=np.uint8)
    for y in range(H):
        t = y / H
        g[y, :, :] = [int(SEA_TOP[i] * (1 - t) + SEA_BOT[i] * t) for i in range(3)]
    return g

def draw_land(dr, cam, h=0.0):
    thick = max(0.02, cam.d * 0.02)
    top = [cam.p(x, y, 0.0) for x, y in LAND_BASE]; base = [cam.p(x, y, -thick) for x, y in LAND_BASE]
    if all(top) and all(base):
        n = len(LAND_BASE)
        for i in range(n):
            j = (i + 1) % n
            dr.polygon([base[i][:2], base[j][:2], top[j][:2], top[i][:2]], fill=LAND_SIDE)
    gpoly(dr, cam, LAND_BASE, fill=LAND_TOP)
    gpoly(dr, cam, CHINA, fill=C_CN)
    gpoly(dr, cam, KLT, fill=C_JP)
    gc = mix(LAND_TOP, (170, 190, 150), 0.16)                    # 経緯線（2度ごと）
    if cam.d > 2.5:
        for lon in range(112, 135, 2):
            gline(dr, cam, [M(lon, 28), M(lon, 54)], mix(gc, C_CN, 0.3) if lon < 124 else gc, 1)
        for lat in range(28, 55, 2):
            gline(dr, cam, [M(112, lat), M(134, lat)], gc, 1)
    if cam.d < 2.5:                                                # 拡大図の細かい経緯線
        cx_, cy_ = cam.tx / 0.74 + 124.0, cam.ty + 42.0
        for k in range(-8, 9):
            lo = round(cx_ / 0.02) * 0.02 + k * 0.02; la = round(cy_ / 0.02) * 0.02 + k * 0.02
            gline(dr, cam, [M(lo, la - 0.2), M(lo, la + 0.2)], mix(C_CN, (200, 215, 235), 0.12), 1)
            gline(dr, cam, [M(cx_ - 0.3, la), M(cx_ + 0.3, la)], mix(C_CN, (200, 215, 235), 0.12), 1)
    gpoly(dr, cam, OCEAN, fill=WATER, outline=WATER_LINE)
    for isl in ISLANDS: gpoly(dr, cam, isl, fill=LAND_TOP, outline=LAND_LINE)
    for key, pts in RIVERS.items():
        gline(dr, cam, pts, RIVER, max(2, min(8, int(100 / max(1.5, cam.d)))))
    if cam.d > 6:                                                  # 山脈（小さな三角柱）
        for k, (x, y) in enumerate(MOUNTS):
            for dx, dy, s in [(0, 0, 1.0), (0.18, -0.1, 0.7), (-0.16, 0.1, 0.8)]:
                b = cam.p(x + dx, y + dy, 0.0); a = cam.p(x + dx, y + dy, 0.28 * s * max(0.4, cam.d / 20))
                if a and b:
                    w = 30 * s * 12 / max(6, cam.d)
                    dr.polygon([(b[0] - w, b[1]), (b[0] + w, b[1]), (a[0], a[1])], fill=mix(LAND_SIDE, (210, 215, 220), 0.25), outline=LAND_LINE)

def draw_rails(dr, cam, sc, t):
    wl = max(3, min(7, int(90 / max(1.5, cam.d))))
    if cam.d < 1.5: wl = 10
    S = sc.S
    thin = (225, 225, 215)
    smr_all = MP(SMR); yk = MP(SMR_YK)
    gline(dr, cam, smr_all, thin, 3 if cam.d > 1.5 else 6, outline=(18, 22, 30) if cam.d < 1.5 else None)
    gline(dr, cam, yk, thin, 3)
    p = rail_prog(sc, 'smr', t)
    if p > 0.001:
        tp = trim_pts(smr_all, p); gline(dr, cam, tp, JP, wl, outline=(18, 22, 30))
        if p > 0.4: gline(dr, cam, yk, JP, wl, outline=(18, 22, 30))
    for name, pts in (('jl', RAIL_JL), ('jz', RAIL_JZ), ('hb', RAIL_HB)):
        p = rail_prog(sc, name, t)
        if p > 0.001: gline(dr, cam, trim_pts(MP(pts), p), JP, wl, outline=(18, 22, 30))

def draw_discs(dr, cam, sc, t):
    """占領された都市の点（日本側の色に切り替わる）。市街の拡大図では描かない"""
    if cam.d < 1.5: return
    R = 0.03 * cam.d
    for key in ('mukden', 'changchun', 'yingkou', 'jilin', 'qiqihar', 'jinzhou', 'harbin'):
        o = occ(sc, key, t)
        if o <= 0.01: continue
        x, y = M(*CITYPOS[key]); r = R * (0.5 + 0.5 * o)
        pts = [(x + r * math.cos(a / 20 * 2 * math.pi), y + r * 0.9 * math.sin(a / 20 * 2 * math.pi)) for a in range(20)]
        gpoly(dr, cam, pts, fill=mix(C_CN, C_JP, o), outline=mix(C_CN, JP, o))
    for key in ('lushun', 'dalian'): pass

def city_dot(dr, cam, key, size=8):
    q = cam.p(*M(*CITYPOS[key]), cam.u * 0.5)
    if q: dr.ellipse((q[0] - size, q[1] - size, q[0] + size, q[1] + size), fill=(250, 240, 200), outline=(20, 20, 20), width=2)
    return q

def label_city(dr, cam, key, nm, dx, dy, size=26):
    q = city_dot(dr, cam, key)
    if q and -60 < q[0] < W + 60 and 200 < q[1] < 1480: text(dr, (q[0] + dx, q[1] + dy), nm, size, (240, 245, 225), sw=3)
    return q

def tag(cam, dr, lon, lat, s, col, dx, dy, size=28, sub=None, leader=True, anchor='mm'):
    """地図上の点から引き出し線を伸ばした名札（部隊に付いて動く）"""
    q = cam.p(*M(lon, lat), cam.u * 0.8)
    if not q: return None
    c = (q[0] + dx, q[1] + dy)
    if leader:
        dr.line([(q[0], q[1]), c], fill=(18, 22, 30), width=7); dr.line([(q[0], q[1]), c], fill=(246, 238, 208), width=3)
        dr.ellipse((q[0] - 7, q[1] - 7, q[0] + 7, q[1] + 7), fill=(246, 238, 208), outline=(18, 22, 30), width=2)
    return chip(dr, c, s, size, col, sub=sub, anchor=anchor)

# ---------- 柳条湖付近の拡大図 ----------
def city_blocks_mukden(sc, t):
    out = []
    for i in range(8):
        for j in range(5):
            x = MUK[0] + (i - 3.5) * 0.0135; y = MUK[1] + (j - 2) * 0.011
            if abs(i - 3.5) < 1.1 and j == 2: continue
            out.append((y, x, 0.0028 + 0.0016 * ((i * 5 + j * 3) % 3)))
    out.sort(key=lambda a: -a[0]); return out

def closeup(dr, cam, sc, t):
    if cam.d > 2.5: return
    S, E = sc.S, sc.E
    om = occ(sc, 'mukden', t)
    col = mix((150, 140, 128), (170, 96, 84), om)
    for y, lon, h in city_blocks_mukden(sc, t):
        x, yy = M(lon, y)
        draw_block(dr, cam, x, yy, 0.0072, 0.0058, h, col)
    # 北大営（青い枠）
    camp = MP(CAMP)
    gpoly(dr, cam, camp, fill=mix(C_CN, (30, 50, 90), 0.4), outline=CN)
    gline(dr, cam, camp + [camp[0]], CN, 5)
    cx = sum(p[0] for p in camp) / 4; cy = sum(p[1] for p in camp) / 4
    for k in range(6):
        draw_block(dr, cam, cx + (k % 3 - 1) * 0.0038, cy + (k // 3 - 0.5) * 0.0036, 0.0026, 0.0018, 0.0018, CN)
    # 柳条湖の駅・線路の杭（略図）
    xb, yb = M(*PBLAST)
    q = cam.p(xb, yb, 0.0)
    return

def draw_ring(img, cam, x, y, r, col, alpha, width=5):
    """地面の光の輪（炎や流血は描かない）"""
    pts = [(x + r * math.cos(a / 40 * 2 * math.pi), y + r * math.sin(a / 40 * 2 * math.pi)) for a in range(41)]
    sp = [cam.p(px, py, 0.0) for px, py in pts]
    if any(q is None for q in sp): return img
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.line([q[:2] for q in sp], fill=col + (int(255 * alpha),), width=width, joint='curve')
    return Image.alpha_composite(img, ov)

def blast_layers(img, cam, sc, t):
    """爆破地点の表現：光の輪が数回ひろがる（小さな爆発）。そのあとは目印の輪"""
    if cam.d > 2.5: return img
    img = img.convert('RGBA')
    t0 = sc.S('ev') + 7.0
    x, y = M(*PBLAST)
    q = cam.p(x, y, 0.0)
    if not q: return img.convert('RGB')
    if t >= t0 - 0.05:
        for k in range(3):
            tk = t - t0 - 0.28 * k
            if 0 <= tk < 1.3:
                u = tk / 1.3
                img = draw_ring(img, cam, x, y, 0.0015 + 0.011 * (1 - (1 - u) ** 2), (255, 236, 170), (1 - u) ** 1.2, 6)
        tf = t - t0
        if 0 <= tf < 0.5:
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov); rr = 18 + 40 * tf
            d.ellipse((q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr), fill=(255, 245, 210, int(210 * (1 - tf / 0.5))))
            img = Image.alpha_composite(img, ov)
        if tf > 0.6:
            pulse = 0.5 + 0.5 * math.sin((t - t0) * 4.0)
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov); rr = 20 + 6 * pulse
            d.ellipse((q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr), outline=(255, 226, 140, 255), width=4)
            d.ellipse((q[0] - 6, q[1] - 6, q[0] + 6, q[1] + 6), fill=(255, 226, 140, 255))
            img = Image.alpha_composite(img, ov)
    return img.convert('RGB')

def tint(img, col, a):
    if a <= 0.01: return img
    arr = np.asarray(img, dtype=np.float32)
    arr = arr * (1 - a) + np.array(col, dtype=np.float32) * a
    return Image.fromarray(arr.astype(np.uint8))

def render(sc, t):
    cam = camera(sc, t)
    S, E = sc.S, sc.E
    img = Image.new('RGB', (W, H)); img.paste(Image.fromarray(BG), (0, 0))
    dr = ImageDraw.Draw(img)
    draw_land(dr, cam)
    draw_rails(dr, cam, sc, t)
    draw_discs(dr, cam, sc, t)
    closeup(dr, cam, sc, t)
    wide = cam.d > 6; mid = 1.5 < cam.d <= 6; near_ = cam.d <= 1.5

    # ---- 部隊 ----
    if wide and S('bg') - 0.2 <= t < E('plan') + 0.3:
        ka = sm((t - (S('bg') - 0.2)) / 0.6) * (1 - sm((t - (E('plan') - 0.2)) / 0.5))
        if ka > 0.02:
            draw_troop(dr, cam, *M(*KWA), JP, 3)
            draw_troop(dr, cam, *M(*NEA), CN, 3)
            draw_troop(dr, cam, *M(123.9, 43.2), CN, 2)
            draw_troop(dr, cam, *M(125.1, 45.9), CN, 2)
        # ソ連方面（北）を示す矢印
        if S('plan') - 0.1 <= t < E('plan') + 0.3:
            pa = ramp(t, S('plan') + 0.3, S('plan') + 2.2)
            draw_arrow(dr, cam, SOV_ARROW, JP, 7, pa, dashed=True, head=pa > 0.98)
    # 戦闘の動き（拡大図）
    if near_ and S('mil') - 0.1 <= t < S('mil') + 2.6:
        pa = ramp(t, S('mil') + 0.1, S('mil') + 1.5)
        a_ = [enu(*rail_xy(0.12, 0.0)), enu(*rail_xy(0.5, 0.55)), enu(*rail_xy(0.95, 1.1))]
        draw_arrow(dr, cam, a_, JP, 12, pa, False, head=True)
        draw_troop(dr, cam, *M(*PBLAST), JP, 3, 0.8)
    # 日本軍の進出（広域）
    if (mid or wide) and S('gov') - 0.1 <= t < E('res') + 0.5:
        w1 = ramp(t, S('gov') + 0.2, S('gov') + 1.6)
        draw_arrow(dr, cam, ARR_JILIN, JP, 8, w1, False, head=w1 > 0.98)
        w2 = ramp(t, S('gov') + 0.3, S('gov') + 2.6)
        draw_arrow(dr, cam, ARR_KOREA, JP, 8, w2, False, head=w2 > 0.98)
        w3 = ramp(t, S('gov') + 2.4, S('gov') + 4.4)
        draw_arrow(dr, cam, ARR_QQ, JP, 8, w3, False, head=w3 > 0.98)
        if t < E('res') - 1.0:
            pass
    # 夜の暗さ（地図と部隊だけ。名札・字幕は暗くしない）
    img = tint(img, (4, 10, 30), night(sc, t)); dr = ImageDraw.Draw(img)
    img = blast_layers(img, cam, sc, t); dr = ImageDraw.Draw(img)

    # ---- 地名・海・川の名前 ----
    if wide or mid:
        for key, nm, dx, dy in [('mukden', '奉天', 62, 8), ('changchun', '長春', -50, -8), ('yingkou', '営口', -50, 14), ('jilin', '吉林', 50, -2),
                                ('harbin', 'ハルビン', 0, -32), ('qiqihar', 'チチハル', 0, -32), ('jinzhou', '錦州', -48, -8)]:
            if key == 'jilin' and not (t > S('gov') - 0.5): continue
            if key in ('harbin', 'qiqihar') and mid: continue
            if key == 'harbin' and S('gov') + 0.4 <= t < S('gov') + 3.4: continue
            if key == 'qiqihar' and t >= S('gov') - 0.5: dx, dy = 75, -4        # 矢印・名札と重ならない右側へ
            label_city(dr, cam, key, nm, dx, dy, 26 if wide else 30)
        label_city(dr, cam, 'lushun', '旅順・大連', 100, 26, 25)
        if wide:
            for nm, lon, lat, col in [('黄海', 124.4, 39.2, (150, 200, 235)), ('日本海', 131.8, 39.5, (150, 200, 235))]:
                q = cam.p(*M(lon, lat), cam.u)
                if q and 200 < q[1] < 1480: text(dr, q[:2], nm, 28, col, sw=3)
            for nm, lon, lat in [('鴨緑江', 126.5, 40.55), ('黒竜江', 131.2, 47.5)]:
                if nm == '黒竜江' and t > S('ev') + 1: continue
                q = cam.p(*M(lon, lat), cam.u)
                if q and 200 < q[1] < 1480: text(dr, q[:2], nm, 24, (150, 200, 235), sw=3)
            q = cam.p(*M(127.3, 37.5), cam.u)
            if q and 200 < q[1] < 1480: text(dr, q[:2], '朝鮮', 28, (225, 230, 215), sw=3)
            q = cam.p(*M(130.6, 52.0), cam.u)
            if q and 200 < q[1] < 1480 and t < S('ev') + 1: text(dr, q[:2], 'ソ連', 28, (225, 230, 215), sw=3)
    # ---- 名札 ----
    img_dr = dr
    if wide and S('bg') - 0.1 <= t < E('plan') + 0.2:
        k_ = tag(cam, dr, *KWA, '関東軍（本庄繁司令官）', JP, -190, 58, 28, sub='満州にいた日本軍')
        tag(cam, dr, *NEA, '張学良の東北軍', CN, -250, -90, 28)
    if wide and S('plan') + 0.8 <= t < E('plan') + 0.2:
        tag(cam, dr, *SOV_ARROW[2], 'ソ連に備える', GOLD, 160, -20, 28)
    if near_ and S('ev') + 5.0 <= t < S('mil') + 1.9:
        camp = MP(CAMP); cx = sum(p[0] for p in camp) / 4; cy = sum(p[1] for p in camp) / 4
        q = cam.p(cx, cy, 0.0)
    img = img_dr._image if hasattr(img_dr, '_image') else img
    img = closeup_labels(img, cam, sc, t)
    img = wide_labels(img, cam, sc, t)
    # 凡例（結果パネルが出るときにフェードアウト。拡大図では隠す）
    lk = (1.0 - sm((t - (S('res') + 2.3)) / 0.5)) * sm((cam.d - 8.0) / 2.5)
    if lk > 0.01:
        lg = Image.new('RGBA', (W, H), (0, 0, 0, 0)); legend(ImageDraw.Draw(lg))
        if lk < 0.999: lg.putalpha(lg.getchannel('A').point(lambda v: int(v * lk)))
        img = Image.alpha_composite(img.convert('RGBA'), lg)
    img = overlays(sc, t, img, cam)
    return img

def ov_layer(): 
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); return ov, ImageDraw.Draw(ov)

def clampx(x, half, margin=24):
    """名札の中心 x を、画面の端（左右 margin px）から出ない位置に収める"""
    return max(margin + half, min(W - margin - half, x))

def closeup_labels(img, cam, sc, t):
    if cam.d > 0.45: return img
    S, E = sc.S, sc.E
    ov, d = ov_layer()
    qb = cam.p(*M(*PBLAST), 0.0)
    camp = MP(CAMP); cx = sum(p[0] for p in camp) / 4; cy = sum(p[1] for p in camp) / 4
    qc = cam.p(cx, cy, 0.0); qf = cam.p(*M(*CAMP_FOOT), 0.0)
    qm = cam.p(*M(*MUK), 0.0)
    if qb and qc and qf and qm:
        in_mil = S('mil') - 0.1 <= t < S('mil') + 2.4
        in_ev = S('ev') + 3.0 <= t < S('mil') - 0.1
        LN = ((18, 22, 30), (246, 238, 208))
        if in_ev or in_mil:
            # 北大営の名札（北大営は線路の東側＝爆破地点の右側）
            sub = '約7,000人' if in_mil else None
            cxp, cyp = clampx(qc[0] + 120, 150), qc[1] - 150
            chip(d, (cxp, cyp), '北大営（中国軍）', 30, CN, sub=sub)
            d.line([(cxp - 60, cyp + 30 + (16 if sub else 0)), (qc[0] + 8, qc[1] - 14)], fill=LN[0], width=7)
            d.line([(cxp - 60, cyp + 30 + (16 if sub else 0)), (qc[0] + 8, qc[1] - 14)], fill=LN[1], width=3)
        if S('ev') + 3.0 <= t < S('mil') + 2.4:
            # 約800m（爆破地点から北大営の西端まで。線路から東へ直角に測る）
            ax, ay = qb[0], qb[1]; bx, by = qf[0], qf[1]
            L = math.hypot(bx - ax, by - ay) or 1.0
            ux, uy = (bx - ax) / L, (by - ay) / L; nx_, ny_ = -uy, ux
            off = 26
            p0 = (ax + nx_ * off, ay + ny_ * off); p1 = (bx + nx_ * off, by + ny_ * off)
            d.line([p0, p1], fill=(250, 245, 225), width=4)
            for pp in (p0, p1):
                d.line([(pp[0] - nx_ * 12, pp[1] - ny_ * 12), (pp[0] + nx_ * 12, pp[1] + ny_ * 12)], fill=(250, 245, 225), width=4)
            d.text(((p0[0] + p1[0]) / 2 + nx_ * 34, (p0[1] + p1[1]) / 2 + ny_ * 34), '約800m', font=F(28), fill=(250, 245, 225), anchor='mm', stroke_width=3, stroke_fill=(8, 14, 26))
        if S('ev') + 3.0 <= t < S('mil') + 2.4:
            # 柳条湖の名札（線路の西側＝左下。画面の端で切れないよう寄せる）
            px_, py_ = clampx(qb[0] - 210, 112), qb[1] + 70
            chip(d, (px_, py_), '柳条湖', 28, GOLD, sub='南満州鉄道の線路')
            d.line([(qb[0] - 12, qb[1] + 6), (px_ + 100, py_ - 20)], fill=LN[0], width=7)
            d.line([(qb[0] - 12, qb[1] + 6), (px_ + 100, py_ - 20)], fill=LN[1], width=3)
        if S('ev') + 3.0 <= t < S('mil') + 1.95:      # 名札が柳条湖の名札と重なる前に消す
            qt = cam.p(*M(MUK[0], MUK[1] + 0.035), 0.0)
            if qt: chip(d, (max(95, qt[0] - 120), min(qt[1] - 30, 1352)), '奉天', 28, NEUT)      # 字幕枠（上端約1400）に隠れないよう上に寄せる
    return Image.alpha_composite(img.convert('RGBA'), ov)

def wide_labels(img, cam, sc, t):
    S, E = sc.S, sc.E
    ov, d = ov_layer()
    if cam.d <= 1.5 or not (True): pass
    if cam.d > 1.5 and cam.d <= 6.5:
        # 中ぐらいの拡大：奉天・長春・営口の名札（占領の日付）
        pass
    if cam.d > 6 and S('gov') + 0.3 <= t < S('res') + 2.4:
        if S('gov') + 0.8 <= t < S('gov') + 3.3:
            tag(cam, ImageDraw.Draw(ov), *ARR_JILIN[1], '第2師団', JP, 30, -95, 28, sub='9月21日')
            tag(cam, ImageDraw.Draw(ov), 124.3, 40.3, '朝鮮軍（日本軍）', JP, 190, 55, 28, sub='混成第39旅団・9月21日')
        if S('res') - 0.1 <= t < S('res') + 2.4:          # 日付札（1931年11月〜）が出る時刻に合わせる
            tag(cam, ImageDraw.Draw(ov), *CITYPOS['qiqihar'], '11月19日', JP, -140, -30, 26)
        if S('res') + 0.9 <= t < S('res') + 2.4:
            tag(cam, ImageDraw.Draw(ov), *CITYPOS['qiqihar'], '主力は撤退、一部が残る', GOLD, -230, 70, 26)
    return Image.alpha_composite(img.convert('RGBA'), ov)

def legend(dr):
    x0, y0 = 40, 1258
    dr.rounded_rectangle((x0, y0, x0 + 800, y0 + 128), 14, fill=(8, 16, 30), outline=(110, 150, 190), width=2)
    for k, (col, txt) in enumerate([(C_JP, '日本側の占領・支配が及んだ範囲（都市・鉄道沿線）'), (C_CN, '中国側の支配地域')]):
        yy = y0 + 25 + 36 * k
        dr.rectangle((x0 + 18, yy - 13, x0 + 50, yy + 13), fill=col, outline=(235, 235, 235), width=2)
        dr.text((x0 + 66, yy), txt, font=F(27), fill=(255, 255, 255), anchor='lm')
    yy = y0 + 25 + 36 * 2
    dr.text((x0 + 18, yy), '※点と線で示したおおよその略図です', font=F(24), fill=(210, 222, 236), anchor='lm')

# ---------- オーバーレイ（字幕・タイトル・数字パネル） ----------
def line_at(sc, t):
    for i, l in sc.lines.items():
        if sc.S(i) - 0.05 <= t <= sc.E(i) + 0.35: return i
    return None

SPLIT_AT = {4: 3.80}      # 長い文の字幕を切り替える位置（音声の読点の無音に合わせた、文の頭からの秒数）
def subtitle_chunks(sc, i):
    l = sc.lines[i]; disp = l['display'].replace('\n', ' ')
    a, b = sc.S(i), sc.E(i) + 0.3
    if i in SPLIT_AT and '、' in disp:
        k = disp.index('、') + 1
        sp = a + SPLIT_AT[i]
        return [(a, sp, disp[:k]), (sp, b, disp[k:])]
    return [(a, b, disp)]

def fit_font(s, size, maxw, lo=22):
    mdr = ImageDraw.Draw(Image.new('RGB', (4, 4)))
    while size > lo and mdr.textlength(s, font=F(size)) > maxw: size -= 2
    return size

def overlays(sc, t, img, cam):
    img = img.convert('RGBA')
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rounded_rectangle((60, 150, W - 60, 330), 24, fill=(6, 14, 28, 200), outline=(120, 170, 210, 255), width=3)
    d.text((W // 2, 200), sc.series, font=F(38), fill=(190, 215, 240), anchor='mm')
    d.text((W // 2, 275), sc.theme, font=F(fit_font(sc.theme, 84, W - 160)), fill=(255, 255, 255), anchor='mm', stroke_width=2, stroke_fill=(10, 20, 40))
    ch = sc.date_chip(t)
    if ch:
        fs = fit_font(ch, 34, W - 120, 26); f = F(fs); bb = d.textbbox((W // 2, 385), ch, font=f, anchor='mm')
        d.rounded_rectangle((bb[0] - 18, bb[1] - 8, bb[2] + 18, bb[3] + 8), 14, fill=(12, 24, 44, 220), outline=(255, 214, 102, 255), width=2)
        d.text((W // 2, 385), ch, font=f, fill=(255, 226, 140), anchor='mm')
    img = Image.alpha_composite(img, ov)
    # 動画の最初の注意書き（約0.5〜5.5秒）
    if getattr(sc, 'notice_open', ''):
        k = min(sm((t - 0.1) / 0.4), 1 - sm((t - 5.1) / 0.4))
        if k > 0.01:
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
            rows = sc.notice_open.split('。', 1); rows = [rows[0] + '。'] + ([rows[1]] if len(rows) > 1 and rows[1] else [])
            d.rounded_rectangle((50, 428, W - 50, 428 + 24 + 52 * len(rows)), 16, fill=(40, 30, 10, int(228 * k)), outline=(255, 214, 102, int(255 * k)), width=3)
            for r_i, r_ in enumerate(rows):
                d.text((W // 2, 428 + 38 + 52 * r_i), r_, font=F(fit_font(r_, 36, W - 130, 28)), fill=(255, 240, 205, int(255 * k)), anchor='mm')
            img = Image.alpha_composite(img, ov)
    img = bubbles(sc, t, img, cam)
    if sc.S('res') + 2.2 <= t:
        img = result_panel(sc, t, img)
    if sc.S('next') - 0.2 <= t:
        img = next_card(sc, t, img)
    i = line_at(sc, t)
    if i is not None:
        chunks = subtitle_chunks(sc, i)
        for a, b, c in chunks:
            if a - 0.02 <= t <= b + 0.02 or (c is chunks[-1][2] and t > a):
                img = draw_sub(img, sc.lines[i], c)
                break
    return img.convert('RGB')

def bubbles(sc, t, img, cam):
    """爆破地点の二つの吹き出し（セリフ5・6）。断定的な矢印・赤線は使わない"""
    S, E = sc.S, sc.E
    q = cam.p(*M(*PBLAST), 0.0)
    if not q: return img
    items = [(sc.S('qi') + 0.15, E('q') - 0.1, '関東軍の発表：中国軍のしわざ', None, 520, (255, 250, 238), (110, 100, 90)),
             (sc.S('q') + 0.15, E('q') - 0.1, '戦後の証言などで、関東軍の一部が\n爆破したことが分かっている', 'のちに分かったこと', 660, (255, 240, 196), (150, 120, 40))]
    for a, b, txt, head, ycen, fill, line in items:
        k = min(sm((t - a) / 0.35), 1 - sm((t - (b + 0.2)) / 0.4))
        if k <= 0.01: continue
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        rows = txt.split('\n'); fs = min(fit_font(r, 38, W - 190, 28) for r in rows)
        lh = fs + 10; hh = lh * len(rows) + 30 + (40 if head else 0)
        y0 = ycen - hh / 2 + (1 - k) * 18; x0, x1 = 60, W - 60
        tail_y = y0 + hh if ycen < q[1] else y0
        base_y = tail_y; tip = (q[0], q[1] - 26 if ycen < q[1] else q[1] + 26)
        bx = max(x0 + 60, min(x1 - 60, q[0]))
        d.polygon([(bx - 24, base_y + (-2 if ycen < q[1] else 2)), (bx + 24, base_y + (-2 if ycen < q[1] else 2)), tip], fill=fill + (int(255 * k),), outline=line + (int(255 * k),))
        d.rounded_rectangle((x0, y0, x1, y0 + hh), 22, fill=fill + (int(255 * k),), outline=line + (int(255 * k),), width=5)
        d.rectangle((bx - 22, base_y - 6 if ycen < q[1] else base_y - 2, bx + 22, base_y + 6 if ycen < q[1] else base_y + 2), fill=fill + (int(255 * k),))
        yy = y0 + 15
        if head:
            d.text((W // 2, yy + 18), head, font=F(28), fill=(110, 80, 20, int(255 * k)), anchor='mm'); yy += 40
        for r in rows:
            d.text((W // 2, yy + lh / 2), r, font=F(fs), fill=(30, 26, 20, int(255 * k)), anchor='mm'); yy += lh
        img = Image.alpha_composite(img, ov)
    return img

def draw_sub(img, line, s):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    quote = line['voice'] == '中性'
    rows = wrap(s, 16)[:2]
    size = 62 if not quote else 58
    size = min([size] + [fit_font(r_, size, W - 150, 44) for r_ in rows])
    lh = size + 16; h = lh * len(rows) + 40 + (46 if quote else 0)
    y0 = 1500 - h // 2
    box = (50, y0, W - 50, y0 + h)
    if quote:
        d.rounded_rectangle(box, 22, fill=(40, 28, 6, 225), outline=(255, 214, 102, 255), width=6)
        d.text((W // 2, y0 + 30), line.get('speaker', ''), font=F(30), fill=(255, 214, 102), anchor='mm')
        base = y0 + 46 + 20
        rows = ['「' + rows[0]] + rows[1:]
        rows[-1] = rows[-1] + '」'
        col = (255, 240, 200)
    else:
        d.rounded_rectangle(box, 22, fill=(4, 10, 22, 205), outline=(110, 150, 190, 255), width=3)
        base = y0 + 20; col = (255, 255, 255)
    for k, r in enumerate(rows):
        d.text((W // 2, base + lh * k + lh // 2), r, font=F(size), fill=col, anchor='mm')
    return Image.alpha_composite(img, ov)

# ---------- 結果パネル ----------
RANGE_HI = {'JP': 25, 'CN': 500}      # 資料による数字の幅の上限（棒のうす色の部分）
def result_panel(sc, t, img):
    S = sc.S('res') + 3.2                   # 占領（錦州・ハルビン）を2秒以上見せてから結果パネル（約48.5秒〜）
    a = sm((t - (S - 0.4)) / 0.5)           # 暗くなり始めを0.4秒遅らせた
    ak = sm((t - (S + 0.1)) / 0.35)          # 背景が暗くなってから棒と文字を出す（透けて見えないように）
    kb = a * (1 - sm((t - (sc.S('next') + 0.15)) / 0.3))
    k = ak * (1 - sm((t - (sc.S('next') - 0.35)) / 0.3))
    if kb <= 0.01: return img
    # 暗い地は完全に不透明（255）。棒と文字は別層に不透明で描き、層全体に透明度kを掛けて重ねる（地図が透けない）
    gr = Image.new('RGBA', (W, H), (4, 8, 18, int(255 * kb)))
    img = Image.alpha_composite(img, gr)
    if k <= 0.01: return img
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    items = sc.result_items
    cam = Cam(0, 0.7, 8.6, 36); cam.cy = H * 0.52
    d2 = ImageDraw.Draw(ov)
    d2.text((W // 2, 520), sc.result_title, font=F(fit_font(sc.result_title, 42, W - 100, 28)), fill=(255, 255, 255, 255), anchor='mm')
    d2.text((W // 2, 575), '明るい色＝少ない方の数字　暗い色＝多い方の数字', font=F(fit_font('明るい色＝少ない方の数字　暗い色＝多い方の数字', 28, W - 60, 22)), fill=(200, 214, 230, 255), anchor='mm')
    n = len(items)
    hi = [max(it[1], RANGE_HI.get(it[3], it[1])) for it in items]; vmax = max(hi)
    COL = {'JP': JP, 'CN': CN}
    for i, it in enumerate(items):
        nm, val, disp, key = it[0], it[1], it[2], it[3]
        grow = sm((t - S - 0.1 - 0.25 * i) / 0.7) * k
        x = (i - (n - 1) / 2) * 3.6
        col = COL[key]
        def bar(h_, light):
            """棒を描く。light=True はうすい色（上限）。背景を透かさないよう、パネルの地の色と混ぜた不透明な色で描く"""
            faces = box_faces(x, 0, 0, 1.0, 1.0, max(0.02, h_), 0)
            its = []
            for f in faces:
                pr = [cam.p(*q) for q in f]
                if any(q is None for q in pr): continue
                its.append((sum(q[2] for q in pr) / 4, [(q[0], q[1]) for q in pr], shade(f)))
            its.sort(key=lambda z: -z[0])
            for _, pts, sh in its:
                c = tuple(min(255, int(col[j] * (0.45 + 0.75 * sh))) for j in range(3))
                if light: c = mix(c, (4, 8, 18), 0.62)
                d2.polygon(pts, fill=c + (255,), outline=(20, 8, 8, 255) if not light else mix(c, (255, 255, 255), 0.25) + (255,))
        hgt_hi = hi[i] / vmax * 2.6 * grow; hgt = val / vmax * 2.6 * grow
        if hi[i] > val: bar(hgt_hi, True)
        bar(hgt, False)
        q = cam.p(x, 0, max(0.02, hgt_hi))
        if q:
            rows_ = disp.split('\n')
            for r_i, r_ in enumerate(rows_):
                d2.text((q[0], q[1] - 58 - 46 * (len(rows_) - 1 - r_i)), r_, font=F(38), fill=(255, 226, 140, 255), anchor='mm')
        q0 = cam.p(x, -0.9, 0)
        if q0:
            for r_i, r_ in enumerate(nm.split('\n')):
                d2.text((q0[0], q0[1] + 40 + 38 * r_i), r_, font=F(34), fill=(255, 255, 255, 255), anchor='mm')
    yy = 1290
    for r in [r for r in sc.result_note.split('\n') if r]:
        d2.text((W // 2, yy), r, font=F(fit_font(r, 32, W - 100, 22)), fill=(210, 222, 236, 255), anchor='mm'); yy += 46
    al = ov.getchannel('A').point([int(i * k + 0.5) for i in range(256)])
    ov.putalpha(al)
    return Image.alpha_composite(img, ov)

def next_card(sc, t, img):
    a = sm((t - (sc.S('next') - 0.1)) / 0.55)
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rectangle((0, 0, W, H), fill=(4, 8, 18, int(200 * a)))
    d.rounded_rectangle((90, 560, W - 90, 960), 30, fill=(10, 22, 42, int(255 * a)), outline=(255, 214, 102, int(255 * a)), width=5)
    d.text((W // 2, 640), '次回予告（%s）' % sc.next_when, font=F(44), fill=(255, 226, 140, int(255 * a)), anchor='mm')
    d.text((W // 2, 740), sc.next_no, font=F(60), fill=(255, 255, 255, int(255 * a)), anchor='mm')
    d.text((W // 2, 850), sc.next_title, font=F(fit_font(sc.next_title, 74, W - 240)), fill=(255, 255, 255, int(255 * a)), anchor='mm')
    y = 1000
    cr = [(getattr(sc, 'credit', ''), 34), (getattr(sc, 'credit2', '') if sc.cards else '', 28)]
    cr = [c for c in cr if c[0]]
    nc = getattr(sc, 'notice_close', ''); rows = [r for r in nc.split('\n') if r]
    nrow = len(rows)
    d.rounded_rectangle((50, y, W - 50, y + 30 + 54 * len(cr) + (20 + 52 * nrow if nrow else 0)), 16, fill=(10, 18, 34, int(235 * a)), outline=(140, 160, 190, int(255 * a)), width=2)
    yy = y + 40
    for s_, fs in cr:
        d.text((W // 2, yy), s_, font=F(fs), fill=(215, 226, 238, int(255 * a)), anchor='mm'); yy += 54
    if nrow:
        d.rounded_rectangle((70, yy - 18, W - 70, yy + 18 + 52 * (nrow - 1) + 14), 12, fill=(40, 30, 10, int(235 * a)), outline=(255, 214, 102, int(255 * a)), width=3)
        for k_, r in enumerate(rows):
            d.text((W // 2, yy + 8 + 52 * k_), r, font=F(fit_font(r, 32, W - 160, 28)), fill=(255, 240, 205, int(255 * a)), anchor='mm')
    # 上海の位置の目印
    sh = cam_for_pin(sc, t)
    if sh is not None:
        q = sh
        pulse = 0.5 + 0.5 * math.sin(t * 4.0)
        k2 = sm((t - (sc.total - 1.7)) / 0.5) * a
        if k2 > 0.02:
            r = 22 + 8 * pulse
            d.ellipse((q[0] - r, q[1] - r, q[0] + r, q[1] + r), outline=(255, 226, 140, int(255 * k2)), width=5)
            d.ellipse((q[0] - 8, q[1] - 8, q[0] + 8, q[1] + 8), fill=(255, 226, 140, int(255 * k2)))
            d.text((q[0] + 52, q[1]), '上海', font=F(40), fill=(255, 255, 255, int(255 * k2)), anchor='lm', stroke_width=4, stroke_fill=(8, 14, 26))
    return Image.alpha_composite(img, ov)

def cam_for_pin(sc, t):
    cam = camera(sc, t); q = cam.p(*M(*CITYPOS['shanghai']), 0.0)
    return (q[0], q[1]) if q else None

# ---------- メイン ----------
def build_scenario(lines_path, timings_path):
    meta = json.load(open(lines_path, encoding='utf-8'))
    lines = meta['lines']; tm = json.load(open(timings_path, encoding='utf-8'))
    sc = Scenario(lines, tm)
    sc.roles = meta['roles']
    sc.series, sc.theme = meta['series'], meta['theme']
    sc.result_items = [tuple(x) for x in meta['result_items']]; sc.result_title = meta['result_title']; sc.result_note = meta.get('result_note', '')
    sc.next_title, sc.next_no, sc.next_when = meta['next_title'], meta['next_no'], meta.get('next_when', '来週金曜')
    sc.credit = meta.get('credit', ''); sc.credit2 = meta.get('credit2', '')
    sc.notice_open = meta.get('notice_open', ''); sc.notice_close = meta.get('notice_close', '')
    sc.cards = []                      # 第1回は写真を使わない
    chips = meta['date_chips']
    def date_chip(t):
        cur = None
        for lid, tx in chips:
            if t >= sc.S(lid) - 0.1: cur = tx
        return cur
    sc.date_chip = date_chip
    return sc

if __name__ == '__main__':
    lines_path, timings_path, out, voice = sys.argv[1:5]
    BG = make_bg()
    sc = build_scenario(lines_path, timings_path)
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
