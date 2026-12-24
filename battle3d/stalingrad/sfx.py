"""スターリングラードの効果音。使い方: sfx.py <events.json> <out.wav>"""
import json, sys, os, numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../tools'); from sfxlib import *
E = json.load(open(sys.argv[1])); T = E['T']; A = {s['id']: s['a'] for s in E['shots']}; B = {s['id']: s['b'] for s in E['shots']}; TL = E['TL']; M = Mix(T); D = lambda i: B[i]-A[i]
bed = lambda i, fn, g, **k: M.bed(fn, A[i], B[i], g, **k)
M.bed(wind, .3, B['space'], .10, fi=2.5, fo=1.5); bed('city0', water, .10); bed('city0', wind, .07); bed('don', wind, .10)
bed('steppe', engine, .30, f0=41); bed('steppe', wind, .10); M.bed(prop, A['steppe'], B['steppe'], .10, f0=118, beat=2.4); bed('reach', engine, .20, f0=36); bed('reach', wind, .10)
bed('raidA', prop, .34, f0=92, beat=1.9, cut=1100); bed('raidA', wind, .12); [M.add(boom(700 + 900*R.random(), 40, 1., R.random()*1.6-.8), A['raidA']+.4+i*.62, .32) for i in range(8)]
bed('raidB', prop, .12, f0=92, beat=1.9); bed('raidB', fire, .10); [M.add(dive(int(SR*2.6), 1.), A['raidB']-.3+i*1.05, .16) for i in range(5)]
bed('oil', fire, .36); bed('oil', water, .05); M.add(boom(900, 120), A['oil']+.05, .8); bed('burnt', fire, .14, fi=.8); bed('burnt', wind, .16)
for i, g in (('station', .06), ('kurgan', .05), ('elev', .12), ('pavlov', .05), ('factory', .14)): bed(i, fire, g); bed(i, wind, .06)
bed('station', engine, .10, f0=34); bed('elev', engine, .10, f0=34); bed('pavlov', engine, .10, f0=34); bed('cross', water, .20); bed('cross', lambda n: engine(n, 15.), .10); bed('cross', fire, .05); [M.add(dive(int(SR*2.4), 1.), A['factory']-.6+i*.9, .13) for i in range(5)]
bed('strip', wind, .20); bed('flank', wind, .24); bed('uranus', wind, .16); bed('uranus', engine, .34, f0=40); bed('pincer', wind, .18)
t = A['uranus']+.4 # 一斉砲撃とロケット弾
while t < B['uranus']: M.add(boom(260 + 500*R.random(), 60, 1., R.random()*1.4-.7), t, .42); t += .16 + .34*R.random()
[M.add(whoosh(1.3, 1., 500, 1700), A['uranus']+.8+i*.3, .15) for i in range(16) if A['uranus']+.8+i*.3 < B['uranus']]
bed('ju52', prop, .36, f0=84, beat=1.5, cut=950); bed('ju52', wind, .16); bed('pitom', wind, .26); bed('pitom', prop, .12, f0=80, beat=1.3); bed('storm', wind, .22)
t = A['guns']+.05 # 砲列
while t < B['guns']: M.add(boom(90 + 350*R.random(), 60, 1., R.random()*1.4-.7), t, .52); t += .10 + .20*R.random()
bed('guns', wind, .10); bed('ring', wind, .22); t = A['ring']
while t < B['ring']: M.add(boom(1800 + 1500*R.random(), 60, 1., R.random()*1.4-.7), t, .55); t += .35 + .5*R.random()
for i, g in (('univ', .24), ('north', .24), ('num1', .20), ('num2', .16), ('ruins', .16)): bed(i, wind, g)
M.bed(wind, A['dawn'], T-.5, .15, fi=1., fo=3.5)
for e in E['ev']: # 映像に映る爆発は、その時刻・距離・左右に合わせる
    dl = min(e['r']/340., .55); g = {'station': .75, 'kurgan': .7, 'raidB': .95, 'factory': .8, 'elev': .8, 'pavlov': .8}.get(e['shot'], .5)*(.55 if e['fr'] < 0 else 1.); M.add(splash(e['r'], 1., e['pan']) if e['kind'] == 'splash' else boom(e['r'], e['h'], 1., e['pan']), e['t']+dl, g*(.55 if e['kind'] == 'splash' else 1.))
for s in ('station', 'kurgan', 'cross', 'elev', 'pavlov', 'factory', 'strip'): # 遠くの砲声
    t = A[s] + .3*R.random()
    while t < B[s]-.2: M.add(boom(2200 + 1500*R.random(), 60, 1., R.random()*1.6-.8), t, .5); t += .5 + 1.1*R.random()
a = verb(M.a, 1.8, .22)[:int(T*SR)]; a = hp(a, 28); a = np.tanh(a*1.15)*.9; sf.write(sys.argv[2], a.astype(np.float32), SR); print({s['id']: round(float(20*np.log10(np.sqrt((a[int(s['a']*SR):int(s['b']*SR)]**2).mean())+1e-9)), 1) for s in E['shots']}, 'peak', round(float(np.abs(a).max()), 2))
