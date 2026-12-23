"""60秒の筋書き: 時刻 → 玉の位置・文字・カメラ・明かり。1コマずつ描画エンジンへ渡す。
  python film.py 開始コマ 終わりコマ 幅 標本数(0=自動) 出力先 [間引き] [担当/人数]"""
import sys, os, json, time, numpy as np
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator
import scene, light, geom as g, text as tx, score
from scene import *
FPS, DUR, SHUT = 30, 60.0, .5
RUN = np.load(BUILD + '/runs.npz'); A, B = RUN['A'], RUN['B']; T1 = float(RUN['t_first']); TH_A, TH_B = float(RUN['thA']), float(RUN['thB']); OFF = float(RUN['offA'])
# ---- 筋書きの時刻（秒）。1拍 = 0.75秒、小節の頭 = 1.5 + 3n ----
F1 = 25.5                          # 最初の音符
BANG = F1 + 12.0                   # 「！」が立つ
T_HOOK, T_DROP, T_ENTER = .59, 1.314, 2.25
T_CRASH, T_AH, T_REW0, T_REW1 = 6.75, 7.5, 8.55, 9.75
T_MEAS, T_CM, T_WHY, T_BACK0, T_BACK1 = 9.95, 10.9, 12.0, 14.25, 15.0
T_TRY, T_S0, T_S1, T_FIX = 15.0, 15.75, 20.25, 20.62
T_OFF, T_PROJ, T_DARK, T_ON = 43.5, 44.25, 51.75, 52.5
from scipy.optimize import brentq
_c = float(A[np.argmax((A[:, 0] > 2.6) & (A[:, 3] < 5)), 0]); _k = np.nonzero((A[:, 0] > 2.6) & (A[:, 3] < HOOP[2]))[0][0]; SA = float(A[_k, 0])      # _c 受け皿に落ちる / SA 輪の高さを通る
def _mapA(k): d = .24; s2 = 2.50 + 1.45 * k; return CubicHermiteSpline(*np.array([(T_ENTER, 0, 1), (T_ENTER + 2.27, 2.27, 1), (T_ENTER + 2.71, 2.50, k), (T_ENTER + 4.16, s2, k), (T_ENTER + 4.16 + d, s2 + d * (1 + k) / 2, 1), (T_ENTER + 6.5, s2 + d * (1 + k) / 2 + 2.34 - d, 1)]).T)
hA = _mapA(brentq(lambda k: float(_mapA(k)(T_CRASH)) - _c, .2, .7))
_t = F1 - T1; KB = np.array([(_t - .95, 0, 1), (_t + 1.24, 2.19, 1), (_t + 1.64, 2.42, .38), (_t + 2.69, 2.82, .38), (_t + 2.958, 2.958, 1), (F1, T1, 1)]); hB = CubicHermiteSpline(*KB.T)
def ss(a, b, t): x = np.clip((t - a) / (b - a), 0, 1); return x * x * (3 - 2 * x)
def s5(a, b, t): x = np.clip((t - a) / (b - a), 0, 1); return x ** 3 * (x * (6 * x - 15) + 10)
def simA(t):
    if t < T_ENTER: return 0.
    if t < T_REW0: return min(5.0, float(hA(min(t, T_ENTER + 6.5))))
    if t < T_REW1: return 5.0 + (SA - 5.0) * (lambda x: x ** 2.2 * (3.2 - 2.2 * x) / 1.0)(np.clip((t - T_REW0) / (T_REW1 - T_REW0), 0, 1))
    if t < T_BACK0: return SA
    return SA * (1 - ss(T_BACK0, T_BACK1, t) ** 1.15)
def simB(t): return 0. if t < KB[0, 0] else float(hB(t)) if t < F1 else t - F1 + T1
def quatmul(a, b): w, x, y, z = a; W, X, Y, Z = b; return np.array([w * W - x * X - y * Y - z * Z, w * X + x * W + y * Z - z * Y, w * Y - x * Z + y * W + z * X, w * Z + x * Y - y * X + z * W])
def qconj(q): return q * np.array([1, -1, -1, -1])
QF = np.array([np.cos(np.pi / 4), np.sin(np.pi / 4), 0, 0]); QF2 = quatmul(np.array([np.cos(.06), np.sin(.06), 0, 0]), QF); Q0A = QF2; Q0B = quatmul(qconj(B[-1, 4:8]), QF2)
def at(tr, s): x = np.clip(s * 960, 1, len(tr) - 1.001); i = int(x); u = x - i; p = tr[i] * (1 - u) + tr[i + 1] * u; q = tr[i, 4:8] * (1 - u) + (tr[i + 1, 4:8] if tr[i, 4:8] @ tr[i + 1, 4:8] > 0 else -tr[i + 1, 4:8]) * u; return p, q / np.linalg.norm(q)
def is_B(t): return t >= T_S0
def ball(t):
    """玉の中心と向き"""
    if t < T_ENTER:                       # 「？」の点として落ちてきて、2回はねて止まる
        x = t - T_DROP; h = 17.; tf = np.sqrt(2 * h / 981)
        if x < 0: return np.array([0, -40., 400]), Q0A
        if x < tf: z = h - .5 * 981 * x * x; y = -13 * (1 - x / tf) ** 1.0
        else:
            z = 0; y = 0; v = np.sqrt(2 * 981 * h) * .30; x -= tf
            for _ in range(3):
                d = 2 * v / 981
                if x < d: z = v * x - .5 * 981 * x * x; break
                x -= d; v *= .30
        return START + np.array([0, y, z]), Q0A
    p, q = at(B, simB(t)) if is_B(t) else at(A, simA(t)); return p[1:4], quatmul(q, q_mix(Q0A, Q0B, ss(T_BACK0 + .1, T_BACK1 - .1, t)))      # 「5.6」の向きは、巻き戻しの間に2回目のものへ移す
