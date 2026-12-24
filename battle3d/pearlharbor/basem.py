"""港・基地・記念館の模型と、植物。"""
from ships import *
import importlib.util
_s = importlib.util.spec_from_file_location('stm', os.path.dirname(os.path.abspath(__file__)) + '/../stalingrad/models.py'); SM = importlib.util.module_from_spec(_s); _s.loader.exec_module(SM)
CO, CO2, GRN, REDT = (176, 170, 156), (150, 146, 136), (84, 104, 84), (146, 78, 60)
def quay(): # 戦艦をつなぐコンクリートの台
    M = Mesh(); M.box((0, 1.4, 0), (13, 4.4, 8), (206, 200, 184), 'conc'); M.box((0, 3.75, 0), (13.6, .5, 8.6), (214, 208, 192), 'conc'); [M.cyl((x, -4, z), (x, 0, z), .5, .5, CO2, 'conc', 10) for x in (-5, 0, 5) for z in (-3, 3)]; [M.cyl((x, 4, z), (x, 4.8, z), .35, .45, DK, 'steel', 8) for x in (-5, 5) for z in (-2.6, 2.6)]; [M.box((x, 1.2, s*4.2), (.8, 3.6, .5), (72, 60, 50), 'wood') for x in (-4.5, 0, 4.5) for s in (-1, 1)]; return M
def hangar(w=76, l=62, h=13, col=(170, 164, 148), rc=(120, 120, 116), dbl=False): # 正面は±z。かまぼこ形の屋根
    M = Mesh(); n = 14; t = np.linspace(0, np.pi, n); P = [(np.cos(a)*w/2, h*.52 + np.sin(a)**.9*h*.48) for a in t]; V = [(x, y, -l/2) for x, y in P] + [(x, y, l/2) for x, y in P]; F = []
    for i in range(n-1): F += [[i, i+1, i+n], [i+1, i+1+n, i+n]]
    M.add(V, [f[::-1] for f in F], rc, 'iron'); [M.box((s*w/2, h*.26, 0), (.6, h*.52, l), col, 'conc') for s in (-1, 1)]; [M.box((s*(w/2 + .32), h*.34, z), (.06, h*.2, 6), (38, 46, 52), 'glass') for s in (-1, 1) for z in np.arange(-l/2 + 6, l/2 - 4, 9)]
    for s in (-1, 1):
        G = [(x, y, s*(l/2 - .4)) for x, y in P] + [(0, h*.5, s*(l/2 - .4))]; M.add(G, [([i, i+1, n] if s > 0 else [i+1, i, n]) for i in range(n-1)], col, 'conc'); nb = 10; [M.box((-w/2 + 4 + (k+.5)*(w-8)/nb, h*.25, s*(l/2 - .3 - .25*(k % 2))), ((w-8)/nb - .3, h*.5, .2), (104, 110, 108), 'iron') for k in range(nb) if k not in (4, 5)]; M.box((0, h*.25, s*(l/2 - .9)), ((w-8)/nb*2, h*.5, .1), (26, 28, 30), 'dark'); [M.box((-w/2 + 4 + (k+.5)*(w-8)/nb, h*.40, s*(l/2 + .02 - .25*(k % 2))), ((w-8)/nb - 1.6, h*.10, .1), (44, 54, 62), 'glass') for k in range(nb) if k not in (4, 5)]; [M.box((sx*(w/2 - 1.5), h*.42, s*(l/2 - .5)), (6, h*.84, 5), col, 'conc') for sx in (-1, 1)]
    if dbl: Q = Mesh(); Q.join(M, tf((0, 0, -l/2))); Q.join(M, tf((0, 0, l/2 + .3))); return Q
    return M
