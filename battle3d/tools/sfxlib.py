"""効果音を計算で作る道具（雑音とふるえの組み合わせ）"""
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
SR = 48000; R = np.random.default_rng(5)
def bp(x, lo, hi, o=2): return sosfilt(butter(o, [max(10, lo), min(hi, SR*.48)], 'band', fs=SR, output='sos'), x, axis=0)
def lp(x, f, o=2): return sosfilt(butter(o, min(f, SR*.48), 'low', fs=SR, output='sos'), x, axis=0)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x, axis=0)
def nz(n, c=2): return R.normal(size=(n, c))
def slow(n, f, lo=0., hi=1., c=None): # ゆっくり変わる値
    m = max(4, int(n/SR*f)+4); q = R.random((m, c or 1)); x = np.linspace(0, m-1.001, n); i = x.astype(int); u = (x-i)[:, None]; u = u*u*(3-2*u); y = q[i]*(1-u) + q[np.minimum(i+1, m-1)]*u; y = lo + (hi-lo)*y; return y if c else y[:, :1]
def brown(n): x = nz(n); return lp(x, 60, 1)*6 + lp(x, 220, 1)*1.6
def wind(n, k=1.): a = bp(nz(n), 120, 520)*slow(n, .35, .25, 1., 2); b = bp(nz(n), 480, 1500)*slow(n, .5, .05, .6, 2); return (a*1.2 + b*.7 + lp(nz(n), 110)*1.1*slow(n, .25, .3, 1))*k
def fire(n, k=1.): # 炎のうなりと、はぜる音
    b = lp(nz(n), 240)*slow(n, 3., .45, 1., 2)*1.5; c = np.zeros((n, 2)); m = int(n/SR*22)
    for _ in range(m): i = R.integers(0, max(1, n-2400)); L = R.integers(120, 900); e = np.exp(-np.arange(L)/(L*.18)); a = R.random()**3*2.2; q = R.random(); c[i:i+L] += (R.normal(size=L)*e*a)[:, None]*[1-q*.6, .4+q*.6]
    return (b + bp(c, 900, 7000)*1.3)*k
def water(n, k=1.): return (bp(nz(n), 260, 900)*slow(n, 1.6, .15, 1., 2)*1.1 + bp(nz(n), 900, 3000)*slow(n, 2.6, 0, .5, 2)*.5 + lp(nz(n), 160)*.7)*k
def prop(n, f0=96., beat=1.7, k=1., cut=900, dop=0.): # 多発機のうなり（回転数の少しちがう音が重なる）
    t = np.arange(n)/SR; o = np.zeros((n, 2)); g = 1 + dop*np.tanh((t - n/SR*.5)*1.2)
    for j in range(4):
        f = (f0 + beat*(j-1.5)*.7)*(1 + .002*np.sin(2*np.pi*.23*t + j))*g; ph = 2*np.pi*np.cumsum(f)/SR + j; w = sum(np.sin(ph*h + h*j)/h**.8 for h in (1, 2, 3, 4, 5, 6, 8)); q = .5 + .32*np.sin(j*2.1); o += w[:, None]*[q, 1-q]
    o = lp(o, cut) + bp(nz(n), 300, 1600)*.35; return o*.30*k
def dive(n, k=1.): # 急降下する機体の風切り音（音程が上がって、引き起こしで下がる）
    t = np.arange(n)/SR; T = n/SR; f = np.interp(t, [0, T*.6, T*.72, T], [260, 620, 520, 210]); ph = 2*np.pi*np.cumsum(f)/SR; w = np.sin(ph)+.5*np.sin(2*ph+.4)+.25*np.sin(3*ph); e = np.interp(t, [0, T*.55, T*.7, T], [.1, 1, .7, 0]); return (lp(w, 1400)[:, None]*[.6, .5] + bp(nz(n), 500, 2600)*.35)*e[:, None]*.35*k
