"""render.cpp を Python から使うための薄い包み。"""
import ctypes, os, subprocess, numpy as np
from scipy.ndimage import uniform_filter
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = os.environ.get('OM_BUILD', HERE + '/../build'); os.makedirs(BUILD, exist_ok=True)
SO = BUILD + '/render.so'; SRC = [HERE + '/' + f for f in ('render.cpp', 'develop.h', 'ballskin.h')]
if not os.path.exists(SO) or os.path.getmtime(SO) < max(os.path.getmtime(f) for f in SRC):
    subprocess.run(['g++', '-O3', '-march=native', '-ffast-math', '-fno-finite-math-only', '-shared', '-fPIC', '-std=c++17', SRC[0], '-o', SO + '.tmp', '-lembree4', '-lpthread'], check=True); os.replace(SO + '.tmp', SO)
_l = ctypes.CDLL(SO); P, I = ctypes.c_void_p, ctypes.c_int
def fp(a): return np.ascontiguousarray(a, np.float32)
def ptr(a): return a.ctypes.data_as(P)
_l.om_new.restype = P; _l.om_new.argtypes = [I]
for n, a in dict(om_tex=[P, I, I, P, ctypes.c_float, ctypes.c_float], om_mat=[P, P], om_mat_set=[P, I, P], om_mesh=[P, I, P, P, P, P, I, P, P, I], om_static=[P, I, I], om_gain=[P, I] + [ctypes.c_float] * 6, om_env=[P, P], om_sun=[P, P], om_proj=[P, P], om_blue=[P, I, P],
                 om_lm_set=[P, P], om_lm_get=[P, P], om_bake=[P, I, I, I, P], om_probes=[P, I, P, I, P, I, P, I], om_probe_get=[P, P], om_probe_set=[P, I, P, I, P, I, P, P], om_frame=[P, I, P, P, P, I, P, I, P, I, P, P], om_fm_clear=[P], om_fm_add=[P, I, P, P, P, I, P, P], om_render=[P, P, P, P], om_mask=[P, P], om_add=[P, P, I, I, P, P], om_skin=[I, P, P], om_develop=[P, P, I, I, P, P, P]).items(): getattr(_l, n).argtypes = a

