#!/usr/bin/env python3
"""疑似3D（透視投影）で描く解説動画レンダラ（大東亜戦争 第2回：第一次上海事変）。
work_germany_33/render.py（共通の仕組み：poly_clip／line_clip／legend／tag_leader／fit_font／結果パネル／次回予告）を流用し、
上海周辺の地図・部隊の動き・注意書きを作り直したもの。
usage: render.py lines.json timings.json out.mp4 voice.wav [--frames a:b] [--png t1,t2,...]
"""
import sys, json, math, subprocess, os, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FONT = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
_fc = {}
def F(sz):
    if sz not in _fc: _fc[sz] = ImageFont.truetype(FONT, sz)
    return _fc[sz]

# ---------- 色（日本側＝朱系／中国側＝青系。旗・国籍マークは使わない。地の色は series.md の例より少し彩度を下げた略図用） ----------
SEA_TOP, SEA_BOT = (12, 28, 52), (22, 70, 96)        # 地図の外側の背景
LAND_TOP, LAND_SIDE, LAND_LINE = (104, 112, 90), (60, 66, 52), (150, 160, 125)
WATER, WATER_LINE, RIVER = (30, 78, 112), (90, 150, 190), (86, 150, 205)
JP, CN = (226, 84, 66), (84, 140, 226)               # 部隊・艦艇アイコンの色（日本＝朱、中国＝青）
C_JP, C_CN = (150, 88, 76), (84, 110, 150)           # 地域の色（アイコンより彩度を下げる）
C_CON = (132, 134, 142)                              # 共同租界（どちらの色でも塗らない：灰色）
CV = (136, 196, 232)                                 # 結果パネル：中国の民間人
GOLD = (255, 214, 102)
def mix(a, b, t): return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

# ---------- 地図データ（経度,緯度）→ 地図座標（東西は緯度31°付近の縮尺で縮め、10倍する） ----------
K = 10.0
def M(lon, lat): return ((lon - 121.45) * 0.855 * K, (lat - 31.2) * K)
def MP(pts): return [M(*p) for p in pts]

LON0, LON1, LAT0, LAT1 = 120.9, 122.3, 30.8, 31.95
LAND_BASE = MP([(LON0, LAT0), (LON1, LAT0), (LON1, LAT1), (LON0, LAT1)])
SEA_LL = [(122.3,30.8),(121.95,30.85),(121.88,31.00),(121.78,31.15),(121.65,31.30),(121.56,31.37),(121.49,31.415),(121.40,31.47),(121.30,31.52),(121.22,31.565),(121.12,31.66),(121.00,31.78),(120.9,31.88),(120.9,31.95),(122.3,31.95)]
ISLE_LL = [(121.30,31.70),(121.55,31.78),(121.95,31.80),(121.95,31.66),(121.65,31.58),(121.40,31.62)]      # 崇明島（略図）
HUANGPU_LL = [(121.12,30.96),(121.30,31.02),(121.45,31.11),(121.50,31.20),(121.49,31.235),(121.50,31.25),(121.54,31.257),(121.56,31.29),(121.54,31.34),(121.51,31.38),(121.505,31.405)]
SUZHOU_LL = [(121.495,31.248),(121.44,31.243),(121.40,31.242),(121.30,31.25),(121.15,31.22),(120.95,31.17)]
# 共同租界（虹口・楊樹浦を含む。略図）
CON_LL = [(121.42,31.215),(121.486,31.226),(121.496,31.253),(121.534,31.262),(121.548,31.285),(121.515,31.290),(121.48,31.284),(121.475,31.262),(121.42,31.248)]
SEAS = {'sea': MP(SEA_LL)}
ISLES = [MP(ISLE_LL)]
RIVERS = {'huangpu': MP(HUANGPU_LL), 'suzhou': MP(SUZHOU_LL)}
CON = MP(CON_LL)

# 地名（名前, 経度, 緯度, 画面上のずれ(px)）
CITIES = [('zhabei', '閘北', 121.455, 31.285, (14, -40)), ('hongkou', '虹口', 121.505, 31.272, (-34, 52)),
          ('jiangwan', '江湾', 121.510, 31.325, (6, -30)), ('wusong', '呉淞', 121.490, 31.400, (-66, -12)),
          ('nanxiang', '南翔', 121.31, 31.29, (56, -4)), ('jiading', '嘉定', 121.25, 31.38, (0, -30)),
          ('qilikou', '七了口', 121.215, 31.565, (12, 46))]
RIVER_LABELS = [('黄浦江', 121.50, 31.19), ('蘇州河', 121.33, 31.25)]
SEA_LABELS = [('長江河口', 121.82, 31.34), ('崇明島', 121.70, 31.69)]

# ---------- 前線（略図：おおよその位置。経度,緯度。北→南の7点） ----------
# F0＝1月28日〜3月1日（閘北・江湾の西側の中国軍の線）、F2＝3月3日ごろ（日本軍が南翔・真茹・嘉定の方向へ追撃した後の線）
# 北端は海の中（海は色分けの上から描くので見えない）、南端は租界の北西の角（蘇州河の北側）
FRONT = {
 0: [(121.36,31.52),(121.42,31.44),(121.44,31.385),(121.455,31.34),(121.468,31.305),(121.472,31.275),(121.428,31.252)],
 1: [(121.05,31.75),(121.13,31.62),(121.18,31.50),(121.215,31.40),(121.255,31.32),(121.27,31.29),(121.335,31.252)],
}
QILIKOU = (121.215, 31.565)                  # 七了口（上陸地点）。長江南岸の海岸線上の点（略図）
PATCH_N = 60                                 # 上陸地点の範囲の多角形の頂点数
PATCH_R = 0.62                               # 上陸地点まわりの朱の範囲（地図座標の半径）
CLOSE_LAT = 31.252                           # 青の範囲の南の縁（蘇州河の北側）

def chaikin(pts, n=2):
    for _ in range(n):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        out.append(pts[-1]); pts = out
    return pts

def front_ll(u):
    """前線（経度緯度の折れ線）。u=0：F0、u=1：F2"""
    return [(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u) for a, b in zip(FRONT[0], FRONT[1])]

def pip(pt, poly):
    x, y = pt; ins = False; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1: ins = not ins
    return ins

def in_water(lon, lat):
    return pip((lon, lat), SEA_LL) and not pip((lon, lat), ISLE_LL)

def front_lon(u, lat):
    """前線の経度（緯度 lat での値。滑らかにした折れ線から求める）"""
    pts = chaikin(front_ll(u), 2)
    best = None
    for a, b in zip(pts, pts[1:]):
        if (a[1] - lat) * (b[1] - lat) <= 0 and a[1] != b[1]:
            f = (lat - a[1]) / (b[1] - a[1]); best = a[0] + (b[0] - a[0]) * f
    return best

