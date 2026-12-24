"""ブラウザ版（3D版）のデータを作る。使い方: pack.py <世界のフォルダ> <出力フォルダ> [--cfg web.json] [heights tex inst models noise]
数値は「となりとの差」にしてから縮め（.bin = deflate）、絵は WebP にする。読み方は web/data.js
web.json（作品ごと、なければスターリングラード用の値）: patch=地形の図ごとの間引き・細かさ・絵の幅と画質、globe=地球儀の図、groups=場面ごとに使う図の組、ground=高さを調べる順"""
import numpy as np, json, sys, os, re, zlib, time
from PIL import Image
av = sys.argv[1:]; CFG = json.load(open(av.pop(av.index('--cfg')+1))) if '--cfg' in av else {}; av = [a for a in av if a != '--cfg']; W, O = av[0], av[1]; what = av[2:] or ['heights', 'tex', 'inst', 'models', 'noise']; os.makedirs(O, exist_ok=True); MF = f'{O}/pack.json'; M = json.load(open(MF)) if os.path.exists(MF) else {}
INFO = {l.split()[0]: l.split() for l in open(W + '/manifest.txt')}; DT = {'f32': np.float32, 'u32': np.uint32, 'u8': np.uint8, 'i32': np.int32}
def arr(n): q = INFO[n]; return np.memmap(f'{W}/{q[2]}', DT[q[1]], 'r', shape=tuple(int(v) for v in q[4:4+int(q[3])]))
def put(n, b): open(f'{O}/{n}.bin', 'wb').write(zlib.compress(b, 9)); return os.path.getsize(f'{O}/{n}.bin')
NP = sum(1 for k in INFO if k.endswith('.h') and k.startswith('patch'))
# 図ごとの設定: s=高さの間引き, q=高さの刻み(m), alb=色の絵の幅, aq=画質, w=水の絵の幅, n=向きの絵の幅(なし=高さから作る), surf=白波の絵も出す
PC = {int(k): v for k, v in CFG.get('patch', {'0': dict(s=2, q=4., alb=1536, aq=84, w=1281), '1': dict(s=3, q=1., alb=2048, aq=84, w=2048), '2': dict(s=3, q=.25, alb=3072, aq=80, w=2560, n=2048), '3': dict(s=3, q=.05, alb=4096, aq=86, w=2048, n=2048)}).items()}; GLB = CFG.get('globe', [])
def box(a, s): # s×s の平均（端はそのまま）
    nz, nx = a.shape; p = np.pad(np.asarray(a, np.float32), s//2, 'edge'); o = np.zeros(((nz-1)//s+1, (nx-1)//s+1), np.float32); n = s//2*2+1
    for j in range(n):
        for i in range(n): o += p[j:j+nz, i:i+nx][::s, ::s]
    return o / (n*n)
def heights():
    M['patch'] = []; M['groups'] = CFG.get('groups', {'all': {'slots': {str(i): i for i in range(NP)}}}); M['ground'] = CFG.get('ground', list(range(NP))[::-1]); M['grounds'] = CFG.get('grounds', {})
    for i in range(NP):
        h = arr(f'patch{i}.h'); m = [float(v) for v in arr(f'patch{i}.meta')]; full = [m[0], m[1], m[0]+(h.shape[1]-1)*m[2], m[1]+(h.shape[0]-1)*m[2]]
        if i in GLB: M['patch'].append({'globe': 1, 'full': full}); continue # 地球儀は、なめらかな球に絵をはる
        s, q = PC[i]['s'], PC[i]['q']; a = box(h, s) if s > 1 else np.asarray(h); lo = float(a.min()); u = np.round((a - lo)/q).astype(np.int32); r = u.copy(); r[:, 1:] -= u[:, :-1]; r[1:] -= u[:-1]; r[1:, 1:] += u[:-1, :-1]; z = np.where(r >= 0, r*2, -r*2-1).astype(np.uint32); assert z.max() < 65536
        n = put(f'h{i}', (z & 255).astype(np.uint8).tobytes() + (z >> 8).astype(np.uint8).tobytes()); M['patch'].append({'x0': m[0], 'z0': m[1], 'dx': m[2]*s, 'nx': a.shape[1], 'nz': a.shape[0], 'lo': lo, 'q': q, 'full': full, 'hole': m[6:10]}); print('heights', i, a.shape, n)
def rgba(a): a = np.asarray(a); return a.view(np.uint8).reshape(*a.shape, 4)
def webp(n, im, q, **k): im.save(f'{O}/{n}.webp', 'WEBP', quality=q, method=6, **k); return os.path.getsize(f'{O}/{n}.webp')
def tiles(L): # 白黒の絵を縦に並べる
    w, h = L[0].size; t = Image.new('L', (w, h*len(L))); [t.paste(x, (0, h*k)) for k, x in enumerate(L)]; return t
def tex():
    M['tex'] = {}
    for i in range(NP):
        c = PC[i]; a = rgba(arr(f'patch{i}.alb')); w = min(c['alb'], a.shape[1]); hh = round(w*a.shape[0]/a.shape[1]); im = Image.fromarray(a[..., :3]).resize((w, hh), Image.LANCZOS); M['tex'][f'alb{i}'] = [w, hh]; print('alb', i, w, hh, webp(f'alb{i}', im, c['aq']), flush=True)
        if c.get('surf'): w4 = min(2048, a.shape[1]); h4 = round(w4*a.shape[0]/a.shape[1]); M['tex'][f'surf{i}'] = [w4, h4]; print('surf', i, webp(f'surf{i}', Image.fromarray(np.ascontiguousarray(a[..., 3])).resize((w4, h4), Image.BOX), 72), flush=True)
        n = rgba(arr(f'patch{i}.nao')); w2 = min(c['w'], n.shape[1]); h2 = round(w2*n.shape[0]/n.shape[1]); T = [Image.fromarray(np.ascontiguousarray(n[..., 3])).resize((w2, h2), Image.LANCZOS)]; M['tex'][f'w{i}'] = [w2, h2]; print('water', i, w2, h2, webp(f'w{i}', T[0], 78), flush=True)
        if 'n' in c: w3 = min(c['n'], n.shape[1]) if CFG else c['n']; h3 = round(w3*n.shape[0]/n.shape[1]); M['tex'][f'n{i}'] = [w3, h3]; print('nrm', i, webp(f'n{i}', tiles([Image.fromarray(np.ascontiguousarray(n[..., d] if d == 2 else np.clip((n[..., d].astype(np.float32)-128)*2+128, 0, 255).astype(np.uint8))).resize((w3, h3), Image.LANCZOS) for d in (0, 1, 2)]), 80), flush=True)
        if f'patch{i}.albB' in INFO: a = rgba(arr(f'patch{i}.albB')); w = 4096; hh = round(w*a.shape[0]/a.shape[1]); M['tex'][f'alb{i}B'] = [w, hh]; print('albB', i, webp(f'alb{i}B', Image.fromarray(a[..., :3]).resize((w, hh), Image.LANCZOS), 84), flush=True)
        for k in range(4):
            if f'patch{i}.aux{k}' in INFO: a = rgba(arr(f'patch{i}.aux{k}')); w = 2048; hh = round(w*a.shape[0]/a.shape[1]); M['tex'][f'aux{i}_{k}'] = [w, hh]; print('aux', i, k, webp(f'aux{i}_{k}', tiles([Image.fromarray(np.ascontiguousarray(a[..., d])).resize((w, hh), Image.LANCZOS) for d in range(4)]), 78), flush=True)
def names(): N = json.load(open(W + '/models.json')); return N if isinstance(N, list) else [k for k, _ in sorted(N.items(), key=lambda q: q[1]['id'])]
def inst(cell=400.):
    N = names(); LV = [(arr(f'patch{i}.h'), arr(f'patch{i}.meta')) for i in reversed(range(NP))]; M['sets'] = {}; r = np.random.default_rng(3)
    def G(x, z):
        o = np.full(len(x), np.nan)
        for h, m in LV:
            u, v = (x-m[0])/m[2], (z-m[1])/m[2]; ok = np.isnan(o) & (u >= 0) & (v >= 0) & (u < h.shape[1]-1) & (v < h.shape[0]-1); i, j = u[ok].astype(int), v[ok].astype(int); a, b = u[ok]-i, v[ok]-j; o[ok] = (h[j, i]*(1-a)+h[j, i+1]*a)*(1-b)+(h[j+1, i]*(1-a)+h[j+1, i+1]*a)*b
        return o # 地球の丸みの分は元の高さに入っている
    for s in [k[4:] for k in INFO if k.startswith('set.')]:
        if s in CFG.get('raw', []): # 数の少ない組は、位置と向きをそのまま入れる: x z y yaw 大きさ×3 (f32), 色 (u32), 模型 (u8)
            A = np.asarray(arr('set.' + s)); ci = np.floor(A[:, 0]/cell).astype(int)*4096+np.floor(A[:, 2]/cell).astype(int); od = np.lexsort((A[:, 7], ci)); A, ci = A[od], ci[od]; F = np.stack([A[:, 0], A[:, 2], A[:, 1], A[:, 3], A[:, 4], A[:, 5], A[:, 6]]).astype('<f4'); _, uk = np.unique(ci, return_counts=True)
            b = F.view(np.uint8).reshape(7, -1, 4).transpose(0, 2, 1).tobytes()+A[:, 8].copy().view(np.uint8).reshape(-1, 4).T.tobytes()+A[:, 7].astype(np.uint8).tobytes(); M['sets'][s] = {'n': len(A), 'cell': cell, 'raw': 1, 'ck': uk.tolist()}; print('set', s, len(A), 'cells', len(uk), 'bytes', put('set' + s, b), flush=True); continue
        A = np.asarray(arr('set.' + s)); fen = np.array([n.startswith('fence') for n in N])[A[:, 7].astype(int)]; A = A[~fen | (r.random(len(A)) < .5)]; md = A[:, 7].astype(np.uint8); cx, cz = np.floor(A[:, 0]/cell).astype(int), np.floor(A[:, 2]/cell).astype(int); x0, z0 = int(cx.min()), int(cz.min()); nx = int(cx.max())-x0+1; ci = (cz-z0)*nx+(cx-x0); od = np.lexsort((A[:, 0], md, ci)); A, md, ci, cx, cz = A[od], md[od], ci[od], cx[od], cz[od]; n = len(A)
        qx, qz = np.clip((A[:, 0]-cx*cell)/cell*4096, 0, 4095).astype(int), np.clip((A[:, 2]-cz*cell)/cell*4096, 0, 4095).astype(int); dy = np.clip(np.round((A[:, 1]-G(A[:, 0].astype(float), A[:, 2].astype(float)))/.05)+80, 0, 255).astype(np.uint8); tc = A[:, 8].copy().view(np.uint32); sc = np.clip(np.round((A[:, 4:7]-.5)/1.2*31), 0, 31).astype(int); sv = sc[:, 0] | sc[:, 1] << 5 | sc[:, 2] << 10; tv = (tc & 255) >> 3 | ((tc >> 8 & 255) >> 2) << 5 | ((tc >> 16 & 255) >> 3) << 11; q8 = lambda a: (np.round(a/(2*np.pi)*256).astype(int) & 255).astype(np.uint8)
        pl = [md, (qx & 255).astype(np.uint8), (qz & 255).astype(np.uint8), (qx >> 8 | (qz >> 8) << 4).astype(np.uint8), q8(A[:, 3]), (sv & 255).astype(np.uint8), (sv >> 8).astype(np.uint8), (tv & 255).astype(np.uint8), (tv >> 8).astype(np.uint8), np.clip(np.round(A[:, 12]*15), 0, 15).astype(np.uint8), dy, q8(A[:, 13]), q8(A[:, 14])]; uc, uk = np.unique(ci, return_counts=True)
        M['sets'][s] = {'n': n, 'cell': cell, 'x0': x0, 'z0': z0, 'nx': nx, 'ci': uc.tolist(), 'ck': uk.tolist()}; print('set', s, n, 'cells', len(uc), 'bytes', put('set' + s, b''.join(p.tobytes() for p in pl)), [round(len(zlib.compress(p.tobytes(), 6))/1e3) for p in pl], flush=True)
def models():
    import fast_simplification as fs; from scipy.spatial import cKDTree
    N = names(); pos, nrm, col, idx, tri, mat = [np.asarray(arr('mdl.' + k)) for k in ('pos', 'nrm', 'col', 'idx', 'tri', 'mat')]; M['mat'] = mat.tolist(); M['models'] = {}; VP, VN, VC, IX = [], [], [], []; vo = io = 0
    rank = lambda n: 0 if n.startswith(('apt', 'ruin', 'hall', 'hallr', 'univ', 'stat', 'elev', 'mill', 'pavl', 'rub')) else 1
    def oct_(n): p = (n & 65535)*(2/65535)-1, (n >> 16)*(2/65535)-1; x, y = p; z = 1-np.abs(x)-np.abs(y); ox, oy = x.copy(), y.copy(); s = z < 0; x[s] = (1-np.abs(oy[s]))*np.where(ox[s] >= 0, 1, -1); y[s] = (1-np.abs(ox[s]))*np.where(oy[s] >= 0, 1, -1); v = np.stack([x, y, z], 1); return v/np.linalg.norm(v, axis=1, keepdims=True)
    def enc(v): v = v/np.maximum(np.abs(v).sum(1, keepdims=True), 1e-9); x, y = v[:, 0].copy(), v[:, 1].copy(); s = v[:, 2] < 0; x2 = np.where(s, (1-np.abs(y))*np.where(x >= 0, 1, -1), x); y2 = np.where(s, (1-np.abs(x))*np.where(y >= 0, 1, -1), y); return np.round(np.stack([x2, y2], 1)*127).astype(np.int8)
    nv = oct_(nrm.astype(np.int64)); cv = rgba(col)
    for mi, name in enumerate(N):
        t = idx[tri[mi]:tri[mi+1]]; P = pos[t[:, :3]]; Nn = nv[t[:, :3]]; C = cv[t[:, :3]].astype(np.float32); mt = t[:, 3]; lo, hi = pos[t[:, :3].ravel()].min(0), pos[t[:, :3].ravel()].max(0); sz = np.maximum(hi-lo, 1e-3); L = []; nt = len(t); fn = np.cross(P[:, 1]-P[:, 0], P[:, 2]-P[:, 0]); ar = np.linalg.norm(fn, axis=1); fn /= np.maximum(ar, 1e-9)[:, None]
        def simp(target):
            k = np.round((P.reshape(-1, 3)-lo)/sz*20000).astype(np.int64); _, fi, inv = np.unique(k, axis=0, return_index=True, return_inverse=True); vv = P.reshape(-1, 3)[fi].astype(np.float32); f = inv.reshape(-1, 3); f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]; v2, f2 = fs.simplify(vv, f.astype(np.int32), target_reduction=float(np.clip(1-target/len(f), .01, .995)), agg=4); Q = v2[f2]; g = np.cross(Q[:, 1]-Q[:, 0], Q[:, 2]-Q[:, 0]); a = np.linalg.norm(g, axis=1); ok = a > 1e-6; Q, g = Q[ok], g[ok]/a[ok][:, None]; d = float(sz.max())
            kd = cKDTree(np.concatenate([P.mean(1), fn*d*.25], 1)); _, w = kd.query(np.concatenate([Q.mean(1), g*d*.25], 1), k=min(5, nt)); w = w.reshape(len(Q), -1); aw = ar[w]+1e-9; cc = (C.mean(1)[w]*aw[..., None]).sum(1)/aw.sum(1, keepdims=True); return Q, np.repeat(g[:, None], 3, 1), np.repeat(cc[:, None], 3, 1), mt[w[:, 0]]
        def paint(Q, g): # 元の面から色と材質を写す
            d = float(sz.max()); kd = cKDTree(np.concatenate([P.mean(1), fn*d*.25], 1)); _, w = kd.query(np.concatenate([Q.mean(1), g*d*.25], 1), k=min(5, nt)); w = w.reshape(len(Q), -1); aw = ar[w]+1e-9; cc = (C.mean(1)[w]*aw[..., None]).sum(1)/aw.sum(1, keepdims=True); return Q, np.repeat(g[:, None], 3, 1), np.repeat(cc[:, None], 3, 1), mt[w[:, 0]]
        def cluster(target): # 頂点を粗い格子に寄せて面を減らす（ばらばらの部品が多い廃墟用）
            for n in (64, 48, 36, 28, 22, 18, 14, 11, 9, 7, 6, 5, 4, 3):
                h = max(float(sz.max())/n, 1e-3); k = np.round((P-lo)/h).astype(np.int64); u = k[..., 0]*4000001+k[..., 1]*2003+k[..., 2]; ok = (u[:, 0] != u[:, 1]) & (u[:, 1] != u[:, 2]) & (u[:, 0] != u[:, 2]); f = np.sort(u, 1); _, fi = np.unique(f[ok], axis=0, return_index=True); w = np.where(ok)[0][fi]; Q = lo+k[w]*h; Q = np.minimum(np.maximum(Q, lo), hi).astype(np.float32); g = np.cross(Q[:, 1]-Q[:, 0], Q[:, 2]-Q[:, 0]); a = np.linalg.norm(g, axis=1); q = a > 1e-6; Q, g = Q[q], g[q]/a[q][:, None]
                if len(Q) <= target: return paint(Q, g)
            return paint(Q, g)
        def red(target):
            if nt <= target*1.25: return full
            r = simp(target) if nt > 60 else full; return r if len(r[0]) <= target*1.6 else cluster(int(target*1.5))
        def plain(target): # 建物の遠景用: 大きな面（壁・屋根）だけを残し、落とした窓や戸の色を同じ向きの面へ混ぜる
            od = np.argsort(-ar); ca = np.cumsum(ar[od])/ar.sum(); k = int(min(len(od), max(12, np.searchsorted(ca, .90)+1))); k = min(k, target); w = np.sort(od[:k]); rest = np.sort(od[k:]); ax = lambda f: np.argmax(np.abs(f), 1)*2+(np.take_along_axis(f, np.argmax(np.abs(f), 1)[:, None], 1)[:, 0] > 0); C2 = C[w].copy(); aw, ar_ = ax(fn[w]), ax(fn[rest])
            for d in range(6):
                a, b = w[aw == d], rest[ar_ == d]
                if len(a) and len(b): f = min(.5, ar[b].sum()/ar[a].sum()); C2[aw == d] += f*((C[b].mean(1)*ar[b][:, None]).sum(0)/ar[b].sum()-(C[a].mean(1)*ar[a][:, None]).sum(0)/ar[a].sum())
            return P[w], Nn[w], np.clip(C2, 0, 255), mt[w]
        full = (P, Nn, C, mt); big = rank(name) == 0; land = name.startswith(('univ', 'stat', 'elev', 'mill', 'pavl')); city = big or name.startswith(('hut', 'shed', 'fence', 'tree', 'bush', 'pole', 'deb', 'rail', 'wag', 'tram', 'loco', 'stack', 'oil', 'wtank', 'wall', 'pier', 'hog', 'trench', 'tent')) and not name.startswith('wtankp')
        kind = next((k for k, v in CFG.get('lod', {}).items() if any(re.fullmatch(q, name) for q in v)), 'other' if CFG else '') # 遠くで使う簡単な形の細かさ
        lv = [full, *[full if q == 0 else (plain(220) if nt > 120 else full) if kind == 'bld' else red(q) for q in {'fleet': (2400, 460), 'plane': (1000, 420), 'tree': (120, 30), 'bld': (0, 150), 'other': (700, 300)}[kind]]] if kind else [full, red(1200), red(420)] if land else [red(1700), red(420), red(110)] if big else [red(900), red(110), red(26)] if city else [full, red(2000 if nt > 3000 else 900), red(700 if nt > 3000 else 420)]
        for li, (Pq, Nq, Cq, mq) in enumerate(lv):
            if li and lv[li] is lv[li-1]: L.append(L[-1]); continue
            q = np.round((Pq.reshape(-1, 3)-lo)/sz*65535).astype(np.uint16); e = enc(Nq.reshape(-1, 3)); c = np.clip(np.round(Cq.reshape(-1, 4)), 0, 255).astype(np.uint8); mm = np.repeat(mq, 3).astype(np.uint8); K = np.concatenate([q.astype(np.int32), e.astype(np.int32), c.astype(np.int32), mm[:, None]], 1); _, fi, inv = np.unique(K, axis=0, return_index=True, return_inverse=True); o = np.argsort(fi); rk = np.empty_like(o); rk[o] = np.arange(len(o)); ix = rk[inv.ravel()]; fi = fi[o]; assert len(fi) < 65536
            VP.append(q[fi]); VN.append(np.concatenate([e[fi].view(np.uint8), mm[fi][:, None]], 1)); VC.append(c[fi]); IX.append(ix.astype(np.uint16)); L.append([vo, len(fi), io, len(ix)]); vo += len(fi); io += len(ix)
        up = fn[:, 1] > .55; wc = lambda s: [round(float(v), 1) for v in ((C.mean(1)[s]*ar[s][:, None]).sum(0)/max(ar[s].sum(), 1e-9))] if s.any() else [90, 80, 70, 255]
        M['models'][name] = {'id': mi, 'lo': [round(float(v), 3) for v in lo], 'sz': [round(float(v), 3) for v in sz], 'lod': L, 'wall': wc(~up), 'roof': wc(up)}
    VP, VN, VC, IX = [np.concatenate(a) for a in (VP, VN, VC, IX)]; M['mdl'] = {'nv': int(vo), 'ni': int(io)}; b = VP.T.astype('<u2'); print('models', len(N), 'verts', vo, 'tris', io//3, 'bytes', put('mdl', (b & 255).astype(np.uint8).tobytes()+(b >> 8).astype(np.uint8).tobytes()+VN.T.tobytes()+VC.T.tobytes()+(IX & 255).astype(np.uint8).tobytes()+(IX >> 8).astype(np.uint8).tobytes()), flush=True)
def noise(): # 512角の白黒を縦に5枚: むら2枚・波の傾き2枚・立体のむら（64枚を8×8に並べたもの）
    n = rgba(arr('noise2')); w = rgba(arr('wave')); v = np.asarray(arr('noise3')); t = np.concatenate([np.concatenate([v[j*8+i] for i in range(8)], 1) for j in range(8)], 0); L = [n[..., 0], n[..., 1], w[..., 0], w[..., 1], t]; print('noise', [x.shape for x in L], webp('noise', tiles([Image.fromarray(np.ascontiguousarray(x)) for x in L]), 92))
    c = json.load(open(W + '/city.json'))
    if not c.get('fires'): put('city', b'{}'); return
    f = np.array(c['fires'], float).reshape(-1, 3) if not isinstance(c['fires'][0], list) else np.array(c['fires'], float); print('city', f.shape, put('city', json.dumps({'bank': [[round(float(a), 1) for a in b] for b in c['bank']], 'fires': [[round(a), round(b), round(q, 2)] for a, b, q in f.tolist()]}, separators=(',', ':')).encode()))
t0 = time.time()
for w in what: globals()[w](); json.dump(M, open(MF, 'w'), separators=(',', ':')); print(w, round(time.time()-t0, 1), 's', flush=True)
