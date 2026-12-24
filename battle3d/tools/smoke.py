"""煙・爆発の流体計算（MAC格子・MacCormack移流・渦の強調・FFTによる圧力解法）。結果は sqrt(濃さ) と 温度 の8bit列。"""
import numpy as np, numba as nb, sys, time, os; sys.path.insert(0, os.path.dirname(__file__))
from scipy import fft as sf
from bake import PackW
F = np.float32
@nb.njit(fastmath=True, inline='always')
def tri(q, x, y, z):
    nz, ny, nx = q.shape; x = min(max(x, 0.), nx - 1.001); y = min(max(y, 0.), ny - 1.001); z = min(max(z, 0.), nz - 1.001); i = int(x); j = int(y); k = int(z); a = x - i; b = y - j; c = z - k
    return ((q[k,j,i]*(1-a)+q[k,j,i+1]*a)*(1-b)+(q[k,j+1,i]*(1-a)+q[k,j+1,i+1]*a)*b)*(1-c)+((q[k+1,j,i]*(1-a)+q[k+1,j,i+1]*a)*(1-b)+(q[k+1,j+1,i]*(1-a)+q[k+1,j+1,i+1]*a)*b)*c
@nb.njit(fastmath=True, inline='always')
def vel(u, v, w, x, y, z): return tri(u, x + .5, y, z), tri(v, x, y + .5, z), tri(w, x, y, z + .5)
@nb.njit(parallel=True, fastmath=True, cache=True)
def adv(q, u, v, w, dt, ox, oy, oz, sharp):
    nz, ny, nx = q.shape; o = np.empty_like(q)
    for k in nb.prange(nz):
        for j in range(ny):
            for i in range(nx):
                x = i - ox; y = j - oy; z = k - oz; a, b, c = vel(u, v, w, x, y, z); a2, b2, c2 = vel(u, v, w, x - .5*dt*a, y - .5*dt*b, z - .5*dt*c); X = x - dt*a2; Y = y - dt*b2; Z = z - dt*c2; f = tri(q, X + ox, Y + oy, Z + oz)
                if sharp > 0:
                    r = tri(q, i, j, k); a3, b3, c3 = vel(u, v, w, X, Y, Z); xi = X + dt*a3; yi = Y + dt*b3; zi = Z + dt*c3; back = tri(q, xi + ox, yi + oy, zi + oz) if False else 0.
                    # 端数を戻す代わりに3次に近い補正（両隣の曲率を使う）
                    I = min(max(X + ox, 1.), nx - 2.001); J = min(max(Y + oy, 1.), ny - 2.001); K = min(max(Z + oz, 1.), nz - 2.001); ii = int(I); jj = int(J); kk = int(K); fa = I - ii; fb = J - jj; fc = K - kk
                    cx = q[kk,jj,ii-1] - q[kk,jj,ii] - q[kk,jj,ii+1] + q[kk,jj,min(ii+2,nx-1)]; cy = q[kk,jj-1,ii] - q[kk,jj,ii] - q[kk,jj+1,ii] + q[kk,min(jj+2,ny-1),ii]; cz = q[kk-1,jj,ii] - q[kk,jj,ii] - q[kk+1,jj,ii] + q[min(kk+2,nz-1),jj,ii]
                    g = f - sharp * .25 * (cx*fa*(1-fa) + cy*fb*(1-fb) + cz*fc*(1-fc)); lo = 1e9; hi = -1e9
                    for d in range(8):
                        t = q[kk + (d >> 2), jj + ((d >> 1) & 1), ii + (d & 1)]; lo = min(lo, t); hi = max(hi, t)
                    f = min(max(g, lo), hi)
                o[k,j,i] = f
    return o
@nb.njit(parallel=True, fastmath=True, cache=True)
def div_(u, v, w):
    nz, ny, nx = u.shape[0], u.shape[1], u.shape[2] - 1; d = np.empty((nz, ny, nx), np.float32)
    for k in nb.prange(nz):
        for j in range(ny):
            for i in range(nx): d[k,j,i] = u[k,j,i+1] - u[k,j,i] + v[k,j+1,i] - v[k,j,i] + w[k+1,j,i] - w[k,j,i]
    return d
