"""模型づくりの部品。単位m、x=右/東、y=上、z=南（航空機・車両・船は +x が前）。色は sRGB(0-255)。"""
import numpy as np, math, os, sys; sys.path.insert(0, os.path.dirname(__file__))
MATS = {}; MAT = []
def mat(name, rough=.85, metal=0, spec=.03, pat=0, scale=1., emis=0, alpha=1.):
    """pat: 0なし 1れんが 2しっくい・コンクリート 3外板 4板張り 5波板 6むら"""
    if name not in MATS: MATS[name] = len(MAT); MAT.append([rough, metal, spec, pat, scale, 0, emis, alpha])
    return MATS[name]
for a in [('plain', .85), ('brick', .92, 0, .03, 1, .5), ('plaster', .9, 0, .03, 2, 1.6), ('conc', .88, 0, .03, 2, 2.4), ('wood', .9, 0, .03, 4, .22), ('iron', .7, 0, .04, 5, .16), ('paint', .55, 0, .045, 3, 1.0), ('paintS', .5, 0, .045, 3, .55), ('hull', .55, 0, .045, 3, 4.5), ('steel', .45, .6, .5, 6, 1.5), ('glass', .12, 0, .06), ('dark', .95, 0, .01), ('rubble', .95, 0, .02, 7, .55), ('fire', .9, 0, 0, 0, 1, 1.), ('disc', .4, 0, .04, 0, 1, 0, .16), ('cloth', .95, 0, .02, 6, 1.), ('tree', .95, 0, .02, 6, 1.4), ('deck', .8, 0, .03, 4, .30), ('snow', .8, 0, .03, 6, 3.), ('mast', .6, 0, .04), ('foam', .7, 0, .03, 6, 2., 0, .7), ('grass', .95, 0, .01, 8, 1.), ('armor', .62, 0, .04, 9, 1.), ('leaf', .85, 0, .03, 10, 1.)]: mat(*a)
class Mesh:
    def __init__(s): s.v = []; s.f = []; s.c = []; s.m = []; s.n = 0; s.sm = []
    def add(s, v, f, col, m='plain', smooth=0):
        v = np.asarray(v, np.float32).reshape(-1, 3); f = np.asarray(f, np.int32).reshape(-1, 3)
        if len(f) == 0: return s
        c = np.asarray(col, np.float32); c = np.broadcast_to(c, (len(f), 3)) if c.ndim == 1 else c; s.v.append(v); s.f.append(f + s.n); s.c.append(c); s.m.append(np.full(len(f), MATS[m] if isinstance(m, str) else m)); s.sm.append(np.full(len(f), smooth)); s.n += len(v); return s
    def join(s, o, T=None):
        if not o.v: return s
        v = np.concatenate(o.v); v = v if T is None else v @ np.asarray(T)[:3, :3].T + np.asarray(T)[:3, 3]; f = np.concatenate(o.f); f = f if T is None or np.linalg.det(np.asarray(T)[:3, :3]) > 0 else f[:, ::-1]; s.v.append(v.astype(np.float32)); s.f.append(f + s.n); s.c.append(np.concatenate(o.c)); s.m.append(np.concatenate(o.m)); s.sm.append(np.concatenate(o.sm)); s.n += len(v); return s
    def arrays(s): return np.concatenate(s.v), np.concatenate(s.f), np.concatenate(s.c), np.concatenate(s.m), np.concatenate(s.sm)
    # ---- 基本形 ----
    def box(s, c, size, col, m='plain', yaw=0, pitch=0, roll=0, top=None, taper=(1, 1)):
        x, y, z = np.array(size) / 2; t, u = taper; v = np.array([[-x,-y,-z],[x,-y,-z],[x,-y,z],[-x,-y,z],[-x*t,y,-z*u],[x*t,y,-z*u],[x*t,y,z*u],[-x*t,y,z*u]]); q = np.array([[0,1,2,3],[4,7,6,5],[0,4,5,1],[1,5,6,2],[2,6,7,3],[3,7,4,0]]); f = np.concatenate([q[:, [0,1,2]], q[:, [0,2,3]]], 1).reshape(-1, 3)
        cc = np.tile(np.asarray(col, float), (12, 1)); 
        if top is not None: cc[2:4] = top
        return s.add(v @ rot(yaw, pitch, roll).T + np.array(c), f, cc, m)
    def hull(s, pts, col, m='plain'): # 点の集まりを包む凸の立体（装甲板の箱など）
        from scipy.spatial import ConvexHull
        p = np.asarray(pts, float); h = ConvexHull(p); f = h.simplices.copy(); n = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]]); fl = (n*h.equations[:, :3]).sum(1) < 0; f[fl] = f[fl][:, ::-1]; return s.add(p, f, col, m)
    def plan(s, poly, y0, y1, col, m='plain', k=1., c=(0, 0)): # 上から見た形を高さ y0〜y1 に立ち上げる（k=上の面の縮み）
        q = np.asarray(poly, float); return s.hull(np.concatenate([np.c_[q[:, 0], np.full(len(q), y0), q[:, 1]], np.c_[(q[:, 0]-c[0])*k+c[0], np.full(len(q), y1), (q[:, 1]-c[1])*k+c[1]]]), col, m)
    def prof(s, poly, z0, z1, col, m='plain'): q = np.asarray(poly, float); return s.hull(np.concatenate([np.c_[q, np.full(len(q), z0)], np.c_[q, np.full(len(q), z1)]]), col, m) # 横から見た形を幅 z0〜z1 にのばす
    def quad(s, a, b, c, d, col, m='plain'): return s.add([a, b, c, d], [[0,1,2],[0,2,3]], col, m)
    def cyl(s, a, b, r0, r1, col, m='plain', n=12, cap=True, smooth=1):
        a = np.array(a, float); b = np.array(b, float); d = b - a; L = np.linalg.norm(d); d = d / max(L, 1e-9); u = np.cross(d, [0,1,0] if abs(d[1]) < .9 else [1,0,0]); u /= np.linalg.norm(u); w = np.cross(d, u); t = np.arange(n) * 2 * np.pi / n; ring = np.cos(t)[:, None] * u + np.sin(t)[:, None] * w; v = np.concatenate([a + ring * r0, b + ring * r1]); i = np.arange(n); j = (i + 1) % n; f = np.concatenate([np.stack([i, i+n, j], 1), np.stack([j, i+n, j+n], 1)]); s.add(v, f, col, m, smooth)
        if cap:
            for q, r, sg in ((a, r0, 1), (b, r1, -1)):
                if r > 1e-4: v = np.concatenate([q[None], q + ring * r]); f = np.stack([np.zeros(n, int), i + 1, j + 1], 1); s.add(v, f if sg > 0 else f[:, ::-1], col, m)
        return s
    def loft(s, secs, col, m='plain', cap=True, smooth=1, closed=True):
        """断面(各 n×3)をつなぐ。col は1色か、断面ごとの色"""
        S = np.asarray(secs, float); k, n, _ = S.shape; i = np.arange(n if closed else n-1); j = (i + 1) % n; f = []; cc = []
        for q in range(k - 1): a = q * n; b = a + n; f.append(np.concatenate([np.stack([a+i, a+j, b+i], 1), np.stack([a+j, b+j, b+i], 1)])); cc.append(np.tile(np.asarray(col[q] if np.ndim(col) > 1 else col, float), (2 * len(i), 1)))
        s.add(S.reshape(-1, 3), np.concatenate(f), np.concatenate(cc), m, smooth)
        if cap and closed:
            for q, sg in ((0, -1), (k-1, 1)):
                c = S[q].mean(0); v = np.concatenate([c[None], S[q]]); i = np.arange(n); f = np.stack([np.zeros(n, int), i + 1, (i + 1) % n + 1], 1); s.add(v, f if sg > 0 else f[:, ::-1], cc[0 if q == 0 else -1][0], m)
        return s
    def body(s, xs, rad, col, m='paint', n=16, power=2.):
        """前後(x)に並べた楕円断面 rad=[(半幅,上,下,中心y)]"""
        t = np.arange(n) * 2 * np.pi / n; ct, st = np.cos(t), np.sin(t); e = 2 / power; ct = np.sign(ct) * abs(ct) ** e; st = np.sign(st) * abs(st) ** e
        return s.loft([np.stack([np.full(n, x), c + np.where(st > 0, st * u, st * d), ct * w], 1) for x, (w, u, d, c) in zip(xs, rad)], col, m)
    def wing(s, root, tip, chord0, chord1, thick0, thick1, col, m='paint', under=None, n=9, twist=0, tipround=True):
        """root/tip は前縁の位置。翼型はうすいレンズ形"""
        t = np.linspace(0, 1, n); up = 1.9 * (np.sqrt(np.maximum(t, 0)) * .75 - .35 * t - .40 * t * t) ; up = np.maximum(up, 0) * .62; lo = -up * .45; secs = []; R = [0, 1] if not tipround else [0, .90, .97, 1]; cs = {0: 1, .9: 1, .97: .80, 1: .42}
        for k in R:
            c = (chord0 + (chord1 - chord0) * k) * (cs.get(k, 1) if tipround else 1); th = (thick0 + (thick1 - thick0) * k) * (cs.get(k, 1) if tipround else 1); p = np.array(root) + (np.array(tip) - np.array(root)) * k; off = (chord0 + (chord1 - chord0) * k - c) * .42; x = p[0] - off - t * c; secs.append((x, p, th))
        U = [np.stack([x, p[1] + up * th, np.full(n, p[2])], 1) for x, p, th in secs]; D = [np.stack([x, p[1] + lo * th, np.full(n, p[2])], 1) for x, p, th in secs]; flip = tip[2] > root[2]
        for G, sg, cl in ((U, 1, col), (D, -1, under if under is not None else col)):
            g = np.array(G); k_, n_, _ = g.shape; f = []
            for q in range(k_ - 1):
                for i in range(n_ - 1): a = q*n_ + i; b = a + n_; f += [[a, a+1, b], [a+1, b+1, b]]
            f = np.array(f); f = f if (sg > 0) == flip else f[:, ::-1]; s.add(g.reshape(-1, 3), f, cl, m, 1)
        e = np.concatenate([U[-1], D[-1][::-1]]); c = e.mean(0); N = len(e); s.add(np.concatenate([c[None], e]), [[0, i+1, (i+1) % N + 1] for i in range(N)], col, m); return s
    def sph(s, c, r, col, m='plain', nu=12, nv=7, sc=(1, 1, 1), jit=0, seed=0):
        u = np.arange(nu) * 2 * np.pi / nu; v = np.linspace(0, np.pi, nv); g = np.random.default_rng(seed); P = np.array([[np.sin(b)*np.cos(a), np.cos(b), np.sin(b)*np.sin(a)] for b in v for a in u]) * r * np.array(sc); P = P * (1 + jit * (g.random((len(P), 1)) - .5)); f = []
        for j in range(nv - 1):
            for i in range(nu): a = j*nu+i; b = j*nu+(i+1) % nu; f += [[a, b, a+nu], [b, b+nu, a+nu]]
        return s.add(P + np.array(c), f, col, m, 0 if jit > .25 else 1)
