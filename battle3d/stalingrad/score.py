"""スターリングラードの曲（このために作ったもの）。場面の時刻に合わせて音符を並べる。使い方: score.py <events.json> <out.wav>"""
import json, sys, os, numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../tools'); from music import *
E = json.load(open(sys.argv[1])); T = E['T']; A = {s['id']: s['a'] for s in E['shots']}; B = {s['id']: s['b'] for s in E['shots']}; TL = E['TL']; mid = lambda i, k: TL[i]['a'] + (TL[i]['b'] - TL[i]['a'])*k
P = {'str': Part(49, .95, 0, .5), 'vln': Part(48, .55, -.35, .45), 'trem': Part(44, .55, .1, .45), 'pizz': Part(45, .9, .2, .35), 'vc': Part(42, 1.0, .18, .45), 'cb': Part(43, 1.0, .1, .25), 'low': Part(48, .8, .15, .3, bright=2200), 'hn': Part(60, .75, -.25, .55), 'trb': Part(57, .62, .25, .45), 'tuba': Part(58, .7, .1, .4), 'choir': Part(52, .55, 0, .7), 'pno': Part(0, .95, -.1, .5), 'harp': Part(46, .8, -.4, .45), 'ob': Part(68, .55, -.15, .5), 'timp': Part(47, .95, .05, .4), 'taiko': Part(116, .85, 0, .35), 'bell': Part(14, .5, .3, .7), 'perc': Part(0, .5, 0, .5, drum=True)}
def bars(a, b, nom): n = max(1, round((b-a)/nom)); return [a + (b-a)*i/n for i in range(n+1)]
def mel(q, t, bt, s, v=74): # 旋律: "長さ:音" を並べる。R は休み
    for w in s.split():
        d, k = w.split(':'); d = float(d)*bt
        if k != 'R': P[q].note(t, d*.97, p(k), v)
        t += d
    return t
CH = {'Dm': 'D3 A3 D4 F4', 'Dm9': 'D3 A3 E4 F4', 'Bb': 'Bb2 F3 D4 F4', 'Bb7': 'Bb2 F3 A3 D4', 'Gm': 'G2 D3 Bb3 D4', 'Gm9': 'G2 D3 A3 Bb3', 'A4': 'A2 E3 A3 D4', 'A': 'A2 E3 A3 C#4', 'F': 'F3 A3 C4 F4', 'Fa': 'A2 F3 C4 F4', 'C': 'C3 G3 C4 E4', 'Ce': 'E3 G3 C4 G4', 'Eb': 'Eb3 Bb3 D4 G4', 'Dma': 'A2 A3 D4 F4', 'D5': 'D3 A3 D4 A4', 'Edim': 'E3 Bb3 D4 G4', 'Am': 'A2 E3 A3 C4'}
def pad(t0, t1, seq, nom, v=54, q='str', bass=True, over=.35):
    X = bars(t0, t1, nom); c = seq.split()
    for i in range(len(X)-1): k = ps(CH[c[i % len(c)]]); P[q].chord(X[i], X[i+1]-X[i]+over, k, v); bass and P['cb'].note(X[i], X[i+1]-X[i]+over, k[0]-12, v-4); P[q].swell(X[i], X[i]+(X[i+1]-X[i])*.5, 84, 108, 6); P[q].swell(X[i]+(X[i+1]-X[i])*.5, X[i+1], 108, 84, 6)
    return X
def ost(t0, t1, bt, pat, v0, v1, qs=('low',), acc=(0, 3, 6)):
    n = int(round((t1-t0)/bt)); bt = (t1-t0)/n; c = pat.split()
    for i in range(n):
        v = v0 + (v1-v0)*i/n + (9 if i % 8 in acc else -4)
        for q in qs: P[q].note(t0+i*bt, bt*.72, p(c[i % len(c)]), v)
    return bt
def hits(q, t0, t1, bt, pat, k, v0, v1):
    n = int(round((t1-t0)/bt)); bt = (t1-t0)/n
    for i in range(n):
        x = pat[i % len(pat)]
        if x != '.': P[q].note(t0+i*bt, .8, k, (v0 + (v1-v0)*i/n)*(1. if x == 'X' else .72))
