"""曲づくりの道具: 楽器ごとに音符を並べ、FluidSynth（FluidR3 GM 音源）で鳴らして、残響をつけて混ぜる"""
import numpy as np, subprocess, os, struct
from scipy.signal import fftconvolve, butter, sosfilt, resample_poly
SR = 48000; SF = '/usr/share/sounds/sf2/FluidR3_GM.sf2'
N = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}
def p(s): i = 2 if len(s) > 2 and s[1] in '#b' else 1; return N[s[:i]] + 12*(int(s[i:])+1)
def ps(s): return [p(x) for x in s.split()]
def vl(n):
    b = [n & 127]; n >>= 7
    while n: b.append(n & 127 | 128); n >>= 7
    return bytes(b[::-1])
class Part:
    def __init__(s, prog, gain=1., pan=0., wet=.35, hum=.012, drum=False, bright=None): s.prog, s.gain, s.pan, s.wet, s.hum, s.drum, s.bright = prog, gain, pan, wet, hum, drum, bright; s.n, s.x = [], []
    def note(s, t, d, k, v=80): s.n.append((t, d, k, v)); return s
    def chord(s, t, d, ks, v=70, roll=0.): [s.note(t + i*roll, d - i*roll, k, v) for i, k in enumerate(ks)]; return s
    def ex(s, t, v): s.x.append((t, v)); return s
    def swell(s, t0, t1, a, b, n=14): [s.ex(t0 + (t1-t0)*i/n, a + (b-a)*(i/n)) for i in range(n+1)]; return s
def midi(P, f, seed=1):
    r = np.random.default_rng(seed); E = [(0, 0, bytes([0xB0 | (9 if P.drum else 0), 7, 110])), (0, 0, bytes([0xB0 | (9 if P.drum else 0), 91, 0])), (0, 0, bytes([0xB0 | (9 if P.drum else 0), 93, 0]))]; c = 9 if P.drum else 0
    if not P.drum: E.append((0, 0, bytes([0xC0, P.prog])))
    for t, d, k, v in P.n: h = r.normal()*P.hum; a = max(0, t+h); k = int(k); E.append((a, 2, bytes([0x90 | c, k, int(np.clip(v + r.normal()*3, 1, 127))]))); E.append((max(a+.04, t+d+h), 1, bytes([0x80 | c, k, 0])))
    for t, v in P.x: E.append((max(0, t), 0, bytes([0xB0 | c, 11, int(np.clip(v, 0, 127))])))
    E.sort(key=lambda e: (e[0], e[1])); o = b'\x00\xff\x51\x03' + (500000).to_bytes(3, 'big'); q = 0
    for t, _, m in E: k = round(t*960); o += vl(k-q) + m; q = k
    o += b'\x00\xff\x2f\x00'; open(f, 'wb').write(b'MThd' + struct.pack('>IHHH', 6, 0, 1, 480) + b'MTrk' + struct.pack('>I', len(o)) + o)
def ir(T=3.0, seed=3, pre=.022):
    r = np.random.default_rng(seed); n = int(SR*T*1.25); t = np.arange(n)/SR; o = np.zeros((n, 2)); F = [90, 250, 700, 1800, 4200, 9000]; D = [1.05, 1.1, 1.0, .82, .52, .28]
    for i, (f, d) in enumerate(zip(F, D)):
        w = r.normal(size=(n, 2)); lo, hi = (30 if i == 0 else (F[i-1]*f)**.5), (f*F[i+1])**.5 if i < 5 else 14000; o += sosfilt(butter(2, [lo, hi], 'band', fs=SR, output='sos'), w, axis=0) * np.exp(-6.91*t/(T*d))[:, None]
    o *= (1-np.exp(-t/.012))[:, None]; o = np.concatenate([np.zeros((int(SR*pre), 2)), o]); return o/np.sqrt((o**2).sum(0)).mean()