def rot(yaw=0, pitch=0, roll=0):
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll); return np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]]) @ np.array([[cp, -sp, 0], [sp, cp, 0], [0, 0, 1]])
def tf(p=(0, 0, 0), yaw=0, pitch=0, roll=0, sc=1.): T = np.eye(4); T[:3, :3] = rot(yaw, pitch, roll) * np.asarray(sc); T[:3, 3] = p; return T
MZ = np.diag([1., 1., -1., 1.])
def weld_normals(v, f, sm, ang=48):
    """なめらかな面だけ法線を平均する"""
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); ar = np.linalg.norm(fn, axis=1, keepdims=True); fu = fn / np.maximum(ar, 1e-12); fu[ar[:, 0] < 1e-9] = (0, 1, 0); out = np.repeat(fu[:, None], 3, 1); s = np.where(sm > 0)[0]
    if len(s):
        key = np.round(v[f[s]].reshape(-1, 3) * 400).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); k = inv.max() + 1; order = np.argsort(inv); acc = np.zeros((k, 3)); np.add.at(acc, inv, np.repeat(fn[s], 3, 0)); la = np.linalg.norm(acc, axis=1, keepdims=True); a = np.where(la > 1e-9, acc / np.maximum(la, 1e-12), [0, 1, 0]); n = a[inv].reshape(-1, 3, 3); c = np.cos(np.radians(ang)); ok = (n * fu[s][:, None]).sum(-1) > c; out[s] = np.where(ok[..., None], n, fu[s][:, None])
    return out
