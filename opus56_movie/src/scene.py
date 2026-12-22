"""部屋・装置・文字の3D形状を並べ、描画エンジンへ渡す。寸法は design.py / machine.py と共通。"""
import os, sys, json, time, numpy as np
from shapely.geometry import Polygon, Point, LineString, box as sbox
from shapely import affinity
from shapely.ops import unary_union
import geom as g, text as tx, textures as tex
from machine import *
from physlib import BUILD
from rlib import Renderer, camera
J = json.load(open(BUILD + '/tuned.json')); ADJ = J['adj']; TH = J['theta']
def srgb(h, k=1.):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255; return tuple(np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) * k)
INK, ORANGE, IVORY, GRAY = '#1D2136', '#E25A1C', '#EFE8D9', '#8D867A'
LANE_COL = [('#0E5C5A', '#5DB5A4'), ('#B87410', '#EBC05A'), ('#8E2A1C', '#E58062')]      # 段ごとの色（濃い→うすい）
LANE_MAIN = ['#0F706A', '#CB850E', '#BF3D22']
LABELS = [('プログラムを書く力', 'FrontierCode 2.0', '47.3', '57.6'), ('図面から立体を作る力', 'BenchCAD 2.1', '65.3', '91.4'), ('ロボットを動かす力', 'RoboDojo Sim', '39.4', '82.2')]
ARC_C = np.array([-1.13, -15.01, 99.81 + R_JUMP])          # 発射台の円弧の中心

class Set:
    def __init__(self, r):
        self.r = r; self.M = {}; self.stat = []; self.dyn = {}; self.names = {}
    def mat(self, name, **k): self.M[name] = self.r.mat(**k); return self.M[name]
    def add(self, name, mesh, dens=4.): self.names[name] = len(self.stat); self.stat.append((name, mesh, dens))

def rail_wires(a, i0, i1, m, step=22, ext0=0., ext1=0., r=R_WIRE):
    """2本のレールの針金。a は design の配列（s, 中心, T, K, n）"""
    q = a[i0:i1:step]; q = np.vstack([q, a[i1 - 1:i1]]) if (i1 - 1 - i0) % step else q; c, T, n = q[:, 1:4], q[:, 4:7], q[:, 10:13]; B = np.cross(n, T); out = []; base = c - n * REFF
    for s in (-1, 1):
        P = base + B * s * GAUGE / 2
        if ext0 > 0: P = np.vstack([P[:1] - T[:1] * ext0, P])
        if ext1 > 0: P = np.vstack([P, P[-1:] + T[-1:] * ext1])
        out.append(g.tube(P, r, m, 14))
    return out

def tie(a, i, m, drop=.9, r=.17):
    """2本をつなぐ U 字の針金"""
    c, T, n = a[i, 1:4], a[i, 4:7], a[i, 10:13]; B = np.cross(n, T); o = c - n * REFF; w = GAUGE / 2; t = np.linspace(0, np.pi, 13); P = [o + B * w * np.cos(x) - n * (drop * np.sin(x) ** .8 + .06) for x in t]; return g.tube(np.array(P), r, m, 10), o - n * (drop + .06)

def standoff(p, m, m2, r=.22, y1=0.):
    """壁から支える棒と、壁の丸い座金"""
    p = np.asarray(p, float); e = np.array([p[0], y1, p[2]]); return [g.rod(p, e, r, m, 12), g.lathe(e, (0, -1, 0), [(0, .28), (.55, .28), (.75, .12), (.75, 0)], m2, 20)]

