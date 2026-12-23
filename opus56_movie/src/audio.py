"""音: 物理計算の衝突・転がりから効果音を、譜面(score.py)から曲をつくり、混ぜて wav に書き出す。
  python audio.py 出力.wav"""
import sys, os, numpy as np, soundfile as sf
import film as F, score as sc
from synth import *
from machine import START
E8, D = sc.E8, 60.0; TAIL = 3.0
sfx, mel, band, strs, hits, far = [Bus(D + TAIL) for _ in range(6)]
r = np.random.default_rng(3)
RUN = F.RUN; NMA = {int(k): n for k, n in RUN['namesA']}; NMB = {int(k): n for k, n in RUN['names']}
tt = np.arange(int(D * 1000)) / 1000; sA = np.array([F.simA(t) for t in tt]); sB = np.array([F.simB(t) for t in tt])
def tA(s): m = (tt >= F.T_ENTER) & (tt < F.T_REW0); return float(np.interp(s, sA[m], tt[m]))           # 計算の時刻 → 映像の時刻（1回目）
def tB(s): m = tt >= F.T_FIX - .1; return float(np.interp(s, sB[m], tt[m]))
pan = lambda x: np.clip(x / 75, -.8, .8)

# ================= 効果音: 転がる音（表面のざらつきを、玉の進んだ距離で読み出す） =================
RES = 260; tex = np.random.default_rng(8).standard_normal(1200 * RES); tex = lp(tex, SR * .30, 1); tex /= tex.std()
def rolling(tr, names, smap, t0, t1, g):
    n = int((t1 - t0) * SR); t = t0 + np.arange(n) / SR; s = np.interp(t, tt, smap); k = np.clip(s * 960, 1, len(tr) - 2); i = k.astype(int)
    sp = np.linalg.norm(tr[:, 8:11], axis=1); dist = np.cumsum(sp) / 960; d = np.interp(k, np.arange(len(tr)), dist); vf = np.abs(np.gradient(d)) * SR; cid = tr[i, 11].astype(int); on = (cid > 0) & (tr[i, 12] > 0)
    nm = np.array(['' if c <= 0 else names.get(c, '') for c in range(int(tr[:, 11].max()) + 1)]); kind = nm[np.maximum(cid, 0)]; met = np.char.startswith(kind, 'rail') & on; wd = (np.char.startswith(kind, 'table') | np.char.startswith(kind, 'trough') | np.char.startswith(kind, 'pad') | np.char.startswith(kind, 'bar')) & on
    x = np.interp((d * RES) % (len(tex) - 2), np.arange(len(tex)), tex); sm = lambda a, f: np.clip(sosfiltfilt(butter(1, f / (SR / 2), output='sos'), a.astype(float)), 0, 1)
    a = np.clip(vf / 190, 0, 1.6) ** .75; m = x * sm(met, 60) * a; res = sum(gg * bp(m, f * .985, f * 1.015, 1) * q for f, gg, q in ((742, .5, 5), (1130, .8, 5), (1986, 1., 5), (3120, .8, 5), (4760, .5, 5))); y = res * .55 + bp(m, 700, 9000, 1) * .28; w = x * sm(wd, 60) * a; y += bp(w, 120, 1400, 1) * .6
    px = np.interp(k, np.arange(len(tr)), tr[:, 1]); L = np.cos((np.clip(px / 75, -.8, .8) + 1) * np.pi / 4); R = np.sin((np.clip(px / 75, -.8, .8) + 1) * np.pi / 4); return np.stack([y * L, y * R], 1) * g
def ties(tr, smap, t0, t1, s_to, g):
    """レールの継ぎ目を通る「カタカタ」"""
    m = (tt >= t0) & (tt < t1); sp = np.linalg.norm(tr[:, 8:11], axis=1); dist = np.cumsum(sp) / 960; d = np.interp(np.clip(smap[m] * 960, 0, len(tr) - 2), np.arange(len(tr)), dist); T_ = tt[m]
    for q in np.arange(4, s_to, 5.2):
        j = np.argmax(d >= q)
        if j > 1: v = (d[j] - d[j - 1]) * 1000; x = np.interp(smap[m][j] * 960, np.arange(len(tr)), tr[:, 1]); sfx.add(T_[j], rail(.3 + v / 260, .3), g * min(1, v / 120), pan(x))