def oct_enc(n): n = n / np.abs(n).sum(-1, keepdims=True); x, y = n[..., 0], n[..., 1]; m = n[..., 2] < 0; X = np.where(m, (1 - abs(y)) * np.where(x >= 0, 1, -1), x); Y = np.where(m, (1 - abs(x)) * np.where(y >= 0, 1, -1), y); q = lambda t: np.clip((t + 1) * 32767.5, 0, 65535).astype(np.uint32); return q(X) | q(Y) << 16
def bake_ao(v, f, n, dist, ns=40, ground=True):
    """頂点ごとの遮蔽（Embree の Python 版を使わず、格子探索つき numba で求める）"""
    import trimesh; m = trimesh.Trimesh(v, f, process=False)
    return m
class Lib:
    def __init__(s): s.names = []; s.M = []
    def add(s, name, mesh, ao=6., ground=True): s.names.append(name); s.M.append((mesh.arrays(), ao, ground)); return len(s.names) - 1
    def write(s, P):
        import json; pos, nrm, col, idx, tri = [], [], [], [], [0]; nv = 0; info = {}
        for name, ((v, f, c, m, sm), ao, ground) in zip(s.names, s.M):
            n = weld_normals(v, f, sm); q = v[f].reshape(-1, 3); nn = n.reshape(-1, 3); cc = np.repeat(c, 3, 0) / 255.; key = np.concatenate([np.round(q * 1000).astype(np.int64), np.round(nn * 100).astype(np.int64), np.round(cc * 255).astype(np.int64)], 1); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); q, nn, cc = q[first], nn[first], cc[first]; a = ao_embree(v, f, q, nn, ao, ground) if ao > 0 else np.ones(len(q)); e = np.clip(np.concatenate([cc / 1.0 * .5 * 2, a[:, None]], 1), 0, 1) * 255 + .5; e = e.astype(np.uint32); lin = np.sqrt((cc ** 2.2) ) ; e = np.concatenate([np.clip(lin * 255 + .5, 0, 255).astype(np.uint32), np.clip(a[:, None] * 255, 0, 255).astype(np.uint32)], 1)
            pos.append(q.astype(np.float32)); nrm.append(oct_enc(nn)); col.append(e[:, 0] | e[:, 1] << 8 | e[:, 2] << 16 | e[:, 3] << 24); fi = inv.reshape(-1, 3) + nv; idx.append(np.concatenate([fi, m[:, None]], 1).astype(np.int32)); nv += len(q); tri.append(tri[-1] + len(f)); info[name] = {'id': len(tri) - 2, 'tris': len(f), 'min': v.min(0).round(2).tolist(), 'max': v.max(0).round(2).tolist()}
        P.put('mdl.pos', np.concatenate(pos)); P.put('mdl.nrm', np.concatenate(nrm).astype(np.uint32)); P.put('mdl.col', np.concatenate(col).astype(np.uint32)); P.put('mdl.idx', np.concatenate(idx)); P.put('mdl.tri', np.array(tri, np.int32)); P.put('mdl.mat', np.array(MAT, np.float32)); json.dump(info, open(P.d + '/models.json', 'w')); return info
