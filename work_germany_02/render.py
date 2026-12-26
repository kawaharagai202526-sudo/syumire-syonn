#!/usr/bin/env python3
"""疑似3D（透視投影）で描く解説動画レンダラ（WW2ドイツ 第2回：国会議事堂放火事件と全権委任法）。
work_germany_01/render.py の仕組み（Cam・poly_clip・line_clip・fit_font・字幕の画面分割・次回予告）を流用し、
場面はこの回専用（国の略図、ベルリン中心部の模式図＝国会議事堂とクロル歌劇場、名札、緊急令の図、
議場の席の図、引用カード、採決の棒グラフ、次回予告）に作り直したもの。写真なし。
鉤十字・SSルーン・国旗・党のマーク・人物の肖像は描かない。炎は描かず、窓の明かりと薄い煙だけ。
usage: render.py lines.json timings.json out.mp4 voice.wav [--frames a:b] [--png t1,t2,...]
"""
import sys, json, math, subprocess, os, wave, random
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
PLATE, GRID = (34, 46, 64), (50, 64, 86)
G_TOP, G_SIDE, G_LINE = (98, 116, 142), (52, 63, 80), (238, 234, 214)   # ドイツ＝青みの灰色
GOLD = (255, 214, 102)
PALE = (236, 234, 222)
# 議場の席（中立色。色は党の見分けのためだけ）
C_KPD, C_SPD, C_ETC, C_DNVP, C_NSD = (190, 122, 104), (122, 178, 142), (196, 182, 140), (230, 228, 220), (118, 140, 176)
def mix(a, b, t): return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def lerp(a, b, t): return a + (b - a) * t
def ramp(t, a, b): return sm((t - a) / max(1e-6, b - a))
def win(t, a, b, fin=0.3, fout=0.3): return ramp(t, a, a + fin) * (1 - ramp(t, b - fout, b))

# ---------- 国の略図（経度,緯度 → ベルリンが原点） ----------
BLN = (13.40, 52.52)
def M(lon, lat): return ((lon - BLN[0]) * 0.62, lat - BLN[1])
def MP(pts): return [M(*p) for p in pts]

# ドイツ国の国境（1933年ごろ・略図）。ザール地方（国際連盟の管理）・ダンツィヒ（自由都市）・メーメル地方は国境の外。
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
GER_C = M(10.6, 51.0)
PLATE_PTS = [(-40, -40), (40, -40), (40, 40), (-40, 40)]

# ---------- ベルリン中心部の模式図（1目盛り＝約100m。x＝東、y＝北） ----------
# クロル歌劇場は国会議事堂の西、広場をはさんで数百メートル。形と位置はおおよそ。
REI = (1.9, 0.1)
KRO = (-2.3, -0.1)

# ---------- カメラ ----------
FPX = 1000.0
class Cam:
    def __init__(s, tx, ty, d, el, cy=None, yaw=0.0):
        s.tx, s.ty, s.d, s.el = tx, ty, d, el
        e = math.radians(el); s.c, s.s = math.cos(e), math.sin(e)
        a = math.radians(yaw); s.fx, s.fy = math.sin(a), math.cos(a)
        s.C = (tx - d * s.c * s.fx, ty - d * s.c * s.fy, d * s.s); s.cy = H * 0.46 if cy is None else cy
    def v(s, x, y, z=0.0):
        """カメラ座標（右, 上, 奥行き）"""
        vx, vy, vz = x - s.C[0], y - s.C[1], z - s.C[2]
        xr = vx * s.fy - vy * s.fx; yf = vx * s.fx + vy * s.fy
        return (xr, yf * s.s + vz * s.c, yf * s.c - vz * s.s)
    def prj(s, c): return (W / 2 + FPX * c[0] / c[2], s.cy - FPX * c[1] / c[2])
    def p(s, x, y, z=0.0):
        c = s.v(x, y, z)
        if c[2] < 0.04: return None
        q = s.prj(c)
        return (q[0], q[1], c[2])

def poly_clip(cam, pts, z=0.0, near=0.04):
    """カメラの手前側（近接面）で多角形を切り取ってから投影する（ズームしても地面が消えない）"""
    cs = [cam.v(x, y, z) for x, y in pts]
    out = []; n = len(cs)
    for i in range(n):
        a, b = cs[i], cs[(i + 1) % n]; ain, bin_ = a[2] >= near, b[2] >= near
        if ain: out.append(a)
        if ain != bin_:
            u = (near - a[2]) / (b[2] - a[2]); out.append(tuple(a[k] + (b[k] - a[k]) * u for k in range(3)))
    if len(out) < 3: return None
    return [cam.prj(c) for c in out]

def line_clip(cam, pts, z=0.0, near=0.04):
    """折れ線をカメラの近接面で切り取って投影する"""
    cs = [cam.v(x, y, z) for x, y in pts]
    runs, cur = [], []
    for a, b in zip(cs, cs[1:]):
        ain, bin_ = a[2] >= near, b[2] >= near
        if not ain and not bin_:
            if len(cur) > 1: runs.append(cur)
            cur = []; continue
        if ain != bin_:
            u = (near - a[2]) / (b[2] - a[2]); c = tuple(a[k] + (b[k] - a[k]) * u for k in range(3))
        if ain:
            if not cur: cur.append(cam.prj(a))
            cur.append(cam.prj(b) if bin_ else cam.prj(c))
            if not bin_:
                runs.append(cur); cur = []
        else:
            cur = [cam.prj(c), cam.prj(b)]
    if len(cur) > 1: runs.append(cur)
    return runs

# ---------- 3D の面 ----------
LIGHT = np.array([-0.55, -0.6, 0.6]); LIGHT /= np.linalg.norm(LIGHT)

def face(dr, cam, pts, color, outline=True, normal=None):
    """pts（3D）の面を、表向きのときだけ描く。normal＝外向きの法線"""
    n = np.array(normal, dtype=float)
    n /= np.linalg.norm(n)
    ctr = np.mean(np.array(pts, dtype=float), axis=0)
    if float(n @ (np.array(cam.C) - ctr)) <= 0: return False
    pr = [cam.p(*q) for q in pts]
    if any(q is None for q in pr): return False
    k = 0.55 + 0.6 * max(0.0, float(n @ LIGHT))
    c = tuple(min(255, int(color[i] * k)) for i in range(3))
    dr.polygon([(q[0], q[1]) for q in pr], fill=c, outline=mix(c, (0, 0, 0), 0.4) if outline else c)
    return True

def box(dr, cam, x0, y0, x1, y1, z0, z1, color):
    """軸に平行な箱。見えた面の名前の集合を返す"""
    faces = [('w', [(x0,y1,z0),(x0,y0,z0),(x0,y0,z1),(x0,y1,z1)], (-1,0,0)),
             ('e', [(x1,y0,z0),(x1,y1,z0),(x1,y1,z1),(x1,y0,z1)], (1,0,0)),
             ('s', [(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)], (0,-1,0)),
             ('n', [(x1,y1,z0),(x0,y1,z0),(x0,y1,z1),(x1,y1,z1)], (0,1,0)),
             ('t', [(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)], (0,0,1))]
    seen = set()
    for name, pts, nm in faces:
        if face(dr, cam, pts, color, normal=nm): seen.add(name)
    return seen

def windows(dr, cam, side, pos, a0, a1, z0, z1, n, col):
    """壁の窓。side='w'（x=pos の西面、a は y）または 's'（y=pos の南面、a は x）"""
    for k in range(n):
        u0 = a0 + (a1 - a0) * (k + 0.25) / n; u1 = a0 + (a1 - a0) * (k + 0.75) / n
        if side == 'w': pts = [(pos, u0, z0), (pos, u1, z0), (pos, u1, z1), (pos, u0, z1)]
        else: pts = [(u0, pos, z0), (u1, pos, z0), (u1, pos, z1), (u0, pos, z1)]
        pr = [cam.p(*q) for q in pts]
        if any(q is None for q in pr): continue
        dr.polygon([(q[0], q[1]) for q in pr], fill=col)