def build_static(S):
    M = S.M; add = S.add; rng = np.random.default_rng(4)
    # 壁と机
    def quad(x0, x1, z0, z1, m): return g.Mesh().add([[x0, 0, z0], [x1, 0, z0], [x1, 0, z1], [x0, 0, z1]], [[0, -1, 0]] * 4, [[x0, z0], [x1, z0], [x1, z1], [x0, z1]], [[x0, z0], [x1, z0], [x1, z1], [x0, z1]], [[0, 1, 2], [0, 2, 3]], m)
    def floor(x0, x1, y0, y1, m, z=-2.): return g.Mesh().add([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], [[0, 0, 1]] * 4, [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], [[0, 1, 2], [0, 2, 3]], m)
    X, Z = 62, 214; add('wall', quad(-X, X, -2, Z, M['wall']), 4.)
    add('wall2', g.merge([quad(-300, -X, -2, Z, M['wall']), quad(X, 300, -2, Z, M['wall']), quad(-300, 300, Z, 420, M['wall'])]), .5)
    add('desk', floor(-X, X, -52, 0, M['desk']), 3.); add('desk2', g.merge([floor(-300, -X, -52, 0, M['desk']), floor(X, 300, -52, 0, M['desk']), floor(-300, 300, -230, -52, M['desk'])]), .5)
    # 受け皿と側板
    b = lambda c, s, **k: g.box(c, s, mat=M['birch'], edge=M['ply'], rng=rng, **k)
    add('tray', b((0, TRAY_Y / 2 - .1, -1), (2 * TRAY_X, -TRAY_Y - .2, 2.0), rr=.18), 3.)
    add('lips', g.merge([b((0, TRAY_Y - .6, .3), (2 * TRAY_X + 1.2, 1.2, 4.6), rr=.2, grain='x')] + [b((s * (TRAY_X - .0), TRAY_Y / 2 - .1, .3), (1.2, -TRAY_Y - .2, 4.6), rr=.2, grain='y') for s in (-1, 1)]), 3.)
    fn = affinity.translate(tx.shape('％＝性能テストのスコア（Anthropicの公式発表、2026年12月21日）', 2.75, 'MPLUSRounded1c-700'), 0, -.37 * 2.75); add('note', g.extrude(fn, .10, M['note'], bevel=.02, bs=1, O=(0, TRAY_Y - 1.2, .35)), 4.)
    add('sides', g.merge([b((s * (X_WALL + .45), SIDE_Y, SIDE_Z / 2), (.9, SIDE_D, SIDE_Z), rr=.14, grain='z') for s in (-1, 1)]), 3.)
    # 受け皿（輪の下）
    R = rot('y', ADJ['trough']) @ rot('x', -21.0); add('trough', g.merge([b((-40.6, -10.4, 88.6) + R @ np.array([0, 0, -.12]), (12.4, 14.6, .76), R=R, rr=.1), g.box((-40.6, -10.4, 88.6) + R @ np.array([0, 0, .39]), (11.9, 14.2, .24), rr=.1, mat=M['felt'], R=R), b((-33.9, -12.9, 90.7), (.8, 10.4, 5.6), rr=.12, grain='y')]), 4.)
    add('trough_w', g.merge([g.tube([[-46.2, -17.75, z], [-34.4, -17.75, z], [-34.0, -17.6, z]], .15, M['brass'], 10) for z in (92.0, 94.6)] + [g.rod((-34.0, -17.6, 90.9), (-34.0, -17.6, 95.0), .2, M['brass'], 10)]), 4.)      # 手前は針金の柵（玉が見えるように）
    # 輪
    hz = HOOP; k = [g.torus(hz, (0, 0, 1), HOOP_R, HOOP_RT, M['brass'])]
    for dy in (-2.4, 2.4): x = hz[0] - np.sqrt((HOOP_R) ** 2 - dy ** 2); k.append(g.rod((x, hz[1] + dy, hz[2]), (-X_WALL - .45, hz[1] + dy, hz[2]), .22, M['brass'], 12)); k.append(g.rod((-X_WALL - .45, hz[1] + dy, hz[2]), (-X_WALL - .45, hz[1] + dy, SIDE_Z - 1.), .22, M['brass'], 12))
    add('hoop', g.merge(k), 5.)
    # 1本目のレール（坂 → 折り返し → 落下 → 一回転 → 発射台の手前まで）
    a, info = rail_for(86.); j = int(info['s_jump0'] / .02); w = rail_wires(a, 0, j + 1, M['brass'], 22, ext0=4.5); add('rail1', g.merge(w), 4.)
    t, st = [], []; clear = a[:, 1:4]
    for s in np.r_[-2.2, np.arange(4, info['s_jump0'], 5.2)]:
        i = max(0, int(s / .02)); q, o = tie(a, i, M['brass'])
        if s < 0: d = np.array([s, 0, 0]); q.V = [v + d for v in q.V]; o = o + d
        # 棒が玉の通り道をふさがない場所だけ、壁から支える
        p = np.linspace(0, 1, 40)[:, None] * (np.array([o[0], 0, o[2]]) - o) + o; far = np.abs(a[:, 0] - s) > 7; dist = np.min(np.linalg.norm(p[:, None] - clear[far][::12][None], axis=2)) if far.any() else 9; t.append(q); st.append((s, o, dist))
    add('ties1', g.merge(t), 4.); so = []; last = -99
    for s, o, d in st:
        if d > 3.6 and s - last > 9.5: so += standoff(o, M['brass'], M['brass']); last = s
    add('stand1', g.merge(so), 4.)
    # 角度の目盛り板
    c = ARC_C; ang = lambda q, r: (c[0] - r * np.sin(np.radians(q)), c[2] - r * np.cos(np.radians(q))); r0, r1 = 13.0, 17.2; pts = [ang(q, r0) for q in np.linspace(18, 92, 60)] + [ang(q, r1) for q in np.linspace(92, 18, 60)]; ds = Polygon(pts).buffer(-.35).buffer(.35, quad_segs=6); yd = -12.4
    dial = [g.extrude(ds, .5, M['ivory'], M['ply'], bevel=.08, O=(0, yd + .5, 0), back=False)]; mk = []
    for q in range(20, 91, 1):
        L = 1.35 if q % 10 == 0 else .95 if q % 5 == 0 else .55; w = .075 if q % 5 == 0 else .045; p, e = np.array(ang(q, r0 + .25)), np.array(ang(q, r0 + .25 + L)); mk.append(LineString([p, e]).buffer(w, cap_style=2))
    for q in (30, 45, 60, 75, 90):
        x, z = ang(q, r1 - 1.32); mk.append(affinity.translate(affinity.translate(tx.shape(str(q), 1.75, 'MPLUSRounded1c-800'), 0, -.63), x, z))
    dial.append(g.extrude(unary_union(mk), .09, M['ink'], bevel=.02, bs=1, O=(0, yd, 0)))
    for q in (28, 82): x, z = ang(q, 15.1); dial += standoff((x, yd + .5, z), M['brass'], M['brass'])
    add('dial', g.merge(dial), 5.)
    # 木琴の段
    for k in range(3):
        d = LANES[k]['dir']; bs = lane_bars(k, ADJ); peg = []; beam = []
        for i, (x, z, ln) in enumerate(bs):
            RR = rot('y', d * TILT); add(f'bar{k}{i}', g.box((x, YL, z - BAR_T / 2), (ln - GAP, BAR_W, BAR_T), rr=.3, mat=M[f'bar{k}{i}'], R=RR, bev=3, rng=rng, grain='y'), 4.)
            for y in (-2.75, -6.45): peg.append(g.lathe((x, y, z - BAR_T - .75), (0, 0, 1), [(.42, 0), (.42, .8)], M['felt'], 14))
            for y in (-2.75, -6.45): peg.append(g.lathe(np.array([x, y, z]) + RR @ np.array([0, 0, -.03]), RR @ np.array([0, 0, 1.]), [(.40, 0), (.40, .10), (.30, .20), (0, .22)], M['brass'], 16))
        x0, x1 = bs[0][0] - d * bs[0][2] * .35, bs[-1][0] + d * bs[-1][2] * .32; z0, z1 = [LANES[k]['z0'] - BAR_T - .75 - DROP * ((x + d * X_IN) / d / PITCH - .5) for x in (x0, x1)]; mid = np.array([(x0 + x1) / 2, 0, (z0 + z1) / 2]); L = np.hypot(x1 - x0, z1 - z0); al = np.degrees(np.arctan2(z1 - z0, x1 - x0))
        if x1 < x0: al += 180
        for y in (-2.75, -6.45): beam.append(b((mid[0], y, mid[2] - .55), (L, 1.1, 1.1), R=rot('y', -al), rr=.1))
        for u in (.06, .36, .66, .95): x = x0 + (x1 - x0) * u; z = z0 + (z1 - z0) * u - .55 - .75; beam += standoff((x, -7.0, z), M['brass'], M['brass'], .24)
        add(f'beam{k}', g.merge(beam), 3.); add(f'pegs{k}', g.merge(peg), 4.)
        # 玉の横ずれを止める針金
        gd = []; zz = lambda x: LANES[k]['z0'] - DROP * ((x + d * X_IN) / d / PITCH - .5)
        xa = -d * (X_IN + 1.0) if k else -33.0; xb = lane_end(k, ADJ) - d * .4
        for sy in (-1, 1):
            h = .90; y = YL + sy * (np.sqrt(R_BALL ** 2 - (R_BALL - h) ** 2) + .12 + .12); n = 9; xs = np.linspace(xa, xb, 40); P = np.stack([xs, xs * 0 + y, zz(xs) + h], 1); gd.append(g.tube(P, .12, M['brass'], 10))
            for i in range(0, NB, 2):
                x = bs[i][0] - d * (bs[i][2] / 2 + .0)
                if abs(x) > abs(xa) + .5 or (k == 0 and x < -33.2): x = xa + d * .3
                gd.append(g.tube([[x, y, zz(x) + h], [x, y + sy * .55, zz(x) + h - .02], [x, YL + sy * 3.05, zz(x) + h - .18], [x, YL + sy * 3.28, zz(x) + h - .6], [x, YL + sy * 3.30, zz(x) - .5], [x, YL + sy * 3.28, zz(x) - 2.0]], .10, M['brass'], 8))
        add(f'guide{k}', g.merge(gd), 4.)
        if k:
            t_ = ADJ['pad'][k]; cc = np.cos(np.radians(t_)); xin = -d * X_IN; RR = rot('y', d * t_); c0 = np.array([xin - d * PAD_L / 2 * cc, YL, LANES[k]['z0'] + PAD_UP + PAD_L / 2 * np.sin(np.radians(t_)) - .5]); add(f'pad{k}', g.merge([g.box(c0 + RR @ np.array([0, 0, .32]), (PAD_L, BAR_W, .36), rr=.14, mat=M['felt'], R=RR), b(c0 + RR @ np.array([0, 0, -.18]), (PAD_L, BAR_W, .64), rr=.08, R=RR)] + standoff((c0[0], -7., c0[2] - .75), M['brass'], M['brass'], .26)), 4.)
        ax0, ax1 = axle_span(k); br = []
        for x in (ax0 + 1.2 * np.sign(ax1 - ax0), PLATE_X * d + d * (PLATE_W / 2 + 1.4)):
            zc = plate_z(k); br += [g.lathe((x, AX_Y, zc), (1, 0, 0), [(0, -.55), (.75, -.55), (.75, .55), (0, .55)], M['steel'], 20), g.rod((x, AX_Y + .5, zc), (x, 0, zc), .26, M['brass'], 12), g.lathe((x, 0, zc), (0, -1, 0), [(0, .28), (.6, .28), (.8, .12), (.8, 0)], M['brass'], 20)]
        add(f'bear{k}', g.merge(br), 4.)
    # 最後: 着地台・らせん・「！」の台
    a2 = build_path2(ADJ['slow']); t_ = np.radians(ADJ['tilt3']); zt = a2[0, 3] - R_BALL + .25; RR = rot('y', -ADJ['tilt3']); c0 = np.array([a2[0, 1] + 5.6 * np.cos(t_) - .2, YL, zt + 5.6 * np.sin(t_) - .5])
    add('pad3', g.merge([g.box(c0 + RR @ np.array([0, 0, .32]), (11.2, BAR_W, .36), rr=.14, mat=M['felt'], R=RR), b(c0 + RR @ np.array([0, 0, -.18]), (11.2, BAR_W, .64), rr=.08, R=RR)] + standoff((c0[0], -7., c0[2] - .75), M['brass'], M['brass'], .26)), 4.)
    add('rail2', g.merge(rail_wires(a2, 0, len(a2), M['brass'], 20, ext0=.0)), 4.); t = []; legs = []; lens = np.arange(3, a2[-1, 0] - 1, 5.2)
    for s in lens: q, o = tie(a2, int(s / .02), M['brass']); t.append(q)
    add('ties2', g.merge(t), 4.)
    # らせんを支える3本の柱（らせんの外側に立てる）
    cx, cy = HELIX_X, YL - HELIX_R; ps = []
    for q in (35, 155, 275):
        e = np.array([np.cos(np.radians(q)), np.sin(np.radians(q))]); px, py = cx + e[0] * (HELIX_R + 3.0), cy + e[1] * (HELIX_R + 3.0)
        if py > -1.5: continue
        zs = []
        for i in range(0, len(a2) - 1, 5):
            v = a2[i, 1:3] - [cx, cy]
            if abs(np.hypot(*v) - HELIX_R) < .8 and v @ e > 0 and abs(v[0] * e[1] - v[1] * e[0]) < .12: zs.append((a2[i], a2[i, 3]))
        top = max([z for _, z in zs] or [20]) - 1.2; ps.append(g.rod((px, py, 0), (px, py, top + 1.), .32, M['brass'], 14)); ps.append(g.lathe((px, py, top + 1.), (0, 0, 1), [(.32, 0), (.5, .1), (.55, .45), (.35, .8), (0, .9)], M['brass'], 18)); ps.append(g.lathe((px, py, 0), (0, 0, 1), [(1.0, 0), (1.0, .25), (.6, .45), (.32, .5)], M['brass'], 22)); lz = 99
        for row, z in zs:
            if lz - z < 1.5: continue
            lz = z; o = row[1:4] - row[10:13] * (REFF + .1); B = np.cross(row[10:13], row[4:7]); s = 1 if (B[:2] @ e) > 0 else -1; q0 = row[1:4] - row[10:13] * REFF + B * s * GAUGE / 2; ps.append(g.rod(q0, (px, py, q0[2] - .4), .18, M['brass'], 10))
    add('posts2', g.merge(ps), 4.)
    zb = END[2] - R_BALL; bs_ = affinity.translate(g.round_rect(9.0, 8.6, 1.0), -.4, 0).difference(Point(0, 0).buffer(1.66, quad_segs=24)); k = [g.extrude(bs_, zb, M['birch'], M['ply'], bevel=.14, O=(0, Y_END, 0), U=(1, 0, 0), W=(0, 1, 0))]
    k.append(g.lathe((0, Y_END, .05), (0, 0, 1), [(0, 0), (1.66, 0)], M['felt'], 32))
    for sy in (-1, 1): k.append(g.lathe((-R_BALL - .12 - .45, Y_END + sy * 1.75, zb), (0, 0, 1), [(.52, 0), (.52, 4.3), (.42, 4.6), (0, 4.7)], M['brass'], 20))
    # 「！」の軸を支える柱（うしろ側）
    k += [b((BANG_P[0], Y_END + 3.6, 5.0), (2.2, .9, 10.0), rr=.12, grain='z'), g.lathe((BANG_P[0], Y_END + 3.1, BANG_P[2]), (0, -1, 0), [(0, 0), (.85, 0), (.85, .5), (.0, .5)], M['steel'], 22)]
    add('base', g.merge(k), 5.)