def shop(w, l, h, seed, col=(150, 142, 126), rc=(110, 112, 110)): # 工場・倉庫: 切妻と越し屋根
    M = Mesh(); r = np.random.default_rng(seed); M.box((0, h*.42, 0), (l, h*.84, w), col, 'conc' if seed % 2 else 'iron'); hw = w/2 + .5; y0 = h*.84; ri = y0 + w*.17
    for s in (-1, 1): M.add([(-l/2 - .4, y0, s*hw), (l/2 + .4, y0, s*hw), (l/2 + .4, ri, 0), (-l/2 - .4, ri, 0)], [[0, 1, 2], [0, 2, 3]] if s > 0 else [[0, 2, 1], [0, 3, 2]], rc, 'iron')
    [M.add([(s*l/2, y0, -w/2), (s*l/2, y0, w/2), (s*l/2, ri - .1, 0)], [[0, 2, 1]] if s > 0 else [[0, 1, 2]], col, 'conc') for s in (-1, 1)]; M.box((0, ri + .4, 0), (l*.9, 2.0, w*.16), (120, 128, 130), 'glass'); M.box((0, ri + 1.55, 0), (l*.92, .35, w*.20), rc, 'iron'); k = max(3, round(l/8))
    for i in range(k):
        x = -l/2 + (i+.5)*l/k
        for s in (-1, 1): M.box((x, h*.46, s*(w/2 + .03)), (l/k*.70, h*.42, .06), (52, 62, 68), 'glass'); M.box((x, h*.46, s*(w/2 + .07)), (l/k*.70, .16, .05), col, 'paint')
    [M.box((s*(l/2 + .04), h*.30, 0), (.08, h*.58, 6.5), (84, 88, 88), 'iron') for s in (-1, 1)]; return M
def office(w, l, nf, col, rc, seed): return SM.apt(w, l, nf, col, 'plaster', rc, seed, fh=3.5)
def bungalow(seed): # 士官の家: 広いひさし、白っぽい壁
    r = np.random.default_rng(seed); M = Mesh(); w, l = 9.5 + r.uniform(-1, 1.5), 13 + r.uniform(-2, 3); wc = [(196, 190, 172), (186, 180, 160), (170, 176, 164), (200, 196, 186)][seed % 4]; rc = [(104, 78, 64), (84, 96, 84), (112, 108, 102), (126, 74, 58)][seed % 4]; M.box((0, 1.9, 0), (l, 3.0, w), wc, 'wood'); M.box((0, .35, 0), (l + 1, .7, w + 1), CO2, 'conc'); o = 1.3; a = np.array([(-l/2-o, 3.3, -w/2-o), (l/2+o, 3.3, -w/2-o), (l/2+o, 3.3, w/2+o), (-l/2-o, 3.3, w/2+o), (-l/2+w*.42, 6.0, 0), (l/2-w*.42, 6.0, 0)]); M.add(a, [[0, 4, 1], [1, 4, 5], [1, 5, 2], [2, 5, 4], [2, 4, 3], [3, 4, 0]], rc, 'iron'); M.add(a[:4], [[0, 1, 2], [0, 2, 3]], (90, 84, 76), 'wood')
    for s in (-1, 1): [M.box((x, 2.0, s*(w/2 + .03)), (1.5, 1.3, .06), (48, 56, 60), 'glass') for x in np.linspace(-l/2 + 1.8, l/2 - 1.8, 4)]; [M.box((s*(l/2 + .03), 2.0, z), (.06, 1.3, 1.5), (48, 56, 60), 'glass') for z in (-w*.25, w*.25)]
    return M
def tank(col=(168, 172, 158), r=22., h=12.2): # 石油タンク
    M = Mesh(); M.cyl((0, 0, 0), (0, h, 0), r, r, col, 'paint', 40, cap=False); M.cyl((0, h, 0), (0, h + 1.9, 0), r + .15, .5, tuple(np.array(col)*.97), 'paint', 40); [M.cyl((0, y, 0), (0, y + .12, 0), r + .12, r + .12, tuple(np.array(col)*.9), 'paint', 40, cap=False) for y in (3.0, 6.1, 9.1)]; n = 26
    for i in range(n): a, b = i/n*2.1, (i+1)/n*2.1; M.hull([(np.cos(q)*rr, h*k/n + y, np.sin(q)*rr) for q, k in ((a, i), (b, i+1)) for rr in (r + .1, r + 1.1) for y in (0, .15)], (120, 122, 116), 'steel')
    M.cyl((r*.72, h, 0), (r*.72, h + 1.7, 0), .5, .5, col, 'paintS', 8); return M