@nb.njit(parallel=True, fastmath=True, cache=True)
def grad_(u, v, w, p, wx, wz):
    nz, ny, nx = p.shape
    for k in nb.prange(nz + 1):
        for j in range(ny + 1):
            for i in range(nx + 1):
                if k < nz and j < ny: u[k,j,i] -= (p[k,j,i] if i < nx else 0.) - (p[k,j,i-1] if i > 0 else 0.)
                if k < nz and i < nx: v[k,j,i] = 0. if j == 0 else v[k,j,i] - ((p[k,j,i] if j < ny else 0.) - p[k,j-1,i])
                if j < ny and i < nx: w[k,j,i] -= (p[k,j,i] if k < nz else 0.) - (p[k-1,j,i] if k > 0 else 0.)
@nb.njit(parallel=True, fastmath=True, cache=True)
def forces(u, v, w, den, tem, dt, buoy, weight, eps):
    nz, ny, nx = den.shape; ox = np.zeros((nz, ny, nx), np.float32); oy = np.zeros_like(ox); oz = np.zeros_like(ox); m = np.zeros_like(ox)
    for k in nb.prange(1, nz - 1):
        for j in range(1, ny - 1):
            for i in range(1, nx - 1):
                g = lambda q, a, b, c: 0.
                wy = .25*((w[k,j+1,i]+w[k+1,j+1,i])-(w[k,j-1,i]+w[k+1,j-1,i])); vz = .25*((v[k+1,j,i]+v[k+1,j+1,i])-(v[k-1,j,i]+v[k-1,j+1,i])); uz = .25*((u[k+1,j,i]+u[k+1,j,i+1])-(u[k-1,j,i]+u[k-1,j,i+1])); wx = .25*((w[k,j,i+1]+w[k+1,j,i+1])-(w[k,j,i-1]+w[k+1,j,i-1])); vx = .25*((v[k,j,i+1]+v[k,j+1,i+1])-(v[k,j,i-1]+v[k,j+1,i-1])); uy = .25*((u[k,j+1,i]+u[k,j+1,i+1])-(u[k,j-1,i]+u[k,j-1,i+1]))
                ox[k,j,i] = wy - vz; oy[k,j,i] = uz - wx; oz[k,j,i] = vx - uy; m[k,j,i] = (ox[k,j,i]**2 + oy[k,j,i]**2 + oz[k,j,i]**2)**.5
    for k in nb.prange(1, nz - 1):
        for j in range(1, ny - 1):
            for i in range(1, nx - 1):
                gx = m[k,j,i+1]-m[k,j,i-1]; gy = m[k,j+1,i]-m[k,j-1,i]; gz = m[k+1,j,i]-m[k-1,j,i]; l = 1/((gx*gx+gy*gy+gz*gz)**.5+1e-5); gx *= l; gy *= l; gz *= l; e = eps*dt*min(1., .15+den[k,j,i]*3)
                fx = e*(gy*oz[k,j,i]-gz*oy[k,j,i]); fy = e*(gz*ox[k,j,i]-gx*oz[k,j,i]); fz = e*(gx*oy[k,j,i]-gy*ox[k,j,i]); u[k,j,i] += fx; v[k,j,i] += fy + dt*(buoy*.5*(tem[k,j,i]+tem[k,j-1,i]) - weight*.5*(den[k,j,i]+den[k,j-1,i])); w[k,j,i] += fz
