"""艦船の模型。+x=船首、y=0 が水面、+z=右舷。単位 m。旗や国の標識はつけない。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../tools')
import numpy as np
from mesh import *
G1, G2, TEAK, CAP, BOT = (88, 94, 101), (116, 122, 128), (128, 114, 95), (40, 42, 44), (98, 52, 44) # 米艦: 船体、上部、甲板、煙突の先、船底
J1, J2, JDK, FDK = (82, 88, 91), (92, 98, 101), (120, 104, 84), (146, 124, 94) # 日本艦: 船体、上部、甲板、飛行甲板
WH, DK, CAN = (206, 206, 200), (34, 36, 38), (196, 190, 174)
US = np.r_[0, .012, .035, .07, .115, .17, .235, np.linspace(.31, .66, 6), np.linspace(.71, .965, 9), .985, 1.]
class Hull:
    """船体。side(x, y) で舷側の位置を返すので、窓や砲座を外板に沿って置ける"""
    def __init__(s, M, L, B, D, T, col, bow=.34, stern=.24, sheer=2.0, shs=.3, rake=.03, flare=.42, deck=TEAK, dm='deck', tr=.45, bot=BOT, ports=0, m='hull', knuckle=None, cutx=None):
        s.L, s.B, s.D, s.T = L, B, D, T; s.bow, s.stern, s.sheer, s.shs, s.rake, s.flare, s.tr = bow, stern, sheer, shs, rake, flare, tr; us = US; ys = [1., .55, .10, -.02, -.55, -.92, -1.]; R = []; C = []
        for u in us:
            p = []
            for y in ys: x, yy, b = s.at(u, y); p.append((x, yy, -b))
            for y in ys[-2::-1]: x, yy, b = s.at(u, y); p.append((x, yy, b))
            R.append(p)
        R = np.array(R); k, n, _ = R.shape; f = []; c = []; cl = [col, col, DK, bot, bot, bot]; cl = cl + cl[::-1]
        for i in range(k - 1):
            for j in range(n - 1): a = i*n+j; b = a+n; f += [[a, b, a+1], [b, b+1, a+1]]; c += [cl[j]] * 2
        M.add(R.reshape(-1, 3), f, np.array(c), m, 1); v = R[0]; cc = v.mean(0); M.add(np.vstack([cc, v]), [[0, i+1, i+2] for i in range(n-1)], col, m)
        P = R[:, 0]; S = R[:, -1]; V = np.concatenate([P, S]); f = []
        for i in range(k - 1): f += [[i, i+k, i+k+1], [i, i+k+1, i+1]]
        M.add(V, f, deck, dm); s.M = M
        # 甲板の縁（へり）
        for q, sg in ((P, 1), (S, -1)):
            a = q[:-1]; b = q[1:]; up = np.array([0, .55, 0]); V = np.concatenate([a, b, b + up, a + up]); m_ = len(a); i = np.arange(m_); f = np.concatenate([np.stack([i, i+m_, i+2*m_], 1), np.stack([i, i+2*m_, i+3*m_], 1)]); M.add(V, f if sg < 0 else f[:, ::-1], tuple(np.array(col) * 1.05), m)
        for r in range(ports): s.ports(D * (.62 - .30 * r), -L*.40, L*.36, 3.1)
    def f(s, u, wl):
        bow = s.bow * (1.12 if wl else 1.); p = 1.55 if wl else 2.1; b = 1. if u < 1 - bow else 1 - ((u - 1 + bow) / bow) ** p; q = s.stern * (1.05 if wl else 1.); t = max(0., (q - u) / q); return max(b, 0.) * np.sqrt(max(0., 1 - (1 - (s.tr * (.35 if wl else 1.)) ** 2) * t ** 2.2))
    def at(s, u, y): # y: 1=甲板 0=水面 -1=船底
        bd, bw = s.f(u, 0), s.f(u, 1); t = max(y, 0); b = bw + (bd - bw) * t ** (1 + s.flare); b = b if y >= 0 else bw * np.sqrt(max(0., 1 - (-y) ** 5)) * (1 - .16 * -y) if y > -1 else 0.; e = np.clip((u - .55) / .45, 0, 1); yy = y * s.D + (s.sheer * e ** 2.2 + s.shs * np.clip((.25 - u) / .25, 0, 1) ** 2) * t if y >= 0 else y * s.T; ov = s.rake * s.L * np.clip((u - .72) / .28, 0, 1) ** 2 * t - .012 * s.L * np.clip((.1 - u) / .1, 0, 1) * (1 - t); return (u - .5) * s.L * (1 - s.rake * .6) + ov, yy, b * s.B / 2
    def side(s, x, y): u = np.clip(x / (s.L * (1 - s.rake * .6)) + .5, 0, 1); return s.at(u, np.clip(y / s.D, 0, 1))[2]
    def deck(s, x): u = np.clip(x / (s.L * (1 - s.rake * .6)) + .5, 0, 1); return s.at(u, 1.)[1]
    def ports(s, y, x0, x1, dx, w=.42, col=(20, 24, 28)):
        for x in np.arange(x0, x1, dx):
            for sg in (-1, 1): z = s.side(x, y) + .035; z2 = s.side(x + w, y) + .035; a, b, c, d = (x, y, sg*z), (x+w, y, sg*z2), (x+w, y+w, sg*z2), (x, y+w, sg*z); s.M.quad(*((a, b, c, d) if sg > 0 else (b, a, d, c)), col, 'glass')
def turret(M, x, y, d=1, n=3, L=9.2, W=9.0, H=2.7, bar=5.0, gl=12.5, gr=.36, col=G2, sep=2.1, el=.03, brl=True, top=None, yaw=0.):
    q = Mesh(); q.hull([(L*.46, 0, -W*.33), (L*.46, 0, W*.33), (L*.38, H*.92, -W*.30), (L*.38, H*.92, W*.30), (L*.10, 0, -W*.5), (L*.10, 0, W*.5), (0, H, -W*.45), (0, H, W*.45), (-L*.50, 0, -W*.42), (-L*.50, 0, W*.42), (-L*.50, H*.94, -W*.38), (-L*.50, H*.94, W*.38)], col, 'paint')
    if top is not None: q.box((-L*.05, H*1.005, 0), (L*.62, .06, W*.70), top, 'paint')
    for i in range(n): z = (i - (n-1)/2) * sep; q.cyl((L*.36, H*.50, z), (L*.62, H*.50 + gl*.0, z), gr*1.9, gr*1.5, col, 'paintS', 10); q.cyl((L*.45, H*.50, z), (L*.45 + gl, H*.50 + gl*el, z), gr*1.15, gr*.72, tuple(np.array(col)*.92), 'paintS', 10)
    for sg in (-1, 1): q.box((-L*.18, H*.86, sg*W*.44), (2.2, .75, .9), col, 'paint') # 測距儀の耳
    if brl: M.cyl((x, y - bar, 0), (x, y + .05, 0), W*.42, W*.42, tuple(np.array(col)*.94), 'paint', 26)
    M.join(q, tf((x, y, 0), yaw=(0 if d > 0 else np.pi) + yaw))
def rng_lines(M, a, b, r, col, m='mast', n=4): M.cyl(a, b, r, r, col, m, n, cap=False)
def cage(M, x, y0, y1, r0, r1, col, n=18): # 米戦艦のかご型マスト
    P = lambda t, a: (x + (r0 + (r1 - r0) * (1 - (1 - t) ** 1.7)) * np.cos(a), y0 + (y1 - y0) * t, (r0 + (r1 - r0) * (1 - (1 - t) ** 1.7)) * np.sin(a)); K = 7
    for s in (-1, 1):
        for i in range(n):
            a = i * 2 * np.pi / n
            for k in range(K): rng_lines(M, P(k/K, a + s*k/K*2.3), P((k+1)/K, a + s*(k+1)/K*2.3), .085, col)
    for k in range(1, K + 1): t = k/K; pts = [P(t, a) for a in np.linspace(0, 2*np.pi, 17)]; [rng_lines(M, pts[i], pts[i+1], .07, col) for i in range(16)]
def tripod(M, x, y0, y1, sp, dx, col, r=.55): M.cyl((x, y0, 0), (x, y1, 0), r, r*.8, col, 'paintS', 10); [M.cyl((x + dx, y0, s*sp), (x + dx*.10, y1 - 1, s*.7), r*.72, r*.55, col, 'paintS', 8) for s in (-1, 1)]
def top3(M, x, y, col, w=6.2, lv=3): # 射撃指揮所
    for k in range(lv): M.box((x, y + k*2.7 + 1.0, 0), (w - k*.55, 1.25, w - k*.45), col, 'paint'); M.box((x, y + k*2.7 + 2.1, 0), (w - 1.1 - k*.5, 1.2, w - 1.0 - k*.5), (30, 36, 42), 'glass'); M.box((x, y + k*2.7 + 2.82, 0), (w + .3 - k*.5, .25, w + .3 - k*.5), col, 'paint')
    M.cyl((x, y + lv*2.7, 0), (x, y + lv*2.7 + 9, 0), .14, .06, col, 'mast', 5); M.box((x, y + lv*2.7 + 4, 0), (.12, .12, 7.), col, 'mast')
def funnel(M, x, y0, y1, a, b, col, cap=CAP, lean=0., n=22, holes=True):
    t = np.arange(n)*2*np.pi/n; ring = lambda y, k, dx: np.stack([x + dx + np.cos(t)*a*k, np.full(n, y), np.sin(t)*b*k], 1); h = y1 - y0; S = [ring(y0, 1.06, 0), ring(y0 + h*.25, 1., lean*.25), ring(y1 - h*.16, 1., lean*.84), ring(y1 - h*.16 + .05, 1.05, lean*.84), ring(y1, 1.05, lean)]; q = Mesh(); q.loft([s[::-1] for s in S], [col, col, cap, cap], 'paint', cap=False); M.join(q)
    I = [ring(y1, 1.05, lean), ring(y1, .86, lean), ring(y1 - 1.6, .82, lean*.95)]; q = Mesh(); q.loft([s[::-1] for s in I], [cap, (14, 14, 14)], 'dark', cap=False); M.join(q); c = I[2]; M.add(np.vstack([c.mean(0), c]), [[0, (i+1) % n + 1, i+1] for i in range(n)], (8, 8, 8), 'dark')
def deckhouse(M, x, y, z, l, h, w, col, win=True, m='paint', wy=.58, wh=.75, cap=True):
    M.box((x, y + h/2, z), (l, h, w), col, m)
    if cap: M.box((x, y + h + .06, z), (l + .5, .14, w + .5), tuple(np.array(col)*.9), 'paint')
    if win:
        for s in (-1, 1): M.box((x, y + h*wy, z + s*(w/2 + .015)), (l*.90, wh, .03), (26, 31, 36), 'glass')
        M.box((x + l/2 + .015, y + h*wy, z), (.03, wh, w*.86), (26, 31, 36), 'glass')
def aagun(M, x, y, z, col, L=3.2, el=.7, sh=True, s=1): M.cyl((x, y, z), (x, y + .9, z), .55, .35, col, 'paintS', 8); M.cyl((x, y + 1.1, z), (x + .2, y + 1.1 + L*np.sin(el), z + s*L*np.cos(el)), .11, .07, col, 'paintS', 6); sh and M.box((x, y + 1.15, z + s*.25), (1.6, 1.1, .12), col, 'paint')
def lifeboat(M, x, y, z, l=9., col=(150, 150, 144), yaw=0.): q = Mesh(); t = np.linspace(-1, 1, 7); w = np.sqrt(1 - t**2*.92); q.loft([np.array([(tt*l/2, 1.1, -ww*l*.14), (tt*l/2, .3, -ww*l*.10), (tt*l/2, 0, 0), (tt*l/2, .3, ww*l*.10), (tt*l/2, 1.1, ww*l*.14)]) for tt, ww in zip(t, w)], col, 'paintS'); M.join(q, tf((x, y, z), yaw))
def crane(M, x, y, z, h, reach, col, yaw=0., up=.5): q = Mesh(); q.cyl((0, 0, 0), (0, h, 0), .5, .32, col, 'paintS', 8); e = np.array([reach*np.cos(up), h*.35 + reach*np.sin(up), 0]); q.cyl((0, h*.35, 0), e, .34, .18, col, 'paintS', 6); rng_lines(q, (0, h, 0), e, .05, DK); rng_lines(q, e, e - np.array([0, reach*.4, 0]), .04, DK); M.join(q, tf((x, y, z), yaw))
def floatplane(M, x, y, z, yaw=0., col=(98, 108, 118)): q = Mesh(); q.body([4.2, 3.6, 1., -2., -5.], [(.5, .5, .5, 1.9), (.62, .62, .62, 1.9), (.6, .75, .62, 1.95), (.42, .6, .4, 2.05), (.06, .2, .08, 2.25)], col, 'paint', 10); q.body([4.6, 3.6, 0, -4.], [(.1, .1, .1, .45), (.4, .3, .4, .4), (.42, .3, .42, .4), (.05, .1, .05, .5)], (150, 156, 160), 'paint', 8); [q.wing((1.7, 1.75, s*.4), (1.3, 1.95, s*5.4), 1.9, 1.3, .22, .12, col, n=5) for s in (-1, 1)]; [q.wing((-3.9, 2.15, s*.1), (-4.1, 2.15, s*1.9), 1.2, .8, .1, .05, col, n=5) for s in (-1, 1)]; q.wing((-3.9, 2.2, 0), (-4.5, 3.5, .001), 1.4, .8, .1, .05, col, n=5); [q.cyl((xx, .7, 0), (xx*.8, 1.5, 0), .07, .07, DK, 'steel', 5) for xx in (2, -1)]; M.join(q, tf((x, y, z), yaw))
def catapult(M, x, y, z, yaw, col=G1, plane=True): q = Mesh(); q.box((0, .55, 0), (20, .7, 1.3), col, 'paint'); q.cyl((0, -.6, 0), (0, .3, 0), 1.5, 1.5, col, 'paint', 14); plane and floatplane(q, 1, .9, 0); M.join(q, tf((x, y, z), yaw))
def awning(M, x, y, z, l, w, col=CAN): # 甲板の日よけの布
    xs = np.linspace(-l/2, l/2, 9); V = []; F = []
    for i, xx in enumerate(xs): sag = .22*(i % 2); V += [(x+xx, y - sag, z - w/2), (x+xx, y + 1.1 - sag, z), (x+xx, y - sag, z + w/2)]
    for i in range(8): a = i*3; F += [[a, a+1, a+4], [a, a+4, a+3], [a+1, a+2, a+5], [a+1, a+5, a+4]]
    M.add(V, F, col, 'cloth'); [M.cyl((x+xx, y - 2.6, z + s*w/2), (x+xx, y, z + s*w/2), .05, .05, DK, 'mast', 4) for xx in xs[::2] for s in (-1, 1)]
def battleship(kind='penn', L=185., B=29.6, aw=False, rolled=False):
    """1941年の米戦艦。penn=三脚マスト・三連装4基 / nev=三脚・三連装2+連装2 / tenn=かごマスト・三連装 / wv=かごマスト・連装"""
    M = Mesh(); D = 6.4; H = Hull(M, L, B, D, 8.8, G1, bow=.36, stern=.27, sheer=2.0, shs=.0, rake=.022, flare=.30, tr=.30, ports=1); fx, ax = L*.292, -L*.300; n = {'penn': (3, 3, 3, 3), 'nev': (3, 2, 2, 3), 'tenn': (3, 3, 3, 3), 'wv': (2, 2, 2, 2)}[kind]; big = kind == 'wv'; gl = 13.4 if not big else 14.6; tc = G2
    turret(M, fx, H.deck(fx) + 2.2, 1, n[0], bar=3, gl=gl, gr=.36 if not big else .42, col=tc, sep=2.2 if n[0] == 3 else 2.9); turret(M, fx - 17.2, H.deck(fx-17) + 5.4, 1, n[1], bar=6, gl=gl, gr=.36 if not big else .42, col=tc, sep=2.2 if n[1] == 3 else 2.9); turret(M, ax + 17.2, D + 5.2, -1, n[2], bar=6, gl=gl, gr=.36 if not big else .42, col=tc, sep=2.2 if n[2] == 3 else 2.9); turret(M, ax, D + 2.0, -1, n[3], bar=3, gl=gl, gr=.36 if not big else .42, col=tc, sep=2.2 if n[3] == 3 else 2.9)
    # 上部構造
    M.plan([(26, -6), (30, 0), (26, 6), (14, 12.4), (-22, 12.4), (-30, 7), (-30, -7), (-22, -12.4), (14, -12.4)], D, D + 3.0, G2, 'paint'); M.box((-3, D + 3.06, 0), (44, .1, 23), TEAK, 'deck'); deckhouse(M, 4, D + 3.1, 0, 34, 2.7, 11.5, G2)
    for x in np.arange(-19, 14, 7.6): # 副砲の砲郭
        for s in (-1, 1): M.cyl((x, D + 1.6, s*12.35), (x + .4, D + 1.8, s*17.4), .16, .11, G1, 'paintS', 6); M.box((x, D + 1.6, s*12.45), (2.6, 2.0, .5), G1, 'paint')
    M.cyl((23.5, D + 2.9, 0), (23.5, D + 9.2, 0), 2.6, 2.6, G2, 'paint', 16); deckhouse(M, 17.6, D + 5.8, 0, 9.5, 2.7, 11.4, G2); deckhouse(M, 16.8, D + 8.6, 0, 8, 2.7, 9.0, G2); deckhouse(M, 16.0, D + 11.4, 0, 6.4, 2.6, 7.4, G2); [M.box((16.5, D + 8.7, s*6.2), (6, .9, 1.6), G2, 'paint') for s in (-1, 1)]
    if kind in ('penn', 'nev'):
        tripod(M, 13.2, D + 3, D + 27.5, 4.6, -7.0, G1, .62); top3(M, 13.2, D + 27, G2); tripod(M, -19.5, D + 3, D + 22.5, 4.4, 6.0, G1, .58); top3(M, -19.5, D + 22, G2, 5.6, 2 if kind == 'penn' else 3); [M.box((13.2, D + y, 0), (4.6, .3, 5.6), G2, 'paint') for y in (17, 21.5)]
    else: cage(M, 13.0, D + 3, D + 29, 4.1, 2.1, G1); top3(M, 13.0, D + 28.6, G2, 5.4, 2); cage(M, -21, D + 3, D + 28, 4.0, 2.1, G1); top3(M, -21, D + 27.6, G2, 5.4, 2)
    if kind in ('tenn', 'wv'): [funnel(M, x, D + 3, D + 19.5, 2.5, 3.1, G2) for x in (3.4, -5.4)]
    else: funnel(M, -1.5, D + 3, D + 20.5, 3.6, 4.4, G2); M.box((-1.5, D + 9, 0), (9.4, 5.6, 9.2), G2, 'paint')
    for x in (9, 1.5, -6, -13.5): [aagun(M, x, D + 5.95, s*10.2, G1, 3.6, .55, True, s) for s in (-1, 1)]
    for x, z in ((-9, 8.0), (-9, -8.0), (-15.5, 7.4), (-15.5, -7.4)): lifeboat(M, x, D + 3.2, z, 11, (140, 142, 138)); lifeboat(M, x, D + 4.3, z*.94, 9, (150, 150, 146))
    [crane(M, -12.5, D + 3.1, s*10.6, 13, 15, G1, yaw=s*-2.4, up=.62) for s in (-1, 1)]; catapult(M, ax + 17.2, D + 8.2, 0, np.pi*.97, G1); catapult(M, -L*.455, D + .7, 0, 2.6, G1); crane(M, -L*.487, D, 0, 6, 12, G1, yaw=2.6, up=.75)
    [M.box((x, H.deck(x) + .5, z), (2.4, 1.0, 1.8), G2, 'paint') for x, z in ((L*.40, 0), (L*.385, 2.6), (L*.385, -2.6), (-L*.40, 5), (-L*.40, -5), (-L*.36, 0))]; M.cyl((L*.485, H.deck(L*.485), 0), (L*.495, H.deck(L*.485) + 7, 0), .08, .05, G2, 'mast', 5); M.cyl((-L*.488, D, 0), (-L*.498, D + 7, 0), .08, .05, G2, 'mast', 5)
    for s in (-1, 1): # いかり鎖と揚げ機
        rng_lines(M, (L*.375, H.deck(L*.375) + .25, s*1.6), (L*.455, H.deck(L*.455) + .25, s*2.0), .16, DK); M.cyl((L*.37, H.deck(L*.37), s*1.8), (L*.37, H.deck(L*.37) + 1.2, s*1.8), .8, .7, DK, 'steel', 10)
    if aw: awning(M, -L*.40, D + 4.4, 0, 34, 17); awning(M, L*.385, H.deck(L*.385) + 4.0, 0, 26, 11)
    return M
def utah():
    M = Mesh(); H = Hull(M, 159, 26.9, 6.2, 8.5, G1, bow=.36, stern=.27, sheer=1.8, shs=0, rake=.02, flare=.3, tr=.3, ports=1); D = 6.2; [M.box((x, D + .35, 0), (18, .7, 17), (142, 122, 92), 'wood') for x in (44, 24, -28, -48)]; deckhouse(M, 2, D, 0, 36, 3, 17, G2); deckhouse(M, 14, D + 3.1, 0, 10, 2.7, 10, G2); deckhouse(M, 13, D + 5.9, 0, 7, 2.6, 8, G2); cage(M, 9, D + 3, D + 24, 3.6, 2, G1, 14); top3(M, 9, D + 23.6, G2, 4.6, 1); funnel(M, 0, D + 3, D + 16, 2.6, 3.2, G2); funnel(M, -9, D + 3, D + 16, 2.6, 3.2, G2); M.cyl((-17, D + 3, 0), (-17, D + 26, 0), .4, .2, G1, 'paintS', 8); return M
def cruiser(L=183., col=G1, col2=G2, jp=False):
    M = Mesh(); D = 6.2; B = L*.103; H = Hull(M, L, B, D, 6.6, col, bow=.42, stern=.26, sheer=2.6, shs=0, rake=.032, flare=.6, deck=JDK if jp else TEAK, tr=.35, ports=1); T = [(L*.315, 2.0, 1), (L*.245, 4.4, 1), (-L*.285, 4.2, -1), (-L*.355, 1.8, -1)] if not jp else [(L*.33, 1.8, 1), (L*.265, 4.2, 1), (L*.20, 1.8, 1), (L*.135, 1.8, -1)]
    for x, h, d in T: turret(M, x, H.deck(x) + h, d, 3 if not jp else 2, 7., 6.6, 2.3, h + 1, 9.5, .22, col2, 1.6)
    sx = 0 if not jp else -L*.02; M.plan([(sx+26, -4), (sx+29, 0), (sx+26, 4), (sx+12, 7.2), (sx-34, 7.2), (sx-40, 3), (sx-40, -3), (sx-34, -7.2), (sx+12, -7.2)], D, D + 2.8, col2, 'paint'); deckhouse(M, sx + 19, D + 2.9, 0, 11, 2.7, 9, col2); deckhouse(M, sx + 18, D + 5.7, 0, 8.6, 2.6, 7.6, col2); deckhouse(M, sx + 17, D + 8.4, 0, 6.6, 2.5, 6.4, col2); tripod(M, sx + 11.5, D + 3, D + 25, 2.8, -3.4, col, .36); top3(M, sx + 11.5, D + 20, col2, 3.8, 1)
    if jp: funnel(M, sx + 3, D + 3, D + 17, 3.2, 2.5, col2, lean=-3.5); funnel(M, sx - 9, D + 3, D + 15.5, 2.4, 2.1, col2, lean=-2.5); tripod(M, sx - 22, D + 3, D + 21, 2.6, -2.8, col, .32); [floatplane(M, x, D + .6, z, yw, (112, 120, 112)) for x, z, yw in ((-L*.27, 3.2, .5), (-L*.33, -3.2, 2.8), (-L*.39, 1.5, .2))]; [catapult(M, -L*.205, D + 1, s*6.4, s*.35, col, False) for s in (-1, 1)]
    else: funnel(M, sx + 3.5, D + 3, D + 17, 2.4, 2.2, col2); funnel(M, sx - 10, D + 3, D + 16, 2.4, 2.2, col2); M.cyl((sx - 27, D + 3, 0), (sx - 27, D + 24, 0), .34, .16, col, 'paintS', 8); [catapult(M, sx - 3.6, D + 3.6, s*6.6, s*.18, col) for s in (-1, 1)]; crane(M, -L*.47, D, 0, 6, 10, col, 2.7, .7)
    for x in (7, -1, -16, -24): [aagun(M, sx + x, D + 2.9, s*5.8, col, 2.9, .5, True, s) for s in (-1, 1)]
    return M
def destroyer(kind='mahan'):
    L, B = {'mahan': (104, 10.8), 'four': (95.8, 9.4), 'kagero': (118.5, 10.8)}[kind]; jp = kind == 'kagero'; c1, c2 = (J1, J2) if jp else (G1, G2); M = Mesh(); D = 3.9 if kind != 'four' else 3.4; H = Hull(M, L, B, D, 3.6, c1, bow=.46, stern=.24, sheer=2.0, shs=0, rake=.035, flare=.7, deck=(96, 88, 78) if jp else (92, 96, 100), dm='paint', tr=.45, ports=1 if kind != 'four' else 0)
    if kind != 'four': M.plan([(L*.17, -B*.40), (L*.17, B*.40), (L*.30, B*.33), (L*.47, .6), (L*.47, -.6), (L*.30, -B*.33)], D, D + 2.4, c1, 'hull') # 船首楼
    fd = D + (2.4 if kind != 'four' else 0)
    if kind == 'four':
        aagun(M, L*.36, H.deck(L*.36), 0, c1, 4.4, .12, True, 0.01); deckhouse(M, L*.26, D, 0, 11, 2.3, 6, c2); deckhouse(M, L*.255, D + 2.4, 0, 7, 2.3, 5.4, c2); deckhouse(M, -L*.02, D, 0, 40, 1.9, 4.4, c2, False); [funnel(M, L*.15 - k*8.4, D + 1.5, D + 9.0, 1.25, 1.15, c2, n=14) for k in range(4)]; M.cyl((L*.215, D + 2, 0), (L*.215, D + 21, 0), .20, .10, c1, 'mast', 6); M.cyl((-L*.26, D, 0), (-L*.26, D + 13, 0), .14, .08, c1, 'mast', 5); deckhouse(M, -L*.30, D, 0, 11, 2.2, 4.4, c2, False); [M.cyl((x + 2.6, D + 1.2, z), (x - 3.4, D + 1.2, z), .32, .32, c1, 'paintS', 8) for x in (-L*.13, -L*.21) for z in (-2.9, -2.2, 2.2, 2.9)]; [M.box((-L*.47, D + .5, s*2.2), (5, .9, .7), DK, 'paint') for s in (-1, 1)]
    elif jp:
        turret(M, L*.33, fd + .7, 1, 2, 5.4, 3.9, 2.4, .8, 5.2, .13, c2, 1.2); [turret(M, x, D + h, -1, 2, 5.4, 3.9, 2.4, h, 5.2, .13, c2, 1.2) for x, h in ((-L*.275, 3.0), (-L*.365, .7))]; deckhouse(M, L*.215, fd, 0, 10, 2.5, 7.2, c2); deckhouse(M, L*.215, fd + 2.6, 0, 8, 2.4, 6.2, c2); M.cyl((L*.21, fd + 5, 0), (L*.21, fd + 7.6, 0), 1.5, 1.4, c2, 'paint', 12); tripod(M, L*.165, fd, fd + 19, 2., -2.6, c1, .22); funnel(M, L*.105, D, D + 11, 2.5, 1.6, c2, lean=-3, n=16); funnel(M, -L*.055, D, D + 10, 1.9, 1.4, c2, lean=-2.4, n=16); [q for q in (M.box((x, D + 1.3, 0), (8.6, 1.5, 3.4), c1, 'paint') for x in (L*.025, -L*.135))]; deckhouse(M, -L*.215, D, 0, 11, 2.6, 5.4, c2); tripod(M, -L*.17, D, D + 14, 1.7, -2, c1, .18)
    else:
        turret(M, L*.36, fd + .6, 1, 1, 4.2, 3.4, 2.2, .8, 5., .14, c2); turret(M, L*.285, fd + 2.9, 1, 1, 4.2, 3.4, 2.2, 2.9, 5., .14, c2); [turret(M, x, D + h, d, 1, 4.2, 3.4, 2.2, h, 5., .14, c2) for x, h, d in ((-L*.10, 2.8, -1), (-L*.29, 2.8, -1), (-L*.375, .6, -1))]; deckhouse(M, L*.215, fd, 0, 9, 2.4, 6.6, c2); deckhouse(M, L*.215, fd + 2.5, 0, 6.4, 2.4, 5.6, c2); M.box((L*.21, fd + 5.8, 0), (2.6, 1.6, 3.2), c2, 'paint'); tripod(M, L*.165, fd, fd + 19, 1.8, -2.2, c1, .2); funnel(M, L*.095, D, D + 11, 1.7, 1.35, c2, n=16, lean=-.4); funnel(M, -L*.01, D, D + 10, 1.7, 1.35, c2, n=16, lean=-.4); [M.box((x, D + 1.3, z), (7, 1.2, 1.9), c1, 'paint') for x, z in ((L*.045, 0), (-L*.055, 3.2), (-L*.055, -3.2))]; deckhouse(M, -L*.20, D, 0, 14, 2.5, 5, c2, False)
    [lifeboat(M, L*.06, D + 2.6, s*B*.38, 7) for s in (-1, 1)]; return M
def submarine(): M = Mesh(); H = Hull(M, 94, 8.2, 2.2, 4.4, (62, 66, 70), bow=.5, stern=.4, sheer=1.2, shs=0, rake=.02, flare=.2, deck=(74, 72, 68), dm='deck', tr=.1); M.plan([(8, -1.3), (10, 0), (8, 1.3), (-6, 1.6), (-9, 0), (-6, -1.6)], 2.2, 6.4, (72, 78, 82), 'paint'); [M.cyl((x, 6, 0), (x, 11, 0), .15, .12, (70, 74, 78), 'mast', 6) for x in (3, 0.5)]; aagun(M, 16, 2.3, 0, (72, 78, 82), 4, .1, False, 0.01); return M
def auxship(kind='vestal'):
    L, B, D = {'vestal': (142, 18.3, 7.6), 'tanker': (168, 23, 5.6), 'oglala': (118, 16, 8.), 'tender': (147, 18.6, 7.8), 'curtiss': (160, 21, 8.4), 'freight': (128, 17, 7.)}[kind]; M = Mesh(); H = Hull(M, L, B, D, 6.5, G1, bow=.26, stern=.2, sheer=2.4, shs=1.0, rake=.012, flare=.25, tr=.5, ports=1); M.v and None
    if kind == 'tanker':
        deckhouse(M, L*.10, D, 0, 12, 5.4, 18, G2); deckhouse(M, L*.10, D + 5.5, 0, 9, 2.6, 16, G2); deckhouse(M, L*.10, D + 8.2, 0, 7, 2.5, 12, G2); deckhouse(M, -L*.34, D, 0, 38, 4.6, 18, G2); deckhouse(M, -L*.35, D + 4.7, 0, 22, 2.6, 13, G2); funnel(M, -L*.37, D + 7, D + 17, 2.9, 2.5, G2); [M.cyl((x, D, 0), (x, D + 21, 0), .5, .3, G1, 'paintS', 8) for x in (L*.27, -L*.08)]; [M.box((x, D + 21*.55, 0), (.4, .4, 15), G1, 'paintS') for x in (L*.27, -L*.08)]; [M.cyl((L*.42, D + 1, z), (-L*.22, D + 1, z), .22, .22, (110, 92, 78), 'steel', 6) for z in (-4, -2.6, 2.6, 4)]; M.box((L*.0, D + 2.8, 0), (L*.62, .3, 1.8), G2, 'deck'); return M
    deckhouse(M, L*.02, D, 0, L*.46, 2.8, B*.72, G2); deckhouse(M, L*.17, D + 2.9, 0, 12, 2.7, B*.62, G2); deckhouse(M, L*.17, D + 5.7, 0, 9, 2.6, B*.52, G2); [funnel(M, x, D + 3, D + 15, 2.1, 2.0, G2, n=18) for x in ((L*.045, -L*.045) if kind in ('oglala',) else (0.,))]; [M.cyl((x, D, 0), (x, D + 27, 0), .48, .2, G1, 'paintS', 8) for x in (L*.30, -L*.26)]
    for x, d in ((L*.30, 1), (-L*.26, 1), (L*.30, -1), (-L*.26, -1)): e = (x + d*15, D + 11, 0); M.cyl((x, D + 3, 0), e, .24, .14, G1, 'paintS', 6); rng_lines(M, (x, D + 25, 0), e, .05, DK)
    [lifeboat(M, x, D + 3.1, s*B*.33, 9) for x in (-L*.10, -L*.02, L*.07) for s in (-1, 1)]; [M.box((x, D + .8, 0), (9, 1.5, 7), G1, 'paint') for x in (L*.24, L*.36, -L*.33, -L*.20)]
    if kind == 'curtiss': [floatplane(M, x, D + .4, z, .4) for x, z in ((-L*.40, 3), (-L*.34, -3.4))]
    return M
def launch(): M = Mesh(); Hull(M, 14, 3.6, 1.1, .8, (120, 126, 130), bow=.45, stern=.2, sheer=.5, shs=0, rake=.03, flare=.4, deck=(150, 132, 104), tr=.7); M.box((.6, 1.9, 0), (4.6, 1.5, 2.4), (170, 172, 168), 'paint'); M.box((.6, 2.1, 0), (4.7, .6, 2.45), (28, 34, 40), 'glass'); M.box((-3.6, 1.35, 0), (3, .5, 2.6), (150, 132, 104), 'wood'); return M
def tugboat(): M = Mesh(); H = Hull(M, 30, 8, 2.1, 2, G1, bow=.42, stern=.35, sheer=1.6, shs=.5, rake=.01, flare=.3, tr=.3); deckhouse(M, 0, 2.1, 0, 14, 2.6, 5, G2); deckhouse(M, 4, 4.8, 0, 4.6, 2.5, 4.2, G2); funnel(M, -1.6, 4.6, 10.4, 1.1, 1.0, G2, n=14); M.cyl((1.4, 5, 0), (1.4, 15, 0), .14, .08, G1, 'mast', 5); return M
def flightdeck(M, L, W, x0, x1, y, wood=FDK, bow=.10, hx=.86, stern=8., lifts=()):
    """飛行甲板: 木の板張り、前後は鉄板。白線と昇降機の枠"""
    st = (104, 108, 110); xs = np.r_[x0, np.linspace(x0 + stern, x1 - 26, 14), x1 - 14, x1 - 6, x1]; hw = lambda x: W/2 * (1. if x < x1 - 60 else 1 - (1 - hx) * ((x - x1 + 60) / 60) ** 1.4) * (1 - .10*np.clip((x0 + 14 - x)/14, 0, 1)); yy = lambda x: y - 1.6*np.clip((x0 + stern - x)/stern, 0, 1)**2 - .9*np.clip((x - x1 + 12)/12, 0, 1)**2; V = []; F = []; C = []
    for x in xs: V += [(x, yy(x), -hw(x)), (x, yy(x), hw(x))]
    for i in range(len(xs) - 1): a = 2*i; F += [[a, a+1, a+3], [a, a+3, a+2]]; C += [st if (xs[i] < x0 + 10 or xs[i+1] > x1 - 15) else wood] * 2
    M.add(V, F, np.array(C), 'deck'); B = [(p[0], p[1] - 1.1, p[2]) for p in V]; f2 = []; n = len(xs)
    M.add(V + B, [q for i in range(n-1) for q in ([2*i, 2*i+2, 2*i+2*n], [2*i+2, 2*i+2+2*n, 2*i+2*n], [2*i+1, 2*i+1+2*n, 2*i+3], [2*i+3, 2*i+1+2*n, 2*i+3+2*n], [2*i+2*n, 2*i+2+2*n, 2*i+1+2*n], [2*i+2+2*n, 2*i+3+2*n, 2*i+1+2*n])] + [[0, 2*n, 1], [1, 2*n, 2*n+1], [2*n-2, 2*n-1, 4*n-2], [2*n-1, 4*n-1, 4*n-2]], st, 'paint')
    wl = (214, 212, 204); [M.box((x, yy(x) + .035, 0), (6.4, .03, .32), wl, 'plain') for x in np.arange(x0 + 14, x1 - 12, 10.)]; [M.box(((x0+x1)/2, y + .03, s*(W*.5 - 1.6)), (x1 - x0 - 100, .03, .22), wl, 'plain') for s in (-1, 1)]
    for lx, lw in lifts: [M.box((lx + a*lw/2, y + .03, 0), (.14, .03, lw), DK, 'plain') for a in (-1, 1)]; [M.box((lx, y + .03, b*lw/2), (lw, .03, .14), DK, 'plain') for b in (-1, 1)]
    for x in np.arange(x0 + 18, x0 + 78, 11): M.cyl((x, y + .12, -W*.42), (x, y + .12, W*.42), .03, .03, DK, 'steel', 4) # 着艦の制動索
    return hw
def carrier(kind='akagi'):
    """日本の空母（赤城・飛龍・翔鶴の形）と米空母（ヨークタウン級の形）"""
    P = {'akagi': (258, 31.3, 9.5, 249, 30.5, 19.8, -1, J1, J2), 'hiryu': (225, 22.3, 7.0, 216, 27, 14.2, -1, J1, J2), 'shokaku': (255, 26.0, 8.0, 242, 29, 15.0, 1, J1, J2), 'yorktown': (247, 25.4, 8.0, 244, 26.2, 17.2, 1, G1, G2)}[kind]; L, B, D, FL, FW, FY, isl, c1, c2 = P; M = Mesh(); us = kind == 'yorktown'; H = Hull(M, L, B, D, 8.8, c1, bow=.40, stern=.24, sheer=2.4, shs=0, rake=.035, flare=.75, deck=(104, 108, 110), dm='paint', tr=.45, ports=2); x1 = L*.5 - (24 if kind == 'akagi' else 14 if not us else 4); x0 = x1 - FL + (0 if not us else 0)
    x0 = max(x0, -L*.5 - 2); hb = B*.5 - .4; a, b = x0 + 16, x1 - (34 if kind != 'akagi' else 46); M.plan([(a, -hb*.86), (a + 8, -hb), (b - 14, -hb), (b, -hb*.7), (b, hb*.7), (b - 14, hb), (a + 8, hb), (a, hb*.86)], D - .3, FY - 1.0, c2, 'hull'); hw = flightdeck(M, FL, FW, x0, x1, FY, FDK if not us else (70, 82, 96), lifts=[(b - 26, 12.5), (4, 12.5), (a + 24, 11.5)] if not us else [(66, 14), (6, 14), (-62, 14)])
    for x in np.linspace(b + 4, x1 - 5, 5): [M.cyl((x, H.deck(min(x, L*.47)) , s*min(hw(x) - 1.2, max(H.side(x, D) - 1., 1.5))), (x, FY - 1, s*(hw(x) - 1.6)), .42, .42, c1, 'paintS', 8) for s in (-1, 1)]
    for x in np.linspace(x0 + 3, a - 3, 3): [M.cyl((x, D, s*min(hw(x) - 1.4, B*.32)), (x, FY - 1.4, s*(hw(x) - 2)), .4, .4, c1, 'paintS', 8) for s in (-1, 1)]
    for y0, w in ((FY - 3.6, 1.7), (D + 1.6, 1.4)): # 舷側の通路と砲座
        for s in (-1, 1): M.box(((a + b)/2, y0, s*(hb + w/2)), (b - a - 26, .22, w), c1, 'paint'); [M.cyl((x, y0 - 2.6, s*hb), (x, y0, s*(hb + w*.9)), .1, .1, c1, 'mast', 4) for x in np.arange(a + 16, b - 16, 9)]
    for x in np.linspace(a + 14, b - 12, 6):
        for s in (-1, 1): M.cyl((x, FY - 5.6, s*(hb + 1.7)), (x, FY - 4.0, s*(hb + 1.9)), 1.6, 2.7, c1, 'paint', 14); aagun(M, x, FY - 4.0, s*(hb + 2.3), c2, 4.2, .85, True, s)
    [M.box((x, FY - 6.6, s*(hb + .05)), (5.2, 2.6, .2), (56, 60, 64), 'paint') for x in np.linspace(a + 20, b - 20, 9) for s in (-1, 1)]; [lifeboat(M, x, D + .4, s*(hb*.72), 10) for x in np.linspace(x0 + 6, a - 1, 2) for s in (-1, 1)]
    if us: # 右舷の大きな艦橋と煙突
        z = FW/2 + 1.6; M.plan([(34, z - 2.8), (38, z), (34, z + 2.8), (-6, z + 2.8), (-9, z), (-6, z - 2.8)], FY - 3, FY + 5.6, c2, 'paint'); deckhouse(M, 28, FY + 5.6, z, 11, 2.7, 5.4, c2); deckhouse(M, 28, FY + 8.4, z, 8.4, 2.6, 5, c2); q = Mesh(); funnel(q, 6, FY + 4, FY + 17.5, 8.4, 2.6, c2); M.join(q, tf((0, 0, z))); q = Mesh(); tripod(q, 21, FY + 6, FY + 27, 1.9, -3, c1, .36); top3(q, 21, FY + 22, c2, 3.6, 1); M.join(q, tf((0, 0, z)))
    else:
        ix = {'akagi': 22, 'hiryu': -4, 'shokaku': 42}[kind]; z = isl*(FW/2 + .6); M.box((ix, FY - 1.4, z), (13, 2.6, 5.4), c1, 'paint'); deckhouse(M, ix, FY - .1, z, 11.5, 3.0, 4.8, c2); deckhouse(M, ix - .3, FY + 3.0, z, 8.8, 2.6, 4.4, c2); deckhouse(M, ix - .3, FY + 5.7, z, 6.6, 2.4, 4.0, c2); M.box((ix - .4, FY + 8.9, z), (3.6, 1.4, 2.8), c2, 'paint'); q = Mesh(); tripod(q, ix - 4.2, FY + 5, FY + 19, 1.2, -1.6, c1, .2); q.box((ix - 4.2, FY + 15, 0), (.15, .15, 6), c1, 'mast'); M.join(q, tf((0, 0, z)))
        # 右舷へ出て下を向く煙突
        big = kind == 'akagi'; fx = {'akagi': (18,), 'hiryu': (14, 2), 'shokaku': (12, -1)}[kind]; zz = B/2
        for x in fx:
            r = 5.2 if big else 3.1; q = Mesh(); pt = [(0, FY - 7.0, zz - 1), (0, FY - 5.6, zz + 3.0), (0, FY - 6.4, zz + 6.2), (0, FY - 9.6, zz + 8.4)]; S = []
            for k, p in enumerate(pt): t = np.arange(18)*2*np.pi/18; g = [np.array([0, 1, .15]), np.array([0, .96, .3]), np.array([0, .62, .8]), np.array([0, .28, .96])][k]; g = g/np.linalg.norm(g); S.append(np.stack([p[0] + np.cos(t)*r*1.15, p[1] + np.sin(t)*r*.62*g[1], p[2] + np.sin(t)*r*.62*g[2]], 1))
            q.loft(S, [c1, c1, (52, 54, 56)], 'paint'); M.join(q, tf((x, 0, 0)))
        [M.cyl((x, FY - 1, s*(FW/2 + .4)), (x, FY + 9, s*(FW/2 + 5.5)), .16, .08, c1, 'mast', 5) for x, s in ((-L*.18, 1), (-L*.30, 1), (-L*.24, -1), (L*.27, -1))]
    return M
def jbattleship(): # 高速戦艦（金剛型の形）
    M = Mesh(); L = 220; D = 7.4; H = Hull(M, L, 31, D, 9.6, J1, bow=.40, stern=.26, sheer=2.6, shs=0, rake=.03, flare=.5, deck=JDK, tr=.35, ports=1); [turret(M, x, H.deck(x) + h, d, 2, 10, 9.6, 2.9, h + 1, 15, .42, J2, 2.8) for x, h, d in ((L*.315, 2.2, 1), (L*.235, 5.4, 1), (-L*.165, 4.6, -1), (-L*.315, 2.0, -1))]
    M.plan([(34, -6), (38, 0), (34, 6), (20, 11), (-22, 11), (-28, 5), (-28, -5), (-22, -11), (20, -11)], D, D + 3.4, J2, 'paint'); [deckhouse(M, 27 - k*.8, D + 3.4 + k*3.1, 0, 12 - k*1.1, 3.0, 10.4 - k*.95, J2) for k in range(7)]; M.cyl((22, D + 25, 0), (22, D + 31, 0), 1.5, 1.2, J2, 'paint', 10); M.box((22, D + 29, 0), (2.4, 1.8, 9.5), J2, 'paint'); tripod(M, 18.5, D + 3, D + 30, 4, -5, J1, .5); funnel(M, 8, D + 3, D + 22, 3.4, 2.9, J2); funnel(M, -7, D + 3, D + 21, 3.4, 2.9, J2); tripod(M, -20, D + 3, D + 29, 3.6, 4.6, J1, .45); deckhouse(M, -20, D + 3.4, 0, 8, 6, 7, J2)
    for x in np.arange(-18, 20, 6.5): [M.cyl((x, D + 1.7, s*11), (x + .5, D + 1.9, s*15.6), .15, .1, J1, 'paintS', 6) for s in (-1, 1)]
    return M
def midget(): # 小型の潜水艦（全長24m）
    M = Mesh(); c = (58, 64, 66); M.body([11.8, 11.2, 9, 4, -4, -9, -11.6], [(.35, .4, .4, -.2), (.7, .8, .8, -.2), (.9, .95, .95, -.2), (.92, .95, .95, -.2), (.9, .95, .95, -.2), (.45, .5, .5, -.2), (.08, .1, .1, -.2)], c, 'paint', 14); M.plan([(2.2, -.35), (2.8, 0), (2.2, .35), (-.8, .45), (-1.6, 0), (-.8, -.45)], .6, 2.3, c, 'paint'); M.cyl((.9, 2.2, 0), (.9, 4.6, 0), .07, .06, DK, 'mast', 6); [M.cyl((11.9, y - .2, 0), (12.4, y - .2, 0), .30, .30, DK, 'dark', 10) for y in (-.45, .45)]; [M.wing((-9.4, -.2, s*.2), (-10.1, -.2, s*1.6), 1.4, .9, .12, .06, c, n=5) for s in (-1, 1)]; M.wing((-9.4, .1, 0), (-10.1, 1.2, .001), 1.4, .9, .12, .06, c, n=5); return M
def torpedo(): M = Mesh(); M.body([2.6, 2.45, 1.8, -1.6, -2.4, -2.7], [(.05, .05, .05, 0), (.16, .16, .16, 0), (.225, .225, .225, 0), (.225, .225, .225, 0), (.10, .10, .10, 0), (.03, .03, .03, 0)], (150, 152, 150), 'steel', 12); [M.box((-2.35, 0, 0), (.7, .04, 1.05), (176, 140, 92), 'wood', roll=a) for a in (0, np.pi/2)]; return M # 後ろの木のひれ