Lr = 161.
sfx.add(F.T_ENTER, rolling(F.A, NMA, sA, F.T_ENTER, F.T_REW0, .13)); ties(F.A, sA, F.T_ENTER, 6.0, Lr, .035)
sfx.add(F.T_FIX, rolling(F.B, NMB, sB, F.T_FIX, F.BANG, .10)); ties(F.B, sB, F.T_FIX, 24.6, Lr, .028)
ha, hb = F.T_BACK0, F.T_BACK1; sfx.add(ha, rolling(F.A, NMA, sA, ha, hb, .10))
# ================= 効果音: 衝突 =================
def strike(t, n, J, v, x, tag):
    p = pan(x)
    if n == 'table': sfx.add(t, wood(min(1, (J / 4e4) ** .7), .82 if v > 300 else 1.12), .62, p); (v > 300) and (sfx.add(t, thwack(1., 1.0), .42, p), sfx.add(t, taiko(.8, 74, .9), .50, p * .5), sfx.add(t + .01, bp(noise(.3), 200, 1800) * np.exp(-T(.3) * 26), .16, p))
    elif n.startswith('side'): sfx.add(t, wood(min(1, (J / 1.2e4) ** .7), 1.7), .42, p)
    elif n == 'trough_r': sfx.add(t, wood(.5, 2.1), .40, p)
    elif n == 'trough': sfx.add(t, felt(min(1, (J / 1.5e4) ** .6)), .55, p); sfx.add(t, wood(min(1, J / 1.5e4), 1.5), .20, p)
    elif n.startswith('fence'): sfx.add(t, rail(.4, .3), .10, p)
    elif n.startswith('pad'): sfx.add(t, felt(min(1, (J / 1.1e4) ** .6)), .42, p)
    elif n.startswith('paddle'): sfx.add(t, wood(.6, 2.4, .2), .22, p)
    elif n.startswith('base'): sfx.add(t, wood(.5 * min(1, J / 2e3), 1.9), .30, p)
    elif n == 'striker': sfx.add(t, wood(.7, 1.6), .28, p); sfx.add(t, rail(.7), .12, p)
for e in RUN['Aev']:
    if e[1] == 1 and e[0] < 4.9: strike(tA(e[0]), NMA[int(e[2])], e[3], e[7], e[4], 'A')
for e in RUN['Bev']:
    n = NMB[int(e[2])]; t = tB(e[0])
    if e[1] == 1: strike(t, n, e[3], e[7], e[4], 'B')
    if e[1] == 2 and n.startswith('plate') and e[3] > 2e3: x = 24 * (1 if n[5] != '1' else -1); sfx.add(t, wood(.75, 1.35, .3), .30, pan(x)); sfx.add(t, rail(.5, .5), .05, pan(x)); sfx.add(t - .30, whoosh(.34, 1., 300, 1500, .75), .22, pan(x))
    if e[1] == 4: sfx.add(t, key(1.), .30); q = T(.7); sfx.add(t + .01, np.sin(2 * np.pi * np.cumsum(150 + 260 * q + 26 * np.sin(2 * np.pi * 27 * q)) / SR) * np.exp(-q * 6.5), .10); sfx.add(F.BANG - .48, whoosh(.44, 1., 180, 1300, .9), .5)
# ================= 効果音: 筋書き =================
def ambience():
    """朝の部屋: 遠くの空気の音と、すずめ"""
    n = int((D + TAIL) * SR); a = np.stack([lp(r.standard_normal(n), 420, 1), lp(r.standard_normal(n), 420, 1)], 1) * .010; t = np.arange(n) / SR; k = np.interp(t, [0, 43.45, 43.5, 52.45, 52.6, 60], [1, 1, 0, 0, 1, 1]); return a * k[:, None]
def chirp(t0, f=4300, g=.02, p=.4):
    for i in range(r.integers(2, 4)): d = r.uniform(.05, .09); q = T(d); fr = f * (1 + .22 * np.sin(np.pi * q / d * r.uniform(.8, 1.4)) + r.uniform(-.04, .04)); far.add(t0, np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.sin(np.pi * q / d) ** 1.5, g, p); t0 += d + r.uniform(.03, .09)