def berm(r=31., h=3.6): # タンクのまわりの土手
    M = Mesh(); n = 40; t = np.arange(n)*2*np.pi/n; R = lambda q, y: np.stack([np.cos(t)*q, np.full(n, y), np.sin(t)*q], 1); M.loft([R(r + 6, -.3), R(r + 1.2, h), R(r - 1.2, h), R(r - 6, -.3)], (122, 112, 78), 'cloth', cap=False); return M
def hammerhead(): # 大型のつち形クレーン
    M = Mesh(); c = (96, 100, 100); y = 46; s0, s1 = 8.5, 5.5
    for sx in (-1, 1):
        for sz in (-1, 1): M.cyl((sx*s0, 0, sz*s0), (sx*s1, y, sz*s1), .7, .55, c, 'paintS', 8)
    for k in range(6):
        a, b = s0 + (s1 - s0)*k/6, s0 + (s1 - s0)*(k+1)/6; ya, yb = y*k/6, y*(k+1)/6
        for i, (p, q) in enumerate([((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))]): M.cyl((p[0]*a, ya, p[1]*a), (q[0]*b, yb, q[1]*b), .22, .22, c, 'mast', 5); M.cyl((q[0]*a, ya, q[1]*a), (p[0]*b, yb, p[1]*b), .22, .22, c, 'mast', 5); M.cyl((p[0]*b, yb, p[1]*b), (q[0]*b, yb, q[1]*b), .25, .25, c, 'mast', 5)
    M.cyl((0, y, 0), (0, y + 3, 0), 6.5, 6., c, 'paint', 20); M.box((9, y + 4.2, 0), (98, 1.0, 5.4), c, 'paint')
    for s in (-1, 1): # トラス
        P = [(-40, y + 4.6), (-28, y + 11), (0, y + 14.5), (30, y + 10.5), (58, y + 5)]; [M.cyl((P[i][0], P[i][1], s*2.5), (P[i+1][0], P[i+1][1], s*2.5), .35, .35, c, 'mast', 6) for i in range(4)]
        for x in np.arange(-36, 56, 7): yt = np.interp(x, [p[0] for p in P], [p[1] for p in P]); M.cyl((x, y + 4.6, s*2.5), (x, yt, s*2.5), .16, .16, c, 'mast', 5); yn = np.interp(x + 7, [p[0] for p in P], [p[1] for p in P]); M.cyl((x, y + 4.6, s*2.5), (x + 7, yn, s*2.5), .13, .13, c, 'mast', 5)
    M.box((-33, y + 7.2, 0), (13, 5, 6.5), (110, 112, 108), 'iron'); M.box((-37, y + 2, 0), (8, 3.6, 5), CO2, 'conc'); M.box((36, y + 3.0, 0), (6, 1.8, 4), DK, 'paint'); rng_lines(M, (36, y + 3, 0), (36, 20, 0), .12, DK); M.box((36, 19, 0), (1.6, 2, 1.2), DK, 'steel'); return M
