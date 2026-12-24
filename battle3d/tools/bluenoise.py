"""ざらつきが目立たない乱数の表（青色雑音）を作る。使い方: bluenoise.py <世界のフォルダ>  → bn.bin（128×128×2, u16）を加える"""
import sys, numpy as np
N = 128; W = sys.argv[1]; r = np.random.default_rng(7)
f = np.fft.fftfreq(N); R = np.hypot(*np.meshgrid(f, f)); H = 1 - np.exp(-(R / .19) ** 2 * 1.4) # 低い周波数を落とす
def rank(a): o = np.empty(N * N); o[np.argsort(a, axis=None, kind='stable')] = (np.arange(N * N) + .5) / (N * N); return o.reshape(N, N)
A = [r.random((N, N)) for _ in range(2)]
for it in range(120):
    A = [rank(np.fft.ifft2(np.fft.fft2(a - .5) * H).real) for a in A]
u = np.round(np.stack(A, -1) * 65535).astype('<u2'); u.tofile(W + '/bn.bin'); L = [l for l in open(W + '/manifest.txt').read().splitlines() if not l.startswith('bn ')]; L.append(f'bn u16 bn.bin 3 {N} {N} 2'); open(W + '/manifest.txt', 'w').write('\n'.join(L) + '\n')
S = np.abs(np.fft.fft2(A[0] - .5)) ** 2; print('low/high power', S[(R > 0) & (R < .1)].mean() / S[R > .3].mean(), 'corr', np.corrcoef(A[0].ravel(), A[1].ravel())[0, 1])
