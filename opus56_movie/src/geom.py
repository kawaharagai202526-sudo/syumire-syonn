"""3D形状の部品。どれも design.py と同じ座標（cm）で頂点・法線・質感座標・光の地図の座標を作る。"""
import numpy as np
from shapely.geometry import Polygon, MultiPolygon, box as sbox
from shapely.ops import unary_union
import mapbox_earcut as earcut

class Mesh:
    """頂点V 法線N 質感座標T(cm) 光の地図の座標L(その面の中でのcm) 面ごとの島の番号"""
    def __init__(self): self.V, self.N, self.T, self.L, self.C, self.F, self.M = [], [], [], [], [], [], []; self.nv = 0; self.charts = []
    def add(self, V, N, T, L, F, mat, chart=None):
        V = np.asarray(V, float).reshape(-1, 3); n = len(V); self.V.append(V); self.N.append(np.asarray(N, float).reshape(-1, 3)); self.T.append(np.asarray(T, float).reshape(-1, 2)); L = np.asarray(L, float).reshape(-1, 2)
        lo = L.min(0); self.L.append(L - lo); self.charts.append(L.max(0) - lo); self.C.append(np.full(n, len(self.charts) - 1)); F = np.asarray(F, int).reshape(-1, 3); self.F.append(F + self.nv); self.M.append(np.full(len(F), mat) if np.isscalar(mat) else np.asarray(mat)); self.nv += n; return self
    def merge(self, o):
        for i in range(len(o.V)): self.V.append(o.V[i]); self.N.append(o.N[i]); self.T.append(o.T[i]); self.L.append(o.L[i]); self.C.append(o.C[i] + len(self.charts)); self.F.append(o.F[i] + self.nv); self.M.append(o.M[i])
        self.charts += o.charts; self.nv += o.nv; return self
    def arrays(self):
        return [np.concatenate(a) for a in (self.V, self.N, self.T, self.L, self.C, self.F, self.M)]
    def xf(self, R=None, t=(0, 0, 0)):
        R = np.eye(3) if R is None else np.asarray(R); self.V = [v @ R.T + np.asarray(t) for v in self.V]; self.N = [n @ R.T for n in self.N]; return self

def merge(ms):
    o = Mesh()
    for m in ms: o.merge(m)
    return o

def grid_faces(nu, nv):
    i = np.arange(nu - 1)[:, None] * nv + np.arange(nv - 1)[None]; i = i.reshape(-1); return np.concatenate([np.stack([i, i + nv, i + nv + 1], 1), np.stack([i, i + nv + 1, i + 1], 1)])

AX = {'x': 0, 'y': 1, 'z': 2}
def box(c, size, rr=.12, mat=0, edge=None, grain='x', R=None, uvo=None, bev=2, faces='xXyYzZ', rng=np.random.default_rng(5)):
    """角を丸めた箱。mat=広い面（grain 方向が木目）, edge=厚みの面（合板の層など。質感座標の v が厚み方向）"""
    h = np.asarray(size, float) / 2; rr = min(rr, h.min() * .98); m = Mesh(); g = AX[grain]; th = int(np.argmin(size)); uvo = rng.uniform(0, 90, 2) if uvo is None else uvo
    ang = np.linspace(0, np.pi / 4, bev + 1)
    for fi, (ax, sg) in enumerate(((0, -1), (0, 1), (1, -1), (1, 1), (2, -1), (2, 1))):
        if 'xXyYzZ'[fi] not in faces: continue
        a, b = [(1, 2), (2, 0), (0, 1)][ax]
        def knots(H):
            t = np.tan(ang[::-1]); return np.r_[-(H - rr) * np.ones(bev + 1), (H - rr) * np.ones(bev + 1)], np.r_[-t, t[::-1]]
        ca, ta = knots(h[a]); cb, tb = knots(h[b]); A, B = np.meshgrid(ca, cb, indexing='ij'); TA, TB = np.meshgrid(ta, tb, indexing='ij'); n = np.zeros(A.shape + (3,)); n[..., a] = TA; n[..., b] = TB; n[..., ax] = sg; n /= np.linalg.norm(n, axis=-1, keepdims=True)
        p = np.zeros_like(n); p[..., a] = A; p[..., b] = B; p[..., ax] = sg * (h[ax] - rr); p = p + n * rr; ua = A + TA * rr * .8; ub = B + TB * rr * .8
        is_edge = edge is not None and ax != th
        if is_edge: tc = np.stack([ub if a == th else ua, (ua if a == th else ub) + h[th]], -1) + np.array([uvo[0], 0])
        elif a == g: tc = np.stack([ua, ub], -1) + uvo
        elif b == g: tc = np.stack([ub, ua], -1) + uvo
        else: tc = np.stack([ua, ub], -1) + uvo
        F = grid_faces(*A.shape); q = p.reshape(-1, 3); nn = np.cross(q[F[:, 1]] - q[F[:, 0]], q[F[:, 2]] - q[F[:, 0]]); s = np.sum(nn * n.reshape(-1, 3)[F[:, 0]], 1) < 0; F[s] = F[s][:, ::-1]
        ok = np.linalg.norm(nn, axis=1) > 1e-12; m.add(q, n.reshape(-1, 3), tc.reshape(-1, 2), np.stack([ua, ub], -1).reshape(-1, 2), F[ok], edge if is_edge else mat)
    return m.xf(R, c)

