"""地理データの取得と、各作品の局所座標（x=東, y=上, z=南, 単位m）への変換。"""
import numpy as np, os, math, io, concurrent.futures as cf, requests
from PIL import Image
CACHE = os.environ.get('GEO_CACHE', '/home/user/work/data/tiles')
SRC = {
 # AWS Terrain Tiles（Mapzen。SRTM・ETOPO1 など）。標高 = R*256+G+B/256-32768
 'dem': 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png',
 # Sentinel-2 cloudless 2016 by EOX (CC BY 4.0)
 's2': 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg',
 # Blue Marble (NASA, public domain) を EOX が配信しているもの
 'bm': 'https://tiles.maps.eox.at/wmts/1.0.0/bluemarble_3857/default/g/{z}/{y}/{x}.jpg',
}
S = requests.Session(); S.headers['User-Agent'] = 'terrain-research/1.0'
def _tile(src, z, x, y):
    p = f'{CACHE}/{src}/{z}/{x}/{y}'; os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p):
        for k in range(4):
            try:
                r = S.get(SRC[src].format(z=z, x=x, y=y), timeout=30)
                if r.status_code == 200: open(p, 'wb').write(r.content); break
                if r.status_code == 404: return None
            except Exception: pass
    try: return np.asarray(Image.open(p).convert('RGB'))
    except Exception: return None
def merc(lon, lat, z):
    n = 256 * 2 ** z
    return (np.asarray(lon) + 180) / 360 * n, (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n
class Mosaic:
    def __init__(s, src, z, lon0, lon1, lat0, lat1):
        x0, y0 = merc(lon0, lat1, z); x1, y1 = merc(lon1, lat0, z)
        s.z = z; s.tx0, s.ty0 = int(x0 // 256), int(y0 // 256); tx1, ty1 = int(x1 // 256), int(y1 // 256)
        W, H = tx1 - s.tx0 + 1, ty1 - s.ty0 + 1
        a = np.zeros((H * 256, W * 256, 3), np.uint8); n = 2 ** z; bad = 0
        with cf.ThreadPoolExecutor(24) as ex:
            fs = {ex.submit(_tile, src, z, (s.tx0 + i) % n, s.ty0 + j): (i, j) for i in range(W) for j in range(H)}
            for f in cf.as_completed(fs):
                i, j = fs[f]; t = f.result()
                if t is None: bad += 1
                else: a[j*256:j*256+256, i*256:i*256+256] = t[:256, :256]
        s.a = (a[..., 0].astype(np.float32) * 256 + a[..., 1] + a[..., 2] / 256. - 32768) if src == 'dem' else a
        s.bad = bad; s.n = W * H
    def sample(s, lon, lat):
        x, y = merc(lon, lat, s.z); return bilinear(s.a, x - s.tx0 * 256 - .5, y - s.ty0 * 256 - .5)
def bilinear(a, x, y):
    H, W = a.shape[:2]; x = np.clip(x, 0, W - 1.001); y = np.clip(y, 0, H - 1.001)
    i = x.astype(np.int64); j = y.astype(np.int64); u = (x - i).astype(np.float32); v = (y - j).astype(np.float32)
    if a.ndim == 3: u = u[..., None]; v = v[..., None]
    f = lambda q: q.astype(np.float32)
    return (f(a[j, i]) * (1-u) + f(a[j, i+1]) * u) * (1-v) + (f(a[j+1, i]) * (1-u) + f(a[j+1, i+1]) * u) * v
# ---- WGS84 の局所直交座標 ----
A = 6378137.0; E2 = 6.69437999014e-3
class ENU:
    def __init__(s, lat0, lon0):
        s.lat0, s.lon0 = lat0, lon0; p, l = math.radians(lat0), math.radians(lon0)
        s.e = np.array([-math.sin(l), math.cos(l), 0]); s.n = np.array([-math.sin(p)*math.cos(l), -math.sin(p)*math.sin(l), math.cos(p)])
        s.u = np.array([math.cos(p)*math.cos(l), math.cos(p)*math.sin(l), math.sin(p)]); s.o = s.ecef(lat0, lon0, 0.)
        w = 1 - E2 * math.sin(p) ** 2; s.M = A * (1 - E2) / w ** 1.5; s.N = A / math.sqrt(w)
    def ecef(s, lat, lon, h):
        p, l = np.radians(lat), np.radians(lon); N = A / np.sqrt(1 - E2 * np.sin(p) ** 2)
        return np.stack([(N+h)*np.cos(p)*np.cos(l), (N+h)*np.cos(p)*np.sin(l), (N*(1-E2)+h)*np.sin(p)], -1)
    def fwd(s, lat, lon, h=0.):  # -> x(東), y(上), z(南)
        d = s.ecef(np.asarray(lat, float), np.asarray(lon, float), h) - s.o
        return d @ s.e, d @ s.u, -(d @ s.n)
    def inv(s, x, z, it=4):      # 局所の (x,z) -> 緯度経度（h=0）
        x = np.asarray(x, float); z = np.asarray(z, float); la = s.lat0 - np.degrees(z / s.M); lo = s.lon0 + np.degrees(x / (s.N * math.cos(math.radians(s.lat0))))
        for _ in range(it):
            X, _, Z = s.fwd(la, lo); la = la - np.degrees((z - Z) / s.M); lo = lo + np.degrees((x - X) / (s.N * np.cos(np.radians(la))))
        return la, lo
    def km(s, lat, lon): x, _, z = s.fwd(lat, lon); return round(float(x)/1000, 3), round(float(z)/1000, 3)