def region_polys(u, patch_r, on):
    """(青の範囲, 朱の範囲(前線の後退で生じた帯), 朱の上陸地点の範囲)  いずれも地図座標。"""
    fu = chaikin(front_ll(u), 2); f0 = chaikin(front_ll(0.0), 2)
    blue = MP(fu + [(LON0, CLOSE_LAT), (LON0, LAT1)])
    band = MP(fu + f0[::-1]) if u > 0.002 else None
    patch = None
    if patch_r > 0.01:
        cx, cy = M(*QILIKOU)
        patch = []
        w_clip = sm((u - 0.7) / 0.3)                          # 前線が上陸地点を通り過ぎるころから、上陸地点の範囲を前線の東側へ切り取る（u=1で完全に東側）
        for a in range(PATCH_N):
            px, py = cx + patch_r * math.cos(a / PATCH_N * 2 * math.pi), cy + patch_r * math.sin(a / PATCH_N * 2 * math.pi)
            if w_clip > 0:
                fl = front_lon(u, 31.2 + py / K)
                if fl is not None:
                    fx = M(fl, 31.2)[0]
                    px += w_clip * (max(px, fx) - px)         # 前線より西（青の側）に出る頂点は前線の上へ寄せる
            patch.append((px, py))
    return blue, band, patch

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

def land_runs(pts_ll, step=0.004):
    """経緯度の折れ線を細かく刻み、海に入っていない区間だけに分けて返す（前線が海の上に出ないように）"""
    dense = []
    for a, b in zip(pts_ll, pts_ll[1:]):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
        for k in range(n): dense.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    dense.append(pts_ll[-1])
    runs, cur = [], []
    for p in dense:
        if in_water(*p) or not (LON0 <= p[0] <= LON1 and LAT0 <= p[1] <= LAT1):
            if len(cur) > 1: runs.append(cur)
            cur = []
        else: cur.append(p)
    if len(cur) > 1: runs.append(cur)
    return runs

def front_runs(u):
    """前線として描く区間：F0から西へ動いた部分と、閘北付近（緯度31.305以南）の短い区間。江湾・呉淞の側の未確認の縁には線を引かない"""
    out = []
    for run in land_runs(chaikin(front_ll(u), 2)):
        cur = []
        for p in run:
            f0 = front_lon(0.0, p[1])
            keep = p[1] <= 31.305 or (f0 is not None and p[0] < f0 - 0.006) or (f0 is None and u > 0.02)      # F0の範囲（北緯31.52）より北は、海岸まで線を通す
            if keep: cur.append(p)
            else:
                if len(cur) > 1: out.append(cur)
                cur = []
        if len(cur) > 1: out.append(cur)
    return out

def draw_front_line(dr, cam, runs_m, h, wl, alpha_mix=None):
    for run in runs_m:
        for r in line_clip(cam, run, h + 0.03):
            if len(r) > 1:
                dr.line(r, fill=(18, 22, 30), width=wl + 4, joint='curve'); dr.line(r, fill=(246, 238, 208), width=wl, joint='curve')

def draw_land(dr, cam, h=0.22, terr=None):
    top = poly_pts(cam, LAND_BASE, h); base = poly_pts(cam, LAND_BASE, 0.0)
    if top and base:
        n = len(LAND_BASE)
        for i in range(n):
            j = (i + 1) % n
            dr.polygon([base[i], base[j], top[j], top[i]], fill=LAND_SIDE)
    tp = poly_clip(cam, LAND_BASE, h)
    if tp: dr.polygon(tp, fill=LAND_TOP)
    wl = max(3, min(8, int(120 / max(1.5, cam.d))))
    if terr:
        on, u, patch_r, patch_line, front_on = terr['on'], terr['u'], terr['patch_r'], terr['patch_line'], terr['front_on']
        blue, band, patch = region_polys(u, patch_r, on)
        if on > 0.01:
            q_ = poly_clip(cam, blue, h + 0.004)
            if q_: dr.polygon(q_, fill=mix(LAND_TOP, C_CN, on))
            if band:
                q_ = poly_clip(cam, band, h + 0.005)
                if q_: dr.polygon(q_, fill=mix(LAND_TOP, C_JP, on))
            if patch:
                q_ = poly_clip(cam, patch, h + 0.006)
                if q_: dr.polygon(q_, fill=mix(LAND_TOP, C_JP, on))
    # 共同租界（灰色。どちらの色でも塗らない）
    if terr is None or terr.get('con', 0) > 0:
        k = 1.0 if terr is None else terr['con']
        q_ = poly_clip(cam, CON, h + 0.008)
        if q_: dr.polygon(q_, fill=mix(LAND_TOP, C_CON, k), outline=mix(LAND_TOP, (205, 205, 212), k))
        cl = poly_clip(cam, CON + [CON[0]], h + 0.009)
        if cl and k > 0.3: dr.line(cl + [cl[0]], fill=mix(LAND_TOP, (205, 205, 212), k), width=3)
    gc = mix(LAND_TOP, (170, 190, 150), 0.14)               # 経緯線（0.1度ごと）
    for i in range(0, 15):
        lon = 120.9 + 0.1 * i
        a, b = cam.p(*M(lon, LAT0), h + 0.002), cam.p(*M(lon, LAT1), h + 0.002)
        if a and b: dr.line([a[:2], b[:2]], fill=gc, width=1)
    for i in range(0, 12):
        lat = 30.8 + 0.1 * i
        a, b = cam.p(*M(LON0, lat), h + 0.002), cam.p(*M(LON1, lat), h + 0.002)
        if a and b: dr.line([a[:2], b[:2]], fill=gc, width=1)
    for pts in SEAS.values():                               # 海（色分けの上から描く）
        p = poly_clip(cam, pts, h + 0.01)
        if p: dr.polygon(p, fill=WATER, outline=WATER_LINE)
    for pts in ISLES:
        p = poly_clip(cam, pts, h + 0.012)
        if p: dr.polygon(p, fill=LAND_TOP, outline=WATER_LINE)
    for pts in RIVERS.values():                             # 川
        q = [cam.p(x, y, h + 0.02) for x, y in pts]; q = [a[:2] for a in q if a]
        if len(q) > 1: dr.line(q, fill=RIVER, width=max(3, min(10, int(160 / max(1.5, cam.d)))), joint='curve')
    if terr and terr['on'] > 0.3:
        if terr['front_on'] > 0.05:                         # 前線（おおよその位置）
            runs = [[M(*p) for p in r] for r in front_runs(terr['u'])]
            draw_front_line(dr, cam, runs, h, wl)
        if terr['patch_line'] > 0.05 and terr['patch_r'] > 0.05:   # 上陸地点まわりの朱の範囲の縁
            cx, cy = M(*QILIKOU); r = terr['patch_r']
            ring = [(cx + r * math.cos(a / 40 * 2 * math.pi), cy + r * math.sin(a / 40 * 2 * math.pi)) for a in range(41)]
            ring_ll = [(QILIKOU[0] + (p[0] - cx) / (0.855 * K), QILIKOU[1] + (p[1] - cy) / K) for p in ring]
            runs = []; cur = []
            for p in ring_ll:
                if in_water(*p):
                    if len(cur) > 1: runs.append(cur)
                    cur = []
                else: cur.append(M(*p))
            if len(cur) > 1: runs.append(cur)
            draw_front_line(dr, cam, runs, h, max(3, wl - 1))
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