sfx.x += ambience()
for t0, f, g in ((.18, 4300, .016), (1.02, 3900, .010), (7.98, 4500, .030), (8.24, 4650, .020), (10.35, 4100, .008), (12.9, 4400, .007), (53.3, 4300, .010), (59.2, 4400, .010)): chirp(t0, f, g, r.uniform(-.6, .6))
sfx.add(.36, key(.5), .05); t0 = F.T_HOOK + .16        # 「？」がどんとはまる
sfx.add(F.T_HOOK - .08, whoosh(.26, 1., 200, 900, .85), .35); hits.add(t0, taiko(1., 58, 1.3), .85); hits.add(t0, wood(1., .72, .7), .55); hits.add(t0, wood(.9, 1.5, .4), .30); hits.add(t0, thwack(1., .8), .50); hits.add(t0, bar('D3', 1., .3), .30); hits.add(t0, bar('A3', 1., .3), .20); sfx.add(t0 + .004, bp(noise(.35), 250, 2600) * np.exp(-T(.35) * 22), .10); hits.add(t0, kick(1., 170, 48), .45)
sfx.add(F.T_HOOK + .24, block(820, 1), .16)
tb = F.T_DROP + np.sqrt(34 / 981)
for d_, v in ((0, 1.), (.1117, .42), (.1452, .2), (.1553, .1)): sfx.add(tb + d_, rail(v), .26 * v ** .3); sfx.add(tb + d_, wood(v, 2.2, .2), .15)
sfx.add(F.T_ENTER - .015, key(1.), .50); sfx.add(F.T_ENTER - .015, felt(.7), .40); sfx.add(F.T_ENTER + .085, key(.6), .17)
L = F.build_text(None)
for n, x in L.items():                                     # 文字がはまる音
    if x.t0 < 0: continue
    small = x.size < 3.2 or n[0] == 's'
    for i, ch in enumerate(x.str.replace(' ', '')):
        t = x.t0 + i * x.dt + .10
        if n[0] in 'de': far.add(t, glock(['D6', 'F#6', 'A6', 'C#7', 'E6', 'B6'][(i * 5 + len(x.str)) % 6], .55, 1.4), .050, r.uniform(-.7, .7))
        elif small: (i % 2 == 0) and sfx.add(t, block(2300 + 260 * (i % 3), .5), .030, pan(x.x0 + i * x.size))
        elif n == 'ah': (i == 0) and (band.add(t - .02, pizz('D3', 1., 1.2), .16), band.add(t - .02, bar('D4', .8), .20)); (i == 1) and band.add(t + .02, block(700, 1.), .17, -.3)
        else: sfx.add(t, block(780 * 2 ** ([0, 2, 4, 7, 9][i % 5] / 12), .8), .075, pan(x.x0 + i * x.size))
for x in L.values():                                      # 引っこんで、また出てくる文字
    if x.hide and x.size > 3:
        sfx.add(x.hide[0], felt(.6), .10, pan(x.x0))
        for i in range(len(x.str)): sfx.add(x.hide[1] + i * x.dt + .10, block(780 * 2 ** ([0, 2, 4, 7, 9][i % 5] / 12), .8), .050, pan(x.x0 + i * x.size))
q = T(.36); sfx.add(F.T_CM, bp(noise(.36), 1800, 7000) * (.5 + .5 * np.sign(np.sin(2 * np.pi * np.cumsum(38 + 90 * q) / SR))) * np.minimum(1, q / .02) * np.minimum(1, (.36 - q) / .03), .085, -.4); sfx.add(F.T_CM + .37, key(1.), .30, -.4)      # 巻き尺
for i in range(2): sfx.add(F.T_CM + .52 + .11 * i, np.sin(2 * np.pi * 2093 * T(.06)) * np.sin(np.pi * T(.06) / .06) ** .5, .05, -.3)
for t0, f0, f1, d_ in ((F.T_WHY + .05, 620, 1240, .5), (F.T_WHY + .35, 520, 930, .5)): q = T(d_); fr = f0 + (f1 - f0) * np.sin(np.pi * q / d_); sfx.add(t0, (np.sin(2 * np.pi * np.cumsum(fr) / SR) + .25 * np.sin(4 * np.pi * np.cumsum(fr) / SR)) * np.sin(np.pi * q / d_) ** .7, .045, -.15)
# 121回の試行: 打ち出すたびに「ポッ」、成功は鐘が鳴る
SC = ['D5', 'E5', 'F#5', 'A5', 'B5', 'D6', 'E6', 'F#6', 'A6', 'B6', 'D7', 'E7', 'F#7', 'A7']; ok = [k for k in range(F.NS) if F.SWOK[k]]; late = [k for k in ok if F.SWA[k] > 50]
for k in range(F.NS):
    a = (F.SWA[k] - 25) / 60; f = 190 * 2 ** (1.9 * a); q = T(.075); sfx.add(F.T_K[k], np.sin(2 * np.pi * np.cumsum(f * (1 + 1.2 * np.exp(-q * 90))) / SR) * np.exp(-q * 62) * np.minimum(1, q / .001), .15 + .05 * a, .1); sfx.add(F.T_K[k], block(1500 + 900 * a, .5), .035, .1)
    x = F.SW[k]; land = F.T_K[k] + .52 + .10 * a
    if F.SWOK[k]: j = late.index(k) if k in late else ok.index(k); mel.add(F.T_K[k] + .40 + .04 * a, glock(SC[min(j, 13)] if k in late else SC[j + 2], .8, 1.8), .11 if k in late else .075, -.45)
    elif k % 2: sfx.add(land, wood(r.uniform(.25, .5), r.uniform(1.4, 2.4), .15), .10, r.uniform(-.7, .3))
