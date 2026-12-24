"""スターリングラードの模型: 市街、廃墟、工場、車両、航空機、舟。国籍標識・師団章は入れない。"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__) + '/../tools')
from mesh import *
from bake import PackW
BR = [(140, 98, 80), (152, 110, 90), (124, 90, 76)]; PL = [(196, 182, 152), (208, 196, 176), (186, 168, 140), (178, 150, 112)]; RF = [(98, 88, 80), (90, 98, 92), (114, 88, 74), (106, 106, 104)]; GL = (34, 40, 46); SOOT = (52, 46, 42)
def wall(M, p, q, fh, nf, bays, col, m, keep=None, ruin=False, th=.5, ww=1.25, wh=1.75, sill=.95, y0=0., trim=None, inner=(120, 100, 86), rng=None, door=()):
    """p→q の壁。外側は進行方向の右手。keep(i,j) が 0..1 で残る高さ"""
    p = np.array([p[0], 0, p[1]], float); q = np.array([q[0], 0, q[1]], float); d = q - p; L = np.linalg.norm(d); d /= L; nrm = np.array([-d[2], 0, d[0]]); bw = L / bays; V = []; F = []; C = []; W = []; FW = []; I = []; FI = []
    P = lambda s, y, o=0.: p + d * s + np.array([0, y, 0]) - nrm * o
    def qd(a, b, c, e, tgt, ft): k = len(tgt); tgt += [a, b, c, e]; ft += [[k, k+2, k+1], [k, k+3, k+2]]
    for i in range(bays):
        s0, s1 = i * bw, (i + 1) * bw; w0 = (s0 + s1) / 2 - min(ww, bw * .62) / 2; w1 = s0 + s1 - w0
        for j in range(nf):
            k = 1. if keep is None else keep(i, j)
            if k <= .02: continue
            ya = y0 + j * fh; yb = ya + fh; a, b = ya + sill, ya + sill + wh; b = min(b, yb - .35)
            if (i, j) in door: a = ya + .02
            top = ya + fh * k; full = k >= .98; jag = 0 if full or rng is None else rng.uniform(-.25, .25) * fh; ta, tb = (yb, yb) if full else (max(ya + .1, top + jag), max(ya + .1, top - jag)); hole = min(ta, tb) > b + .15
            for off, T, FT, fl in ((0., V, F, False), (th, I, FI, True)) if ruin else ((0., V, F, False),):
                R = lambda s, y: P(s, y, off); add = (lambda A, B, C_, D: qd(B, A, D, C_, T, FT)) if fl else (lambda A, B, C_, D: qd(A, B, C_, D, T, FT)); lerp = lambda s: ta + (tb - ta) * (s - s0) / (s1 - s0)
                if hole: add(R(s0, ya), R(s1, ya), R(s1, a), R(s0, a)); add(R(s0, a), R(w0, a), R(w0, b), R(s0, b)); add(R(w1, a), R(s1, a), R(s1, b), R(w1, b)); add(R(s0, b), R(s1, b), R(s1, tb), R(s0, ta))
                else: 
                    if min(ta, tb) > a + .1: add(R(s0, ya), R(s1, ya), R(s1, a), R(s0, a)); add(R(s0, a), R(w0, a), R(w0, lerp(w0)), R(s0, ta)); add(R(w1, a), R(s1, a), R(s1, tb), R(w1, lerp(w1)))
                    else: add(R(s0, ya), R(s1, ya), R(s1, tb), R(s0, ta))
            dp = th if ruin else .28; yt = b if hole else min(lerp(w0), lerp(w1), b)
            if yt > a + .1:
                qd(P(w0, a), P(w0, a, dp), P(w0, yt, dp), P(w0, yt), V, F); qd(P(w1, a, dp), P(w1, a), P(w1, yt), P(w1, yt, dp), V, F); qd(P(w0, a), P(w1, a), P(w1, a, dp), P(w0, a, dp), V, F)
                if hole: qd(P(w0, b, dp), P(w1, b, dp), P(w1, b), P(w0, b), V, F)
                if not ruin: qd(P(w0, a, .26), P(w1, a, .26), P(w1, b, .26), P(w0, b, .26), W, FW)
            if ruin and not full: qd(P(s0, ta), P(s1, tb), P(s1, tb, th), P(s0, ta, th), I, FI)
            if ruin and (keep(i-1, j) if i else 0) <= .02: qd(P(s0, ya, th), P(s0, ya), P(s0, ta), P(s0, ta, th), I, FI)
            if ruin and (keep(i+1, j) if i < bays-1 else 0) <= .02: qd(P(s1, ya), P(s1, ya, th), P(s1, tb, th), P(s1, tb), I, FI)
    if V: M.add(V, F, col, m)
    if I: M.add(I, FI, inner, 'brick' if m == 'brick' else 'plaster')
    if W: M.add(W, FW, GL, 'glass')
    if trim is not None: M.box(((p+q)/2 + np.array([0, y0 + nf*fh + .1, 0]) + nrm*.15), (L+.5, .45, .6), trim, 'conc', yaw=-math.atan2(d[2], d[0]))
def roof(M, w, l, y, h, col, hip=True, ov=.6, m='iron'):
    a, b = l/2 + ov, w/2 + ov; r = a - b*.9 if hip else a; v = [[-a, y, -b], [a, y, -b], [a, y, b], [-a, y, b], [-r, y+h, 0], [r, y+h, 0]]; M.add(v, [[0, 4, 1], [1, 4, 5], [2, 5, 3], [3, 5, 4]], col, m); M.add(v, [[0, 3, 4], [1, 5, 2]], col if hip else (150, 130, 112), m if hip else 'plaster'); M.add(np.array(v)[:4] - [0, .06, 0], [[0, 1, 2], [0, 2, 3]], (110, 100, 92))
def apt(w, l, nf, col, m, rc, seed, fh=3.6, pil=False, hip=True):
    M = Mesh(); r = np.random.default_rng(seed); x, z = l/2, w/2; b = max(3, round(l/3.2)); e = max(2, round(w/3.6)); H = nf*fh + .9; M.box((0, .45, 0), (l+.3, .9, w+.3), (128, 120, 112), 'conc'); tr = tuple(min(255, int(c*1.12)) for c in col); dr = {(b//2, 0)}
    wall(M, (-x, z), (x, z), fh, nf, b, col, m, y0=.9, trim=tr, door=dr); wall(M, (x, -z), (-x, -z), fh, nf, b, col, m, y0=.9, trim=tr); wall(M, (x, z), (x, -z), fh, nf, e, col, m, y0=.9, trim=tr); wall(M, (-x, -z), (-x, z), fh, nf, e, col, m, y0=.9, trim=tr); roof(M, w, l, H + .3, min(w*.22, 3.6), rc, hip)
    for k in range(max(2, int(l/14))): M.box((-x + (k+.5)*l/max(2, int(l/14)), H + 2.6, r.uniform(-1.5, 1.5)), (1.1, 2.6, .8), (120, 82, 66), 'brick')
    if pil:
        for k in range(b+1): M.box((-x + k*l/b, .9 + nf*fh/2, z + .12), (.55, nf*fh, .3), tr, 'plaster')
    return M
def rubble(M, w, l, h, seed, col=(122, 104, 90), n=26, res=9):
    r = np.random.default_rng(seed); gx = np.linspace(-l/2, l/2, res*2); gz = np.linspace(-w/2, w/2, res); X, Z = np.meshgrid(gx, gz); e = np.minimum(1 - np.abs(X)/(l/2), 1 - np.abs(Z)/(w/2)); Y = h * np.clip(e*3.2, 0, 1) * (.35 + .75*r.random(X.shape)) + .02; v = np.stack([X, Y, Z], -1).reshape(-1, 3); nx = res*2; f = [[a, a+nx, a+1] for j in range(res-1) for a in range(j*nx, j*nx+nx-1)] + [[a+1, a+nx, a+nx+1] for j in range(res-1) for a in range(j*nx, j*nx+nx-1)]; M.add(v, f, col, 'rubble')
    for _ in range(n): s = r.uniform(.3, 1.5); M.box((r.uniform(-.5, .5)*l*.95, r.uniform(.3, 1.)*h*.7, r.uniform(-.5, .5)*w*.95), (s*r.uniform(.8, 2.6), s*.5, s), tuple(np.array(col)*r.uniform(.6, 1.15)), 'rubble', yaw=r.uniform(0, 6), pitch=r.uniform(-.5, .5), roll=r.uniform(-.5, .5))
def ruin(w, l, nf, col, m, seed, fh=3.6, dmg=.5):
    """骨組みだけ残った建物: 欠けた外壁、落ちた床、がれき"""
    M = Mesh(); r = np.random.default_rng(seed); x, z = l/2, w/2; b = max(3, round(l/3.2)); e = max(2, round(w/3.6)); y0 = .6; tot = 2*(b+e); base = np.cumsum(r.normal(size=tot)); base -= np.linspace(base[0], base[-1], tot); base = (base - base.min()) / (np.ptp(base) + 1e-6); hh = np.clip(nf * (1.12 - dmg*1.25*base - .25*r.random(tot)*dmg), .35, nf); hh[r.random(tot) < dmg*.16] *= .35
    def kf(o): return lambda i, j: float(np.clip(hh[(o+i) % tot] - j, 0, 1)) if 0 <= i else 0.
    c = tuple(np.array(col)*.82); ic = tuple(np.array([128, 108, 92])*r.uniform(.8, 1.1)); wall(M, (-x, z), (x, z), fh, nf, b, c, m, kf(0), True, inner=ic, rng=r, y0=y0); wall(M, (x, z), (x, -z), fh, nf, e, c, m, kf(b), True, inner=ic, rng=r, y0=y0); wall(M, (x, -z), (-x, -z), fh, nf, b, c, m, kf(b+e), True, inner=ic, rng=r, y0=y0); wall(M, (-x, -z), (-x, z), fh, nf, e, c, m, kf(2*b+e), True, inner=ic, rng=r, y0=y0)
    nb_ = max(2, int(l/9)); 
    for k in range(1, nb_):
        t = r.uniform(.2, 1.)*nf*(1-dmg*.6); xx = -x + k*l/nb_
        for j in range(int(t)+1):
            hj = min(1., t-j)*fh
            if hj > .3: M.box((xx, y0+j*fh+hj/2, r.uniform(-.1, .1)*w), (.35, hj, w*r.uniform(.55, .96)), ic, 'plaster')
    for j in range(1, nf):
        for k in range(nb_):
            if r.random() < .55*(1-dmg*.8): M.box((-x+(k+.5)*l/nb_, y0+j*fh, r.uniform(-.2, .2)*w), (l/nb_*r.uniform(.5, .98), .28, w*r.uniform(.4, .9)), (104, 94, 86), 'conc', roll=0, pitch=r.uniform(-.05, .05))
    rubble(M, w*.96, l*.98, 2.4+dmg*1.8, seed+5); 
    for _ in range(int(9+l*.25)): s = r.uniform(.5, 1.6); a = r.uniform(0, 6.28); M.box((math.cos(a)*(x+r.uniform(.5, 5)), .25, math.sin(a)*(z+r.uniform(.5, 5))), (s*1.6, s*.7, s), (118, 98, 84), 'rubble', yaw=a, pitch=.2)
    for _ in range(3): M.box((r.uniform(-.4, .4)*l, y0+r.uniform(1, nf*fh*.5), r.uniform(-.3, .3)*w), (r.uniform(4, 8), .22, .22), (60, 48, 40), 'wood', yaw=r.uniform(0, 3), pitch=r.uniform(-.8, .8))
    return M
def hut(seed, w=6.2, l=8.5):
    M = Mesh(); r = np.random.default_rng(seed); wc = [(118, 96, 74), (134, 112, 86), (104, 88, 72), (92, 104, 100), (142, 126, 96)][seed % 5]; h = 2.7; x, z = l/2, w/2; M.box((0, .25, 0), (l+.2, .5, w+.2), (120, 110, 100), 'conc'); wall(M, (-x, z), (x, z), h, 1, 3, wc, 'wood', y0=.5, ww=.9, wh=1.1, sill=.8); wall(M, (x, -z), (-x, -z), h, 1, 3, wc, 'wood', y0=.5, ww=.9, wh=1.1, sill=.8); wall(M, (x, z), (x, -z), h, 1, 2, wc, 'wood', y0=.5, ww=.9, wh=1.1, sill=.8); wall(M, (-x, -z), (-x, z), h, 1, 2, wc, 'wood', y0=.5, ww=.9, wh=1.1, sill=.8)
    y = h+.5; a, b = x+.5, z+.55; H = 2.3; rc = [(110, 102, 92), (96, 84, 74), (112, 76, 62), (124, 116, 102)][seed % 4]; v = [[-a, y, -b], [a, y, -b], [a, y, b], [-a, y, b], [-a, y+H, 0], [a, y+H, 0]]; M.add(v, [[0, 4, 1], [1, 4, 5], [2, 5, 3], [3, 5, 4]], rc, 'iron' if seed % 2 else 'wood'); g = [[-x, y, -z], [-x, y, z], [-x, y+H*.92, 0], [x, y, -z], [x, y, z], [x, y+H*.92, 0]]; M.add(g, [[0, 1, 2], [3, 5, 4]], wc, 'wood'); M.box((r.uniform(-1.5, 1.5), y+H*.9, .9), (.6, 1.7, .6), (134, 88, 70), 'brick'); M.box((-x-2.6, 1.1, z-1.2), (3.4, 2.2, 2.6), tuple(np.array(wc)*.85), 'wood', top=(90, 82, 74)); return M
def hut_burnt(seed):
    M = Mesh(); r = np.random.default_rng(seed); M.box((0, .06, 0), (9.4, .12, 7.4), (44, 40, 38), 'rubble'); M.box((r.uniform(-1.2, 1.2), 2.4, .4), (1.05, 4.8, .85), (138, 92, 74), 'brick'); M.box((r.uniform(-1.2, 1.2), .9, .4), (2.1, 1.8, 1.7), (146, 104, 84), 'brick')
    for _ in range(9): M.box((r.uniform(-4, 4), .3, r.uniform(-3, 3)), (r.uniform(1.5, 4), .2, .2), (30, 27, 25), 'wood', yaw=r.uniform(0, 3), pitch=r.uniform(-.25, .25))
    if seed % 2: M.box((-4.1, .7, 0), (.25, 1.4, 5), (40, 34, 30), 'wood')
    return M
def hall(w, l, h, seed, kind='saw', dead=0.):
    """工場の棟。dead>0 で屋根が落ち、鉄骨がのぞく"""
    M = Mesh(); r = np.random.default_rng(seed); x, z = l/2, w/2; c = BR[seed % 3]; b = int(l/6); e = max(2, int(w/6)); kp = (lambda i, j: 1.) if dead == 0 else (lambda i, j, a=r.random(400): 1. if a[(i*7+j) % 400] > dead*.55 else float(a[(i*3+j*11) % 400]))
    for A, B, n in (((-x, z), (x, z), b), ((x, z), (x, -z), e), ((x, -z), (-x, -z), b), ((-x, -z), (-x, z), e)): wall(M, A, B, h/2, 2, n, c, 'brick', kp if dead else None, dead > 0, ww=3.4, wh=h/2-1.6, sill=.9, rng=r if dead else None, trim=None if dead else (130, 120, 110))
    rc = (96, 90, 84); n = max(2, int(l/12)); iv = l/n
    for k in range(n+1): # 鉄骨
        X = -x+k*iv; M.box((X, h+.2, 0), (.35, .5, w), (72, 62, 56), 'steel')
        for q in np.linspace(-z*.5, z*.5, 2 if w > 24 else 1): M.box((X, h/2, q), (.4, h, .4), (72, 62, 56), 'steel')
    for k in range(n):
        if dead and r.random() < dead: 
            if r.random() < .6: M.box((-x+(k+.5)*iv, h*.35, r.uniform(-.2, .2)*w), (iv*.9, .15, w*.5), rc, 'iron', pitch=r.uniform(-.5, .5), roll=r.uniform(-.4, .4))
            continue
        X0, X1 = -x+k*iv, -x+(k+1)*iv
        if kind == 'saw': v = [[X0, h+.4, -z], [X1, h+.4, -z], [X1, h+.4, z], [X0, h+.4, z], [X0, h+4.2, -z], [X0, h+4.2, z]]; M.add(v, [[4, 2, 1], [4, 5, 2]], rc, 'iron'); M.add(v, [[0, 3, 5], [0, 5, 4]], (70, 78, 84), 'glass'); M.add(v, [[0, 4, 1], [3, 2, 5]], c, 'brick')
        else: v = [[X0, h+.4, -z], [X1, h+.4, -z], [X1, h+3., 0], [X0, h+3., 0], [X0, h+.4, z], [X1, h+.4, z]]; M.add(v, [[0, 3, 1], [1, 3, 2], [5, 2, 4], [4, 2, 3]], rc, 'iron'); M.box(((X0+X1)/2, h+3.6, 0), (iv*.82, 2.2, w*.22), (92, 98, 102), 'glass', top=rc)
    if dead: rubble(M, w*.9, l*.96, 2.2, seed+3, (104, 90, 80), 40, 7)
    return M
def stack(h, r0, seed, dead=False):
    M = Mesh(); c = BR[seed % 3]; hh = h*(.55 if dead else 1); M.box((0, 1.5, 0), (r0*3, 3, r0*3), c, 'brick'); M.cyl((0, 3, 0), (0, hh, 0), r0, r0*(.78 if dead else .62), c, 'brick', 16)
    if not dead: M.cyl((0, h-1.4, 0), (0, h, 0), r0*.72, r0*.72, (92, 70, 60), 'brick', 16); M.cyl((0, h+.02, 0), (0, h+.05, 0), r0*.5, r0*.5, (20, 18, 18), 'dark', 12)
    return M
def elevator(dead=0):
    """穀物サイロ（1941年完成、市南部）"""
    M = Mesh(); c = (186, 178, 164) if not dead else (150, 140, 128); r = np.random.default_rng(3); L, W, H = 62, 23, 27.5; M.box((0, H/2, 0), (L, H, W-3), c, 'conc'); k = 9
    for i in range(k):
        for s in (-1, 1): M.cyl((-L/2+(i+.5)*L/k, 0, s*(W/2-3.4)), (-L/2+(i+.5)*L/k, H, s*(W/2-3.4)), L/k/2*.98, L/k/2*.98, c, 'conc', 14)
    M.box((0, H+2.6, 0), (L*.98, 5.2, W*.42), tuple(np.array(c)*.95), 'conc', top=(110, 104, 98)); M.box((-L/2-5.5, 20.5, 0), (13, 41, 17), c, 'conc', top=(104, 100, 96)); M.box((-L/2-5.5, 42.5, 0), (8, 4, 10), c, 'conc')
    for j in range(9):
        for i in range(3): M.box((-L/2-5.5+(i-1)*3.6, 5+j*4, 8.55), (1.3, 1.9, .12), GL, 'glass'); M.box((-L/2-12.05, 5+j*4, (i-1)*4.6), (.12, 1.9, 1.3), GL, 'glass')
    for i in range(16): M.box((-L*.46+i*L*.92/15, H+3, W*.215), (1.6, 1.8, .15), GL, 'glass')
    M.box((L/2+4, 4, 0), (10, 8, 18), c, 'conc', top=(100, 96, 92))
    if dead: 
        for _ in range(34): a = r.uniform(-L/2, L/2); s = r.choice([-1, 1]); M.sph((a, r.uniform(3, H), s*(W/2+.1)), r.uniform(.6, 2.0), (54, 48, 44), 'dark', 7, 5, (1, 1, .25), .2, int(r.integers(99)))
        rubble(M, 40, 84, 1.6, 8, (130, 120, 108), 60)
    return M
def univermag(dead=0):
    """中央百貨店: 角を落とした5階建て"""
    M = Mesh(); f = ruin if dead else apt; a = (ruin(18, 62, 5, (176, 160, 140), 'plaster', 61, 4., .22) if dead else apt(18, 62, 5, (190, 176, 154), 'plaster', RF[3], 61, 4., True)); b = (ruin(18, 46, 5, (176, 160, 140), 'plaster', 62, 4., .28) if dead else apt(18, 46, 5, (190, 176, 154), 'plaster', RF[3], 62, 4., True)); M.join(a, tf((0, 0, 0))); M.join(b, tf((-22, 0, -31), yaw=math.pi/2)); M.cyl((-31, 0, 9), (-31, 21, 9), 9.5, 9.5, (184, 170, 148), 'plaster', 18); return M
def station(dead=0):
    M = Mesh(); c = (188, 170, 140)
    if dead: M.join(ruin(20, 44, 3, c, 'plaster', 71, 5., .4)); M.join(ruin(15, 46, 2, c, 'plaster', 72, 4.6, .6), tf((44, 0, 0))); M.join(ruin(15, 46, 2, c, 'plaster', 73, 4.6, .55), tf((-44, 0, 0)))
    else: M.join(apt(20, 44, 3, c, 'plaster', RF[1], 71, 5., True)); M.join(apt(15, 46, 2, c, 'plaster', RF[1], 72, 4.6), tf((44, 0, 0))); M.join(apt(15, 46, 2, c, 'plaster', RF[1], 73, 4.6), tf((-44, 0, 0)))
    return M
def mill(dead=1):
    """ゲルハルトの製粉所（赤れんが5階建て。廃墟として現存）"""
    M = Mesh(); M.join(ruin(20, 38, 5, (138, 74, 56), 'brick', 81, 4.0, .16) if dead else apt(20, 38, 5, (146, 80, 60), 'brick', RF[0], 81, 4.0)); return M
def tank_oil(burnt=False):
    M = Mesh(); c = (170, 168, 160) if not burnt else (62, 50, 44); M.cyl((0, 0, 0), (0, 9.5, 0), 11.5, 11.5, c, 'paint', 28); M.cyl((0, 9.5, 0), (0, 10.9, 0), 11.5, .4, tuple(np.array(c)*.93), 'paint', 28); return M
def water_tank(): M = Mesh(); M.cyl((0, 0, 0), (0, 5.5, 0), 13, 13, (150, 142, 128), 'conc', 28); M.cyl((0, 5.5, 0), (0, 6.6, 0), 13, 10, (120, 116, 104), 'conc', 28); return M
def tree(seed, h=9, bare=False):
    M = Mesh(); r = np.random.default_rng(seed); M.cyl((0, 0, 0), (0, h*.45, 0), .22, .12, (74, 62, 50), 'wood', 6)
    if bare:
        for _ in range(13): a = r.uniform(0, 6.28); y = h*r.uniform(.3, .55); L = h*r.uniform(.25, .5); M.cyl((0, y, 0), (math.cos(a)*L*.5, y+L*.85, math.sin(a)*L*.5), .08, .02, (70, 60, 50), 'wood', 4, False)
    else: # 葉のかたまりを、小さな葉の板で表す
        for k in range(6): a = k*1.05+r.uniform(-.3, .3); y = h*r.uniform(.30, .48); L = h*r.uniform(.22, .34); M.cyl((0, y, 0), (math.cos(a)*L*.7, y+L*.9, math.sin(a)*L*.7), .075, .02, (74, 62, 50), 'wood', 4, False)
        cc = [(math.cos(k*2.4)*h*.15*q, h*(.44+.085*k), math.sin(k*2.4)*h*.15*q, h*r.uniform(.15, .21)) for k in range(6) for q in [r.uniform(.6, 1.15)]]; V, F, C = [], [], []
        for k in range(430):
            x, y, z, R = cc[k % 6]; d = r.normal(size=3); d /= np.linalg.norm(d); p = np.array([x, y, z]) + d*R*(.55+.45*r.random()**.4)*[1, .85, 1]; a = np.cross(d, r.normal(size=3)); a /= np.linalg.norm(a); b = np.cross(d, a)*.75 + d*r.uniform(-.5, .5); q = r.uniform(.30, .56)*h/9; i = len(V); V += [p-a*q*.6-b*q, p+a*q*.6-b*q*.8, p+a*q*.45+b*q, p-a*q*.5+b*q*.8]; F += [[i, i+1, i+2], [i, i+2, i+3]]; c = np.array([82, 94, 50])*r.uniform(.70, 1.28)*[r.uniform(.9, 1.12), 1, r.uniform(.85, 1.1)]; C += [c, c]
        M.add(V, F, np.clip(np.array(C), 0, 255), 'leaf')
    return M
def bush(seed):
    M = Mesh(); r = np.random.default_rng(seed); V, F, C = [], [], []
    for k in range(150): o = [(-1.2, .2), (.8, -.9), (.9, 1.0)][k % 3]; d = r.normal(size=3); d[1] = abs(d[1]); d /= np.linalg.norm(d); p = np.array([o[0], .15, o[1]]) + d*r.uniform(.7, 1.45)*[1, .95, 1]; a = np.cross(d, r.normal(size=3)); a /= np.linalg.norm(a); b = np.cross(d, a)*.8; q = r.uniform(.22, .42); i = len(V); V += [p-a*q*.6-b*q, p+a*q*.6-b*q*.8, p+a*q*.45+b*q, p-a*q*.5+b*q*.8]; F += [[i, i+1, i+2], [i, i+2, i+3]]; c = np.array([86, 94, 54])*r.uniform(.72, 1.25); C += [c, c]
    M.add(V, F, np.clip(np.array(C), 0, 255), 'leaf'); return M
def grass(seed, R=.95, n=95, straw=False): # 草むら。1本は先へ細る2段の帯
    M = Mesh(); r = np.random.default_rng(700+seed); V, F, C = [], [], []; pal = np.array([(176, 158, 104), (160, 146, 96), (142, 136, 86), (120, 122, 74), (186, 168, 118)] if not straw else [(186, 162, 116), (168, 146, 104), (150, 130, 94)], float); n = n if not straw else 46
    cl = r.normal(0, R*.5, (7, 2))
    for k in range(n):
        c = cl[k % 7] + r.normal(0, .17, 2) if k % 3 else r.uniform(-R, R, 2); a = r.uniform(0, 6.28); h = r.uniform(.20, .56)*(1.25 if straw else 1); w = r.uniform(.011, .020); ln = r.uniform(.05, .45)*h; b = a + r.uniform(-.6, .6); d = np.array([math.cos(a)*w, 0, math.sin(a)*w]); l = np.array([math.sin(b), 0, -math.cos(b)]); o = np.array([c[0], -.05, c[1]]); m = o + l*ln*.35 + [0, h*.58, 0]; t = o + l*ln + [0, h, 0]; i = len(V); V += [o-d, o+d, m+d*.8, m-d*.8, t]; F += [[i, i+1, i+2], [i, i+2, i+3], [i+3, i+2, i+4]]; q = pal[r.integers(len(pal))]*r.uniform(.82, 1.15); C += [q*.62, q*.70, q*1.02]
    M.add(V, F, np.clip(np.array(C), 0, 255), 'grass'); return M
# ---- 車両（+x が前） ----
def tracks(M, l, w, h, tw, c, wheels=6):
    for s in (-1, 1):
        z = s*(w/2-tw/2); pts = [(-l*.44, 0), (l*.40, 0), (l*.5, h*.42), (l*.47, h*.86), (-l*.46, h*.92), (-l*.5, h*.45)]; a = np.array([[x, y, z-tw/2] for x, y in pts]); b = np.array([[x, y, z+tw/2] for x, y in pts]); M.loft([b, a], (58, 54, 50), 'steel', True, 0)
        for k in range(wheels): x = -l*.40+k*l*.78/(wheels-1); M.cyl((x, h*.36, z-s*.02), (x, h*.36, z+s*(tw/2+.05)), h*.33, h*.33, c, 'paintS', 12)
def track2(M, zc, tw, ends, wheels, wr, wy, col, rollers=(), link=.15, top=.0, tone=(66, 60, 54)): # 履帯: 輪郭にそって板を並べる
    (xf, yf, rf), (xr, yr, rr) = ends; x0, x1 = min(wheels), max(wheels); P = []
    for a in np.linspace(-1.9, 1.45, 9): P.append((xf+math.cos(a)*(rf+.03), yf+math.sin(a)*(rf+.03)))
    yt = max([y+r for _, y, r in rollers] or [yf+rf]); n = 9
    for i in range(1, n): u = i/n; P.append((lerp_(P[8][0], xr, u), lerp_(P[8][1], yr+rr+.03, u) - top*math.sin(u*math.pi)))
    for a in np.linspace(1.65, 5.0, 9): P.append((xr+math.cos(a)*(rr+.03), yr+math.sin(a)*(rr+.03)))
    P += [(x0-.05, .035), (x1+.05, .035)]; P = np.array(P); Q = np.roll(P, -1, 0); L = np.linalg.norm(Q-P, axis=1); T = L.sum(); N = int(T/link); acc = np.r_[0, np.cumsum(L)]
    for k in range(N):
        d = (k+.5)*T/N; i = min(np.searchsorted(acc, d)-1, len(P)-1); u = (d-acc[i])/L[i]; p = P[i]+(Q[i]-P[i])*u; t = (Q[i]-P[i])/L[i]; M.box((p[0], p[1], zc), (link*.86, .055, tw), tuple(np.array(tone)*(1 if k % 2 else .86)), 'steel', pitch=math.atan2(t[1], t[0]))
    s = 1 if zc > 0 else -1
    for x in wheels: M.cyl((x, wy, zc-tw*.30), (x, wy, zc+tw*.40*1), wr, wr, (46, 44, 42), 'dark', 16); M.cyl((x, wy, zc+s*tw*.30), (x, wy, zc+s*tw*.47), wr*.80, wr*.70, col, 'armor', 14); M.cyl((x, wy, zc+s*tw*.44), (x, wy, zc+s*tw*.56), wr*.26, wr*.20, col, 'armor', 8)
    for x, y, r in list(ends): M.cyl((x, y, zc-tw*.36), (x, y, zc+tw*.36), r*.93, r*.93, tuple(np.array(col)*.72), 'armor', 14); M.cyl((x, y, zc+s*tw*.36), (x, y, zc+s*tw*.54), r*.52, r*.36, col, 'armor', 10)
    for x, y, r in rollers: M.cyl((x, y, zc-tw*.3), (x, y, zc+tw*.3), r, r, (58, 54, 50), 'dark', 10)
lerp_ = lambda a, b, t: a+(b-a)*t
def panzer(col=(98, 108, 116)):
    """ドイツ軍の中戦車（長砲身）"""
    M = Mesh(); c = np.array(col, float); dk = tuple(c*.62); lt = tuple(np.minimum(c*1.06, 255)); A = 'armor'
    for s in (-1, 1): track2(M, s*1.22, .40, [(2.42, .62, .35), (-2.55, .58, .30)], [1.86-i*.505 for i in range(8)], .235, .275, col, [(1.5, .97, .11), (.5, .97, .11), (-.6, .97, .11), (-1.6, .97, .11)], .16)
    M.prof([(-2.72, .45), (2.35, .45), (2.86, .80), (2.62, 1.10), (1.5, 1.24), (-2.72, 1.24)], -.93, .93, dk, A) # 車体の下
    for s in (-1, 1): M.box((0, 1.12, s*1.22), (5.75, .03, .48), lt, A); M.prof([(2.88, 1.12), (3.02, .92), (3.0, .90), (2.86, 1.09)], s*1.22-.23, s*1.22+.23, col, A); M.prof([(-2.86, 1.12), (-3.02, .94), (-3.0, .92), (-2.84, 1.08)], s*1.22-.23, s*1.22+.23, col, A)
    M.hull([(1.52, 1.13, z) for z in (-1.38, 1.38)]+[(1.40, 1.72, z) for z in (-1.38, 1.38)]+[(-2.55, 1.13, z) for z in (-1.38, 1.38)]+[(-2.48, 1.72, z) for z in (-1.38, 1.38)], col, A) # 上部車体
    M.hull([(-2.55, 1.2, z) for z in (-1.0, 1.0)]+[(-2.95, .95, z) for z in (-1.0, 1.0)]+[(-2.5, 1.68, z) for z in (-1.0, 1.0)]+[(-2.8, 1.45, z) for z in (-1.0, 1.0)], dk, A); M.cyl((-2.98, .95, -.75), (-2.98, .95, .75), .16, .16, (84, 66, 54), 'steel', 10) # 後部・マフラー
    M.box((1.50, 1.50, .62), (.10, .16, .46), lt, A); M.box((1.56, 1.50, .62), (.03, .035, .30), (20, 20, 22), 'dark'); M.sph((1.47, 1.46, -.62), .17, lt, A, 10, 6); M.cyl((1.5, 1.46, -.62), (1.92, 1.48, -.62), .025, .02, (40, 40, 42), 'steel', 6)
    for z in (-.55, .55): M.box((2.05, 1.19, z), (.62, .05, .52), lt, A, pitch=-.12)
    for z in (-.95, .95): M.cyl((2.45, 1.16, z*1.28), (2.45, 1.34, z*1.28), .03, .03, dk, A, 6); M.sph((2.46, 1.40, z*1.28), .10, dk, A, 8, 5)
    M.plan([(1.05, -.72), (.45, -1.02), (-.75, -.98), (-1.12, -.62), (-1.12, .62), (-.75, .98), (.45, 1.02), (1.05, .72)], 1.74, 2.34, col, A, .86, (-.1, 0)) # 砲塔
    M.box((-1.42, 2.04, 0), (.52, .44, 1.62), tuple(c*.92), A, taper=(.94, .97)); M.box((-1.42, 2.28, 0), (.56, .04, 1.68), lt, A)
    M.cyl((-.62, 2.33, 0), (-.62, 2.60, 0), .37, .35, col, A, 16); M.cyl((-.62, 2.60, 0), (-.62, 2.66, 0), .30, .27, lt, A, 14)
    for k in range(5): a = k*1.257+.3; M.box((-.62+math.cos(a)*.37, 2.49, math.sin(a)*.37), (.05, .07, .20), (24, 24, 26), 'dark', yaw=-a)
    M.box((.55, 2.36, .42), (.42, .05, .36), lt, A); M.cyl((.1, 2.33, -.45), (.1, 2.45, -.45), .12, .10, dk, A, 8)
    for s in (-1, 1): M.box((-.2, 2.08, s*.99), (.55, .36, .05), lt, A, roll=-s*.13); M.box((.52, 2.10, s*.97), (.22, .12, .05), dk, A)
    M.box((1.12, 2.06, 0), (.34, .50, 1.14), col, A, taper=(.75, .95)); M.box((1.32, 2.06, 0), (.26, .38, .46), lt, A); M.cyl((1.4, 2.06, 0), (2.15, 2.07, 0), .125, .105, col, A, 12); M.cyl((2.1, 2.07, 0), (4.55, 2.11, 0), .072, .058, tuple(c*.86), A, 10); M.cyl((4.5, 2.11, 0), (4.86, 2.115, 0), .105, .105, (60, 60, 60), A, 10); M.cyl((4.62, 2.11, 0), (4.70, 2.112, 0), .13, .13, (54, 54, 54), A, 10); M.cyl((1.4, 2.10, .34), (1.62, 2.10, .34), .03, .03, (36, 36, 38), 'steel', 6)
    for i in range(7): M.box((2.78-i*.015, .84+.0*i, -.62+i*.21), (.07, .16, .18), (62, 57, 52), 'steel', pitch=.6) # 前面の予備履帯
    M.box((-1.0, 1.24, 1.30), (1.2, .22, .24), tuple(c*.95), A); M.box((.6, 1.22, 1.32), (.8, .16, .16), (92, 78, 60), 'wood'); M.box((-.4, 1.24, -1.31), (1.7, .06, .08), (74, 64, 52), 'wood'); M.box((-1.9, 1.32, -1.28), (.62, .36, .28), tuple(c*.88), A)
    for i in range(3): M.box((-1.95+i*.02, 1.86, -.55+i*.22), (.36, .26, .17), (92, 96, 88) if i % 2 else tuple(c*.8), A)
    M.box((-2.0, 1.75, .45), (.75, .05, .8), dk, A); [M.box((-2.3+i*.13, 1.785, .45), (.06, .03, .72), (40, 40, 42), 'dark') for i in range(6)]
    return M
def t34(col=(96, 92, 76)):
    M = Mesh(); c = np.array(col, float); dk = tuple(c*.62); lt = tuple(np.minimum(c*1.07, 255)); A = 'armor'
    for s in (-1, 1): track2(M, s*1.24, .50, [(2.42, .62, .28), (-2.42, .60, .33)], [1.72-i*.90 for i in range(5)], .415, .455, col, (), .17, .035)
    M.prof([(-2.45, .42), (2.15, .42), (2.78, .92), (2.6, 1.02), (-2.75, 1.02)], -.95, .95, dk, A)
    M.hull([(2.78, .97, z) for z in (-1.0, 1.0)]+[(2.30, 1.02, z) for z in (-1.48, 1.48)]+[(1.28, 1.62, z) for z in (-1.02, 1.02)]+[(-2.80, 1.02, z) for z in (-1.48, 1.48)]+[(-2.28, 1.62, z) for z in (-1.02, 1.02)], col, A) # 傾けた装甲の車体
    for s in (-1, 1):
        M.box((0, 1.02, s*1.24), (5.75, .03, .52), lt, A); M.prof([(2.86, 1.02), (3.04, .84), (3.02, .82), (2.84, .99)], s*1.24-.25, s*1.24+.25, col, A)
        for x in (-1.75, -.55): M.cyl((x-.45, 1.30, s*1.36), (x+.45, 1.30, s*1.36), .185, .185, tuple(c*.9), A, 12)
        for x in (.55, 1.05): M.cyl((x, 1.42, s*1.24), (x+.42, 1.42, s*1.24), .02, .02, dk, 'steel', 5)
    M.box((2.05, 1.34, .42), (.62, .07, .56), lt, A, pitch=-.52); M.box((2.08, 1.42, .42), (.16, .06, .36), dk, A, pitch=-.52); M.sph((2.0, 1.36, -.46), .20, lt, A, 10, 6); M.cyl((2.08, 1.38, -.46), (2.42, 1.41, -.46), .028, .022, (40, 40, 40), 'steel', 6); M.sph((2.25, 1.20, .98), .09, dk, A, 8, 5)
    M.plan([(1.32, -.42), (.55, -.92), (-.62, -.86), (-1.02, -.46), (-1.02, .46), (-.62, .86), (.55, .92), (1.32, .42)], 1.60, 2.26, col, A, .74, (.1, 0)) # 砲塔
    for s in (-1, 1): M.cyl((.10, 2.24, s*.31), (.10, 2.30, s*.31), .27, .25, lt, A, 14); M.cyl((-.45, 2.02, s*.80), (.35, 2.02, s*.84), .018, .018, dk, 'steel', 5); M.box((.55, 2.0, s*.80), (.18, .05, .05), (24, 24, 24), 'dark')
    M.cyl((.55, 2.26, .3), (.55, 2.38, .3), .07, .06, dk, A, 8); M.cyl((-.55, 2.22, 0), (-.55, 2.31, 0), .20, .17, dk, A, 10)
    M.hull([(1.15, 1.74, z) for z in (-.44, .44)]+[(1.15, 2.20, z) for z in (-.36, .36)]+[(1.52, 1.84, z) for z in (-.34, .34)]+[(1.50, 2.10, z) for z in (-.30, .30)], lt, A); M.cyl((1.45, 1.97, 0), (1.95, 1.98, 0), .125, .11, col, A, 12); M.cyl((1.9, 1.98, 0), (3.12, 2.0, 0), .068, .060, tuple(c*.82), A, 10)
    M.box((-1.6, 1.65, 0), (1.1, .07, 1.5), dk, A); [M.box((-2.0+i*.16, 1.69, 0), (.07, .03, 1.3), (42, 42, 40), 'dark') for i in range(6)]
    for s in (-1, 1): M.cyl((-2.72, 1.22, s*.38), (-2.98, 1.30, s*.38), .11, .10, (78, 60, 50), 'steel', 10)
    M.box((-.2, 1.10, 1.36), (.9, .15, .18), (90, 76, 58), 'wood'); return M
def wheel(M, x, z, r=.48, w=.26): s = 1 if z > 0 else -1; M.cyl((x, r, z-w/2), (x, r, z+w/2), r, r, (44, 42, 40), 'dark', 18); M.cyl((x, r, z+s*w*.36), (x, r, z+s*w*.52), r*.60, r*.52, (96, 98, 92), 'armor', 12); M.cyl((x, r, z+s*w*.45), (x, r, z+s*w*.62), r*.2, r*.16, (70, 70, 66), 'steel', 8)
def truck(col=(104, 108, 104), cover=True, rockets=False):
    M = Mesh(); dk = (44, 42, 40); c = np.array(col, float); A = 'armor'; lt = tuple(np.minimum(c*1.06, 255))
    for x in (2.05, -1.45, -2.45)[:3 if rockets else 2]:
        for s in (-1, 1): wheel(M, x, s*.86); (x < 0 and wheel(M, x, s*.60))
    M.box((-.2, .82, 0), (6.0, .16, .86), dk, 'steel'); M.box((2.98, .72, 0), (.10, .18, 1.9), tuple(c*.8), A); M.hull([(1.35, .95, z) for z in (-.55, .55)]+[(2.82, .92, z) for z in (-.42, .42)]+[(1.35, 1.62, z) for z in (-.52, .52)]+[(2.76, 1.50, z) for z in (-.38, .38)], col, A); M.box((2.82, 1.22, 0), (.06, .56, .66), (52, 52, 50), 'dark'); [M.box((2.86, 1.22, -.27+i*.09), (.03, .52, .02), lt, 'steel') for i in range(7)]
    for s in (-1, 1):
        for k in range(6): a, b = math.pi*(k/6)*.92+.12, math.pi*((k+1)/6)*.92+.12; M.quad((2.05+math.cos(a)*.62, .52+math.sin(a)*.60, s*.62), (2.05+math.cos(a)*.62, .52+math.sin(a)*.60, s*1.04), (2.05+math.cos(b)*.62, .52+math.sin(b)*.60, s*1.04), (2.05+math.cos(b)*.62, .52+math.sin(b)*.60, s*.62), tuple(c*.92), A)
        M.box((.85, .62, s*.92), (1.2, .05, .32), tuple(c*.8), A); M.cyl((2.62, 1.18, s*.66), (2.78, 1.18, s*.66), .13, .13, (150, 150, 146), 'steel', 12); M.box((.92, 1.86, s*.915), (.62, .42, .03), GL, 'glass')
    M.hull([(x, .82, z) for x in (.30, 1.45) for z in (-.92, .92)]+[(1.50, 1.60, z) for z in (-.90, .90)]+[(.30, 2.22, z) for z in (-.84, .84)]+[(1.26, 2.22, z) for z in (-.82, .82)], col, A); M.hull([(1.505, 1.64, z) for z in (-.74, .74)]+[(1.30, 2.12, z) for z in (-.70, .70)]+[(1.47, 1.64, z) for z in (-.74, .74)]+[(1.27, 2.12, z) for z in (-.70, .70)], GL, 'glass'); M.box((.78, 2.25, 0), (1.08, .06, 1.74), tuple(c*.9), A)
    if rockets:
        for k in range(8): M.box((-1.2, 2.45, -.95+k*.27), (4.9, .15, .05), col, 'steel', pitch=.30); M.cyl((-2.0, 2.32, -.95+k*.27), (-.3, 2.84, -.95+k*.27), .066, .066, (90, 92, 84), 'armor', 8); M.cyl((-.3, 2.84, -.95+k*.27), (.05, 2.95, -.95+k*.27), .066, .01, (110, 108, 96), 'armor', 8)
        M.box((-1.2, 1.7, 0), (.3, 1.5, .7), col, 'steel'); M.box((-1.6, 1.0, 0), (3.2, .10, 1.8), col, 'steel'); [M.cyl((-2.6, 1.0, s*.6), (-1.2, 2.2, s*.4), .05, .05, dk, 'steel', 6) for s in (-1, 1)]
    else:
        M.box((-1.55, 1.05, 0), (3.55, .10, 2.12), (98, 84, 64), 'wood'); [M.box((-1.55, 1.32, s*1.04), (3.55, .46, .05), tuple(c*.95), 'wood') for s in (-1, 1)]; [M.box((x, 1.32, 0), (.05, .46, 2.10), tuple(c*.95), 'wood') for x in (-3.31, .21)]
        if cover:
            sec = lambda x, k: np.array([[x, 1.45, -1.05], [x, 2.35*k, -1.03], [x, 2.72*k, -.80], [x, 2.88*k, -.35], [x, 2.92*k, 0], [x, 2.88*k, .35], [x, 2.72*k, .80], [x, 2.35*k, 1.03], [x, 1.45, 1.05]]); M.loft([sec(x, .985 if i % 2 else 1.) for i, x in enumerate(np.linspace(-3.32, .22, 9))], tuple(c*.88), 'cloth', True, 1)
        else: M.box((-1.9, 1.32, .1), (2.2, .42, 1.5), (112, 98, 74), 'cloth', taper=(.86, .8)); M.box((-.4, 1.35, -.3), (.8, .5, .9), (104, 88, 64), 'wood')
    return M
def halftrack(col=(98, 108, 116)):
    M = Mesh(); c = np.array(col, float); A = 'armor'; dk = tuple(c*.62); lt = tuple(np.minimum(c*1.06, 255))
    for s in (-1, 1): track2(M, s*.86, .30, [(.62, .58, .30), (-2.45, .55, .27)], [.05-i*.37 for i in range(6)], .33, .38, col, (), .14); wheel(M, 2.15, s*.86, .47, .24); M.box((1.95, 1.02, s*.86), (1.2, .05, .36), tuple(c*.9), A, pitch=-.10); M.box((-.9, 1.0, s*.90), (3.6, .04, .34), lt, A); M.box((-.9, 1.18, s*1.0), (2.6, .28, .22), tuple(c*.95), A)
    M.hull([(2.95, .72, z) for z in (-.36, .36)]+[(2.85, 1.18, z) for z in (-.44, .44)]+[(1.05, 1.52, z) for z in (-.86, .86)]+[(1.05, .72, z) for z in (-.60, .60)]+[(1.05, 1.15, z) for z in (-.95, .95)], col, A)
    for s in (-1, 1): M.hull([(1.05, 1.12, s*.95), (1.05, .98, s*.80), (-2.95, 1.0, s*.86), (1.05, 1.98, s*.72), (-2.75, 1.86, s*.74), (-2.98, 1.12, s*1.0), (1.05, 1.12, s*.89), (1.05, 1.98, s*.67), (-2.75, 1.86, s*.69), (-2.98, 1.12, s*.94)], col, A); M.box((.75, 1.62, s*.855), (.30, .08, .03), (24, 24, 26), 'dark', roll=-s*.27)
    M.hull([(1.05, 1.50, z) for z in (-.84, .84)]+[(.72, 2.0, z) for z in (-.70, .70)]+[(1.0, 1.50, z) for z in (-.84, .84)]+[(.67, 2.0, z) for z in (-.70, .70)], lt, A); [M.box((.97, 1.74, z), (.05, .09, .42), (24, 24, 26), 'dark', pitch=.5) for z in (-.34, .34)]; M.hull([(1.05, 1.98, z) for z in (-.70, .70)]+[(.05, 2.02, z) for z in (-.70, .70)]+[(.05, 1.98, z) for z in (-.70, .70)], col, A)
    M.box((-1.3, 1.02, 0), (3.2, .05, 1.5), (52, 48, 44), 'dark'); [M.box((-1.4, 1.30, s*.55), (2.5, .10, .34), (92, 78, 60), 'wood') for s in (-1, 1)]; M.hull([(-2.98, 1.05, z) for z in (-.95, .95)]+[(-2.78, 1.84, z) for z in (-.72, .72)]+[(-2.93, 1.05, z) for z in (-.95, .95)]+[(-2.73, 1.84, z) for z in (-.72, .72)], tuple(c*.92), A); M.box((.35, 2.12, 0), (.05, .34, .62), lt, A); M.cyl((.3, 2.16, 0), (1.15, 2.18, 0), .03, .022, (38, 38, 40), 'steel', 6)
    return M
def gun(col=(98, 100, 92), L=3.4):
    M = Mesh(); [M.cyl((0, .55, s*.75), (0, .55, s*.92), .55, .55, (56, 52, 46), 'wood', 14) for s in (-1, 1)]; M.box((.25, 1.05, 0), (.08, 1.1, 1.9), col, 'paintS', pitch=.15); M.cyl((-.4, 1.0, 0), (L, 1.35+L*.12, 0), .11, .07, col, 'steel', 9); [M.box((-1.6, .5, s*.55), (3.2, .16, .16), col, 'steel', yaw=s*.16, pitch=.16) for s in (-1, 1)]; return M
def man(col=(96, 92, 78), pose=0):
    M = Mesh(); s = (196, 160, 130); h = 1.0 if pose else 1.42; [M.cyl((q*.12*(1 if not pose else -1.6), .02, q*.1), (0, h-.62, q*.07), .075, .10, tuple(np.array(col)*.8), 'cloth', 6) for q in (-1, 1)]; M.cyl((0, h-.66, 0), (.06 if not pose else .32, h, 0), .17, .20, col, 'cloth', 8); hx = .08 if not pose else .42; M.sph((hx, h+.17, 0), .115, s, 'plain', 8, 6); M.sph((hx, h+.215, 0), .145, tuple(np.array(col)*.75), 'paintS', 8, 6, (1.05, .72, 1)); M.cyl((hx-.05, h-.2, .18), (hx+.55, h-.12, .12), .05, .04, col, 'cloth', 5); M.cyl((hx-.25, h-.22, .10), (hx+.85, h-.06, .10), .025, .018, (60, 48, 38), 'steel', 5); return M
# ---- 航空機（+x が前）----
def prop(M, x, y, z, r, disc=True): M.cyl((x-.05, y, z), (x+.45, y, z), .22, .05, (60, 62, 64), 'paintS', 10); M.cyl((x+.12, y, z), (x+.14, y, z), r, r, (70, 70, 72), 'disc', 24)
def ju87(col=(96, 106, 104), un=(150, 164, 176)):
    M = Mesh(); M.body([4.7, 4.3, 3.2, 1.9, .6, -1., -3., -5.2, -5.9], [(.30, .32, .40, -.02), (.50, .50, .62, -.02), (.56, .60, .70, 0), (.58, .66, .66, 0), (.58, .62, .62, 0), (.52, .55, .52, .02), (.36, .42, .34, .10), (.14, .28, .14, .2), (.04, .12, .06, .22)], col, 'paint', 14); M.body([1.9, 1.2, .1, -1.2, -1.9], [(.30, .05, .1, .62), (.42, .62, .1, .62), (.42, .66, .1, .62), (.38, .52, .1, .58), (.2, .06, .1, .5)], (54, 64, 70), 'glass', 10)
    for s in (-1, 1): M.wing((1.45, -.35, s*.45), (1.30, -.82, s*2.35), 2.9, 2.75, .42, .40, col, under=un, tipround=False); M.wing((1.30, -.82, s*2.35), (.55, .02, s*6.9), 2.75, 1.45, .40, .16, col, under=un); M.wing((-4.55, .35, s*.1), (-4.75, .35, s*2.4), 1.35, .95, .13, .07, col, under=un); M.cyl((1.0, -.85, s*2.35), (1.05, -1.75, s*2.35), .26, .30, col, 'paintS', 10); M.sph((1.0, -1.95, s*2.35), .42, col, 'paintS', 12, 8, (1.45, .95, .55)); M.cyl((1.0, -2.2, s*2.24), (1.0, -2.2, s*2.46), .36, .36, (40, 40, 40), 'dark', 12)
    M.wing((-4.6, .4, 0), (-5.0, 2.0, 0.001), 1.55, 1.0, .12, .06, col); M.cyl((.6, -1.0, 0), (2.3, -1.0, 0), .22, .20, (80, 84, 80), 'paintS', 10); prop(M, 4.75, -.02, 0, 1.65); return M
def he111(col=(92, 102, 98), un=(146, 160, 172)):
    M = Mesh(); M.body([8.1, 7.6, 6.6, 5.2, 3.6], [(.18, .22, .25, -.05), (.52, .58, .6, -.02), (.80, .86, .85, 0), (.92, .98, .95, 0), (.94, 1.0, .98, 0)], (66, 78, 86), 'glass', 16); M.body([3.6, 1.0, -2., -4.6, -6.6, -8.3], [(.94, 1.0, .98, 0), (.94, 1.0, 1.0, 0), (.82, .92, .86, .04), (.58, .74, .58, .14), (.32, .5, .34, .28), (.06, .18, .1, .4)], col, 'paint', 16); M.body([-.2, -1.2, -2.6, -3.4], [(.3, .1, .1, 1.0), (.42, .5, .1, .95), (.4, .46, .1, .9), (.2, .06, .1, .84)], (60, 72, 80), 'glass', 10); M.body([1.6, .8, -1.6, -2.6], [(.3, .1, .2, -.95), (.44, .1, .55, -.95), (.44, .1, .55, -.9), (.2, .05, .15, -.8)], col, 'paint', 10)
    for s in (-1, 1): M.wing((3.0, -.28, s*.8), (2.55, -.05, s*3.6), 5.0, 4.3, .82, .66, col, under=un, tipround=False); M.wing((2.55, -.05, s*3.6), (.15, .78, s*11.3), 4.3, 1.3, .66, .16, col, under=un); M.body([4.3, 4.0, 3.0, 1.2, -1.2], [(.42, .42, .5, -.12), (.62, .6, .74, -.12), (.66, .6, .8, -.1), (.55, .5, .62, 0), (.1, .1, .1, .1)], col, 'paint', 12); M.f[-1] = M.f[-1]; M.v[-3 if False else -1] = M.v[-1]; M.wing((-6.1, .32, s*.15), (-6.7, .35, s*4.1), 2.5, 1.5, .22, .1, col, under=un)
    N = Mesh(); 
    for s in (-1, 1): N.body([4.45, 4.1, 3.0, 1.2, -1.4], [(.40, .40, .46, -.12), (.62, .6, .74, -.12), (.66, .6, .8, -.1), (.55, .5, .62, 0), (.08, .1, .1, .1)], col, 'paint', 12); v = N.v; [v.__setitem__(q, v[q] + np.array([0, 0, s*2.75], np.float32)) for q in range(len(v)-3, len(v)) if abs(v[q][:, 2].mean()) < .5]; prop(N, 4.5, -.15, s*2.75, 1.7)
    M.join(N); M.wing((-6.2, .4, 0), (-7.3, 2.75, .001), 2.4, 1.3, .22, .1, col); return M
def ju52(col=(116, 120, 118), un=(140, 148, 152)):
    M = Mesh(); M.body([8.2, 7.6, 6.2, 4.4, 1., -3., -6.5, -9.4], [(.55, .55, .6, 0), (.74, .74, .8, 0), (.84, .95, .95, 0), (.86, 1.02, 1.0, 0), (.86, 1.02, 1.0, 0), (.80, .96, .85, .04), (.5, .7, .5, .2), (.08, .3, .15, .4)], col, 'iron', 16, 3.2); M.body([5.9, 5.2, 4.0, 3.2], [(.5, .05, .1, .95), (.62, .55, .1, .95), (.62, .6, .1, .98), (.5, .1, .1, 1.0)], (54, 64, 70), 'glass', 8)
    for s in (-1, 1):
        M.wing((3.6, -.55, s*.8), (.7, .55, s*14.6), 5.2, 2.2, .85, .28, col, 'iron', un, tipround=False); M.wing((-7.6, .55, s*.2), (-8.1, .55, s*4.9), 2.5, 1.6, .22, .1, col, 'iron', un); M.cyl((2.2, -1.0, s*1.9), (2.2, -2.35, s*2.1), .12, .10, (70, 72, 70), 'steel', 8); M.cyl((2.2, -2.45, s*1.95), (2.2, -2.45, s*2.3), .62, .62, (40, 40, 40), 'dark', 14); M.cyl((3.0, -.25, s*4.3), (5.5, -.1, s*4.4), .55, .78, col, 'paint', 14); prop(M, 5.6, -.1, s*4.4, 1.45)
        for k in range(5): M.box((3.2-k*1.35, .28, s*.862), (.62, .5, .02), GL, 'glass')
    M.wing((-7.6, .7, 0), (-8.6, 3.1, .001), 2.4, 1.5, .24, .1, col, 'iron'); prop(M, 8.25, 0, 0, 1.45); return M
def fighter(col=(104, 110, 100), un=(150, 162, 170)):
    M = Mesh(); M.body([3.9, 3.5, 2.4, .8, -1.2, -3.2, -4.7], [(.26, .28, .3, 0), (.42, .45, .5, 0), (.46, .52, .56, 0), (.46, .55, .55, 0), (.40, .5, .45, .04), (.22, .32, .22, .14), (.05, .12, .06, .22)], col, 'paint', 14); M.body([1.1, .5, -.6, -1.3], [(.2, .05, .1, .5), (.32, .45, .1, .48), (.32, .42, .1, .46), (.15, .05, .1, .45)], (54, 66, 74), 'glass', 9)
    for s in (-1, 1): M.wing((1.35, -.28, s*.35), (.75, .02, s*4.8), 2.25, 1.15, .3, .12, col, under=un); M.wing((-3.5, .18, s*.05), (-3.75, .2, s*1.6), 1.05, .65, .1, .05, col, under=un)
    M.wing((-3.5, .25, 0), (-4.1, 1.45, .001), 1.25, .7, .1, .05, col); prop(M, 3.95, 0, 0, 1.5); return M
# ---- 舟（+x が前）----
def hull(M, L, B, H, dr, col, bow=.30, n=9, deck=(116, 100, 80), stern=.7, sheer=.6, m='hull'):
    t = np.linspace(0, 1, 15); secs = []
    for k in t:
        x = L*(.5-k); w = B/2*(min(1, (k/bow))**.62 if k < bow else 1-(1-stern)*max(0, (k-.72)/.28)**2); w = max(w, .03); y = H+sheer*max(0, 1-k/.35)**2*H*.6; q = np.array([[x, y, -w], [x, H*.35, -w*.97], [x, -dr*.6, -w*.80], [x, -dr, -w*.35], [x, -dr, w*.35], [x, -dr*.6, w*.80], [x, H*.35, w*.97], [x, y, w]]); secs.append(q)
    M.loft(secs, col, m, True, 0, False); d = [[s[0], s[-1]] for s in secs]; v = np.array(d).reshape(-1, 3); M.add(v, [[2*i, 2*i+1, 2*i+2] for i in range(14)] + [[2*i+1, 2*i+3, 2*i+2] for i in range(14)], deck, 'deck'); a = secs[-1]; M.add(np.concatenate([a, a.mean(0)[None]]), [[i, i+1, 8] for i in range(7)] + [[7, 0, 8]], col, m)
def boat(): M = Mesh(); hull(M, 8, 2.2, .7, .3, (92, 78, 62), .35, m='wood'); [M.box((x, .72, 0), (.35, .08, 1.9), (110, 92, 70), 'wood') for x in (-2.4, -.8, .8)]; return M
def barge(): M = Mesh(); hull(M, 42, 9, 1.9, .8, (84, 74, 66), .12, deck=(108, 92, 74), stern=.85, sheer=.2); M.box((-15, 3.1, 0), (6, 2.4, 5), (120, 106, 86), 'wood', top=(88, 80, 72)); [M.box((x, 2.4, z), (4, 1.1, 2.4), (112, 100, 78), 'cloth') for x in (-6, 0, 6, 12) for z in (-2.2, 2.2)]; return M
def tug(): M = Mesh(); hull(M, 32, 7, 1.7, .8, (96, 88, 80), .28, deck=(110, 96, 78)); M.box((-1, 2.9, 0), (17, 2.5, 5.2), (176, 170, 156), 'wood', top=(120, 112, 100)); M.box((4, 5.2, 0), (4.5, 2.1, 3.6), (184, 178, 164), 'wood', top=(110, 104, 96)); M.box((6.3, 5.5, 0), (.1, .9, 3.2), GL, 'glass'); M.cyl((-1.5, 4, 0), (-1.5, 9.2, 0), .75, .68, (54, 50, 48), 'paintS', 14); [M.cyl((-4, 1.9, s*3.4), (-4, 1.9, s*4.4), 2.5, 2.5, (112, 92, 76), 'wood', 16) for s in (-1, 1)]; return M
def gunboat(): M = Mesh(); hull(M, 23, 4, 1.0, .5, (108, 112, 108), .3, deck=(94, 96, 92)); M.box((-1.5, 1.8, 0), (7, 1.5, 2.5), (112, 116, 112), 'paintS', taper=(.9, .9)); M.box((1.2, 2.9, 0), (1.8, .9, 1.7), (112, 116, 112), 'paintS'); M.sph((5.2, 1.7, 0), 1.1, (108, 112, 108), 'paintS', 12, 7, (1.2, .6, 1)); M.cyl((6, 1.85, 0), (8.6, 2.0, 0), .08, .07, (90, 92, 90), 'steel', 8); return M
def crate(): M = Mesh(); r = np.random.default_rng(1); [M.box((r.uniform(-3, 3), .5+.9*(k % 3 == 0), r.uniform(-1.6, 1.6)), (1.5, 1, 1), tuple(np.array([128, 108, 80])*r.uniform(.8, 1.1)), 'wood', yaw=r.uniform(-.2, .2)) for k in range(12)]; return M
def tent(): M = Mesh(); M.add([[-2.5, 0, -2], [2.5, 0, -2], [2.5, 0, 2], [-2.5, 0, 2], [-2.5, 2.3, 0], [2.5, 2.3, 0]], [[0, 4, 1], [1, 4, 5], [2, 5, 3], [3, 5, 4], [0, 3, 4], [1, 5, 2]], (118, 114, 96), 'cloth'); return M
def bomb(): M = Mesh(); M.body([.9, .6, 0, -.6, -.9], [(.04, .04, .04, 0), (.18, .18, .18, 0), (.23, .23, .23, 0), (.14, .14, .14, 0), (.05, .05, .05, 0)], (84, 86, 82), 'paintS', 10); [M.box((-.95, 0, 0), (.4, .5, .03), (84, 86, 82), 'paintS', roll=a) for a in (0, 1.57)]; return M
def wreck(kind):
    M = Mesh(); src = ju52((70, 66, 62)) if kind == 'ju52' else panzer((58, 50, 46)) if kind == 'tank' else truck((60, 52, 48), False); M.join(src, tf((0, -.3 if kind != 'ju52' else 1.5, 0), roll=.12 if kind == 'ju52' else .04, pitch=-.09)); return M
# ---- 街の小物 ----
def rubpile(seed, l=13, w=8, h=2.4):
    M = Mesh(); r = np.random.default_rng(seed); col = [(104, 86, 74), (110, 100, 88), (94, 78, 70)][seed % 3]; rubble(M, w, l, h, seed, col, 60, 11)
    for _ in range(5): M.box((r.uniform(-.4, .4)*l, r.uniform(.4, 1)*h, r.uniform(-.4, .4)*w), (r.uniform(3, 7), .2, .2), (62, 50, 42), 'wood', yaw=r.uniform(0, 3), pitch=r.uniform(-.7, .7))
    return M
def debris(seed, R=9):
    M = Mesh(); r = np.random.default_rng(seed)
    for _ in range(46): a = r.uniform(0, 6.28); q = R*r.random()**.7; k = r.uniform(.12, .55); M.box((math.cos(a)*q, k*.3, math.sin(a)*q), (k*r.uniform(1, 4), k*.6, k), tuple(np.array([(104, 84, 72), (116, 106, 94), (66, 54, 46)][r.integers(3)])*r.uniform(.7, 1.1)), 'rubble', yaw=r.uniform(0, 6), pitch=r.uniform(-.3, .3))
    return M
def fence(seed, L=12.):
    M = Mesh(); r = np.random.default_rng(seed)
    for k in range(6): h = r.uniform(1.35, 1.75); M.box((-L/2 + (k+.5)*L/6, h/2, 0), (L/6*.97, h, .05), tuple(np.array([128, 116, 100])*r.uniform(.8, 1.08)), 'wood', roll=r.uniform(-.05, .05)); M.box((-L/2 + k*L/6, .9, .06), (.12, 1.8, .12), (90, 78, 66), 'wood')
    return M
def shed(seed):
    M = Mesh(); c = [(112, 98, 82), (96, 86, 76)][seed % 2]; M.box((0, 1.1, 0), (4.4, 2.2, 3.2), c, 'wood'); M.box((0, 2.35, 0), (4.9, .16, 3.8), (92, 84, 76), 'iron', roll=.10); M.box((.6, .9, 1.62), (1., 1.8, .06), tuple(np.array(c)*.7), 'wood'); return M
def pole(): M = Mesh(); M.cyl((0, -.3, 0), (0, 8.2, 0), .13, .09, (92, 78, 64), 'wood', 6); [M.box((0, y, 0), (.10, .10, 1.7), (88, 74, 60), 'wood') for y in (7.8, 7.2)]; return M
def boxcar(burnt=False, col=(118, 74, 58)):
    M = Mesh(); c = (54, 46, 42) if burnt else col; [M.cyl((x, .48, -.78), (x, .48, .78), .46, .46, (50, 46, 44), 'steel', 10) for x in (-2.6, 2.6)]; M.box((0, 1.05, 0), (7.6, .22, 2.6), (60, 54, 50), 'iron')
    if burnt: [M.box((x, 2., z), (.12, 1.9, .12), c, 'iron') for x in (-3.4, -1.2, 1.2, 3.4) for z in (-1.3, 1.3)]; M.box((-2.2, 1.7, 1.3), (2.6, 1.2, .08), c, 'iron'); M.box((0, 3., 0), (7.2, .1, .14), c, 'iron')
    else: M.box((0, 2.45, 0), (7.3, 2.6, 2.75), c, 'wood'); M.box((0, 2.3, 1.4), (1.8, 2.2, .08), tuple(np.array(c)*.82), 'wood'); M.box((0, 3.95, 0), (7.6, .35, 2.9), (92, 88, 84), 'iron', taper=(1, .55))
    return M
def loco():
    M = Mesh(); k = (44, 46, 48); [M.cyl((x, .75, -.8), (x, .75, .8), .72, .72, (70, 44, 40), 'steel', 14) for x in (-2.4, -.8, .8, 2.4)]; M.cyl((-2.6, 2.55, 0), (5.6, 2.55, 0), .92, .92, k, 'paintS', 18); M.cyl((4.7, 3.3, 0), (4.7, 4.5, 0), .30, .36, k, 'paintS', 10); M.sph((1.2, 3.5, 0), .48, k, 'paintS', 10, 6); M.box((-3.6, 2.9, 0), (2.4, 2.9, 2.9), k, 'paintS'); M.box((-3.6, 4.45, 0), (2.9, .2, 3.2), (60, 60, 60), 'iron'); M.box((.8, 1.45, 0), (9.6, .35, 2.5), (52, 50, 50), 'steel'); M.box((-8.8, 2.1, 0), (6.4, 2.4, 2.8), k, 'paintS'); [M.cyl((x, .55, -.8), (x, .55, .8), .5, .5, (56, 50, 48), 'steel', 10) for x in (-7, -10.4)]; return M
def tram(burnt=False):
    M = Mesh(); c = (60, 50, 46) if burnt else (150, 60, 48); M.box((0, 1.3, 0), (9.6, 1.2, 2.3), c, 'paintS'); M.box((0, 2.35, 0), (9.4, .9, 2.2), (48, 54, 58) if not burnt else (40, 36, 34), 'glass' if not burnt else 'iron'); M.box((0, 2.98, 0), (9.8, .35, 2.4), (196, 184, 156) if not burnt else (64, 56, 52), 'paintS', taper=(.96, .7)); M.box((0, .5, 0), (5, .5, 1.6), (50, 48, 46), 'steel'); return M
def railsec(L=25.):
    M = Mesh(); M.box((0, .10, 0), (L, .22, 3.3), (126, 116, 104), 'rubble', taper=(1, .78)); [M.box((-L/2 + (k+.5)*L/34, .24, 0), (.24, .12, 2.5), (84, 70, 58), 'wood') for k in range(34)]; [M.box((0, .38, z), (L, .15, .08), (120, 104, 92), 'steel') for z in (-.76, .76)]; return M
def trench(seed, n=6):
    M = Mesh(); r = np.random.default_rng(seed); p = [(-15 + 30*k/n, (1.6 if k % 2 else -1.6) + r.uniform(-.4, .4)) for k in range(n + 1)]
    for (a, b), (c, d) in zip(p[:-1], p[1:]):
        L = math.hypot(c-a, d-b) + .8; y = -math.atan2(d-b, c-a); m = ((a+c)/2, (b+d)/2); M.box((m[0], .10, m[1]), (L, .08, 1.15), (38, 32, 28), 'dark', yaw=y)
        for sd in (-1, 1): M.box((m[0]+math.sin(y)*sd*1.25, .32, m[1]+math.cos(y)*sd*1.25), (L, .74, 1.7), (128, 108, 84), 'rubble', yaw=y, taper=(.98, .30))
    return M
def hog(): M = Mesh(); [M.box((0, .75, 0), (2.1, .16, .16), (92, 70, 60), 'steel', yaw=a, pitch=.95) for a in (0, 2.09, 4.19)]; return M
def wallfrag(seed):
    M = Mesh(); r = np.random.default_rng(seed); nf = 2 + seed % 3; L = r.uniform(9, 18); b = max(3, round(L/3.2)); hh = np.clip(np.sin(np.linspace(.3, 2.8, b))*nf*1.05 + r.uniform(-.5, .4, b), .4, nf); m = 'brick' if seed % 2 else 'plaster'; wall(M, (-L/2, 0), (L/2, 0), 3.6, nf, b, tuple(np.array(BR[seed % 3] if seed % 2 else PL[seed % 4])*.8), m, lambda i, j: float(np.clip(hh[i]-j, 0, 1)) if 0 <= i < b else 0., True, inner=(122, 104, 92), rng=r); rubble(M, 5., L*1.05, 1.5, seed+9, (122, 102, 88), 16, 6); return M
def pier(): M = Mesh(); M.box((0, 1.25, 0), (34, .25, 4.6), (120, 104, 84), 'wood'); [M.cyl((x, -3, z), (x, 1.2, z), .17, .17, (76, 64, 54), 'wood', 6) for x in np.linspace(-16, 16, 9) for z in (-2, 2)]; return M
def build(P):
    L = Lib(); A = L.add
    for i, (w, l, nf, c, m) in enumerate([(14, 46, 4, PL[0], 'plaster'), (14, 58, 5, BR[0], 'brick'), (13, 36, 4, PL[1], 'plaster'), (13, 30, 3, BR[1], 'brick'), (12, 24, 3, PL[3], 'plaster'), (15, 70, 5, PL[2], 'plaster'), (12, 40, 3, BR[2], 'brick'), (11, 18, 2, BR[1], 'brick')]): A(f'apt{i}', apt(w, l, nf, c, m, RF[i % 4], i), 7); A(f'ruin{i}', ruin(w, l, nf, c, m, 20+i, dmg=[.45, .38, .6, .7, .75, .42, .8, .9][i]), 8)
    for i in range(6): A(f'hut{i}', hut(i), 3); A(f'hutb{i}', hut_burnt(i), 2)
    for i, (w, l, h, k) in enumerate([(36, 120, 13, 'saw'), (28, 84, 11, 'saw'), (42, 150, 17, 'mon'), (24, 60, 9, 'mon')]): A(f'hall{i}', hall(w, l, h, i, k), 12); A(f'hallr{i}', hall(w, l, h, i, k, [.62, .55, .5, .7][i]), 12)
    for i, (h, r) in enumerate([(48, 2.4), (62, 3.0), (38, 1.9)]): A(f'stack{i}', stack(h, r, i), 6); A(f'stackr{i}', stack(h, r, i, True), 6)
    A('elev', elevator(0), 14); A('elevr', elevator(1), 14); A('univ', univermag(0), 10); A('univr', univermag(1), 10); A('stat', station(0), 10); A('statr', station(1), 10); A('mill', mill(0), 9); A('millr', mill(1), 9); A('pavl', apt(13.5, 56, 4, (160, 104, 80), 'brick', RF[2], 90), 8); A('pavlr', ruin(13.5, 56, 4, (160, 104, 80), 'brick', 90, dmg=.30), 8); A('oil', tank_oil(), 8); A('oilb', tank_oil(True), 8); A('wtank', water_tank(), 6)
    for i in range(3): A(f'tree{i}', tree(i, 8+i*2), 3); A(f'treeb{i}', tree(i, 8+i*2, True), 0); A(f'bush{i}', bush(i), 2)
    A('panzer', panzer(), 2); A('t34', t34(), 2); A('truckG', truck(), 2); A('truckS', truck((108, 104, 84), False), 2); A('katy', truck((104, 104, 84), rockets=True), 2); A('half', halftrack(), 2); A('gunG', gun(), 1.5); A('gunS', gun((104, 104, 86), 3.0), 1.5); A('gunL', gun((100, 104, 98), 5.4), 1.5); A('manG', man((104, 112, 112)), .8); A('manG2', man((104, 112, 112), 1), .8); A('manS', man((122, 108, 82)), .8); A('manS2', man((122, 108, 82), 1), .8)
    A('ju87', ju87(), 3); A('he111', he111(), 5); A('ju52', ju52(), 6); A('fightS', fighter((104, 106, 88)), 2.5); A('boat', boat(), 1.5); A('barge', barge(), 4); A('tug', tug(), 4); A('gunboat', gunboat(), 3); A('crate', crate(), 2); A('tent', tent(), 2); A('bomb', bomb(), 0); A('wju52', wreck('ju52'), 5); A('wtankp', wreck('tank'), 2); A('wtruck', wreck('truck'), 2)
    for i in range(4): A(f'rub{i}', rubpile(40+i, *[(13, 8, 2.4), (18, 9, 3.2), (9, 7, 1.7), (24, 11, 3.)][i]), 2)
    for i in range(3): A(f'deb{i}', debris(60+i, [9, 6, 13][i]), 1)
    for i in range(3): A(f'fence{i}', fence(70+i), 1.5)
    for i in range(2): A(f'shed{i}', shed(i), 2)
    A('pole', pole(), 0); A('wag', boxcar(), 2); A('wagg', boxcar(False, (92, 96, 84)), 2); A('wagb', boxcar(True), 2); A('loco', loco(), 2); A('tram', tram(), 2); A('tramb', tram(True), 2); A('rail', railsec(), 0); A('hog', hog(), 1); A('pier', pier(), 2)
    for i in range(3): A(f'trench{i}', trench(80+i, 5+i), 1.5)
    for i in range(5): A(f'wallf{i}', wallfrag(90+i), 3)
    M = Mesh(); M.sph((0, 0, 0), .42, (255, 250, 236), 'fire', 8, 5); A('flare', M, 0)
    M = Mesh(); M.cyl((-4.2, 0, 0), (4.2, 0, 0), .045, .06, (255, 170, 90), 'fire', 5); A('tracer', M, 0)
    M = Mesh(); g = np.random.default_rng(5)
    for _ in range(9): c = g.uniform(-2.6, 2.6, 3); a = g.normal(size=3); a /= np.linalg.norm(a); b = np.cross(a, g.normal(size=3)); b /= np.linalg.norm(b); q = .016; M.quad(c-a*q-b*q, c+a*q-b*q, c+a*q+b*q, c-a*q+b*q, (246, 248, 252), 'snow')
    A('flakes', M, 0)
    for i in range(4): A(f'grass{i}', grass(i, straw=i == 3), 0)
    i = L.write(P); print(len(i), 'models', sum(v['tris'] for v in i.values()), 'tris'); return i
if __name__ == '__main__':
    import time; t = time.time(); P = PackW('/home/user/work/world_st'); I = build(P); P.close(); print(round(time.time() - t, 1), 's'); print({k: v['tris'] for k, v in I.items()})
