"""真珠湾の効果音。使い方: sfx.py <events.json> <out.wav>"""
import json, sys, os, numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../tools'); from sfxlib import *
E = json.load(open(sys.argv[1])); T = E['T']; A = {s['id']: s['a'] for s in E['shots']}; B = {s['id']: s['b'] for s in E['shots']}; TL = E['TL']; M = Mix(T); D = lambda i: B[i]-A[i]; mid = lambda i, k: TL[i]['a'] + (TL[i]['b']-TL[i]['a'])*k; first = lambda s, d: next((e['t'] for e in E['ev'] if e['shot'] == s), A[s]+d)
bed = lambda i, fn, g, **k: M.bed(fn, A[i], B[i], g, **k); rn = lambda a, b: a + (b-a)*R.random()
def guns(s, r0, r1, dt0, dt1, g, a=None, b=None): # 対空砲火: 近い砲と、空でひらく砲弾の音
    t = (a or A[s]) + .1
    while t < (b or B[s]): (M.add(shot(rn(r0, r1), 1., rn(-.8, .8)), t, g), R.random() < .5 and M.add(boom(rn(900, 2200), 30, 1., rn(-.8, .8)), t + rn(.2, .6), g*.6)); t += rn(dt0, dt1)
# 序章・第1章: 宇宙から見た太平洋、静かな港、冬の海
M.bed(wind, .3, B['globe'], .09, fi=2.5, fo=1.5); bed('peace', water, .16); bed('peace', wind, .06)
bed('bay', wind, .26); bed('bay', water, .10); bed('bay', ship, .16, f0=20); bed('route', wind, .16); bed('storm', wind, .34); bed('storm', waves, .42); bed('storm', ship, .16); M.add(groan(2.6), A['storm']+.4, .10)
bed('moon', waves, .13); bed('moon', wind, .10); bed('moon', ship, .10); M.add(morse('ニイタカヤマノホ゛レ 1208', .058), TL['a3']['a']-.1, .15)
# 第2章: 夜明けの発艦
bed('fleet', waves, .20); bed('fleet', wind, .16); bed('fleet', ship, .20, f0=24); M.bed(prop, A['deck']-1.2, B['deck'], .30, f0=88, beat=2.6, cut=1200, fi=1.6); bed('deck', wind, .16); bed('deck', waves, .10); [M.add(prop(int(SR*3.2), 104, 2.2, 1., 1300, -.05)*np.sin(np.pi*np.arange(int(SR*3.2))/(SR*3.2))[:, None]**2, A['deck']+.8+i*1.7, .34) for i in range(3)]
bed('climb', prop, .30, f0=94, beat=2.0, cut=1100); bed('climb', wind, .14)
# 第3章: 見のがされた知らせ
bed('ward', water, .22); bed('ward', ship, .22, f0=27); tw = first('ward', 4.5); M.add(shot(60, 1., -.2), tw-.95, .85); M.add(shot(60, 1., .2), tw-.18, .95)
bed('radar', hum, .20); bed('radar', wind, .10); bed('radar', lambda n: engine(n, 24.), .05); bed('above', prop, .24, f0=90, beat=1.8, cut=900); bed('above', wind, .14)
# 第4章: 攻撃
bed('coast', prop, .28, f0=93, beat=2.0, cut=1100); bed('coast', wind, .14); M.add(morse('トラ トラ トラ', .060, 820), mid('d1', .70), .17)
bed('wheeler', prop, .12, f0=98, beat=2.2); bed('wheeler', fire, .14, fi=2.5); [M.add(dive(int(SR*2.6), 1.), A['wheeler']-.6+i*1.7, .17) for i in range(6)]
bed('row', prop, .20, f0=96, beat=2.0, cut=1000); bed('row', water, .10); bed('row', fire, .05); bed('torp', prop, .36, f0=102, beat=2.4, cut=1300); bed('torp', water, .16); M.add(splash(60, 1., 0), A['torp']+1.6, .55)
bed('okla', water, .16); bed('okla', fire, .10); [M.add(groan(rn(2.4, 3.4)), A['okla']+1.4+i*1.9, .17) for i in range(3)]; M.bed(waves, A['okla']+1.6, B['okla'], .24, fi=1.5); guns('okla', 500, 1500, .5, 1.1, .30)
bed('level', prop, .22, f0=84, beat=1.4, cut=760); bed('level', wind, .20); ta = first('ariz', 1.); [M.add(boom(260, 420, 1., q), ta + d, g) for q, d, g in ((0, .75, 1.35), (-.4, 1.05, .9), (.5, 1.5, .7), (0, 2.3, .5))]; M.bed(fire, ta+.6, B['ariz'], .34, fi=1.2, fo=1.5); [M.add(splash(400, 1., rn(-.9, .9)), ta+3.0+i*.33, .22) for i in range(9)]
# 第5章: 第二波
for s, r0, r1, a, b, g in (('second', 250, 1300, .10, .34, .42), ('neva', 200, 1200, .14, .42, .38), ('aground', 400, 1600, .25, .7, .32), ('dock', 300, 1500, .16, .5, .34), ('shaw', 500, 1800, .3, .9, .24)): guns(s, r0, r1, a, b, g)
for s, g in (('second', .22), ('neva', .14), ('aground', .10), ('dock', .16), ('shaw', .10)): bed(s, prop, g, f0=97, beat=2.1, cut=1050); bed(s, fire, .10)
[M.add(dive(int(SR*2.6), 1.), A[s]-.4+i*2.3, .15) for s in ('second', 'neva', 'dock') for i in range(int(D(s)/2.3))]; bed('neva', water, .14); bed('neva', ship, .20, f0=21); bed('aground', water, .14); M.add(groan(2.6), A['aground']+.9, .16)
ts = first('shaw', 1.1); [M.add(boom(300, 380, 1., q), ts + d, g) for q, d, g in ((0, .7, 1.3), (.4, 1.0, .85), (-.5, 1.5, .6))]; M.bed(fire, ts+.6, B['shaw'], .28, fi=1.2, fo=1.2)
# 第6章・終章
bed('after', wind, .20); bed('after', fire, .14); bed('cv', waves, .24); bed('cv', wind, .16); bed('cv', ship, .18, f0=24); bed('tanks', wind, .14); bed('tanks', water, .08); bed('salv', water, .16); bed('salv', lambda n: engine(n, 13.), .09); t = A['salv']+.5
while t < B['salv']-.6: M.add(clank(rn(620, 1500), 1., 1.2), t, rn(.05, .12)); t += rn(.45, 1.0)
bed('three', lambda n: lp(water(n), 420), .34); t = A['note']+.25
while t < B['note']-.2: M.add(tick(), t, .11); t += .5
bed('note', wind, .05); bed('same', wind, .14); bed('world', wind, .13); bed('num', water, .10); bed('num', wind, .08); M.bed(water, A['memo'], T-.4, .20, fi=1., fo=3.5); M.bed(wind, A['memo'], T-.4, .09, fi=1., fo=3.5)
for e in E['ev']: # 映像に映る爆発と水柱は、その時刻・距離・左右に合わせる
    if e['shot'] in ('ariz', 'shaw'): continue
    dl = min(e['r']/340., .55); g = {'wheeler': .85, 'torp': .8, 'okla': .8, 'second': .7, 'neva': .75, 'dock': .85, 'ward': .30}.get(e['shot'], .6)*(.55 if e['fr'] < 0 else 1.); wet = e['kind'] in ('splash', 'column')
    if wet and e['h'] > 60: M.add(boom(e['r'], e['h']*.7, 1., e['pan']), e['t']+dl, g*.75); M.add(splash(e['r'], 1., e['pan']), e['t']+dl+.35, g*.9)
    else: M.add(splash(e['r'], 1., e['pan']) if wet else boom(e['r'], e['h'], 1., e['pan']), e['t']+dl, g*(.6 if wet else 1.))
for s, a in (('wheeler', .4), ('row', .5), ('torp', .6), ('ariz', 5.), ('after', .4)): # 遠くの爆発
    t = A[s] + a
    while t < B[s]-.2: M.add(boom(rn(1800, 3600), 60, 1., rn(-.8, .8)), t, .42 if s not in ('ariz', 'after') else .22); t += rn(.6, 1.6) if s != 'after' else rn(1.4, 2.6)
a = verb(M.a, 1.8, .22)[:int(T*SR)]; a = hp(a, 28); a = np.tanh(a*1.15)*.9; sf.write(sys.argv[2], a.astype(np.float32), SR); print({s['id']: round(float(20*np.log10(np.sqrt((a[int(s['a']*SR):int(s['b']*SR)]**2).mean())+1e-9)), 1) for s in E['shots']}, 'peak', round(float(np.abs(a).max()), 2))
