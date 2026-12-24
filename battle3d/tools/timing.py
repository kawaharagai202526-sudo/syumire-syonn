"""ナレーションの整え: 前後の無音を切り、音量をそろえ、文ごとの区切り時刻を求めて timing.js を書く。使い方: timing.py <作品>"""
import json, sys, os, re, numpy as np, soundfile as sf
from scipy.signal import resample_poly, butter, sosfiltfilt
W = '/home/user/work'; name = sys.argv[1]; D = os.path.dirname(os.path.abspath(__file__)) + '/../' + name; S = f'{W}/tts/{name}'; P = f'{W}/tts/{name}_proc'; os.makedirs(P, exist_ok=True); L = json.load(open(D + '/script.json'))['lines']; DUR, SEG = {}, {}
for l in L:
    a, sr = sf.read(f"{S}/{l['id']}.wav"); a = resample_poly(a, 2, 1).astype(np.float64); sr *= 2; a = sosfiltfilt(butter(2, 70, 'high', fs=sr, output='sos'), a); n = int(sr*.01); e = np.sqrt(np.convolve(a*a, np.ones(n)/n, 'same')); th = max(e.max()*.022, 1e-4); on = np.where(e > th)[0]; i0, i1 = max(0, on[0]-int(sr*.05)), min(len(a), on[-1]+int(sr*.14)); a = a[i0:i1]; e = e[i0:i1]
    v = e > e.max()*.08; rms = np.sqrt((a[v]**2).mean()); a = a * (.115/rms); pk = np.abs(a).max(); a = np.tanh(a/.80)*.80 if pk > .8 else a; f = int(sr*.02); a[:f] *= np.linspace(0, 1, f); a[-int(sr*.10):] *= np.linspace(1, 0, int(sr*.10)); sf.write(f"{P}/{l['id']}.wav", a.astype(np.float32), sr); d = len(a)/sr; DUR[l['id']] = round(d, 3)
    # 文の区切り: 読みの長さの割合から見当をつけ、その近くの長い無音を選ぶ
    T = [q for q in re.findall(r'[^。]+。?', l['t'])]; R = [q for q in re.findall(r'[^。]+。?', l['r'])]; q = e < th*2.0; gaps = []; k = 0
    while k < len(q):
        if q[k]:
            j = k
            while j < len(q) and q[j]: j += 1
            if (j-k)/sr > .12 and k > 0 and j < len(q): gaps.append((k/sr, j/sr))
            k = j
        else: k += 1
    if len(T) != len(R): print('文の数がちがう', l['id'], len(T), len(R)); R = T
    w = np.cumsum([len(re.sub('[、。「」]', '', x)) + 2.2*x.count('、') + 3.2 for x in R]); cut = [0.]
    for m in range(len(T)-1):
        t = d*w[m]/w[-1]; c = [g for g in gaps if g[0] > cut[-1]+.35 and g[1] < d-.3]; g = max(c, key=lambda g: min(g[1]-g[0], .9)*1.6 - abs((g[0]+g[1])/2 - t)*.62) if c else (t, t); cut.append(round(g[1]-.04, 3))
    SEG[l['id']] = [[cut[m], cut[m+1] if m+1 < len(T) else round(d, 3), T[m]] for m in range(len(T))]; print(l['id'], round(d, 2), [round(c, 2) for c in cut], 'gaps', [f'{g[0]:.1f}-{g[1]:.1f}' for g in gaps])
open(D + '/timing.js', 'w').write('// tools/timing.py が作る\nexport const DUR=' + json.dumps(DUR) + ';\nexport const LINES=' + json.dumps([{'id': l['id'], 'ch': l['ch'], 't': l['t']} for l in L], ensure_ascii=False) + ';\nexport const SEG=' + json.dumps(SEG, ensure_ascii=False) + ';\n'); print('計', round(sum(DUR.values()), 1), '秒')
