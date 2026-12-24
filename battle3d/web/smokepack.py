"""煙の計算結果を、ブラウザ用の「動く絵」（6方向の光＋濃さ＋熱）にまとめる。使い方: smokepack.py <simsの親[,親…]> <simgain.json> <出力フォルダ> [web.json]
web.json の smoke={種類: [番号, コマ数, 絵の幅]} で使う種類をえらぶ。spray=水しぶきの光の弱まり方（小さいほど白く明るい）"""
import numpy as np, numba as nb, json, sys, os, time
from PIL import Image
S, GF, O = sys.argv[1:4]; CFG = json.load(open(sys.argv[4])) if len(sys.argv) > 4 else {}; GAIN = json.load(open(GF)); KREF = 3.0; DIR = lambda k: next(p for p in (f'{d}/{k}' for d in S.split(',')) if os.path.isdir(p)); SPRAY = CFG.get('spray', .45)
SP = {'plume': (0, 75, 128), 'oil': (1, 75, 168), 'drift': (2, 75, 224), 'bomb': (3, 48, 128), 'blast': (4, 60, 120), 'puff': (5, 28, 80), 'splash': (6, 36, 72)} # 番号, コマ数, 絵の幅
if 'smoke' in CFG: SP = {k: tuple(v) for k, v in CFG['smoke'].items()}
@nb.njit(parallel=True, fastmath=True, cache=True)
def march(D, T, sg, sl, lean, ex0, ex1, topf, fh, dr):
    nz, ny, nx = D.shape; R = np.zeros((8, ny, nx), np.float32); d = np.empty((nz, ny, nx), np.float32)
    for k in nb.prange(nz):
        for j in range(ny):
            for i in range(nx):
                e = min(min((nx-i)/(nx*ex1), i/(nx*ex0)), min(min(k, nz-k)/(nz*.09), (ny-j)/(ny*topf))); e = min(max(e, 0.), 1.); e = e*e*(3-2*e); gu = min(max((i/nx-.30)*1.45, 0.), 1.); gu = gu*gu*(3-2*gu); gh = min(max((j/ny-.30)*1.45, 0.), 1.); gh = gh*gh*(3-2*gh); v = D[k, j, i]/255.; d[k, j, i] = v*v*e*(1-.62*dr*gu)*(1-fh*gh)
    U = np.zeros((nz, ny, nx), np.float32); LL = np.zeros((nz, ny, nx), np.float32) # 上向き・左向きの積算
    for k in nb.prange(nz):
        for i in range(nx):
            s = 0.
            for j in range(ny-1, -1, -1): U[k, j, i] = s + d[k, j, i]*.5; s += d[k, j, i]
        for j in range(ny):
            s = 0.
            for i in range(nx): LL[k, j, i] = s + d[k, j, i]*.5; s += d[k, j, i]
    for j in nb.prange(ny):
        for i in range(nx):
            tot = 0.
            for k in range(nz): tot += d[k, j, i]
            od = 0.; a = np.zeros(8); f = lambda q: (.30*np.exp(-q) + .11*np.exp(-q*.5))/.41
            for k in range(nz-1, -1, -1):
                q = d[k, j, i]
                if q < 1e-5: continue
                w = np.exp(-sg*od)*(1-np.exp(-sg*q)); rt = 0.; dn = 0.
                rt = LL[k, j, nx-1] + d[k, j, nx-1]*.5 - LL[k, j, i]; dn = U[k, 0, i] + d[k, 0, i]*.5 - U[k, j, i]
                a[0] += w*f(sl*rt); a[1] += w*f(sl*U[k, j, i]); a[2] += w*f(sl*(od+q*.5)); a[3] += w*f(sl*LL[k, j, i]); a[4] += w*f(sl*dn); a[5] += w*f(sl*(tot-od-q*.5)); a[6] += w
                if T is not None: h = T[k, j, i]/255.; a[7] += w*h*h
                od += q
            tw = max(a[6], 1e-6)
            for c in range(6): R[c, j, i] = a[c]/tw
            R[6, j, i] = 1-np.exp(-sg*od); R[7, j, i] = a[7]/tw*min(1., a[6]*3)
    return R