def q_mix(a, b, u):
    if u <= 0 or u >= 1: return b if u >= 1 else a
    d = float(a @ b); b = b if d >= 0 else -b; w = np.arccos(min(1., abs(d))); return a if w < 1e-6 else (a * np.sin((1 - u) * w) + b * np.sin(u * w)) / np.sin(w)
def hinge(k, t): return float(at(B, simB(t))[0][18 + k]) if is_B(t) else 0.
# ---- 発射台の角度 ----
SW, SWA = RUN['sw'], RUN['swang']; NS = len(SWA); T_K = T_S0 + (T_S1 - T_S0) * np.arange(NS) / (NS - 1); SWOK = RUN['swok'] & ~RUN['swhit']; IEX = np.array([int(np.argmax(s[:, 8] < 0)) for s in SW])
def theta(t):
    if t < T_BACK1 - .3: return TH_A
    if t < T_S0 - .1: return TH_A + (SWA[0] - TH_A) * s5(T_BACK1 - .3, T_S0 - .1, t)
    if t < T_S1: return float(np.interp(t, T_K, SWA))
    n = SWA[-1] - TH_B; x = np.clip((t - T_FIX - .15) / .85, 0, 1) * n; f = x % 1; return float(SWA[-1] - min(n, np.floor(x) + ss(.35, 1, f)))
FULL, FI = rail_for(86.); JJ = int(FI['s_jump0'] / .02); FANG = np.degrees(np.arctan2(FULL[JJ:, 6], -FULL[JJ:, 4]))
def launcher(S, t):
    n = JJ + int(np.argmax(FANG >= theta(t))) + 1; m = rail_wires(FULL, JJ - 60, n, S.M['brass'], 12, r=R_WIRE * 1.02); t_ = [tie(FULL, n - 6, S.M['brass'], drop=.75)[0]]
    for i in range(JJ + 120, n - 120, 200): t_.append(tie(FULL, i, S.M['brass'])[0])
    return g.merge(m + t_)
def needle_at(q):
    """目盛りの針。発射台の先の、玉に触れない所に留まり、目盛り板の q 度をまっすぐ指す。"""
    i = JJ + int(np.argmax(FANG >= q)); tip = FULL[i, 1:4] - FULL[i, 10:13] * (REFF + .55); th = np.radians(q); d = np.array([-np.sin(th), 0, -np.cos(th)]); p = ARC_C + d * ((tip - ARC_C) @ d); return np.c_[rot('y', 180 + q) @ np.diag([1, .285, 1]), [p[0], -13.74, p[2]]]      # 奥行きを縮めて、レールと目盛り板の間に収める
# ---- 121通りの軌跡 ----
def arcs():
    out = []
    for k in range(NS):
        s = SW[k]; i0 = IEX[k]; p = s[i0:, 1:4].astype(float); v = np.diff(p, axis=0) * 240; a = np.diff(v, axis=0) * 240; bad = np.linalg.norm(a - [0, 0, -981], axis=1) > 900; j = int(np.argmax(bad)) if bad.any() else 150; j = min(j + 1, 170); zc = np.nonzero(p[:j, 2] < 100.5)[0]; zc = zc[zc > 20]; j = min(j, zc[0]) if len(zc) and SWOK[k] else j; out.append(p[:max(j, 3)])
    return out
ARCS = arcs()
def plan_arc():
    th = np.radians(TH_A); i = JJ + int(np.argmax(FANG >= TH_A)); p = FULL[i, 1:4]; v = float(RUN['vA']); t = np.linspace(0, .62, 60); q = p + np.stack([-v * np.cos(th) * t, 0 * t, v * np.sin(th) * t - .5 * 981 * t * t], 1); j = np.nonzero((q[:, 2] < HOOP[2]) & (t > .2))[0][0]; return q[:j + 1]