# 直す: 歯止めの「カチカチ」
n = F.SWA[-1] - F.TH_B
for i in range(int(n)): sfx.add(F.T_FIX + .15 + .85 * (i + .7) / n, key(.8), .20, -.05); sfx.add(F.T_FIX + .15 + .85 * (i + .7) / n, block(1900 - 38 * i, .8), .07, -.05)
sfx.add(F.T_FIX + 1.04, key(1.), .32); sfx.add(F.T_FIX + 1.04, wood(.6, 1.9, .2), .22)
for t0 in (tA(2.45), tB(2.40)): sfx.add(t0, whoosh(.75, 1., 260, 1000, .3), .20, -.1)           # 飛び出す
mel.add(F.T_HOOP, bell('D6', 1., 3.2), .20, -.4); mel.add(F.T_HOOP, glock('A6', .9, 2.6), .11, -.4); mel.add(F.T_HOOP + .09, glock('D7', .9, 2.6), .11, -.4)        # 輪をくぐる
# 明かりのスイッチ、映写機
def switch(t, up=False): sfx.add(t - .012, key(1.), .75); hits.add(t, wood(.9, 1.15 if up else .85, .35), .45); hits.add(t, kick(.7, 130, 60), .30)
switch(F.T_OFF); switch(F.T_ON, True); sfx.add(F.T_PROJ, key(.8), .30); sfx.add(F.T_PROJ - .02, whoosh(.8, 1., 160, 700, .25), .30); sfx.add(F.T_DARK, key(1.), .40)
q = T(F.T_DARK - F.T_PROJ); fan = (bp(noise(len(q) / SR + .001)[:len(q)], 180, 1600, 1) * .020 + .006 * np.sin(2 * np.pi * 120 * q) + .004 * np.sin(2 * np.pi * 240 * q)) * np.minimum(1, q / .5); sfx.add(F.T_PROJ, fade(fan, .01, .05))

# ================= 曲 =================
def strum(t, ch, v=1., up=False, g=.12, d=1.5):
    ns = sc.CHORD[ch]; ns = ns[::-1] if up else ns
    for i, n_ in enumerate(ns): band.add(t + i * (.011 if not up else .008) + r.uniform(0, .003), nylon(n_, v * (1 - .1 * i), d), g * v, .22 + .05 * i)
def groove(t0, chords, lv, last=False):
    """1和音 = 6つの8分音符。lv: 0ベースと手拍子だけ → 3全部"""
    for c, ch in enumerate(chords):
        t = t0 + c * 6 * E8; R = hz(sc.ROOT[ch]); nx = hz(sc.ROOT[chords[(c + 1) % len(chords)]])
        band.add(t, bass(R, 1., 1.0), .40); band.add(t + 3 * E8, bass(R * 1.5 if R < 110 else R, .72, .6), .32); band.add(t + 5 * E8, bass(R * (2 if R < 85 else 1), .55, .35), .26)
        for i, (v, up) in {0: (1, 0), 2: (.45, 1), 3: (.8, 0), 5: (.5, 1)}.items(): strum(t + i * E8, ch, v, bool(up), .115 if lv else .095, 1.3 if i in (0, 3) else .5)
        for i in range(6): band.add(t + i * E8 + r.uniform(-.003, .003), shaker({0: 1, 3: .85}.get(i, .5)), .11 if lv > 0 else .085, -.35)
        band.add(t, kick(1.), .50); band.add(t + 2 * E8, kick(.55), .30) if lv > 1 else None
        band.add(t + 3 * E8, snap(1.) if lv < 2 else clap(1.), .30, .12); (lv > 1) and band.add(t + 3 * E8, tamb(.9), .13, .3)
        if lv > 2: [band.add(t + i * E8, tamb(.5), .07, .3) for i in (1, 2, 4, 5)]