def fill(a, m): # 煙のない所を、まわりの色でなめらかに埋める
    im = a*m; w = m.copy(); o = a.copy(); done = m > .02; s = 1
    for _ in range(7):
        k = 2**_; q = np.asarray(Image.fromarray(im).resize((max(1, a.shape[1]//k//2), max(1, a.shape[0]//k//2)), Image.BOX).resize(a.shape[::-1], Image.BILINEAR)); z = np.asarray(Image.fromarray(w).resize((max(1, a.shape[1]//k//2), max(1, a.shape[0]//k//2)), Image.BOX).resize(a.shape[::-1], Image.BILINEAR)); n = ~done & (z > 1e-3); o[n] = q[n]/z[n]; done |= n
    o[~done] = .5; return o
t0 = time.time(); AW = 4096; y = 0; META = {}; B = []
for k, (sid, n, tw) in SP.items():
    dk = DIR(k); mf = [l.split() for l in open(f'{dk}/manifest.txt')]; sh = [tuple(map(int, l[-4:])) for l in mf if l[0] == f'sim{sid}.den'][0]; D = np.memmap(f'{dk}/sim{sid}.den.bin', np.uint8, 'r', shape=sh); T = np.memmap(f'{dk}/sim{sid}.tem.bin', np.uint8, 'r', shape=sh) if any(l[0] == f'sim{sid}.tem' for l in mf) else np.zeros((1, 1, 1, 1), np.uint8); vs = float(np.fromfile(f'{dk}/sim{sid}.meta.bin', np.float32)[0]); org = [float(v) for v in np.fromfile(f'{dk}/sim{sid}.meta.bin', np.float32)[1:4]]; nf, nz, ny, nx = sh; th = round(tw*ny/nx); cols = AW//(tw+2); rows = -(-n//cols); META[k] = {'id': sid, 'n': n, 'nf': nf, 'tw': tw, 'th': th, 'cols': cols, 'y': y, 'w': nx*vs, 'h': ny*vs, 'ox': org[0], 'gain': GAIN[k]}; g = GAIN[k]; blk = np.zeros((8, rows*(th+2), AW), np.float32); blk[:6] = .5
    for f in range(n):
        q = min(nf-1, round(f*nf/n) if sid < 3 else round(f*(nf-1)/(n-1))); gn = g[0] if len(g) == 1 else g[min(q, len(g)-1)]; sg = KREF*gn*vs; Tm = np.ascontiguousarray(T[q]) if T.shape[0] > 1 else np.zeros((nz, ny, nx), np.uint8); R = march(np.ascontiguousarray(D[q]), Tm, sg, sg*(SPRAY if sid in (6, 7) else 1.), 1, .03 if sid == 2 else .05, .16 if sid < 3 else .06, .34 if sid < 2 else .12, .72 if sid < 2 else 0., 1. if sid == 2 else 0.)[:, ::-1]
        m = np.asarray(Image.fromarray(np.ascontiguousarray(R[6])).resize((tw, th), Image.BOX)); cx, cy = (f % cols)*(tw+2)+1, (f//cols)*(th+2)+1; z = lambda a: np.asarray(Image.fromarray(np.ascontiguousarray(a)).resize((tw, th), Image.BOX))
        for c in range(6): blk[c, cy-1:cy+th+1, cx-1:cx+tw+1] = np.sqrt(np.clip(np.pad(fill(z(R[c]*R[6])/np.maximum(m, 1e-4), m), 1, 'edge'), 0, 1))
        blk[6, cy:cy+th, cx:cx+tw] = m; blk[7, cy:cy+th, cx:cx+tw] = z(R[7])
    if sid < 3: # 風で流れる向きの傾き（高さ1mあたりの横ずれ）
        q = D[::max(1, nf//24)].astype(np.float32).sum((0, 1)); X = np.arange(nx)*vs + org[0]; Y = (np.arange(ny)+.5)*vs; c = (q*X).sum(1)/np.maximum(q.sum(1), 1e-3); w = q.sum(1)*(Y < Y[-1]*.8); META[k]['lean'] = round(float((w*c*Y).sum()/(w*Y*Y).sum()), 3); print(k, 'lean', META[k]['lean'])
    B.append(blk); y += blk.shape[1]; print(k, sh, (tw, th), n, 'y', y, round(time.time()-t0, 1), 's', flush=True)
A = np.concatenate(B, 1); u = lambda a: (np.clip(a, 0, 1)*255+.5).astype(np.uint8); print(A.shape)
sv = lambda n, im, q: (im.save(f'{O}/{n}.webp', 'WEBP', quality=q, method=5), print(n, os.path.getsize(f'{O}/{n}.webp'), flush=True))
sv('smA', Image.fromarray(np.stack([u(A[c]) for c in (0, 1, 2)], -1)), 80); sv('smB', Image.fromarray(np.stack([u(A[c]) for c in (3, 4, 5)], -1)), 80); sv('smT', Image.fromarray(u(np.sqrt(A[6]))), 86) # 濃さは平方根で入れる（うすい所に四角いむらを出さない）
sv('smH', Image.fromarray(u(np.sqrt(A[7]))), 70)
json.dump({'aw': AW, 'ah': A.shape[1], 'kref': KREF, 'k': META}, open(f'{O}/smoke.json', 'w'), separators=(',', ':'))