WIN_DARK = (58, 62, 74)
def reichstag(dr, cam, glow=0.0, burnt=0.0):
    """国会議事堂（本館・四隅の塔・西の柱廊・中央のドーム）の簡易モデル"""
    cx, cy = REI
    stone = (192, 182, 160)
    wc = mix(WIN_DARK, (232, 150, 70), glow)
    box(dr, cam, cx - 0.62, cy - 0.86, cx + 0.62, cy + 0.86, 0.0, 0.06, (150, 146, 136))
    seen = box(dr, cam, cx - 0.5, cy - 0.72, cx + 0.5, cy + 0.72, 0.06, 0.46, stone)
    if 'w' in seen:
        windows(dr, cam, 'w', cx - 0.501, cy - 0.68, cy + 0.68, 0.11, 0.23, 11, wc)
        windows(dr, cam, 'w', cx - 0.501, cy - 0.68, cy + 0.68, 0.28, 0.40, 11, wc)
    if 's' in seen:
        windows(dr, cam, 's', cy - 0.721, cx - 0.47, cx + 0.47, 0.11, 0.23, 7, wc)
        windows(dr, cam, 's', cy - 0.721, cx - 0.47, cx + 0.47, 0.28, 0.40, 7, wc)
    # 四隅の塔（屋根より上の部分）
    corners = [(cx - 0.5, cy - 0.72), (cx + 0.3, cy - 0.72), (cx - 0.5, cy + 0.50), (cx + 0.3, cy + 0.50)]
    corners.sort(key=lambda p: -cam.v(p[0] + 0.1, p[1] + 0.11, 0.5)[2])
    def tower(p):
        box(dr, cam, p[0], p[1], p[0] + 0.2, p[1] + 0.22, 0.46, 0.62, stone)
        box(dr, cam, p[0] + 0.03, p[1] + 0.03, p[0] + 0.17, p[1] + 0.19, 0.62, 0.66, (160, 152, 134))
    def dome():
        box(dr, cam, cx - 0.27, cy - 0.30, cx + 0.27, cy + 0.30, 0.46, 0.60, stone)
        ns = 12; prof = [(0.27, 0.60), (0.255, 0.70), (0.215, 0.79), (0.155, 0.85), (0.08, 0.885)]
        faces = []
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            for k in range(ns):
                a0 = k / ns * 2 * math.pi; a1 = (k + 1) / ns * 2 * math.pi; am = (a0 + a1) / 2
                pts = [(cx + r0 * math.cos(a0), cy + r0 * 1.1 * math.sin(a0), z0), (cx + r0 * math.cos(a1), cy + r0 * 1.1 * math.sin(a1), z0),
                       (cx + r1 * math.cos(a1), cy + r1 * 1.1 * math.sin(a1), z1), (cx + r1 * math.cos(a0), cy + r1 * 1.1 * math.sin(a0), z1)]
                faces.append((cam.v(cx + r0 * math.cos(am), cy + r0 * math.sin(am), (z0 + z1) / 2)[2], pts, (math.cos(am), math.sin(am), 0.7)))
        faces.sort(key=lambda f: -f[0])
        for _, pts, nm in faces: face(dr, cam, pts, mix((138, 160, 168), (92, 90, 92), burnt), normal=nm)
        top = [(cx + 0.08 * math.cos(k / ns * 2 * math.pi), cy + 0.088 * math.sin(k / ns * 2 * math.pi), 0.885) for k in range(ns)]
        face(dr, cam, top, mix((150, 170, 178), (100, 98, 100), burnt), normal=(0, 0, 1))
        box(dr, cam, cx - 0.05, cy - 0.05, cx + 0.05, cy + 0.05, 0.885, 0.97, (196, 188, 160))
        box(dr, cam, cx - 0.018, cy - 0.018, cx + 0.018, cy + 0.018, 0.97, 1.05, (214, 196, 130))
    items = [(cam.v(p[0] + 0.1, p[1] + 0.11, 0.5)[2], lambda p=p: tower(p)) for p in corners]
    items.append((cam.v(cx, cy, 0.5)[2], dome))
    items.sort(key=lambda i: -i[0])
    for _, fn in items: fn()
    # 西の正面：階段・柱廊・三角破風
    box(dr, cam, cx - 0.76, cy - 0.34, cx - 0.5, cy + 0.34, 0.0, 0.08, (170, 164, 150))
    for k in range(5, -1, -1):
        y = cy - 0.27 + k * 0.108
        box(dr, cam, cx - 0.69, y - 0.018, cx - 0.65, y + 0.018, 0.08, 0.36, (214, 206, 186))
    box(dr, cam, cx - 0.71, cy - 0.32, cx - 0.5, cy + 0.32, 0.36, 0.42, stone)
    face(dr, cam, [(cx - 0.71, cy + 0.32, 0.42), (cx - 0.71, cy - 0.32, 0.42), (cx - 0.71, cy, 0.54)], stone, normal=(-1, 0, 0))
    face(dr, cam, [(cx - 0.71, cy - 0.32, 0.42), (cx - 0.5, cy - 0.32, 0.42), (cx - 0.5, cy, 0.54), (cx - 0.71, cy, 0.54)], (176, 166, 144), normal=(0, -0.35, 1))
    face(dr, cam, [(cx - 0.71, cy, 0.54), (cx - 0.5, cy, 0.54), (cx - 0.5, cy + 0.32, 0.42), (cx - 0.71, cy + 0.32, 0.42)], (176, 166, 144), normal=(0, 0.35, 1))

def kroll(dr, cam):
    """クロル歌劇場（横長の建物と中央の舞台の塔）の簡易モデル"""
    cx, cy = KRO
    wall = (180, 164, 144)
    box(dr, cam, cx - 0.55, cy - 0.78, cx + 0.55, cy + 0.78, 0.0, 0.05, (140, 136, 128))
    seen = box(dr, cam, cx - 0.42, cy - 0.68, cx + 0.42, cy + 0.68, 0.05, 0.34, wall)
    if 'w' in seen: windows(dr, cam, 'w', cx - 0.421, cy - 0.62, cy + 0.62, 0.11, 0.26, 9, WIN_DARK)
    if 's' in seen: windows(dr, cam, 's', cy - 0.681, cx - 0.39, cx + 0.39, 0.11, 0.26, 5, WIN_DARK)
    box(dr, cam, cx - 0.36, cy - 0.30, cx + 0.30, cy + 0.30, 0.34, 0.52, mix(wall, (110, 100, 96), 0.3))
    box(dr, cam, cx + 0.42, cy - 0.34, cx + 0.56, cy + 0.34, 0.05, 0.26, wall)   # 正面（広場側）の張り出し

TREES = []
_rnd = random.Random(11)
while len(TREES) < 150:
    x, y = _rnd.uniform(-7, 7), _rnd.uniform(-4.5, 5.5)
    if -3.3 < x < 3.0 and -1.5 < y < 1.5: continue
    if abs(y + 1.9) < 0.35 or abs(x - 3.3) < 0.3 or abs(x + 3.45) < 0.3: continue
    TREES.append((x, y, _rnd.uniform(0.07, 0.13)))