def pad(t, ch, d, g=.10, fc=1900, a=.3, up=0):
    for i, n_ in enumerate(sc.CHORD[ch]): strs.add(t, saw_ens(hz(n_) * 2 ** up, d, 1., a, .45, fc, 5), g)
F1, BANG = F.F1, F.BANG
# 1回目: とぼけた足どり（ピチカート）。落ちたら止まる
W = {0: 'D3', 2: 'A3', 3: 'F#3', 5: 'A3', 6: 'D3', 8: 'B3', 9: 'G3', 10: 'A3', 11: 'C#4'}
for i, n_ in W.items():
    t = F.T_ENTER + i * E8
    if t < 5.0: band.add(t, pizz(n_, .9 if i % 3 == 0 else .6), .13, -.1); band.add(t, shaker(.7 if i % 3 == 0 else .4), .05, .3)
for i in (3, 9): band.add(F.T_ENTER + i * E8, block(640, .8), .10, .3)
for i, n_ in enumerate(['A4', 'C#5', 'E5', 'G5']): strs.add(5.0 + .05 * i, saw_ens(n_, 1.62 - .05 * i, 1., .9, .10, 2600, 5), .055)       # 宙に浮いている間、息をのむ
hits.add(5.05, swell(1.66, 1.), .16)
# 測る: 静かに考える
for i, (n_, t) in enumerate([('B3', 0), ('F#4', 1), ('D5', 2), ('F#4', 3), ('A3', 6), ('E4', 7), ('C#5', 8), ('E4', 9), ('G3', 12), ('D4', 13), ('B4', 14), ('D4', 15)]): band.add(F.T_MEAS + .05 + t * E8, nylon(n_, .55, 2.0), .10, .1)
for t, ns, d_ in ((9.95, ('B3', 'D4', 'F#4'), 1.4), (11.45, ('A3', 'C#4', 'E4'), .6), (12.0, ('G3', 'B3', 'D4', 'A4'), 2.2)):
    for n_ in ns: strs.add(t, airpad(n_, d_, 1., .5, .8), .030)
for i, n_ in enumerate(['D5', 'A5', 'D6']): mel.add(F.T_WHY + .62 + i * .10, glock(n_, .6, 2.0), .055, -.2)
# 試す: 拍が走りだす
BL = ['D3', 'D3', 'E3', 'F#3', 'G3', 'G3', 'A3']
for b in range(7):                                                   # 15.0 から 1拍 = 0.75秒
    t = 15.0 + b * .75; n_ = BL[b]
    band.add(t, kick(.9), .42); band.add(t, bass(n_, .9, .5), .30); band.add(t + 2 * E8, bass(hz(n_) * 1.5, .55, .3), .22)
    for i in range(3): band.add(t + i * E8, shaker(1 if i == 0 else .55), .055 + .006 * b, -.35)
    (b % 2) and band.add(t, snap(1.), .20, .15)
    for i in range(3): band.add(t + i * E8, pizz(hz(n_) * 2 * [1, 1.5, 2][i], .55, .4), .055, .3)
for i, n_ in enumerate(['A3', 'D4', 'E4', 'A4']): strs.add(17.25, saw_ens(n_, 2.95, 1., 2.6, .05, 900 + 500 * i, 5), .050)
hits.add(18.75, swell(1.5, 1.), .13); band.add(20.25, kick(1.), .45); band.add(20.25, clap(1.), .28)
# 2回目: 心臓の音 → 音が持ち上がる
for i, t in enumerate([21.75, 22.5, 23.25, 24.0]): hits.add(t, taiko(.45 + .1 * i, 58, .7), .26 + .05 * i); hits.add(t + .16, taiko(.3 + .08 * i, 54, .5), .15 + .03 * i)
for i, n_ in enumerate(['A2', 'E3', 'A3', 'D4', 'E4']): strs.add(21.75, saw_ens(n_, 2.62, 1., 2.5, .25, 700 + 420 * i, 5), .058)
hits.add(22.6, swell(F.T_HOOP - 22.6, 1.), .18)
for i, t in enumerate([24.75, 25.0, 25.25]): band.add(t, block([900, 900, 1200][i], 1.), .16, .2); band.add(t, pizz(['A3', 'A3', 'C#4'][i], .8), .12); band.add(t, snap(.6 + .15 * i), .12, .15)
hits.add(24.7, swell(.8, 1.), .10)
# 本編: 玉がメロディーを弾く
for e in RUN['Bev']:
    n_ = NMB[int(e[2])]
    if e[1] == 1 and n_.startswith('bar') and e[7] > 20:
        k, i = int(n_[3]), int(n_[4:]); t = tB(e[0]); v = .82 + .18 * (e[3] / 2.4e3 - 1) + (.10 if i % 3 == 0 else 0); p = pan(e[4]) * .8; nt = sc.MEL[k][i]; mel.add(t, bar(hz(nt) / 2, v, 1.25), .34, p * .7); mel.add(t, bar(nt, v * .9), .125, p)
        mel.add(t, glock(nt, .6, 1.5), [.018, .026, .036][k], p)
