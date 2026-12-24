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
def waves(n, k=1.): # 荒れた海: ゆっくり寄せてくずれる波
    s = slow(n, .28, 0, 1, 2)**2; return (bp(nz(n), 180, 700)*(.35 + s)*1.0 + bp(nz(n), 700, 4200)*s*.75 + lp(nz(n), 120)*(.5 + s)*1.3)*k
def ship(n, f0=22., k=1.): # 大きな船の機関のひびき
    t = np.arange(n)/SR; f = f0*(1 + .01*(slow(n, .5)[:, 0]-.5)); ph = 2*np.pi*np.cumsum(f)/SR; w = sum(np.sin(ph*h + h)/h for h in (1, 2, 3, 4, 6)); return (lp(w[:, None]*[1, .9] + nz(n)*.25, 150)*.9 + bp(nz(n), 200, 900)*.10*slow(n, f0/6, .5, 1.))*k
def hum(n, f=60., k=1.): t = np.arange(n)/SR; w = np.sin(2*np.pi*f*t) + .6*np.sin(2*np.pi*2*f*t+1) + .3*np.sin(2*np.pi*5*f*t+2) + .12*np.sin(2*np.pi*f*31*t); return (w[:, None]*[.30, .30] + bp(nz(n), 1500, 5000)*.05)*k
WABUN = {'イ': '.-', 'ロ': '.-.-', 'ハ': '-...', 'ニ': '-.-.', 'ホ': '-..', 'ト': '..-..', 'タ': '-.', 'カ': '.-..', 'レ': '---', 'ラ': '...', 'ノ': '..--', 'ヤ': '.--', 'マ': '-..-', '゛': '..', '1': '.----', '2': '..---', '0': '-----', '8': '---..'}
def morse(text, u=.055, f=780., k=1.): # 和文モールス符号（かなと数字）。無線機の音のように細く
    o = [np.zeros(int(SR*.05))]; tone = lambda d: (lambda t: np.sin(2*np.pi*f*t)*np.minimum(1, np.minimum(t, d-t)/.005))(np.arange(int(SR*d))/SR)
    for c in text:
        if c == ' ': o.append(np.zeros(int(SR*u*4))); continue
        for m in WABUN[c]: o += [tone(u if m == '.' else 3*u), np.zeros(int(SR*u))]
        o.append(np.zeros(int(SR*u*2)))
    a = np.concatenate(o); s = bp(nz(len(a)), 500, 2600)*.06*slow(len(a), 5, .4, 1.); return (a[:, None]*[.5, .5]*slow(len(a), 1.4, .7, 1.) + s)*k
def shot(r=300., k=1., pan=0.): # 艦砲・高射砲: 鋭く短い音
    far = min(1., r/2500.); n = int(SR*(.7 + far)); t = np.arange(n)/SR; x = nz(n); a = hp(x, 1200)*np.exp(-t/.012)[:, None]*(1-far)**2*1.6 + bp(x, 160, 1500*(1-.7*far))*np.exp(-t/(.07+.16*far))[:, None]*1.3 + (np.sin(2*np.pi*np.cumsum(60+90*np.exp(-t*18))/SR)*np.exp(-t/.12))[:, None]*[1.2, 1.2]; a[-1200:] *= np.linspace(1, 0, 1200)[:, None]; q = pan*.7; return a*(300./(300.+r))**.75*k*[np.cos((q+1)*np.pi/4)*1.3, np.sin((q+1)*np.pi/4)*1.3]
def clank(f=900., k=1., T=1.2): n = int(SR*T); t = np.arange(n)/SR; w = sum(np.sin(2*np.pi*f*q*t + i)*np.exp(-t/(.30/(1+i*.6)))/(1+i*.5) for i, q in enumerate((1, 1.52, 2.31, 2.97, 4.13))); return (w[:, None]*[.32, .28] + hp(nz(n), 2500)*np.exp(-t/.010)[:, None]*.5)*k
def groan(T=3., k=1.): n = int(SR*T); t = np.arange(n)/SR; f = 74 + 22*np.sin(2*np.pi*.31*t) + 12*slow(n, 2.5)[:, 0]; ph = 2*np.pi*np.cumsum(f)/SR; w = np.sign(np.sin(ph))*.4 + np.sin(ph*2.02)*.5; e = np.sin(np.pi*np.arange(n)/n)**1.2; return bp(w[:, None]*[1, .8] + nz(n)*.2, 90, 900)*e[:, None]*k # きしむ船体
def tick(k=1.): n = int(SR*.09); t = np.arange(n)/SR; return (np.sin(2*np.pi*2300*t)*np.exp(-t/.006) + .5*np.sin(2*np.pi*950*t)*np.exp(-t/.014))[:, None]*[.5, .5]*k