def real_arc(): t = A[:, 0]; m = (t >= 2.534) & (t <= SA); return A[m][::8, 1:4]
# ---- 文字 ----
def bump(x): return 0. if x <= 0 else 1. if x >= 1 else 1 + 2.4 * (x - 1) ** 3 + 1.4 * (x - 1) ** 2      # 少し行きすぎて戻る
class Txt:
    def __init__(s, S, str_, x, z, size, t0, dt=.045, mat='ink', align='l', depth=None, y=0., t1=1e9, font='MPLUSRounded1c-800', style='push', track=0., kern=None, tag=None, snd=True, hide=None):
        s.t0, s.t1, s.dt, s.y, s.style, s.str, s.snd, s.size, s.x0, s.z, s.hide = t0, t1, dt, y, style, str_, snd, size, x, z, hide
        if S is None: return              # 音づくりでは時刻だけ使う
        depth = max(.35, size * .17) if depth is None else depth; it = []; cx = 0
        for i, ch in enumerate(str_):
            if ch == ' ': cx += size * .28; continue
            m, w = char(S, ch, size, mat, depth, font); w2 = w
            if ch in '、。' : w2 = w * .55
            if kern and ch in kern: w2 = w * kern[ch]
            it.append((m, cx + w / 2 if ch in '、。' else cx + w2 / 2)); cx += w2 + track * size
        off = {'l': 0, 'c': -cx / 2, 'r': -cx}[align]; s.it = [(m, x + off + q) for m, q in it]; s.w = cx; s.x1 = x + off + cx; s.xl = x + off
    def draw(s, t, out, emi=(0, 0, 0), tint=(1, 1, 1)):
        if t < s.t0 or t > s.t1 + .3: return
        for i, (m, x) in enumerate(s.it):
            a = (t - s.t0 - i * s.dt) / .30; q = np.clip((t - s.t1 - i * .012) / .16, 0, 1)
            if s.hide and s.hide[0] < t < s.hide[1] + i * s.dt: q = np.clip((t - s.hide[0] - i * .012) / .16, 0, 1)      # いったん壁へ引っこむ
            if s.hide and t >= s.hide[1] + i * s.dt: a = (t - s.hide[1] - i * s.dt) / .30
            if a <= 0 or q >= 1: continue
            p = bump(a); k = (.72 + .28 * p) * (1 - q * .3); d = max(.02, p * (1 - q)); M = np.c_[np.diag([k, d, k]), [x, s.y + (0 if s.style == 'push' else 0), s.z]]; out.append((m, M, tint, emi, -1))
LAB = [(-22.6, ('プログラムを', '書く力'), (9.5, 15.1, 19.2)), (-7.4, ('図面から', '立体を作る力'), (9.3, 14.8, 18.9)), (-27.0, ('ロボットを', '動かす力'), (9.8, 15.5, 19.7))]
HIDE = [None, (BANG - .42, BANG + 1.75), (BANG - .40, BANG + 2.0)]          # 「！」が立つ間は、まわりの文字を引っこめて場所をあける
def build_text(S):
    L = {}; t = lambda n, *a, **k: L.__setitem__(n, Txt(S, *a, **k))
    t('p1', 'opus5.6は', 0, 187.2, 6.4, -9, 0, align='c'); t('p2', '何がすごいの', 0, 178.6, 6.4, -9, 0, align='c')
    t('c1', '作って、', 13.2, 160.5, 6.9, 2.62, .06); t('c2', '見せます。', 13.2, 152.0, 6.9, 2.95, .06)
    t('ah', 'あ。', -46.5, 21, 11, T_AH, .10)
    t('m1', '自分で測って、', -47.2, 163.6, 5.35, T_MEAS + .1, .05); t('why', '回転に、勢いを取られていた。', -47.0, 157.6, 2.75, T_WHY, .035, depth=.4)
    t('m2', '試して、', -47.2, 150.2, 6.2, T_TRY, .06); t('m3', '直す。', -47.2, 141.6, 6.2, T_FIX, .08)
    t('cm', f'{OFF:.1f}cm', (HOOP[0] * 2 + OFF) / 2 - 1.6, 113.0, 3.9, T_CM + .3, .05, mat='orange', align='c', y=-14.6, depth=.7, t1=T_BACK0 + .1, font='MPLUSRounded1c-900')
    t('pl', '計算', -29.1, 131.0, 3.6, T_WHY + .25, .06, mat='gray', t1=T_BACK0 + .1); t('re', '実際', -23.4, 118.5, 3.6, T_WHY + .65, .06, mat='orange', t1=T_BACK0 + .1)
    for k in range(3):
        x, ls, dz = LAB[k]; z = LANES[k]['z0']; tt = F1 + 3 * k - .15; h = lambda q: HIDE[k] and (HIDE[k][0], HIDE[k][1] + q)
        for i, w in enumerate(ls): t(f'l{k}{i}', w, x, z - dz[i], 5.2, tt + .06 * len(ls[0]) * i, .05, hide=h(.125 * i))
        t(f's{k}', LABELS[k][1], x + .2, z - dz[2], 2.3, tt + .55, .012, mat='gray', depth=.35, hide=h(.25))
    e = dict(mat='white', depth=.12, align='c', y=-27., font='MPLUSRounded1c-700')
    t('d1', 'この装置は、', 0, 161, 9.4, T_PROJ + .75, .06, t1=T_PROJ + 3.55, **e); t('d2', 'どこにもありません。', 0, 149.5, 9.4, T_PROJ + 1.2, .06, t1=T_PROJ + 3.55, **e)
    t('e1', 'ぜんぶ、', 0, 165.5, 9.4, T_PROJ + 3.9, .06, t1=T_DARK - .1, **e); t('e2', 'Opus 5.6が書いた', 0, 153.5, 9.4, T_PROJ + 4.25, .04, t1=T_DARK - .1, **e); t('e3', 'コードです。', 0, 141.5, 9.4, T_PROJ + 4.8, .06, t1=T_DARK - .1, **e)
    return L
def digits(S, out, s, x, z, size, mat='ink', y=0., align='c', depth=None, font='MPLUSRounded1c-900', k=1.):
    cs = [char(S, c, size, mat, size * .16 if depth is None else depth, font) for c in s]; w = sum(c[1] for c in cs); cx = x - {'c': w / 2, 'l': 0, 'r': w}[align]
    for m, q in cs: out.append((m, np.c_[np.diag([k, k, k]), [cx + q / 2, y, z]], (1, 1, 1), (0, 0, 0), -1)); cx += q