def draw_local(img, cam, glow=0.0, burnt=0.0):
    dr = ImageDraw.Draw(img)
    def quad(pts, col, z=0.0, outline=None):
        q = poly_clip(cam, pts, z)
        if q: dr.polygon(q, fill=col, outline=outline)
    quad([(-30, -30), (30, -30), (30, 30), (-30, 30)], (44, 56, 62))
    for k in range(-30, 31, 2):
        for run in line_clip(cam, [(k, -30), (k, 30)], 0.001): dr.line(run, fill=(52, 66, 74), width=1)
        for run in line_clip(cam, [(-30, k), (30, k)], 0.001): dr.line(run, fill=(52, 66, 74), width=1)
    road = (88, 94, 102)
    quad([(-30, -2.05), (30, -2.05), (30, -1.75), (-30, -1.75)], road, 0.002)
    quad([(3.15, -30), (3.45, -30), (3.45, 30), (3.15, 30)], road, 0.003)
    quad([(-3.6, -30), (-3.3, -30), (-3.3, 30), (-3.6, 30)], road, 0.003)
    quad([(-1.6, -1.35), (1.0, -1.35), (1.0, 1.35), (-1.6, 1.35)], (112, 116, 108), 0.004, (150, 152, 140))   # 広場
    quad([(-1.6, -0.14), (1.0, -0.14), (1.0, 0.14), (-1.6, 0.14)], (138, 140, 130), 0.005)
    quad([(-0.14, -1.35), (0.14, -1.35), (0.14, 1.35), (-0.14, 1.35)], (138, 140, 130), 0.005)
    trees = sorted(TREES, key=lambda t: -cam.v(t[0], t[1], 0.1)[2])
    zr, zk = cam.v(REI[0], REI[1], 0.2)[2], cam.v(KRO[0], KRO[1], 0.2)[2]
    blds = sorted([(zr, lambda: reichstag(dr, cam, glow, burnt)), (zk, lambda: kroll(dr, cam))], key=lambda b: -b[0])
    def tree(x, y, r):
        a = cam.p(x, y, 0.0); b = cam.p(x, y, r * 1.2)
        if not a or not b or a[2] < 0.6: return
        rr = FPX * r / b[2]
        if not (-rr < b[0] < W + rr and -rr < b[1] < H + rr): return
        dr.ellipse((a[0] - rr, a[1] - rr * 0.4, a[0] + rr, a[1] + rr * 0.4), fill=(30, 40, 40))
        dr.ellipse((b[0] - rr, b[1] - rr * 0.85, b[0] + rr, b[1] + rr * 0.85), fill=(66, 96, 72), outline=(40, 62, 48))
    ti = 0
    for z, fn in blds:
        while ti < len(trees) and cam.v(trees[ti][0], trees[ti][1], 0.1)[2] > z: tree(*trees[ti]); ti += 1
        fn()
    for tr in trees[ti:]: tree(*tr)

def smoke(img, cam, t, a):
    """ドームの上の薄い煙（炎は描かない）"""
    if a <= 0.01: return img
    lay, d = new_layer()
    for k in range(14):
        ph = (t * 0.16 + k / 14.0) % 1.0
        x = REI[0] + 0.05 + 0.55 * ph + 0.07 * math.sin(k * 2.1 + t)
        y = REI[1] - 0.25 * ph + 0.1 * math.cos(k * 1.7)
        z = 0.9 + 1.0 * ph
        q = cam.p(x, y, z)
        if not q: continue
        r = FPX * (0.07 + 0.17 * ph) / q[2]
        al = int(96 * (1 - ph) * min(1.0, ph * 5))
        d.ellipse((q[0] - r, q[1] - r, q[0] + r, q[1] + r), fill=(176, 180, 188, al))
    return commit(img, lay, a)

# ---------- 描画の部品 ----------
def fit_font(s, size, maxw, lo=22):
    mdr = ImageDraw.Draw(Image.new('RGB', (4, 4)))
    while size > lo and mdr.textlength(s, font=F(size)) > maxw: size -= 2
    return size

def text(dr, xy, s, size, fill=(255, 255, 255), stroke=(8, 14, 26), sw=4, anchor='mm'):
    dr.text(xy, s, font=F(size), fill=fill, stroke_width=sw, stroke_fill=stroke, anchor=anchor)

def chip(dr, xy, s, size, color, anchor='mm'):
    f = F(size); bb = dr.textbbox(xy, s, font=f, anchor=anchor)
    pad = 12
    r = (bb[0] - pad, bb[1] - pad // 2 - 2, bb[2] + pad, bb[3] + pad // 2 + 2)
    dr.rounded_rectangle(r, 12, fill=(10, 20, 36, 255), outline=tuple(color) + (255,), width=3)
    dr.text(xy, s, font=f, fill=(255, 255, 255, 255), anchor=anchor)
    return r

def card(d, box_, outline=(120, 170, 210), fill=(10, 20, 38), radius=20, width=3):
    d.rounded_rectangle(box_, radius, fill=tuple(fill) + (255,), outline=tuple(outline) + (255,), width=width)

def ctext(d, x, y, s, size, fill=(255, 255, 255), maxw=None):
    if maxw: size = fit_font(s, size, maxw)
    d.text((x, y), s, font=F(size), fill=tuple(fill) + (255,), anchor='mm')

def leader(d, p0, p1, col=(246, 238, 208)):
    d.line([p0, p1], fill=(18, 22, 30, 255), width=7); d.line([p0, p1], fill=tuple(col) + (255,), width=3)
    d.ellipse((p1[0] - 8, p1[1] - 8, p1[0] + 8, p1[1] + 8), fill=tuple(col) + (255,), outline=(18, 22, 30, 255), width=2)

def new_layer():
    l = Image.new('RGBA', (W, H), (0, 0, 0, 0)); return l, ImageDraw.Draw(l)

def commit(img, layer, a=1.0):
    if a <= 0.004: return img
    if a < 0.999:
        layer.putalpha(layer.getchannel('A').point(lambda v: int(v * a)))
    return Image.alpha_composite(img, layer)

def dim(img, a, amax=240, col=(4, 8, 18)):
    if a <= 0.004: return img
    return Image.alpha_composite(img, Image.new('RGBA', (W, H), tuple(col) + (int(amax * a),)))

# ---------- 時間 ----------
class Scenario:
    def __init__(s, lines, timings):
        s.lines = {l['id']: l for l in lines}
        s.tm = {t['id']: t for t in timings['lines']}
        s.total = timings['total_sec']
    def S(s, i): return s.tm[i]['start']
    def E(s, i): return s.tm[i]['end']

def load_env(path):
    w = wave.open(path); sr = w.getframerate(); n = w.getnframes(); ch = w.getnchannels()
    a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float64)
    if ch > 1: a = a.reshape(-1, ch).mean(1)
    hop = int(sr * 0.01); m = len(a) // hop
    return np.abs(a[:m * hop]).reshape(m, hop).mean(1)

def silences(env, a, b, thr_ratio=0.03, minlen=0.08):
    thr = env.max() * thr_ratio; out = []; st = None
    for i in range(int(a / 0.01), min(len(env), int(b / 0.01))):
        if env[i] < thr:
            if st is None: st = i
        else:
            if st is not None and (i - st) * 0.01 >= minlen: out.append([st * 0.01, i * 0.01])
            st = None
    merged = []
    for s_, e_ in out:
        if merged and s_ - merged[-1][1] < 0.2: merged[-1][1] = e_
        else: merged.append([s_, e_])
    return merged

def build_screens(sc, timeline, env):
    """字幕の画面の開始・終了時刻。画面の切れ目は、読み上げの息継ぎ（無音）に合わせる"""
    sc.screens = {}
    by_id = {s['id']: s for s in timeline['scenes']}
    for i in sc.lines:
        rows_list = by_id[i]['subtitle_screens']
        n = len(rows_list); a0 = sc.S(i) - 0.05; b0 = sc.E(i) + 0.3
        wts = [sum(len(r) for r in rows) for rows in rows_list]; tot = sum(wts)
        starts = [a0]
        if n > 1:
            sil = silences(env, sc.S(i) + 0.4, sc.E(i) - 0.4)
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
    sc.ss = lambda i, k: sc.screens[i][k][0]