def roll(t0, t1, k, v0, v1, q='timp', dt=.075):
    n = int((t1-t0)/dt)
    for i in range(n): P[q].note(t0+i*dt, dt*1.4, k, v0 + (v1-v0)*(i/n)**1.5)
for q in P: P[q].ex(0, 100)
# ---- 題名・序章 ----
P['cb'].chord(.2, A['city0']-.2, [38], 62); P['bell'].note(1.3, 5, p('D4'), 62); [P['pno'].note(1.3 + i*.62, 4, p(k), 56-i*3) for i, k in enumerate(['D3', 'A3', 'D4', 'E4'])]; roll(5.2, 7.9, 38, 18, 40)
X = pad(1.1, A['city0'], 'Dm9 Bb7 Gm9 A4 Dm Bb Gm A', 4.7, 50); bt = (X[1]-X[0])/4; mel('vc', X[1], bt, '3:A3 1:D4 2:E4 2:F4 3:E4 1:D4 4:A3 3:Bb3 1:C4 2:D4 2:F4 4:E4', 66); P['hn'].chord(TL['p2']['a'], 4.2, ps('D3 A3'), 44); P['hn'].chord(TL['p2']['a']+4.4, 4.2, ps('F3 C4'), 48)
# ---- 朝の町 ----
X = bars(A['city0'], B['city0'], 2.1); c = ['F', 'Ce', 'Dm', 'Bb', 'C']
for i in range(len(X)-1):
    k = ps(CH[c[i % 5]]); d = X[i+1]-X[i]; P['str'].chord(X[i], d+.4, k, 46); P['cb'].note(X[i], d+.3, k[0]-12, 46); [P['harp'].note(X[i]+d*j/8, 1.4, (k+[k[1]+12, k[2]+12, k[3]+12, k[2]+12])[j], 58 - (j % 2)*8) for j in range(8)]
