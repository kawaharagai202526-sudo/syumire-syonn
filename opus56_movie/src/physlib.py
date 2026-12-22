"""phys.cpp を Python から使うための薄い包み。"""
import ctypes, os, subprocess, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.environ.get('OM_BUILD', HERE + '/../build')
os.makedirs(BUILD, exist_ok=True)
SO = os.path.join(BUILD, 'phys.so')
SRC = os.path.join(HERE, 'phys.cpp')
if not os.path.exists(SO) or os.path.getmtime(SO) < os.path.getmtime(SRC):
    subprocess.run(['g++', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', '-std=c++17', SRC, '-o', SO], check=True)
_l = ctypes.CDLL(SO)
_d = ctypes.POINTER(ctypes.c_double); _i = ctypes.POINTER(ctypes.c_int)
_l.simulate.argtypes = [_d, ctypes.c_int, _d, ctypes.c_int, _d, _i, ctypes.c_int, _d, _d, _d, ctypes.c_int, _d, ctypes.c_int, _i]
G = 981.0
def D(a): return a.ctypes.data_as(_d)

def rot(axis, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    return {'x': np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), 'y': np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]), 'z': np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]

class World:
    def __init__(self): self.prims = []; self.hinges = []; self.names = {}; self.rails = []
    def _id(self, name):
        if name not in self.names: self.names[name] = len(self.names) + 1
        return self.names[name]
    def add(self, name, typ, p, R=None, h=(0, 0, 0), rr=0, e=.4, mu=.45, body=-1, t_on=-1, crr=.003):
        R = np.eye(3) if R is None else np.asarray(R, float)
        self.prims.append([typ, self._id(name), *p, *R.reshape(-1), *h, rr, e, mu, body, t_on, crr, 0]); return self._id(name)
    def box(self, name, center, size, R=None, rr=.15, **k):  # size=全寸法
        h = np.array(size, float) / 2 - rr
        return self.add(name, 0, center, R, h, rr, **k)
    def capsule(self, name, a, b, rad, **k):
        a, b = np.array(a, float), np.array(b, float); d = b - a; L = np.linalg.norm(d); x = d / L
        t = np.array([0, 0, 1.]) if abs(x[2]) < .9 else np.array([0, 1., 0]); y = np.cross(t, x); y /= np.linalg.norm(y); z = np.cross(x, y)
        return self.add(name, 1, (a + b) / 2, np.stack([x, y, z], 1), (L / 2, 0, 0), rad, **k)
    def torus(self, name, c, axis, R, rt, **k):
        z = np.array(axis, float); z /= np.linalg.norm(z); t = np.array([1., 0, 0]) if abs(z[0]) < .9 else np.array([0, 1., 0]); x = np.cross(t, z); x /= np.linalg.norm(x); y = np.cross(z, x)
        return self.add(name, 2, c, np.stack([x, y, z], 1), (R, 0, 0), rt, **k)
    def plane(self, name, p, n, **k):
        z = np.array(n, float); t = np.array([1., 0, 0]) if abs(z[0]) < .9 else np.array([0, 1., 0]); x = np.cross(t, z); x /= np.linalg.norm(x); y = np.cross(z, x)
        return self.add(name, 3, p, np.stack([x, y, z], 1), **k)
    def hinge(self, name, o, axis, J, th=0, c=0, A1=0, p1=0, A2=0, p2=0, k=0, th0=0, lo=-1e9, hi=1e9, e=.2, latched=0, trig=-1, delay=0, dry=0):
        self.hinges.append([*o, *axis, J, th, c, A1, p1, A2, p2, k, th0, lo, hi, e, latched, trig, delay, dry, self._id(name), 0]); return len(self.hinges) - 1
    def rail(self, name, arr, reff, crr=.004, catch=0., span=6.):
        self.rails.append((arr, [reff, crr, catch, 1, self._id(name), span])); return len(self.rails) - 1
    def run(self, r, m, t_end, p0=(0, 0, 0), v0=(0, 0, 0), w0=(0, 0, 0), rail=-1, s0=0, sd0=0, dt=1/24000, hz=960, stop=True, ecut=6.):
        P = np.array(self.prims, float).reshape(-1, 24) if self.prims else np.zeros((1, 24)); H = np.array(self.hinges, float).reshape(-1, 24) if self.hinges else np.zeros((1, 24))
        st = [0]; ra = []; rc = []
        for a, c in self.rails: ra.append(a); st.append(st[-1] + len(a)); rc += c
        R = np.concatenate(ra) if ra else np.zeros((1, 13)); st = np.array(st, np.int32); rc = np.array(rc or [0.] * 6)
        cfg = np.array([r, m, dt, t_end, hz, G, *p0, *v0, rail, s0, sd0, 1 if stop else 0, *w0, ecut], float)
        nh = len(self.hinges); mx = int(t_end * hz) + 16; out = np.zeros((mx, 18 + nh)); ev = np.zeros((20000, 8)); ne = ctypes.c_int(0)
        R = np.ascontiguousarray(R)
        n = _l.simulate(D(P), len(self.prims), D(H), nh, D(R), st.ctypes.data_as(_i), len(self.rails), D(rc), D(cfg), D(out), mx, D(ev), len(ev), ctypes.byref(ne))
        return Result(out[:n].copy(), ev[:ne.value].copy(), self, hz)

class Result:
    """traj の列: t, x,y,z, qw,qx,qy,qz, vx,vy,vz, contact, N, mode, |w|r, wx,wy,wz, hinge..."""
    def __init__(self, traj, ev, w, hz): self.traj, self.ev, self.hz = traj, ev, hz; self.names = {v: k for k, v in w.names.items()}
    def events(self, name=None): return [(e[0], int(e[1]), self.names.get(int(e[2]), '?'), e[3], e[4:7], e[7]) for e in self.ev if name is None or self.names.get(int(e[2]), '?').startswith(name)]