# ---------- 部隊・艦艇アイコン（自作の簡単な造形。旗・国籍マークは描かない） ----------
def draw_blocks(dr, cam, boxes, color):
    """boxes: [(cx,cy,cz,l,w,h,hd)] を奥から手前の順に描く"""
    items = []
    for b in boxes:
        for f in box_faces(*b):
            pr = [cam.p(*q) for q in f]
            if any(q is None for q in pr): continue
            items.append((sum(q[2] for q in pr) / 4, [(q[0], q[1]) for q in pr], shade(f)))
    items.sort(key=lambda t: -t[0])
    for _, pts, shd in items:
        c = tuple(min(255, int(color[i] * (0.45 + 0.75 * shd))) for i in range(3))
        dr.polygon(pts, fill=c, outline=mix(c, (0, 0, 0), 0.5))

def draw_troops(dr, cam, x, y, color, n=3, sc=1.0, hd=0.0):
    """部隊アイコン：低い直方体を n 個並べた簡単な造形"""
    s = max(cam.d, 3.0) * 0.032 * sc
    offs = [(0, 0), (-0.8, 0.5), (-0.8, -0.5), (-1.6, 0.0)][:n]
    ch, sn = math.cos(hd), math.sin(hd)
    boxes = [(x + (ox * ch - oy * sn) * s, y + (ox * sn + oy * ch) * s, 0.22, 0.9 * s, 0.6 * s, 0.42 * s, hd) for ox, oy in offs]
    boxes.sort(key=lambda b: -b[1])
    draw_blocks(dr, cam, boxes, color)

def draw_ship(dr, cam, x, y, hd, color, sc=1.0):
    s = max(cam.d, 3.0) * 0.026 * sc
    ch, sn = math.cos(hd), math.sin(hd)
    def at(dx, dy=0): return (x + dx * s * ch - dy * s * sn, y + dx * s * sn + dy * s * ch)
    boxes = [(x, y, 0.22, 2.4 * s, 0.62 * s, 0.22 * s, hd)]
    px, py = at(-0.2); boxes.append((px, py, 0.22 + 0.22 * s, 0.9 * s, 0.44 * s, 0.30 * s, hd))
    px, py = at(0.55); boxes.append((px, py, 0.22 + 0.22 * s, 0.45 * s, 0.30 * s, 0.22 * s, hd))
    px, py = at(-0.55); boxes.append((px, py, 0.22 + 0.52 * s, 0.22 * s, 0.22 * s, 0.30 * s, hd))
    draw_blocks(dr, cam, boxes, color)