def gantry(h=26, reach=30, col=(104, 104, 92)): # 岸壁の走行クレーン
    M = Mesh(); [M.cyl((sx*5, 0, sz*4.5), (sx*2.6, h*.52, sz*2.6), .42, .36, col, 'paintS', 7) for sx in (-1, 1) for sz in (-1, 1)]; [M.box((0, y, s*3.6), (8, .4, .4), col, 'mast') for y in (h*.22,) for s in (-1, 1)]; M.cyl((0, h*.52, 0), (0, h*.58, 0), 3.4, 3.4, col, 'paint', 16); M.box((-2, h*.58 + 2.3, 0), (8, 4.6, 5), (122, 122, 110), 'iron'); M.box((2.05, h*.58 + 3, 0), (.1, 1.6, 4), (40, 48, 54), 'glass'); e = (reach, h*1.45, 0)
    for s in (-1, 1): M.cyl((2, h*.60, s*1.4), (e[0], e[1], s*.3), .20, .12, col, 'mast', 5); M.cyl((2, h*.60 + 1.8, s*1.0), (e[0], e[1] + .5, s*.2), .15, .10, col, 'mast', 5)
    for k in range(1, 9): a = k/9; b = (k+.5)/9; M.cyl((2 + (reach-2)*a, h*(.60 + .85*a), 1.4*(1-a*.8)), (2 + (reach-2)*b, h*(.60 + .85*b) + 1.6*(1-b*.7), -1.0*(1-b*.8)), .08, .08, col, 'mast', 4)
    rng_lines(M, (-4, h*.58 + 9, 0), e, .06, DK); M.cyl((-4, h*.58 + 4, 0), (-4, h*.58 + 9, 0), .2, .15, col, 'mast', 5); rng_lines(M, e, (e[0], e[1] - 14, 0), .05, DK); return M
def drydock(L=305., W=42., W2=34., dep=14.): # 地面の高さが y=0。+x が海側の口
    M = Mesh(); c = (164, 158, 144); st = 4
    for s in (-1, 1):
        for k in range(st): y0, y1 = -dep*k/st, -dep*(k+1)/st; z0 = W/2 - (W - W2)/2*k/st; z1 = z0 - (W - W2)/2/st; a, b = -L/2, L/2; P = [(a, y0, s*z0), (b, y0, s*z0), (b, y1, s*z0), (a, y1, s*z0)]; M.quad(*(P if s < 0 else P[::-1]), tuple(np.array(c)*(1 - .07*k)), 'conc'); Q = [(a, y1, s*z0), (b, y1, s*z0), (b, y1, s*z1), (a, y1, s*z1)]; M.quad(*(Q if s < 0 else Q[::-1]), c, 'conc')
        M.box((0, .25, s*(W/2 + 1.6)), (L, .7, 3.6), (184, 178, 164), 'conc')
    M.quad((-L/2, -dep, -W/2), (-L/2, -dep, W/2), (L/2, -dep, W/2), (L/2, -dep, -W/2), (120, 116, 106), 'conc'); M.quad((-L/2, 0, -W/2), (-L/2, 0, W/2), (-L/2, -dep, W/2), (-L/2, -dep, -W/2), c, 'conc'); M.box((-L/2 - 1.6, .25, 0), (3.6, .7, W + 6), (184, 178, 164), 'conc'); M.box((L/2 - 3, -dep/2 + .8, 0), (6, dep + 1.6, W), (112, 90, 78), 'paint'); [M.box((x, -dep + .9, 0), (1.6, 1.8, 3), (110, 92, 70), 'wood') for x in np.arange(-L/2 + 12, L/2 - 12, 4)]; [M.box((x, -dep*.62, s*(W2/2 + 1.6)), (.6, dep*.7, .7), CO2, 'conc') for x in np.arange(-L/2 + 8, L/2 - 8, 12) for s in (-1, 1)]; return M
def floatdock(L=146., W=34.): # 浮きドック（水を抜いて船をのせた状態）
    M = Mesh(); c = (104, 98, 92); M.box((0, -.2, 0), (L, 4.4, W), c, 'hull', top=(124, 116, 104)); [M.box((0, 8.4, s*(W/2 - 2.3)), (L*.94, 13, 4.6), c, 'hull', top=(120, 112, 100)) for s in (-1, 1)]; [M.box((x, 2.9, 0), (1.4, 1.6, 2.6), (110, 92, 70), 'wood') for x in np.arange(-L*.44, L*.44, 4)]; [M.join(gantry(15, 13), tf((x, 14.9, s*(W/2 - 2.3)), 1.57*s, sc=.62)) for x, s in ((-20, 1), (30, -1))]; [M.box((x, 16, s*(W/2 - 2.3)), (5, 2.4, 3), (120, 118, 108), 'paint') for x in (-L*.4, L*.4) for s in (-1, 1)]; return M
