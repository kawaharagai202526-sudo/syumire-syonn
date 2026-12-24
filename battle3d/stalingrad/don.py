"""ドン川の上流側（カラチより上、大きく曲がる区間）の川筋を、標高と衛星画像から最短経路で拾い、don.json に書く。"""
import sys, os, json; sys.path.insert(0, os.path.dirname(__file__) + '/../tools'); sys.path.insert(0, os.path.dirname(__file__))
from geo import *; import scipy.ndimage as nd, scipy.sparse as sp; from scipy.sparse.csgraph import dijkstra
E = ENU(48.7423, 44.5371); D = 120.
x0, z0, x1, z1 = -232000, -140000, -28000, 14000; X, Z = np.meshgrid(np.arange(x0, x1, D), np.arange(z0, z1, D)); la, lo = E.inv(X, Z)
h = Mosaic('dem', 10, 40.5, 47.6, 46.6, 51.0).sample(lo, la).astype(np.float32); px = Mosaic('s2', 10, 40.5, 47.6, 46.6, 51.0).sample(lo, la).astype(np.float32); L = px.sum(-1)
low = nd.gaussian_filter(nd.minimum_filter(h, 25), 8); dark = nd.gaussian_filter(L, 12) - L; blue = px[..., 2] - px[..., 0]*1.02
c = 1 + 26*np.clip((h - low - .8)/5, 0, 1) + 10*np.clip(1 - dark/26, 0, 1) + 8*np.clip(1 - (blue + 6)/22, 0, 1); H, W = c.shape; idx = np.arange(H*W).reshape(H, W); R, C, V = [], [], []
for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
    a = idx[max(0, -dy):H-max(0, dy), max(0, -dx):W-max(0, dx)]; b = idx[max(0, dy):, max(0, dx):W+min(0, dx)] if dx >= 0 else idx[dy:, :W-1]; a = a if dx >= 0 else idx[:H-dy, 1:]; w = (c.ravel()[a.ravel()] + c.ravel()[b.ravel()])*.5*math.hypot(dx, dy); R += [a.ravel(), b.ravel()]; C += [b.ravel(), a.ravel()]; V += [w, w]
G = sp.csr_matrix((np.concatenate(V), (np.concatenate(R), np.concatenate(C))), shape=(H*W, H*W))
WP = [(48.700, 43.52), (49.10, 43.88), (49.26, 43.70), (49.33, 43.07), (49.59, 42.75), (49.64, 41.74)] # カラチ、トリョフオストロフスカヤ、シロチンスカヤ、クレツカヤ、セラフィモヴィチ、ヴョーシェンスカヤ
def snap(la, lo): x, z = [float(np.ravel(v)[0]) for v in (E.fwd(la, lo)[0], E.fwd(la, lo)[-1])]; j, i = int((z-z0)/D), int((x-x0)/D); r = 30; j = min(max(j, r), H-r-1); i = min(max(i, r), W-r-1); s = c[j-r:j+r+1, i-r:i+r+1]; k = np.argmin(s + np.hypot(*np.mgrid[-r:r+1, -r:r+1])*.15); return idx[j-r+k//(2*r+1), i-r+k % (2*r+1)]
S = [snap(*w) for w in WP]; P = []
for a, b in zip(S[:-1], S[1:]):
    d, pr = dijkstra(G, directed=False, indices=a, return_predecessors=True); q = [b]
    while q[-1] != a: q.append(pr[q[-1]])
    P += q[::-1] if not P else q[::-1][1:]
P = np.array(P); XY = np.c_[x0 + (P % W)*D, z0 + (P//W)*D]/1000; XY = nd.gaussian_filter1d(XY, 4, axis=0, mode='nearest')[::3]; print(len(XY), XY[0], XY[-1], 'mean cost', c.ravel()[P].mean().round(2))
json.dump([[round(a, 2), round(b, 2)] for a, b in XY.tolist()], open(os.path.dirname(os.path.abspath(__file__)) + '/don.json', 'w'))
if len(sys.argv) > 1:
    from PIL import Image, ImageDraw
    im = Image.fromarray(np.clip(px, 0, 255).astype(np.uint8)); g = ImageDraw.Draw(im); g.line([((a*1000-x0)/D, (b*1000-z0)/D) for a, b in XY], fill=(255, 60, 60), width=1); im.save(sys.argv[1], quality=88)
