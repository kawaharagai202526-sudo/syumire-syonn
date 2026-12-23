"""からくり装置の寸法（単位 cm）。x=右, y=奥(壁の面が0、手前がマイナス), z=上（机の面が0）。
物理計算と3D形状の両方が、ここの数字だけを見て作られる。"""
import numpy as np
G = 981.0
R_BALL = 2.2; M_BALL = 58.0            # 玉の半径と重さ（木より重い樹脂製）
GAUGE = 2.6; R_WIRE = 0.24             # レールの間隔と太さ
REFF = float(np.sqrt((R_BALL + R_WIRE) ** 2 - (GAUGE / 2) ** 2)) - R_WIRE * 0  # 玉の中心からレール中心線までの高さ
R_ROLL = float(np.sqrt(R_BALL ** 2 - (GAUGE / 2 * R_BALL / (R_BALL + R_WIRE)) ** 2))   # 転がり半径
CRR = 0.004
START = np.array([0.0, -4.6, 139.0])   # 「？」の点
Y_A, Y_B, Y_C = -4.6, -11.0, -14.8     # 坂道の面 → 折り返し後の面 → 一回転のあとの面
Z_LOOP = 100.0; R_LOOP = 8.2
R_JUMP = 10.5; L_EXIT = 3.0
HOOP = np.array([-40.3, -15.0, 103.0]); HOOP_R = 4.7; HOOP_RT = 0.36

def energy_v2(z, v02=0.0, z0=None):
    beta = .4 * (R_BALL / R_ROLL) ** 2
    return v02 + 2 * G * ((START[2] if z0 is None else z0) - z) / (1 + beta)

def smooth(x): x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)

def build_path(theta_deg, ds=.02):
    """玉の中心が通る曲線。theta_deg = 発射台の出口の角度。"""
    pts = [START.copy()]; info = {}
    p = START.copy(); phi1 = np.radians(4.6); s = 0.0
    def push(d):
        nonlocal p, s
        p = p + d * ds; s += ds; pts.append(p.copy())
    # 1) ゆるい坂: 最初の 2cm は平らに近く、そこから 4.6° へ
    L1 = 38.5
    while s < L1:
        f = -(np.radians(2.0) + (phi1 - np.radians(2.0)) * smooth(s / 8)); push(np.array([np.cos(f), 0, np.sin(f)]))
    info['s_hair0'] = s
    # 2) 手前へ折り返す（向きを -180° 回す）
    Rh = (Y_A - Y_B) / 2; Lh = np.pi * Rh * 1.36; s0 = s
    # 向きの変化は台形（はじめと終わりをなめらかに）
    n = int(Lh / ds); u = (np.arange(n) + .5) / n; k = np.minimum(1, np.minimum(u, 1 - u) / .28); k = np.cumsum(k) / k.sum() * np.pi
    for a in k:
        f = -phi1 * 1.3; push(np.array([np.cos(f) * np.cos(-a), np.cos(f) * np.sin(-a), np.sin(f)]))
    info['s_hair1'] = s; p[1] = p[1]
    # 3) 下り坂: 玉がレールから浮かないぎりぎりの丸みで落とす → 谷 → 一回転 → 平ら → 発射台
    phi = -phi1 * 1.3; y0 = p[1]
    PH = np.radians(-62)
    while phi > PH:
        v2 = energy_v2(p[2]) * .97; kap = .80 * G * np.cos(phi) / v2 * smooth((s - info['s_hair1']) / 2.5); phi -= kap * ds; push(np.array([-np.cos(phi), 0, np.sin(phi)]))
    info['s_steep'] = s
    # 谷: 半径 Rv で水平まで起こす。高さが Z_LOOP に合うまで直線を伸ばす
    Rv = 10.0; tr = 2.4                       # tr = 曲がり始めをなめらかにする長さ
    def valley(z_start, ph):
        z = z_start; f = ph; ss = 0
        while f < 0:
            f += min(1, ss / tr) / Rv * ds; z += np.sin(f) * ds; ss += ds
        return z
    while valley(p[2], phi) > Z_LOOP: push(np.array([-np.cos(phi), 0, np.sin(phi)]))
    ss = 0
    while phi < 0:
        phi += min(1, ss / tr) / Rv * ds; ss += ds; push(np.array([-np.cos(phi), 0, np.sin(phi)]))
    info['s_loop0'] = s; info['x_loop'] = p[0]; info['z_loop'] = p[2]
    # 一回転: 曲がり具合を 1/Rv → 1/R_LOOP へなめらかに。横へ (Y_C-Y_B) ずらす
    Lt = 3.0; kv, kl = 1 / Rv, 1 / R_LOOP; ph = 0.; i0 = len(pts); ss = 0
    while ph < 2 * np.pi:
        k = kv + (kl - kv) * smooth(ss / Lt); rem = 2 * np.pi - ph
        k = min(k, max(kl * smooth(rem / (Lt * kl * .55)), .012)); ph += k * ds; ss += ds; push(np.array([-np.cos(ph), 0, np.sin(ph)]))
    i1 = len(pts); info['s_loop1'] = s
    arr = np.array(pts); n = i1 - i0
    arr[i0:i1, 1] += (Y_C - Y_B) * smooth((np.arange(n) + 1) / n); pts = [q for q in arr]; p = arr[-1].copy()
    # 平ら → 発射台の円弧
    e = s + L_EXIT
    while s < e: push(np.array([-1., 0, 0]))
    info['s_jump0'] = s; info['p_jump0'] = p.copy(); ph = 0.; ss = 0; TH = np.radians(theta_deg)
    while ph < TH:
        ph += min(1, .15 + ss / 1.5) / R_JUMP * ds; ss += ds; push(np.array([-np.cos(ph), 0, np.sin(ph)]))
    info['s_end'] = s
    c = np.array(pts); N = len(c)
    from scipy.ndimage import gaussian_filter1d as gf
    T = np.gradient(c, ds, axis=0); T = gf(T, 6, axis=0, mode='nearest'); T /= np.linalg.norm(T, axis=1, keepdims=True)
    K = np.gradient(T, ds, axis=0); K = gf(K, 25, axis=0, mode='nearest'); K -= T * np.sum(K * T, 1, keepdims=True)
    v2 = np.maximum(energy_v2(c[:, 2]) * .96, 0)
    g = np.array([0, 0, -G]); need = K * v2[:, None] - (g - T * (T @ g)[:, None]); need = gf(need, 60, axis=0, mode='nearest')
    need -= T * np.sum(need * T, 1, keepdims=True); nn = need / np.linalg.norm(need, axis=1, keepdims=True)
    ss = np.arange(N) * ds
    return np.column_stack([ss, c, T, K, nn]), info