def frames(P):
    """曲線に沿った、ねじれの少ない直交軸"""
    P = np.asarray(P, float); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); U = np.zeros_like(P); a = np.array([0, 0, 1.]) if abs(T[0, 2]) < .9 else np.array([1., 0, 0]); u = np.cross(T[0], a); u /= np.linalg.norm(u)
    for i in range(len(P)): u = u - T[i] * (u @ T[i]); u /= np.linalg.norm(u); U[i] = u
    return T, U, np.cross(T, U)

def tube(P, r, mat, seg=14, cap=True, lseg=None):
    P = np.asarray(P, float); n = len(P); T, U, B = frames(P); a = np.linspace(0, 2 * np.pi, seg + 1); rr = np.broadcast_to(np.asarray(r, float), (n,)); d = U[:, None] * np.cos(a)[None, :, None] + B[:, None] * np.sin(a)[None, :, None]; V = P[:, None] + d * rr[:, None, None]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; S, A = np.meshgrid(s, a, indexing='ij'); m = Mesh(); L = np.stack([S, A * max(float(np.max(rr)), .16)], -1)
    F = grid_faces(n, seg + 1)[:, ::-1].copy(); q = V.reshape(-1, 3); nn = np.cross(q[F[:, 1]] - q[F[:, 0]], q[F[:, 2]] - q[F[:, 0]]); f = np.sum(nn * d.reshape(-1, 3)[F[:, 0]], 1) < 0; F[f] = F[f][:, ::-1]
    m.add(q, d.reshape(-1, 3), np.stack([S, A * float(np.max(rr))], -1).reshape(-1, 2), L.reshape(-1, 2), F, mat)
    if cap:
        for i, sg in ((0, -1), (n - 1, 1)):
            if rr[i] < .02: continue
            c = np.r_[P[i][None], V[i, :-1]]; nn = np.tile(T[i] * sg, (seg + 1, 1)); k = np.arange(seg); F = np.stack([np.zeros(seg, int), 1 + k, 1 + (k + 1) % seg], 1); uv = np.r_[[[0, 0]], np.stack([np.cos(a[:-1]), np.sin(a[:-1])], 1) * rr[i]]
            if sg < 0: F = F[:, ::-1]
            m.add(c, nn, uv, uv, F, mat)
    return m

def rod(a, b, r, mat, seg=14): return tube([a, (np.asarray(a, float) * .5 + np.asarray(b, float) * .5), b], r, mat, seg)

