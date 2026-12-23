"""玉の全行程の点検。物理計算では触れているのに、絵には描かれていない部品がないか／玉が何かにめり込んでいないか／
転がる向きが合っているか／止まっている玉の向きが急に変わらないかを、描く前に機械で調べる（数分かかる）。"""
import numpy as np, rlib
from design import R_BALL, R_ROLL, build_path2

# 動く部品の三角形を控えておく（描画側に渡す直前で受け取る）
DYN = {}; _mesh = rlib.Renderer.mesh
def tris(m): a = m.arrays(); return np.asarray(a[0], float).reshape(-1, 3)[np.asarray(a[5]).reshape(-1, 3).astype(int)]
def mesh(self, m, stat=False, luv=None):
    i = _mesh(self, m, stat, luv)
    if not stat: DYN[i] = tris(m)
    return i
rlib.Renderer.mesh = mesh
import scene, film as F

def dist(p, T):
    """点 p と三角形たち T の距離"""
    a, b, c = T[:, 0], T[:, 1], T[:, 2]; ab, ac, ap = b - a, c - a, p - a; n = np.cross(ab, ac); nn = (n * n).sum(1); d = np.full(len(T), 1e9)
    with np.errstate(all='ignore'):
        w = (np.cross(ab, ap) * n).sum(1) / nn; v = (np.cross(ap, ac) * n).sum(1) / nn; k = (nn > 1e-16) & (v >= 0) & (w >= 0) & (v + w <= 1); d[k] = np.abs((ap[k] * n[k]).sum(1)) / np.sqrt(nn[k])
    for u, e in ((a, ab), (a, ac), (b, c - b)): q = p - u; s = np.clip((q * e).sum(1) / np.maximum((e * e).sum(1), 1e-12), 0, 1); d = np.minimum(d, np.linalg.norm(q - e * s[:, None], axis=1))
    return d

def near(p, T, lo=None, hi=None, pad=R_BALL + .6):
    lo = T.min(1) if lo is None else lo; hi = T.max(1) if hi is None else hi; k = np.nonzero(((lo < p + pad) & (hi > p - pad)).all(1))[0]
    if not len(k): return 9., -1
    d = dist(p, T[k]); return float(d.min()), int(k[d.argmin()])

def runs(L):
    """続いている所をまとめる（1点だけのものは、ぶつかった瞬間なので数えない）"""
    G = []
    for o in L: G[-1].append(o) if G and o[0] - G[-1][-1][0] < .03 else G.append([o])
    return G

def contact(dt=1 / 120, t0=F.T_ENTER + .05, t1=F.BANG + .5):
    """玉のまわりの一番近い面までの距離。自由に飛んでいないのに面がなければ、部品が抜けている"""
    S = scene.make(); f = F.Film.__new__(F.Film); f.S = S; f.L = F.build_text(S); f.hits = f.hits_only(); f.bars = sorted({n for _, n in f.hits}); f.extra = F.extra_hits(f.hits); F.build_tag(S)
    st = [(n, tris(m)) for n, m, _ in S.stat]; T = np.concatenate([t for _, t in st]); own = np.concatenate([np.full(len(t), i) for i, (_, t) in enumerate(st)]); lo, hi = T.min(1), T.max(1); inv = {v: k for k, v in S.dyn.items()}; out = []
    for t in np.arange(t0, t1, dt):
        if F.T_CRASH + 1.6 < t < F.T_FIX + .1: continue            # 巻き戻しと、待っている間は除く
        P, s = (F.B, F.simB(t)) if F.is_B(t) else (F.A, F.simA(t)); j = int(s * 960)
        if j < 6 or j + 6 >= len(P): continue
        a = ((P[j + 4, 1:4] - P[j, 1:4]) - (P[j, 1:4] - P[j - 4, 1:4])) * 240 ** 2; free = np.linalg.norm(a + [0, 0, 981.]) < 70
        p = F.ball(t)[0]; d, k = near(p, T, lo, hi); who = st[own[k]][0] if k >= 0 else '-'
        parts = [(DYN[o[0]] @ o[1][:, :3].T + o[1][:, 3], inv.get(o[0], '音板か文字')) for o in f.objs(t) if o[0] in DYN] + [(tris(F.launcher(S, t)), '発射台')]
        for W, n in parts: e, _ = near(p, W); d, who = (e, n) if e < d else (d, who)
        out.append((t, d - R_BALL, free, who, p))
    for title, L, pick in (('支えが描かれていない所', [o for o in out if not o[2] and o[1] > .12], max), ('めり込んでいる所', [o for o in out if o[1] < -.20], min)):
        print(f'== {title}（{len(out)} か所を確認）')
        for g in [g for g in runs(L) if len(g) > 1]: m = pick(g, key=lambda o: o[1]); print(f'  {g[0][0]:.2f}〜{g[-1][0]:.2f} 秒  {abs(m[1]):.2f} cm  いちばん近い物: {m[3]}  位置 {m[4].round(1)}')

def mat(q): w, x, y, z = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])

def rolling(h=1 / 480):
    """接触点の速さ ÷ 玉の速さ。0 なら滑らずに転がっている（2 なら逆回転）"""
    P2 = build_path2(.35); up = np.array([0, 0, 1.])
    for name, a, b, P, r in (('1回目のレール', 2.7, 4.95, F.FULL, R_ROLL), ('2回目のレール', 21.3, 23.4, F.FULL, R_ROLL), ('木琴の上', 26.3, 33.8, None, R_BALL), ('らせん', 35.0, 36.3, P2, R_ROLL)):
        v_ = []
        for t in np.arange(a, b, .02):
            (p0, q0), (p1, q1) = F.ball(t - h), F.ball(t + h); v = (p1 - p0) / (2 * h); D = mat(q1) @ mat(q0).T; w = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]]) / (4 * h); n = up if P is None else P[int(np.argmin(np.linalg.norm(P[:, 1:4] - p0, axis=1))), 10:13]; v_.append(np.linalg.norm(v - np.cross(w, n) * r) / max(1., np.linalg.norm(v)))
        print(f'  {name}: 滑りの割合 中央値 {np.median(v_):.3f}')

def jumps():
    b = [F.ball(n / 30) for n in range(1800)]; bad = []
    for n in range(1799):
        d = np.linalg.norm(b[n + 1][0] - b[n][0]); a = np.degrees(2 * np.arccos(min(1., abs(float(b[n][1] @ b[n + 1][1])))))
        if d < .2 and a > 8: bad.append((n, round(float(a), 1)))
    print('== 止まっているのに向きが変わるコマ:', bad or 'なし')

if __name__ == '__main__': contact(); print('== 転がり方'); rolling(); jumps()