def render(parts, dur, tmp, wetT=3.0):
    os.makedirs(tmp, exist_ok=True); n = int(dur*SR); dry = np.zeros((n, 2)); wet = np.zeros((n, 2)); jobs = []
    for k, P in parts.items():
        if not P.n: continue
        midi(P, f'{tmp}/{k}.mid', seed=abs(hash(k)) % 1000 if False else sum(map(ord, k))); jobs.append((k, P, subprocess.Popen(['fluidsynth', '-ni', '-q', '-g', '0.7', '-R', '0', '-C', '0', '-r', str(SR), '-O', 's16', '-T', 'wav', '-F', f'{tmp}/{k}.wav', SF, f'{tmp}/{k}.mid'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
        if len(jobs) % 4 == 0: [j[2].wait() for j in jobs]
    import soundfile as sf
    for k, P, j in jobs:
        j.wait(); a, _ = sf.read(f'{tmp}/{k}.wav'); a = a[:n]; a = np.concatenate([a, np.zeros((n-len(a), 2))]); m = a.mean(1, keepdims=True); a = m + (a-m)*.6; L, R = np.cos((P.pan+1)*np.pi/4)*1.414, np.sin((P.pan+1)*np.pi/4)*1.414; a = a*[L, R]*P.gain
        if P.bright: a = sosfilt(butter(1, P.bright, 'low', fs=SR, output='sos'), a, axis=0)
        dry += a*(1-P.wet*.5); wet += a*P.wet
    I = ir(wetT); w = np.stack([fftconvolve(wet[:, c], I[:, c])[:n] for c in (0, 1)], 1); return dry + w*2.2
def kit(P, CH): # 譜面を書くための小道具（長さの割り付け・旋律・和音・くり返し・打楽器）
    def bars(a, b, nom): n = max(1, round((b-a)/nom)); return [a + (b-a)*i/n for i in range(n+1)]
    def mel(q, t, bt, s, v=74): # 旋律: "長さ:音" を並べる。R は休み
        for w in s.split():
            d, k = w.split(':'); d = float(d)*bt
            if k != 'R': P[q].note(t, d*.97, p(k), v)
            t += d
        return t
    def pad(t0, t1, seq, nom, v=54, q='str', bass=True, over=.35, up=108, lo=84):
        X = bars(t0, t1, nom); c = seq.split()
        for i in range(len(X)-1): k = ps(CH[c[i % len(c)]]); P[q].chord(X[i], X[i+1]-X[i]+over, k, v); bass and P['cb'].note(X[i], X[i+1]-X[i]+over, k[0]-12 if k[0] > 38 else k[0], v-4); m = (X[i]+X[i+1])/2; P[q].swell(X[i], m, lo, up, 6); P[q].swell(m, X[i+1], up, lo, 6)
        return X
    def ost(t0, t1, bt, pat, v0, v1, qs=('low',), acc=(0, 3, 6)):
        n = max(1, int(round((t1-t0)/bt))); bt = (t1-t0)/n; c = pat.split()
        for i in range(n):
            v = v0 + (v1-v0)*i/n + (9 if i % 8 in acc else -4)
            if c[i % len(c)] != 'R': [P[q].note(t0+i*bt, bt*.72, p(c[i % len(c)]), v) for q in qs]
        return bt
    def hits(q, t0, t1, bt, pat, k, v0, v1):
        n = max(1, int(round((t1-t0)/bt))); bt = (t1-t0)/n
        for i in range(n):
            x = pat[i % len(pat)]
            if x != '.': P[q].note(t0+i*bt, .8, k, (v0 + (v1-v0)*i/n)*(1. if x == 'X' else .72))
    def roll(t0, t1, k, v0, v1, q='timp', dt=.075):
        n = max(1, int((t1-t0)/dt)); [P[q].note(t0+i*dt, dt*1.4, k, v0 + (v1-v0)*(i/n)**1.5) for i in range(n)]
    def arp(q, X, seq, idx, v=52, div=8, ln=1.5, oct=0): # 分散和音
        c = seq.split()
        for i in range(len(X)-1): k = ps(CH[c[i % len(c)]]); k = k + [z+12 for z in k]; d = (X[i+1]-X[i])/div; [P[q].note(X[i]+d*j, ln, k[idx[j % len(idx)]]+12*oct, v - (j % 2)*7) for j in range(div)]
    return bars, mel, pad, ost, hits, roll, arp
