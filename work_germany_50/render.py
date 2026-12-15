#!/usr/bin/env python3
"""疑似3D（透視投影）で描く解説動画レンダラ（WW2ドイツ 第50回 ドレスデン爆撃：ドイツ中心のヨーロッパの略図）。
work_germany_33/render.py の仕組み（Cam・poly_clip・fit_font・注意書き・次回予告）を流用し、この回専用に作り直したもの。
- 前線・支配地域は描かない（2月13〜15日の正確な前線は資料で確認できていないため）。都市はピンだけ。
- 写真は使わない。鉤十字・SSルーン・国籍マーク・旗は描かない。炎・爆発・流血・人の絵は描かない。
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

# ---------- 色 ----------
SEA_TOP, SEA_BOT = (10, 22, 42), (18, 52, 78)             # 地図の外側の背景
PLATE_SEA, PLATE_SIDE = (26, 62, 94), (14, 34, 54)         # 海（地図の板）
LAND_TOP, LAND_SIDE, LAND_LINE = (82, 96, 84), (48, 58, 52), (140, 156, 138)   # 陸（中立の緑灰色。陣営の色分けはしない）
WATER, WATER_LINE, RIVER = (26, 62, 94), (90, 150, 190), (96, 160, 214)
C_GER, C_SOV = (98, 116, 142), (128, 92, 80)               # series.md の色（枢軸＝青みの灰色／ソ連＝赤茶）
C_RAF, C_USA = (64, 124, 214), (110, 184, 230)             # 英空軍・米軍の爆撃機（青系。区別は国名ラベル）
C_SOV_ARROW = (176, 118, 100)                              # ソ連軍の矢印（C_SOV を地図上で読めるよう少し明るくした赤茶）
GOLD, CREAM = (255, 214, 102), (250, 240, 200)
def mix(a, b, t): return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def lerp(a, b, t): return a + (b - a) * t

# ---------- 地図データ（経度,緯度）→ 地図座標（緯度51°付近の縮尺で東西を縮める） ----------
def M(lon, lat): return ((lon - 13.0) * 0.63, lat - 51.0)
def MP(pts): return [M(*p) for p in pts]

LON0, LON1, LAT0, LAT1 = -12, 42, 36, 63
PLATE = MP([(LON0, LAT0), (LON1, LAT0), (LON1, LAT1), (LON0, LAT1)])
# 陸地（略図）。海岸線はおおよその形。
MAINLAND = MP([
 (-8.9,37.0),(-9.5,38.7),(-8.8,41.5),(-9.2,43.0),(-3.0,43.5),(-1.8,43.4),(-1.2,45.5),(-2.2,47.2),(-4.6,47.9),(-4.7,48.5),(-1.6,48.6),(-1.8,49.6),
 (-1.2,49.4),(0.2,49.5),(1.6,50.4),(3.0,51.2),(4.0,51.8),(4.8,53.0),(7.0,53.6),(8.6,53.9),(8.2,55.0),(8.1,56.7),(9.5,57.2),(10.6,57.7),(10.3,56.0),
 (9.7,55.0),(10.8,54.0),(12.2,54.2),(13.8,54.0),(14.3,53.9),(16.0,54.3),(18.4,54.7),(19.7,54.4),(21.2,55.1),(21.1,56.5),(21.5,57.5),(22.6,57.6),
 (23.5,57.0),(24.4,57.2),(24.3,58.5),(23.5,59.2),(25.5,59.5),(28.0,59.5),(30.0,59.9),(30.0,60.5),(27.5,60.4),(25.0,60.2),(23.0,59.9),(21.5,61.0),
 (21.3,62.5),(22.3,63.0),(42,63),(42,36.5),(36,36.2),(30,36.5),(28,36.8),(26.5,38.5),(26.5,40.0),(25.0,40.9),(23.5,40.0),(24.0,38.2),(23.0,36.4),
 (21.7,36.8),(21.0,38.5),(19.5,40.3),(19.4,41.9),(17.5,42.8),(15.5,44.0),(14.5,45.2),(13.7,45.7),(12.3,45.3),(12.4,44.3),(13.6,43.6),(14.5,42.2),
 (16.0,41.9),(18.5,40.2),(17.2,40.4),(16.6,39.6),(17.1,39.0),(16.5,38.4),(15.7,38.0),(15.7,39.5),(15.6,40.0),(14.0,40.8),(12.5,41.5),(11.0,42.5),
 (10.3,43.8),(8.8,44.4),(7.5,43.8),(6.0,43.1),(3.2,43.3),(3.0,42.0),(0.8,41.0),(-0.3,39.4),(-0.8,37.6),(-2.2,36.8),(-4.4,36.7),(-5.4,36.0),(-6.3,36.5)])
SCANDI = MP([(6.0,58.3),(5.2,59.5),(5.0,61.0),(6.0,62.5),(8.0,63.0),(17.5,63.0),(17.5,61.5),(18.8,60.2),(18.4,59.4),(16.8,58.6),(16.7,57.0),(15.5,56.2),
 (14.3,55.5),(13.0,55.4),(12.7,56.2),(11.9,57.7),(11.2,59.0),(10.5,59.5),(8.5,58.3),(6.5,58.1)])
BRITAIN = MP([(-5.5,50.1),(-3.5,50.3),(-1.0,50.7),(1.4,51.2),(1.7,52.6),(0.2,53.0),(0.0,53.7),(-1.5,55.0),(-2.2,56.0),(-1.8,57.5),(-3.5,58.6),(-5.0,58.6),
 (-6.0,57.5),(-5.5,56.0),(-4.8,55.0),(-3.2,54.7),(-3.0,53.4),(-4.5,53.3),(-4.1,52.4),(-5.2,51.8),(-3.0,51.4),(-4.5,50.9)])
IRELAND = MP([(-10.0,52.0),(-9.5,54.2),(-8.0,55.2),(-6.2,55.2),(-6.0,54.0),(-6.2,52.2),(-8.0,51.6)])
ZEALAND = MP([(11.2,55.3),(12.5,55.5),(12.5,56.1),(11.2,55.9)])
SICILY = MP([(12.5,38.0),(15.6,38.3),(15.2,36.8),(12.9,37.5)])
SARDINIA = MP([(8.2,41.0),(9.7,41.0),(9.6,39.2),(8.5,39.0)])
LANDS = [MAINLAND, SCANDI, BRITAIN, IRELAND, ZEALAND, SICILY, SARDINIA]
BLACK_SEA = MP([(28.0,41.1),(28.3,43.5),(29.0,44.8),(30.2,45.5),(31.8,46.6),(33.5,46.0),(33.6,45.2),(32.5,45.4),(33.0,44.5),(34.5,44.7),(35.5,45.3),
 (36.7,45.3),(37.5,44.6),(39.5,43.4),(41.5,41.8),(42.0,41.5),(42.0,40.8),(36.0,41.5),(32.0,41.8),(29.1,41.2)])
RIVERS = {
 'elbe': MP([(15.6,50.7),(14.4,50.4),(14.1,50.7),(13.74,51.05),(13.1,51.4),(12.2,51.9),(11.6,52.1),(11.0,53.0),(10.2,53.5),(9.2,53.7),(8.7,53.9)]),
 'rhine': MP([(9.5,47.5),(7.6,47.6),(7.8,49.0),(8.3,49.9),(7.6,50.4),(7.0,50.8),(6.8,51.4),(6.0,51.9),(4.5,51.9)]),
}
MOUNTAINS = MP([(6.5,45.9),(8.0,46.3),(9.5,46.4),(11.0,46.6),(12.5,47.0),(14.0,47.2),(19.0,49.3),(21.0,49.2),(23.0,48.5),(25.0,47.7),(25.5,46.0),(-1.0,42.8),(0.5,42.7),(2.0,42.5)])

# 都市（ピン）：(キー, 名前, 経度, 緯度, ラベルの位置(dx,dy), この距離(cam.d)以下のときだけラベルを出す)
CITIES = [
 ('dresden',  'ドレスデン', 13.74, 51.05, (0, -52),   99),
 ('berlin',   'ベルリン',   13.40, 52.52, (0, -34),   26),
 ('leipzig',  'ライプツィヒ', 12.37, 51.34, (-100, 8),  16),
 ('prague',   'プラハ',     14.42, 50.08, (62, 34),   16),
 ('london',   'ロンドン',   -0.13, 51.51, (-70, 4),   26),
 ('paris',    'パリ',       2.35, 48.86,  (0, 32),    26),
 ('hamburg',  'ハンブルク', 9.99,  53.55, (0, -34),   16),
 ('remagen',  'レマーゲン', 7.23,  50.57, (-92, 4),   99),
]
SEA_LABELS = [('北海', 3.0, 55.6), ('バルト海', 18.0, 55.6), ('大西洋', -8.0, 47.0), ('地中海', 8.0, 38.5), ('黒海', 35.0, 43.3)]
COUNTRY_LABELS = [('イギリス', -2.0, 53.0), ('フランス', 2.0, 46.8), ('ドイツ', 8.6, 48.1), ('イタリア', 12.0, 43.0)]
RIVER_LABELS = {'elbe': ('エルベ川', 10.5, 52.6), 'rhine': ('ライン川', 8.45, 49.55)}

# 爆撃機の簡易模型の進路（略図。出発点は英国、目標はドレスデン）
DRES = (13.74, 51.05)
R_RAF = MP([(0.2, 52.3), (4.0, 52.4), (8.5, 52.1), (11.6, 51.9), DRES])      # 終盤はライプツィヒの北側を通る（名札に重ねない）
R_USA = MP([(0.5, 50.9), (4.5, 50.2), (9.0, 50.5), (12.3, 50.8), DRES])
# ソ連軍の進撃の向きを示す矢印（東から。始点はヴィスワ川付近＝東経21度前後、矢の先はブレスラウ（東経17.0度）より西の東経16.3度）。前線の線ではない
R_SOV = MP([(21.6, 51.95), (20.0, 51.75), (18.2, 51.5), (16.3, 51.3)])

# ---------- カメラ ----------
FPX = 1000.0
class Cam:
    def __init__(s, tx, ty, d, el):
        s.tx, s.ty, s.d, s.el = tx, ty, d, el
        e = math.radians(el); s.c, s.s = math.cos(e), math.sin(e)
        s.C = (tx, ty - d * s.c, d * s.s); s.cy = H * 0.46
    def p(s, x, y, z=0.0):
        vx, vy, vz = x - s.C[0], y - s.C[1], z - s.C[2]
        yc = vy * s.s + vz * s.c; zc = vy * s.c - vz * s.s
        if zc < 0.04: return None
        return (W / 2 + FPX * vx / zc, s.cy - FPX * yc / zc, zc)

# ---------- 描画ヘルパ ----------
def text(dr, xy, s, size, fill=(255,255,255), stroke=(8,14,26), sw=4, anchor='mm'):
    dr.text(xy, s, font=F(size), fill=fill, stroke_width=sw, stroke_fill=stroke, anchor=anchor)

def chip(dr, xy, s, size, color, anchor='mm', fill=(10,20,36), tcol=(255,255,255)):
    f = F(size); bb = dr.textbbox(xy, s, font=f, anchor=anchor)
    pad = 10
    dr.rounded_rectangle((bb[0]-pad, bb[1]-pad//2-2, bb[2]+pad, bb[3]+pad//2+2), 12, fill=fill, outline=color, width=3)
    dr.text(xy, s, font=f, fill=tcol, anchor=anchor)

def poly_pts(cam, pts, z=0.0):
    out = [cam.p(x, y, z) for x, y in pts]
    return None if any(o is None for o in out) else [(o[0], o[1]) for o in out]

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

LH = 0.14       # 陸の高さ（海の板は 0）
ZG = LH + 0.03  # 矢印・ピンなど、地面の上に描くものの高さ

def draw_land(dr, cam):
    # 海の板（側面と上面）
    top = poly_pts(cam, PLATE, 0.0); base = poly_pts(cam, PLATE, -0.3)
    if top and base:
        for i in range(4):
            j = (i + 1) % 4
            dr.polygon([base[i], base[j], top[j], top[i]], fill=PLATE_SIDE)
    tp = poly_clip(cam, PLATE, 0.0)
    if tp: dr.polygon(tp, fill=PLATE_SEA)
    gc = mix(PLATE_SEA, (120, 160, 200), 0.16)               # 経緯線（5度ごと、海の上だけ）
    for lon in range(-10, 41, 5):
        a, b = cam.p(*M(lon, LAT0), 0.003), cam.p(*M(lon, LAT1), 0.003)
        if a and b: dr.line([a[:2], b[:2]], fill=gc, width=1)
    for lat in range(40, 63, 5):
        a, b = cam.p(*M(LON0, lat), 0.003), cam.p(*M(LON1, lat), 0.003)
        if a and b: dr.line([a[:2], b[:2]], fill=gc, width=1)
    for poly in LANDS:                                       # 陸の側面
        n = len(poly)
        tq = poly_pts(cam, poly, LH); bq = poly_pts(cam, poly, 0.0)
        if tq and bq:
            for i in range(n):
                j = (i + 1) % n
                dr.polygon([bq[i], bq[j], tq[j], tq[i]], fill=LAND_SIDE)
    for poly in LANDS:                                       # 陸の上面
        q = poly_clip(cam, poly, LH)
        if q: dr.polygon(q, fill=LAND_TOP, outline=LAND_LINE)
    q = poly_clip(cam, BLACK_SEA, LH + 0.004)
    if q: dr.polygon(q, fill=WATER, outline=WATER_LINE)
    for pts in RIVERS.values():                              # 川
        qq = [cam.p(x, y, LH + 0.01) for x, y in pts]; qq = [a[:2] for a in qq if a]
        if len(qq) > 1: dr.line(qq, fill=RIVER, width=max(3, min(8, int(120 / max(1.5, cam.d)))), joint='curve')
    if cam.d > 6:                                            # 山脈（アルプス・カルパチア・ピレネー：小さな三角）
        for (x, y) in MOUNTAINS:
            b = cam.p(x, y, LH); a = cam.p(x, y, LH + 0.5 * max(0.4, cam.d / 22))
            if a and b:
                w = 34 * 12 / max(10, cam.d)
                dr.polygon([(b[0] - w, b[1]), (b[0] + w, b[1]), (a[0], a[1])], fill=mix(LAND_SIDE, (210, 215, 220), 0.25), outline=LAND_LINE)

def draw_plane(dr, cam, x, y, hd, color, sc=1.0):
    """爆撃機の簡易模型（細い胴体・後退翼・尾翼の薄い板だけ。国籍マークなし）"""
    s = cam.d * 0.03 * sc; z = ZG + 0.5
    q = cam.p(x, y, LH + 0.005)                                 # 地面に落ちる影
    if q: dr.ellipse((q[0] - 18 * sc * 0.8, q[1] - 5, q[0] + 18 * sc * 0.8, q[1] + 5), fill=(20, 40, 36))
    ch, sn = math.cos(hd), math.sin(hd)
    FUS = [(0.58, 0), (0.32, 0.07), (-0.40, 0.06), (-0.62, 0.0), (-0.40, -0.06), (0.32, -0.07)]
    WR = [(0.20, 0.05), (-0.06, 0.74), (-0.24, 0.74), (-0.14, 0.05)]
    TR = [(-0.40, 0.04), (-0.54, 0.27), (-0.64, 0.27), (-0.58, 0.04)]
    parts = [FUS, WR, [(a, -b) for a, b in WR], TR, [(a, -b) for a, b in TR]]
    def prj(pts, zz):
        out = []
        for lx, ly in pts:
            q_ = cam.p(x + (lx * ch - ly * sn) * s, y + (lx * sn + ly * ch) * s, zz)
            if q_ is None: return None
            out.append((q_[0], q_[1]))
        return out
    dark = mix(color, (0, 0, 0), 0.55); lite = tuple(min(255, int(c * 1.05)) for c in color)
    for pts in parts:                                            # 下の面（厚み）→ 上の面
        lo = prj(pts, z - 0.05 * s)
        if lo: dr.polygon(lo, fill=dark)
    for pts in parts:
        up = prj(pts, z)
        if up: dr.polygon(up, fill=lite, outline=mix(color, (0, 0, 0), 0.5))

def route_pos(route, idx):
    idx = max(0.0, min(len(route) - 1.0, idx)); i = int(math.floor(idx)); i = min(i, len(route) - 2); f = idx - i
    a, b = route[i], route[i + 1]
    return (lerp(a[0], b[0], f), lerp(a[1], b[1], f), math.atan2(b[1] - a[1], b[0] - a[0]))

def draw_trail(dr, cam, route, upto, color, dashed=True, width=5, arrow=True, head=26):
    pts = []
    n = int(math.ceil(upto))
    for i in range(0, n + 1):
        pts.append(route_pos(route, min(i, upto))[:2])
    sp = [cam.p(x, y, ZG) for x, y in pts]
    sp = [q for q in sp if q]
    for a, b in zip(sp, sp[1:]):
        if dashed:
            d = math.hypot(b[0]-a[0], b[1]-a[1]); k = max(1, int(d // 22))
            for m in range(k):
                t0, t1 = m / k, (m + 0.55) / k
                seg = [(lerp(a[0], b[0], t0), lerp(a[1], b[1], t0)), (lerp(a[0], b[0], t1), lerp(a[1], b[1], t1))]
                dr.line(seg, fill=(12, 18, 28), width=width + 4); dr.line(seg, fill=color, width=width)
        else:
            dr.line([a[:2], b[:2]], fill=(236, 228, 200), width=width + 6);
    if not dashed:
        for a, b in zip(sp, sp[1:]): dr.line([a[:2], b[:2]], fill=color, width=width)
    if arrow and len(sp) >= 2:
        a, b = sp[-2], sp[-1]; ang = math.atan2(b[1]-a[1], b[0]-a[0]); r = head
        dr.polygon([(b[0]+r*math.cos(ang), b[1]+r*math.sin(ang)), (b[0]+r*0.6*math.cos(ang+2.5), b[1]+r*0.6*math.sin(ang+2.5)), (b[0]+r*0.6*math.cos(ang-2.5), b[1]+r*0.6*math.sin(ang-2.5))],
                   fill=color, outline=(236, 228, 200))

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
    def lin(s, i, t, lo=0.0, hi=1.0):
        a, b = s.S(i), s.E(i)
        return max(0.0, min(1.0, ((t - a) / max(1e-6, b - a) - lo) / (hi - lo)))

# 字幕の画面の切り替わり位置：各セリフの音声（audio/NN.wav）の無音（句読点の間）を調べて決めた、セリフ開始からの秒数。
# 文の途中では切り替えない（2画面のセリフは、timeline.json の screens の境目＝読点・句点の位置）。
CUTS_REL = {2: 5.12, 3: 2.36, 4: 2.80, 5: 5.31, 6: 2.60, 7: 3.40, 8: 3.40}

def cam_keys(sc):
    S, E = sc.S, sc.E
    D = M(*DRES)
    return [
        (0.0,        (*M(10.0, 49.6), 26, 58)),
        (S(2),       (*M(10.0, 49.6), 26, 58)),
        (S(2) + 2.4, (*M(5.0, 51.8), 21, 58)),
        (S(2) + 6.2, (*M(9.0, 51.3), 14, 56)),
        (E(2),       (D[0] - 0.1, D[1] + 0.1, 8.5, 54)),
        (S(3),       (D[0] - 0.1, D[1] + 0.1, 8.5, 54)),
        (S(3) + 2.2, (*M(18.0, 51.6), 10.5, 56)),
        (E(3),       (*M(17.8, 51.6), 11.0, 56)),
        (S(4),       (*M(15.0, 51.3), 11, 55)),
        (S(7),       (D[0], D[1], 8.5, 54)),
        (S(7) + 1.5, (D[0], D[1], 7.5, 52)),
        (E(7),       (D[0], D[1], 7.3, 52)),
        (S(8),       (D[0], D[1], 7.3, 52)),
        (S(8) + 2.6, (*M(9.0, 50.6), 14, 56)),
        (sc.total,   (*M(8.0, 50.5), 12, 56)),
    ]

def camera(sc, t):
    ks = [cam_keys(sc)[0]]
    for tt, v in cam_keys(sc)[1:]: ks.append((max(tt, ks[-1][0] + 0.01), v))
    for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
        if t <= t1:
            u = sm((t - t0) / max(1e-6, t1 - t0))
            return Cam(*[lerp(v0[k], v1[k], u) for k in range(4)])
    return Cam(*ks[-1][1])

# 爆撃機の飛行：(経路, 開始, 終了, 機数, 色)  ※ S(2) からの秒数
def flights(sc):
    a = sc.S(2)
    return [(R_RAF, a + 2.4, a + 8.0, 3, C_RAF), (R_RAF, a + 3.6, a + 9.2, 3, C_RAF),
            (R_USA, a + 4.6, a + 9.9, 3, C_USA), (R_USA, a + 5.3, a + 10.2, 3, C_USA)]

def render(sc, t):
    cam = camera(sc, t)
    img = Image.new('RGB', (W, H)); img.paste(Image.fromarray(BG), (0, 0))
    dr = ImageDraw.Draw(img)
    draw_land(dr, cam)
    S, E = sc.S, sc.E
    far = cam.d > 6
    # ---- ドレスデン周辺を夜の色に（第3の場面のあいだ、やや暗く沈める。炎や光は出さない） ----
    nk = sm((t - (S(2) + 5.0)) / 2.0) * (1 - sm((t - (S(7) - 0.6)) / 0.8))
    if nk > 0.01:
        dq = cam.p(*M(*DRES), LH)
        if dq:
            rad = max(160, min(520, 3200 / cam.d))
            sm_w, sm_h = W // 6, H // 6
            yy, xx = np.mgrid[0:sm_h, 0:sm_w]
            dist = np.hypot((xx * 6 - dq[0]) / rad, (yy * 6 - dq[1]) / (rad * 0.8))
            a_ = (np.clip(1.0 - dist, 0, 1) ** 0.8 * 120 * nk).astype(np.uint8)
            m = Image.fromarray(a_, 'L').resize((W, H), Image.BILINEAR)
            dk = Image.new('RGBA', (W, H), (2, 4, 14, 0)); dk.putalpha(m)
            img = Image.alpha_composite(img.convert('RGBA'), dk).convert('RGB'); dr = ImageDraw.Draw(img)
    # ---- 海・川・国名のラベル ----
    if cam.d >= 12:
        for nm, lon, lat in SEA_LABELS:
            q = cam.p(*M(lon, lat), 0.02)
            if q and 40 < q[0] < W - 40 and 500 < q[1] < 1300: text(dr, q[:2], nm, 26, (140, 190, 228), sw=3)
        for nm, lon, lat in COUNTRY_LABELS:
            q = cam.p(*M(lon, lat), LH + 0.02)
            if q and 40 < q[0] < W - 40 and 500 < q[1] < 1300 and cam.d >= 16: text(dr, q[:2], nm, 26, (196, 208, 190), sw=3)
    if 6 <= cam.d < 16 and (S(3) <= t < S(4) or t >= S(8) - 0.2):
        for key in (['elbe'] if t < S(8) - 0.2 else ['rhine']):
            nm, lon, lat = RIVER_LABELS[key]; q = cam.p(*M(lon, lat), LH + 0.02)
            if q and 40 < q[0] < W - 40: text(dr, q[:2], nm, 26, (150, 205, 240), sw=3)
    # ---- 爆撃機の簡易模型 ----
    for route, ta, tb, n, col in flights(sc):
        if not (ta <= t <= tb + 0.5): continue
        f = max(0.0, min(1.0, (t - ta) / (tb - ta)))
        ph = f * (len(route) - 1)
        draw_trail(dr, cam, route, max(0.01, ph), col, True, 4, arrow=False)
        if t > tb: continue
        planes = []
        for k in range(n):
            lag = 0.0 if k == 0 else 0.22 / (len(route) - 1) * (len(route) - 1) / 5.0
            x, y, hd = route_pos(route, max(0.0, ph - (0.0 if k == 0 else 0.34)))
            side = (0, 1.55, -1.55)[k] * cam.d * 0.035
            planes.append((y, x - math.sin(hd) * side, y + math.cos(hd) * side, hd))
        for _, px, py, hd in sorted(planes, key=lambda a: -a[2]):
            draw_plane(dr, cam, px, py, hd, col, 1.8)
    # ---- ソ連軍の進撃（向きだけを示す矢印。前線の線は描かない） ----
    if S(3) - 0.2 <= t < S(4) - 0.3:                          # 結果パネルを出す前に消す
        pu = sc.lin(3, t, 0.0, 0.55)
        a_on = sm((t - (S(3) - 0.2)) / 0.5)
        if a_on > 0.02:
            draw_trail(dr, cam, R_SOV, max(0.02, pu * (len(R_SOV) - 1)), C_SOV_ARROW, False, 14, arrow=True, head=44)
            if pu * (len(R_SOV) - 1) >= 1.3:
                x, y, _ = route_pos(R_SOV, 1.3)
                tag(cam, dr, x, y, 'ソ連軍の進撃', C_SOV_ARROW, -56, 30)
    # ---- 都市ピン（位置は緯度経度から。色は陣営を表さない） ----
    for key, nm, lon, lat, (ox, oy), dmax in CITIES:
        if key == 'dresden': on = 1.0
        elif key == 'remagen': on = sm((t - (S(8) - 0.3)) / 0.5)
        else: on = 1.0 if (S(2) + 0.5 <= t < S(4) - 0.3) else 0.0      # 結果パネルを出す前に消す
        if on < 0.05: continue
        pin(cam, dr, lon, lat, key == 'dresden')
        if cam.d > dmax or (key == 'dresden' and t < S(2) + 0.3): continue
        if key != 'dresden' and cam.d > 14 and key in ('leipzig', 'prague', 'hamburg'): continue
        q = cam.p(*M(lon, lat), ZG)
        if not q or q[0] + ox < 80: continue                      # 名札が画面の左端で切れるときは出さない
        if key == 'dresden': chip(dr, (q[0] - 105, q[1] + 46), nm, 34, GOLD)      # ベルリン・プラハ・ライプツィヒのピンに重ならない左下
        else: text(dr, (q[0] + ox, q[1] + oy), nm, 27 if cam.d < 14 else 24, (240, 245, 225), sw=3)
    # ---- 地図の注記（前線・支配地域は描かないことの明示） ----
    d_note = (10, 14, 26, 150)
    nt = '地図は略図です。前線・支配地域は描いていません。'
    note = Image.new('RGBA', (W, H), (0, 0, 0, 0)); nd = ImageDraw.Draw(note)
    tw = nd.textlength(nt, font=F(26))
    nd.rounded_rectangle((50, 1318, 50 + tw + 36, 1362), 10, fill=d_note)
    nd.text((68, 1340), nt, font=F(26), fill=(215, 225, 238), anchor='lm')
    img = Image.alpha_composite(img.convert('RGBA'), note)
    img = overlays(sc, t, img, cam)
    return img

def pin(cam, dr, lon, lat, main=False):
    """地面に置いた都市ピン（地面の高さ。海・陸の色分けとは無関係の中立色）"""
    q = cam.p(*M(lon, lat), ZG)
    if not q: return
    r = 12 if main else 8
    col = GOLD if main else CREAM
    if main:
        dr.ellipse((q[0] - r - 12, q[1] - (r + 12) * 0.62, q[0] + r + 12, q[1] + (r + 12) * 0.62), outline=col, width=3)
    dr.ellipse((q[0] - r, q[1] - r * 0.62, q[0] + r, q[1] + r * 0.62), fill=col, outline=(20, 20, 20), width=2)

def tag(cam, dr, x, y, s, col, dy=-34, size=30):
    q = cam.p(x, y, ZG)
    if q: chip(dr, (q[0], q[1] + dy), s, size, col)

BG = None
def make_bg():
    g = np.zeros((H, W, 3), dtype=np.uint8)
    for y in range(H):
        t = y / H
        g[y, :, :] = [int(SEA_TOP[i] * (1 - t) + SEA_BOT[i] * t) for i in range(3)]
    return g

# ---------- オーバーレイ（字幕・タイトル・文字カード） ----------
def line_at(sc, t):
    for i, l in sc.lines.items():
        if sc.S(i) - 0.05 <= t <= sc.E(i) + 0.35: return i
    return None

def cut_t(sc, i):
    return sc.S(i) + CUTS_REL[i]

def sub_screen(sc, i, t):
    """そのセリフで今出す字幕の画面（timeline.json の screens）の行リスト"""
    scr = sc.screens[i]
    if len(scr) == 1 or t < cut_t(sc, i): return scr[0]
    return scr[1]

def fit_font(s, size, maxw, lo=22):
    mdr = ImageDraw.Draw(Image.new('RGB', (4, 4)))
    while size > lo and mdr.textlength(s, font=F(size)) > maxw: size -= 2
    return size

def draw_fade(img, g, fn, box):
    """fn(ImageDraw) で不透明に描いた部品を、別レイヤーで g 倍に薄めて重ねる（半透明の塗りが下の暗さを上書きしない）。img は RGBA で、その場で書き換える。"""
    if g <= 0.004: return img
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); fn(ImageDraw.Draw(lay))
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    c = lay.crop((x0, y0, x1, y1))
    if g < 0.996: c.putalpha(c.getchannel('A').point(lambda v: int(v * g)))
    img.alpha_composite(c, (x0, y0))
    return img

def overlays(sc, t, img, cam):
    img = img.convert('RGBA')
    if sc.S(4) - 0.4 <= t < sc.S(7) + 0.6:
        img = result_bg(sc, t, img)                              # 結果パネルの背景（不透明）。タイトル枠・日付チップはその上に出す
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    if True:
        d.rounded_rectangle((60, 150, W - 60, 330), 24, fill=(6, 14, 28, 200), outline=(120, 170, 210, 255), width=3)
        d.text((W // 2, 200), sc.series, font=F(38), fill=(190, 215, 240), anchor='mm')
        d.text((W // 2, 275), sc.theme, font=F(fit_font(sc.theme, 84, W - 160)), fill=(255, 255, 255), anchor='mm', stroke_width=2, stroke_fill=(10, 20, 40))
        ch = sc.date_chip(t)
        if ch and t < sc.S(7) - 0.1:
            f = F(34); bb = d.textbbox((W // 2, 385), ch, font=f, anchor='mm')
            d.rounded_rectangle((bb[0] - 18, bb[1] - 8, bb[2] + 18, bb[3] + 8), 14, fill=(12, 24, 44, 255), outline=(255, 214, 102, 255), width=2)
            d.text((W // 2, 385), ch, font=f, fill=(255, 226, 140), anchor='mm')
        img = Image.alpha_composite(img, ov)
    # 動画の最初の注意書き（歴史の解説であること）：約0.5〜5.5秒。2行・30px
    if getattr(sc, 'notice_open', ''):
        k = min(sm((t - 0.2) / 0.4), 1 - sm((t - (sc.S(sc.roles['bg']) - 0.4)) / 0.4))
        if k > 0.01:
            parts = sc.notice_open.split('。', 1)
            rows = [parts[0] + '。', parts[1]] if len(parts) == 2 and parts[1] else [sc.notice_open]
            def fn(d):
                d.rounded_rectangle((60, 400, W - 60, 400 + 40 + 46 * len(rows)), 16, fill=(40, 30, 10, 255), outline=(255, 214, 102, 255), width=3)
                for r_i, r_ in enumerate(rows):
                    d.text((W // 2, 400 + 20 + 23 + 46 * r_i), r_, font=F(min(30, fit_font(r_, 30, W - 160, 28))), fill=(255, 240, 205, 255), anchor='mm')
            draw_fade(img, k, fn, (0, 380, W, 400 + 60 + 46 * len(rows)))
    img = map_labels(sc, t, img)
    if sc.S(4) - 0.4 <= t < sc.S(7) + 0.6:
        img = result_fg(sc, t, img)
    if sc.S(8) - 0.4 <= t:
        img = next_bg(sc, t, img)                                  # 次回予告は、タイトル枠・地図の上を不透明に覆う
        img = next_card(sc, t, img)
    i = line_at(sc, t)
    if i is not None:
        img = draw_sub(img, sc.lines[i], sub_screen(sc, i, t))
    return img.convert('RGB')

def map_labels(sc, t, img):
    """地図の上の文字ラベル（台本・lines.json のとおりの文言。位置は固定で、字幕・結果カードと重ならない）。箱は不透明で、出入りは別レイヤーで薄める"""
    S, E = sc.S, sc.E
    # 第2の場面（2画面目）：爆撃機の色の凡例（国名ラベル）
    k2 = sm((t - cut_t(sc, 2)) / 0.4) * (1 - sm((t - (E(2) - 0.15)) / 0.25))      # 第3の場面の帯が出る前に消える
    if k2 > 0.01:
        for (txt, col, yy) in [('英空軍 約800機（夜に二度）', C_RAF, 1186), ('米軍 14日昼・15日午前', C_USA, 1254)]:
            f = F(32); tw = ImageDraw.Draw(img).textlength(txt, font=f)
            def fn(d, txt=txt, col=col, yy=yy, tw=tw, f=f):
                d.rounded_rectangle((50, yy - 30, 50 + tw + 92, yy + 30), 14, fill=(10, 20, 36, 255), outline=col + (255,), width=3)
                d.rectangle((66, yy - 12, 94, yy + 12), fill=col + (255,), outline=(235, 235, 235, 255), width=2)
                d.text((110, yy), txt, font=f, fill=(255, 255, 255, 255), anchor='lm')
            draw_fade(img, k2, fn, (40, yy - 36, 60 + tw + 100, yy + 36))
    # 第3の場面：背景と目的
    for (a, b, txt) in [(S(3) + 0.05, cut_t(sc, 3), 'ドイツが始めた戦争の末期'), (cut_t(sc, 3), S(4) - 0.05, 'ソ連軍の進撃を助ける狙いもあったとされる')]:
        k = sm((t - a) / 0.3) * (1 - sm((t - (b - 0.1)) / 0.2))
        if k > 0.01:
            f = F(fit_font(txt, 34, W - 140, 28)); tw = ImageDraw.Draw(img).textlength(txt, font=f)
            x0 = (W - tw) / 2 - 22
            def fn(d, txt=txt, f=f, tw=tw, x0=x0):
                d.rounded_rectangle((x0, 1146, x0 + tw + 44, 1210), 14, fill=(10, 20, 36, 255), outline=(200, 210, 225, 255), width=3)
                d.text((W // 2, 1178), txt, font=f, fill=(255, 255, 255, 255), anchor='mm')
            draw_fade(img, k, fn, (x0 - 6, 1140, x0 + tw + 50, 1216))
    # 第7の場面：評価は今も分かれます
    k7 = sm((t - cut_t(sc, 7)) / 0.5) * (1 - sm((t - (E(7) + 0.2)) / 0.3))
    if k7 > 0.01:
        txt = '評価は今も分かれます'; f = F(50); tw = ImageDraw.Draw(img).textlength(txt, font=f); x0 = (W - tw) / 2 - 30
        def fn(d):
            d.rounded_rectangle((x0, 1130, x0 + tw + 60, 1214), 18, fill=(10, 20, 36, 255), outline=(255, 214, 102, 255), width=3)
            d.text((W // 2, 1172), txt, font=f, fill=(255, 255, 255, 255), anchor='mm')
        draw_fade(img, k7, fn, (x0 - 6, 1124, x0 + tw + 66, 1220))
    return img

def draw_sub(img, line, rows):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    quote = line['voice'] == '中性'
    size = 62 if not quote else 58
    size = min([size] + [fit_font(r_, size, W - 150, 44) for r_ in rows])      # 1行が枠からはみ出さないよう文字を縮める（単語の途中では折らない）
    lh = size + 16; h = lh * len(rows) + 40 + (46 if quote else 0)
    y0 = 1500 - h // 2
    box = (50, y0, W - 50, y0 + h)
    rows = list(rows)
    if quote:
        d.rounded_rectangle(box, 22, fill=(40, 28, 6, 225), outline=(255, 214, 102, 255), width=6)
        d.text((W // 2, y0 + 30), line.get('speaker', ''), font=F(30), fill=(255, 214, 102), anchor='mm')
        base = y0 + 46 + 20
        rows[0] = '「' + rows[0]; rows[-1] = rows[-1] + '」'
        col = (255, 240, 200)
    else:
        d.rounded_rectangle(box, 22, fill=(4, 10, 22, 205), outline=(110, 150, 190, 255), width=3)
        base = y0 + 20; col = (255, 255, 255)
    for k, r in enumerate(rows):
        d.text((W // 2, base + lh * k + lh // 2), r, font=F(size), fill=col, anchor='mm')
    return Image.alpha_composite(img, ov)

# ---------- 結果パネル（result_mode="text"：棒グラフにしない文字カード） ----------
CARD_FILL, CARD_LINE = (16, 28, 48), (226, 218, 190)       # 中立の色（陣営の色は使わない）

def result_k(sc, t):
    """結果パネルの時間割。背景が先に不透明になり、その後でカードが出る。消えるときはカード（文字）が先、背景が後。"""
    S, E = sc.S, sc.E
    kb = sm((t - (S(4) - 0.4)) / 0.45) * (1 - sm((t - (E(6) + 0.3)) / 0.4))     # 背景：22.2→22.65秒で不透明、45.5→45.9秒で消える
    k = sm((t - (S(4) + 0.1)) / 0.3) * (1 - sm((t - (E(6) - 0.1)) / 0.4))      # 文字・カード（背景が不透明になってから出る）
    return kb, k

def result_bg(sc, t, img):
    kb, _ = result_k(sc, t)
    if kb <= 0.004: return img
    img.alpha_composite(Image.new('RGBA', (W, H), (4, 8, 18, min(255, int(255 * kb + 0.5)))))
    return img

def result_fg(sc, t, img):
    S, E = sc.S, sc.E
    kb, k = result_k(sc, t)
    if k <= 0.01: return img
    items = sc.result_items            # (ラベル, None, 表示する数字, 'NEU')
    ttl = sc.result_title
    def ftitle(d): d.text((W // 2, 470), ttl, font=F(fit_font(ttl, 46, W - 120, 30)), fill=(255, 255, 255, 255), anchor='mm')
    draw_fade(img, k, ftitle, (0, 430, W, 510))
    n = len(items); cw, chh, gap = 468, 340, 24
    x_start = (W - (cw * n + gap * (n - 1))) // 2
    vsz = min(fit_font(it[2], 84, cw - 40, 40) for it in items)           # 数字の大きさはカードの間でそろえる
    for i, it in enumerate(items):
        g = sm((t - S(4) - 0.3 - 0.3 * i) / 0.5) * k
        if g <= 0.01: continue
        x0 = x_start + i * (cw + gap); y0 = 530 + int((1 - g) * 20); x1 = x0 + cw; y1 = y0 + chh
        def fcard(d, it=it, x0=x0, y0=y0, x1=x1, y1=y1):
            d.rounded_rectangle((x0, y0, x1, y1), 24, fill=CARD_FILL + (255,), outline=CARD_LINE + (255,), width=4)
            rows = it[0].split('\n'); val = it[2]
            cx = (x0 + x1) // 2
            yy = y0 + 70
            for r_i, r_ in enumerate(rows):          # ラベル：1行目は大きく、2行目以降は小さく（枠内に収める）
                fs0 = 44 if r_i == 0 else 30
                d.text((cx, yy), r_, font=F(fit_font(r_, fs0, cw - 44, 22)), fill=(255, 255, 255, 255) if r_i == 0 else (205, 216, 232, 255), anchor='mm')
                yy += 56 if r_i == 0 else 42
            d.text((cx, y0 + chh - 80), val, font=F(vsz), fill=(255, 226, 140, 255), anchor='mm')
        draw_fade(img, g, fcard, (x0 - 6, y0 - 6, x1 + 6, y1 + 6))
    note = getattr(sc, 'result_note', '')
    if note:
        def fnote(d): d.text((W // 2, 940), note, font=F(fit_font(note, 34, W - 120, 24)), fill=(215, 226, 240, 255), anchor='mm')
        draw_fade(img, k * sm((t - S(4) - 0.9) / 0.4), fnote, (0, 900, W, 980))
    # 第5の場面：10万人超という数字の出どころ（棒・大きな数字にしない。淡い文字だけ）
    k5 = sm((t - (S(5) - 0.05)) / 0.5) * (1 - sm((t - (E(5) - 0.25)) / 0.3)) * k      # 第6の場面の内訳が出る前（S(6)）に消える
    if k5 > 0.01:
        def fbox(d): d.rounded_rectangle((70, 1000, W - 70, 1250), 18, fill=(30, 42, 62, 255), outline=(98, 112, 132, 255), width=2)
        draw_fade(img, k5, fbox, (60, 990, W - 60, 1260))
        rows5 = [('「10万人以上」という数字は', S(5), (186, 198, 216)), ('当時のドイツの宣伝などで広まった', S(5), (186, 198, 216)), ('報告書は裏づけを見いだせなかった', cut_t(sc, 5), (236, 240, 248))]
        for r_i, (r_, ta, col) in enumerate(rows5):
            kr = sm((t - ta - (0.1 if r_i == 1 else 0.0)) / 0.4)
            yy_ = 1050 + 66 * r_i + (14 if r_i == 2 else 0)
            def frow(d, r_=r_, col=col, yy_=yy_): d.text((W // 2, yy_), r_, font=F(fit_font(r_, 40, W - 190, 30)), fill=col + (255,), anchor='mm')
            draw_fade(img, k5 * kr, frow, (70, yy_ - 34, W - 70, yy_ + 34))
    # 第6の場面：死者に含まれる人びと（文字だけを順に点灯。人数は付けない）
    k6 = sm((t - (S(6) + 0.0)) / 0.4) * k
    if k6 > 0.01:
        hd_ = '死者に含まれる人びと（内訳の人数は確認できていません）'
        def fhd(d): d.text((W // 2, 1000), hd_, font=F(fit_font(hd_, 28, W - 100, 22)), fill=(200, 212, 230, 255), anchor='mm')
        draw_fade(img, k6, fhd, (0, 970, W, 1030))
        E6 = E(6); S6 = S(6); c6 = cut_t(sc, 6)
        # 点灯の時刻：セリフ中の読み上げ位置（audio/06.wav の無音から）に合わせた
        chips = [('市民・軍人', 290, 1085, S6 + 0.9), ('ドイツが働かせた強制労働者', 780, 1085, c6 + 0.15), ('囚人', 290, 1175, S6 + 5.5), ('捕虜', 780, 1175, S6 + 6.3)]
        for txt, cx, cy, tl in chips:
            lit = sm((t - tl) / 0.35)
            f = F(fit_font(txt, 36, 470, 28)); tw = ImageDraw.Draw(img).textlength(txt, font=f)
            bw = max(150, tw + 56)
            fill = mix((18, 28, 46), (36, 52, 80), lit) + (255,)
            outl = mix((70, 84, 106), CARD_LINE, lit) + (255,)
            tcol = mix((110, 124, 146), (255, 255, 255), lit) + (255,)
            def fchip(d, cx=cx, cy=cy, bw=bw, fill=fill, outl=outl, tcol=tcol, txt=txt, f=f, lit=lit):
                d.rounded_rectangle((cx - bw / 2, cy - 36, cx + bw / 2, cy + 36), 16, fill=fill, outline=outl, width=3 if lit < 0.5 else 4)
                d.text((cx, cy), txt, font=f, fill=tcol, anchor='mm')
            draw_fade(img, k6, fchip, (cx - bw / 2 - 6, cy - 42, cx + bw / 2 + 6, cy + 42))
    return img

def split_title(s, n=14):
    """長い題名は、「と」や「の」の位置で2行にする（単語の途中では折らない）"""
    if len(s) <= n: return [s]
    mid = len(s) / 2; best = None
    for i in range(3, len(s) - 3):
        if s[i - 1] in 'とのを' and s[i] not in 'とのを、。（）()':
            sc_ = abs(i - mid)
            if best is None or sc_ < best[0]: best = (sc_, i)
    return [s[:best[1]], s[best[1]:]] if best else [s]

def next_bg(sc, t, img):
    ab = sm((t - (sc.S('next') - 0.4)) / 0.4)                    # 背景（不透明）が先
    if ab > 0.004: img.alpha_composite(Image.new('RGBA', (W, H), (4, 8, 18, min(255, int(255 * ab + 0.5)))))
    return img

def next_card(sc, t, img):
    a = sm((t - (sc.S('next') - 0.05)) / 0.5)                    # 文字・枠は背景が不透明になってから
    if a <= 0.004: return img
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rounded_rectangle((90, 560, W - 90, 1020), 30, fill=(10, 22, 42, 255), outline=(255, 214, 102, 255), width=5)
    d.text((W // 2, 640), '次回予告（%s）' % sc.next_when, font=F(44), fill=(255, 226, 140, 255), anchor='mm')
    d.text((W // 2, 740), sc.next_no, font=F(60), fill=(255, 255, 255, 255), anchor='mm')
    rows = split_title(sc.next_title)
    fs = min(fit_font(r_, 72, W - 260, 44) for r_ in rows)
    y = 880 if len(rows) == 1 else 850
    for r_ in rows:
        d.text((W // 2, y), r_, font=F(fs), fill=(255, 255, 255, 255), anchor='mm'); y += fs + 14
    y = 1096
    for s_, fs_ in [(getattr(sc, 'credit', ''), 34), (getattr(sc, 'credit2', '') if sc.cards else '', 28)]:
        if s_: d.text((W // 2, y), s_, font=F(fs_), fill=(200, 215, 230, 255), anchor='mm'); y += 56
    nc = getattr(sc, 'notice_close', '')
    if nc:                                               # 動画の最後の注意書き
        rows = [r for r in nc.split('\n')]
        d.rounded_rectangle((50, y + 10, W - 50, y + 30 + 52 * len(rows)), 16, fill=(40, 30, 10, 255), outline=(255, 214, 102, 255), width=3)
        for k_, r in enumerate(rows):
            d.text((W // 2, y + 44 + 52 * k_), r, font=F(fit_font(r, 30, W - 130, 28)), fill=(255, 240, 205, 255), anchor='mm')
    c = ov.copy(); c.putalpha(ov.getchannel('A').point(lambda v: int(v * a)))
    return Image.alpha_composite(img, c)

# ---------- メイン ----------
def build_scenario(lines_path, timings_path):
    meta = json.load(open(lines_path, encoding='utf-8'))
    lines = meta['lines']; tm = json.load(open(timings_path, encoding='utf-8'))
    sc = Scenario(lines, tm)
    sc.roles = meta['roles']
    sc.series, sc.theme = meta['series'], meta['theme']
    assert meta.get('result_mode') == 'text'
    sc.result_items = [tuple(x) for x in meta['result_items']]; sc.result_title = meta['result_title']; sc.result_note = meta.get('result_note', '')
    sc.next_title, sc.next_no, sc.next_when = meta['next_title'], meta['next_no'], meta.get('next_when', '来週土曜')
    sc.credit = meta.get('credit', ''); sc.credit2 = meta.get('credit2', '')
    sc.notice_open = meta.get('notice_open', ''); sc.notice_close = meta.get('notice_close', '')
    sc.cards = []                                            # 写真は使わない
    base = os.path.dirname(os.path.abspath(__file__))
    tl = json.load(open(os.path.join(base, 'timeline.json'), encoding='utf-8'))
    sc.screens = {s['id']: s['screens'] for s in tl['scenes']}      # 字幕の画面分けは timeline.json に従う
    for l in lines:                                          # screens を結合すると display と一致すること（字幕の誤字防止）
        joined = ''.join(''.join(r) for r in sc.screens[l['id']])
        assert joined.replace(' ', '') == l['display'].replace(' ', ''), (l['id'], joined, l['display'])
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