# ---- カメラ ----
CK = np.array([  # 時刻, 見る点x, z, 画面の横幅cm, 左右の回り込み(度), 上から(度), 傾き, レンズ
 (0.0, 0, 163.5, 54, -6, 1, 0, .5), (2.2, .5, 162, 50, 2, 1, 0, .6), (2.85, 12.5, 151.5, 59, 5, 2, 0, .6), (3.5, 17, 145, 61, 8, 3, .4, .6), (4.0, 19, 129, 60, 9, 4, .4, .6), (4.5, 8, 115, 57, 4, 3, -.4, .7), (4.95, -9, 111.5, 57, -2, 2, 0, .7), (5.6, -20, 111, 56, -6, 2, 0, .7), (6.25, -25, 108, 53, -7, 2, 0, .7), (6.48, -27, 92, 51, -7, 3, 0, .5), (6.82, -30, 27.6, 47, -6, 4, 0, .4), (7.4, -31, 25.7, 43, -5, 5, 0, .5), (8.5, -31.5, 24.7, 39.5, -3, 5, 0, .5),
 (8.85, -31, 29.6, 43, -3, 4, 0, .5), (9.55, -25, 126, 56, -7, 2, 0, .5), (10.2, -22, 133.5, 57, -9, 2, 0, .5), (12.0, -22, 133, 56, -5, 2, 0, .5), (14.2, -21.5, 132.5, 57, 0, 2, 0, .5), (15.5, -17, 131, 66, 3, 2, 0, .5), (18.0, -16.5, 130.5, 67, 9, 3, 0, .5), (20.2, -16.5, 130.5, 67, 1, 2, 0, .5), (21.3, -14, 128, 66, -5, 2, 0, .5), (22.35, 13.5, 121, 73, -7, 2, 0, .6), (23.0, -3.5, 113, 62, -8, 2, 0, .7), (23.7, -24, 114, 50, -9, 3, 0, .7), (24.35, -33, 107, 42, -7, 7, 0, .8), (24.9, -32, 95, 44, -4, 7, 0, .7), (25.4, -24, 83, 54, -2, 5, 0, .7),
 (25.9, -13, 78.5, 64, 0, 3, 0, .6), (27.0, 6.5, 76, 70, 4, 3, 0, .6), (28.1, 10.5, 70, 73, 5, 3, 0, .6), (28.9, 3, 60, 71, 1, 3, 0, .6), (30.0, -8, 57, 70, -4, 3, 0, .6), (31.1, -11.5, 51, 73, -5, 3, 0, .6), (31.9, -4, 41, 73, 0, 3, 0, .6), (33.0, 6, 38, 77, 4, 3, 0, .6), (34.1, 10.5, 34, 81, 5, 4, 0, .6), (35.0, 17, 22, 62, 3, 6, 0, .6), (35.9, 16.5, 17, 52, -4, 8, 0, .6), (36.8, 12.5, 16.5, 51, -8, 6, 0, .6), (37.5, -.2, 17.0, 34, -9, 5, 0, 3.6), (38.85, 0, 16.4, 30.5, -6, 3, 0, 4.3),
 (40.3, 0, 56, 86, -1, 2, 0, .3), (42.0, 0, 89, 124, 0, 1, 0, .0), (43.5, 0, 89, 124, 0, 1, 0, .0), (46.5, 0, 92, 122, -5, 1, 0, .0), (50.2, 0, 94, 121, 5, 1, 0, .0), (51.8, 0, 94, 121, 3, 1, 0, .0), (52.4, 27, 107, 61, -5, 2, 0, .5), (55.2, 26, 106, 57, -2, 1, 0, .5), (57.6, 1, 89.5, 121, 0, 1, 0, .1), (58.5, 0, 89, 123.5, 0, 1, 0, .0), (60.0, 0, 89, 124.5, 0, 1, 0, .0)])
_cp = [PchipInterpolator(CK[:, 0], CK[:, i]) for i in range(1, 8)]; _g = np.arange(-1, 61.5, 1 / 120); from scipy.ndimage import gaussian_filter1d as _gf
_ct = [_gf(p(np.clip(_g, 0, 60)), 15 if i < 3 else 26, mode='nearest') for i, p in enumerate(_cp)]
def shake(t):
    o = np.zeros(2)
    for t0, amp, f in ((T_HOOK + .16, .75, 17.), (T_CRASH, .9, 15.), (BANG, .65, 16.)):
        if t > t0: x = t - t0; o += amp * np.exp(-x * 9) * np.array([np.sin(x * 2 * np.pi * f * .77 + 1), np.sin(x * 2 * np.pi * f)])
    return o
def cam(t):
    x, z, w, yaw, pit, roll, lens = [np.interp(t, _g, c) for c in _ct]; sh = shake(t); x += sh[0] * .5; z += sh[1]; D = w / 2 / np.tan(np.radians(14.5)); a, p = np.radians(yaw), np.radians(pit); look = np.array([x, -6., z]); pos = look + D * np.array([np.sin(a) * np.cos(p), -np.cos(a) * np.cos(p), np.sin(p)]); c = camera(pos, look, w, roll, lens); b, _ = ball(t)
    fo = (b - pos) @ c['f'] if (T_ENTER < t < T_BACK0 or T_FIX + .5 < t < BANG + 1.5) else D; k = ss(BANG - .5, BANG - .1, t) * (1 - ss(39.1, 39.9, t)); c['foc'] = float((fo * .8 + D * .2 if t < 38 else D) * (1 - k) + (np.array([0, -9.4, 8.]) - pos) @ c['f'] * k); return c      # 山場は「！」の面にぴったり合わせる