class Sim:
    def __init__(s, nx, ny, nz):
        s.n = (nz, ny, nx); s.u = np.zeros((nz, ny, nx+1), F); s.v = np.zeros((nz, ny+1, nx), F); s.w = np.zeros((nz+1, ny, nx), F); s.d = np.zeros(s.n, F); s.t = np.zeros(s.n, F); s.k, s.j, s.i = np.meshgrid(np.arange(nz, dtype=F), np.arange(ny, dtype=F), np.arange(nx, dtype=F), indexing='ij')
        l = lambda n: 2 - 2*np.cos(np.pi*(np.arange(n)+1)/n); m = 2 - 2*np.cos(np.pi*(np.arange(ny)+.5)/ny); s.lam = (l(nz)[:, None, None] + m[None, :, None] + l(nx)[None, None, :]).astype(F)
    def project(s):
        d = -div_(s.u, s.v, s.w); d = sf.dstn(d, type=2, axes=(0, 2), workers=4, overwrite_x=True); d = sf.dct(d, type=4, axis=1, workers=4, overwrite_x=True); d /= s.lam; d = sf.idct(d, type=4, axis=1, workers=4, overwrite_x=True); p = sf.idstn(d, type=2, axes=(0, 2), workers=4, overwrite_x=True).astype(F); grad_(s.u, s.v, s.w, p, 0., 0.)
    def step(s, dt, buoy, weight, eps, cool, diss, wind=(0., 0.), drag=.0):
        forces(s.u, s.v, s.w, s.d, s.t, dt, buoy, weight, eps); s.project(); u, v, w = s.u, s.v, s.w; s.u = adv(u, u, v, w, dt, .5, 0, 0, 1.); s.v = adv(v, u, v, w, dt, 0, .5, 0, 1.); s.w = adv(w, u, v, w, dt, 0, 0, .5, 1.); s.d = adv(s.d, u, v, w, dt, 0, 0, 0, 1.); s.t = adv(s.t, u, v, w, dt, 0, 0, 0, 1.); s.t *= np.exp(-cool*dt*(1 + s.t*1.5)).astype(F) if True else 1; s.d *= np.exp(-diss*dt)
        if drag: s.u *= 1-drag*dt; s.v *= 1-drag*dt; s.w *= 1-drag*dt
    def edges(s, m=5): # 横と上の端で濃さを消す
        for ax, n in ((0, s.n[0]), (2, s.n[2]), (1, s.n[1])):
            r = np.arange(n, dtype=F); f = np.minimum(1, (n - 1 - r) / m); f = np.minimum(f, r / m) if ax != 1 else f; sh = [1, 1, 1]; sh[ax] = n; s.d *= f.reshape(sh); s.t *= f.reshape(sh)
