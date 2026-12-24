"""1942年の市街: 区画と通りを引き、無傷(A)と破壊後(B)の2通りの配置を書き出す。地面の色・焼け跡・砲弾孔も塗る。
区画の位置は史跡の実座標（ママエフ・クルガン、駅、工場、サイロなど）に合わせ、間の町並みは当時の様子にならった推定。"""
import sys, os, json; sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.dirname(__file__) + '/../tools')
from terrain import *
import shapely.geometry as sg
from shapely import prepared, STRtree, box as sbox
x0, z0, x1, z1, D, DA = PT[3]; W = OUT
RAIL = [(-6.6, 11.5), (-6.15, 9.8), (-5.55, 8.1), (-4.75, 6.5), (-4.2, 5.55), (-3.3, 4.9), (-2.56, 4.3), (-2.08, 3.66), (-1.745, 3.15), (-1.04, 2.3), (-.25, 1.45), (.45, .85), (.86, .35), (1.02, -.4), (1.22, -1.2), (1.62, -2.1), (2.15, -2.85), (2.85, -3.75), (3.7, -4.85), (4.62, -6.1), (4.95, -7.1), (5.45, -8.4), (6.6, -10.2), (7.2, -11.6), (8.2, -14.2)]
RAIL2 = [(.45, .85), (.75, .98), (1.12, .95), (1.33, .68), (1.27, .42), (1.05, .30), (.86, .35)] # 「ラケット」形の引き込み線
RAILW = [(-4.2, 5.55), (-5.2, 5.0), (-7.0, 4.75), (-10., 4.2), (-13.9, 3.4)]; RAILG = [(-1.95, 3.65), (-2.9, 3.2), (-4.4, 2.6), (-6.2, .9), (-8.6, -1.6), (-11.69, -4.15), (-13.9, -5.6)]
def main():
    r = np.random.default_rng(1942); M = json.load(open(W + '/models.json')); ID = {k: v['id'] for k, v in M.items()}; SZ = {k: (v['max'][0]-v['min'][0], v['max'][2]-v['min'][2]) for k, v in M.items()}
    h = np.load(f'{TMP}/h3.npy'); w = np.load(f'{TMP}/w3.npy'); right = np.load(f'{TMP}/right3.npy'); land = np.load(f'{TMP}/land3.npy'); gz, gx = np.gradient(nd.gaussian_filter(h, 2), D); slope = np.hypot(gx, gz)
    def S(a, x, z): return bilinear(a, (np.asarray(x) - x0) / D, (np.asarray(z) - z0) / D)
    jz = lambda z: int((z - z0) / D); bank = np.array([x0 + D * np.where((w[j] > .5) & (np.arange(w.shape[1]) * D + x0 > -7000))[0][:1].sum() for j in range(w.shape[0])]); bz = z0 + D * np.arange(w.shape[0]); bank = nd.median_filter(bank, 25)
    def bx(z): return np.interp(z, bz, bank) # 右岸の水際
    def ang(z): return math.atan2(300., -(bx(z - 150) - bx(z + 150))) # 川に沿う向き
    print('bank', {k: round(float(bx(k*1000)/1000), 2) for k in range(-14, 16, 1)})
    tr_ = np.random.default_rng(77); A, B = [], []; occ = []; road = []; lots = []; burnp = []; rail = sg.MultiLineString([[(a*1000, b*1000) for a, b in q] for q in (RAIL, RAIL2, RAILW, RAILG)]); railb = prepared.prep(rail.buffer(26)); rav = prepared.prep(sg.MultiPolygon([p for k in RAV for p in [sg.LineString(np.array(RAV[k][0]) * 1000).buffer(RAV[k][2] * .8)]]).buffer(0))
    def put(ma, mb, x, z, yaw, sc=1., tint=0x3f808080, burn=.55, sink=.3, both=True, snow=1.):
        y = float(S(h, x, z)) - (x*x + z*z) / 2 / 6371000.; s = float(r.random() * 100); base = [x, y - sink, z, yaw, sc, sc, sc]; nm = ma or mb; q = 1. if nm in ('rail', 'pier') else tr_.uniform(.90, 1.06); wm = 0. if nm == 'rail' else tr_.normal() * .013; t = float(np.uint32(0x3f000000 | int(np.clip(((tint >> 16) & 255) * q * (1 - wm), 0, 255)) << 16 | int(np.clip(((tint >> 8) & 255) * q, 0, 255)) << 8 | int(np.clip((tint & 255) * q * (1 + wm), 0, 255))).view(np.float32))
        if ma: A.append(base + [ID[ma], t, 0, s, snow, 0, 0, 0, 0])
        if mb: B.append(base + [ID[mb], t, 0, s, snow, burn, 0, 0, 0])
    tree_occ = []
    def free(x, z, l, wd, yaw, big=True):
        if rav.contains(sg.Point(x, z)) or railb.contains(sg.Point(x, z)): return None
        c, s = math.cos(yaw), math.sin(yaw); p = sg.Polygon([(x + a*c*l/2 + b*s*wd/2, z - a*s*l/2 + b*c*wd/2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]); q = np.array(p.exterior.coords)[:4]
        if S(land, q[:, 0], q[:, 1]).min() < (55 if big else 48) or S(slope, x, z) > (.16 if big else .30): return None
        return p
    G = {} # 重なり判定（100m升）
    def hit(p, m=2.):
        a, b, c, d = p.bounds; ks = [(i, j) for i in range(int(a//100), int(c//100)+1) for j in range(int(b//100), int(d//100)+1)]; q = p.buffer(m)
        if any(q.intersects(o) for k in ks for o in G.get(k, ())): return True
        for k in ks: G.setdefault(k, []).append(p)
        return False
    def place(ma, mb, x, z, yaw, big=True, m=2., **k):
        l, wd = SZ[ma]; p = free(x, z, l, wd, yaw, big)
        if p is None or hit(p, m): return False
        occ.append(p); put(ma, mb, x, z, yaw, **k); return True
    P = lambda *q: sg.Polygon([(a*1000, b*1000) for a, b in q])
    # ---- 目印の建物 ----
    for ma, mb, x, z, yaw in [('stat', 'statr', -1.80, 3.34, ang(3300)), ('univ', 'univr', -1.40, 3.73, ang(3700)+math.pi), ('elev', 'elevr', -4.02, 6.05, ang(6000)), ('mill', 'millr', -.30, 2.97, ang(2950)), ('pavl', 'pavlr', -.44, 2.90, ang(2900)+.05), ('wtank', 'wtank', -.10, .12, 0), ('wtank', 'wtank', -.13, .19, 0)]: put(ma, mb, x*1000, z*1000, yaw, burn=.45, sink=.6); l, wd = SZ[ma]; occ.append(sg.Point(x*1000, z*1000).buffer(max(l, wd)*.55)); hit(occ[-1], 0)
    sq = sg.Point(-1560, 3830).buffer(85); hit(sq, 0); sq2 = sg.Point(-520, 2975).buffer(62); hit(sq2, 0)
    # ---- 工場 ----
    def plant(poly, yaw, spec, stacks, gap=16):
        c, s = math.cos(yaw), math.sin(yaw); cx, cz = poly.centroid.x, poly.centroid.y; pp = prepared.prep(poly.buffer(-10)); v = -1100
        while v < 1100:
            u = -1400; k = spec[r.integers(len(spec))]; row = SZ[f'hall{k}'][1]
            while u < 1400:
                k2 = spec[r.integers(len(spec))]; l, wd = SZ[f'hall{k2}']; X = cx + (u+l/2)*c + (v+row/2)*s; Z = cz - (u+l/2)*s + (v+row/2)*c
                if pp.contains(sg.Point(X, Z)) and r.random() < .93:
                    if place(f'hall{k2}', f'hallr{k2}', X, Z, yaw + (math.pi if r.random() < .5 else 0), burn=.6, sink=.5): burnp.append((X, Z, l*.6))
                    if r.random() < stacks: 
                        q = r.integers(3); X2 = X - l*.5*c - 9*c; Z2 = Z + l*.5*s + 9*s; put(f'stack{q}', f'stackr{q}' if r.random() < .55 else f'stack{q}', X2, Z2, 0, burn=.5)
                u += l + gap + r.uniform(0, 14)
            v += row + gap + r.uniform(0, 10); 
        road.append((sg.LineString(poly.exterior.coords), 7, .8))
    b = lambda z, d=.10: (bx(z*1000)/1000 - d, z); F = {}
    F['tractor'] = P((4.95, -5.75), b(-5.85, .30), b(-7.75, .34), (5.25, -7.65), (4.92, -6.6)); F['barrik'] = P((3.12, -3.62), b(-3.35, .28), b(-4.85, .30), (4.02, -4.95)); F['redoct'] = P((1.50, -1.15), b(-1.05, .22), b(-2.95, .24), (2.42, -3.02), (1.82, -2.1)); F['lazur'] = P((.66, .86), (1.1, .84), (1.2, .55), (.92, .47)); F['meat'] = P((1.2, .2), (1.5, .2), (1.62, -.3), (1.18, -.32)); F['south'] = P((-3.9, 6.25), b(6.2, .12), b(6.9, .12), (-4.55, 7.0))
    plant(F['tractor'], ang(-6700), [0, 0, 1, 2, 3], .22); plant(F['barrik'], ang(-4100), [0, 1, 1, 3, 2], .22); plant(F['redoct'], ang(-2000), [2, 2, 0, 1], .45); plant(F['lazur'], ang(700), [1, 3], .3); plant(F['meat'], ang(0), [3, 1], .3); plant(F['south'], ang(6600), [3, 1, 3], .25)
    for i in range(10): X, Z = 2050 + 24*i*math.cos(ang(-2000)), -1960 - 24*i*math.sin(ang(-2000)); put('stack0', 'stack0' if i % 3 else 'stackr0', X, Z, 0, burn=.4) # 平炉の煙突列
    for zc, n in ((-.05, 7), (-.55, 6), (4.95, 6)): # 川岸の石油タンク
        for i in range(n): z = zc*1000 + (i//2)*34; x = bx(z) - 95 - (i % 2)*32; put('oil', 'oilb', x, z, 0, burn=.9); hit(sg.Point(x, z).buffer(14), 0); burnp.append((x, z, 40))
    # ---- 町割り ----
    def small(ma, mb, x, z, yaw, lim=40, **k):
        if x0+40 < x < x1-40 and z0+40 < z < z1-40 and S(land, x, z) > lim: put(ma, mb, x, z, yaw, **k)
    def wood_lot(u, v, sd, T, Y, bad): # 木造の家の柵と物置
        y = Y(u, v); f = lambda k: f'fence{r.integers(3)}' if r.random() < k else None
        for du, dv, a in ((0, sd*7.6, 0), (-9.6, -sd*4, math.pi/2), (0, -sd*20, 0)):
            if r.random() < .8: small(f(1), f(.30), *T(u + du, v + dv), y + a, sink=.1, burn=.6)
        if r.random() < .6: k = r.integers(2); small(f'shed{k}', f'shed{k}' if bad > .8 else (f'deb{r.integers(3)}' if r.random() < .6 else None), *T(u + r.uniform(-6, 6), v - sd*r.uniform(11, 17)), y, sink=.1)
    def district(poly, yaw, kind, bu, bv, st=14., dens=1.):
        c, s = math.cos(yaw), math.sin(yaw); cx, cz = poly.centroid.x, poly.centroid.y; pp = prepared.prep(poly); R = max(poly.bounds[2]-poly.bounds[0], poly.bounds[3]-poly.bounds[1])*.75; nu, nv = int(R/bu)+1, int(R/bv)+1; T0 = lambda u, v: (cx + u*c + v*s, cz - u*s + v*c); wa = {'dense': .30, 'settle': .55}.get(kind, 1.25)
        def T(u, v): X, Z = T0(u, v); return X + wa*(12*np.sin(X/170 + 1.3*np.sin(Z/210)) + 6*np.sin(Z/95 + 2)), Z + wa*(12*np.sin(Z/180 + 1.1*np.sin(X/230 + 1)) + 6*np.sin(X/105 + 4)) # 通りをゆるく曲げる
        def Y(u, v): a, b_ = T(u-6, v), T(u+6, v); return math.atan2(-(b_[1]-a[1]), b_[0]-a[0])
        RR = np.linspace(-R, R, 90); w_ = 9. if kind in ('dense', 'settle') else 6.
        for i in range(-nu, nu+1): g = sg.LineString([T(i*bu-bu/2, q) for q in RR]).intersection(poly); (not g.is_empty) and road.append((g, w_, .8 if kind != 'wood' else .5))
        for j in range(-nv, nv+1): g = sg.LineString([T(q, j*bv-bv/2) for q in RR]).intersection(poly); (not g.is_empty) and road.append((g, w_, .8 if kind != 'wood' else .5))
        for i in range(-nu, nu+1):
            for j in range(-nv, nv+1):
                X, Z = T(i*bu, j*bv)
                if not pp.contains(sg.Point(X, Z)): continue
                U, V = bu/2 - st/2, bv/2 - st/2; f = float(S(slope, X, Z))
                if kind == 'dense':
                    if r.random() < .05: continue
                    for side in range(4): # 通りに面して並べる
                        L = U if side % 2 == 0 else V; t = -L; 
                        while t < L - 8:
                            k = r.choice([0, 1, 2, 3, 4, 5, 6, 7], p=[.16, .15, .15, .14, .12, .09, .10, .09]); l, wd = SZ[f'apt{k}']
                            if t + l > L + 2: k = [3, 4, 7][r.integers(3)]; l, wd = SZ[f'apt{k}']
                            if t + l > L + 3: break
                            a = t + l/2; q = (a, -V + wd/2) if side == 0 else (U - wd/2, a) if side == 1 else (-a, V - wd/2) if side == 2 else (-U + wd/2, -a); XX, ZZ = T(i*bu + q[0], j*bv + q[1])
                            if r.random() < .90*dens and pp.contains(sg.Point(XX, ZZ)): place(f'apt{k}', f'ruin{k}', XX, ZZ, Y(i*bu + q[0], j*bv + q[1]) + [math.pi, math.pi/2, 0, -math.pi/2][side], burn=r.uniform(.35, .85), sink=.4) and burnp.append((XX, ZZ, l*.6))
                            t += l + r.uniform(2, 12)
                    for _ in range(3): q = T(i*bu + r.uniform(-.5, .5)*U, j*bv + r.uniform(-.5, .5)*V); place('hut%d' % r.integers(6), 'hutb%d' % r.integers(6), *q, yaw, False) if r.random() < .5 else tree_occ.append((*q, 1))
                    for _ in range(16): tree_occ.append((*T(i*bu + r.uniform(-1, 1)*U*1.08, j*bv + r.choice([-1, 1])*V*1.10), 1))
                elif kind == 'settle':
                    n = max(1, int(2*V/34))
                    for q in range(n):
                        k = r.choice([0, 1, 2, 3, 6, 4]); XX, ZZ = T(i*bu + r.uniform(-4, 4), j*bv - V + (q+.5)*2*V/n)
                        if r.random() < .92*dens: place(f'apt{k}', f'ruin{k}', XX, ZZ, Y(i*bu, j*bv) + (math.pi if r.random() < .5 else 0), burn=r.uniform(.3, .8), sink=.4) and burnp.append((XX, ZZ, 22))
                        [tree_occ.append((*T(i*bu + r.uniform(-1, 1)*U, j*bv - V + (q + r.uniform(-.5, .5))*2*V/n), 1)) for _ in range(4)]
                else:
                    n = max(1, int(2*U/21))
                    for sd in (-1, 1):
                        for q in range(n):
                            if r.random() > .92*dens: continue
                            u, v = -U + (q+.5)*2*U/n + r.uniform(-4, 4), sd*(V - 8.5 + r.uniform(-5, 2)); XX, ZZ = T(i*bu + u, j*bv + v); k = r.integers(6); bad = r.random(); ok = place(f'hut{k}', f'hutb{k}' if bad < .80 else f'hut{k}', XX, ZZ, (yy := Y(i*bu + u, j*bv + v)) + (0 if sd > 0 else math.pi) + r.normal()*.07 + (math.pi/2 if r.random() < .25 else 0), False, 1., sc=r.uniform(.9, 1.15), burn=.9 if bad < .8 else .25, sink=.25)
                            if ok: burnp.append((XX, ZZ, 9)); q2 = T(i*bu + u + r.uniform(-7, 7), j*bv + v - sd*r.uniform(10, 20)); lots.append((*q2, yy)); wood_lot(i*bu + u, j*bv + v, sd, T, Y, bad); [tree_occ.append((*T(i*bu + u + r.uniform(-10, 10), j*bv + v - sd*r.uniform(5, 24)), 2 if r.random() < .5 else 0)) for _ in range(int(r.integers(1, 4)))]
    Dn = lambda k, poly, zc, *a, **kw: district(poly, ang(zc*1000), k, *a, **kw)
    Dn('dense', P((-2.42, 4.02), b(4.88, .13), b(4.2, .10), b(3.4, .10), b(2.6, .10), b(1.95, .12), (-.12, 1.72), (-.92, 2.45), (-1.52, 3.25), (-1.95, 3.8)), 3.3, 150, 118)
    Dn('settle', P((-2.25, 3.55), (-1.75, 2.95), (-1.05, 2.1), (-1.6, 1.75), (-2.6, 2.7), (-2.75, 3.3)), 3.0, 120, 130, dens=.8); Dn('wood', P((-2.8, 3.95), (-2.65, 2.8), (-1.5, 1.72), (-.6, 1.62), (-1.7, .75), (-3.2, 1.3), (-4.3, 2.6), (-4.4, 3.5)), 2.5, 150, 64)
    Dn('mixed' if False else 'settle', P((-2.75, 4.75), b(5.25, .14), b(6.1, .14), (-3.55, 5.95), (-3.9, 5.5)), 5.5, 110, 120, dens=.85); Dn('wood', P((-4.35, 5.7), (-2.9, 4.75), (-4.6, 4.1), (-6.4, 3.9), (-6.6, 5.6), (-5.4, 6.9)), 5.3, 160, 62); Dn('wood', P((-4.6, 6.7), b(7.05, .14), b(8.7, .14), (-6.35, 8.9), (-6.7, 7.4)), 7.7, 160, 62); Dn('wood', P(b(8.95, .16), b(10.9, .16), (-7.3, 10.9), (-7.0, 9.2)), 9.9, 160, 64); Dn('wood', P(b(11.6, .2), b(14.6, .2), (-7.7, 14.6), (-7.5, 11.8)), 13, 160, 64, dens=.9); Dn('settle', P(b(12.6, .22), b(13.9, .22), (-6.6, 13.9), (-6.5, 12.6)), 13.2, 110, 100, dens=.8)
    Dn('wood', P((-4.75, 5.95), (-4.32, 5.85), (-4.30, 7.05), (-5.0, 7.2)), 6.4, 120, 58); Dn('wood', P((-3.72, 6.10), (-3.05, 6.15), (-3.45, 7.35), (-4.0, 7.25)), 6.6, 120, 58); Dn('settle', P((-3.72, 5.62), (-3.2, 5.55), (-3.12, 6.02), (-3.70, 6.0)), 5.8, 90, 100, dens=.7)
    Dn('wood', P((.05, 1.35), b(1.35, .16), b(1.05, .16), (.55, 1.08)), 1.2, 110, 56); Dn('wood', P((.95, -.95), (1.35, -1.9), (.55, -2.6), (-.9, -2.35), (-.6, -1.75), (.2, -1.45)), -1.8, 150, 62); Dn('settle', P((1.38, -1.75), (2.0, -2.85), (1.35, -3.35), (.62, -2.35)), -2.5, 100, 120)
    Dn('settle', P((2.15, -3.0), (3.0, -4.0), (2.25, -4.75), (1.4, -3.55)), -3.8, 100, 120); Dn('wood', P((.55, -2.6), (1.35, -3.45), (2.3, -4.8), (1.3, -5.6), (-.2, -4.2), (-.6, -3.0)), -3.9, 150, 62); Dn('settle', P((3.65, -5.1), (4.7, -6.35), (4.75, -7.3), (3.35, -7.25), (2.95, -5.9)), -6.2, 105, 125); Dn('wood', P((2.9, -5.2), (3.45, -5.1), (2.85, -6.0), (3.2, -7.3), (2.1, -7.2), (1.6, -5.9)), -6.2, 150, 62); Dn('settle', P(b(-5.1, .22), b(-5.7, .25), (4.75, -5.6), (4.2, -5.0)), -5.4, 95, 110, dens=.8)
    Dn('wood', P((5.35, -8.75), b(-8.75, .3), b(-10.2, .35), (6.2, -10.3), (4.4, -9.6), (4.6, -8.9)), -9.4, 150, 64); Dn('settle', P((5.6, -8.65), (6.4, -8.65), (6.6, -9.2), (5.8, -9.3)), -9, 90, 90, dens=.75); Dn('wood', P(b(-10.75, .3), b(-11.7, .3), (6.9, -11.7), (7.0, -10.8)), -11.2, 140, 64)
    for xc, zc, rx in ((2.35, 4.25, .75), (4.2, 1.1, .35), (6.6, -1.2, .35), (9.6, -8.6, .5), (3.2, 9.2, .4)): district(sg.Polygon([(xc*1000 + math.cos(q)*rx*1000*(.62 + .30*math.sin(q*2 + xc*9) + .22*math.sin(q*3 + zc*7) + .10*math.sin(q*7 + 1))*1.25, zc*1000 + math.sin(q)*rx*1000*(.62 + .30*math.sin(q*2 + xc*9) + .22*math.sin(q*3 + zc*7) + .10*math.sin(q*7 + 1))*.9) for q in np.linspace(0, 6.2, 60)]).buffer(0), .4 + xc, 'wood', 150, 84, dens=.55) # 東岸の集落
    # ---- 線路・駅・貨車 ----
    def along(P, st, off=0.): 
        q = np.array(P, float)*1000; q = np.array(sg.LineString(q).segmentize(40).coords); 
        for _ in range(3): q[1:-1] = (q[:-2] + 2*q[1:-1] + q[2:])/4
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; o = []
        for d in np.arange(st/2, L[-1], st): X = np.interp(d, L, q[:, 0]); Z = np.interp(d, L, q[:, 1]); X2 = np.interp(d+3, L, q[:, 0]); Z2 = np.interp(d+3, L, q[:, 1]); a = math.atan2(-(Z2-Z), X2-X); o.append((X + math.sin(a)*off, Z + math.cos(a)*off, a))
        return o
    def rails(P, off, near=None, hw=0, wag=0.):
        for X, Z, a in along(P, 25, off):
            if near and math.hypot(X - near[0]*1000, Z - near[1]*1000) > hw: continue
            e = [float(S(h, X + math.cos(a)*k, Z - math.sin(a)*k)) for k in (-12, 12)]; tl = math.atan2(e[1]-e[0], 24)
            if S(land, X, Z) < 20: continue
            for Q in (A, B): put('rail' if Q is A else None, 'rail' if Q is B else None, X, Z, a, sink=.05, burn=.2); Q[-1][13] = tl
            if wag and r.random() < wag:
                n = int(r.integers(1, 3)); [put(['wag', 'wagg'][r.integers(2)], ['wagb', 'wagb', 'wag'][r.integers(3)], X + math.cos(a)*(k*8.4-4), Z - math.sin(a)*(k*8.4-4), a, sink=-.42, burn=.6) for k in range(n)]
    for P_, o in ((RAIL, (0, 4.6)), (RAIL2, (0,)), (RAILW, (0,)), (RAILG, (0,))): [rails(P_, q) for q in o]
    [rails(RAIL, q, (-1.95, 3.45), 430 - 9*abs(q), .40) for q in (-19.2, -14.4, -9.6, -4.8, 9.4, 14.2)]; SIDE = [(-4.36, 5.45), (-4.12, 5.82), (-4.095, 6.28), (-4.30, 6.80), (-4.95, 7.4)]; [rails(SIDE, q, (-4.1, 6.05), 620, .5) for q in (0, 4.8, 9.6)]
    for c_, wd_, n in ( ((-4.45, 6.0), 520, 6), ((1.42, -1.65), 380, 4), ((2.6, -3.42), 380, 4), ((4.75, -6.5), 420, 5)): [rails(RAIL, 9.2 + 4.8*k, c_, wd_ - 26*k, .42) for k in range(n)] # 操車場
    for x, z, a in along([(-2.05, 3.62), (-1.85, 3.32)], 999): put('loco', 'loco', x + 3, z, a, sink=-.4, burn=.8)
    # ---- 電柱・路面電車・小物 ----
    for g, wd_, v_ in road:
        for q in ([g] if g.geom_type == 'LineString' else [e for e in getattr(g, 'geoms', []) if e.geom_type == 'LineString']):
            if q.length < 60 or wd_ < 6: continue
            for d in np.arange(20, q.length, 46.): a, b_ = q.interpolate(d), q.interpolate(min(d+3, q.length)); y = math.atan2(-(b_.y-a.y), b_.x-a.x); small('pole', 'pole' if r.random() < .5 else None, a.x + math.sin(y)*(wd_/2+1.2), a.y + math.cos(y)*(wd_/2+1.2), y, sink=.1, burn=.5)
    for zc in (3.1, 3.5, 4.0, 4.4): x = bx(zc*1000) - 330 - 40*r.random(); put('tram', 'tramb', x, zc*1000, ang(zc*1000), sink=0, burn=.8)
    for zc in (2.35, 3.05, 3.65, 4.3, -2.3, -4.2, -6.4, 1.5): a = ang(zc*1000) + math.pi/2; put('pier', 'pier' if r.random() < .5 else None, bx(zc*1000) + 12, zc*1000, a, sink=-.0 + (float(S(h, bx(zc*1000)+12, zc*1000)) + 9.6 - .2), burn=.3); put('barge', 'barge', bx(zc*1000) + 46, zc*1000 + 60, ang(zc*1000) + .08, sink=float(S(h, bx(zc*1000)+46, zc*1000+60)) + 9.5, burn=.8); B[-1][13] = .05; B[-1][14] = .16; B[-1][1] -= .8
    # ---- 破壊後だけの物: がれき・壁の残り・塹壕・車両の残骸 ----
    for p in list(occ):
        l_ = p.length/2
        if p.area < 160 or p.centroid.y > 1e9: continue
        c = p.centroid; 
        for _ in range(1 + (l_ > 45) + (l_ > 70)):
            a = r.uniform(0, 6.28); q = p.exterior.interpolate(r.random(), normalized=True); ex, ez = q.x + (q.x-c.x)*.12, q.y + (q.y-c.y)*.12; k = r.integers(4); small(None, f'rub{k}', ex, ez, a, sink=.25, burn=.35)
        for _ in range(2): q = p.exterior.interpolate(r.random(), normalized=True); small(None, f'deb{r.integers(3)}', q.x + (q.x-c.x)*r.uniform(.2, .7), q.y + (q.y-c.y)*r.uniform(.2, .7), r.uniform(0, 6), sink=.05, burn=.4)
        if r.random() < .30: q = p.exterior.interpolate(r.random(), normalized=True); small(None, f'wallf{r.integers(5)}', q.x + (q.x-c.x)*.5, q.y + (q.y-c.y)*.5, r.uniform(0, 6), sink=.3, burn=.5)
    FR = [(.0, .0, .55, 90), (2.3, -2.1, .6, 46), (3.3, -4.0, .6, 46), (5.2, -6.6, .7, 56), (-.8, 3.1, .9, 60), (-3.9, 6.0, .6, 44), (6, -9, .7, 40), (-5.5, 9.5, .8, 30), (1.0, -1.0, .6, 30)]
    for cx, cz, R_, n in FR:
        for _ in range(n): X, Z = cx*1000 + r.normal()*R_*700, cz*1000 + r.normal()*R_*700; k = r.random(); (k < .30 and not any(sg.Point(X, Z).distance(q) < 14 for q in G.get((int(X//100), int(Z//100)), ()))) and small(None, f'trench{r.integers(3)}', X, Z, r.uniform(0, 3.14), sink=.12, burn=.1); .30 <= k < .55 and small(None, 'wtankp' if r.random() < .5 else 'wtruck', X, Z, r.uniform(0, 6), sink=.1, burn=.9); k >= .55 and small(None, f'deb{r.integers(3)}', X, Z, r.uniform(0, 6), sink=.05, burn=.5)
    # 見せ場のまわりの小物（サイロ・駅・丘のふもと）
    sl_ = sg.LineString(np.array(SIDE)*1000); r3 = np.random.default_rng(909); rl_ = sg.LineString(np.array(RAIL)*1000)
    for cx, cz, R0, R1, n in ((-4020, 6050, 52, 420, 150), (-1800, 3340, 78, 330, 90), (-120, 150, 180, 900, 90)):
        for _ in range(n):
            q = r3.uniform(0, 6.283); R_ = R0 + (R1 - R0)*r3.random()**1.25; X, Z = cx + math.cos(q)*R_, cz + math.sin(q)*R_; pt = sg.Point(X, Z); k = r3.random(); yw = r3.uniform(0, 6.28)
            if sl_.distance(pt) < 16 or rl_.distance(pt) < 30 or any(pt.distance(g_) < 9 for g_ in G.get((int(X//100), int(Z//100)), ())): continue
            hill = cz == 150; small(*((f'shed{r3.integers(2)}',)*2 if k < .16 and not hill else (f'bush{r3.integers(3)}', f'treeb{r3.integers(3)}') if k < .34 else (f'fence{r3.integers(3)}', f'fence{r3.integers(3)}') if k < .50 and not hill else (None, f'trench{r3.integers(3)}') if k < .68 else (None, ['wtruck', 'wtankp', 'wtruck'][r3.integers(3)]) if k < .78 else (None, f'deb{r3.integers(3)}') if k < .92 else (None, f'rub{r3.integers(4)}')), X, Z, yw, sink=.12, burn=.6)
    for zc in (2.2, 2.7, 3.2, 3.8, 4.5): [small(None, 'hog', bx(zc*1000) - 60 + r.uniform(-8, 8), zc*1000 + k*4 - 20, r.uniform(0, 6), sink=.05) for k in range(10)]
    # ---- 並木・林 ----
    for q in tree_occ:
        x, z, k = q
        if x0+50 < x < x1-50 and z0+50 < z < z1-50 and S(land, x, z) > 35 and not railb.contains(sg.Point(x, z)): put(f'tree{r.integers(3)}' if k < 2 else f'bush{r.integers(3)}', (f'treeb{r.integers(3)}' if r.random() < .6 else None) if k < 2 else None, x, z, r.uniform(0, 6), sc=r.uniform(.7, 1.15), sink=.2, burn=.5)
    alb = np.load(f'{TMP}/alb3.npy').astype(np.float32)
    # 外側の地形と色を合わせる: 広い範囲の明るさをそろえ、縁では外側の色へなめらかにつなぐ
    a2 = np.load(f'{TMP}/alb2.npy').astype(np.float32); XA, ZA = coords(3, DA); o2 = bilinear(a2, (XA - PT[2][0]) / PT[2][5], (ZA - PT[2][1]) / PT[2][5]).astype(np.float32); del a2; ew = np.minimum(np.minimum(XA - x0, x1 - XA), np.minimum(ZA - z0, z1 - ZA)); te = smooth(0, 1500, ew).astype(np.float32)[..., None]; del XA, ZA
    ml = lambda q: np.stack([blur(q[..., k], 330) for k in range(3)], -1); rt_ = np.clip(ml(o2) / (ml(alb) + 1e-4), .45, 1.7) ** .85; alb = alb * rt_; alb = o2 * (1 - te) + alb * te; del o2, rt_, ew
    n = 60000; X = r.uniform(x0+100, x1-100, n); Z = r.uniform(z0+100, z1-100, n); a = bilinear(alb, (X-x0)/DA, (Z-z0)/DA); g = a[:, 1] / (a.sum(1) + 1e-4); L = lum(a); east = (S(right.astype(np.float32), X, Z) < .5) & (S(land, X, Z) > 30); p = np.clip((g - .385) * 26, 0, 1) * np.clip((.115 - L) * 22, 0, 1); ok = east & (r.random(n) < p * 1.3 + .015); p2 = (S(right.astype(np.float32), X, Z) > .5) & (S(nd.gaussian_filter(h, 12) - h, X, Z) > 2.2) & (S(land, X, Z) > 40); ok |= p2 & (r.random(n) < .5)
    for x, z, e in zip(X[ok], Z[ok], east[ok]):
        k = r.integers(3); s = r.uniform(.8, 1.7) if e else r.uniform(.5, .9); put(f'tree{k}' if r.random() < .75 else f'bush{k}', f'treeb{k}' if r.random() < .75 else f'bush{k}', x, z, r.uniform(0, 6), sc=s, sink=.3, burn=0)
    print('A', len(A), 'B', len(B), 'buildings', len(occ), 'roads', len(road))
    PK = PackW(OUT); PK.put('set.A', np.array(A, np.float32)); PK.put('set.B', np.array(B, np.float32))
    # ---- 地面 ----
    from PIL import Image, ImageDraw
    H2, W2 = alb.shape[:2]; SS = 2; im = Image.new('L', (W2*SS, H2*SS)); dr = ImageDraw.Draw(im); t = lambda c: [((x-x0)/DA*SS, (z-z0)/DA*SS) for x, z in c]
    def lines(g): return [g] if g.geom_type == 'LineString' else [q for q in getattr(g, 'geoms', []) if q.geom_type == 'LineString']
    for g, wd, v in road: [dr.line(t(q.coords), fill=int(v*255), width=max(2, round(wd/DA*SS))) for q in lines(g)]
    ro = np.asarray(im.resize((W2, H2), Image.BOX), np.float32) / 255; im = Image.new('L', (W2*SS, H2*SS)); dr = ImageDraw.Draw(im); [dr.line(t(np.array(q)*1000), fill=255, width=6) for q in (RAIL, RAIL2, RAILW, RAILG)]; ra = np.asarray(im.resize((W2, H2), Image.BOX), np.float32) / 255; country = Image.new('L', (W2, H2)); dr = ImageDraw.Draw(country)
    for q in ([(-1.9, 1.3), (-4.8, -1.4), (-8.2, -3.2), (-13.9, -4.6)], [(-3.2, 3.1), (-6.4, 2.2), (-10, 1.6), (-13.9, 1.1)], [(-5.4, 6.9), (-8, 7.6), (-13.9, 8.9)], [(3.0, -7.3), (1.2, -9.8), (-1, -13.9)], [(-7.3, 10.5), (-10, 11.8), (-13.9, 13.4)], [(2.4, 4.3), (5.5, 5.5), (9.8, 5.2), (12.3, 6.6)], [(2.4, 4.3), (6, 8.2), (8, 14)]): dr.line(t(np.array(q)*1000/1.) if False else [((a*1000-x0)/DA, (b_*1000-z0)/DA) for a, b_ in q], fill=170, width=2)
    ro = np.maximum(ro, blur(np.asarray(country, np.float32)/255, .7)); im = Image.new('L', (W2, H2)); dr = ImageDraw.Draw(im)
    for x, z, y in lots: c, s = math.cos(y)*9, math.sin(y)*9; q = [(x+a*c+b_*s*1.2, z-a*s+b_*c*1.2) for a, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; dr.polygon(t2 := [((a-x0)/DA, (b_-z0)/DA) for a, b_ in q], fill=int(r.uniform(120, 255)))
    lo = np.asarray(im, np.float32) / 255; im = Image.new('L', (W2//2, H2//2)); dr = ImageDraw.Draw(im); [dr.ellipse([(p.centroid.x-x0-70)/DA/2, (p.centroid.y-z0-70)/DA/2, (p.centroid.x-x0+70)/DA/2, (p.centroid.y-z0+70)/DA/2], fill=255) for p in occ]; bu = np.asarray(im.resize((W2, H2), Image.BILINEAR), np.float32) / 255; bu = np.clip(blur(bu, 7), 0, 1); wA = blur(np.kron(w > .5, np.ones((2, 2), bool))[:H2, :W2].astype(np.float32), .8); dry = 1 - np.clip(wA * 2, 0, 1); f1 = fbm((H2, W2), 24, 301, 5); f2 = fbm((H2, W2), 90, 302, 5)
    m = lambda a, k: a[..., None] * 1. if k is None else (a * k)[..., None]; earth = np.array([.215, .180, .130], np.float32); garden = np.array([.085, .095, .045], np.float32); dust = np.array([.330, .285, .215], np.float32); c = alb; yard = (np.array([.150, .130, .092], np.float32) * f2[..., None] + np.array([.088, .098, .046], np.float32) * (1 - f2[..., None])); k = m(bu * dry, .90); c = c * (1 - k) + yard * (.62 + .76 * f1[..., None]) * k; k = m(lo * dry, .75); c = c * (1 - k) + garden * (.7 + .7 * f1[..., None]) * k; pv = np.clip((ro - .42) * 4, 0, 1)[..., None]; k = m(np.clip(ro * 1.15, 0, 1) * dry, .88); c = c * (1 - k) + (dust * .80 * (1 - pv) + np.array([.150, .140, .126], np.float32) * (.80 + .40 * f1[..., None]) * pv) * k; stone = m(blur(np.clip((ro - .5) * 3, 0, 1), 9) * 3.2 * dry, None).clip(0, 1) * .72; c = c * (1 - stone * (1 - k)) + np.array([.200, .178, .142], np.float32) * (.72 + .5 * f1[..., None]) * stone * (1 - k); k = m(ra * dry, .8); c = c * (1 - k) + np.array([.13, .115, .10], np.float32) * k
    PK.put('patch3.alb', enc_alb(c, bu)); np.save(f'{TMP}/alb3c.npy', c.astype(np.float16))
    bm = np.zeros((H2, W2), np.float32); im = Image.new('L', (W2, H2)); dr = ImageDraw.Draw(im); [dr.ellipse([(x-x0-q)/DA, (z-z0-q)/DA, (x-x0+q)/DA, (z-z0+q)/DA], fill=255) for x, z, q in burnp]; bm = np.clip(blur(np.asarray(im, np.float32)/255, 2.2) * (.55 + .7 * f1), 0, 1)
    XA, ZA = coords(3, DA); pk = lambda x, z, s: np.exp(-(((XA/1000-x)**2 + (ZA/1000-z)**2) / s**2)); front = np.clip(1.1*pk(.0, .0, 1.1) + .8*pk(2.3, -2.1, 1.3) + .85*pk(3.3, -4.0, 1.3) + .8*pk(5.2, -6.6, 1.4) + .75*pk(-.8, 3.1, 1.5) + .6*pk(-3.9, 6.0, 1.2) + .45*pk(6, -9, 1.3) + .5*pk(-5.5, 9.5, 1.4) + .25*pk(-2, 1, 4) , 0, 1).astype(np.float32); rt = blur(np.kron(right, np.ones((2, 2), bool))[:H2, :W2].astype(np.float32), 2); cr = np.clip(front * (.55 + .8 * f2) * rt + .16 * rt * f2, 0, 1) * dry; tr = np.clip(front * .75 * rt + ro * .9, 0, 1) * dry
    PK.put('patch3.aux0', rgba(0*bm, ro, 0*bm, np.clip(ro*.6, 0, 1))); PK.put('patch3.aux1', rgba(bm * .92, ro * .8, cr, tr)); ash = m(np.clip(bu * 1.4, 0, 1) * dry * (.70 + .30 * f2), .93); c = c * (1 - ash) + (np.array([.195, .172, .144], np.float32) * (.45 + 1.0 * f1[..., None]) * (1 - .42 * (np.clip(ro * 1.4 - .35, 0, 1) * (.55 + .6 * f2))[..., None])) * ash; PK.put('patch3.albB', enc_alb(c * (1 - m(bm, .80)) + np.array([.030, .027, .025], np.float32) * m(bm, .80) + (np.array([.17, .145, .115], np.float32) - c * .6) * m(np.clip(cr * .55, 0, 1), .55) * dry[..., None], bu)); PK.close()
    json.dump({'bank': [[round(float(bx(z))), int(z)] for z in range(-14400, 15201, 100)], 'fires': [[round(x), round(z), round(q, 1)] for x, z, q in burnp]}, open(f'{OUT}/city.json', 'w'))
if __name__ == '__main__': t = time.time(); main(); print(round(time.time()-t, 1), 's')
