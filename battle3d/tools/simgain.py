"""煙の計算結果ごとに「横から見た厚み」を測り、濃さをそろえるための倍率表を作る。使い方: simgain.py <simsの親フォルダ> <出力.json>"""
import numpy as np, sys, json, os
IDS = {'plume': 0, 'oil': 1, 'drift': 2, 'bomb': 3, 'blast': 4, 'puff': 5, 'splash': 6}; out = {}
for k, i in IDS.items():
    d = f'{sys.argv[1]}/{k}'
    if not os.path.exists(f'{d}/manifest.txt'): continue
    sh = [list(map(int, l.split()[-4:])) for l in open(f'{d}/manifest.txt') if l.startswith(f'sim{i}.den')][0]; vs = float(np.fromfile(f'{d}/sim{i}.meta.bin', np.float32)[0]); a = np.memmap(f'{d}/sim{i}.den.bin', np.uint8, mode='r').reshape(sh); g = []
    idx = [int(sh[0]*q) for q in (.2, .5, .8)] if i < 3 else range(sh[0])
    for f in idx:
        o = ((a[f].astype(np.float32)/255)**2).sum(0) * vs # (y,x)
        if i < 3: ny = sh[2]; m = o.max(1); g.append([float(m[int(ny*q)]) for q in (.05, .15, .3, .45, .6, .75, .9)])
        else: t = o[o > o.max()*.12]; g.append(float(np.percentile(t, 75)) if len(t) else 1e-4)
    if i < 3: r = np.array(g).mean(0); print(k, 'rows', np.round(r, 4)); out[k] = [1/float(np.median(r[1:6]))]
    else: print(k, np.round(g[::max(1, len(g)//8)], 4)); out[k] = [round(1/max(x, 1e-4), 1) for x in g]
json.dump(out, open(sys.argv[2], 'w'))