def E8(d, t): return (np.sqrt(np.clip(d, 0, 1))*255).astype(np.uint8), None if t is None else (np.clip(t/1.1, 0, 1)*255).astype(np.uint8)
def run(kind, sid, out, seed=0):
    r = np.random.default_rng(seed); t0 = time.time(); fr = []
    def noise(S, sc, th): # なめらかな乱れ
        a = r.random(4) * 100; return np.sin(S.i/sc + a[0] + 2.1*np.sin(S.k/sc*.8 + th)) * np.sin(S.k/sc*1.1 + a[1] + 1.7*np.sin(S.i/sc*.9 - th*1.3)) * np.sin(S.j/sc*.9 + a[2] - th*2)
    if kind in ('plume', 'oil', 'drift'):
        nx, ny, nz = {'plume': (184, 216, 112), 'oil': (216, 232, 136), 'drift': (256, 112, 112)}[kind]; S = Sim(nx, ny, nz); GH = (1 + {'plume': 2.6, 'oil': 1.8, 'drift': 1.2}[kind]*(S.j/ny)); TH = np.exp(-np.maximum(0, S.j/ny - .05)*7); R = {'plume': 8., 'oil': 14., 'drift': 7.}[kind]; cx = {'plume': 34, 'oil': 46, 'drift': 24}[kind]; cz = nz/2; q = np.hypot(S.i - cx, S.k - cz); src = np.clip((R - q)/2.5, 0, 1) * (S.j < 5); wx = {'plume': .62, 'oil': .80, 'drift': 1.15}[kind]; WP = (wx * (1 - .75*np.exp(-np.arange(ny, dtype=F)/{'plume': 40, 'oil': 44, 'drift': 14}[kind])))[None, :, None]; ph = r.random((9, 3)) * 7; pre, N, sub = {'plume': (380, 150, 2), 'oil': (400, 150, 2), 'drift': (330, 150, 2)}[kind]; dt = 1.; b = {'plume': .055, 'oil': .062, 'drift': .030}[kind]
        if wx: S.u += WP
        for it in range(pre + N*sub):
            m = 0
            for p in ph: m = m + np.exp(-((S.i[:, :6] - cx - R*.8*np.sin(p[0] + it*.031*(1+p[1]*.2)))**2 + (S.k[:, :6] - cz - R*.8*np.cos(p[2] + it*.027*(1+p[0]*.2)))**2) / (R*.42)**2) * (.6 + .5*np.sin(it*.11*(1+p[1]*.3) + p[2]*3))
            k = src[:, :6] * np.clip(m*1.1 + .12, 0, 1.25); S.d[:, :6] = np.maximum(S.d[:, :6], k); S.t[:, :6] = np.maximum(S.t[:, :6], k*1.05); S.v[:, 1:6] += (.10 * k[:, :5])
            S.step(dt, b, .004, {'plume': .34, 'oil': .38, 'drift': .26}[kind], {'plume': .0036, 'oil': .0032, 'drift': .012}[kind], .0005 if kind != 'drift' else .0012)
            if wx: S.u += (WP - S.u) * {'plume': .006, 'oil': .006, 'drift': .012}[kind]
            S.edges(6)
            if it % 100 == 0: print(kind, it, round(time.time() - t0), 's', flush=True)
            if it >= pre and (it - pre) % sub == 0: fr.append(E8(S.d*GH, S.t*TH))
        vs = 1/ny if kind != 'drift' else 1/ny; org = (-cx*vs, 0, -cz*vs)
    elif kind in ('bomb', 'blast', 'puff'):
        nx, ny, nz = {'bomb': (128, 128, 128), 'blast': (144, 208, 144), 'puff': (72, 72, 72)}[kind]; S = Sim(nx, ny, nz); cx, cz = nx/2, nz/2; R = {'bomb': 11., 'blast': 16., 'puff': 7.}[kind]; n = 13 if kind != 'puff' else 7; ang = r.random((n, 2)); N, sub = {'bomb': (96, 2), 'blast': (150, 2), 'puff': (56, 2)}[kind]; dt = 1.
        shape = np.zeros(S.n, F); jets = np.zeros(S.n, F); ex = S.i - cx; ey = S.j + .5; ez = S.k - cz; rr = np.sqrt(ex*ex + ey*ey + ez*ez) + 1e-3
        for a in ang: # 噴き上がる筋
            th = a[0]*2*np.pi; el = np.radians(35 + 52*a[1]); d = (np.cos(th)*np.cos(el), np.sin(el), np.sin(th)*np.cos(el)); c = (ex*d[0] + ey*d[1] + ez*d[2])/rr; jets = np.maximum(jets, np.clip((c - .93)/.06, 0, 1)*(.7 + .6*a[1]))
        lump = 1 + .55*noise(S, R*.45, 1.) + .35*noise(S, R*.22, 2.); shape = np.clip((R*lump*(1 + .5*jets) - rr)/2.5, 0, 1); S.d = shape.astype(F)*1.15; S.t = shape.astype(F)*{'bomb': 1.0, 'blast': 1.35, 'puff': .55}[kind]
        for it in range(N*sub):
            if it < 7: # 膨張
                k = {'bomb': 1.55, 'blast': 1.9, 'puff': 1.2}[kind] * (1 - it/7); g = np.clip(S.d, 0, 1) * k * (.75 + .9*jets) * np.clip(rr/R, 0, 1.4); fx = g*ex/rr; fy = g*ey/rr*1.15; fz = g*ez/rr; S.u[:, :, 1:-1] += .5*(fx[:, :, 1:] + fx[:, :, :-1]); S.v[:, 1:-1] += .5*(fy[:, 1:] + fy[:, :-1]); S.w[1:-1] += .5*(fz[1:] + fz[:-1])
            u, v, w = S.u, S.v, S.w
            if it < 7: # 押しのける力を残すため、最初だけ圧力を弱める
                forces(u, v, w, S.d, S.t, dt, .03, .002, .3); sv = (u.copy(), v.copy(), w.copy()); S.project(); a = .55*(1 - it/7); S.u = S.u*(1-a) + sv[0]*a; S.v = S.v*(1-a) + sv[1]*a; S.w = S.w*(1-a) + sv[2]*a; u, v, w = S.u, S.v, S.w; S.u = adv(u, u, v, w, dt, .5, 0, 0, 1.); S.v = adv(v, u, v, w, dt, 0, .5, 0, 1.); S.w = adv(w, u, v, w, dt, 0, 0, .5, 1.); S.d = adv(S.d, u, v, w, dt, 0, 0, 0, 1.); S.t = adv(S.t, u, v, w, dt, 0, 0, 0, 1.)
            else: S.step(dt, {'bomb': .045, 'blast': .062, 'puff': .022}[kind], {'bomb': .006, 'blast': .003, 'puff': .006}[kind], .34, {'bomb': .030, 'blast': .014, 'puff': .05}[kind], {'bomb': .008, 'blast': .0022, 'puff': .022}[kind], drag=.010)
            S.edges(6)
            if it % sub == 0: fr.append(E8(S.d, S.t))
        vs = 1/ny; org = (-cx*vs, 0, -cz*vs)
    elif kind == 'splash': # 水柱（弾道で飛ぶ水しぶきを格子に集める）
        nx, ny, nz = 72, 160, 72; n = 260000; N = 72; th = r.random(n)*2*np.pi; u = r.random(n); core = u < .55; el = np.where(core, 88 - 5*np.abs(r.normal(size=n)), 82 - 15*r.random(n)); sp = np.where(core, 4.5*(.35 + .65*r.random(n)**.6), 3.2*r.random(n)**.7); lob = 1 + .25*np.sin(th*5 + 1) + .2*np.sin(th*9 + 2); sp *= np.where(core, 1, lob); vx = sp*np.cos(np.radians(el))*np.cos(th); vz = sp*np.cos(np.radians(el))*np.sin(th); vy = sp*np.sin(np.radians(el)); p0 = r.normal(size=(2, n))*2.2; g = .066; dl = r.random(n)*5
        from scipy.ndimage import gaussian_filter as gf
        for f in range(N):
            t = np.maximum(f*1.9 - dl, 0); dr = 1/(1 + .012*t); x = nx/2 + p0[0] + vx*t*dr; z = nz/2 + p0[1] + vz*t*dr; y = 1 + vy*t*dr - .5*g*t*t; ok = (y > 0) & (t > 0) & (x > 1) & (x < nx-2) & (z > 1) & (z < nz-2) & (y < ny-2); h, _ = np.histogramdd(np.stack([z[ok], y[ok], x[ok]], 1), bins=(nz, ny, nx), range=((0, nz), (0, ny), (0, nx))); a = gf(h.astype(F), .75 + f*.030)*.42; fade = max(0, 1 - f/N)**.55; foam = np.exp(-((S_i - nx/2)**2 + (S_k - nz/2)**2)/(9 + f*.55)**2)*np.exp(-S_j/3.)*.8*fade if f else 0
            if f == 0: S_k, S_j, S_i = np.meshgrid(np.arange(nz, dtype=F), np.arange(ny, dtype=F), np.arange(nx, dtype=F), indexing='ij')
            fr.append(E8(np.clip(a, 0, 1.4)*fade + foam, None))
        vs = 1/ny; org = (-nx/2*vs, 0, -nz/2*vs)
    D = np.stack([a for a, _ in fr]); P = PackW(out); P.put(f'sim{sid}.den', D); P.put(f'sim{sid}.meta', np.array([vs, *org], F))
    if fr[0][1] is not None: P.put(f'sim{sid}.tem', np.stack([b for _, b in fr]))
    P.close(); print(kind, sid, D.shape, 'mean', round(float(D.mean()), 2), 'max', D.max(), round(time.time() - t0, 1), 's', flush=True)
IDS = {'plume': 0, 'oil': 1, 'drift': 2, 'bomb': 3, 'blast': 4, 'puff': 5, 'splash': 6}
if __name__ == '__main__':
    out = sys.argv[1]
    for k in sys.argv[2:]: run(k, IDS[k], f'{out}/{k}', 11 + IDS[k])