def watertower(chk=True, h=34.):
    M = Mesh(); c = (110, 112, 110); [M.cyl((np.cos(a)*7.5, 0, np.sin(a)*7.5), (np.cos(a)*4.6, h, np.sin(a)*4.6), .32, .26, c, 'paintS', 7) for a in np.arange(6)*np.pi/3]
    for k in range(4):
        r0, r1 = 7.5 - 2.9*k/4, 7.5 - 2.9*(k+1)/4
        for i in range(6): a, b = i*np.pi/3, (i+1)*np.pi/3; M.cyl((np.cos(a)*r0, h*k/4, np.sin(a)*r0), (np.cos(b)*r1, h*(k+1)/4, np.sin(b)*r1), .08, .08, c, 'mast', 4); M.cyl((np.cos(b)*r0, h*k/4, np.sin(b)*r0), (np.cos(a)*r1, h*(k+1)/4, np.sin(a)*r1), .08, .08, c, 'mast', 4)
    n = 16
    for j in range(3):
        for i in range(n): a, b = i*2*np.pi/n, (i+1)*2*np.pi/n; y0, y1 = h + j*3.2, h + (j+1)*3.2; R = 6.; col = ((176, 74, 60) if (i//2 + j) % 2 else (206, 204, 196)) if chk else (158, 162, 154); M.quad((np.cos(b)*R, y0, np.sin(b)*R), (np.cos(a)*R, y0, np.sin(a)*R), (np.cos(a)*R, y1, np.sin(a)*R), (np.cos(b)*R, y1, np.sin(b)*R), col, 'paint')
    M.cyl((0, h + 9.6, 0), (0, h + 12.4, 0), 6.2, .3, (170, 172, 166), 'paint', 20); M.cyl((0, h - 1.6, 0), (0, h, 0), 2, 6, c, 'paint', 20); M.cyl((0, 0, 0), (0, h, 0), .7, .7, c, 'paintS', 8); return M
def ctower(): # 飛行場の管制塔
    M = Mesh(); M.box((0, 4, 0), (14, 8, 12), CO, 'conc'); c = (196, 120, 70)
    for k in range(7):
        a, b = 2.9 - .16*k, 2.9 - .16*(k+1); y0, y1 = 8 + 4.2*k, 8 + 4.2*(k+1); cc = c if k % 2 else (206, 204, 196)
        for p, q in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))): M.cyl((p[0]*a, y0, p[1]*a), (p[0]*b, y1, p[1]*b), .16, .16, cc, 'mast', 5); M.cyl((p[0]*a, y0, p[1]*a), (q[0]*b, y1, q[1]*b), .08, .08, cc, 'mast', 4); M.cyl((p[0]*b, y1, p[1]*b), (q[0]*b, y1, q[1]*b), .10, .10, cc, 'mast', 4)
    y = 8 + 4.2*7; M.box((0, y + .2, 0), (6.6, .4, 6.6), CO2, 'paint'); M.plan([(np.cos(a)*2.9, np.sin(a)*2.9) for a in np.arange(8)*np.pi/4], y + .4, y + 1.5, (200, 198, 188), 'paint'); M.plan([(np.cos(a)*2.8, np.sin(a)*2.8) for a in np.arange(8)*np.pi/4], y + 1.5, y + 3.3, (44, 58, 66), 'glass', 1.1); M.plan([(np.cos(a)*3.4, np.sin(a)*3.4) for a in np.arange(8)*np.pi/4], y + 3.3, y + 3.9, (200, 198, 188), 'paint', .8); M.cyl((0, y + 3.9, 0), (0, y + 9, 0), .08, .05, DK, 'mast', 5); return M