def axle_span(k):
    d = LANES[k]['dir']; return (PLATE_X * d - d * (PLATE_W / 2 + 2.4), paddle_x(k, ADJ) + d * 3.0)

def hook_shape():
    """「？」の上の部分。線の太さは玉の直径に合わせる"""
    zc, R = 159.4, 8.1; a = np.radians(np.linspace(172, -38, 60)); P = np.stack([R * np.cos(a), zc + R * np.sin(a)], 1); e = P[-1]; d = np.array([np.sin(a[-1]), -np.cos(a[-1])]); q = np.array([0, 146.3]); t = np.linspace(0, 1, 40)[1:, None]; c1 = e + d * 4.2; c2 = q + np.array([0, 5.2]); B = (1 - t) ** 3 * e + 3 * (1 - t) ** 2 * t * c1 + 3 * (1 - t) * t ** 2 * c2 + t ** 3 * q; return LineString(np.vstack([P, B])).buffer(2.35, quad_segs=16)
def bang_shape():
    """「！」の棒（下すぼみ、角は丸い）"""
    z0, z1 = BANG_SPAN; a, b_ = 1.35, 2.15; return unary_union([Polygon([(-a, z0 + a), (a, z0 + a), (b_, z1 - b_), (-b_, z1 - b_)]), Point(0, z0 + a).buffer(a, quad_segs=16), Point(0, z1 - b_).buffer(b_, quad_segs=20)]).buffer(.35, quad_segs=10)