def lathe(c, axis, prof, mat, seg=28, smooth_=True):
    """prof=[(半径, 高さ)…] を軸まわりに回した形。角は自動で立てる"""
    z = np.asarray(axis, float); z /= np.linalg.norm(z); t = np.array([1., 0, 0]) if abs(z[0]) < .9 else np.array([0, 1., 0]); x = np.cross(t, z); x /= np.linalg.norm(x); y = np.cross(z, x); a = np.linspace(0, 2 * np.pi, seg + 1); m = Mesh(); prof = np.asarray(prof, float); d = np.diff(prof, axis=0); so = np.sum(d[:, 1] * (prof[1:, 0] + prof[:-1, 0])); prof = prof[::-1] if so < -1e-6 or (abs(so) <= 1e-6 and d[:, 0].sum() > 0) else prof      # 外向きになるように並べ直す
    for i in range(len(prof) - 1):
        (r0, h0), (r1, h1) = prof[i], prof[i + 1]; L = np.hypot(r1 - r0, h1 - h0)
        if L < 1e-6: continue
        nr, nz = (h1 - h0) / L, -(r1 - r0) / L; ring = lambda r, h: np.asarray(c) + (x[None] * np.cos(a)[:, None] + y[None] * np.sin(a)[:, None]) * r + z * h; V = np.concatenate([ring(r0, h0), ring(r1, h1)]); n = (x[None] * np.cos(a)[:, None] + y[None] * np.sin(a)[:, None]) * nr + z * nz; N = np.concatenate([n, n]); R = max(r0, r1)
        if abs(nz) > .9: uv = np.concatenate([np.stack([np.cos(a), np.sin(a)], 1) * r0, np.stack([np.cos(a), np.sin(a)], 1) * r1]); luv = uv
        else: uv = np.concatenate([np.stack([a * R, a * 0 + h0], 1), np.stack([a * R, a * 0 + h1], 1)]); luv = uv
        F = grid_faces(2, seg + 1); nn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); f = np.sum(nn * N[F[:, 0]], 1) < 0; F[f] = F[f][:, ::-1]; ok = np.linalg.norm(nn, axis=1) > 1e-12; m.add(V, N, uv, luv, F[ok], mat)
    return m

def torus(c, axis, R, r, mat, seg=72, seg2=16):
    z = np.asarray(axis, float); z /= np.linalg.norm(z); t = np.array([1., 0, 0]) if abs(z[0]) < .9 else np.array([0, 1., 0]); x = np.cross(t, z); x /= np.linalg.norm(x); y = np.cross(z, x); a = np.linspace(0, 2 * np.pi, seg + 1); b = np.linspace(0, 2 * np.pi, seg2 + 1); A, B = np.meshgrid(a, b, indexing='ij'); e = x * np.cos(A)[..., None] + y * np.sin(A)[..., None]
    n = e * np.cos(B)[..., None] + z * np.sin(B)[..., None]; V = np.asarray(c) + e * R + n * r; F = grid_faces(seg + 1, seg2 + 1); q = V.reshape(-1, 3); nn = np.cross(q[F[:, 1]] - q[F[:, 0]], q[F[:, 2]] - q[F[:, 0]]); f = np.sum(nn * n.reshape(-1, 3)[F[:, 0]], 1) < 0; F[f] = F[f][:, ::-1]; uv = np.stack([A * R, B * max(r, .16)], -1).reshape(-1, 2); return Mesh().add(q, n.reshape(-1, 3), uv, uv, F, mat)

def polys(g): return [g] if isinstance(g, Polygon) else [p for p in g.geoms if isinstance(p, Polygon) and p.area > 1e-6]
def clean_ring(r, eps=1e-4):
    p = np.asarray(r.coords)[:-1]; d = np.linalg.norm(p - np.roll(p, 1, 0), axis=1); return p[d > eps]

