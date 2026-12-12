#!/usr/bin/env python3
"""疑似3D（透視投影）で描くレイテ沖海戦の解説動画レンダラ。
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
SEA_TOP, SEA_BOT = (12, 28, 52), (22, 70, 96)
LAND_TOP, LAND_SIDE, LAND_LINE = (92, 112, 86), (52, 66, 52), (150, 170, 130)
JP, US = (226, 84, 66), (84, 144, 236)   # 艦艇・ラベルの色：日本=朱 / 米=青（国名ラベルでも区別）
C_JP, C_US = (150, 88, 76), (84, 110, 150)   # 支配地域の色：日本側=朱系 / 米軍側=青系（彩度を抑えた中立的な色。旗や国籍マークは使わない）
GOLD = (255, 214, 102)
def mix(a, b, t): return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

# ---------- 地図データ（lon, lat）簡略化した輪郭 ----------
LAND = {
 'luzon': [(120.4,18.5),(121.9,18.5),(122.3,17.3),(122.0,16.2),(121.6,15.5),(121.8,14.6),(122.5,14.2),(123.5,13.9),(124.2,13.0),(123.6,12.7),(123.0,13.2),(122.0,13.6),(121.2,13.8),(120.6,14.2),(120.5,15.4),(119.9,16.3),(120.3,17.5)],
 'mindoro': [(120.4,13.4),(121.3,13.5),(121.5,12.6),(121.2,12.2),(120.8,12.6),(120.6,13.0)],
 'panay': [(121.9,11.9),(123.1,11.7),(123.2,10.8),(122.3,10.5),(121.9,11.0)],
 'negros': [(122.4,10.9),(123.2,10.9),(123.5,9.8),(123.2,9.1),(122.6,9.3),(122.4,10.0)],
 'cebu': [(123.7,11.2),(124.05,10.9),(123.7,9.7),(123.35,9.6),(123.55,10.5)],
 'bohol': [(123.8,10.0),(124.6,9.95),(124.5,9.65),(123.9,9.65)],
 'samar': [(124.3,12.6),(125.3,12.6),(125.8,11.9),(125.7,11.2),(125.4,11.0),(124.7,11.6),(124.3,12.1)],
 'leyte': [(124.35,11.4),(124.9,11.35),(125.0,10.7),(125.1,10.1),(124.8,9.95),(124.4,10.5)],
 'mindanao': [(122.0,8.0),(123.0,8.5),(123.4,8.7),(124.1,8.6),(124.9,8.9),(125.4,9.6),(126.0,9.4),(126.5,8.0),(126.3,6.5),(125.6,5.8),(125.0,6.2),(124.0,6.8),(123.5,7.7),(122.2,7.0)],
 'palawan': [(117.2,8.4),(118.1,9.3),(118.9,10.1),(119.6,11.2),(120.0,11.4),(119.5,10.2),(118.8,9.1),(117.8,8.2)],
 'borneo': [(113.5,2.5),(114.4,4.4),(115.4,5.3),(116.3,6.6),(117.1,7.0),(117.8,6.3),(119.2,5.3),(118.1,4.4),(117.5,4.3),(117.8,3.0),(117.0,1.5),(113.5,1.5)],
 'taiwan': [(120.1,22.0),(121.0,22.0),(121.9,24.5),(121.5,25.2),(120.2,23.2)],
 'kyushu': [(129.8,33.5),(131.8,33.6),(131.5,31.5),(130.3,31.0),(129.7,32.2)],
 'honshu': [(130.8,34.0),(132.5,34.3),(134.5,34.4),(135.6,34.6),(136.0,36.0),(133.0,35.6),(131.0,34.5)],
}
# 1944年10月時点の支配（略図）。島ごとの保持者。レイテ島は10/20の上陸で東海岸に米軍の上陸地域ができる（BEACH）。
# 日本側＝占領地を含む（フィリピン・ボルネオ北部＝1941〜42年に占領／台湾・九州・本州＝日本の領土）。支配は点と線が中心で、ゲリラ活動などで実際は地域により異なる。
HOLDER = {'luzon':'JP','mindoro':'JP','panay':'JP','negros':'JP','cebu':'JP','bohol':'JP','samar':'JP','leyte':'JP','mindanao':'JP',
          'palawan':'JP','borneo':'JP','taiwan':'JP','kyushu':'JP','honshu':'JP'}
def clip_half(pts, a, b, c):
    """多角形を半平面 a*x+b*y+c>=0 で切り取る（Sutherland–Hodgman）"""
    out = []
    for i in range(len(pts)):
        p, q = pts[i], pts[(i + 1) % len(pts)]
        fp, fq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if fp >= 0: out.append(p)
        if (fp >= 0) != (fq >= 0):
            u = fp / (fp - fq); out.append((p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u))
    return out
def _beach():
    pts = LAND['leyte']
    pts = clip_half(pts, 0, -1, 11.30)                      # 北端：緯度11.30度（タクロバンの少し北）
    pts = clip_half(pts, 0, 1, -10.85)                      # 南端：緯度10.85度（ドラッグの少し南）
    return clip_half(pts, 0.65, 0.10, -(0.65 * 124.70 + 0.10 * 11.35))   # 東海岸から約0.2度の沿岸部（北のタクロバン〜南のドラッグ）
BEACH = _beach()
# レイテ湾（米第7艦隊が上陸支援のため展開した海域）。境界は略図。ほかの海域は支配の境界を確認できないので塗らない。
GULF = [(125.05,11.30),(125.5,11.35),(125.95,11.15),(126.2,10.7),(126.1,10.2),(125.7,9.95),(125.3,9.95),(125.05,10.4),(124.95,10.9)]
LABELS = [('luzon','ルソン島',121.3,16.4),('samar','サマール島',124.95,12.0),('leyte','レイテ島',124.55,10.7),
          ('mindanao','ミンダナオ島',124.2,7.6),('palawan','パラワン島',118.6,9.4),('borneo','ボルネオ島',115.6,3.2),
          ('taiwan','台湾',120.9,23.2),('kyushu','九州',130.7,32.6)]
K_ROUTE = [(114.95,4.9),(116.5,8.5),(117.8,10.5),(119.5,12.0),(121.8,12.9),(122.8,12.7),(124.2,12.55),(125.8,12.2),(126.2,11.4),
           (125.6,12.2),(124.2,12.55),(122.8,12.7)]   # 栗田艦隊：ブルネイ→サンベルナルジノ海峡→サマール沖→反転
N_ROUTE = [(115.0,4.9),(116.0,6.6),(117.0,7.8),(119.5,8.6),(121.5,8.6),(123.0,8.9),(124.5,9.1),(125.35,9.8),(125.35,10.4)]
O_ROUTE = [(132.2,32.0),(130.5,28.0),(129.0,24.5),(127.8,21.0),(126.5,19.4)]
HAL_ROUTE = [(126.9,14.2),(126.7,16.5),(126.5,18.6)]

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
        if zc < 0.3: return None
        return (W / 2 + FPX * vx / zc, s.cy - FPX * yc / zc, zc)

def lerp(a, b, t): return a + (b - a) * t

# ---------- 描画ヘルパ ----------
def text(dr, xy, s, size, fill=(255,255,255), stroke=(8,14,26), sw=4, anchor='mm'):
    dr.text(xy, s, font=F(size), fill=fill, stroke_width=sw, stroke_fill=stroke, anchor=anchor)

def chip(dr, xy, s, size, color, anchor='mm'):
    f = F(size); bb = dr.textbbox(xy, s, font=f, anchor=anchor)
    pad = 10
    dr.rounded_rectangle((bb[0]-pad, bb[1]-pad//2-2, bb[2]+pad, bb[3]+pad//2+2), 12, fill=(10,20,36), outline=color, width=3)
    dr.text(xy, s, font=f, fill=(255,255,255), anchor=anchor)

def chip2(dr, xy, s1, s2, size, color):
    """2行の名札：上＝部隊の通称、下＝正式な部隊名（小さめ）"""
    f1, f2 = F(size), F(max(18, size - 6))
    w = max(dr.textlength(s1, font=f1), dr.textlength(s2, font=f2)); h = size + max(18, size - 6) + 14
    x, y = xy
    dr.rounded_rectangle((x - w / 2 - 12, y - h / 2 - 4, x + w / 2 + 12, y + h / 2 + 4), 12, fill=(10, 20, 36), outline=color, width=3)
    dr.text((x, y - h / 2 + size / 2 + 5), s1, font=f1, fill=(255, 255, 255), anchor='mm')
    dr.text((x, y + h / 2 - max(18, size - 6) / 2 - 5), s2, font=f2, fill=(205, 218, 232), anchor='mm')

def poly_pts(cam, pts, z=0.0):
    out = [cam.p(x, y, z) for x, y in pts]
    return None if any(o is None for o in out) else [(o[0], o[1]) for o in out]

def draw_land(dr, cam, h=0.22, bp=0.0):
    for name, pts in LAND.items():
        top = poly_pts(cam, pts, h); base = poly_pts(cam, pts, 0.0)
        if not top: continue
        col = C_JP if HOLDER.get(name, 'JP') == 'JP' else C_US     # 島ごとの色（日本側=朱系／米軍側=青系）
        side = mix(col, (10, 14, 20), 0.55)
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            dr.polygon([base[i], base[j], top[j], top[i]], fill=side)
        dr.polygon(top, fill=col, outline=LAND_LINE)
        if name == 'leyte' and bp > 0.01:                          # 10月20日の上陸：東海岸の上陸地域だけ米軍側の色になる
            bt = poly_pts(cam, BEACH, h + 0.004)
            if bt: dr.polygon(bt, fill=mix(C_JP, C_US, bp), outline=mix(LAND_LINE, (235, 235, 235), 0.5))

def dashed_poly(dr, cam, pts, color, z=0.02, width=4, dash=20):
    """多角形の縁を破線で描く（海域の境界は略図であることを示す）"""
    sp = [cam.p(x, y, z) for x, y in pts]
    if any(q is None for q in sp): return
    for i in range(len(sp)):
        a, b = sp[i], sp[(i + 1) % len(sp)]
        d = math.hypot(b[0] - a[0], b[1] - a[1]); k = max(1, int(d // dash))
        for m in range(k):
            t0, t1 = m / k, (m + 0.55) / k
            dr.line([(lerp(a[0], b[0], t0), lerp(a[1], b[1], t0)), (lerp(a[0], b[0], t1), lerp(a[1], b[1], t1))], fill=color, width=width)

def draw_sea_zone(img, cam, a):
    """海域の色（半透明）。a=濃さ0..1。島より下の層に描く"""
    sp = poly_pts(cam, GULF, 0.01)
    if not sp or a <= 0.01: return img
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.polygon(sp, fill=C_US + (int(115 * a),))
    dashed_poly(d, cam, GULF, (150, 180, 230, int(235 * a)), 0.01, 4, 20)
    return Image.alpha_composite(img.convert('RGBA'), lay).convert('RGB')

def draw_grid(dr, cam):
    col = mix(SEA_BOT, (120, 170, 200), 0.18)
    for lon in range(112, 138, 2):
        a, b = cam.p(lon, 0), cam.p(lon, 36)
        if a and b: dr.line([a[:2], b[:2]], fill=col, width=1)
    for lat in range(0, 38, 2):
        a, b = cam.p(110, lat), cam.p(140, lat)
        if a and b: dr.line([a[:2], b[:2]], fill=col, width=1)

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

SHIPS = {  # (長さ, 幅, 高さ, 艦橋(長さ,幅,高さ,前後位置))
 'BB': (1.7, 0.46, 0.22, (0.45, 0.3, 0.34, -0.1)),
 'CV': (1.9, 0.52, 0.16, (0.35, 0.18, 0.30, 0.45)),
 'CA': (1.3, 0.34, 0.18, (0.35, 0.22, 0.26, -0.05)),
 'DD': (0.8, 0.2, 0.12, (0.2, 0.14, 0.16, 0.0)),
 'CVE': (1.0, 0.3, 0.12, (0.2, 0.12, 0.2, 0.3)),
}
def draw_ship(dr, cam, x, y, hd, kind, color, sink=0.0, sc=1.0):
    if sink >= 0.98: return
    L, Wd, Hh, (sl, sw_, sh_, so) = SHIPS[kind]
    s = cam.d * 0.034 * sc
    z0 = -sink * 0.5 * s
    col = mix(color, SEA_BOT, sink * 0.9)
    faces = box_faces(x, y, z0, L*s, Wd*s, Hh*s, hd)
    ch, sn = math.cos(hd), math.sin(hd)
    bx, by = x + so*L*s*ch*0.5, y + so*L*s*sn*0.5
    faces += box_faces(bx, by, z0 + Hh*s, sl*s, sw_*s, sh_*s, hd)
    items = []
    for f in faces:
        pr = [cam.p(*q) for q in f]
        if any(q is None for q in pr): continue
        depth = sum(q[2] for q in pr) / 4
        items.append((depth, [(q[0], q[1]) for q in pr], shade(f)))
    items.sort(key=lambda t: -t[0])
    for _, pts, sh in items:
        c = tuple(min(255, int(col[i] * (0.45 + 0.75 * sh))) for i in range(3))
        dr.polygon(pts, fill=c, outline=mix(c, (0, 0, 0), 0.5))

def route_pos(route, idx):
    idx = max(0.0, min(len(route) - 1.0, idx)); i = int(math.floor(idx)); i = min(i, len(route) - 2); f = idx - i
    a, b = route[i], route[i + 1]
    return (lerp(a[0], b[0], f), lerp(a[1], b[1], f), math.atan2(b[1] - a[1], b[0] - a[0]))

def draw_trail(dr, cam, route, upto, color, dashed=True, width=5, arrow=True):
    pts = []
    n = int(math.ceil(upto))
    for i in range(0, n + 1):
        pts.append(route_pos(route, min(i, upto))[:2] if i <= upto else route_pos(route, upto)[:2])
    if upto > n or not pts: pts.append(route_pos(route, upto)[:2])
    sp = [cam.p(x, y, 0.03) for x, y in pts]
    sp = [q for q in sp if q]
    for a, b in zip(sp, sp[1:]):
        if dashed:
            d = math.hypot(b[0]-a[0], b[1]-a[1]); k = max(1, int(d // 22))
            for m in range(k):
                t0, t1 = m / k, (m + 0.55) / k
                dr.line([(lerp(a[0], b[0], t0), lerp(a[1], b[1], t0)), (lerp(a[0], b[0], t1), lerp(a[1], b[1], t1))], fill=color, width=width)
        else:
            dr.line([a[:2], b[:2]], fill=color, width=width)
    if arrow and len(sp) >= 2:
        a, b = sp[-2], sp[-1]; ang = math.atan2(b[1]-a[1], b[0]-a[0]); r = 24
        dr.polygon([(b[0]+r*math.cos(ang), b[1]+r*math.sin(ang)), (b[0]+r*0.6*math.cos(ang+2.5), b[1]+r*0.6*math.sin(ang+2.5)), (b[0]+r*0.6*math.cos(ang-2.5), b[1]+r*0.6*math.sin(ang-2.5))], fill=color)

def wrap(s, n=15):
    if len(s) <= n: return [s]
    mid = len(s) / 2; best = None
    sp = [i for i, ch in enumerate(s) if ch == ' ' and i <= n + 1 and len(s) - i - 1 <= n + 1]   # 空白があれば空白で折る（単語の途中で切らない）
    if sp:
        i = min(sp, key=lambda k: abs(k - mid)); return [s[:i], s[i + 1:]]
    for i in range(6, len(s) - 4):
        if s[i-1] in '、。' or s[i-1] in 'はがをにでとのも' and s[i] not in 'はがをにでとのも、。':
            sc_ = abs(i - mid) - (3 if s[i-1] in '、。' else 0)
            if i <= n + 1 and len(s) - i <= n + 1 and (best is None or sc_ < best[0]): best = (sc_, i)
    if best: return [s[:best[1]], s[best[1]:]]
    return [s[:n], s[n:]]

def wrap_old(s, n):
    out, cur = [], ''
    for ch in s:
        if ch == '\n' or len(cur) >= n: out.append(cur); cur = '' if ch == '\n' else ch
        else: cur += ch
    if cur: out.append(cur)
    return out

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

def anchors(pairs, t):
    """[(time, value)] 区間線形補間"""
    if t <= pairs[0][0]: return pairs[0][1]
    for (t0, v0), (t1, v1) in zip(pairs, pairs[1:]):
        if t <= t1: return lerp(v0, v1, (t - t0) / max(1e-6, t1 - t0))
    return pairs[-1][1]

def camera(sc, t):
    keys = [
        (0.0, (122.0, 15.0, 36, 56)),
        (sc.S('bg'), (122.0, 15.0, 34, 56)), (sc.E('bg'), (125.0, 11.8, 13, 50)),
        (sc.S('plan') + 0.3, (123.5, 14.5, 31, 58)), (sc.E('plan'), (123.0, 14.0, 30, 58)),
        (sc.S('ev') + 0.5, (122.8, 12.8, 11, 52)), (sc.E('ev'), (124.0, 12.2, 12, 52)),
        (sc.S('qi') + 0.3, (125.3, 10.2, 9, 50)), (sc.E('q'), (125.3, 10.4, 9, 50)),
        (sc.S('sam'), (125.4, 11.8, 10, 52)), (sc.E('sam'), (125.5, 11.9, 10, 52)),
        (sc.S('turn'), (125.4, 12.0, 11, 52)), (sc.E('turn'), (125.2, 12.2, 13, 54)),
        (sc.S('res'), (123.0, 14.0, 30, 58)), (sc.total, (123.0, 14.0, 32, 58)),
    ]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            u = sm((t - t0) / max(1e-6, t1 - t0)) if t1 - t0 > 0 else 1
            return Cam(*[lerp(v0[k], v1[k], u) for k in range(4)])
    return Cam(*keys[-1][1])

def fleets(sc, t):
    k_idx = anchors([(0, 0), (sc.S('plan'), 0), (sc.E('plan'), 3), (sc.S('ev'), 3), (lerp(sc.S('ev'), sc.E('ev'), .5), 5), (sc.E('ev'), 6),
                     (sc.S('sam'), 6), (sc.E('sam'), 8), (sc.S('turn'), 8), (lerp(sc.S('turn'), sc.E('turn'), .3), 8), (sc.E('turn'), 10.9), (1e9, 10.9)], t)
    n_idx = anchors([(0, 0), (sc.S('plan'), 0), (sc.E('plan'), 3), (sc.S('ev'), 3), (sc.E('ev'), 6), (lerp(sc.S('qi'), sc.E('q'), .5), 8), (1e9, 8)], t)
    o_idx = anchors([(0, 0), (sc.S('plan'), 0), (sc.E('plan'), 2), (sc.S('ev'), 2), (sc.E('ev'), 2.8), (sc.E('sam'), 3.6), (sc.E('turn'), 4), (1e9, 4)], t)
    h_idx = anchors([(0, 0), (sc.S('ev'), 0), (sc.E('ev'), 1.2), (sc.E('sam'), 1.6), (sc.E('turn'), 2), (1e9, 2)], t)
    return k_idx, n_idx, o_idx, h_idx

def musashi_sink(sc, t): return sm((t - lerp(sc.S('ev'), sc.E('ev'), .40)) / 2.2)
def nishimura_sink(sc, t): return sm((t - lerp(sc.S('qi'), sc.E('q'), .55)) / 3.0)

def render(sc, t):
    cam = camera(sc, t)
    img = Image.new('RGB', (W, H))
    # 海のグラデーション
    img.paste(Image.fromarray(BG), (0, 0))
    dr = ImageDraw.Draw(img)
    bp = sm((t - lerp(sc.S('bg'), sc.E('bg'), 0.6)) / 1.2)       # 10月20日の上陸：「上陸します」のあたりで上陸地域が米軍側の色になる
    gz = sm((t - sc.S('bg')) / 1.0)                               # レイテ湾（米第7艦隊の展開海域）の色
    draw_grid(dr, cam)
    img = draw_sea_zone(img, cam, gz); dr = ImageDraw.Draw(img)
    draw_land(dr, cam, bp=bp)
    for key, nm, lon, lat in LABELS:
        q = cam.p(lon, lat, 0.25)
        if q and cam.d < 22: text(dr, q[:2], nm, 30, (230, 240, 220), sw=3)
        elif q: text(dr, q[:2], nm, 24, (200, 215, 200), sw=3)
    k_idx, n_idx, o_idx, h_idx = fleets(sc, t)
    shown_plan = t >= sc.S('plan') - 0.2
    # 計画ルート（日本=朱の破線）
    if shown_plan:
        pl = sc.prog('plan', t, 0.0, 0.9)
        draw_trail(dr, cam, O_ROUTE, max(0.01, pl * (len(O_ROUTE) - 1)), JP, True, 5, arrow=pl < 1)
        draw_trail(dr, cam, K_ROUTE[:9], max(0.01, pl * 8), JP, True, 5, arrow=pl < 1)
        draw_trail(dr, cam, N_ROUTE, max(0.01, pl * (len(N_ROUTE) - 1)), JP, True, 5, arrow=pl < 1)
    # 反転の矢印
    if t >= sc.S('turn'):
        u = sc.lin('turn', t, 0.15, 0.8)
        draw_trail(dr, cam, K_ROUTE[8:], max(0.01, u * 3), (255, 235, 120), False, 7)
    # 米艦隊
    land_p = sm((t - sc.S('bg')) / 2.0)
    if t >= sc.S('bg') - 0.1:
        for i, (dx, dy, k) in enumerate([(0.0, 0.0, 'DD'), (0.35, 0.18, 'DD'), (0.2, -0.3, 'CVE'), (0.6, -0.15, 'DD')]):
            draw_ship(dr, cam, 125.55 + dx, 10.7 + dy, math.pi, k, mix(SEA_BOT, US, land_p), sc=0.9)
    hx, hy, hh = route_pos(HAL_ROUTE, h_idx)
    for i, (dx, dy) in enumerate([(0, 0), (0.45, 0.2), (-0.4, 0.15)]):
        draw_ship(dr, cam, hx + dx, hy + dy, math.pi / 2, 'CV', US, sc=1.0)
    if t >= lerp(sc.S('sam'), sc.E('sam'), 0.0):   # タフィ3（護衛空母群）
        tp = sm((t - sc.S('sam')) / 1.2)
        for i, (dx, dy) in enumerate([(0, 0), (0.35, 0.25), (-0.3, 0.3), (0.2, -0.3)]):
            draw_ship(dr, cam, 126.55 + dx, 11.3 + dy, math.pi * 0.9, 'CVE', mix(SEA_BOT, US, tp), sc=0.9)
    if t >= sc.S('qi') - 0.3:    # スリガオ海峡の米艦
        up = sm((t - sc.S('qi') + 0.3) / 1.5)
        for i, (dx, dy) in enumerate([(0.0, 0.0), (0.3, 0.1), (-0.3, 0.1)]):
            draw_ship(dr, cam, 125.5 + dx, 10.95 + dy, -math.pi / 2, 'DD', mix(SEA_BOT, US, up), sc=0.9)
    # 日本艦隊
    ox, oy, oh = route_pos(O_ROUTE, o_idx)
    for dx, dy, k in [(0, 0, 'CV'), (0.5, -0.2, 'CV'), (-0.5, 0.1, 'CA')]:
        draw_ship(dr, cam, ox + dx, oy + dy, oh, k, JP, sc=1.0)
    kx, ky, kh = route_pos(K_ROUTE, k_idx)
    ms = musashi_sink(sc, t)
    for dx, dy, k, sk in [(0, 0, 'BB', 0), (-0.45, 0.12, 'BB', ms), (0.4, -0.1, 'CA', 0), (-0.8, -0.1, 'CA', 0), (0.15, 0.3, 'DD', 0)]:
        draw_ship(dr, cam, kx + dx * math.cos(kh) - dy * math.sin(kh), ky + dx * math.sin(kh) + dy * math.cos(kh), kh, k, JP, sink=sk)
    nx, ny, nh = route_pos(N_ROUTE, n_idx)
    ns = nishimura_sink(sc, t)
    for dx, dy, k in [(0, 0, 'BB'), (-0.5, 0.0, 'BB'), (0.45, 0.0, 'CA'), (-0.95, 0.0, 'DD')]:
        draw_ship(dr, cam, nx + dx * math.cos(nh), ny + dx * math.sin(nh), nh, k, JP, sink=ns)
    # ラベル
    def tag(lon, lat, s, col, dy=-34, size=30):
        q = cam.p(lon, lat, 0.6)
        if q: chip(dr, (q[0], q[1] + dy), s, size, col)
    placed = []                                                 # すでに置いた名札の矩形（名札どうしを重ねないため）
    def lab_rect(c, s1, s2, size):
        f1, f2 = F(size), F(max(18, size - 6))
        w = max(dr.textlength(s1, font=f1), dr.textlength(s2, font=f2)); h = size + max(18, size - 6) + 14
        return (c[0] - w / 2 - 12, c[1] - h / 2 - 4, c[0] + w / 2 + 12, c[1] + h / 2 + 4)
    def tagl(lon, lat, s1, s2, col, dx, dy, size=28, alts=()):  # 部隊から引き出し線を伸ばした名札（上＝通称、下＝正式な部隊名）
        q = cam.p(lon, lat, 0.5)
        if not q: return
        def pos(dx_, dy_):
            if q[1] + dy_ > 1190: dy_ = -abs(dy_)               # 画面の下（凡例・字幕の近く）では名札を上側に出す
            if q[1] + dy_ < 470: dy_ = abs(dy_)                 # 画面の上（タイトル枠・日付チップの近く）では名札を下側に出す
            return (q[0] + dx_, q[1] + dy_)
        c = pos(dx, dy)
        for adx, ady in alts:                                   # 先に置いた名札と重なるときは、候補の位置へ動かす
            r_ = lab_rect(c, s1, s2, size)
            if not any(not (r_[2] < p_[0] or r_[0] > p_[2] or r_[3] < p_[1] or r_[1] > p_[3]) for p_ in placed): break
            c = pos(adx, ady)
        placed.append(lab_rect(c, s1, s2, size))
        dr.line([(q[0], q[1]), c], fill=(18, 22, 30), width=7); dr.line([(q[0], q[1]), c], fill=(246, 238, 208), width=3)
        dr.ellipse((q[0] - 7, q[1] - 7, q[0] + 7, q[1] + 7), fill=(246, 238, 208), outline=(18, 22, 30), width=2)
        chip2(dr, c, s1, s2, size, col)
    pl0, ev0, qi0 = sc.S('plan') - 0.2, sc.S('ev'), sc.S('qi')
    if sc.S('bg') <= t < ev0: tagl(125.55, 10.55, '米第7艦隊', '上陸支援・レイテ湾', US, 120, 76, 26)
    if pl0 <= t < ev0 + 1.0:
        tagl(ox, oy, '小沢艦隊（おとり）', '機動部隊本隊', JP, 0, -78, 26)
        tagl(hx, hy, '米第3艦隊', '第38任務部隊', US, -75, -74, 24)
    kdx, kdy = (165, -8) if ev0 - 0.2 <= t < sc.E('ev') + 0.4 else (60, -80)         # 武蔵の写真カード・沈没ラベルと重ならない位置に動かす
    if t < ev0 - 0.2: kdx, kdy = 110, -175                                            # 計画の段階（ブルネイ）：西村艦隊の名札と重ならないよう右上へ
    if pl0 <= t < sc.S('res') - 0.2: tagl(kx, ky, '栗田艦隊', '第一遊撃部隊', JP, kdx, kdy, 28, alts=[(-50, -175), (-50, -115)])
    if pl0 <= t < sc.E('q') and ns <= 0.1: tagl(nx, ny, '西村艦隊', '第一遊撃部隊 第三部隊', JP, 0, 72, 26)
    if ev0 <= t < sc.E('ev') + 0.3 and ms > 0.05: tag(kx - 0.45 * math.cos(kh), ky, '戦艦武蔵が沈没', (255, 235, 120), 56, 28)
    if qi0 <= t < sc.E('q') + 1.5 and ns > 0.1: tag(nx - 0.5, ny, '西村艦隊の大半が沈没', (255, 235, 120), 80, 28)
    if sc.S('sam') <= t < sc.S('res'): tagl(126.55, 11.3, '米護衛空母の部隊', 'タフィ3（第7艦隊）', US, 0, 84, 24)
    # 凡例（結果パネルが出るときにいっしょにフェードアウトする）
    lk = 1.0 - sm((t - (sc.S('res') - 0.2)) / 0.8)
    if lk > 0.01 and t > 0.4:
        lg = Image.new('RGBA', (W, H), (0, 0, 0, 0)); legend(ImageDraw.Draw(lg), gz, bp)
        if lk < 0.999: lg.putalpha(lg.getchannel('A').point(lambda v: int(v * lk)))
        img = Image.alpha_composite(img.convert('RGBA'), lg).convert('RGB')
    # 暗幕 + 数字パネル / 次回予告
    dr2 = ImageDraw.Draw(img)
    if t >= sc.S('res') - 0.3 and t < sc.S('next') - 0.2:
        pass
    img = overlays(sc, t, img, cam)
    return img

def legend(dr, gz=1.0, bp=1.0):
    """左下の凡例（色の意味）。米側の行は、その色が地図に出る時刻に合わせて出す（海域=gz、上陸地域=bp）"""
    x0, y0 = 50, 1268
    rows = 3 if bp > 0.03 else (2 if gz > 0.03 else 1)
    dr.rounded_rectangle((x0, y0, x0 + 590, y0 + 50 + 36 * (rows - 1) + (0 if rows == 1 else 0)), 14, fill=(8, 16, 30), outline=(110, 150, 190), width=2)
    yy = y0 + 25
    dr.rectangle((x0 + 18, yy - 13, x0 + 50, yy + 13), fill=C_JP, outline=(235, 235, 235), width=2)
    dr.text((x0 + 66, yy), '日本側の支配地域（占領地を含む）', font=F(27), fill=(255, 255, 255), anchor='lm')
    if gz > 0.03:
        al = int(255 * gz)
        yy = y0 + 25 + 36
        dr.rectangle((x0 + 18, yy - 13, x0 + 50, yy + 13), fill=C_US + (int(110 * gz),))
        for xx in range(x0 + 18, x0 + 50, 10):
            dr.line([(xx, yy - 13), (min(xx + 6, x0 + 50), yy - 13)], fill=(150, 180, 230, al), width=3)
            dr.line([(xx, yy + 13), (min(xx + 6, x0 + 50), yy + 13)], fill=(150, 180, 230, al), width=3)
        dr.text((x0 + 66, yy), '米艦隊の展開海域（レイテ湾・略図）', font=F(27), fill=(255, 255, 255, al), anchor='lm')
    if bp > 0.03:
        al = int(255 * min(1.0, bp * 1.5))
        yy = y0 + 25 + 72
        dr.rectangle((x0 + 18, yy - 13, x0 + 50, yy + 13), fill=C_US + (al,), outline=(235, 235, 235, al), width=2)
        dr.text((x0 + 66, yy), '米軍側の支配地域（上陸地域・略図）', font=F(27), fill=(255, 255, 255, al), anchor='lm')

def fit_font(s, size, maxw, lo=22):
    mdr = ImageDraw.Draw(Image.new('RGB', (4, 4)))
    while size > lo and mdr.textlength(s, font=F(size)) > maxw: size -= 2
    return size

BG = None
def make_bg():
    g = np.zeros((H, W, 3), dtype=np.uint8)
    for y in range(H):
        t = y / H
        g[y, :, :] = [int(SEA_TOP[i] * (1 - t) + SEA_BOT[i] * t) for i in range(3)]
    return g

# ---------- オーバーレイ（字幕・タイトル・数字パネル） ----------
def line_at(sc, t):
    for i, l in sc.lines.items():
        if sc.S(i) - 0.05 <= t <= sc.E(i) + 0.35: return i
    return None

def subtitle_chunks(sc, i):
    l = sc.lines[i]; disp = l['display'].replace('\n', ' ')
    # 1行15字前後・2行まで → 30字ごとに分割（句読点優先）
    phrases, cur = [], ''
    for ch in disp:
        cur += ch
        if ch in '、。': phrases.append(cur); cur = ''
    if cur: phrases.append(cur)
    chunks, cur = [], ''
    for p in phrases:
        if cur and len(cur) + len(p) > 28: chunks.append(cur); cur = ''
        cur += p
    if cur: chunks.append(cur)
    w = [len(c) for c in chunks]; tot = sum(w)
    a, b = sc.S(i), sc.E(i) + 0.3
    out, acc = [], 0
    for c, ww in zip(chunks, w):
        out.append((a + (b - a) * acc / tot, a + (b - a) * (acc + ww) / tot, c)); acc += ww
    return out

# ---------- 写真カード（パブリックドメイン画像のみ。出典・ライセンスは photos.json / credits に記録） ----------
_pc = {}
def load_photo(path):
    if path not in _pc:
        _pc[path] = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), path)).convert('RGB')
    return _pc[path]

def photo_active(sc, t):
    """いま表示すべき写真カード [(card, 進行0..1, 不透明度0..1)]"""
    out = []
    for c in getattr(sc, 'cards', []):
        t0 = sc.S(c['line']) + c['a'] * (sc.E(c['line']) - sc.S(c['line']))
        t1 = sc.S(c['line']) + c['b'] * (sc.E(c['line']) - sc.S(c['line']))
        if c.get('dur'): t1 = min(t1, t0 + c['dur'])               # 大きく出す写真は短く（約2秒）
        if t0 - 0.05 <= t <= t1 + 0.4:
            fin = sm((t - t0) / 0.35); fout = 1 - sm((t - t1) / 0.35)
            out.append((c, max(0.0, min(1.0, (t - t0) / max(1e-6, t1 - t0))), max(0.0, min(fin, fout))))
    return out

def photo_cards(sc, t, img):
    act = [a for a in photo_active(sc, t) if a[0].get('kind') != 'pin']
    if not act: return img
    a_max = max(o for _, _, o in act)
    ramp = np.zeros(H, dtype=np.float32)                              # 地図を少し暗くして写真を見やすくする（上下は滑らかに消す）
    ramp[430:1370] = 1.0
    ramp[370:430] = np.linspace(0, 1, 60); ramp[1370:1430] = np.linspace(1, 0, 60)
    al = (ramp * 105 * a_max).astype(np.uint8)[:, None].repeat(W, axis=1)
    dim = Image.new('RGBA', (W, H), (4, 8, 18, 0)); dim.putalpha(Image.fromarray(al, 'L'))
    img = Image.alpha_composite(img, dim)
    for c, prog, op in act:
        if op <= 0.01: continue
        src = load_photo(c['img'])
        sw, sh = src.size
        kind = c.get('kind', 'photo')
        maxw, maxh = {'photo': (940, 600), 'portrait': (470, 640), 'map': (520, 720)}[kind]
        sc_f = min(maxw / sw, maxh / sh); dw, dh = int(sw * sc_f), int(sh * sc_f)
        zoom = 1.0 + 0.06 * prog                                   # ゆっくり寄る（ケン・バーンズ効果）
        cw, ch = int(sw / zoom), int(sh / zoom)
        cx0 = (sw - cw) // 2; cy0 = int((sh - ch) * 0.45)
        pic = src.crop((cx0, cy0, cx0 + cw, cy0 + ch)).resize((dw, dh), Image.LANCZOS)
        cap_h = 104
        mx = W - 60                                                # 枠の最大幅
        fs = 34
        while fs > 24 and ImageDraw.Draw(Image.new('RGB', (4, 4))).textlength(c['caption'], font=F(fs)) > mx - 56: fs -= 2
        cw_ = ImageDraw.Draw(Image.new('RGB', (4, 4))).textlength(c['caption'], font=F(fs))
        crfs = fit_font(c['credit'], 22, mx - 56, 17)                    # 出典の行が長いときは文字を縮めて枠内に収める
        cr_ = ImageDraw.Draw(Image.new('RGB', (4, 4))).textlength(c['credit'], font=F(crfs))
        bw = int(min(mx, max(dw + 24, 620, cw_ + 56, cr_ + 56)))
        total_h = dh + cap_h + 24
        x0 = (W - bw) // 2; y0 = int(870 - total_h / 2 + (1 - op) * 24)
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        d.rounded_rectangle((x0 + 8, y0 + 10, x0 + bw + 8, y0 + total_h + 10), 18, fill=(0, 0, 0, 120))   # 影
        d.rounded_rectangle((x0, y0, x0 + bw, y0 + total_h), 18, fill=(244, 240, 230, 255))
        ov.paste(pic, ((W - dw) // 2, y0 + 12))
        d = ImageDraw.Draw(ov)
        d.rectangle(((W - dw) // 2 - 1, y0 + 11, (W + dw) // 2, y0 + 12 + dh), outline=(60, 56, 48, 255), width=2)
        d.text((W // 2, y0 + 12 + dh + 36), c['caption'], font=F(fs), fill=(24, 22, 18, 255), anchor='mm')
        d.text((W // 2, y0 + 12 + dh + 80), c['credit'], font=F(crfs), fill=(96, 90, 80, 255), anchor='mm')
        if op < 1: ov.putalpha(ov.getchannel('A').point(lambda v: int(v * op)))
        img = Image.alpha_composite(img, ov)
    return img

def fleet_xy(sc, t, key):
    """艦隊の現在位置（経度, 緯度）。'musashi' は栗田艦隊の中の武蔵の位置"""
    k_idx, n_idx, o_idx, h_idx = fleets(sc, t)
    if key == 'musashi':
        kx, ky, kh = route_pos(K_ROUTE, k_idx)
        return kx - 0.45 * math.cos(kh) - 0.12 * math.sin(kh), ky - 0.45 * math.sin(kh) + 0.12 * math.cos(kh)
    r = {'kurita': (K_ROUTE, k_idx), 'nishimura': (N_ROUTE, n_idx), 'ozawa': (O_ROUTE, o_idx), 'halsey': (HAL_ROUTE, h_idx)}[key]
    x, y, _ = route_pos(*r)
    return x, y

PIN_SIZE = {'S': (150, 196), 'M': (330, 236)}      # 人物は小(S)、出来事の写真は中(M)

def pin_cards(sc, t, img, cam):
    """写真を小さなカードにして、地図上の場所（艦隊に付いて動く／固定の地点）に線でつないで表示する"""
    allc = photo_active(sc, t)
    full_op = max([o for c_, _, o in allc if c_.get('kind') != 'pin'] or [0.0])     # 全画面の写真が出ている間は小カードを隠す
    act = [a for a in allc if a[0].get('kind') == 'pin']
    for c, prog, op in act:
        op = op * (1.0 - full_op)
        if op <= 0.01: continue
        if 'follow' in c: fx, fy = fleet_xy(sc, t, c['follow'])
        else: fx, fy = c['at']
        q = cam.p(fx, fy, 0.3)
        if not q: continue
        src = load_photo(c['img']); sw, sh = src.size
        mw, mh = PIN_SIZE[c.get('size', 'S')]
        f = min(mw / sw, mh / sh); dw, dh = int(sw * f), int(sh * f)
        pic = src.resize((dw, dh), Image.LANCZOS)
        rows = c['name'].split('\n'); fs = 24 if c.get('size', 'S') == 'S' else 22; fnt = F(fs)
        mdr = ImageDraw.Draw(Image.new('RGB', (4, 4)))
        tw = int(max(mdr.textlength(r, font=fnt) for r in rows))
        cw = max(dw, tw) + 24; ch = dh + 12 + 34 * len(rows) + 14
        col = JP if c.get('color', 'JP') == 'JP' else US
        side = c.get('side', 'up'); slide = int((1 - op) * 16)
        if side in ('left', 'right'):                                  # 場所の横に置く
            gap = c.get('gap', 46)
            cx = q[0] + (-(cw // 2 + gap) if side == 'left' else (cw // 2 + gap))
            cx = max(cw // 2 + 16, min(W - cw // 2 - 16, cx))
            y0 = int(q[1] - ch // 2 - 24 + c.get('dy', 0) + slide); y1 = y0 + ch
            ex, ey = (cx + cw // 2, y0 + ch // 2) if side == 'left' else (cx - cw // 2, y0 + ch // 2)
        else:
            cx = max(cw // 2 + 16, min(W - cw // 2 - 16, q[0] + c.get('dx', 0)))
            if side == 'up':
                by = q[1] - c.get('gap', 96) + slide; y0 = int(by - ch); y1 = int(by)
            else:
                y0 = int(q[1] + c.get('gap', 64) - slide); y1 = y0 + ch
            ex, ey = cx, (y1 if side == 'up' else y0)
        x0 = int(cx - cw // 2)
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        d.line([(q[0], q[1] - 6), (ex, ey)], fill=col + (255,), width=4)   # 場所とカードを結ぶ線
        d.ellipse((q[0] - 9, q[1] - 15, q[0] + 9, q[1] + 3), fill=col + (255,), outline=(255, 255, 255, 255), width=2)
        d.rounded_rectangle((x0 + 5, y0 + 6, x0 + cw + 5, y1 + 6), 12, fill=(0, 0, 0, 120))
        d.rounded_rectangle((x0, y0, x0 + cw, y1), 12, fill=(244, 240, 230, 255), outline=col + (255,), width=5)
        ov.paste(pic, (int(cx - dw // 2), y0 + 12))
        d = ImageDraw.Draw(ov)
        for i, r in enumerate(rows):
            d.text((cx, y0 + 12 + dh + 26 + 34 * i), r, font=fnt, fill=(24, 22, 18, 255), anchor='mm')
        if op < 1: ov.putalpha(ov.getchannel('A').point(lambda v: int(v * op)))
        img = Image.alpha_composite(img, ov)
    return img

def overlays(sc, t, img, cam):
    img = img.convert('RGBA')
    # 上部タイトル
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rounded_rectangle((60, 150, W - 60, 330), 24, fill=(6, 14, 28, 200), outline=(120, 170, 210, 255), width=3)
    d.text((W // 2, 200), '大東亜戦争 第43回', font=F(38), fill=(190, 215, 240), anchor='mm')
    d.text((W // 2, 275), 'レイテ沖海戦', font=F(84), fill=(255, 255, 255), anchor='mm', stroke_width=2, stroke_fill=(10, 20, 40))
    # 日付チップ
    ch = sc.date_chip(t)
    if ch:
        f = F(34); bb = d.textbbox((W // 2, 385), ch, font=f, anchor='mm')
        d.rounded_rectangle((bb[0] - 18, bb[1] - 8, bb[2] + 18, bb[3] + 8), 14, fill=(12, 24, 44, 220), outline=(255, 214, 102, 255), width=2)
        d.text((W // 2, 385), ch, font=f, fill=(255, 226, 140), anchor='mm')
    img = Image.alpha_composite(img, ov)
    img = photo_cards(sc, t, img)        # 写真カード（字幕・結果パネルより下の層）
    img = pin_cards(sc, t, img, cam)     # 人物の小さな写真（艦隊に付いて動く）
    # 動画の最初の注意書き（歴史の解説であること）。写真カードの暗幕に隠れないよう、写真の上の層に描く
    if getattr(sc, 'notice_open', ''):
        k = min(sm((t - 0.2) / 0.4), 1 - sm((t - (sc.S('bg') - 0.4)) / 0.4))
        if k > 0.01:
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
            rows_ = [r for r in sc.notice_open.replace('。', '。\n').split('\n') if r]
            fs = min(fit_font(r, 34, W - 160, 26) for r in rows_)
            h_ = 24 + 52 * len(rows_)
            d.rounded_rectangle((60, 410, W - 60, 410 + h_), 16, fill=(40, 30, 10, int(240 * k)), outline=(255, 214, 102, int(255 * k)), width=3)
            for j, r in enumerate(rows_):
                d.text((W // 2, 410 + 12 + 26 + 52 * j), r, font=F(fs), fill=(255, 240, 205, int(255 * k)), anchor='mm')
            img = Image.alpha_composite(img, ov)
    # 数字パネル（結果）
    if sc.S('res') - 0.2 <= t:
        img = result_panel(sc, t, img)
    # 次回予告
    if sc.S('next') - 0.2 <= t:
        img = next_card(sc, t, img)
    # 字幕
    i = line_at(sc, t)
    if i is not None:
        chunks_ = subtitle_chunks(sc, i)
        for j_, (a, b, c) in enumerate(chunks_):
            if a - 0.02 <= t <= b + 0.02 or (j_ == len(chunks_) - 1 and t > a):
                img = draw_sub(img, sc.lines[i], c)
                break
    return img.convert('RGB')

def draw_sub(img, line, s):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    quote = line['voice'] == '中性'
    rows = wrap(s, 15)[:2]
    size = 62 if not quote else 58
    lh = size + 16; h = lh * len(rows) + 40 + (46 if quote else 0)
    y0 = 1500 - h // 2 + 0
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

RESULT = None
def result_panel(sc, t, img):
    a = sm((t - (sc.S('res') - 0.2)) / 0.8)
    kb = a * (1 - sm((t - (sc.S('next') + 0.15)) / 0.3))      # 背景：次回予告の板が出そろうまで残す
    k = a * (1 - sm((t - (sc.S('next') - 0.35)) / 0.3))       # 棒グラフ・文字：次回予告が出る前に消す（重ならないように）
    if kb <= 0.01: return img
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rectangle((0, 0, W, H), fill=(4, 8, 18, int(255 * kb)))
    if k <= 0.01: return Image.alpha_composite(img, ov)
    items = sc.result_items                  # (名前, 隻数, 'JP'|'US')。日本側と米側を同じ縮尺で並べる
    cam = Cam(0, 0.6, 11.5, 36); cam.cy = H * 0.50
    d2 = ImageDraw.Draw(ov)
    d2.text((W // 2, 520), sc.result_title, font=F(fit_font(sc.result_title, 40, W - 100, 28)), fill=(255, 255, 255, int(255 * k)), anchor='mm')
    n = len(items); sp, gap = 1.12, 0.7
    n_jp = sum(1 for it in items if it[2] == 'JP')
    total = (n - 1) * sp + gap
    COL = {'JP': JP, 'US': US}
    grp = {'JP': [], 'US': []}
    for i, (nm, cnt, g) in enumerate(items):
        grow = sm((t - sc.S('res') - 0.3 - 0.3 * i) / 0.9) * k
        x = -total / 2 + i * sp + (gap if i >= n_jp else 0.0)
        grp[g].append(x)
        hgt = cnt * 0.30 * grow
        faces = box_faces(x, 0, 0, 0.7, 0.7, max(0.02, hgt), 0)
        its = []
        for f in faces:
            pr = [cam.p(*q) for q in f]
            if any(q is None for q in pr): continue
            its.append((sum(q[2] for q in pr) / 4, [(q[0], q[1]) for q in pr], shade(f)))
        its.sort(key=lambda z: -z[0])
        for _, pts, sh in its:
            c = tuple(min(255, int(COL[g][j] * (0.45 + 0.75 * sh))) for j in range(3)) + (int(255 * k),)
            d2.polygon(pts, fill=c, outline=(20, 8, 8, int(255 * k)))
        q = cam.p(x, 0, max(0.02, hgt))
        if q: d2.text((q[0], q[1] - 32), f'{cnt}隻' if cnt else '', font=F(40), fill=(255, 226, 140, int(255 * k)), anchor='mm')
        q0 = cam.p(x, -0.8, 0)
        if q0:
            for r_i, r_ in enumerate(nm.split('\n')):
                d2.text((q0[0], q0[1] + 32 + 34 * r_i), r_, font=F(30), fill=(255, 255, 255, int(255 * k)), anchor='mm')
    for g, lab in (('JP', '日本側 計%d隻'), ('US', '米側（主な艦艇）計%d隻')):
        if not grp[g]: continue
        tot = sum(it[1] for it in items if it[2] == g)
        xm = (grp[g][0] + grp[g][-1]) / 2; q0 = cam.p(xm, -0.8, 0)
        if q0: d2.text((q0[0], q0[1] + 130), lab % tot, font=F(38), fill=COL[g] + (int(255 * k),), anchor='mm', stroke_width=2, stroke_fill=(8, 14, 26, int(255 * k)))
    if getattr(sc, 'result_note', ''):
        rows = sc.result_note.split('\n')
        for r_i, r_ in enumerate(rows):
            d2.text((W // 2, 1290 + 40 * r_i), r_, font=F(fit_font(r_, 30, W - 120, 22)), fill=(210, 222, 236, int(255 * k)), anchor='mm')
    return Image.alpha_composite(img, ov)

def next_card(sc, t, img):
    a = sm((t - (sc.S('next') - 0.1)) / 0.55)
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rectangle((0, 0, W, H), fill=(4, 8, 18, int(255 * a)))
    d.rounded_rectangle((90, 600, W - 90, 1000), 30, fill=(10, 22, 42, int(255 * a)), outline=(255, 214, 102, int(255 * a)), width=5)
    d.text((W // 2, 680), '次回予告（来週金曜）', font=F(44), fill=(255, 226, 140, int(255 * a)), anchor='mm')
    d.text((W // 2, 780), '第44回', font=F(60), fill=(255, 255, 255, int(255 * a)), anchor='mm')
    d.text((W // 2, 890), sc.next_title, font=F(fit_font(sc.next_title, 74, W - 240)), fill=(255, 255, 255, int(255 * a)), anchor='mm')
    y = 1080
    for s_, fs in [(getattr(sc, 'credit', ''), 34), (getattr(sc, 'credit2', '') if sc.cards else '', 28)]:
        if s_: d.text((W // 2, y), s_, font=F(fs), fill=(200, 215, 230, int(255 * a)), anchor='mm'); y += 56
    nc = getattr(sc, 'notice_close', '')
    if nc:                                               # 動画の最後の注意書き
        rows = [r for r in nc.split('\n')]
        d.rounded_rectangle((50, y + 10, W - 50, y + 30 + 52 * len(rows)), 16, fill=(40, 30, 10, int(255 * a)), outline=(255, 214, 102, int(255 * a)), width=3)
        for k_, r in enumerate(rows):
            d.text((W // 2, y + 44 + 52 * k_), r, font=F(fit_font(r, 30, W - 130, 28)), fill=(255, 240, 205, int(255 * a)), anchor='mm')
    return Image.alpha_composite(img, ov)

# ---------- メイン ----------
def build_scenario(lines_path, timings_path):
    meta = json.load(open(lines_path, encoding='utf-8'))
    lines = meta['lines']; tm = json.load(open(timings_path, encoding='utf-8'))
    sc = Scenario(lines, tm)
    sc.roles = meta['roles']
    sc.result_items = [tuple(x) for x in meta['result_items']]
    sc.result_title = meta.get('result_title', '沈没した艦艇（資料により差あり）'); sc.result_note = meta.get('result_note', '')
    sc.notice_open = meta.get('notice_open', ''); sc.notice_close = meta.get('notice_close', '')
    sc.next_title = meta['next_title']
    sc.credit = meta.get('credit', '')
    sc.credit2 = meta.get('credit2', '')
    pj = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'photos.json')
    sc.cards = json.load(open(pj, encoding='utf-8'))['cards'] if os.path.exists(pj) and os.environ.get('NO_PHOTOS') != '1' else []
    base = os.path.dirname(os.path.abspath(__file__))
    miss = [c['img'] for c in sc.cards if not os.path.exists(os.path.join(base, c['img']))]
    if miss:
        if os.environ.get('ALLOW_MISSING') == '1':
            sys.stderr.write('WARN: 画像なし→スキップ: %s\n' % miss)
            sc.cards = [c for c in sc.cards if c['img'] not in miss]
        else:
            raise SystemExit('画像が見つかりません: %s' % miss)
    chips = meta['date_chips']      # [[line_id, text], ...]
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