# ---------- カメラの動き ----------
# 国の略図（tx, ty, d, el, cy）
OV = (0.50, -1.05, 11.0, 62, 830)
def map_cam(sc, t):
    ks = [(0.0, (0.50, -1.30, 14.0, 79, 830)), (sc.S(1) + 0.2, (0.50, -1.30, 14.0, 79, 830)), (sc.E(1) - 0.3, OV),
          (sc.S(2) - 0.05, OV), (sc.S(2) + 1.45, (0.0, 0.0, 2.4, 58, 900))]
    if t > sc.S(3): return Cam(0.50, -1.05, 11.0, 62, 885)       # 【8】後半と次回予告
    return Cam(*interp(ks, t))

def interp(ks, t):
    if t <= ks[0][0]: return ks[0][1]
    for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
        if t <= t1:
            u = sm((t - t0) / max(1e-6, t1 - t0))
            return tuple(lerp(v0[k], v1[k], u) for k in range(len(v0)))
    return ks[-1][1]

def local_cam(sc, t):
    # (tx, ty, d, el, cy, yaw)
    near0 = (1.75, 0.1, 6.0, 40, 1050, 50)
    near1 = (1.75, 0.1, 3.5, 29, 985, 50)
    near2 = (1.75, 0.1, 3.3, 29, 985, 54)
    wide = (-0.2, 0.0, 6.9, 37, 1000, 8)
    low = (1.75, 0.1, 3.5, 29, 1065, 51)
    ks = [(sc.S(2) + 0.9, near0), (sc.S(2) + 3.0, near1), (sc.S(3) - 0.2, near1), (sc.S(3) + 0.8, low), (sc.E(4), near2),
          (sc.S(5) - 0.2, near2), (sc.S(5) + 1.0, wide), (sc.total, wide)]
    return Cam(*interp(ks, t))

def local_alpha(sc, t):
    """ベルリンの模式図を出す割合（それ以外は国の略図）"""
    return ramp(t, sc.S(2) + 0.85, sc.S(2) + 1.45) * (1 - ramp(t, sc.S(8) + 0.8, sc.S(8) + 1.2))

# ---------- 国の略図 ----------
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

def draw_map(img, cam):
    dr = ImageDraw.Draw(img)
    tp = poly_clip(cam, PLATE_PTS, 0.0)
    if tp: dr.polygon(tp, fill=PLATE)
    for lon in range(-2, 36, 2):
        for run in line_clip(cam, [M(lon, 36), M(lon, 70)], 0.002): dr.line(run, fill=GRID, width=1)
    for lat in range(36, 70, 2):
        for run in line_clip(cam, [M(-10, lat), M(40, lat)], 0.002): dr.line(run, fill=GRID, width=1)
    lw = int(max(3, min(6, 30 / cam.d + 1.5)))
    draw_slab(dr, cam, MAIN, 0.07, lw); draw_slab(dr, cam, EPRU, 0.07, lw)

def map_labels(img, sc, t, cam):
    lay, d = new_layer()
    a_ger = win(t, 0.5, sc.S(2) + 0.7, 0.5, 0.35)
    if a_ger > 0.01:
        q = cam.p(*GER_C, 0.1)
        if q: text(d, (q[0], q[1]), 'ドイツ国', 54, sw=5)
        q = cam.p(*M(20.9, 52.75), 0.1)
        if q: text(d, (q[0], q[1]), '東プロイセン', 28, (225, 232, 240), sw=3)
    img = commit(img, lay, a_ger)
    a_b = max(win(t, 0.6, sc.S(2) + 1.1, 0.5, 0.3), 0.0)
    if a_b > 0.01:
        lay, d = new_layer()
        q = cam.p(0, 0, 0.1)
        if q:
            d.ellipse((q[0] - 11, q[1] - 11, q[0] + 11, q[1] + 11), fill=(255, 226, 140, 255), outline=(20, 20, 20, 255), width=3)
            chip(d, (q[0], q[1] + 50), 'ベルリン', 30, GOLD)
        img = commit(img, lay, a_b)
    return img

def legend(img, sc, t, local, a):
    """左下の凡例（地図の種類に合わせて切り替える）"""
    if a <= 0.01: return img
    for kind, k in (('map', 1 - local), ('local', local)):
        ka = a * (ramp(k, 0.5, 1.0))
        if ka <= 0.01: continue
        lay, d = new_layer()
        x0, y0 = 50, 1262
        if kind == 'map':
            y0 = 1326                                   # 南の国境を隠さない位置（字幕の枠より上）
            card(d, (x0, y0, x0 + 570, y0 + 62), (110, 150, 190), (8, 16, 30), 14, 2)
            d.rectangle((x0 + 18, y0 + 18, x0 + 50, y0 + 44), fill=G_TOP + (255,), outline=G_LINE + (255,), width=3)
            d.text((x0 + 66, y0 + 31), 'ドイツ国の国境（1933年ごろ・略図）', font=F(27), fill=(255, 255, 255, 255), anchor='lm')
        else:
            card(d, (x0, y0, x0 + 640, y0 + 62), (110, 150, 190), (8, 16, 30), 14, 2)
            d.text((x0 + 22, y0 + 31), 'ベルリン中心部の模式図（形と位置はおおよそ）', font=F(27), fill=(255, 255, 255, 255), anchor='lm')
        img = commit(img, lay, ka)
    return img