def quality(n, W=1080):
    """ぶれとぼけの大きさ（画素）から、標本数と並べ方を決める"""
    t0 = n / FPS; t1 = t0 + SHUT / FPS; a, b = cam(t0), cam(t1); H = W * 16 // 9
    def pj(c, q): d = np.asarray(q, float) - c['p']; z = d @ c['f']; return np.array([d @ c['r'], d @ c['u']]) / z / c['tw'] * W / 2, z
    P = [a['p'] + (a['f'] + a['r'] * sx * a['tw'] + a['u'] * sy * a['tw'] * 16 / 9) * ((0 - a['p'][1]) / (a['f'] + a['r'] * sx * a['tw'] + a['u'] * sy * a['tw'] * 16 / 9)[1]) for sx in (-.8, .8) for sy in (-.8, .8)]; cm = max(np.linalg.norm(pj(a, q)[0] - pj(b, q)[0]) for q in P)
    p0, p1 = ball(t0)[0], ball(t1)[0]; q0, q1 = pj(a, p0)[0], pj(b, p1)[0]; bm = np.linalg.norm(q0 - q1) if np.linalg.norm(p1 - p0) < 100 and min(max(abs(q[0]) - W / 2, abs(q[1]) - H / 2) for q in (q0, q1)) < 90 else 0; dof = max(2 * a['lens'] * abs(1 / a['foc'] - 1 / pj(a, q)[1]) / a['tw'] * W / 2 for q in P)
    return cm, bm, dof
def plan(n):
    cm, bm, dof = quality(n); t = n / FPS; flip = min(abs(t - 28.15), abs(t - 31.15), abs(t - 34.15)) < .22; hard = cm > 12 or bm > 20 or dof > 7 or flip or T_S0 - .1 < t < T_S1 + .9 or T_PROJ - .1 < t < T_ON or T_ENTER - .03 < t < T_ENTER + .13 or 52.5 < t < 52.75
    hook = T_HOOK - .02 < t < T_HOOK + .17           # 「？」が手前から飛んでくる
    return (128 if bm > 110 else 64 if dof >= 9 or bm > 80 or hook else 48 if bm > 60 or cm > 18 else 32 if hard else 16), cm < 14 and dof < 9