for k, ns in enumerate((['A5', 'C#6', 'E6'], ['A5', 'C#6', 'F#6'], ['A5', 'D6', 'F#6', 'A6'])):       # 数字の札が裏返る: 和音の鈴
    for i, n_ in enumerate(ns): mel.add(F.T_FLIP[k] + .035 * i, glock(n_, .9, 2.2), .075, .25 * (1 if k != 1 else -1))
for b in range(4): groove(F1 + 3 * b, sc.MAIN[2 * b:2 * b + 2], [0, 1, 2, 2][b])
for i, ch in enumerate(sc.MAIN):
    if i >= 2: pad(F1 + 1.5 * i, ch, 1.42, .030 + .008 * i, 1300 + 190 * i, .28)
CEL = [(6, 'F#4', 3), (9, 'E4', 3), (12, 'D4', 6), (18, 'C#4', 6), (24, 'B3', 3), (27, 'D4', 3), (30, 'F#4', 6), (36, 'G4', 3), (39, 'B4', 3), (42, 'C#5', 3), (45, 'E5', 3)]
for i, n_, d_ in CEL: strs.add(F1 + i * E8, saw_ens(n_, d_ * E8 - .04, 1., .12, .25, 1900, 5, .004, .006), .105)      # 対旋律（チェロの音域）
for i, n_ in enumerate(sc.RUN4):                                    # らせん: 駆け上がり
    if n_: t = F1 + 9 + i * E8; mel.add(t, glock(n_, .7 + .02 * i, 1.6), .068, .35 - .05 * i); mel.add(t, bar(hz(n_) / 2, .75, 1.), .29, .35 - .05 * i)
for i in range(24): band.add(F1 + 10.5 + i * E8 / 4 * 1.0, snare(.25 + .75 * (i / 24) ** 1.6), .16, .1)
hits.add(BANG - 1.55, swell(1.5, 1.), .28)          # 直前に一瞬だけ息を止める
# 「！」
def boom(t, v=1.):
    hits.add(t, taiko(1., 55, 2.0), .70 * v); hits.add(t, taiko(.9, 110, .9), .42 * v); hits.add(t, wood(1., 1.3, .4), .25 * v); hits.add(t, thwack(1., .7), .30 * v); hits.add(t, kick(1.), .45 * v); hits.add(t, cymbal(1.), .16 * v, -.1); hits.add(t, taiko(.8, 73.4, 1.6), .4 * v); hits.add(t, clap(1.), .22 * v)
    for i, n_ in enumerate(['D6', 'F#6', 'A6', 'D7']): mel.add(t + .012 * i, glock(n_, .9, 3.2), .10 * v, -.3 + .2 * i)
    for n_ in ('D5', 'A5', 'D6'): mel.add(t, bar(n_, 1.), .15 * v)
    mel.add(t, bell('D5', 1., 4.5), .09 * v)
boom(BANG); hits.add(BANG, wood(1., .8), .45); hits.add(BANG, rail(1., 1.), .10)
for n_, g in (('D3', .10), ('A3', .10), ('D4', .09), ('F#4', .09), ('A4', .08), ('D5', .07), ('F#5', .06)): strs.add(BANG, saw_ens(n_, 1.42, 1., .02, .35, 3000, 6), g)
groove(BANG, sc.THEME_CH, 3)
for i, ch in enumerate(sc.THEME_CH):
    if i: pad(BANG + 1.5 * i, ch, 1.45, .062, 2600, .08)
    pad(BANG + 1.5 * i, ch, 1.45, .034, 3600, .08, 1)
def theme(notes, t0, g=1., full=True):
    for i, n_, d_ in notes:
        t = t0 + i * E8; mel.add(t, bar(hz(n_) / 2, 1., 1.2), .36 * g, .1); mel.add(t, bar(n_, .9), .15 * g, .1); mel.add(t, glock(n_, .8, 1.2 + .3 * d_), .065 * g, -.15)
        if full: strs.add(t, saw_ens(n_, d_ * E8 - .03, 1., .05, .22, 4200, 6, .005, .006), .070 * g); strs.add(t, saw_ens(hz(n_) / 2, d_ * E8 - .03, 1., .05, .22, 2600, 6, .005, .006), .075 * g)