def build_dynamic(S):
    """動く物の形（置き場所はコマごとに行列で決める）"""
    r, M, D = S.r, S.M, S.dyn; put = lambda n, m: D.__setitem__(n, r.mesh(m))
    put('hook', g.extrude(hook_shape(), 3.4, M['ink'], bevel=1.0, bs=9, O=(0, -2.6, 0)))
    put('caret', g.box((0, 0, 0), (1.0, 2.6, 7.0), rr=.25, mat=M['ink'], bev=3))
    for k in range(3):
        d = LANES[k]['dir']; c = np.array([PLATE_X * d, 0, 0]); T = PLATE_T / 2; lab = LABELS[k]; rr = g.round_rect(PLATE_W, PLATE_H, 1.0)
        fr = g.extrude(rr, T, M['ivory'], M['ivory'], bevel=.12, O=c); bk = g.extrude(rr, T, M[f'lane{k}'], M[f'lane{k}'], bevel=.12, O=c, W=(0, 0, -1)); ms = [fr, bk]
        def face(big, small, mb, ms_, sgn):
            W = (0, 0, sgn); o = c + np.array([0, -T * sgn, 0]); n = unary_union([affinity.translate(tx.shape(big, 6.1, 'MPLUSRounded1c-900', center=False), 0, 0), affinity.translate(tx.shape('%', 3.5, 'MPLUSRounded1c-900', center=False), tx.layout(big, 6.1, 'MPLUSRounded1c-900')[1] + .15, 0)]); n = affinity.translate(n, -(n.bounds[0] + n.bounds[2]) / 2, 0); h = tx.shape(small, 2.25, 'MPLUSRounded1c-800', center=True); return [g.extrude(affinity.translate(n, 0, -3.45), .22, mb, bevel=.05, bs=2, O=o, W=W), g.extrude(affinity.translate(h, 0, 1.85), .16, ms_, bevel=.03, bs=1, O=o, W=W)]
        ms += face(lab[2], 'Opus 5.5', M['gray'], M['gray'], 1) + face(lab[3], 'Opus 5.6', M['white'], M['white'], -1); a0, a1 = axle_span(k); ms.append(g.rod((a0, 0, 0), (a1, 0, 0), .30, M['steel'], 14)); px = paddle_x(k, ADJ); ms.append(g.box((px, PADDLE_L / 2 + .4, 0), (PADDLE_W, PADDLE_L, .5), rr=.15, mat=M['birch'], edge=M['ply'], grain='y')); ms.append(g.box((px, .1, 0), (PADDLE_W * .7, 1.3, 1.0), rr=.2, mat=M['steel'])); put(f'plate{k}', g.merge(ms))
    # 「！」: 立った姿勢で作り、軸を原点にする
    P = BANG_P; sh = affinity.translate(bang_shape(), -P[0], -P[2]); ms = [g.extrude(sh, 3.6, M['orange'], bevel=.9, bs=9, O=(0, 1.7, 0), back=True)]
    arm = unary_union([LineString([(0, 0), (3.0, 3.6)]).buffer(.75), LineString([(0, 0), (3.1, 6.5)]).buffer(.6), Point(0, 0).buffer(1.1)]); ms.append(g.extrude(arm, .5, M['brass'], bevel=.08, O=(0, 2.35, 0)))
    # 踏み板（寝ているとき下を向く = 立った姿勢では左を向く）
    ms.append(g.rod((0, -.6, 0), (0, 3.4, 0), .38, M['steel'], 16)); lay = rot('y', 90)    # 寝た姿勢 → 立った姿勢
    st = g.merge([g.box((.58, 0, -3.1), (.4, 1.7, 4.4), rr=.14, mat=M['brass']), g.rod((.45, .2, -1.4), (0, 2.1, 0), .28, M['brass'], 10)]); st.xf(lay); ms.append(st)
    t = np.linspace(0, 1, 90); th = t * 2 * np.pi * 3.5; rr_ = .5 + 1.15 * t; ms.append(g.tube(np.stack([rr_ * np.cos(th), 0 * t + 2.85, rr_ * np.sin(th)], 1), .09, M['brass'], 8)); put('bang', g.merge(ms))
    # 発射台の先につく針と口金
    put('needle', g.merge([g.extrude(Polygon([(-.16, 0), (.16, 0), (.05, 3.4), (-.05, 3.4)]), .22, M['orange'], bevel=.04, O=(0, 0, 0)), g.box((0, 1.2, -.05), (.5, 5.6, .42), rr=.12, mat=M['steel'])]))
    S.chars = {}