# ---------- 【2】【3】国会議事堂 ----------
def fire_labels(img, sc, t, cam):
    ss = sc.ss
    top = cam.p(REI[0], REI[1], 1.05)
    a = win(t, sc.S(2) + 1.7, sc.S(3) - 0.05, 0.35, 0.25)
    if a > 0.01 and top:
        # 建物の名札
        lay, d = new_layer()
        chip(d, (W // 2, 1200), '国会議事堂（ベルリン）', 34, PALE)
        img = commit(img, lay, a)
    for text_, y, t0 in (('首相就任の約1か月後', 500, sc.S(2) + 2.0), ('3月5日 総選挙の予定', 578, ss(2, 0) + 3.0)):
        a = win(t, t0, sc.S(3) - 0.05, 0.35, 0.25)
        if a > 0.01:
            lay, d = new_layer()
            chip(d, (W // 2, y), text_, 36, GOLD)
            img = commit(img, lay, a)
    return img

def claim_cards(img, sc, t):
    ss = sc.ss; S3, E3 = sc.S(3), sc.E(3)
    out = 1 - ramp(t, sc.S(4) - 0.45, sc.S(4) - 0.15)
    if t < S3 - 0.1 or out <= 0.01: return img
    # 名札
    a = ramp(t, S3 + 0.1, S3 + 0.45) * out
    if a > 0.01:
        lay, d = new_layer()
        card(d, (160, 432, W - 160, 528), PALE)
        d.ellipse((196, 465, 226, 495), fill=(190, 196, 206, 255), outline=(20, 20, 20, 255), width=2)
        ctext(d, W // 2 + 24, 480, 'ファン・デア・ルッベ（オランダ人）', 42, maxw=640)
        img = commit(img, lay, a)
    # 左右に同じ大きさで2つの主張
    for x0, head, rows, t0 in ((50, 'ルッベ', ['単独でやったと', '供述'], ss(3, 0) + 2.0),
                               (550, '政府', ['共産党の陰謀と', '主張'], ss(3, 1) + 0.1)):
        a = ramp(t, t0, t0 + 0.35) * out
        if a > 0.01:
            lay, d = new_layer()
            card(d, (x0, 546, x0 + 480, 726), (150, 184, 220))
            ctext(d, x0 + 240, 580, head, 34, (190, 215, 240))
            d.line((x0 + 60, 608, x0 + 420, 608), fill=(90, 120, 160, 255), width=2)
            ctext(d, x0 + 240, 644, rows[0], 44, maxw=430)
            ctext(d, x0 + 240, 696, rows[1], 44, maxw=430)
            img = commit(img, lay, a)
    a = ramp(t, ss(3, 2) - 0.05, ss(3, 2) + 0.3) * out
    if a > 0.01:
        lay, d = new_layer()
        card(d, (240, 1168, W - 240, 1248), GOLD, (40, 30, 10))
        ctext(d, W // 2, 1208, '放火の真相：諸説あり', 46, (255, 240, 205))
        img = commit(img, lay, a)
    return img

# ---------- 【4】緊急令 ----------
def decree_panel(img, sc, t):
    ss = sc.ss; S4, E4 = sc.S(4), sc.E(4)
    bg = ramp(t, S4 - 0.3, S4 + 0.1) * (1 - ramp(t, E4 + 0.0, E4 + 0.35))
    ck = ramp(t, S4 + 0.1, S4 + 0.4) * (1 - ramp(t, E4 - 0.3, E4 - 0.02))
    img = dim(img, bg)
    if ck <= 0.01: return img
    lay, d = new_layer()
    # 紙の図（少し厚みをつけた書類）
    for k in range(4, 0, -1):
        d.rectangle((170 + 4 * k, 440 + 4 * k, 910 + 4 * k, 790 + 4 * k), fill=(150 - 12 * k, 148 - 12 * k, 138 - 12 * k, 255))
    d.polygon([(170, 440), (854, 440), (910, 496), (910, 790), (170, 790)], fill=(240, 236, 222, 255), outline=(90, 86, 74, 255))
    d.polygon([(854, 440), (854, 496), (910, 496)], fill=(200, 196, 180, 255), outline=(90, 86, 74, 255))
    ink = (26, 30, 40)
    ctext(d, 540, 502, '国民と国家を保護するための', 44, ink, maxw=660)
    ctext(d, 540, 560, '大統領令', 52, ink)
    ctext(d, 540, 622, '（国会議事堂放火令）', 36, (70, 74, 88))
    d.line((230, 662, 850, 662), fill=(150, 146, 130, 255), width=3)
    for i, yy in enumerate((690, 710)):
        d.line((250, yy, 830 - 90 * i, yy), fill=(188, 184, 168, 255), width=6)
    ctext(d, 540, 752, 'ヒンデンブルク大統領が署名', 36, ink)
    img = commit(img, lay, ck)
    # 名目
    a = ramp(t, S4 + 1.3, S4 + 1.65) * ck
    if a > 0.01:
        lay, d = new_layer()
        chip(d, (W // 2, 846), '名目：共産党の暴力行為の防止', 36, PALE)
        img = commit(img, lay, a)
    # 自由の札
    s2 = ss(4, 1)
    for k, name in enumerate(('言論の自由', '集会の自由', '報道の自由')):
        x0 = 55 + k * 330
        a = ramp(t, S4 + 2.2 + 0.2 * k, S4 + 2.5 + 0.2 * k) * ck
        if a <= 0.01: continue
        off = ramp(t, s2 + 0.3 + 0.45 * k, s2 + 0.65 + 0.45 * k)
        lay, d = new_layer()
        fill = mix((24, 60, 96), (62, 64, 70), off); ol = mix((150, 200, 244), (130, 132, 138), off)
        card(d, (x0, 900, x0 + 310, 1040), ol, fill, 18, 4)
        ctext(d, x0 + 155, 944, name, 42, mix((255, 255, 255), (170, 172, 178), off))
        if off > 0.5:
            card(d, (x0 + 90, 978, x0 + 220, 1028), (240, 190, 120), (50, 34, 14), 10, 3)
            ctext(d, x0 + 155, 1003, '停止', 34, (255, 224, 170))
        img = commit(img, lay, a)
    s3 = ss(4, 2)
    for y, s_, t0 in ((1100, '起訴なしの拘束が可能に', s3 - 0.9), (1190, '数週間で数万人が収容所へ', s3 - 0.4)):
        a = ramp(t, t0, t0 + 0.3) * ck
        if a > 0.01:
            lay, d = new_layer()
            if '数万' in s_:
                card(d, (130, y - 40, W - 130, y + 68), (120, 170, 210))
                ctext(d, W // 2, y - 4, s_, 42, maxw=780)
                ctext(d, W // 2, y + 42, '（ドイツ歴史博物館による）', 30, (190, 206, 226))
            else:
                chip(d, (W // 2, y), s_, 40, PALE)
            img = commit(img, lay, a)
    return img

# ---------- 【5】クロル歌劇場へ ----------
def kroll_labels(img, sc, t, cam):
    ss = sc.ss; S5 = sc.S(5)
    a = win(t, S5 + 0.75, ss(5, 1) + 0.75, 0.3, 0.25)
    if a <= 0.01: return img
    rt = cam.p(REI[0], REI[1], 1.1); kt = cam.p(KRO[0], KRO[1], 0.6)
    if not rt or not kt: return img
    lay, d = new_layer()
    leader(d, (290, 640), (kt[0], kt[1] - 6))
    card(d, (70, 530, 520, 650), GOLD)
    ctext(d, 295, 568, 'クロル歌劇場', 46)
    ctext(d, 295, 620, '（臨時の議場）', 32, (255, 232, 180))
    leader(d, (820, 640), (rt[0], rt[1] - 4))
    chip(d, (820, 626), '国会議事堂', 34, PALE)
    a0 = cam.p(KRO[0] + 0.7, KRO[1] - 0.95, 0.0); a1 = cam.p(REI[0] - 0.85, REI[1] - 0.95, 0.0)
    if a0 and a1:
        d.line([(a0[0], a0[1]), (a1[0], a1[1])], fill=(18, 22, 30, 255), width=9)
        d.line([(a0[0], a0[1]), (a1[0], a1[1])], fill=GOLD + (255,), width=4)
        for q in (a0, a1):
            d.line([(q[0], q[1] - 18), (q[0], q[1] + 18)], fill=GOLD + (255,), width=5)
        chip(d, ((a0[0] + a1[0]) / 2, max(a0[1], a1[1]) + 46), '数百メートル', 32, GOLD)
    return commit(img, lay, a)

# ---------- 議場の席 ----------
# 席の丸は全部で647個（Statistisches Jahrbuch für das Deutsche Reich 1933 の総議席数）。内訳は288・52・120・81と、残り106（中央党など）。
GROUPS = [('kpd', 81, C_KPD), ('spd', 120, C_SPD), ('etc', 106, C_ETC), ('dnvp', 52, C_DNVP), ('nsd', 288, C_NSD)]
def make_seats():
    total = sum(n for _, n, _ in GROUPS)
    rows = 14; r0, r1 = 1.9, 5.1
    radii = [lerp(r0, r1, i / (rows - 1)) for i in range(rows)]
    raw = [total * r / sum(radii) for r in radii]
    cnt = [int(v) for v in raw]
    for i in sorted(range(rows), key=lambda i: -(raw[i] - cnt[i]))[:total - sum(cnt)]: cnt[i] += 1
    seats = []
    for r, n in zip(radii, cnt):
        for k in range(n):
            u = (k + 0.5) / n
            a = math.pi - (0.012 + u * 0.976) * math.pi
            seats.append((u, r, r * math.cos(a), r * math.sin(a)))
    seats.sort(key=lambda s_: (s_[0], s_[1]))     # 左（角度の小さい順）から党ごとに扇形に割り当てる
    out = []; i = 0
    for g, n, col in GROUPS:
        for _ in range(n):
            _, r, x, y = seats[i]; out.append((g, col, x, y)); i += 1
    return out
SEATS = make_seats()
assert len(SEATS) == 647
# 社会民主党の欠席26人：社会民主党の扇形の中の26席（手前の外側にまとめる）
_spd = [i for i, s_ in enumerate(SEATS) if s_[0] == 'spd']
ABSENT = set(sorted(_spd, key=lambda i: -(math.hypot(SEATS[i][2], SEATS[i][3])))[:26])
assert len(ABSENT) == 26
def _near(idx, x, y):
    """画面の (x, y) に最も近い席"""
    return min(idx, key=lambda i: (lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)(HCAM.p(SEATS[i][2], SEATS[i][3], 0.05)))
HCAM = Cam(0.0, 2.3, 13.0, 58, 965)
KPD_TIP = _near([i for i, s_ in enumerate(SEATS) if s_[0] == 'kpd'], 155, 1055)
SPD_TIP = _near(ABSENT, 310, 865)

def draw_seats(d, cam, t, kpd_off, spd_off, focus=None, fk=0.0):
    order = sorted(range(len(SEATS)), key=lambda i: -SEATS[i][3])
    for i in order:
        g, col, x, y = SEATS[i]
        p = cam.p(x, y, 0.0)
        if not p: continue
        rx = FPX * 0.077 / p[2]; ry = rx * 0.86
        h = FPX * 0.07 / p[2]
        c = col
        if focus and g != focus: c = mix(col, (40, 46, 62), 0.55 * fk)
        off = kpd_off if g == 'kpd' else (spd_off if i in ABSENT else 0.0)
        if off < 0.5:
            c1 = mix(c, (16, 22, 36), off * 2 * 0.8)
            d.ellipse((p[0] - rx, p[1] - ry, p[0] + rx, p[1] + ry), fill=mix(c1, (0, 0, 0), 0.45) + (255,))
            d.ellipse((p[0] - rx, p[1] - h - ry, p[0] + rx, p[1] - h + ry), fill=c1 + (255,))
        else:
            d.ellipse((p[0] - rx, p[1] - ry, p[0] + rx, p[1] + ry), fill=(12, 18, 32, 255), outline=mix(c, (120, 124, 136), 0.45) + (255,), width=2)

def stage_floor(d, cam):
    for r0, r1, col in ((1.55, 5.5, (26, 40, 66)),):
        pts = [(r1 * math.cos(math.pi - k / 48 * math.pi), r1 * math.sin(math.pi - k / 48 * math.pi)) for k in range(49)]
        pts += [(r0 * math.cos(k / 48 * math.pi), r0 * math.sin(k / 48 * math.pi)) for k in range(49)]
        q = poly_clip(cam, pts, -0.02)
        if q: d.polygon(q, fill=col + (255,), outline=(110, 150, 190, 255))
    q = poly_clip(cam, [(-0.8, 0.0), (0.8, 0.0), (0.8, 0.55), (-0.8, 0.55)], 0.0)     # 演壇（旗は描かない）
    if q: d.polygon(q, fill=(96, 84, 68, 255), outline=(180, 168, 140, 255))

def seat_pt(group, inner=False):
    idx = [i for i, s_ in enumerate(SEATS) if s_[0] == group and i not in ABSENT]
    xs = [SEATS[i][2] for i in idx]; ys = [SEATS[i][3] for i in idx]
    p = HCAM.p(sum(xs) / len(xs), sum(ys) / len(ys), 0.05)
    return (p[0], p[1])

def seat_legend(d, y):
    items = [('ナチ党 288', C_NSD), ('国家人民党 52', C_DNVP), ('中央党など', C_ETC), ('社会民主党 120', C_SPD), ('共産党 81', C_KPD)]
    items = items[::-1]                      # 席の並び（左から）と同じ順
    card(d, (60, y, W - 60, y + 120), (110, 150, 190), (8, 16, 30), 16, 2)
    xs = [110, 430, 750]
    for k, (name, col) in enumerate(items):
        x = xs[k % 3]; yy = y + 34 + 52 * (k // 3)
        d.ellipse((x - 14, yy - 14, x + 14, yy + 14), fill=col + (255,), outline=(20, 20, 20, 255), width=2)
        d.text((x + 28, yy), name, font=F(31), fill=(255, 255, 255, 255), anchor='lm')
    d.text((750, y + 86), '席の並びは模式図', font=F(27), fill=(180, 196, 218, 255), anchor='lm')

def chamber_panel(img, sc, t):
    ss = sc.ss
    S5, E5, S6, S7, E7, S8 = sc.S(5), sc.E(5), sc.S(6), sc.S(7), sc.E(7), sc.S(8)
    t_in = ss(5, 1) + 0.55
    bg = ramp(t, t_in, t_in + 0.4) * (1 - ramp(t, S8 - 0.05, S8 + 0.3))
    ck = ramp(t, t_in + 0.3, t_in + 0.6) * (1 - ramp(t, S8 - 0.35, S8 - 0.05))
    img = dim(img, bg, 250)
    if ck <= 0.01: return img
    s3 = ss(5, 2)
    kpd_off = ramp(t, s3 + 0.45, s3 + 1.15)
    spd_t = s3 + max(1.7, (E5 - s3) * 0.5)
    spd_off = ramp(t, spd_t, spd_t + 0.6)
    lay, d = new_layer()
    stage_floor(d, HCAM)
    fk = ramp(t, S6 + 0.1, S6 + 0.5)
    draw_seats(d, HCAM, t, kpd_off, spd_off, 'spd' if fk > 0.01 else None, fk)
    seat_legend(d, 1200)
    img = commit(img, lay, ck)
    # 見出し（引用の場面では引用カードに置き換える）
    a = ck * (1 - ramp(t, S7 - 0.35, S7 - 0.05))
    if a > 0.01:
        lay, d = new_layer()
        ctext(d, W // 2, 470, '全権委任法の採決（クロル歌劇場）', 44, maxw=W - 120)
        img = commit(img, lay, a)
    # 3月5日の総選挙の小パネル
    a = ck * ramp(t, t_in + 0.5, t_in + 0.85) * (1 - ramp(t, s3 - 0.15, s3 + 0.15))
    if a > 0.01:
        lay, d = new_layer()
        card(d, (60, 515, W - 60, 705), GOLD)
        ctext(d, W // 2, 550, '3月5日の総選挙', 32, (255, 226, 140))
        ctext(d, W // 2, 609, 'ナチ党288＋連立相手52＝過半数', 46, maxw=900)
        ctext(d, W // 2, 669, '憲法の変更に必要な3分の2には届かず', 40, maxw=900)
        img = commit(img, lay, a)
    # 共産党・社会民主党の空席
    out = 1 - ramp(t, S6 - 0.3, S6 + 0.0)
    kp = HCAM.p(*SEATS[KPD_TIP][2:], 0.05); ap = HCAM.p(*SEATS[SPD_TIP][2:], 0.05)
    for x0, x1, head, sub, start, pt, t0, col in (
            (50, 500, '共産党81議席', '緊急令に基づき無効', (110, 710), (kp[0], kp[1]), s3 + 0.35, C_KPD),            # 左端寄りから下ろす
            (540, 1030, '社会民主党26人が欠席', '拘束・逃亡など', (560, 700), (ap[0], ap[1]), spd_t, C_SPD)):     # 空席の右上寄りへ
        a = ck * ramp(t, t0, t0 + 0.3) * out
        if a > 0.01:
            lay, d = new_layer()
            leader(d, start, pt, col)
            card(d, (x0, 560, x1, 710), col)
            ctext(d, (x0 + x1) / 2, 604, head, 40, maxw=x1 - x0 - 30)
            ctext(d, (x0 + x1) / 2, 666, sub, 34, (255, 232, 190), maxw=x1 - x0 - 30)
            img = commit(img, lay, a)
    # ヴェルス党首の名札
    a = ck * ramp(t, S6 + 0.15, S6 + 0.45) * (1 - ramp(t, S7 - 0.35, S7 - 0.05))
    if a > 0.01:
        lay, d = new_layer()
        leader(d, (340, 690), seat_pt('spd'), C_SPD)
        card(d, (90, 570, 590, 700), C_SPD)
        ctext(d, 340, 610, '社会民主党', 34, (200, 236, 212))
        ctext(d, 340, 662, 'ヴェルス党首', 48)
        img = commit(img, lay, a)
    # 引用カード
    a = ramp(t, S7 - 0.1, S7 + 0.25) * (1 - ramp(t, S8 - 0.35, S8 - 0.05))
    if a > 0.01:
        img = dim(img, a, 150)
        lay, d = new_layer()
        card(d, (70, 520, W - 70, 1030), C_SPD, (10, 24, 30), 28, 5)
        ctext(d, W // 2, 590, '社会民主党', 38, (200, 236, 212))
        ctext(d, W // 2, 660, 'ヴェルス党首', 60)
        ctext(d, W // 2, 732, '3月23日、全権委任法への反対演説', 34, (190, 206, 226), maxw=860)
        d.line((180, 782, W - 180, 782), fill=C_SPD + (255,), width=3)
        ctext(d, W // 2, 850, 'Freiheit und Leben kann man uns nehmen,', 36, (236, 232, 214), maxw=860)
        ctext(d, W // 2, 905, 'die Ehre nicht.', 36, (236, 232, 214))
        ctext(d, W // 2, 975, '（ドイツ語の原文）', 28, (170, 188, 208))
        img = commit(img, lay, a)
    return img

# ---------- 【8】採決の結果 ----------
VCAM = Cam(0.0, 0.0, 10.0, 66, 880)
BAR_X, BAR_L, BAR_H, BAR_Y = 190, 660, 84, (762, 930)   # 棒の左端・444票の長さ・高さ・上端（画面の座標）

def result_times(sc):
    S8 = sc.S(8); s2 = sc.ss(8, 1)
    out0 = s2 - 0.05                                     # 内容を消し始める時刻
    grow1 = min(S8 + 1.0, out0 - 1.9)                    # 棒が伸び切る時刻（数値は伸び切ってから、1.5秒以上は完全な濃さで見せる）
    return S8, grow1, out0

def result_panel(img, sc, t):
    S8, grow1, out0 = result_times(sc)
    bg = ramp(t, S8 - 0.25, S8 + 0.15) * (1 - ramp(t, out0 + 0.25, out0 + 0.6))
    ck = ramp(t, S8 - 0.05, S8 + 0.25) * (1 - ramp(t, out0, out0 + 0.25))
    img = dim(img, bg, 250)
    if ck <= 0.01: return img
    prog = ramp(t, S8 + 0.15, grow1)
    full = ramp(t, grow1, grow1 + 0.12)
    lay, d = new_layer()
    ctext(d, W // 2, 470, sc.result_title, 42, maxw=W - 100)
    q = poly_clip(VCAM, [(-4.1, -2.0), (4.1, -2.0), (4.1, 2.55), (-4.1, 2.55)], 0.0)
    if q: d.polygon(q, fill=(16, 26, 44, 255), outline=(110, 150, 190, 255))
    for (name, val), y, col in zip(sc.result_items, BAR_Y, ((178, 184, 196), C_SPD)):
        ln = BAR_L * val / 444.0 * prog                     # 画面上の長さは票数に比例（444と94で同じ目盛り）
        if ln >= 1:
            d.rectangle((BAR_X, y - 12, BAR_X + ln - 1, y - 1), fill=mix(col, (255, 255, 255), 0.3) + (255,))     # 上の面（厚み。横には出さない）
            d.rectangle((BAR_X, y, BAR_X + ln - 1, y + BAR_H - 1), fill=col + (255,))
        d.text((BAR_X, y - 40), name, font=F(40), fill=(255, 255, 255, 255), anchor='lm')
    img = commit(img, lay, ck)
    if full > 0.01:
        lay, d = new_layer()
        (n0, v0), (n1, v1) = sc.result_items
        d.text((BAR_X + BAR_L - 20, BAR_Y[0] + BAR_H // 2), str(v0), font=F(72), fill=(16, 22, 36, 255), anchor='rm')
        d.text((BAR_X + BAR_L * v1 / 444.0 + 26, BAR_Y[1] + BAR_H // 2), str(v1), font=F(72), fill=(255, 255, 255, 255), anchor='lm', stroke_width=3, stroke_fill=(8, 14, 26, 255))
        img = commit(img, lay, full * ck)
    a = ck * ramp(t, S8 + 0.6, S8 + 0.95)
    if a > 0.01:
        lay, d = new_layer()
        card(d, (60, 1170, W - 60, 1320), (120, 170, 210))
        ctext(d, W // 2, 1215, '欠席・無効：社会民主党26人、共産党81議席など', 34, (214, 224, 240), maxw=900)
        ctext(d, W // 2, 1276, '賛成は全議席の3分の2も超えた', 40, (255, 232, 190), maxw=900)
        img = commit(img, lay, a)
    return img

def ban_card(img, sc, t):
    s2 = sc.ss(8, 1)
    a = ramp(t, s2 + 0.45, s2 + 0.75) * (1 - ramp(t, sc.S(9) - 0.45, sc.S(9) - 0.2))
    if a <= 0.01: return img
    lay, d = new_layer()
    card(d, (90, 432, W - 90, 590), GOLD, (10, 20, 38), 24, 4)
    ctext(d, W // 2, 485, '政党はナチ党だけ', 60, maxw=840)
    ctext(d, W // 2, 550, '（新党の結成を禁止）', 38, (255, 232, 190))
    return commit(img, lay, a)

# ---------- 次回予告 ----------
def next_card(img, sc, t):
    S9 = sc.S(9)
    img = dim(img, ramp(t, S9 - 0.5, S9 - 0.2), 252, (10, 20, 38))
    a = ramp(t, S9 - 0.2, S9 + 0.05)
    if a <= 0.01: return img
    lay, d = new_layer()
    d.rounded_rectangle((60, 500, W - 60, 1260), 30, fill=(10, 22, 42, 255), outline=GOLD + (255,), width=5)
    ctext(d, W // 2, 566, '次回予告（%s）' % sc.next_when, 44, (255, 226, 140))
    ctext(d, W // 2, 650, sc.next_no, 60)
    ctext(d, W // 2, 745, sc.next_title, 76, maxw=W - 220)
    d.line((140, 815, W - 140, 815), fill=(90, 120, 160, 255), width=2)
    rows = sc.notice_close.split('\n')
    d.rounded_rectangle((90, 845, W - 90, 845 + 40 + 62 * len(rows)), 16, fill=(40, 30, 10, 255), outline=GOLD + (255,), width=3)
    for k, r in enumerate(rows):
        ctext(d, W // 2, 896 + 62 * k, r, 36, (255, 240, 205), maxw=W - 230)
    head, sep, tail = sc.credit.partition('© ')
    cr = [head.rstrip(), '© ' + tail.rstrip('）') + '）'] if sep else [sc.credit]
    for k, r in enumerate(cr):
        ctext(d, W // 2, 1080 + 46 * k, r, 32, (220, 230, 244), maxw=W - 160)
    return commit(img, lay, a)

# ---------- 字幕・タイトル ----------
def line_at(sc, t):
    cur = None
    for i in sc.lines:
        if sc.S(i) - 0.05 <= t <= sc.E(i) + 0.35: cur = i
    return cur

def draw_sub(img, rows, line):
    lay, d = new_layer()
    size = 62
    size = min([size] + [fit_font(r_, size, W - 150, 44) for r_ in rows])
    lh = size + 16; h = lh * len(rows) + 40
    y0 = 1500 - h // 2
    quote = line.get('voice') == '中性'
    ol = C_SPD if quote else (110, 150, 190)
    fill = (10, 34, 28, 235) if quote else (4, 10, 22, 215)
    d.rounded_rectangle((50, y0, W - 50, y0 + h), 22, fill=fill, outline=ol + (255,), width=5 if quote else 3)
    for k, r in enumerate(rows):
        d.text((W // 2, y0 + 20 + lh * k + lh // 2), r, font=F(size), fill=(255, 255, 255, 255), anchor='mm')
    if quote and line.get('speaker'):
        chip(d, (80, y0 - 4), line['speaker'], 30, C_SPD, anchor='lm')
    return Image.alpha_composite(img, lay)

def date_chip(sc, t):
    cur = None
    for lid, tx in sc.chips:
        a = sc.S(lid) - 0.1 if lid != 1 else 0.0
        if t >= a: cur = (lid, tx)
    if not cur: return None, 1.0
    lid, tx = cur
    if '／' in tx:
        parts = tx.split('／')
        k = 1 if t >= sc.ss(lid, 1) + 0.25 else 0
        return parts[k], 1.0
    return tx, 1.0

def overlays(sc, t, img):
    kt = 1 - ramp(t, sc.S(9) - 0.45, sc.S(9) - 0.1)      # 次回予告の板が出る前にタイトル枠と日付を消す
    if kt > 0.01:
        lay, d = new_layer()
        d.rounded_rectangle((60, 150, W - 60, 330), 24, fill=(6, 14, 28, 245), outline=(120, 170, 210, 255), width=3)
        d.text((W // 2, 200), sc.series, font=F(38), fill=(190, 215, 240, 255), anchor='mm')
        d.text((W // 2, 275), sc.theme, font=F(fit_font(sc.theme, 84, W - 160)), fill=(255, 255, 255, 255), anchor='mm', stroke_width=2, stroke_fill=(10, 20, 40, 255))
        img = commit(img, lay, kt)
        ch, _ = date_chip(sc, t)
        if ch:
            lay, d = new_layer()
            f = F(36); bb = d.textbbox((W // 2, 385), ch, font=f, anchor='mm')
            d.rounded_rectangle((bb[0] - 18, bb[1] - 8, bb[2] + 18, bb[3] + 8), 14, fill=(12, 24, 44, 255), outline=GOLD + (255,), width=2)
            d.text((W // 2, 385), ch, font=f, fill=(255, 226, 140, 255), anchor='mm')
            img = commit(img, lay, kt)
    # 冒頭の注意書き（約0.5〜5.6秒）
    k = min(ramp(t, 0.35, 0.65), 1 - ramp(t, 5.4, 5.7))
    if k > 0.01:
        lay, d = new_layer()
        head, _, rest = sc.notice_open.partition('。')
        rows = [head + '。', rest] if rest else [sc.notice_open]
        fs = min(fit_font(r_, 34, W - 130, 30) for r_ in rows)
        mdr = ImageDraw.Draw(Image.new('RGB', (4, 4)))
        tw = int(max(mdr.textlength(r_, font=F(fs)) for r_ in rows))
        x0 = max(30, (W - tw) // 2 - 30)
        lh = fs + 10; h = lh * len(rows) + 24
        d.rounded_rectangle((x0, 424, W - x0, 424 + h), 16, fill=(40, 30, 10, 255), outline=GOLD + (255,), width=3)
        for k_, r_ in enumerate(rows):
            d.text((W // 2, 424 + 12 + lh * k_ + lh // 2), r_, font=F(fs), fill=(255, 240, 205, 255), anchor='mm')
        img = commit(img, lay, k)
    return img

def render(sc, t):
    local = local_alpha(sc, t)
    img = None
    if local < 0.999:
        mcam = map_cam(sc, t)
        img = Image.new('RGB', (W, H)); img.paste(Image.fromarray(BG), (0, 0))
        draw_map(img, mcam)
        img = img.convert('RGBA')
        img = map_labels(img, sc, t, mcam)
        if t > sc.S(8):                                       # 【8】後半：略図にベルリンの点
            lay, d = new_layer()
            q = mcam.p(0, 0, 0.1)
            d.ellipse((q[0] - 11, q[1] - 11, q[0] + 11, q[1] + 11), fill=(255, 226, 140, 255), outline=(20, 20, 20, 255), width=3)
            chip(d, (q[0], q[1] + 50), 'ベルリン', 30, GOLD)
            img = commit(img, lay, 1.0)
    lcam = None
    if local > 0.001:
        lcam = local_cam(sc, t)
        night = 1 - ramp(t, sc.E(4) - 0.6, sc.E(4) - 0.2)     # 2月27日の夜（緊急令の図の裏で昼に切り替える）
        li = Image.new('RGB', (W, H)); li.paste(Image.fromarray(BG), (0, 0))
        draw_local(li, lcam, glow=night * (0.85 + 0.1 * math.sin(t * 3.0)), burnt=1 - night)      # 火災の後はドームを焼けた色に
        li = li.convert('RGBA')
        li = dim(li, night, 92, (6, 12, 40))
        if night > 0.01:                                       # 窓の明かりは暗くした後に描き足す
            gl = Image.new('RGB', (W, H)); gl.paste(li.convert('RGB'))
            gd = ImageDraw.Draw(gl)
            wc = (226, 148, 72)
            windows(gd, lcam, 'w', REI[0] - 0.501, REI[1] + 0.34, REI[1] + 0.68, 0.11, 0.23, 3, wc)
            windows(gd, lcam, 'w', REI[0] - 0.501, REI[1] - 0.68, REI[1] - 0.34, 0.11, 0.23, 3, wc)
            windows(gd, lcam, 'w', REI[0] - 0.501, REI[1] + 0.34, REI[1] + 0.68, 0.28, 0.40, 3, wc)
            windows(gd, lcam, 'w', REI[0] - 0.501, REI[1] - 0.68, REI[1] - 0.34, 0.28, 0.40, 3, wc)
            windows(gd, lcam, 's', REI[1] - 0.721, REI[0] - 0.47, REI[0] + 0.47, 0.11, 0.23, 7, wc)
            windows(gd, lcam, 's', REI[1] - 0.721, REI[0] - 0.47, REI[0] + 0.47, 0.28, 0.40, 7, wc)
            li = Image.blend(li.convert('RGB'), gl, night).convert('RGBA')
        li = smoke(li, lcam, t, night)
        img = li if img is None else Image.blend(img, li, local)
    # 凡例（パネルが出る間は消す）
    cover = max(ramp(t, sc.S(4) - 0.45, sc.S(4) - 0.15) * (1 - ramp(t, sc.E(4) + 0.1, sc.E(4) + 0.45)),
                ramp(t, sc.ss(5, 1) + 0.35, sc.ss(5, 1) + 0.7) * (1 - ramp(t, sc.ss(8, 1) + 0.3, sc.ss(8, 1) + 0.6)),
                ramp(t, sc.S(9) - 0.45, sc.S(9) - 0.2))
    img = legend(img, sc, t, local, (1 - cover) * ramp(t, 0.6, 1.0))
    if lcam is not None:
        img = fire_labels(img, sc, t, lcam)
        img = kroll_labels(img, sc, t, lcam)
    img = claim_cards(img, sc, t)
    img = decree_panel(img, sc, t)
    img = chamber_panel(img, sc, t)
    img = result_panel(img, sc, t)
    img = ban_card(img, sc, t)
    img = next_card(img, sc, t)
    img = overlays(sc, t, img)
    i = line_at(sc, t)
    if i is not None:
        scr = sc.screens[i]; cur = scr[0]
        for a, b, rows in scr:
            if t >= a - 0.02: cur = (a, b, rows)
        img = draw_sub(img, cur[2], sc.lines[i])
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
    sc.series, sc.theme = meta['series'], meta['theme']
    sc.next_title, sc.next_no, sc.next_when = meta['next_title'], meta['next_no'], meta.get('next_when', '来週土曜')
    sc.result_title, sc.result_items = meta['result_title'], meta['result_items']
    sc.credit = meta['credit']; sc.notice_open = meta['notice_open']; sc.notice_close = meta['notice_close']
    sc.chips = [tuple(x) for x in meta['date_chips']]
    timeline = json.load(open(os.path.join(os.path.dirname(os.path.abspath(lines_path)), 'timeline.json'), encoding='utf-8'))
    build_screens(sc, timeline, load_env(voice_path))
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