def dashed_arrow(dr, cam, pts, color, width=6, arrow=True, z=0.26):
    sp = [cam.p(x, y, z) for x, y in pts]; sp = [q for q in sp if q]
    for a, b in zip(sp, sp[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1]); k = max(1, int(d // 20))
        for m in range(k):
            t0, t1 = m / k, (m + 0.55) / k
            seg = [(lerp(a[0], b[0], t0), lerp(a[1], b[1], t0)), (lerp(a[0], b[0], t1), lerp(a[1], b[1], t1))]
            dr.line(seg, fill=(18, 22, 30), width=width + 4); dr.line(seg, fill=color, width=width)
    if arrow and len(sp) >= 2:
        a, b = sp[-2], sp[-1]; ang = math.atan2(b[1] - a[1], b[0] - a[0]); r = 24
        dr.polygon([(b[0] + r * math.cos(ang), b[1] + r * math.sin(ang)), (b[0] + r * 0.6 * math.cos(ang + 2.5), b[1] + r * 0.6 * math.sin(ang + 2.5)), (b[0] + r * 0.6 * math.cos(ang - 2.5), b[1] + r * 0.6 * math.sin(ang - 2.5))], fill=color, outline=(18, 22, 30))

def clash_mark(dr, cam, x, y, k=1.0):
    """小さな衝突マーク（×印。閃光・煙は出さない）"""
    q = cam.p(x, y, 0.3)
    if not q: return
    r = 17
    for col, w in (((18, 22, 30), 11), ((255, 236, 170), 6)):
        dr.line([(q[0] - r, q[1] - r), (q[0] + r, q[1] + r)], fill=col, width=w)
        dr.line([(q[0] - r, q[1] + r), (q[0] + r, q[1] - r)], fill=col, width=w)

# ---------- 部隊の動き ----------
SHIP_ROUTE = [(121.95,31.46),(121.70,31.43),(121.55,31.415),(121.505,31.405),(121.51,31.38),(121.54,31.34),(121.56,31.29),(121.552,31.272)]
SHIP_END = [7.0, 5.7, 4.2]            # 艦艇ごとの到着位置（経路の何番目の点か）
QPATH = [(121.215,31.558),(121.315,31.345)]       # 上陸した日本軍（第11師団）の動き：七了口 → 嘉定と南翔の間（嘉定・南翔の点には重ねない）
def jp11_ll(u):
    """上陸した日本軍のアイコンの位置（経緯度）。前線が通り過ぎるまで上陸地点にいて、その後は常に前線の東側（朱の範囲）に留まる"""
    s_ = sm((u - 0.4) / 0.6)
    lon = QPATH[0][0] + (QPATH[1][0] - QPATH[0][0]) * s_; lat = QPATH[0][1] + (QPATH[1][1] - QPATH[0][1]) * s_
    fl = front_lon(u, lat)
    if fl is not None and u > 0.5: lon += sm((u - 0.5) / 0.1) * (max(lon, fl + 0.045) - lon)      # 前線が通り過ぎてから、前線の東側（+0.045度）に留める
    dy = (lat - 31.38) * 111; dx = (lon - 121.25) * 95
    if math.hypot(dx, dy) < 7.0 and abs(dy) < 7.0:          # 嘉定の点・文字（121.25,31.38）の上に乗らない
        lon = 121.25 + math.sqrt(7.0 ** 2 - dy ** 2) / 95
    return lon, lat

CN19_LAT, CN5_LAT = 31.335, 31.455       # 第19路軍・第5軍のおおよその位置（緯度）

SHPA_LL = (121.527, 31.268)             # 上海派遣軍の部隊アイコン（虹口の西岸側。川の上に置かない）
MARINE_LL = (121.497, 31.262)           # 日本の陸戦隊（虹口）
def cn_xy(u, lat):
    """中国軍の部隊アイコンの位置（前線に付いて西へ退く）。名札のピンも同じ座標を使う"""
    return M(front_lon(u, lat) - 0.048, lat)

def ll_route_pos(route, idx):
    x, y, hd = route_pos(MP(route), idx); return x, y, hd

def ship_idx(sc, t, k):
    a, b = sc.ev['ships']
    p = sm((t - a) / max(1e-6, b - a))
    return min(SHIP_END[k], p * (len(SHIP_ROUTE) - 1) * 1.05 - 0.7 * k)

def retreat_u(sc, t):
    a, b = sc.ev['ret']
    return sm((t - a) / max(1e-6, b - a))

def anchors_cam(sc):
    S, E, ev = sc.S, sc.E, sc.ev
    keys = [
        (0.0, (*M(121.55, 31.36), 10.5, 56)),
        (S('bg') - 0.2, (*M(121.52, 31.32), 8.5, 55)), (S('bg') + 3.0, (*M(121.48, 31.272), 2.7, 50)),
        (ev['s2'][1], (*M(121.48, 31.272), 2.7, 50)), (ev['s2'][2], (*M(121.53, 31.335), 4.6, 54)), (ev['s2'][2] + 3.4, (*M(121.53, 31.335), 4.4, 54)),
        (ev['s2'][3] + 0.4, (*M(121.46, 31.29), 2.9, 51)), (E('bg'), (*M(121.46, 31.29), 2.9, 51)),
        (S('start') + 0.4, (*M(121.465, 31.285), 2.9, 50)), (E('start'), (*M(121.465, 31.285), 2.8, 50)),
        (S('prog') + 0.3, (*M(121.485, 31.28), 2.6, 52)), (S('prog') + 2.4, (*M(121.38, 31.42), 8.0, 54)),
        (ev['s4'][1], (*M(121.38, 31.42), 7.8, 54)), (E('prog'), (*M(121.38, 31.40), 7.8, 54)),
        (S('ceasefire'), (*M(121.38, 31.40), 7.8, 54)), (E('ceasefire'), (*M(121.40, 31.38), 8.4, 55)),
        (S('res'), (*M(121.6, 31.4), 15, 57)), (sc.total, (*M(121.6, 31.4), 15, 57)),
    ]
    ks = [keys[0]]
    for tt, v in keys[1:]: ks.append((max(tt, ks[-1][0] + 0.01), v))
    return ks

def camera(sc, t):
    ks = anchors_cam(sc)
    for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
        if t <= t1:
            u = sm((t - t0) / max(1e-6, t1 - t0)) if t1 - t0 > 0 else 1
            return Cam(*[lerp(v0[k], v1[k], u) for k in range(4)])
    return Cam(*ks[-1][1])

def unit_xy(sc, t, key):
    raise KeyError(key)

def city_blocks():
    """共同租界の中の建物（装飾。低い灰色の直方体）"""
    out = []
    x0, y0 = M(121.43, 31.222)
    for i in range(9):
        for j in range(6):
            x = x0 + i * 0.105; y = y0 + j * 0.105 + (i * 0.02)
            lon = 121.45 + x / (0.855 * K); lat = 31.2 + y / K
            if not pip((lon, lat), CON_LL): continue
            out.append((y, x, 0.04 + 0.05 * ((i * 7 + j * 3) % 4) / 3))
    out.sort(key=lambda a: -a[0])
    return out

def tag_box(cam, dr, x, y, s, col, dx, dy, size=26, z=0.5):
    """引き出し線つきの名札（x,y は地図座標。dx,dy は画面上のずれ）"""
    tag_leader(cam, dr, x, y, s, col, dx, dy, size)

def render(sc, t):
    cam = camera(sc, t)
    S, E, ev = sc.S, sc.E, sc.ev
    img = Image.new('RGB', (W, H)); img.paste(Image.fromarray(BG), (0, 0))
    dr = ImageDraw.Draw(img)
    u = retreat_u(sc, t)
    on = sm((t - (S('start') - 0.1)) / 0.7)                       # 色分けと前線は1月28日夜の場面から出す
    pa, pb = ev['patch']
    pr = PATCH_R * sm((t - pa) / max(1e-6, pb - pa))
    terr = {'on': on, 'u': u, 'patch_r': pr, 'patch_line': 1.0 - sm((u - 0.05) / 0.25), 'front_on': on,
            'con': sm((t - (S('bg') + 0.3)) / 0.8)}
    draw_land(dr, cam, terr=terr)
    h = 0.22
    # ---- 共同租界の建物（装飾） ----
    if cam.d < 8 and terr['con'] > 0.3:
        for y, x, hh in city_blocks():
            draw_block(dr, cam, x, y, 0.07, 0.07, max(0.004, hh * 0.6 * sm((terr['con'] - 0.3) / 0.7)), (150, 152, 160))
    # ---- 地名（カメラに近いものだけ） ----
    rad = cam.d * 0.9
    lab_on = t >= S('bg') - 0.3
    for key, nm, lon, lat, (ox, oy) in CITIES:
        if not lab_on: break
        if key in ('nanxiang', 'jiading', 'qilikou') and t < S('prog') - 0.1: continue
        if key == 'hongkou' and cam.d < 5: continue
        if key in ('jiangwan', 'wusong') and cam.d > 6 and t >= S('prog') - 0.1: continue      # 3月以降の俯瞰では、述べない地名を出さない（名札と重なるため）
        if key == 'qilikou' and t >= ev['s4'][1] + 0.2: pass
        x, y = M(lon, lat)
        if abs(x - cam.tx) > rad * 1.25 or abs(y - cam.ty) > rad * 1.25: continue
        q = cam.p(x, y, 0.25)
        if q:
            dr.ellipse((q[0] - 7, q[1] - 7, q[0] + 7, q[1] + 7), fill=(250, 240, 200), outline=(20, 20, 20), width=2)
            if key == 'qilikou' and 0.3 < u < 0.93: continue          # 前線が七了口の文字の上を通る間は、文字を出さない（点は残す）
            text(dr, (q[0] + ox * (1 if cam.d > 6 else 1.0), q[1] + oy), nm, 26 if cam.d < 6 else 24, (240, 245, 225), sw=3)
    if lab_on and cam.d > 3:
        for nm, lon, lat in RIVER_LABELS + SEA_LABELS:
            x, y = M(lon, lat); q = cam.p(x, y, 0.25)
            if q and abs(x - cam.tx) < rad * 1.3 and abs(y - cam.ty) < rad * 1.3 and not (nm == '蘇州河' and cam.d > 7) and not (nm == '黄浦江' and t >= S('prog')):
                qx = min(max(q[0], 80), W - 80); qy = max(q[1], 450) if nm == '崇明島' else q[1]      # 長江河口は右端で切れない・崇明島は日付チップに接しない
                text(dr, (qx, qy), nm, 24, (150, 200, 235), sw=3)
    # 共同租界の名札
    if terr['con'] > 0.5 and t < E('start') + 0.2:
        con_tag(cam, dr)
    # ---- 艦艇（日本・朱）：1月22日の派遣 → 虹口の岸へ ----
    draws = []
    if t >= ev['ships'][0] - 0.1:
        for k in range(3):
            idx = ship_idx(sc, t, k)
            if idx <= 0.01 and t < ev['ships'][0]: continue
            x, y, hd = ll_route_pos(SHIP_ROUTE, max(0.0, idx)); draws.append((y, 'ship', x, y, hd, JP))
    # ---- 中国軍（第19路軍：閘北〜江湾の西、青。前線に付いて西へ退く） ----
    show_cn = t >= ev['s2'][3]
    if show_cn:
        for lat, n in ((CN19_LAT, 3),) + (((CN5_LAT, 3),) if t >= S('prog') + 0.6 else ()):
            x, y = cn_xy(u, lat); draws.append((y, 'trp', x, y, CN, n))
    # ---- 日本軍の陸戦隊（1月28日夜：虹口） ----
    if S('start') - 0.2 <= t < S('prog') - 0.1:
        x, y = M(*MARINE_LL); draws.append((y, 'trp', x, y, JP, 3))
    # ---- 上陸した日本軍（七了口）とその追撃 ----
    if t >= ev['patch'][0]:
        x, y = M(*jp11_ll(u)); draws.append((y, 'trp', x, y, JP, 3))
    # ---- 上海派遣軍（2月：虹口の東の縁） ----
    if t >= S('prog') - 0.1:
        x, y = M(*SHPA_LL); draws.append((y, 'trp', x, y, JP, 3))
    for d_ in sorted(draws, key=lambda a: -a[0]):
        if d_[1] == 'ship': draw_ship(dr, cam, d_[2], d_[3], d_[4], d_[5], 1.0)
        else: draw_troops(dr, cam, d_[2], d_[3], d_[4], d_[5], 1.0)
    # ---- 矢印 ----
    if S('start') - 0.1 <= t < S('prog') - 0.1:                 # 1月28日夜：陸戦隊の小さな矢印（警備区域の境まで）→ 接触点は租界の外縁
        a = sm((t - (S('start') + 0.2)) / 1.2)
        p0, p1 = M(121.500, 31.272), M(121.474, 31.268)
        if a > 0.02:
            tip = (lerp(p0[0], p1[0], a), lerp(p0[1], p1[1], a))
            dashed_arrow(dr, cam, [p0, tip], JP, 5, arrow=a < 0.999)
        if a > 0.95: clash_mark(dr, cam, *M(121.4745, 31.2665))
    if ev['patch'][0] - 0.1 <= t < ev['patch'][1] + 1.5:          # 3月1日：七了口への上陸（海から）
        a = sm((t - (ev['patch'][0] - 0.1)) / max(1e-6, ev['patch'][1] - ev['patch'][0]))
        p0, p1 = M(121.26, 31.65), M(*QILIKOU)
        tip = (lerp(p0[0], p1[0], a), lerp(p0[1], p1[1], a))
        if a > 0.02: dashed_arrow(dr, cam, [p0, tip], JP, 7, arrow=a < 0.999)
    # ---- 名札 ----
    if t >= ev['s2'][3] and t < S('start') - 0.1 and cam.d < 5:
        x, y = cn_xy(u, CN19_LAT); tag_box(cam, dr, x, y, '第19路軍（蔡廷鍇）', CN, -120, 90, 26)
    if S('start') <= t < S('prog') - 0.2 and cam.d < 5:
        x, y = cn_xy(u, CN19_LAT); tag_box(cam, dr, x, y, '第19路軍', CN, -130, 90, 26)
        x, y = M(*MARINE_LL); tag_box(cam, dr, x, y, '日本軍（陸戦隊）', JP, -60, 250, 26)
    if S('start') - 0.2 <= t < S('prog') - 0.2 and cam.d < 5:
        hongkou_tag(cam, dr)
    elif S('bg') + 3.0 <= t < ev['s2'][3] + 0.5 and cam.d < 5:
        hongkou_tag(cam, dr)
    a4, b4 = ev['s4'][0], ev['s4'][1]
    if a4 <= t < b4 - 0.2 and cam.d > 6:
        rows_ = []
        if t >= a4 + 0.1: rows_.append(('第9師団（植田謙吉）', 1))
        if t >= a4 + 0.7: rows_.append(('混成第24旅団', 1))
        if t >= a4 + 1.0: rows_.append(('第11師団', 1))
        if t >= a4 + 1.3: rows_.append(('など', 1))
        if t >= a4 + 1.3: rows_.insert(0, ('上海派遣軍（白川義則）', 0))
        if rows_: tag_stack(cam, dr, *M(*SHPA_LL), rows_, JP, 140, 120, 25, header_slot=(t >= a4 + 0.1))
        if t >= a4 + 0.1:
            idx = ship_idx(sc, t, 2); x, y, hd = ll_route_pos(SHIP_ROUTE, idx)
            tag_box(cam, dr, x, y, '第3艦隊（野村吉三郎）', JP, 150, -120, 25)
        xx, yy = M(*jp11_ll(u))
        if ev['patch'][0] <= t and u < 0.5: tag_box(cam, dr, xx, yy, '第11師団', JP, 120, -45, 25)
        if t >= a4 + 1.0:
            x, y = cn_xy(u, CN5_LAT); tag_box(cam, dr, x, y, '第5軍（張治中）', CN, -190, -50, 25)
            x, y = cn_xy(u, CN19_LAT); tag_box(cam, dr, x, y, '第19路軍', CN, -200, -10, 25)
    # ---- 凡例（結果パネルが出るときにいっしょにフェードアウト） ----
    lk = on * (1.0 - sm((t - (S('res') - 0.5)) / 0.7))
    if lk > 0.01:
        lg = Image.new('RGBA', (W, H), (0, 0, 0, 0)); legend(ImageDraw.Draw(lg))
        if lk < 0.999: lg.putalpha(lg.getchannel('A').point(lambda v: int(v * lk)))
        img = Image.alpha_composite(img.convert('RGBA'), lg)
    # ---- 停戦協定の場面：地図の明るさを少し落とす ----
    dim = sm((t - S('ceasefire')) / 0.6)
    if dim > 0.01:
        ov_ = Image.new('RGBA', (W, H), (4, 8, 18, int(95 * dim)))
        img = Image.alpha_composite(img.convert('RGBA'), ov_)
    img = overlays(sc, t, img, cam)
    return img

def tag(cam, dr, x, y, s, col, dx=0, size=30, dy=-34):
    q = cam.p(x, y, 0.6)
    if q:
        wd = dr.textlength(s, font=F(size)) / 2 + 20
        chip(dr, (max(wd + 10, min(W - wd - 10, q[0] + dx)), q[1] + dy), s, size, col)

def con_tag(cam, dr):
    """共同租界の名札（2行）。租界の南西側に置き、右端が虹口の名札の下に入らない"""
    q = cam.p(*M(121.455, 31.205), 0.6)
    if not q: return
    rows = ['共同租界', '（列国の警備区域）']; f = F(24)
    wd = max(dr.textlength(r_, font=f) for r_ in rows) + 28; hh = 2 * 30 + 14
    cx = max(wd / 2 + 10, min(W - wd / 2 - 10, q[0] - 135)); cy = q[1] + 30
    dr.rounded_rectangle((cx - wd / 2, cy - hh / 2, cx + wd / 2, cy + hh / 2), 12, fill=(10, 20, 36), outline=(205, 205, 212), width=3)
    for k, r_ in enumerate(rows): dr.text((cx, cy - 15 + 30 * k), r_, font=f, fill=(255, 255, 255), anchor='mm')

def tag_leader(cam, dr, x, y, s, col, dx, dy, size=28):
    """部隊から引き出し線を伸ばして名札を付ける（説明の代わりに地図へ書き込む）"""
    q = cam.p(x, y, 0.23)                      # ピンは地面の高さ（浮いて見えないように）
    if not q: return
    wd = dr.textlength(s, font=F(size)) / 2 + 20
    c = (max(wd + 10, min(W - wd - 10, q[0] + dx)), q[1] + dy)
    dr.line([(q[0], q[1]), c], fill=(18, 22, 30), width=7); dr.line([(q[0], q[1]), c], fill=(246, 238, 208), width=3)
    dr.rectangle((q[0] - 8, q[1] - 8, q[0] + 8, q[1] + 8), fill=col, outline=(255, 255, 255), width=3)   # 部隊のピンは色つきの四角（地名の丸い点と区別）
    chip(dr, c, s, size, col)

def hongkou_tag(cam, dr):
    """虹口（日本軍の警備区域・列国の分担）：川（黄浦江）の西側の租界の下に置き、引き出し線で虹口の点を指す"""
    q = cam.p(*M(121.505, 31.272), 0.23)
    if not q: return
    rows = ['虹口：日本軍の警備区域', '（列国の分担）']; f = F(22)
    wd = max(dr.textlength(r_, font=f) for r_ in rows) + 28; hh = 2 * 28 + 14
    cx = q[0] + 120; cy = q[1] + 122
    dr.line([(q[0], q[1]), (cx, cy - hh / 2)], fill=(18, 22, 30), width=7); dr.line([(q[0], q[1]), (cx, cy - hh / 2)], fill=(205, 205, 212), width=3)
    dr.rectangle((q[0] - 8, q[1] - 8, q[0] + 8, q[1] + 8), fill=(205, 205, 212), outline=(255, 255, 255), width=3)
    dr.rounded_rectangle((cx - wd / 2, cy - hh / 2, cx + wd / 2, cy + hh / 2), 12, fill=(10, 20, 36), outline=(205, 205, 212), width=3)
    for k, r_ in enumerate(rows): dr.text((cx, cy - 14 + 28 * k), r_, font=f, fill=(255, 255, 255), anchor='mm')

def tag_stack(cam, dr, x, y, rows, col, dx, dy, size=25, header_slot=True):
    """上位の部隊の下に配下の部隊がぶら下がる名札（rows=[(文字, 階層0/1)]）"""
    q = cam.p(x, y, 0.23)
    if not q: return
    f = F(size); lh = size + 14
    n = max(len(rows), 5 if header_slot else len(rows))
    wd = max(dr.textlength(('└ ' if lv else '') + tx, font=f) for tx, lv in rows) + 36
    hh = lh * n + 18
    cx = max(wd / 2 + 10, min(W - wd / 2 - 10, q[0] + dx)); cy = q[1] + dy
    box = (cx - wd / 2, cy - hh / 2, cx + wd / 2, cy + hh / 2)
    ex = min(max(q[0], box[0]), box[2])
    dr.line([(q[0], q[1]), (ex, box[1])], fill=(18, 22, 30), width=7); dr.line([(q[0], q[1]), (ex, box[1])], fill=(246, 238, 208), width=3)
    dr.rectangle((q[0] - 8, q[1] - 8, q[0] + 8, q[1] + 8), fill=col, outline=(255, 255, 255), width=3)
    dr.rounded_rectangle(box, 12, fill=(10, 20, 36), outline=col, width=3)
    top = 0 if rows and rows[0][1] == 0 else (1 if header_slot else 0)
    for k, (tx, lv) in enumerate(rows):
        yy = box[1] + 9 + lh * (k + (0 if rows[0][1] == 0 else (1 if header_slot else 0))) + lh / 2
        dr.text((box[0] + 18 + (0 if lv == 0 else 14), yy), ('└ ' if lv else '') + tx, font=f, fill=(255, 255, 255), anchor='lm')

def legend(dr):
    x0, y0 = 50, 1210
    dr.rounded_rectangle((x0, y0, x0 + 560, y0 + 184), 14, fill=(8, 16, 30), outline=(110, 150, 190), width=2)
    rows = [(C_JP, '日本軍の進出範囲（略図）'), (C_CN, '中国軍の展開範囲（略図）'), (C_CON, '共同租界（列国の警備区域）')]
    for k, (col, txt) in enumerate(rows):
        yy = y0 + 24 + 34 * k
        dr.rectangle((x0 + 18, yy - 12, x0 + 50, yy + 12), fill=col, outline=(235, 235, 235), width=2)
        dr.text((x0 + 66, yy), txt, font=F(26), fill=(255, 255, 255), anchor='lm')
    yy = y0 + 24 + 34 * 3
    dr.line([(x0 + 18, yy), (x0 + 50, yy)], fill=(18, 22, 30), width=9); dr.line([(x0 + 18, yy), (x0 + 50, yy)], fill=(246, 238, 208), width=5)
    dr.text((x0 + 66, yy), '前線（おおよその位置・略図）', font=F(26), fill=(255, 255, 255), anchor='lm')
    yy = y0 + 24 + 34 * 4
    dr.rectangle((x0 + 18, yy - 12, x0 + 50, yy + 12), fill=LAND_TOP, outline=(235, 235, 235), width=2)
    dr.text((x0 + 66, yy), '色なし：確認できず塗っていない', font=F(26), fill=(255, 255, 255), anchor='lm')

# ---------- 字幕（timeline.json の画面割りを使う。時刻は音声の実測の無音に合わせる） ----------
def find_gaps(voice_path, start, end, min_gap=0.14, thr=0.012):
    """voice.wav の [start,end] 内の無音（セリフ中の句点などの間）を [(中心時刻, 長さ)] で返す"""
    w = wave.open(voice_path); sr = w.getframerate(); raw = w.readframes(w.getnframes()); w.close()
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    a, b = int(start * sr), int(end * sr); seg = np.abs(x[a:b]); hop = int(0.01 * sr)
    n = len(seg) // hop; env = seg[:n * hop].reshape(n, hop).max(axis=1)
    quiet = env < thr; gaps = []; i = 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]: j += 1
            if (j - i) * 0.01 >= min_gap and i > 15 and j < n - 5: gaps.append((start + (i + j) / 2 * 0.01, (j - i) * 0.01))
            i = j
        else: i += 1
    return gaps

def screen_times(sc, voice_path, tl):
    """各セリフの字幕の画面割り [(開始, 終了, [行...]), ...]。画面の切れ目は、文字数比で求めた時刻に最も近い無音に合わせる"""
    out = {}
    for sc_ in tl['scenes']:
        i = sc_['line_id']; screens = sc_['screens']
        a, b = sc.S(i), sc.E(i) + 0.3
        if len(screens) == 1: out[i] = [(a, b, screens[0])]; continue
        ws = [sum(len(r) for r in s) for s in screens]; tot = sum(ws)
        gaps = find_gaps(voice_path, sc.S(i), sc.E(i))
        cuts = []; acc = 0
        for ww in ws[:-1]:
            acc += ww; tp = a + (b - 0.3 - a) * acc / tot
            near = [g for g in gaps if abs(g[0] - tp) < 2.2 and g[1] >= 0.2]      # 文の切れ目の無音（0.2秒以上）を、文字数比の時刻の近くから探す
            cuts.append(max(near, key=lambda g: g[1] - 0.15 * abs(g[0] - tp))[0] if near else tp)
        edges = [a] + cuts + [b]
        out[i] = [(edges[k], edges[k + 1], screens[k]) for k in range(len(screens))]
    return out

def overlays(sc, t, img, cam):
    img = img.convert('RGBA')
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rounded_rectangle((60, 150, W - 60, 330), 24, fill=(6, 14, 28, 200), outline=(120, 170, 210, 255), width=3)
    d.text((W // 2, 200), sc.series, font=F(38), fill=(190, 215, 240), anchor='mm')
    d.text((W // 2, 275), sc.theme, font=F(fit_font(sc.theme, 84, W - 160)), fill=(255, 255, 255), anchor='mm', stroke_width=2, stroke_fill=(10, 20, 40))
    ch = sc.date_chip(t) if t < sc.S('res') - 0.3 else None
    if ch:
        f = F(34); bb = d.textbbox((W // 2, 370), ch, font=f, anchor='mm')
        d.rounded_rectangle((bb[0] - 18, bb[1] - 8, bb[2] + 18, bb[3] + 8), 14, fill=(12, 24, 44, 220), outline=(255, 214, 102, 255), width=2)
        d.text((W // 2, 370), ch, font=f, fill=(255, 226, 140), anchor='mm')
    img = Image.alpha_composite(img, ov)
    # 動画の最初の注意書き（約0.5〜5.5秒）
    if getattr(sc, 'notice_open', ''):
        k = min(sm((t - 0.3) / 0.4), 1 - sm((t - 5.1) / 0.4))
        if k > 0.01:
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
            nl = sc.notice_open.split('。', 1); nl = [nl[0] + '。', nl[1]] if len(nl) > 1 and nl[1] else [sc.notice_open]      # 2行（28〜30px）
            fs = min(30, min(fit_font(x_, 30, W - 160, 28) for x_ in nl))
            hb = 20 + 40 * len(nl)
            d.rounded_rectangle((60, 425, W - 60, 425 + hb), 16, fill=(40, 30, 10, int(225 * k)), outline=(255, 214, 102, int(255 * k)), width=3)
            for j_, x_ in enumerate(nl): d.text((W // 2, 425 + 10 + 20 + 40 * j_), x_, font=F(fs), fill=(255, 240, 205, int(255 * k)), anchor='mm')
            img = Image.alpha_composite(img, ov)
    img = photo_cards(sc, t, img)
    img = pin_cards(sc, t, img, cam)
    img = warn_banner(sc, t, img)
    if sc.S('res') - 0.2 <= t:
        img = result_panel(sc, t, img)
    if sc.S('next') - 0.2 <= t:
        img = next_card(sc, t, img)
    i = line_at(sc, t)
    if i is not None:
        scr = sc.screens[i]
        for k, (a, b, rows) in enumerate(scr):
            if a - 0.02 <= t < b or (k == len(scr) - 1 and t >= a):
                img = draw_sub(img, sc.lines[i], rows)
                break
    return img.convert('RGB')

def draw_sub(img, line, rows):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    quote = line['voice'] == '中性'
    rows = list(rows)[:2]
    size = 62 if not quote else 58
    size = min([size] + [fit_font(r_, size, W - 150, 44) for r_ in rows])      # 1行が枠からはみ出さないよう文字を少し縮める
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

def result_panel(sc, t, img):
    a = sm((t - (sc.S('res') - 0.2)) / 0.8)
    ta = sm((t - (sc.S('res') + 0.25)) / 0.6)
    kb = a * (1 - sm((t - (sc.S('next') + 0.15)) / 0.3))      # 背景：次回予告の板が出そろうまで残す
    k = ta * (1 - sm((t - (sc.S('next') - 0.35)) / 0.3))       # 棒グラフ・文字：次回予告が出る前に消す（重ならないように）
    if kb <= 0.01: return img
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rectangle((0, 0, W, H), fill=(4, 8, 18, int(250 * kb)))
    if k <= 0.01: return Image.alpha_composite(img, ov)
    items = sc.result_items            # (ラベル, 棒の高さの値, 表示する数字, 色 JP/CN/CV)
    d2 = ImageDraw.Draw(ov)
    d2.text((W // 2, 520), sc.result_title, font=F(fit_font(sc.result_title, 40, W - 100, 28)), fill=(255, 255, 255, int(255 * k)), anchor='mm')
    n = len(items); vmax = max(it[1] for it in items)
    COL = {'JP': JP, 'CN': CN, 'CV': CV}
    base_y, bw, dxo, dyo = 1130, 150, 40, -26        # 棒の下端、幅、奥行きのずれ（遠近をつけない斜投影）
    for i, it in enumerate(items):
        nm, val, disp = it[0], it[1], it[2]
        grow = sm((t - sc.S('res') - 0.3 - 0.35 * i) / 0.9) * k
        cx = W // 2 + int((i - (n - 1) / 2) * 320)
        hh = max(6, int(val / vmax * 420 * grow))
        col = COL.get(it[3] if len(it) > 3 else '', JP); al = int(255 * k)
        x0, x1, y1, y0 = cx - bw // 2, cx + bw // 2, base_y, base_y - hh
        f_ = tuple(int(c * 0.92) for c in col); t_ = tuple(min(255, int(c * 1.12)) for c in col); s_ = tuple(int(c * 0.62) for c in col)
        d2.polygon([(x1, y0), (x1 + dxo, y0 + dyo), (x1 + dxo, y1 + dyo), (x1, y1)], fill=s_ + (al,), outline=(20, 8, 8, al))
        d2.polygon([(x0, y0), (x1, y0), (x1 + dxo, y0 + dyo), (x0 + dxo, y0 + dyo)], fill=t_ + (al,), outline=(20, 8, 8, al))
        d2.rectangle((x0, y0, x1, y1), fill=f_ + (al,), outline=(20, 8, 8, al))
        rows_ = disp.split('\n')
        for r_i, r_ in enumerate(rows_):
            d2.text((cx + dxo // 2, y0 + dyo - 40 - 46 * (len(rows_) - 1 - r_i)), r_, font=F(36), fill=(255, 226, 140, al), anchor='mm')
        for r_i, r_ in enumerate(nm.split('\n')):
            d2.text((cx + dxo // 2, base_y + 48 + 38 * r_i), r_, font=F(30), fill=(255, 255, 255, al), anchor='mm')
    note = getattr(sc, 'result_note', '')
    if note:
        for r_i, r_ in enumerate(note.split('\n')):
            d2.text((W // 2, 1290 + 44 * r_i), r_, font=F(fit_font(r_, 32, W - 120, 22)), fill=(210, 222, 236, int(255 * k)), anchor='mm')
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
def build_scenario(lines_path, timings_path, voice_path):
    meta = json.load(open(lines_path, encoding='utf-8'))
    lines = meta['lines']; tm = json.load(open(timings_path, encoding='utf-8'))
    sc = Scenario(lines, tm)
    sc.roles = meta['roles']
    sc.series, sc.theme = meta['series'], meta['theme']
    sc.result_items = [tuple(x) for x in meta['result_items']]; sc.result_title = meta['result_title']; sc.result_note = meta.get('result_note', '')
    sc.next_title, sc.next_no, sc.next_when = meta['next_title'], meta['next_no'], meta.get('next_when', '来週金曜')
    sc.credit = meta.get('credit', ''); sc.credit2 = meta.get('credit2', '')
    sc.notice_open = meta.get('notice_open', ''); sc.notice_close = meta.get('notice_close', '')
    base = os.path.dirname(os.path.abspath(__file__))
    pj = os.path.join(base, 'photos.json')
    sc.cards = json.load(open(pj, encoding='utf-8'))['cards'] if os.path.exists(pj) and os.environ.get('NO_PHOTOS') != '1' else []
    miss = [c['img'] for c in sc.cards if not os.path.exists(os.path.join(base, c['img']))]
    if miss: raise SystemExit('画像が見つかりません: %s' % miss)
    tl = json.load(open(os.path.join(base, 'timeline.json'), encoding='utf-8'))
    sc.screens = screen_times(sc, voice_path, tl)
    s2 = [a for a, b, r in sc.screens[sc.roles['bg']]]
    s4 = sc.screens[sc.roles['prog']]
    d1 = s4[0][1] - s4[0][0]
    a4 = s4[0][0]
    sc.ev = {
        's2': s2 + [sc.E(sc.roles['bg'])],                   # 背景の4つの画面の開始時刻（[3]は4つ目の画面の開始）
        'ships': (s2[2] + 0.2, s2[2] + 3.4),                 # 「軍艦を送りました」の画面：艦艇が長江口から入る
        's4': (a4, s4[0][1]),                                # 3月1日の画面
        'patch': (a4 + 0.15, a4 + 0.5 * d1),                 # 七了口への上陸
        'ret': (a4 + 0.42 * d1, s4[0][1] - 0.15),            # 中国軍の退却（前線が西へ動く）
    }
    # 日付チップ：[[line_id, text, 開始(そのセリフの画面番号)], ...]
    chips = meta['date_chips']
    def date_chip(t):
        cur = None
        for lid, tx, *rest in chips:
            scr_i = rest[0] if rest else 0
            ts = sc.screens[lid][min(scr_i, len(sc.screens[lid]) - 1)][0]
            if t >= ts: cur = tx
        return cur
    sc.date_chip = date_chip
    return sc

if __name__ == '__main__':
    lines_path, timings_path, out, voice = sys.argv[1:5]
    BG = make_bg()
    sc = build_scenario(lines_path, timings_path, voice)
    opts = sys.argv[5:]
    if opts and opts[0] == '--png':
        for ts in opts[1].split(','):
            render(sc, float(ts)).convert('RGB').save(f'{out}_{float(ts):05.2f}.png')
        sys.exit(0)
    nfr = int(math.ceil(sc.total * FPS))
    a, b = 0, nfr
    if opts and opts[0] == '--frames':
        a, b = map(int, opts[1].split(':'))
    cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'veryfast', '-crf', '20', out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(a, b):
        p.stdin.write(render(sc, fi / FPS).convert('RGB').tobytes())
    p.stdin.close(); p.wait()