def hicktower(): M = Mesh(); P = lambda r: [(np.cos(a)*r, np.sin(a)*r) for a in np.arange(8)*np.pi/4 + np.pi/8]; c = (206, 196, 170); M.plan(P(7.5), 0, 9, c, 'plaster', .92); M.plan(P(5.2), 9, 40, c, 'plaster', .94); M.plan(P(5.6), 40, 42, (220, 212, 190), 'plaster'); M.plan(P(4.2), 42, 48, c, 'plaster', .96); M.plan(P(4.7), 48, 51, REDT, 'paint', .15); [M.box((np.cos(a)*4.82, 30, np.sin(a)*4.82), (.2, 10, 1.0), (70, 66, 60), 'glass', yaw=-a) for a in np.arange(8)*np.pi/4]; return M
def subtower(): M = Mesh(); M.box((0, 5, 0), (20, 10, 16), CO, 'conc'); M.cyl((0, 0, 0), (0, 32, 0), 3.4, 3.4, (190, 184, 168), 'conc', 20); M.box((3.6, 16, 0), (3.2, 32, 3.4), (180, 174, 158), 'conc'); M.cyl((0, 32, 0), (0, 36, 0), 5.2, 5.2, (196, 190, 176), 'conc', 18); M.cyl((0, 36, 0), (0, 38, 0), 5.5, .4, (120, 110, 100), 'iron', 18); return M
def radar(): # 移動式の対空レーダー（SCR-270 の形）
    M = Mesh(); c = (96, 100, 84); M.box((0, 1.15, 0), (6.4, .5, 2.5), c, 'paintS'); [M.cyl((x, .5, s*1.1 - .15), (x, .5, s*1.1 + .15), .5, .5, (36, 36, 36), 'dark', 12) for x in (-2.2, -1.1, 2.4) for s in (-1, 1)]; hx = 13.5
    for sx in (-1, 1):
        for sz in (-1, 1): M.cyl((sx*.9, 1.4, sz*.9), (sx*.55, hx*.52, sz*.55), .07, .06, c, 'mast', 5)
    for k in range(5):
        a, b = .9 - .07*k, .9 - .07*(k+1); y0, y1 = 1.4 + k*1.12, 1.4 + (k+1)*1.12
        for p, q in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))): M.cyl((p[0]*a, y0, p[1]*a), (q[0]*b, y1, q[1]*b), .035, .035, c, 'mast', 4)
    y0, y1 = 5.5, 17.; w = 4.6 # 格子状のアンテナ
    for z in np.linspace(-w, w, 5): M.cyl((0, y0, z), (0, y1, z), .05, .05, c, 'mast', 5)
    for y in np.linspace(y0, y1, 9): M.cyl((0, y, -w), (0, y, w), .05, .05, c, 'mast', 5); [M.cyl((.9, y, z - 1.0), (.9, y, z + 1.0), .035, .035, (170, 172, 166), 'mast', 4) for z in (-3.4, -1.15, 1.15, 3.4)]; [M.cyl((0, y, z), (.9, y, z), .03, .03, c, 'mast', 4) for z in (-3.4, -1.15, 1.15, 3.4)]
    for z in np.linspace(-w, w, 24): M.cyl((-.1, y0, z), (-.1, y1, z), .012, .012, (150, 152, 146), 'mast', 3)
    return M