theme(sc.THEME, BANG)
for i in range(6): band.add(F.T_OFF - .375 + i * E8 / 4, snare(.4 + .1 * i), .17, .1)
hits.add(F.T_OFF - 1.0, swell(1.0, 1.), .22)
# 暗転: 投影の間。光の道が、同じメロディーを速回しでたどる
for t, ns, d_ in ((F.T_PROJ, ('B2', 'F#3', 'D4', 'A4', 'C#5'), 3.3), (F.T_PROJ + 3.75, ('G2', 'D3', 'B3', 'F#4', 'A4', 'D5'), 2.5), (F.T_PROJ + 6.2, ('A2', 'E3', 'B3', 'D4', 'G4'), 1.2)):
    for n_ in ns: strs.add(t, airpad(n_, d_, 1., .9, .9), .040)
    band.add(t, bass(ns[0], .8, 2.2), .26)
P0, P1 = F.PATH_T; q = T(P1 - P0); mel.add(P0, fade(bp(noise(len(q) / SR + .001)[:len(q)], 2500, 9000, 1) * np.sin(np.pi * q / (P1 - P0)) ** .8, .02, .1), .012)
for h, n_ in F.Film.hits_only():
    t = P0 + (h - F1 + F.T1) / 15.45 * (P1 - P0); k, i = int(n_[3]), int(n_[4:]); mel.add(t, glock(sc.MEL[k][i], .6, 1.8), .042, pan((-30 + 6.8 * i) * (1 if k != 1 else -1))); mel.add(t, bar(hz(sc.MEL[k][i]) / 2, .6, .8), .085, 0)
for i in range(11): mel.add(P0 + .10 + i * .09, glock(['D5', 'E5', 'F#5', 'A5', 'B5', 'D6', 'E6', 'D6', 'B5', 'A5', 'F#5'][i], .45, 1.4), .045, .4 - .08 * i)
for i, n_ in enumerate(['D6', 'A6', 'D7']): mel.add(P1 + .05 * i, glock(n_, .8, 3.2), .10, -.1 + .1 * i)
mel.add(P1, bell('D5', .8, 3.), .08)
# 明かりがつく → 終わり
t0 = F.T_ON; mel.add(t0 + .10, bell('F#6', .8, 2.4), .12, .4); mel.add(t0 + .18, glock('D7', 1., 2.4), .12, .4)           # 値札の「チーン」
groove(t0, sc.OUTRO_CH, 1); theme(sc.OUTRO, t0, .80, False)
for i, ch in enumerate(sc.OUTRO_CH): pad(t0 + 1.5 * i, ch, 1.42, .026 + .007 * i, 1500 + 350 * i, .25)
hits.add(57.0, swell(1.5, 1.), .20)
for i in range(6): band.add(58.125 + i * E8 / 4, snare(.3 + .08 * i), .10, .1)
boom(58.5, .80); strum(58.5, 'D', 1., False, .13, 2.5); band.add(58.5, bass('D2', 1., 2.0), .42); band.add(58.5, bass('D3', .8, 1.6), .2)
for n_, g in (('D3', .06), ('A3', .06), ('D4', .055), ('F#4', .055), ('A4', .05), ('D5', .045)): strs.add(58.5, saw_ens(n_, .7, 1., .02, 1.2, 2600, 6), g)

sfx.add(F.T_BACK1 + .08, block(820, 1), .10); sfx.add(F.T_FIX - .015, key(1.), .32); sfx.add(F.T_FIX - .015, felt(.7), .26)        # 2回目も同じ仕掛けで止めて、放す