def engine(n, f0=38., k=1.): # 戦車・トラックのエンジンと履帯
    t = np.arange(n)/SR; f = f0*(1 + .05*(slow(n, .8)[:, 0]-.5)); ph = 2*np.pi*np.cumsum(f)/SR; s = np.maximum(0, np.sin(ph))**5; s2 = np.maximum(0, np.sin(ph*1.27+1))**5; a = np.stack([s+.6*s2, .6*s+s2], 1); a = bp(a + nz(n)*.10*(a+.1), 40, 700)*1.6; ck = np.maximum(0, np.sin(2*np.pi*7.3*t))**12; b = bp(nz(n)*ck[:, None], 700, 3800)*.28; return (a*1.4 + b + lp(nz(n), 90)*.8)*k
def boom(r=400., h=60., k=1., pan=0.): # 爆発。遠いほど低くこもり、長くとどろく
    far = min(1., r/2500.); T = 1.6 + 2.4*far; n = int(SR*T); t = np.arange(n)/SR; x = nz(n); cr = hp(x, 900)*np.exp(-t/.035)[:, None]*(1-far)**2*1.5; md = bp(x, 110, 1400*(1-.75*far))*np.exp(-t/(.16+.35*far))[:, None]*1.2; f = np.maximum(26, 95*np.exp(-t*7)+34); lo = (np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t/(.30+.25*far)))[:, None]*[1, 1]*1.5; ta = lp(nz(n), 170-90*far)*np.exp(-t/(.6+.8*far))[:, None]*2.0*slow(n, 9, .3, 1., 2); a = cr + md + lo + ta; a[:int(SR*(.002+.03*far))] *= np.linspace(0, 1, int(SR*(.002+.03*far)))[:, None]; a[-2400:] *= np.linspace(1, 0, 2400)[:, None]; g = min(1.35, (h/60.)**.5)*(300./(300.+r))**.75*k; q = pan*.7; return a*g*[np.cos((q+1)*np.pi/4)*1.3, np.sin((q+1)*np.pi/4)*1.3]
def splash(r=150., k=1., pan=0.): n = int(SR*1.9); t = np.arange(n)/SR; e = np.exp(-t/.5)*(1-np.exp(-t/.05)); return (bp(nz(n), 500, 5200)*e[:, None]*.7 + lp(nz(n), 150)*np.exp(-t/.12)[:, None]*2.2)*(200./(200.+r))**.7*k*[np.cos((pan*.7+1)*np.pi/4)*1.3, np.sin((pan*.7+1)*np.pi/4)*1.3]
def whoosh(T=1.4, k=1., f0=420, f1=1500): n = int(SR*T); t = np.arange(n)/SR; f = np.linspace(0, 1, n); e = np.sin(np.pi*f)**1.5; x = nz(n); a = bp(x, f0*.6, f0*1.7)*(1-f)[:, None] + bp(x, f1*.6, f1*1.8)*f[:, None]; return a*e[:, None]*k
def verb(a, T=1.6, k=.25): n = int(SR*T); t = np.arange(n)/SR; I = lp(nz(n), 3200)*np.exp(-6.9*t/T)[:, None]; I /= np.sqrt((I**2).sum(0)); return a + k*np.stack([fftconvolve(a[:, c], I[:, c])[:len(a)] for c in (0, 1)], 1)
class Mix:
    def __init__(s, T): s.T = T; s.a = np.zeros((int(T*SR)+SR*6, 2))
    def add(s, x, t, g=1.): i = int(t*SR); (i < 0) and (x := x[-i:]) is not None; i = max(0, i); m = min(len(x), len(s.a)-i); s.a[i:i+m] += x[:m]*g; return s
    def bed(s, fn, t0, t1, g=1., fi=.5, fo=.6, **k): # 場面の間ずっと鳴る音。前後をなめらかに消す
        a, b = t0-fi*.5, t1+fo*.5; n = int((b-a)*SR); x = fn(n, **k); e = np.ones(n); i, o = int(fi*SR), int(fo*SR); e[:i] *= np.sin(np.linspace(0, np.pi/2, i)); e[-o:] *= np.cos(np.linspace(0, np.pi/2, o)); return s.add(x*e[:, None], a, g)