def van(): M = Mesh(); M.join(SM.truck((96, 100, 84), True)); return M
def palm(seed, h=11.): # ココヤシ
    r = np.random.default_rng(seed); M = Mesh(); lean = r.uniform(.4, 2.4); az = r.uniform(0, 6.28); f = lambda t: np.array([np.cos(az)*lean*t*t, h*t, np.sin(az)*lean*t*t]); K = 7; [M.cyl(f(k/K), f((k+1)/K), .26 - .11*k/K + (.10 if k == 0 else 0), .26 - .11*(k+1)/K, (112, 100, 84), 'wood', 7, cap=False) for k in range(K)]; c0 = f(1.); n = 17
    for i in range(n):
        a = i*2.4 + r.uniform(-.2, .2); el = 1.15 - 1.75*i/n + r.uniform(-.1, .1); L = r.uniform(3.6, 4.6); p = c0.copy(); d = np.array([np.cos(a)*np.cos(el), np.sin(el), np.sin(a)*np.cos(el)]); sd = np.array([-np.sin(a), 0, np.cos(a)]); g = np.array([70, 92, 42]) * r.uniform(.8, 1.2) if i < n - 3 else np.array([122, 104, 62]); S = 6; pts = [p]
        for k in range(S): d = d + np.array([0, -.21, 0]); d /= np.linalg.norm(d); p = p + d*L/S; pts.append(p)
        for k in range(S):
            w0, w1 = [np.sin(np.pi*min(1, .12 + .86*q/S))**.7*.62 for q in (k, k+1)]; A, B = pts[k], pts[k+1]; dn = np.array([0, -.42, 0])
            for s in (-1, 1): # 葉は中央の軸から左右へ少し垂れる。すき間をあけて切れこみに見せる
                for q in (0, .5): a0 = A + (B - A)*q; b0 = A + (B - A)*(q + .40); w = w0 + (w1 - w0)*q; M.add([a0, b0, b0 + s*sd*w + dn*w + (B - A)*.35, a0 + s*sd*w + dn*w + (B - A)*.30], [[0, 1, 2], [0, 2, 3]], tuple(g), 'leaf' if 'leaf' in MATS else 'tree')
    return M
def memorial(): # アリゾナ記念館: 中央が低く、両端が高い白い橋の形（全長56m）
    M = Mesh(); c = (232, 232, 228); L = 56.; hw = 5.5; xs = np.linspace(-L/2, L/2, 29); sag = lambda x: (abs(x)/(L/2))**1.8; top = lambda x: 4.7 + 1.9*sag(x); bot = lambda x: 1.9 + .55*sag(x)*0; w = lambda x: hw*(.82 + .18*sag(x)); q = lambda a, b, d, e, m='plaster': M.quad(a, b, d, e, c, m)
    for i in range(28):
        a, b = xs[i], xs[i+1]; mid = (a+b)/2; win = abs(mid) < 13.5 and i % 2 == 0
        for s in (-1, 1):
            f = (lambda *p: q(*(p if s > 0 else p[::-1]))); Y = lambda x, k: bot(x) + (top(x) - bot(x))*k
            if win: f((a, Y(a, 0), s*w(a)), (b, Y(b, 0), s*w(b)), (b, Y(b, .22), s*w(b)), (a, Y(a, .22), s*w(a))); f((a, Y(a, .80), s*w(a)), (b, Y(b, .80), s*w(b)), (b, Y(b, 1), s*w(b)), (a, Y(a, 1), s*w(a)))
            else: f((a, Y(a, 0), s*w(a)), (b, Y(b, 0), s*w(b)), (b, Y(b, 1), s*w(b)), (a, Y(a, 1), s*w(a)))
        if not win: q((a, top(a), -w(a)), (a, top(a), w(a)), (b, top(b), w(b)), (b, top(b), -w(b)))
        else: [q((a, top(a), s*w(a)*k0), (a, top(a), s*w(a)*k1), (b, top(b), s*w(b)*k1), (b, top(b), s*w(b)*k0)) if s > 0 else q((a, top(a), s*w(a)*k1), (a, top(a), s*w(a)*k0), (b, top(b), s*w(b)*k0), (b, top(b), s*w(b)*k1)) for s in (-1, 1) for k0, k1 in ((.55, 1.),)]
        q((a, bot(a), w(a)), (a, bot(a), -w(a)), (b, bot(b), -w(b)), (b, bot(b), w(b)))
    for s in (-1, 1): x = s*L/2; P = [(x, bot(x), -w(x)), (x, bot(x), w(x)), (x, top(x), w(x)), (x, top(x), -w(x))]; M.quad(*(P[::-1] if s > 0 else P), c, 'plaster')
    for s in (-1, 1): M.box((s*15, 1.3, 0), (2.2, 1.3, 13), (214, 212, 204), 'conc'); [M.cyl((s*15, -11, z), (s*15, 1, z), .8, .8, (190, 186, 176), 'conc', 12) for z in (-8.2, 8.2)]; M.box((s*15, .9, 0), (1.8, 1.0, 18.4), (214, 212, 204), 'conc')
    M.box((-L/2 - 9, .7, 0), (14, .7, 8), (206, 202, 192), 'conc'); [M.cyl((-L/2 - 9 + a, -11, b), (-L/2 - 9 + a, .4, b), .4, .4, (190, 186, 176), 'conc', 8) for a in (-6, 6) for b in (-3, 3)]; M.box((-L/2 - 2, 1.2, 0), (6, .4, 4), (206, 202, 192), 'conc'); return M