def char(S, ch, size, mat='ink', depth=1.1, font='MPLUSRounded1c-800', bevel=None):
    """1文字の立体（原点 = 字の中心・壁の面）。同じものは使い回す"""
    key = (ch, round(size, 3), mat, depth, font)
    if key not in S.chars:
        G, w = tx.glyph(font, ch); G = affinity.scale(G, size, size, origin=(0, 0)); b = min(size * .030, .22) if bevel is None else bevel; m = g.extrude(affinity.translate(G, -w * size / 2, -.37 * size), depth, S.M[mat], bevel=b, bs=3, O=(0, 0, 0)); S.chars[key] = (S.r.mesh(m), w * size)
    return S.chars[key]

def make(bake='final', tw=1., verbose=True):
    t0 = time.time(); r = Renderer(4); S = Set(r); cache = BUILD + '/tex.npz'
    if not os.path.exists(cache) or os.path.getmtime(cache) < os.path.getmtime(tex.__file__): p, n = tex.plaster(); np.savez(cache, birch=tex.birch(), grain=tex.grain(), ply=tex.ply(), plaster=p, pn=n, felt=tex.felt(), desk=tex.desk(), gobo=tex.gobo(), blue=tex.blue(), skin=tex.skin())
    d = np.load(cache); T = {}
    for n, cm in dict(birch=(102.4, 51.2), grain=(51.2, 25.6), ply=(14, 1.15), plaster=(92, 92), pn=(92, 92), felt=(12, 12), desk=(120, 60), gobo=(1, 1)).items(): T[n] = r.tex(d[n], cm)
    r.blue(d['blue']); r.skin(d['skin'], [srgb(ORANGE), srgb('#F7F1E4'), srgb('#1D1D26')]); S.T = T; m = S.mat; m('wall', base=(1, 1, 1), tex=T['plaster'], nrm=T['pn'], bump=.16, rough=.9, f0=0); m('birch', base=(1, 1, 1), tex=T['birch'], rough=.42, f0=.04); m('ply', base=(1, 1, 1), tex=T['ply'], rough=.6, f0=.03); m('brass', base=srgb('#DDAF62'), metal=1, rough=.20); m('steel', base=srgb('#6E7079'), metal=1, rough=.36)
    m('felt', base=srgb('#3F5A50'), tex=T['felt'], rough=1, f0=0, sheen=.7); m('desk', base=(1, 1, 1), tex=T['desk'], rough=.45, f0=.035); m('ink', base=srgb(INK), rough=.33, f0=.045); m('orange', base=srgb(ORANGE), rough=.28, f0=.045); m('ivory', base=srgb(IVORY), rough=.40, f0=.04); m('gray', base=srgb(GRAY), rough=.4, f0=.04); m('white', base=srgb('#FBF7EF'), rough=.35, f0=.04)
    for k in range(3):
        m(f'lane{k}', base=srgb(LANE_MAIN[k]), rough=.33, f0=.045); a, b = np.array(srgb(LANE_COL[k][0])), np.array(srgb(LANE_COL[k][1]))
        for i in range(NB): m(f'bar{k}{i}', base=tuple(a + (b - a) * (i / (NB - 1))), tex=T['grain'], rough=.20, f0=.05, refl=1)
    m('ball', rough=.05, f0=.05, refl=1, flag=1); m('ghostc', base=(1, 1, 1), rough=.25, f0=.045); m('string', base=srgb('#7A6A52'), rough=.8, f0=0); m('note', base=srgb('#6B5236'), rough=.7, f0=.02)
    build_static(S); ch = []; idx = []
    for i, (n, me, dn) in enumerate(S.stat):
        for q, c in enumerate(me.charts): ch.append((int(np.ceil(c[0] * dn)) + 3, int(np.ceil(c[1] * dn)) + 3)); idx.append((i, q))
    W = 4096; pos, H = g.pack(ch, W); H = (H + 7) // 8 * 8; off = {k: p for k, p in zip(idx, pos)}; S.sid = {}
    for i, (n, me, dn) in enumerate(S.stat): A = me.arrays(); o = np.array([off[i, q] for q in range(len(me.charts))]); S.sid[n] = r.mesh(A, True, A[3] * dn + o[A[4]] + 1.5)
    r.static(W, H); build_dynamic(S)
    if verbose: print('scene', round(time.time() - t0, 1), 's  charts', len(ch), 'atlas', W, H, flush=True)
    return S