import numba as nb
@nb.njit(parallel=True, fastmath=True, cache=True)
def _ao(tv, lo, hi, cst, cid, cdim, cell, org, q, n, dirs, dist, ground):
    N = q.shape[0]; out = np.ones(N, np.float32)
    for i in nb.prange(N):
        nx, ny, nz = n[i]; occ = 0.; tot = 0.; sx = 1. if nz >= 0 else -1.; a = -1. / (sx + nz); b = nx * ny * a; t1 = (1 + sx*nx*nx*a, sx*b, -sx*nx); t2 = (b, sx + ny*ny*a, -ny)
        for d in range(dirs.shape[0]):
            dx = dirs[d,0]*t1[0]+dirs[d,1]*t2[0]+dirs[d,2]*nx; dy = dirs[d,0]*t1[1]+dirs[d,1]*t2[1]+dirs[d,2]*ny; dz = dirs[d,0]*t1[2]+dirs[d,1]*t2[2]+dirs[d,2]*nz; ox = q[i,0]+nx*.01*cell; oy = q[i,1]+ny*.01*cell; oz = q[i,2]+nz*.01*cell; best = dist
            # 格子を一定間隔でたどる
            st = cell*.5; ns = int(dist/st) + 1; last = -1; t = 0.
            for s in range(ns):
                X = int((ox+dx*t-org[0])/cell); Y = int((oy+dy*t-org[1])/cell); Z = int((oz+dz*t-org[2])/cell); t += st
                if X < 0 or Y < 0 or Z < 0 or X >= cdim[0] or Y >= cdim[1] or Z >= cdim[2]: break
                c = (Z*cdim[1]+Y)*cdim[0]+X
                if c == last: continue
                last = c
                for k in range(cst[c], cst[c+1]):
                    T = tv[cid[k]]; e1x = T[1,0]-T[0,0]; e1y = T[1,1]-T[0,1]; e1z = T[1,2]-T[0,2]; e2x = T[2,0]-T[0,0]; e2y = T[2,1]-T[0,1]; e2z = T[2,2]-T[0,2]; px = dy*e2z-dz*e2y; py = dz*e2x-dx*e2z; pz = dx*e2y-dy*e2x; det = e1x*px+e1y*py+e1z*pz
                    if abs(det) < 1e-12: continue
                    iv = 1/det; tx = ox-T[0,0]; ty = oy-T[0,1]; tz = oz-T[0,2]; u = (tx*px+ty*py+tz*pz)*iv
                    if u < 0 or u > 1: continue
                    qx = ty*e1z-tz*e1y; qy = tz*e1x-tx*e1z; qz = tx*e1y-ty*e1x; v = (dx*qx+dy*qy+dz*qz)*iv
                    if v < 0 or u+v > 1: continue
                    h = (e2x*qx+e2y*qy+e2z*qz)*iv
                    if h > 1e-3 and h < best: best = h
                if best < t: break
            w = 1.
            if best < dist: occ += (1 - best/dist)*.95
            elif ground and dy < -.02: occ += .35
            tot += w
        out[i] = 1 - occ/tot
    return out
