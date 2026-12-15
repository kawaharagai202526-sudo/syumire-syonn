#!/usr/bin/env python3
"""疑似3D（透視投影）で描く解説動画レンダラ（WW2ドイツ編：東部戦線の地図）。
大東亜戦争 第43回（work_daitoa_43/render.py）の仕組みを流用し、地図・部隊の動き・注意書きを東部戦線用に作り直したもの。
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

# ---------- 色（ドイツ＝灰色／ソ連＝赤／その他の枢軸国＝暗い灰色。ナチスのシンボルは使わない） ----------
SEA_TOP, SEA_BOT = (12, 28, 52), (22, 70, 96)        # 地図の外側の背景
LAND_TOP, LAND_SIDE, LAND_LINE = (96, 110, 82), (56, 66, 50), (150, 165, 125)
WATER, WATER_LINE, RIVER = (30, 78, 112), (90, 150, 190), (86, 150, 205)
DE, RU, AX = (176, 182, 190), (226, 84, 66), (118, 124, 134)
GOLD = (255, 214, 102)
JP, US = RU, DE        # pin_cards の color 指定（'JP'→赤＝ソ連、'US'→灰＝ドイツ）との互換
def mix(a, b, t): return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

# ---------- 地図データ（経度,緯度）→ 地図座標（緯度48.5°付近の縮尺で東西を縮める） ----------
def M(lon, lat): return ((lon - 44.0) * 0.68, lat - 48.5)
def MP(pts): return [M(*p) for p in pts]

LAND_BASE = MP([(22, 37), (62, 37), (62, 60), (22, 60)])
SEAS = {
 'black': MP([(22,40),(22,45.2),(28.5,45.2),(30.7,46.4),(32.2,46.4),(33.3,45.9),(33.6,45.2),(32.6,44.6),(33.7,44.4),(35.0,44.8),(35.6,45.3),(36.6,45.3),(37.4,44.9),(38.0,44.5),(39.2,43.9),(40.0,43.4),(41.2,42.9),(41.8,42.0),(42.0,40)]),
 'azov':  MP([(35.4,45.6),(36.6,45.35),(37.4,45.2),(38.2,46.0),(38.4,46.7),(39.0,47.1),(38.0,47.15),(36.9,46.8),(35.6,46.3)]),
 'caspian': MP([(47.0,44.6),(47.6,45.4),(48.4,46.2),(49.4,46.6),(51.2,46.9),(53.2,46.6),(53.8,45.2),(54.2,42.0),(54.2,37.5),(49.0,37.5),(49.6,40.2),(50.4,40.6),(49.4,41.7),(48.4,42.6),(47.6,43.4)]),
}
RIVERS = {
 'volga': MP([(50.1,53.2),(48.6,53.0),(46.0,51.6),(45.4,50.1),(44.5,48.8),(44.6,48.0),(46.0,47.0),(48.0,46.35),(49.0,46.0)]),
 'don': MP([(39.1,53.0),(39.2,51.7),(40.1,50.5),(41.3,49.9),(42.7,49.6),(43.4,49.0),(43.6,48.6),(42.8,48.0),(42.1,47.65),(40.9,47.4),(39.7,47.2),(38.9,47.1)]),
}
CAUCASUS = MP([(38.8,44.3),(40.2,43.7),(42.0,43.2),(44.0,42.9),(46.0,42.6),(48.0,42.0)])   # コーカサス山脈の稜線
CITIES = [('rostov','ロストフ',39.7,47.2,(-90,-34)), ('stalingrad','スターリングラード',44.5,48.7,(150,40)), ('kalach','カラチ',43.45,48.7,(-86,22)),
          ('voronezh','ヴォロネジ',39.2,51.7,(-86,0)), ('kharkov','ハリコフ',36.2,50.0,(0,-34)), ('baku','バクー',49.9,40.4,(-58,-30)),
          ('grozny','グロズヌイ',45.7,43.3,(60,-30)), ('maikop','マイコプ',40.1,44.6,(-64,-30))]
SEA_LABELS = [('黒海',31.0,43.3),('アゾフ海',37.2,46.2),('カスピ海',51.2,43.6)]
RIVER_LABELS = [('ヴォルガ川',46.4,49.5,),('ドン川',41.6,49.95)]

# 部隊の進路（地図座標に変換して使う）
G6   = MP([(37.0,49.4),(39.4,49.2),(41.4,49.1),(43.0,48.9),(44.0,48.75)])      # ドイツ第6軍：ハリコフ方面→ドン川→スターリングラード
G4   = MP([(38.8,47.3),(41.0,47.7),(42.8,47.9),(44.1,48.25)])                  # ドイツ第4装甲軍
GA   = MP([(38.4,46.8),(39.6,45.6),(41.0,44.7),(43.2,44.0)])                   # コーカサス（油田）方面のA軍集団
URA_N = MP([(42.2,50.1),(42.9,49.5),(43.45,48.9)])                              # ソ連軍の反攻・北側
URA_S = MP([(44.9,46.9),(44.3,47.6),(43.55,48.5)])                             # ソ連軍の反攻・南側
RELIEF = MP([(42.6,47.2),(43.2,47.7),(43.55,48.0)])                            # 冬の嵐作戦（救援）
AIR = MP([(38.6,48.9),(41.0,48.9),(43.6,48.8)])                                # 空輸の経路

# ---------- 前線と支配地域（略図：おおよその位置。経度,緯度） ----------
# 14点を北→南（ドン川・ヴォルガ川・コーカサスの順）にたどる。0=1942年6月（ブラウ作戦の前）、1=1942年9月ごろ（最大進出）、2=11月23日（包囲完成）、3=1943年2月初め
FRONT = {
 0: [(36.8,54.0),(36.4,53.0),(37.3,52.3),(37.0,51.0),(36.9,50.3),(37.4,49.6),(37.9,49.0),(38.2,48.5),(38.5,48.0),(38.8,47.6),(39.0,47.2),(39.0,47.1),(38.4,46.6),(37.6,45.3)],
 1: [(36.8,54.0),(36.4,53.0),(37.0,52.6),(37.6,52.2),(38.3,52.0),(39.35,51.7),(40.6,50.4),(42.7,49.6),(43.5,48.9),(44.55,48.85),(44.7,46.4),(45.1,43.5),(39.9,44.0),(37.8,44.7)],
 2: [(36.8,54.0),(36.4,53.0),(37.0,52.6),(37.6,52.2),(38.3,52.0),(39.35,51.7),(40.3,50.3),(41.3,49.5),(41.9,48.7),(43.0,47.8),(44.7,46.4),(45.1,43.5),(39.9,44.0),(37.8,44.7)],
 3: [(36.8,54.0),(36.4,53.0),(36.9,52.4),(37.3,51.6),(37.5,51.0),(37.8,50.4),(38.0,49.7),(39.2,49.0),(40.3,48.2),(40.0,47.3),(40.2,46.5),(39.6,45.4),(38.8,44.9),(37.8,44.7)],
}
GER_TAIL = [(37.0,44.5),(36.0,43.5),(34.0,41.0),(22,40.6)]
SOV_TAIL = [(37.0,44.5),(38.5,44.3),(39.7,43.5),(41.2,42.9),(41.8,42.0),(43.5,41.2),(44.8,39.7),(46.0,38.9),(47.4,39.4),(48.0,39.7),(48.4,39.3),(48.9,38.4),(49.0,38.4),(54.2,37.6),(62,37.5),(62,60),(36.8,60)]
C_GER, C_SOV = (98, 116, 142), (128, 92, 80)     # 枢軸側（ドイツなど）＝青みの灰色、ソ連側＝赤茶色

def front_at(sc, t):
    S, E = sc.S, sc.E
    keys = [(0, 0.0), (S('bg'), 0.0), (E('ord'), 1.0), (S('ura'), 1.0), (E('ura'), 2.0), (S('sur'), 2.0), (E('sur'), 3.0), (1e9, 3.0)]
    st = anchors(keys, t); i = min(2, int(st)); f = sm(st - i)
    return [(lerp(a[0], b[0], f), lerp(a[1], b[1], f)) for a, b in zip(FRONT[i], FRONT[i + 1])]

def territory(sc, t):
    fr = front_at(sc, t); S, E = sc.S, sc.E
    ring = sm((t - (S('ura') - 0.3)) / 0.6) * (1 - sm((t - lerp(S('sur'), E('sur'), 0.5)) / max(0.4, 0.5 * (E('sur') - S('sur')))))
    pocket = [(RING_C[0] + RING_R[0] * 1.15 * math.cos(a / 32 * 2 * math.pi), RING_C[1] + RING_R[1] * 1.15 * math.sin(a / 32 * 2 * math.pi)) for a in range(32)]
    return MP([(22, 60), (36.8, 60)] + fr + GER_TAIL), MP(fr + SOV_TAIL), MP(fr), pocket, ring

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

def lerp(a, b, t): return a + (b - a) * t

# ---------- 描画ヘルパ ----------
def text(dr, xy, s, size, fill=(255,255,255), stroke=(8,14,26), sw=4, anchor='mm'):
    dr.text(xy, s, font=F(size), fill=fill, stroke_width=sw, stroke_fill=stroke, anchor=anchor)

def chip(dr, xy, s, size, color, anchor='mm'):
    f = F(size); bb = dr.textbbox(xy, s, font=f, anchor=anchor)
    pad = 10
    dr.rounded_rectangle((bb[0]-pad, bb[1]-pad//2-2, bb[2]+pad, bb[3]+pad//2+2), 12, fill=(10,20,36), outline=color, width=3)
    dr.text(xy, s, font=f, fill=(255,255,255), anchor=anchor)

def poly_pts(cam, pts, z=0.0):
    out = [cam.p(x, y, z) for x, y in pts]
    return None if any(o is None for o in out) else [(o[0], o[1]) for o in out]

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

def draw_land(dr, cam, h=0.22, terr=None):
    top = poly_pts(cam, LAND_BASE, h); base = poly_pts(cam, LAND_BASE, 0.0)
    if top and base:                                        # 地図の縁（側面）は全頂点が見えるときだけ
        n = len(LAND_BASE)
        for i in range(n):
            j = (i + 1) % n
            dr.polygon([base[i], base[j], top[j], top[i]], fill=LAND_SIDE)
    tp = poly_clip(cam, LAND_BASE, h)
    if tp: dr.polygon(tp, fill=LAND_TOP)
    if terr:                                                 # 両陣営の支配地域に色を付ける（ソ連側→枢軸側の順に重ねる。海は後で上から描く）
        ger, sov, _fr, pocket, pk = terr
        for pts, col in ((sov, C_SOV), (ger, C_GER)):
            q_ = poly_clip(cam, pts, h + 0.004)
            if q_: dr.polygon(q_, fill=col)
        if pk > 0.02:
            q_ = poly_clip(cam, pocket, h + 0.006)
            if q_: dr.polygon(q_, fill=mix(C_SOV, C_GER, pk))
    gc = mix(LAND_TOP, (170, 190, 150), 0.16)               # 経緯線（2度ごと）
    for lon in range(22, 63, 2):
        a, b = cam.p(*M(lon, 37), h + 0.002), cam.p(*M(lon, 60), h + 0.002)
        if a and b: dr.line([a[:2], b[:2]], fill=gc, width=1)
    for lat in range(38, 60, 2):
        a, b = cam.p(*M(22, lat), h + 0.002), cam.p(*M(62, lat), h + 0.002)
        if a and b: dr.line([a[:2], b[:2]], fill=gc, width=1)
    for pts in SEAS.values():                               # 海
        p = poly_clip(cam, pts, h + 0.01)
        if p: dr.polygon(p, fill=WATER, outline=WATER_LINE)
    for pts in RIVERS.values():                             # 川
        q = [cam.p(x, y, h + 0.02) for x, y in pts]; q = [a[:2] for a in q if a]
        if len(q) > 1: dr.line(q, fill=RIVER, width=max(3, min(10, int(160 / max(1.5, cam.d)))), joint='curve')
    if terr:                                                # 前線（おおよその位置）
        wl = max(3, min(8, int(120 / max(1.5, cam.d))))
        for run in line_clip(cam, terr[2], h + 0.03):
            if len(run) > 1:
                dr.line(run, fill=(18, 22, 30), width=wl + 4, joint='curve'); dr.line(run, fill=(246, 238, 208), width=wl, joint='curve')
    for k, (x, y) in enumerate(CAUCASUS):                   # 山脈（小さな三角柱）
        for dx, dy, s in [(0, 0, 1.0), (0.22, -0.1, 0.7), (-0.2, 0.12, 0.8)]:
            b = cam.p(x + dx, y + dy, h); a = cam.p(x + dx, y + dy, h + 0.5 * s * max(0.4, cam.d / 20))
            if a and b:
                w = 36 * s * 12 / max(6, cam.d)
                dr.polygon([(b[0] - w, b[1]), (b[0] + w, b[1]), (a[0], a[1])], fill=mix(LAND_SIDE, (210, 215, 220), 0.25), outline=LAND_LINE)

UNIT = {  # (車体の長さ, 幅, 高さ, 砲塔(長さ,幅,高さ,前後位置))
 'TK': (1.0, 0.62, 0.22, (0.46, 0.4, 0.18, -0.1)),
 'TK2': (0.8, 0.5, 0.18, (0.36, 0.32, 0.15, -0.1)),
}
def draw_tank(dr, cam, x, y, hd, color, sc=1.0, kind='TK'):
    L, Wd, Hh, (sl, sw_, sh_, so) = UNIT[kind]
    s = cam.d * 0.04 * sc
    faces = box_faces(x, y, 0.22, L*s, Wd*s, Hh*s, hd)
    ch, sn = math.cos(hd), math.sin(hd)
    faces += box_faces(x + so*L*s*ch*0.5, y + so*L*s*sn*0.5, 0.22 + Hh*s, sl*s, sw_*s, sh_*s, hd)
    faces += box_faces(x + 0.62*L*s*ch, y + 0.62*L*s*sn, 0.22 + Hh*s*1.35, 0.85*L*s, 0.09*s, 0.07*s, hd)   # 砲身
    items = []
    for f in faces:
        pr = [cam.p(*q) for q in f]
        if any(q is None for q in pr): continue
        items.append((sum(q[2] for q in pr) / 4, [(q[0], q[1]) for q in pr], shade(f)))
    items.sort(key=lambda t: -t[0])
    for _, pts, shd in items:
        c = tuple(min(255, int(color[i] * (0.45 + 0.75 * shd))) for i in range(3))
        dr.polygon(pts, fill=c, outline=mix(c, (0, 0, 0), 0.5))

def draw_group(dr, cam, x, y, hd, color, n=4, spread=0.22, sc=1.0, kind='TK'):
    """戦車の簡易モデルを n 両、隊形で並べる（奥から手前の順に描く）"""
    offs = [(0, 0), (-0.55, 0.32), (-0.55, -0.32), (-1.1, 0.0), (-1.1, 0.62), (-1.1, -0.62)][:n]
    ch, sn = math.cos(hd), math.sin(hd)
    pts = [(x + (ox * ch - oy * sn) * spread * cam.d / 6, y + (ox * sn + oy * ch) * spread * cam.d / 6) for ox, oy in offs]
    pts.sort(key=lambda p: -p[1])
    for px, py in pts: draw_tank(dr, cam, px, py, hd, color, sc, kind)

def draw_block(dr, cam, x, y, w, d, h, color):
    faces = box_faces(x, y, 0.22, w, d, h, 0.0)
    items = []
    for f in faces:
        pr = [cam.p(*q) for q in f]
        if any(q is None for q in pr): continue
        items.append((sum(q[2] for q in pr) / 4, [(q[0], q[1]) for q in pr], shade(f)))
    items.sort(key=lambda t: -t[0])
    for _, pts, shd in items:
        c = tuple(min(255, int(color[i] * (0.45 + 0.75 * shd))) for i in range(3))
        dr.polygon(pts, fill=c, outline=mix(c, (0, 0, 0), 0.5))

def draw_plane(dr, cam, x, y, hd, color, sc=1.0):
    s = cam.d * 0.03 * sc
    faces = box_faces(x, y, 0.6, 0.9*s, 0.18*s, 0.14*s, hd) + box_faces(x, y, 0.6, 0.22*s, 1.0*s, 0.05*s, hd)
    items = []
    for f in faces:
        pr = [cam.p(*q) for q in f]
        if any(q is None for q in pr): continue
        items.append((sum(q[2] for q in pr) / 4, [(q[0], q[1]) for q in pr], shade(f)))
    items.sort(key=lambda t: -t[0])
    for _, pts, shd in items:
        c = tuple(min(255, int(color[i] * (0.45 + 0.75 * shd))) for i in range(3))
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
    sp = [cam.p(x, y, 0.25) for x, y in pts]
    sp = [q for q in sp if q]
    solid = []
    for a, b in zip(sp, sp[1:]):
        if dashed:
            d = math.hypot(b[0]-a[0], b[1]-a[1]); k = max(1, int(d // 22))
            for m in range(k):
                t0, t1 = m / k, (m + 0.55) / k
                seg = [(lerp(a[0], b[0], t0), lerp(a[1], b[1], t0)), (lerp(a[0], b[0], t1), lerp(a[1], b[1], t1))]
                dr.line(seg, fill=(18, 22, 30), width=width + 4); dr.line(seg, fill=color, width=width)
        else:
            solid.append((a[:2], b[:2]))
    for a, b in solid: dr.line([a, b], fill=(18, 22, 30), width=width + 4)
    for a, b in solid: dr.line([a, b], fill=color, width=width)
    if arrow and len(sp) >= 2:
        a, b = sp[-2], sp[-1]; ang = math.atan2(b[1]-a[1], b[0]-a[0]); r = 24
        dr.polygon([(b[0]+r*math.cos(ang), b[1]+r*math.sin(ang)), (b[0]+r*0.6*math.cos(ang+2.5), b[1]+r*0.6*math.sin(ang+2.5)), (b[0]+r*0.6*math.cos(ang-2.5), b[1]+r*0.6*math.sin(ang-2.5))], fill=color, outline=(18, 22, 30))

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

# ---------- カメラ・部隊の動き ----------
CITY = M(44.15, 48.55)          # 市街戦の図の中心（市街は見やすいように拡大して描く）
RING_C, RING_R = M(44.08, 48.68), (0.28, 0.24)   # 包囲された枢軸軍の範囲（楕円）

def camera(sc, t):
    m4 = lerp(sc.S('adv'), sc.E('adv'), 0.42)
    keys = [
        (0.0, (*M(43.2, 47.9), 14, 56)),
        (sc.S('bg'), (*M(43.2, 47.9), 14, 56)), (sc.E('bg'), (*M(42.6, 47.7), 11, 55)),
        (sc.S('ord') + 0.2, (*M(43.6, 48.5), 7, 54)), (sc.E('ord'), (*M(43.8, 48.6), 6, 54)),
        (m4, (*M(43.9, 48.6), 4.5, 52)), (m4 + 1.8, (*CITY, 1.35, 50)), (sc.E('adv'), (*CITY, 1.3, 50)),
        (sc.S('ura'), (*CITY, 1.3, 50)), (sc.S('ura') + 1.4, (*M(43.6, 48.8), 3.5, 54)), (sc.E('ura'), (*M(43.6, 48.8), 3.2, 54)),
        (sc.S('rel'), (*M(43.3, 48.3), 3.8, 54)), (sc.E('rel'), (*M(43.2, 48.4), 3.8, 54)),
        (sc.S('sur'), (*M(43.9, 48.6), 3.4, 52)), (sc.E('sur'), (*M(44.0, 48.6), 3.1, 52)),
        (sc.S('res'), (*M(44.0, 48.0), 10, 56)), (sc.total, (*M(44.0, 47.8), 12, 56)),
    ]
    ks = [keys[0]]
    for tt, v in keys[1:]: ks.append((max(tt, ks[-1][0] + 0.01), v))
    for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
        if t <= t1:
            u = sm((t - t0) / max(1e-6, t1 - t0)) if t1 - t0 > 0 else 1
            return Cam(*[lerp(v0[k], v1[k], u) for k in range(4)])
    return Cam(*ks[-1][1])

def idxs(sc, t):
    m4 = lerp(sc.S('adv'), sc.E('adv'), 0.42)
    g6 = anchors([(0, 0), (sc.S('bg'), 0), (sc.E('bg'), 2.0), (sc.E('ord'), 2.7), (m4, 4.0), (1e9, 4.0)], t)
    g4 = anchors([(0, 0), (sc.S('bg'), 0), (sc.E('bg'), 1.5), (sc.E('ord'), 2.1), (m4, 3.0), (1e9, 3.0)], t)
    ga = anchors([(0, 0), (sc.S('bg'), 0), (sc.E('bg'), 2.0), (sc.E('ord'), 3.0), (1e9, 3.0)], t)
    return g6, g4, ga

def unit_xy(sc, t, key):
    g6, g4, ga = idxs(sc, t)
    if key == 'sixth': x, y, _ = route_pos(G6, g6); return x, y
    raise KeyError(key)

def city_blocks(u):
    """市街戦の図：ドイツ側が西から押し、ソ連側がヴォルガ川の岸に残る。建物は戦いが進むほど崩れる。"""
    out = []
    for i in range(5):
        for j in range(8):
            x = CITY[0] - 0.20 + i * 0.075; y = CITY[1] - 0.30 + j * 0.085
            h0 = 0.05 + 0.05 * ((i * 7 + j * 3) % 4) / 3
            h = h0 * (1 - 0.65 * sm(u * 1.2 - (i * 0.05 + 0.02 * ((j * 5) % 3))))
            out.append((y, x, h))
    out.sort(key=lambda a: -a[0])
    return out

def render(sc, t):
    cam = camera(sc, t)
    img = Image.new('RGB', (W, H)); img.paste(Image.fromarray(BG), (0, 0))
    dr = ImageDraw.Draw(img)
    draw_land(dr, cam, terr=territory(sc, t))
    far = cam.d > 3
    # 地名・海・川の名前（カメラに近いものだけ）
    rad = cam.d * 0.85
    for key, nm, lon, lat, (ox, oy) in CITIES:
        x, y = M(lon, lat)
        if abs(x - cam.tx) > rad * 1.15 or abs(y - cam.ty) > rad * 1.15: continue
        if not far: continue
        q = cam.p(x, y, 0.25)
        if q:
            dr.ellipse((q[0] - 8, q[1] - 8, q[0] + 8, q[1] + 8), fill=(250, 240, 200), outline=(20, 20, 20), width=2)
            text(dr, (q[0] + ox * (1 if far else 0.6), q[1] + oy), nm, 28 if cam.d < 14 else 24, (240, 245, 225), sw=3)
    if far:
        for nm, lon, lat in SEA_LABELS:
            x, y = M(lon, lat); q = cam.p(x, y, 0.25)
            if q and abs(x - cam.tx) < rad * 1.2 and abs(y - cam.ty) < rad * 1.2: text(dr, q[:2], nm, 28, (150, 200, 235), sw=3)
        for nm, lon, lat in RIVER_LABELS:
            x, y = M(lon, lat); q = cam.p(x, y, 0.25)
            if q and abs(x - cam.tx) < rad * 1.2 and abs(y - cam.ty) < rad * 1.2: text(dr, q[:2], nm, 26, (150, 200, 235), sw=3)
    g6, g4, ga = idxs(sc, t)
    S, E = sc.S, sc.E
    m4 = lerp(S('adv'), E('adv'), 0.42)
    # ---- ドイツ軍の進撃（灰色の破線の矢印） ----
    if S('bg') - 0.2 <= t < S('ura'):
        pl = sc.prog('bg', t, 0.0, 0.9) if t < E('bg') else 1.0
        if t < m4 + 0.5:
            draw_trail(dr, cam, G6, max(0.01, g6), DE, True, 5, arrow=g6 < 3.99)
            draw_trail(dr, cam, G4, max(0.01, g4), DE, True, 5, arrow=g4 < 2.99)
            draw_trail(dr, cam, GA, max(0.01, ga), DE, True, 5, arrow=ga < 2.99)
    # ---- 戦車の簡易モデル ----
    draws = []
    if t < S('ura') - 0.2 and cam.d > 3:
        for route, idx, n in [(G6, g6, 4), (G4, g4, 3), (GA, ga, 3)]:
            x, y, hd = route_pos(route, idx); draws.append((y, ('grp', x, y, hd, DE, n)))
    # ソ連軍（命令第227号の頃からスターリングラード周辺に）
    sov_on = sm((t - (S('ord') - 0.3)) / 1.2)
    if sov_on > 0.02 and t < S('ura') - 0.2 and cam.d > 3:
        sx, sy = M(44.45, 48.55)
        for k, (dx, dy) in enumerate([(0.0, 0.0), (0.0, 0.35), (0.0, -0.3)]):
            draws.append((sy + dy, ('grp', sx + dx, sy + dy, math.pi, mix(LAND_TOP, RU, sov_on), 3)))
    for _, d in sorted(draws, key=lambda a: -a[0]):
        _, x, y, hd, col, n = d[0], d[1], d[2], d[3], d[4], d[5]
        draw_group(dr, cam, x, y, hd, col, n=n)
    # ---- 市街戦（拡大図） ----
    if S('adv') + 0.5 * (E('adv') - S('adv')) < t < S('ura') - 0.1 and cam.d < 3:
        u = sc.lin('adv', t, 0.45, 1.0) if t <= E('adv') else 1.0
        for _, x, h in city_blocks(u):
            draw_block(dr, cam, x, _, 0.055, 0.06, max(0.012, h), mix((150, 140, 128), (86, 80, 76), u))
        gx = lerp(CITY[0] - 0.26, CITY[0] - 0.02, sm(u))         # ドイツ軍：西から
        for k, dy in enumerate([-0.25, -0.05, 0.15, 0.3]):
            draw_tank(dr, cam, gx - 0.03 * (k % 2), CITY[1] + dy, 0.0, DE, 2.4)
        for k, dy in enumerate([-0.3, -0.12, 0.06, 0.24]):       # ソ連軍：ヴォルガ川の岸
            draw_tank(dr, cam, CITY[0] + 0.24, CITY[1] + dy, math.pi, RU, 2.4)
        vx0 = cam.p(CITY[0] + 0.32, CITY[1] - 0.45, 0.24); vx1 = cam.p(CITY[0] + 0.32, CITY[1] + 0.45, 0.24)
        if vx0 and vx1: dr.line([vx0[:2], vx1[:2]], fill=RIVER, width=16)
        q = cam.p(CITY[0] + 0.34, CITY[1] - 0.46, 0.3)
        if q: text(dr, (q[0] + 10, q[1]), 'ヴォルガ川', 26, (150, 200, 235), sw=3)
        tag(cam, dr, CITY[0] - 0.14, CITY[1] - 0.36, 'ドイツ軍', DE, 0, 28)
        tag(cam, dr, CITY[0] + 0.22, CITY[1] - 0.36, 'ソ連軍', RU, 0, 28)
    # ---- ソ連軍の反攻（赤い矢印）と包囲 ----
    if S('ura') - 0.1 <= t < S('sur') and cam.d > 3:
        pu = sc.lin('ura', t, 0.05, 0.62)
        for route in (URA_N, URA_S):
            draw_trail(dr, cam, route, max(0.01, pu * (len(route) - 1)), RU, False, 8, arrow=pu < 1.0)
            x, y, hd = route_pos(route, pu * (len(route) - 1)); draw_group(dr, cam, x, y, hd, RU, n=3, sc=1.5)
        ring_on = sm((t - lerp(S('ura'), E('ura'), 0.55)) / 1.0)
        shrink = 1.0 - 0.55 * sm((t - S('sur')) / (E('sur') - S('sur') + 0.1)) if t >= S('sur') else 1.0
        if ring_on > 0.02:
            pts = [(RING_C[0] + RING_R[0] * math.cos(a / 24 * 2 * math.pi), RING_C[1] + RING_R[1] * math.sin(a / 24 * 2 * math.pi)) for a in range(25)]
            sp = [cam.p(x, y, 0.25) for x, y in pts]
            for a, b in zip(sp[::2], sp[1::2]):
                if a and b: dr.line([a[:2], b[:2]], fill=mix(LAND_TOP, DE, ring_on), width=7)
        # 包囲された枢軸軍
        for dx, dy in [(0.0, 0.0), (-0.22, 0.12), (0.18, -0.1)]:
            draw_group(dr, cam, RING_C[0] + dx, RING_C[1] + dy, 0.0, mix(DE, AX, 0.3), n=3, sc=1.5)
    # ---- 救援作戦と空輸 ----
    if S('rel') - 0.2 <= t < S('sur') - 0.2 and cam.d > 3:
        pr = sc.lin('rel', t, 0.05, 0.75)
        draw_trail(dr, cam, RELIEF, max(0.01, pr * (len(RELIEF) - 1)), DE, True, 6, arrow=pr < 1.0)
        x, y, hd = route_pos(RELIEF, pr * (len(RELIEF) - 1)); draw_group(dr, cam, x, y, hd, DE, n=3, sc=1.5)
        draw_trail(dr, cam, AIR, (len(AIR) - 1) * 0.999, mix(LAND_TOP, DE, 0.8), True, 4, arrow=False)
        for k in range(3):
            f = (sc.lin('rel', t, 0.0, 1.0) * 1.6 + k / 3.0) % 1.0
            x, y, hd = route_pos(AIR, f * (len(AIR) - 1)); draw_plane(dr, cam, x, y, hd, DE, 2.2)
    # ---- 降伏（ソ連軍が輪をせばめる） ----
    if S('sur') - 0.1 <= t < S('next') and cam.d > 3:
        us = sc.lin('sur', t, 0.1, 0.9)
        for k, a in enumerate([0.2, 1.4, 2.6, 3.9, 5.1]):
            x0, y0 = RING_C[0] + RING_R[0] * 1.2 * math.cos(a), RING_C[1] + RING_R[1] * 1.2 * math.sin(a)
            x1, y1 = RING_C[0] + 0.12 * math.cos(a), RING_C[1] + 0.1 * math.sin(a)
            draw_tank(dr, cam, lerp(x0, x1, sm(us)), lerp(y0, y1, sm(us)), math.atan2(y1 - y0, x1 - x0), RU, 1.6)
    # ---- ラベル ----
    if far and S('bg') - 0.2 <= t < S('ord'):
        x, y, hd = route_pos(G6, g6); tag_leader(cam, dr, x, y, 'B軍集団', DE, 215, -110, 28)
        xa, ya, _h = route_pos(GA, ga); tag_leader(cam, dr, xa, ya, 'A軍集団', DE, 95, 62, 28)
        tx_, ty_ = M(46.8, 44.4); tag(cam, dr, tx_, ty_, 'コーカサスの油田', GOLD, 0, 28)
    if far and S('ord') - 0.1 <= t < S('adv'):
        sx, sy = M(44.45, 48.55); tag(cam, dr, sx, sy, 'ソ連軍', RU, -56, 28)
    if far and S('adv') <= t < S('ura') - 0.2:
        x, y, hd = route_pos(G6, g6); tag_leader(cam, dr, x, y, 'B軍集団 第6軍', DE, 25, -85, 28)
    if far and lerp(S('ura'), E('ura'), 0.55) <= t < lerp(S('sur'), E('sur'), 0.6):
        tag(cam, dr, RING_C[0], RING_C[1] + RING_R[1] * 0.2, '包囲された枢軸軍', DE, 70, 28)
    if far and S('ura') <= t < E('ura'): tag(cam, dr, *URA_N[1], 'ソ連軍の反攻', RU, -44, 26)
    if far and S('rel') <= t < S('sur'):
        tag(cam, dr, *RELIEF[1], '救援作戦（失敗）', DE, 52, 26)
        tag(cam, dr, *AIR[1], '空輸', DE, -46, 26)
    lk = 1.0 - sm((t - (S('res') - 0.2)) / 0.8)
    if lk > 0.01:
        lg = Image.new('RGBA', (W, H), (0, 0, 0, 0)); legend(ImageDraw.Draw(lg))
        if lk < 0.999: lg.putalpha(lg.getchannel('A').point(lambda v: int(v * lk)))
        img = Image.alpha_composite(img.convert('RGBA'), lg)
    img = overlays(sc, t, img, cam)
    return img

def tag(cam, dr, x, y, s, col, dy=-34, size=30):
    q = cam.p(x, y, 0.6)
    if q: chip(dr, (q[0], q[1] + dy), s, size, col)

def tag_leader(cam, dr, x, y, s, col, dx, dy, size=28):
    """部隊から引き出し線を伸ばして名札を付ける（A軍集団・B軍集団など、説明の代わりに地図へ書き込む）"""
    q = cam.p(x, y, 0.5)
    if not q: return
    c = (q[0] + dx, q[1] + dy)
    dr.line([(q[0], q[1]), c], fill=(18, 22, 30), width=7); dr.line([(q[0], q[1]), c], fill=(246, 238, 208), width=3)
    dr.ellipse((q[0] - 7, q[1] - 7, q[0] + 7, q[1] + 7), fill=(246, 238, 208), outline=(18, 22, 30), width=2)
    chip(dr, c, s, size, col)

def legend(dr):
    x0, y0 = 50, 1268
    dr.rounded_rectangle((x0, y0, x0 + 560, y0 + 122), 14, fill=(8, 16, 30), outline=(110, 150, 190), width=2)
    for k, (col, txt) in enumerate([(C_GER, '枢軸側（ドイツなど）の支配地域'), (C_SOV, 'ソ連側の支配地域')]):
        yy = y0 + 25 + 36 * k
        dr.rectangle((x0 + 18, yy - 13, x0 + 50, yy + 13), fill=col, outline=(235, 235, 235), width=2)
        dr.text((x0 + 66, yy), txt, font=F(27), fill=(255, 255, 255), anchor='lm')
    yy = y0 + 25 + 36 * 2
    dr.line([(x0 + 18, yy), (x0 + 50, yy)], fill=(18, 22, 30), width=9); dr.line([(x0 + 18, yy), (x0 + 50, yy)], fill=(246, 238, 208), width=5)
    dr.text((x0 + 66, yy), '前線（おおよその位置・略図）', font=F(27), fill=(255, 255, 255), anchor='lm')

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


# ---------- 写真カード（パブリックドメイン画像のみ。出典・ライセンスは photos.json / assets/CREDITS.md に記録） ----------
_pc = {}
def load_photo(path):
    if path not in _pc:
        _pc[path] = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), path)).convert('RGB')
    return _pc[path]

WARN_LEAD = 1.4     # 注意書きを出してから写真を出すまでの秒数（遺体・被害者が写る写真など、card に "warn" を付けたとき）

def card_times(sc, c):
    S, E = sc.S(c['line']), sc.E(c['line'])
    t0o = S + c['a'] * (E - S)
    t0 = t0o + (WARN_LEAD if c.get('warn') else 0.0)
    t1 = S + c['b'] * (E - S)
    if c.get('dur'): t1 = min(t1, t0 + c['dur'])
    return t0o, t0, t1

def photo_active(sc, t):
    """いま表示すべき写真カード [(card, 進行0..1, 不透明度0..1)]"""
    out = []
    for c in getattr(sc, 'cards', []):
        _, t0, t1 = card_times(sc, c)
        if t0 - 0.05 <= t <= t1 + 0.4:
            fin = sm((t - t0) / 0.35); fout = 1 - sm((t - t1) / 0.35)
            out.append((c, max(0.0, min(1.0, (t - t0) / max(1e-6, t1 - t0))), max(0.0, min(fin, fout))))
    return out

def warn_banner(sc, t, img):
    """写真の前に出す注意書き（card に "warn" があるときだけ）"""
    for c in getattr(sc, 'cards', []):
        if not c.get('warn'): continue
        t0o, t0, t1 = card_times(sc, c)
        if t0o - 0.05 <= t <= t1 + 0.4:
            k = max(0.0, min(sm((t - t0o) / 0.3), 1 - sm((t - t1) / 0.35)))
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
            d.rounded_rectangle((70, 440, W - 70, 540), 16, fill=(70, 22, 18, int(235 * k)), outline=(255, 190, 90, int(255 * k)), width=4)
            d.text((W // 2, 490), c['warn'], font=F(fit_font(c['warn'], 32, W - 180, 20)), fill=(255, 236, 200, int(255 * k)), anchor='mm')
            img = Image.alpha_composite(img, ov)
    return img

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
        cr_ = ImageDraw.Draw(Image.new('RGB', (4, 4))).textlength(c['credit'], font=F(22))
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
        d.text((W // 2, y0 + 12 + dh + 80), c['credit'], font=F(22), fill=(96, 90, 80, 255), anchor='mm')
        if op < 1: ov.putalpha(ov.getchannel('A').point(lambda v: int(v * op)))
        img = Image.alpha_composite(img, ov)
    return img


PIN_SIZE = {'S': (150, 196), 'M': (330, 236)}      # 人物は小(S)、出来事の写真は中(M)

PIN_SIZE = {'S': (150, 196), 'M': (330, 236)}      # 人物は小(S)、出来事の写真は中(M)

def pin_cards(sc, t, img, cam):
    """写真を小さなカードにして、地図上の場所（艦隊に付いて動く／固定の地点）に線でつないで表示する"""
    allc = photo_active(sc, t)
    full_op = max([o for c_, _, o in allc if c_.get('kind') != 'pin'] or [0.0])     # 全画面の写真が出ている間は小カードを隠す
    act = [a for a in allc if a[0].get('kind') == 'pin']
    for c, prog, op in act:
        op = op * (1.0 - full_op)
        if op <= 0.01: continue
        if 'follow' in c: fx, fy = unit_xy(sc, t, c['follow'])
        else: fx, fy = M(*c['at'])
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
        col = {'RU': RU, 'DE': DE, 'AX': AX}[c.get('color', 'RU')]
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
        f = F(34); bb = d.textbbox((W // 2, 385), ch, font=f, anchor='mm')
        d.rounded_rectangle((bb[0] - 18, bb[1] - 8, bb[2] + 18, bb[3] + 8), 14, fill=(12, 24, 44, 220), outline=(255, 214, 102, 255), width=2)
        d.text((W // 2, 385), ch, font=f, fill=(255, 226, 140), anchor='mm')
    img = Image.alpha_composite(img, ov)
    # 動画の最初の注意書き（歴史の解説であること）
    if getattr(sc, 'notice_open', ''):
        k = min(sm((t - 0.2) / 0.4), 1 - sm((t - (sc.S(sc.roles['bg']) - 0.4)) / 0.4))
        if k > 0.01:
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
            fs = fit_font(sc.notice_open, 30, W - 200)
            d.rounded_rectangle((60, 400, W - 60, 480), 16, fill=(40, 30, 10, int(225 * k)), outline=(255, 214, 102, int(255 * k)), width=3)
            d.text((W // 2, 440), sc.notice_open, font=F(max(26, fs - 4)), fill=(255, 240, 205, int(255 * k)), anchor='mm')
            img = Image.alpha_composite(img, ov)
    img = photo_cards(sc, t, img)        # 全画面の写真カード（字幕・結果パネルより下の層）
    img = pin_cards(sc, t, img, cam)     # 小さな写真カード（場所に線でつなぐ）
    img = warn_banner(sc, t, img)        # 写真の前の注意書き
    if sc.S('res') - 0.2 <= t:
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

def draw_sub(img, line, s):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    quote = line['voice'] == '中性'
    rows = wrap(s, 15)[:2]
    size = 62 if not quote else 58
    size = min([size] + [fit_font(r_, size, W - 150, 44) for r_ in rows])      # 1行が枠からはみ出さないよう文字を少し縮める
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
    d.rectangle((0, 0, W, H), fill=(4, 8, 18, int(232 * kb)))
    if k <= 0.01: return Image.alpha_composite(img, ov)
    items = sc.result_items            # (ラベル, 棒の高さの値, 表示する数字[, 色 DE/AX/RU])
    cam = Cam(0, 0.7, 8.6, 36); cam.cy = H * 0.52
    d2 = ImageDraw.Draw(ov)
    d2.text((W // 2, 520), sc.result_title, font=F(fit_font(sc.result_title, 40, W - 100, 28)), fill=(255, 255, 255, int(255 * k)), anchor='mm')
    n = len(items); vmax = max(it[1] for it in items)
    COL = {'DE': DE, 'AX': AX, 'RU': RU}
    for i, it in enumerate(items):
        nm, val, disp = it[0], it[1], it[2]
        grow = sm((t - sc.S('res') - 0.3 - 0.35 * i) / 0.9) * k
        x = (i - (n - 1) / 2) * 1.5
        hgt = val / vmax * 2.6 * grow
        faces = box_faces(x, 0, 0, 0.9, 0.9, max(0.02, hgt), 0)
        its = []
        for f in faces:
            pr = [cam.p(*q) for q in f]
            if any(q is None for q in pr): continue
            its.append((sum(q[2] for q in pr) / 4, [(q[0], q[1]) for q in pr], shade(f)))
        its.sort(key=lambda z: -z[0])
        col = COL.get(it[3] if len(it) > 3 else '', [DE, AX, RU][i % 3])
        for _, pts, sh in its:
            c = tuple(min(255, int(col[j] * (0.45 + 0.75 * sh))) for j in range(3)) + (int(255 * k),)
            d2.polygon(pts, fill=c, outline=(20, 8, 8, int(255 * k)))
        q = cam.p(x, 0, max(0.02, hgt))
        if q:
            rows_ = disp.split('\n')
            for r_i, r_ in enumerate(rows_):
                d2.text((q[0], q[1] - 58 - 46 * (len(rows_) - 1 - r_i)), r_, font=F(40), fill=(255, 226, 140, int(255 * k)), anchor='mm')
        q0 = cam.p(x, -0.9, 0)
        if q0:
            for r_i, r_ in enumerate(nm.split('\n')):
                d2.text((q0[0], q0[1] + 40 + 38 * r_i), r_, font=F(32), fill=(255, 255, 255, int(255 * k)), anchor='mm')
    note = getattr(sc, 'result_note', '')
    if note:
        d2.text((W // 2, 1300), note, font=F(fit_font(note, 32, W - 120, 22)), fill=(210, 222, 236, int(255 * k)), anchor='mm')
    return Image.alpha_composite(img, ov)

def next_card(sc, t, img):
    a = sm((t - (sc.S('next') - 0.1)) / 0.55)
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rectangle((0, 0, W, H), fill=(4, 8, 18, int(232 * a)))
    d.rounded_rectangle((90, 600, W - 90, 1000), 30, fill=(10, 22, 42, int(255 * a)), outline=(255, 214, 102, int(255 * a)), width=5)
    d.text((W // 2, 680), '次回予告（%s）' % sc.next_when, font=F(44), fill=(255, 226, 140, int(255 * a)), anchor='mm')
    d.text((W // 2, 780), sc.next_no, font=F(60), fill=(255, 255, 255, int(255 * a)), anchor='mm')
    d.text((W // 2, 890), sc.next_title, font=F(fit_font(sc.next_title, 74, W - 240)), fill=(255, 255, 255, int(255 * a)), anchor='mm')
    y = 1080
    for s_, fs in [(getattr(sc, 'credit', ''), 34), (getattr(sc, 'credit2', '') if sc.cards else '', 28)]:
        if s_: d.text((W // 2, y), s_, font=F(fs), fill=(200, 215, 230, int(255 * a)), anchor='mm'); y += 56
    nc = getattr(sc, 'notice_close', '')
    if nc:                                               # 動画の最後の注意書き
        rows = [r for r in nc.split('\n')]
        d.rounded_rectangle((50, y + 10, W - 50, y + 30 + 52 * len(rows)), 16, fill=(40, 30, 10, int(230 * a)), outline=(255, 214, 102, int(255 * a)), width=3)
        for k_, r in enumerate(rows):
            d.text((W // 2, y + 44 + 52 * k_), r, font=F(fit_font(r, 30, W - 130, 28)), fill=(255, 240, 205, int(255 * a)), anchor='mm')
    return Image.alpha_composite(img, ov)

# ---------- メイン ----------
def build_scenario(lines_path, timings_path):
    meta = json.load(open(lines_path, encoding='utf-8'))
    lines = meta['lines']; tm = json.load(open(timings_path, encoding='utf-8'))
    sc = Scenario(lines, tm)
    sc.roles = meta['roles']
    sc.series, sc.theme = meta['series'], meta['theme']
    sc.result_items = [tuple(x) for x in meta['result_items']]; sc.result_title = meta['result_title']; sc.result_note = meta.get('result_note', '')
    sc.next_title, sc.next_no, sc.next_when = meta['next_title'], meta['next_no'], meta.get('next_when', '来週土曜')
    sc.credit = meta.get('credit', ''); sc.credit2 = meta.get('credit2', '')
    sc.notice_open = meta.get('notice_open', ''); sc.notice_close = meta.get('notice_close', '')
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