# ---- 1コマの中身 ----
def rx(a, p): c, s = np.cos(a), np.sin(a); return np.c_[np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), p]
T_HOOP = brentq(lambda t: simB(t) - float(B[np.nonzero((B[:, 0] > 2.6) & (B[:, 3] < HOOP[2]))[0][0], 0]), F1 - 2.2, F1 - .3)          # 2回目、輪をくぐる
T_FLIP = [F1 + 2.75 + 3 * k for k in range(3)]             # 札が裏返りきって、新しい数字が見える
PATH_T = (T_PROJ + 1.0, T_PROJ + 5.4)
def pick_points(P, tol=.006, far=480):
    """折れ線が曲線に見えるよう、曲がり具合に合わせて点を選ぶ（ずれが tol cm を超える手前まで進む）"""
    I = [0]; n = len(P)
    while I[-1] < n - 1:
        i = I[-1]; lo, hi = i + 1, min(n - 1, i + far)
        def ok(j): d = P[j] - P[i]; q = P[i:j + 1] - P[i]; l = d @ d; u = np.clip(q @ d / l, 0, 1) if l > 1e-12 else np.zeros(len(q)); return np.linalg.norm(q - u[:, None] * d, axis=1).max() <= tol
        j, st = lo, 1
        while j + st <= hi and ok(j + st): j += st; st *= 2
        while st: j, st = (j + st, st) if j + st <= hi and ok(j + st) else (j, st // 2)
        I.append(j)
    return np.array(I)
PATH_I = 1 + pick_points(B[1:, 1:4])          # 先頭の1つは空の記録なので飛ばす
def path_s(t): x = np.clip((t - PATH_T[0]) / (PATH_T[1] - PATH_T[0]), 0, 1); return 15.45 * (x + .035 * np.sin(2 * np.pi * x) * 0)      # 光る道の先端（計算の時刻）
def extra_hits(h):
    """玉がいなくても光る音板: 「！」の和音、光の道が通るとき、伴奏のメロディー"""
    o = score.glow(score.THEME[1:], BANG) + score.glow(score.OUTRO[:-1], T_ON); one = {}
    for t, n in h: one.setdefault(n, t - F1)
    for n, t in one.items():
        w = .012 * int(n[4:]) + .03 * (2 - int(n[3])); o += [(BANG + w, n), (58.5 + w, n), (PATH_T[0] + (t + T1) / 15.45 * (PATH_T[1] - PATH_T[0]), n)]
    return o
class Film:
    @staticmethod
    def hits_only(): nm = {int(k): n for k, n in RUN['names']}; return [(F1 - T1 + x[0], nm[int(x[2])]) for x in RUN['Bev'] if x[1] == 1 and nm[int(x[2])].startswith('bar') and x[7] > 20]        # 玉が音板をたたく時刻
    def __init__(s, q='final'):
        s.S = scene.make(); light.light(s.S, q); s.L = build_text(s.S); s.hits = s.hits_only(); s.bars = sorted({n for _, n in s.hits}); s.extra = extra_hits(s.hits)
        build_tag(s.S); s.code()
    def code(s):
        from PIL import Image, ImageDraw, ImageFont
        here = os.path.dirname(os.path.abspath(__file__)); f = [here + '/' + n for n in ('phys.cpp', 'machine.py', 'render.cpp', 'film.py', 'tune.py')]; ls, n = scene.tex.code(f, cols=88, lines=300); s.nlines = n; W, lh = 2048, 27; H = 8192; im = Image.new('RGB', (W, H), 0); d = ImageDraw.Draw(im); ft = ImageFont.truetype(scene.tex.FD + '/MPLUSRounded1c-700.ttf', 24); fm = ImageFont.truetype(scene.tex.FD + '/JetBrainsMono-700.ttf', 38); y = 0; kw = set('for if else while return def import from struct static inline const float double int void auto class lambda in and not'.split()); import re
        lh = H // 160
        for l in ls[:160]:
            x = 10; cm = l.find('//') if '//' in l else (l.find('#') if '#' in l and 'include' not in l else -1); pos = 0
            for tk in re.findall(r'\s+|[A-Za-z_]\w*|\d[\w.]*|[^\sA-Za-z_0-9]', l):
                col = (120, 170, 150) if cm >= 0 and pos >= cm else (255, 160, 90) if tk in kw else (255, 225, 150) if tk[0].isdigit() else (190, 225, 255); fo = fm if tk.isascii() else ft; 
                if not tk.isspace(): d.text((x, y + (0 if fo is fm else 10)), tk, fill=col, font=fo)
                x += 23 * len(tk) if fo is fm else int(fo.getlength(tk)); pos += len(tk)
            y += lh
        s.S.T['code'] = s.S.r.tex(np.dstack([np.asarray(im), np.full((H, W), 255, np.uint8)]), (1, 1))
    def objs(s, t):
        S, D, o = s.S, s.S.dyn, []; W1, Z = (1, 1, 1), (0, 0, 0)
        if t >= T_HOOK:       # 「？」がどんとはまる
            x = np.clip((t - T_HOOK) / .16, 0, 1); k = 1 + .9 * (1 - x) ** 1.2; y = -34 * (1 - x ** 1.6); c = np.array([0, 0, 157]); M = np.c_[np.eye(3) * k, c - c * k + np.array([0, y, 0])]; o.append((D['hook'], M, W1, Z, -1))
        x1 = s.L['p2'].x1 + 1.5
        if t < T_HOOK + .10 and (t < .12 or t > .36): o.append((D['caret'], np.c_[np.eye(3), [x1, -.9, 178.6]], W1, Z, -1))      # 質問の末尾の文字カーソル
        for u0, u1 in ((T_HOOK + .22, T_ENTER), (T_BACK1 + .06, T_FIX)):          # 「？」のあとは点の右へ移り、玉を止める。2回目も同じ
            if not u0 <= t < u1 + .35: continue
            dn = ss(u1 - .02, u1 + .12, t); up = bump(np.clip((t - u0) / .16, 0, 1)); o.append((D['caret'], np.c_[np.diag([1, 1, max(.02, up)]), [R_BALL + .60, -4.6, 140.3 - 9.5 * dn]], W1, Z, -1))
        for k in range(3):                                         # 数字の札。裏返った瞬間だけ明るくなる
            x = t - T_FLIP[k]; e = min(1., x / .06) * np.exp(-x * 3.2) if x > 0 else 0.; o.append((D[f'plate{k}'], rx(-hinge(k, t), (0, AX_Y, plate_z(k))), (1 + .5 * e,) * 3, tuple(np.array(srgb(LANE_COL[k][1])) * .75 * e), -1))
        o.append((D['bang'], np.c_[rot('y', -90 + np.degrees(hinge(3, t))), BANG_P], W1, Z, -1))
        o.append((D['needle'], needle_at(theta(t)), W1, Z, -1))
        for n, L in s.L.items(): e = (1.5, 1.45, 1.35) if n[0] in 'de' else Z; L.draw(t, o, emi=e)
        # 角度の表示（一回転の輪の中）
        if t > T_MEAS: q = theta(t); k = bump((t - T_MEAS - .1) / .3); (k > 0) and digits(S, o, f'{q:.0f}°', 7.6, 108.2, 5.6, 'ink', k=max(.05, k))
        if t > T_S0 - .05: n = int(np.sum(T_K <= t)); digits(S, o, f'{n}', -24.6, 150.2, 6.2, 'orange', align='l'); ch = char(S, '回', 5.4, 'ink', .9); wd = sum(char(S, c, 6.2, 'orange', 6.2 * .16, 'MPLUSRounded1c-900')[1] for c in f'{n}'); o.append((ch[0], np.c_[np.eye(3), [-24.6 + wd + ch[1] / 2 + .2, 0, 149.9]], W1, Z, -1))
        tag_objs(S, t, o); return o
    def balls(s, t):
        S = s.S; p, q = ball(t); o = [(p, R_BALL, q, (1, 1, 1), (0, 0, 0), S.M['ball'], 'main')]
        if T_S0 - .2 < t < T_S1 + 1.2:
            for k in range(NS):
                x = t - T_K[k]
                if x < -.10 or x > .95: continue
                i = np.clip(IEX[k] + x * 240, 0, len(SW[k]) - 1.01); j = int(i); u = i - j; p = SW[k][j, 1:4] * (1 - u) + SW[k][j + 1, 1:4] * u; r = R_BALL * (1 - ss(.72, .95, x)) * ss(-.10, -.06, x); 
                if r < .05: continue
                ok = SWOK[k] and x > .38; o.append((p, r, np.array([1., 0, 0, 0]), srgb(ORANGE) if ok else srgb('#EFE6D2'), (0, 0, 0), S.M['ghostc'], f'g{k}'))
        return o
    def curves(s, t):
        P, I, C = [], [], []; n = 0
        def line(p, r, col, emi=(0, 0, 0)):
            nonlocal n
            if len(p) < 2 or r < .01: return
            P.append(np.c_[p, np.full(len(p), r)]); I.append(n + np.arange(len(p) - 1)); C.append(np.tile([*col, *emi], (len(p) - 1, 1))); n += len(p)
        if T_MEAS < t < T_BACK0 + .3:                          # 計算と実際の軌道、足りない長さ
            q = ss(T_BACK0, T_BACK0 + .25, t); pa, ra = plan_arc(), real_arc(); a = ss(T_WHY + .05, T_WHY + .55, t); b = ss(T_WHY + .35, T_WHY + .85, t); m = int(len(pa) * a)
            for i in range(0, max(0, m - 1), 3): line(pa[i:i + 3], .17 * (1 - q), srgb('#7B756B'))
            line(ra[:max(0, int(len(ra) * b))], .17 * (1 - q), srgb(ORANGE)); c = ss(T_CM, T_CM + .35, t); x0, x1 = HOOP[0] + OFF, HOOP[0]; xe = x0 + (x1 - x0) * c; z = 109.2; y = -15.; o = srgb(ORANGE); r = .16 * (1 - q)
            if c > 0: line(np.array([[x0, y, z], [xe, y, z]]), r, o); line(np.array([[x0, y, 105.8], [x0, y, z + 1.3]]), r * .7, o); 
            if c > .97: line(np.array([[x1, y, 103.5], [x1, y, z + 1.3]]), r * .7, o); [line(np.array([[xx, y, z], [xx + sx * 1.1, y, z + sz * .7]]), r, o) for xx, sx in ((x0, -1), (x1, 1)) for sz in (-1, 1)]
        if t > T_S0 and t < T_FIX + 1.6:                       # 121本の軌跡
            for k in range(NS):
                x = t - T_K[k]
                if x < 0: continue
                p = ARCS[k]; m = min(len(p), int(x * 240) + 1); ok = SWOK[k]; q = ss(T_FIX + .1 + .6 * (k / NS), T_FIX + .45 + .6 * (k / NS), t) if not ok else ss(T_FIX + 1.1, T_FIX + 1.5, t); line(p[:m][::3] if m < len(p) else np.vstack([p[::3], p[-1:]]), (.13 if ok else .055) * (1 - q), srgb(ORANGE) if ok else srgb('#8F877A'))
        if T_PROJ + 1.0 < t < T_ON:                       # 玉の通った道が光る
            m = int(max(path_s(t), .02) * 960); line(B[np.r_[PATH_I[PATH_I < m - 1], m - 1], 1:4], .26, srgb(ORANGE), tuple(np.array([1.0, .36, .10]) * 5.5 * (1 - ss(T_DARK, T_DARK + .3, t))))
        return (np.concatenate(P), np.concatenate(I), np.concatenate(C)) if P else None
    def lights(s, t):
        off = ss(T_OFF, T_OFF + .10, t) * (1 - ss(T_ON, T_ON + .18, t)); pj = ss(T_PROJ, T_PROJ + .12, t) * (1 - ss(T_DARK - .02, T_DARK + .08, t)) * (1 - .62 * ss(T_PROJ + .5, T_PROJ + 1.1, t)); return 1 - off * .985, 1 - off, pj, off * .05
    def render(s, n, W, spp=0):
        fix = plan(n)[1]; cm, _, dof = quality(n); fine = not spp and dof >= 9; spp = spp or plan(n)[0]          # fine: 大きくぼけた所は、ざらつきが目立たなくなるまで光線を足す（カメラが速いときは甘めに）
        S, r = s.S, s.S.r; t0 = n / FPS; t1 = t0 + SHUT / FPS; a, b = s.objs(t0), s.objs(t1); inst = []
        if len(a) == len(b): inst = [(p[0], p[1], q[1] if p[0] == q[0] else p[1], p[2], p[3], p[4]) for p, q in zip(a, b)]
        else: inst = [(p[0], p[1], p[1], p[2], p[3], p[4]) for p in b]
        ba, bb = s.balls(t0), {k[-1]: k for k in s.balls(t1)}; ba = [(bb[p[-1]][0], *p[1:]) if p[-1] in bb and np.linalg.norm(bb[p[-1]][0] - p[0]) > 100 else p for p in ba];      # 現れた瞬間は、ぶれの筋を引かない
        bl = [(p[0], bb.get(p[-1], p)[0], p[1], p[2], bb.get(p[-1], p)[2], p[3], p[4], p[5]) for p in ba]
        glow = {}
        for q, l in enumerate((s.hits, s.extra)):                # たたかれた音板が光る（玉がいないときの演奏は、引きの絵でも分かるように強く）
            for h, name in l:
                x = t0 - h
                if -.04 < x < 1.2: glow[q, name] = max(glow.get((q, name), 0), np.exp(-max(x, 0) * (5.0, 4.2)[q]))
        for n_ in s.bars: e, w = glow.get((0, n_), 0), glow.get((1, n_), 0); base = np.array(srgb(LANE_COL[int(n_[3])][1])); r.gain(S.sid[n_], (1 + .5 * max(e, w),) * 3, base * .55 * e + (base * .9 + .40) * w)
        e = np.exp(-max(0, t0 - T_HOOP) * 3.2) if t0 > T_HOOP - .02 else 0; r.gain(S.sid['hoop'], (1, 1, 1), np.array([1.0, .62, .22]) * .9 * e)
        light.set_sun(r, S.T['gobo'], (.0045 * np.sin(t0 * .9) + .002 * np.sin(t0 * 2.3 + 1), .0035 * np.sin(t0 * 1.1 + 2))); r.proj((-46, -300, 150), (0, -6, 99), (0, 0, 1), 62 / 311, 112 / 311, np.array([1.0, 1.0, 1.0]) * 13., S.T['code'], .02 + (t0 - T_PROJ) * .012, .42)
        r.frame(inst, bl, s.curves(t0 + .25 / FPS), [launcher(S, t0 + .25 / FPS)] ); H = W * 16 // 9; sky, sun, pj, amb = s.lights(t0); q = cam(t0), cam(t1), sky, sun, pj, amb; aux = r.render_fine(W, H, *q, seed=n, exposure=.86, tol=1.2 + .1 * cm) if fine else r.render(W, H, spp, *q, seed=n, fix=fix); return r.develop(aux, exposure=.86, seed=n, bloom=.05 + .05 * (1 - sky), con=.20, sat=1.06, grain=.010, dn=2.4 if fix else 4.)
TAG_P, TAG_L = np.array([30.5, -17.4, 127.35]), 8.3          # 値札をつるす所（レールから手前に出した掛け金具の先）と、ひもの長さ
def build_tag(S):
    """値札（原点 = つるす所）"""
    M = S.M; w, h = 23.4, 28.6; top = -TAG_L + 1.6; sh = g.round_rect(w, h, 2.2).difference(Point(0, h / 2 - 1.9).buffer(.62)); O = (0, 0, top - h / 2); ms = [g.extrude(sh, .7, M['ivory'], M['ply'], bevel=.14, back=True, O=O)]
    def f(s, z, x, c, d=.4, fn='MPLUSRounded1c-800'): q = tx.shape(s, z, fn); b = q.bounds; ms.append(g.extrude(affinity.translate(q, -(b[0] + b[2]) / 2, x - .37 * z), d, M[c], bevel=.06, bs=2, O=(0, -.7, O[2])))      # 句読点の余白をのぞいて、見た目の中央に置く
    f('Opus 5.6', 4.3, 7.4, 'orange', fn='MPLUSRounded1c-900'); f('値段は、', 4.45, 1.4, 'ink'); f('そのまま。', 4.45, -4.2, 'ink'); f('入力$4・出力$20', 2.35, -9.0, 'ink', .3); f('100万トークンあたり', 1.95, -12.0, 'gray', .25)
    for sx in (-.22, .22): ms.append(g.tube(np.array([[sx, -.35 * 0, 0], [sx * 1.2, -.3, -TAG_L * .5], [sx * .3, -.35, top - 1.9 + .5]]), .10, M['string'], 8))
    S.dyn['tag'] = S.r.mesh(g.merge(ms)); S.dyn['peg'] = S.r.mesh(g.merge([g.rod((.08, 4.95, -.38), (0, -.45, -.12), .17, M['brass'], 12), g.lathe((0, -.75, -.10), (0, -1, 0), [(.42 * np.sin(q), -.42 * np.cos(q)) for q in np.linspace(.02, np.pi - .02, 15)], M['brass'])]))
def tag_objs(S, t, o):
    if t < T_DARK: return
    x = t - T_ON + .1; e = np.exp(-abs(x) * .85); a = np.radians(9.2 * e * np.cos(x * 2 * np.pi / 1.02)); b = np.radians(3 * e * np.sin(x * 2 * np.pi / .9 + .6) - 3.2)      # 輪にも横の柱にも当たらない揺れ幅
    o.append((S.dyn['peg'], np.c_[np.eye(3), TAG_P], (1, 1, 1), (0, 0, 0), -1)); o.append((S.dyn['tag'], np.c_[rot('y', np.degrees(a)) @ rot('x', np.degrees(b)), TAG_P], (1, 1, 1), (0, 0, 0), -1))

if __name__ == '__main__':
    from PIL import Image
    a, b, W, spp, out = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]; st = int(sys.argv[6]) if len(sys.argv) > 6 else 1; me, of = map(int, sys.argv[7].split('/')) if len(sys.argv) > 7 else (0, 1)
    os.makedirs(out, exist_ok=True); F = Film('draft' if W < 1000 else 'final'); t = time.time(); k = 0; todo = []
    for q in (30, 10, 5, 1):                                 # 飛び飛びに描いてから間を埋める（早いうちに全体を点検できる）
        if q >= st: todo += [n for n in range(a, b) if n % q == 0 and (n - a) % st == 0 and n not in todo]
    for i, n in enumerate(todo):
        f = f'{out}/{n:05d}.png'
        if i % of != me or os.path.exists(f): continue
        im = F.render(n, W, spp); Image.fromarray(im).save(f'{f}.{me}.tmp', 'PNG', compress_level=1); os.replace(f'{f}.{me}.tmp', f); k += 1
        if k % 30 == 0: print(k, n, round((time.time() - t) / k, 2), 's/frame', flush=True)
    print('done', k, round(time.time() - t, 1), flush=True)