class Renderer:
    def __init__(self, threads=4): self.c = _l.om_new(threads); self.nm = 0; self.aux = None
    def tex(self, img, cm):                    # img: HxWx4 uint8, cm: (横, 縦) の実寸
        img = np.ascontiguousarray(img, np.uint8); return _l.om_tex(self.c, img.shape[1], img.shape[0], ptr(img), 1 / cm[0], 1 / cm[1])
    @staticmethod
    def _m(base=(.8, .8, .8), tex=-1, rough=.6, f0=.04, metal=0, nrm=-1, bump=0., emis=0., refl=0, sheen=0., flag=0): return fp([*base, tex, rough, f0, metal, nrm, bump, emis, refl, sheen, flag, 0, 0, 0])
    def mat(self, **k): return _l.om_mat(self.c, ptr(self._m(**k)))
    def mat_set(self, i, **k): _l.om_mat_set(self.c, i, ptr(self._m(**k)))
    def mesh(self, m, stat=False, luv=None):
        V, N, T, L, C, F, M = m.arrays() if hasattr(m, 'arrays') else m; V, N, T = fp(V), fp(N), fp(T); F = np.ascontiguousarray(F, np.uint32); M = np.ascontiguousarray(M, np.uint32); L = fp(luv) if luv is not None else None
        return _l.om_mesh(self.c, len(V), ptr(V), ptr(N), ptr(T), ptr(L) if L is not None else None, len(F), ptr(F), ptr(M), 1 if stat else 0)
    def static(self, w, h): self.lw, self.lh = w, h; _l.om_static(self.c, w, h)
    def gain(self, m, g=(1, 1, 1), e=(0, 0, 0)): _l.om_gain(self.c, m, *map(float, g), *map(float, e))
    def env(self, up, mid, down, kd, ka, kb, kL, fd, fcos, fL): _l.om_env(self.c, ptr(fp([*up, *mid, *down, *kd, ka, kb, *kL, *fd, fcos, *fL])))
    def sun(self, d, L, ang=.012, gobo=-1, gs=1., gu=0., gv=0., s1=0., s2=0.): _l.om_sun(self.c, ptr(fp([*d, *L, ang, gobo, gs, gu, gv, s1, s2])))
    def proj(self, p, look, up, tw, th, L, tex, v0, vspan):
        p, look = np.asarray(p, float), np.asarray(look, float); f = look - p; f /= np.linalg.norm(f); r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f); _l.om_proj(self.c, ptr(fp([*p, *r, *u, *f, tw, th, *L, tex, v0, vspan])))
    def blue(self, b): b = np.ascontiguousarray(b, np.uint8); _l.om_blue(self.c, b.shape[0], ptr(b))
    def skin(self, img, cols): img = np.ascontiguousarray(img, np.uint8); _l.om_skin(img.shape[0], ptr(img), ptr(fp(np.ravel(cols))))
    def bake(self, nkey=64, namb=256, bounces=3): _l.om_bake(self.c, nkey, namb, bounces, None)
    def probes(self, x, y, z, n=1024): self.pg = [fp(x), fp(y), fp(z)]; _l.om_probes(self.c, len(x), ptr(self.pg[0]), len(y), ptr(self.pg[1]), len(z), ptr(self.pg[2]), n)
    def save(self, f):
        lm = np.zeros(12 * self.lw * self.lh, np.float32); _l.om_lm_get(self.c, ptr(lm)); n = 81 * np.prod([len(a) for a in self.pg]); pr = np.zeros(n, np.float32); _l.om_probe_get(self.c, ptr(pr)); np.savez(f, lm=lm.astype(np.float16), pr=pr, x=self.pg[0], y=self.pg[1], z=self.pg[2])
    def load(self, f):
        d = np.load(f); lm = d['lm'].astype(np.float32); assert lm.size == 12 * self.lw * self.lh; _l.om_lm_set(self.c, ptr(lm)); x, y, z, pr = fp(d['x']), fp(d['y']), fp(d['z']), fp(d['pr']); _l.om_probe_set(self.c, len(x), ptr(x), len(y), ptr(y), len(z), ptr(z), ptr(pr))
    def frame(self, inst=(), balls=(), curves=None, meshes=()):
        """inst: [(形, 行列a(3x4), 行列b, 色, 発光, 質感 or -1)]  balls: [(中心a, 中心b, r, qa, qb, 色, 発光, 質感)]"""
        im = np.array([[i[0], i[5]] for i in inst] or [[0, 0]], np.int32); ix = fp([np.r_[np.asarray(i[1]).T.ravel(), np.asarray(i[2]).T.ravel()] for i in inst] or [[0] * 24]); ic = fp([[*i[3], *i[4]] for i in inst] or [[0] * 6]); bd = fp([[*b[0], *b[1], b[2], *b[3], *b[4], *b[5], *b[6], b[7]] for b in balls] or [[0] * 22])
        _l.om_fm_clear(self.c)
        for m in meshes: V, N, T, L, C, F, M = m.arrays(); V, N, T = fp(V), fp(N), fp(T); F = np.ascontiguousarray(F, np.uint32); M = np.ascontiguousarray(M, np.uint32); _l.om_fm_add(self.c, len(V), ptr(V), ptr(N), ptr(T), len(F), ptr(F), ptr(M))
        if curves is None: cv, ci, cc = fp([[0] * 4]), np.zeros(1, np.uint32), fp([[0] * 6]); nv = ni = 0
        else: cv, ci, cc = fp(curves[0]), np.ascontiguousarray(curves[1], np.uint32), fp(curves[2]); nv, ni = len(cv), len(ci)
        _l.om_frame(self.c, len(inst), ptr(im), ptr(ix), ptr(ic), len(balls), ptr(bd), nv, ptr(cv), ni, ptr(ci), ptr(cc))
    def render(self, W, H, spp, cam0, cam1, sky=1., sun=1., proj=0., amb2=0., seed=0, y0=0, y1=None, fix=False):
        y1 = H if y1 is None else y1; q = [sky, sun, proj, amb2, 0, 0, 0, 0]; r = [c for cam in (cam0, cam1) for k in ('p', 'r', 'u', 'f') for c in cam[k]] + [cam0['tw'], cam1['tw'], cam0['foc'], cam1['foc'], cam0['lens'], cam1['lens']]
        aux = np.zeros((y1 - y0, W, 15), np.float32); a = fp(q + r); b = np.array([W, H, spp, seed, y0, y1, int(fix), 0], np.int32); _l.om_render(self.c, ptr(a), ptr(b), ptr(aux)); return aux
    def render_fine(self, W, H, *a, seed=0, tol=1., most=128, exposure=1.):
        """強くぼけた場面用。標本の並びを変えて重ね描きし、画面の明るさ(0..255)で tol より荒れている画素だけに、光線を倍々に足していく"""
        acc, st, mask, n, add = np.zeros((H, W, 15), np.float32), np.zeros((H, W, 6), np.float32), np.ones((H, W), np.uint8), 0, 2; _l.om_mask(self.c, ptr(mask))
        while True:
            for _ in range(add): x = self.render(W, H, 32, *a, seed=seed + 100003 * n); _l.om_add(self.c, ptr(x), W, H, ptr(acc), ptr(st)); n += 1
            k = st[..., 0]; m = st[..., 1] / k; v = uniform_filter(np.maximum(0, st[..., 2] / k - m * m) * k / (k - 1), 9); se = np.sqrt(v / k) * exposure * 112 * np.maximum(m * exposure, .002) ** (1 / 2.4 - 1)      # 112 * x ** (1 / 2.4 - 1) = 光の量が少し変わったとき、画面の明るさがどれだけ動くか
            mask[:] = se > tol; self.fine_log = n, round(float(k.mean()), 2), round(float(mask.mean()), 4)
            if n >= most or mask.mean() < 2e-4: break
            add = n
        _l.om_mask(self.c, None); acc /= k[..., None]; acc[..., 9:12] /= np.maximum(np.linalg.norm(acc[..., 9:12], axis=2, keepdims=True), 1e-6); acc[..., 14] /= k; return acc
    def develop(self, aux, exposure=1., bloom=.05, vig=.25, grain=.012, sat=1.05, con=.12, fade=(0, 0, 0), fadeA=0., seed=0, dn=1., tint=(1, 1, 1), lin=False):
        H, W = aux.shape[:2]; out = np.zeros((H, W, 3), np.uint8); p = fp([exposure, bloom, vig, grain, sat, con, *fade, fadeA, seed, dn, *tint]); l = np.zeros((H, W, 3), np.float32) if lin else None; _l.om_develop(self.c, ptr(aux), W, H, ptr(p), ptr(out), ptr(l) if lin else None); return (out, l) if lin else out

def camera(pos, look, width, roll=0., lens=0., foc=None, up=(0, 0, 1)):
    """width = look の位置で画面の横幅が何 cm か"""
    p, l = np.asarray(pos, float), np.asarray(look, float); f = l - p; d = np.linalg.norm(f); f /= d; r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f); c, s = np.cos(np.radians(roll)), np.sin(np.radians(roll)); r, u = r * c + u * s, u * c - r * s
    return dict(p=p, r=r, u=u, f=f, tw=width / 2 / d, foc=d if foc is None else foc, lens=lens)