# ---- 最後のらせん → 「！」 ----
Y_END = -7.4                               # 「！」の面
END = np.array([0.0, Y_END, 4.85])         # 玉が「！」の点になる位置（穴に落ちる直前の中心）
RAIL2_START = np.array([34.6, -4.6, 21.0])
HELIX_X = 21.5; HELIX_R = 10.0; TURNS = 2

def build_path2(slow=.5, turns=TURNS, ds=.02, z0=None, z1=None):
    """着地台 → らせん（手前へ張り出しながら turns 回転）→ 「！」の足もと。"""
    from scipy.ndimage import gaussian_filter1d as gf
    p = RAIL2_START.copy(); z0 = p[2] if z0 is None else z0; z1 = END[2] if z1 is None else z1
    psi = np.pi; xy = [p[:2].copy()]; q = p[:2].copy()
    def go(L, k0=0., k1=0.):
        nonlocal psi, q
        n = max(1, int(round(L / ds)))
        for i in range(n):
            psi += (k0 + (k1 - k0) * (i + .5) / n) * ds; q = q + np.array([np.cos(psi), np.sin(psi)]) * ds; xy.append(q.copy())
    k = 1 / HELIX_R; tr = 5.0                 # tr = 曲がり始めと終わりをなめらかにする長さ
    go(p[0] - HELIX_X - tr * .5); go(tr, 0, k); go((2 * np.pi * turns - k * tr) / k, k, k); go(tr, k, 0)
    yb = q[1]; Lr = q[0] - 2.4; n = int(round(Lr / ds)); u = (np.arange(n) + 1) / n
    for a in u: xy.append(np.array([q[0] - Lr * a, yb + (Y_END - yb) * smooth(a)]))
    xy = np.array(xy); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]; L = d[-1]
    # 高さの配分: slow が小さいほど最初がゆるく（ゆっくり転がり出す）、最後は平らに近づく
    w = 1.0 - .72 * smooth((d - (L - 26)) / 26); w *= slow + (1 - slow) * smooth(d / 42); h = np.cumsum(w); h = (h - h[0]) / (h[-1] - h[0]); z = z0 + (z1 - z0) * h
    c = np.column_stack([xy, z]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; ss = np.arange(0, s[-1], ds)
    c = np.column_stack([np.interp(ss, s, c[:, i]) for i in range(3)])
    T = gf(np.gradient(c, ds, axis=0), 8, axis=0, mode='nearest'); T /= np.linalg.norm(T, axis=1, keepdims=True)
    K = gf(np.gradient(T, ds, axis=0), 25, axis=0, mode='nearest'); K -= T * np.sum(K * T, 1, keepdims=True)
    beta = .4 * (R_BALL / R_ROLL) ** 2; v2 = 25. ** 2 + 2 * G * (c[0, 2] - c[:, 2]) / (1 + beta) * .95
    g = np.array([0, 0, -G]); need = K * v2[:, None] - (g - T * (T @ g)[:, None]); need = gf(need, 70, axis=0, mode='nearest'); need -= T * np.sum(need * T, 1, keepdims=True)
    return np.column_stack([ss, c, T, K, need / np.linalg.norm(need, axis=1, keepdims=True)])

_cache = {}
def rail_for(theta_deg):
    """発射台の角度だけを変えたレール。85°まで作った曲線を、出口の角度が theta になる所で切る。"""
    if 'full' not in _cache: _cache['full'] = build_path(86.0)
    a, info = _cache['full']; j = int(info['s_jump0'] / .02); ang = np.degrees(np.arctan2(a[j:, 6], -a[j:, 4]))
    k = np.nonzero(ang >= theta_deg)[0]; n = j + (int(k[0]) if len(k) else len(ang) - 1) + 1          # 作った範囲より大きい角度なら、先端まで全部
    return a[:n].copy(), {**info, 's_end': a[n - 1, 0]}

if __name__ == '__main__':
    a, i = build_path(62); print({k: (round(float(v), 2) if np.ndim(v) == 0 else np.round(v, 2)) for k, v in i.items()}); print(a.shape, a[-1, 1:4], 'reff', REFF, 'roll', R_ROLL)