def ao_embree(v, f, q, n, dist, ground):
    tv = v[f].astype(np.float32); lo = tv.min(1); hi = tv.max(1); org = lo.min(0) - .01; ext = (hi.max(0) - org + .02); cell = max(float((ext.prod() / max(len(f), 1)) ** (1/3) * 1.6), float(ext.max()) / 90, .02); dim = np.maximum(np.ceil(ext / cell).astype(int), 1); a = np.clip(((lo - org) / cell).astype(int), 0, dim-1); b = np.clip(((hi - org) / cell).astype(int), 0, dim-1); cells, ids = [], []
    for i in range(len(f)):
        g = np.mgrid[a[i,2]:b[i,2]+1, a[i,1]:b[i,1]+1, a[i,0]:b[i,0]+1].reshape(3, -1); cells.append((g[0]*dim[1]+g[1])*dim[0]+g[2]); ids.append(np.full(g.shape[1], i))
    cells = np.concatenate(cells); ids = np.concatenate(ids); o = np.argsort(cells, kind='stable'); cid = ids[o].astype(np.int32); cst = np.searchsorted(cells[o], np.arange(dim.prod()+1)).astype(np.int64); k = 32; i = np.arange(k) + .5; ph = np.pi * (1 + 5**.5) * i; ct = np.sqrt(1 - i/k); st = np.sqrt(1 - ct*ct); dirs = np.stack([st*np.cos(ph), st*np.sin(ph), ct], 1).astype(np.float32)
    return _ao(tv, lo, hi, cst, cid, dim.astype(np.int64), cell, org.astype(np.float32), q.astype(np.float32), n.astype(np.float32), dirs, float(dist), ground)