mel('ob', X[0]+.1, (X[1]-X[0])/4, '3:C5 1:A4 2:G4 2:C5 3:A4 1:F4 4:D5 4:C5', 62)
# ---- 第1章 ----
t0, t1 = A['don'], A['raidA']; bt = ost(t0, t1, .29, 'D2 D2 A2 D2 D2 F2 D2 G2 D2 D2 A2 D2 Bb2 A2 F2 E2', 52, 82, ('low', 'cb')); X = pad(t0, t1, 'Dm Bb Gm A4', bt*16, 50, bass=False); hits('timp', t0, t1, bt, 'X.....x.', 38, 44, 84); hits('taiko', A['steppe'], t1, bt, 'X..x..x.', 48, 40, 74); mel('hn', X[1], bt*2, '3:D3 1:F3 4:G3 3:F3 1:G3 4:A3', 60); P['trem'].chord(A['reach'], t1-A['reach']+.2, ps('A3 D4 A4'), 52); P['trem'].swell(A['reach'], t1, 60, 118)
# ---- 第2章: 爆撃 ----
t0, t1, t2, t3 = A['raidA'], A['raidB'], A['oil'], A['burnt']
P['trem'].chord(t0, t1-t0+.1, ps('D4 Eb4 A4'), 60); P['trem'].swell(t0, t1, 55, 120); P['cb'].note(t0, t1-t0, 26, 74); P['low'].chord(t0, t1-t0, ps('D2 A2'), 58); t = t0+.3; g = .92
while t < t1-.1: P['taiko'].note(t, 1, 45, 58 + 40*(t-t0)/(t1-t0)); P['timp'].note(t, .6, 38, 50 + 34*(t-t0)/(t1-t0)); t += g; g = max(.26, g*.88)
for i, t in enumerate(bars(t1, t2, 1.38)[:-1]): k = ps(['D2 A2 D3', 'Eb2 Bb2 Eb3', 'D2 Ab2 D3', 'C2 G2 Eb3'][i % 4]); P['trb'].chord(t, 1.2, [x+12 for x in k], 84); P['tuba'].chord(t, 1.25, k[:2], 88); P['taiko'].note(t, 1.4, 41, 104); P['timp'].note(t, 1.2, 38, 96); P['trem'].chord(t, 1.36, [x+24 for x in k], 78)
hits('taiko', t1, t2, .23, 'X.xx.xX.', 50, 70, 88); P['perc'].note(t1, 3, 49, 70); P['choir'].chord(t1+1.4, t2-t1-1.4, ps('D4 F4 A4'), 62)
P['trb'].chord(t2, t3-t2+.4, ps('D3 A3 D4 F4'), 78); P['tuba'].chord(t2, t3-t2+.6, ps('D2 A2'), 84); P['choir'].chord(t2, t3-t2+1.2, ps('D4 F4 A4 D5'), 70); P['perc'].note(t2, 4, 57, 62); P['timp'].note(t2, 2, 38, 100); roll(t2+.3, t3-.4, 38, 74, 26); [P[q].swell(t2+1.0, t3+.6, 112, 40) for q in ('trb', 'tuba', 'choir')]
# 焼けた町: 一本の旋律
t0, t1 = A['burnt'], A['station']; [P[q].ex(t0+1.2, 100) for q in ('trb', 'tuba', 'choir')]; X = pad(t0+1.2, t1, 'Gm Dma Eb A', (t1-t0-1.2)/4, 42); bt = (X[1]-X[0])/4; mel('vc', X[0]+.2, bt, '3:D4 1:C4 2:Bb3 2:A3 3:F3 1:G3 3:Bb3 1:G3 4:A3', 64); [P['pno'].note(X[i], 3, ps(CH[c])[0]+12, 44) for i, c in enumerate('Gm Dma Eb A'.split())]
# ---- 第3章: 市街戦 ----
t0, t1, t2 = A['station'], A['kurgan'], A['cross']; bt = ost(t0, t2, .30, 'D2 D2 D2 Eb2 D2 D2 F2 E2 D2 D2 D2 Ab2 G2 F2 Eb2 E2', 50, 80, ('low', 'cb')); hits('timp', t0, t2, bt, 'X..X..x.', 38, 46, 82); hits('taiko', t1, t2, bt, 'X..x.xX.', 48, 52, 80); P['trem'].chord(t0, t1-t0, ps('A3 D4'), 46); P['trem'].chord(t1, t2-t1, ps('A3 Eb4 A4'), 56); mel('hn', t0+bt*8, bt*2, '3:D3 1:Eb3 4:D3 R:R'.replace(' R:R', ''), 58); mel('trb', t1+bt*8, bt*2, '3:D3 1:F3 2:Eb3 2:D3', 60)
t0, t1 = A['cross'], A['elev']; X = pad(t0, t1, 'Bb Fa Gm A4', (t1-t0)/4, 48); bt = (X[1]-X[0])/4; mel('hn', X[0]+.2, bt, '3:F3 1:G3 3:A3 1:C4 3:Bb3 1:A3 4:E3', 56); [P['harp'].note(X[i]+j*bt/2, 1.6, ps(CH[c])[j % 4], 46) for i, c in enumerate('Bb Fa Gm A4'.split()) for j in range(8)]
t0, t1, t2 = A['elev'], A['factory'], A['strip']; bt = ost(t0, t1, .27, 'D2 D2 Eb2 D2 D2 F2 D2 E2', 56, 80, ('low', 'pizz')); hits('taiko', t0, t1, bt, 'X..x..x.', 48, 48, 78); hits('timp', t0, t1, bt, 'X.......', 38, 60, 84); P['trem'].chord(t0, t1-t0, ps('D4 Ab4'), 48)
bt = ost(t1, t2, .25, 'D2 D2 D3 D2 Eb2 Eb2 Eb3 E2', 84, 96, ('low', 'cb')); hits('taiko', t1, t2, bt, 'XxxXxxXx', 45, 82, 100); [(P['trb'].chord(t, .9, ps(k), 82), P['tuba'].note(t, 1, ps(k)[0]-12, 86), P['timp'].note(t, 1, 38, 92)) for t, k in zip(bars(t1, t2, 1.27)[:-1], ['D3 Ab3 D4', 'Eb3 A3 Eb4', 'D3 Ab3 F4', 'C3 G3 Eb4'])]; P['perc'].note(t1, 3, 49, 62); P['trem'].chord(t1, t2-t1, ps('D4 Eb4 Ab4 D5'), 72)
t0, t1 = A['strip'], A['flank']; P['cb'].chord(t0, t1-t0, [26, 38], 58); P['perc'].note(t0, 4, 57, 40); P['str'].chord(t0+.8, t1-t0-.8, ps('D3 A3 Bb3'), 44); [P['pno'].note(t, 3.5, p(k), 50) for t, k in zip(bars(t0+.8, t1, .98), 'A4 Bb4 A4 F4 A4 E4 D4 D4'.split())]
# ---- 第4章: 天王星作戦 ----
t0, t1, t2, tc = A['flank'], A['uranus'], A['pincer'], mid('d3', .36); bt = ost(t0, t1, .34, 'D3 A2 D3 F3 E3 A2 D3 C3', 42, 72, ('pizz',)); P['trem'].chord(t0, (t1-t0)/2, ps('D4 F4'), 40); P['trem'].chord((t0+t1)/2, (t1-t0)/2, ps('Eb4 G4 Bb4'), 46); P['cb'].note(t0, t1-t0, 38, 54); hits('timp', (t0+t1)/2, t1, bt, 'X.......', 38, 40, 74); P['trem'].swell(t1-3, t1, 70, 120); P['perc'].note(t1-2.4, 2.6, 49, 24)
bt = ost(t1, tc, .245, 'D2 D2 D2 D2 F2 F2 G2 E2 D2 D2 D2 D2 Bb2 A2 G2 F2', 76, 96, ('low', 'cb')); hits('taiko', t1, tc, bt, 'X.xXx.x.', 45, 74, 94); hits('timp', t1, tc, bt, 'X...x...', 38, 78, 94); hits('perc', t1, tc, bt, 'x.xxX.x.', 38, 26, 42); mel('trb', t1+bt*8, bt*4, '3:D3 1:F3 2:A3 2:G3 3:F3 1:E3 4:D3 3:F3 1:A3 2:C4 2:Bb3 4:A3', 72); mel('hn', t1+bt*8, bt*4, '3:D4 1:F4 2:A4 2:G4 3:F4 1:E4 4:D4 3:F4 1:A4 2:C5 2:Bb4 4:A4', 60); mel('tuba', t1, bt*8, '2:D2 2:D2 2:Bb1 2:C2 2:D2', 72); P['perc'].note(t1, 3, 49, 66); P['trem'].chord(t2, tc-t2, ps('A3 D4 F4 A4'), 54)
P['trb'].chord(tc, 3.6, ps('D3 A3 D4'), 84); P['tuba'].chord(tc, 4, ps('D2 A2'), 88); P['timp'].note(tc, 2, 38, 104); P['taiko'].note(tc, 2, 41, 108); P['perc'].note(tc, 4, 49, 72); P['choir'].chord(tc, A['ju52']-tc, ps('D3 A3 D4 A4'), 58); P['str'].chord(tc, A['ju52']-tc+1.5, ps('D3 A3 D4'), 56); P['cb'].note(tc, A['ju52']-tc+1.5, 26, 70); [P[q].swell(tc+.6, tc+4, 112, 50) for q in ('trb', 'tuba')]; P['choir'].swell(tc+1, A['ju52'], 105, 50)
# ---- 第5章: 空からの補給 ----
t0, t1 = A['ju52'], A['storm']; [P[q].ex(t0, 100) for q in ('trb', 'tuba', 'choir')]; X = pad(t0+.4, t1, 'Gm9 Dm9 Eb A4', (t1-t0-.4)/4, 40); [P['pno'].note(t0+.5+i*(t1-t0-.8)/12, 3, p(k), 50 - (i % 3)*5) for i, k in enumerate('D5 A4 Bb4 F5 E5 A4 G4 Bb4 D5 E5 C#5 A4'.split())]; P['vln'].chord(t0+.4, t1-t0, ps('D5 A5'), 26)
t0, t1 = A['storm'], A['guns']; ts = mid('e3', .72); bt = ost(t0, ts, .33, 'D2 D2 D2 F2 E2 E2 G2 F2', 50, 82, ('low',)); hits('timp', t0, ts, bt, 'X.x.X.xx', 38, 50, 84); mel('trb', t0+bt*4, bt*4, '2:D3 1:E3 1:F3 2:G3 2:A3', 58); P['trem'].chord(t0, ts-t0, ps('A3 D4'), 44); P['trem'].swell(t0, ts, 60, 118); P['timp'].note(ts, 2, 38, 100); P['taiko'].note(ts, 2, 41, 92); P['cb'].note(ts, t1-ts, 38, 66); P['str'].chord(ts+.2, t1-ts, ps('A2 E3 Bb3'), 42)
# ---- 第6章: 終わり ----
t0, t1, t2, t3 = A['guns'], A['ring'], A['univ'], A['north']; bt = ost(t0, t2, .27, 'D2 D2 Eb2 D2 F2 D2 Eb2 C2', 84, 50, ('low', 'cb')); hits('taiko', t0, t1, bt, 'XxX.xXx.', 45, 100, 84); hits('taiko', t1, t2, bt, 'X..x....', 45, 72, 40); P['perc'].note(t0, 3, 49, 66); P['trb'].chord(t0, 2.2, ps('D3 Ab3 D4'), 82); P['trb'].chord(t0+2.3, t1-t0-2.3, ps('Eb3 A3 Eb4'), 74); P['tuba'].note(t0, t1-t0, 26+12, 80); P['trem'].chord(t0, t2-t0, ps('A3 D4 Eb4'), 56); P['trem'].swell(t1, t2, 110, 50)
X = pad(t2+.2, t3, 'Gm Dma', (t3-t2)/2, 38); bt = (X[1]-X[0])/4; mel('vc', t2+.5, bt, '3:D4 1:C4 3:A3 1:Bb3', 60); X = pad(t3, A['num1'], 'Bb Fa A4', (A['num1']-t3)/3, 40); mel('vc', t3+.1, (X[1]-X[0])/4, '3:F3 1:G3 3:A3 1:F3 4:E3', 58)
# ---- 終章 ----
t0, t1 = A['num1'], T-9.5; X = pad(t0, t1, 'Dm Bb F C Gm Dma A4 A', 5.1, 50); n = len(X)-1; c = 'Dm Bb F C Gm Dma A4 A'.split(); bt = (X[1]-X[0])/4
for i in range(n): k = ps(CH[c[i % 8]]); [P['pno'].note(X[i]+j*bt/2, 1.5, (k + [k[2]+12, k[3]+12, k[2]+12, k[3]])[j], 48 - (j % 2)*7) for j in range(8)]
mel('vc', X[0], bt, '3:A3 1:D4 2:E4 2:F4 3:C4 1:D4 4:E4 3:D4 1:C4 2:Bb3 2:A3 4:D4 4:C#4', 62); n > 8 and mel('vln', X[8] if n > 8 else X[-2], bt, '3:A4 1:D5 2:E5 2:F5', 46); P['choir'].chord(X[max(0, n-4)], t1-X[max(0, n-4)], ps('D4 A4'), 40)
P['str'].chord(t1, 4.6, ps('Bb2 F3 D4 F4'), 46); P['cb'].note(t1, 4.6, 34, 48); P['str'].chord(t1+4.6, 5.2, ps('D3 A3 D4 A4'), 46); P['cb'].note(t1+4.6, 5.2, 26, 54); P['bell'].note(t1+4.7, 5, p('D4'), 48); [P['pno'].note(t1+4.6+i*.7, 4, p(k), 44) for i, k in enumerate(['D3', 'A3', 'E4', 'A4'])]; P['str'].swell(t1+6.4, T-.3, 100, 20)
a = render(P, T, '/home/user/work/audio/st_mid'); f = int(SR*2.6); a[-f:] *= np.linspace(1, 0, f)[:, None]**1.3; a /= np.abs(a).max()/.9; sf.write(sys.argv[2], a.astype(np.float32), SR); r = [round(20*np.log10(np.sqrt((a[int(s['a']*SR):int(s['b']*SR)]**2).mean())+1e-9), 1) for s in E['shots']]; print(dict(zip([s['id'] for s in E['shots']], r)))