def arizwreck(): # 水の下に残る船体。甲板は水面の下2〜3m
    M = Mesh(); r = np.random.default_rng(4); c, k = (92, 88, 66), (74, 78, 58); H = Hull(M, 185, 29.6, 6.4, 8.8, c, bow=.36, stern=.27, sheer=.2, shs=0, rake=.022, flare=.3, tr=.3, deck=(104, 98, 72), dm='cloth', bot=(80, 74, 58), m='cloth'); [M.cyl((x, 5.5, 0), (x, y, 0), 4.7, 4.7, (128, 96, 66), 'cloth', 26, cap=False) for x, y in ((54, 7.2), (-38, 10.2), (-55.5, 7.8))]; [M.cyl((x, 6.45, 0), (x, 6.5, 0), 4.6, 4.6, (34, 34, 28), 'dark', 24) for x in (54, -38, -55.5)]; M.plan([(26, -6), (30, 0), (26, 6), (14, 12.4), (-22, 12.4), (-30, 7), (-30, -7), (-22, -12.4), (14, -12.4)], 6.4, 7.6, k, 'cloth')
    for _ in range(130): x, z = r.uniform(-86, 62), r.uniform(-12, 12); z *= H.side(x, 6)/14.8; M.box((x, 6.5 + r.uniform(0, .5), z), (r.uniform(.6, 5), r.uniform(.2, 1.1), r.uniform(.4, 2.4)), tuple(np.array(k)*r.uniform(.6, 1.35)), 'cloth', yaw=r.uniform(0, 3), roll=r.uniform(-.2, .2))
    [M.box((r.uniform(24, 62), 6.8 + r.uniform(-.5, 1.6), r.uniform(-11, 11)), (r.uniform(4, 12), .4, r.uniform(2, 6)), tuple(np.array((112, 88, 62))*r.uniform(.6, 1.2)), 'cloth', yaw=r.uniform(0, 3), roll=r.uniform(-.7, .7), pitch=r.uniform(-.4, .4)) for _ in range(34)]; return M
def salvage(n=21, L=112., R=14.2, H=11.5): # 横倒しの船を起こす21組の支柱（船体の上に立てる）。z=0 が船体の頂き、綱は +z 側（陸）へ
    M = Mesh(); c = (120, 98, 72)
    for i in range(n): x = (i/(n-1) - .5)*L; [M.cyl((x + s*1.6, -1.5, dz), (x, H, 1.5), .32, .26, c, 'wood', 6) for s in (-1, 1) for dz in (-5, 5)]; M.box((x, H, 1.5), (3.2, .5, 1.0), c, 'wood'); rng_lines(M, (x, H, 1.5), (x*1.04, -11.0, 150), .10, (60, 58, 56)); rng_lines(M, (x, H, 1.5), (x, -1, -13.5), .10, (60, 58, 56)); M.box((x*1.04, -11.4, 153), (3, 2.6, 5), (112, 108, 96), 'paintS')
    return M