def extrude(shape, depth, mat, side=None, bevel=.10, bs=3, back=False, O=(0, 0, 0), U=(1, 0, 0), W=(0, 0, 1), uvo=(0, 0), uvs=1.):
    """平らな形(shapely, 単位cm)を厚みのある立体に。形の (x,y) → O + x·U + y·W、手前 = U×W の向きへ depth だけ出る。手前の角を bevel だけ丸める。"""
    U, W, O = np.asarray(U, float), np.asarray(W, float), np.asarray(O, float); D = np.cross(U, W); side = mat if side is None else side; m = Mesh()
    for pg in polys(shape):
        pg = Polygon(pg.exterior, pg.interiors); 
        if not pg.is_valid: pg = pg.buffer(0)
        for q in polys(pg):
            q = Polygon(q.exterior.coords if q.exterior.is_ccw else list(q.exterior.coords)[::-1], [list(i.coords) if not i.is_ccw else list(i.coords)[::-1] for i in q.interiors]); rings = [clean_ring(q.exterior)] + [clean_ring(i) for i in q.interiors]; rings = [r for r in rings if len(r) >= 3]; cap = []; lens = []
            for r in rings:
                n = len(r); e = np.roll(r, -1, 0) - r; L = np.linalg.norm(e, axis=1); en = np.stack([e[:, 1], -e[:, 0]], 1) / L[:, None]; pn = np.roll(en, 1, 0); vn = en + pn; vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-6); mi = 1 / np.maximum(.55, np.sum(vn * en, 1)); sharp = np.sum(en * pn, 1) < .75
                # 側面: 角ばった頂点は法線を分ける
                s = np.r_[0, np.cumsum(L)]; bs_ = np.linspace(0, np.pi / 2, bs + 1); lv = [(0., 0., 0.)] + [((1 - np.cos(x)) * bevel, depth - bevel + np.sin(x) * bevel, x) for x in bs_]
                V, N, T, Lm = [], [], [], []
                for (ins, h, x) in lv:
                    P = r - vn * (mi * ins)[:, None]; P1 = np.roll(P, -1, 0); n0 = np.where(sharp[:, None], en, vn); n1 = np.where(np.roll(sharp, -1)[:, None], en, np.roll(vn, -1, 0)); w = h + ins * .6
                    for PP, NN, ss in ((P, n0, s[:-1]), (P1, n1, s[1:])): V.append(O + PP[:, :1] * U + PP[:, 1:] * W + D * h); N.append((NN[:, :1] * U + NN[:, 1:] * W) * np.cos(x) + D * np.sin(x)); T.append(np.stack([ss, np.full(n, w)], 1)); Lm.append(np.stack([ss, np.full(n, w)], 1))
                k = len(lv); F = []
                for j in range(k - 1): a, b, c, d = [np.arange(n) + (2 * (j + dj) + di) * n for dj, di in ((0, 0), (0, 1), (1, 1), (1, 0))]; F += [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]
                m.add(np.concatenate(V), np.concatenate(N), np.concatenate(T), np.concatenate(Lm), np.concatenate(F), side); cap.append(r - vn * (mi * bevel)[:, None]); lens.append(n)
            C = np.concatenate(cap); F = earcut.triangulate_float64(C, np.cumsum(lens).astype(np.uint32)).reshape(-1, 3).astype(int); q3 = C[F]; e1 = q3[:, 1] - q3[:, 0]; e2 = q3[:, 2] - q3[:, 0]; ar = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]; F[ar < 0] = F[ar < 0][:, ::-1]
            m.add(O + C[:, :1] * U + C[:, 1:] * W + D * depth, np.tile(D, (len(C), 1)), C * uvs + np.asarray(uvo), C, F, mat)
            if back: m.add(O + C[:, :1] * U + C[:, 1:] * W, np.tile(-D, (len(C), 1)), C * uvs + np.asarray(uvo), C, F[:, ::-1], mat)
    return m

def round_rect(w, h, r, n=8):
    return sbox(-w / 2 + r, -h / 2 + r, w / 2 - r, h / 2 - r).buffer(r, quad_segs=n)

def pack(charts, width):
    """光の地図への詰め込み（棚づめ）。charts: [(w,h)…] マス単位。返り値: 左下の位置と全体の高さ"""
    o = np.argsort([-c[1] for c in charts]); pos = np.zeros((len(charts), 2), int); x = y = hh = 0
    for i in o:
        w, h = charts[i]
        if x + w > width: x = 0; y += hh; hh = 0
        pos[i] = x, y; x += w; hh = max(hh, h)
    return pos, y + hh