# ================= 混ぜる =================
# 巻き戻し: 直前の音を逆向き・早回しで
def rewind():
    a, b = int(4.9 * SR), int(8.4 * SR); x = (sfx.x + band.x + strs.x * .8 + hits.x * .7)[a:b][::-1]; n = int((F.T_REW1 - F.T_REW0) * SR); u = np.linspace(0, 1, n); w = np.where(u < .12, u ** 2 / .24, u - .06) / .94; ph = w * (len(x) - 2) + 90 * np.sin(2 * np.pi * 11 * np.arange(n) / SR); y = np.stack([np.interp(ph, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1); q = np.arange(n) / SR; sq = np.sin(2 * np.pi * np.cumsum(900 + 1900 * u + 180 * np.sin(2 * np.pi * 13 * q)) / SR) * .035; return fade1(np.stack([hp(y[:, c], 260) for c in (0, 1)], 1) * 1.3 + sq[:, None] * np.sin(np.pi * u)[:, None])
def fade1(y): e = np.ones(len(y)); m = 900; e[:m] = np.linspace(0, 1, m); e[-m:] = np.linspace(1, 0, m); return y * e[:, None]
sfx.add(F.T_REW0, rewind()); sfx.add(F.T_REW1 - .02, key(1.), .30)
n = len(sfx.x); t = np.arange(n) / SR; room = reverb_ir(.42, .6, .004, seed=2); hall = reverb_ir(1.7, 2.4, .020, 220, 7000, seed=5)
def gate(x, cuts):
    e = np.ones(n)
    for a, b in cuts: e *= np.interp(t, [a - .006, a, b, b + .01], [1, 0, 0, 1])
    return x * e[:, None]
STOP = [(20.36, 20.60)]
band.x = gate(band.x, [(F.T_CRASH - .02, 7.45), (F.T_OFF, F.T_PROJ - .1), (F.T_DARK, F.T_ON - .02)] + STOP); strs.x = gate(strs.x, [(F.T_CRASH - .02, 7.45), (F.T_OFF, F.T_PROJ - .1), (F.T_DARK, F.T_ON - .02)])
sfx.x *= 1.3; band.x *= np.interp(t, [0, 20, 25.4, 25.5, 63], [1.45, 1.2, 1.2, 1.22, 1.22])[:, None]; mel.x *= np.interp(t, [0, 25.4, 25.5, 63], [1.1, 1.1, .82, .82])[:, None]; strs.x *= np.interp(t, [0, 25.4, 25.5, 63], [1.3, 1.2, 1.1, 1.1])[:, None]
AU = np.interp(t, [0, 25.4, 25.5, 28.4, 28.5, 31.4, 31.5, 34.5, 37.3, 37.5, 43.5, 44.2, 52.4, 52.5, 57, 58.45, 58.5, 63], [1, 1, .74, .76, .82, .84, .90, .92, .92, 1.10, 1.10, .92, .92, .84, .88, .94, 1.08, 1.08])[:, None]
for b_ in (mel, band, strs, hits): b_.x = b_.x * AU
mix = sfx.x + mel.x + band.x + strs.x + hits.x + far.x; dry = dict(sfx=sfx.x, mel=mel.x, band=band.x, strs=strs.x, hits=hits.x)
wet = rev(sfx.x * .10 + band.x * .05 + hits.x * .05 + mel.x * .04, room) * 1.0 + rev(mel.x * .085 + strs.x * .075 + hits.x * .035 + band.x * .020 + far.x * .30 + sfx.x * .012, hall)
y = mix + wet; y = np.stack([hp(y[:, c], 32) for c in (0, 1)], 1); m = (y[:, 0] + y[:, 1]) / 2; s = (y[:, 0] - y[:, 1]) / 2; s = hp(s, 160, 1); y = np.stack([m + s, m - s], 1)          # 低音は中央へ
y += .45 * np.stack([hp(y[:, c], 3800, 1) for c in (0, 1)], 1)                      # 明るさ
g = float(os.environ.get('OM_GAIN', '1.22')); y = y * g; a_ = np.abs(y); y = np.where(a_ > .7, np.sign(y) * (.7 + .3 * np.tanh((a_ - .7) / .3)), y); y0 = y; y = limiter(y, .82); e = np.interp(t, [0, .01, 59.2, 59.97, 60.0], [0, 1, 1, .0, 0]); y = (y * e[:, None])[:int(D * SR)]
sf.write(sys.argv[1], y.astype(np.float32), SR, subtype='PCM_24')
if len(sys.argv) > 2: os.makedirs(sys.argv[2], exist_ok=True); [sf.write(f'{sys.argv[2]}/{k}.wav', (v[:int(D * SR)] * g).astype(np.float32), SR) for k, v in dry.items()]
gr = np.max(np.abs(y), 1) / np.maximum(np.max(np.abs(y0[:len(y)]), 1), 1e-3); print('limiter min gain', [round(float(np.min(np.where(np.max(np.abs(y0[a * SR:(a + 1) * SR]), 1) > .05, gr[a * SR:(a + 1) * SR], 1))), 2) for a in range(60)]); print('peak', np.abs(y).max(), 'rms', np.sqrt(np.mean(y ** 2)))
