"""1941年の真珠湾の施設: 地面の塗り分け（paint）、ドックの掘りこみ（shape）、建物と木の配置（main → set.harbor）。
位置は衛星画像の岸壁・桟橋・飛行場から読みとり、なくなった建物は当時の写真の説明にならった推定。"""
import sys, os, json, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../tools')
from terrain import *
from PIL import Image, ImageDraw
az = lambda a: math.radians(90 - a) # 方位（北=0、時計回り）→ yaw
def stripp(a, b, w): a, b = np.array(a, float), np.array(b, float); d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]]) * w / 2; return [tuple(a - n), tuple(b - n), tuple(b + n), tuple(a + n)]
GRASS, LAWN, CORAL, CONC, ASPH, YARD, BARE = (.098, .118, .050), (.074, .106, .038), (.300, .262, .196), (.330, .315, .280), (.082, .080, .076), (.190, .176, .150), (.205, .165, .115)
FORD = [(-860, 500), (-560, -20), (-260, -380), (0, -620), (110, -750), (250, -770), (590, -500), (910, -440), (930, -260), (780, -60), (690, 80), (200, 250), (110, 540), (10, 690), (-90, 830), (-440, 950), (-630, 930), (-690, 660)]
YARDP = [(-420, 1400), (-300, 1345), (160, 1300), (300, 1290), (600, 790), (930, 960), (870, 1190), (1000, 1100), (1740, 1550), (1500, 1980), (640, 2060), (-240, 2060), (-700, 1950), (-430, 1700)]
SUBB = [(1720, 1100), (1980, 560), (2180, 380), (2420, 640), (2360, 1140), (2080, 1170), (1720, 1140)]; KUA = [(1200, 640), (1190, 760), (1370, 950), (1880, 470), (2010, 330), (2060, -160), (1960, -120), (1810, 100), (1500, 210), (1500, 480)]
DOCKS = [((266, 1347), 330, 305, 42), ((5, 1432), 330, 305, 42)] # 中心、海側の方位、長さ、幅
WU = np.array([.963, -.270]); WV = np.array([.270, .963]); W0 = np.array([-8630., -12960.]) # ホイラー飛行場: 格納庫の列の向き、野原の向き、列の中心
wh = lambda u, v: tuple(W0 + WU * u + WV * v)
HK = [(330, 3560), (560, 3130), (700, 3180), (640, 3480), (1280, 3520), (1960, 3420), (1980, 3560), (1240, 3700), (700, 3860), (380, 3800)]
def layers(i):
    """(色, [多角形...], ふちのぼかしm, むら)。後ろほど上に塗る"""
    L = []; ln = lambda pts, w: [stripp(a, b, w) for a, b in zip(pts[:-1], pts[1:])] + [[(p[0] + math.cos(t) * w / 2, p[1] + math.sin(t) * w / 2) for t in np.arange(10) * math.pi / 5] for p in pts[1:-1]]
    if i in (2, 3):
        L += [(GRASS, [FORD], 10, .35), (YARD, [YARDP, KUA], 8, .30), (LAWN, [SUBB, [(-820, 1640), (-430, 1420), (-430, 1700), (-690, 1940), (-800, 1800)], [(1000, 1360), (1560, 1620), (1400, 1800), (900, 1560)]], 10, .35), (GRASS, [[(-100, 2150), (2300, 2300), (3300, 3300), (4600, 3900), (5000, 4400), (2900, 5200), (300, 5000), (-150, 3600)]], 90, .40)]
        L += [(CORAL, ln([(-560, 600), (440, -330)], 100), 3, .22), (ASPH, ln([(-560, 600), (440, -330)], 62), 2, .20)] # フォード島の滑走路
        L += [(CONC, [[(-470, -20), (-250, -300), (-120, -215), (-400, 90)], [(-690, 660), (-560, 640), (-240, 420), (-60, 560), (0, 680), (-100, 820), (-440, 940), (-620, 920)], [(-860, 480), (-740, 300), (-640, 380), (-720, 560)]], 2, .16), (CORAL, ln([(110, 500), (230, 270), (690, 110), (800, -40), (900, -280), (560, -470), (260, -700), (20, -560), (-240, -350)], 11), 2, .2), (LAWN, [[(430, -340), (780, -330), (770, -90), (520, 40), (420, -60)]], 8, .3)]
        L += [(ASPH, ln([(280, 1300), (610, 800)], 26) + ln([(610, 800), (560, 1000), (300, 1420), (-250, 1560)], 14) + ln([(860, 1220), (520, 1760), (-300, 1900)], 14) + ln([(330, 1500), (900, 1880)], 12) + ln([(900, 1250), (1650, 1700), (2300, 1500), (2350, 700), (2300, -100)], 14) + ln([(1230, 700), (2000, 0)], 12) + ln([(1400, 880), (2040, 260)], 10), 2, .2)]
        L += [(CONC, [stripp((290, 1290), (600, 790), 17), stripp((655, 830), (560, 990), 14), stripp((770, 815), (640, 1040), 14), stripp((850, 880), (720, 1110), 16), stripp((930, 960), (790, 1200), 16), stripp((1000, 1095), (1745, 1552), 14), stripp((1570, 1120), (1700, 980), 12), stripp((1700, 1310), (2080, 1290), 16)] + [stripp(tuple(np.array(c) - np.array([math.sin(math.radians(a)), -math.cos(math.radians(a))]) * l / 2), tuple(np.array(c) + np.array([math.sin(math.radians(a)), -math.cos(math.radians(a))]) * l / 2), w + 34) for c, a, l, w in DOCKS], 1.5, .14)]
        L += [(CORAL, [[(2090, 330), (2390, 480), (2620, 260), (2620, 980), (2400, 860), (2130, 800)], [(1120, 1690), (1800, 2010), (1700, 2330), (980, 2060)]], 10, .25)] # 石油タンクの敷地
        L += [(CONC, [HK, [(1420, 2850), (1560, 2850), (1560, 3420), (1420, 3420)]], 3, .15), (ASPH, ln([(300, 4350), (2250, 4210)], 60) + ln([(700, 3850), (1500, 4700)], 46), 3, .16), (ASPH, ln([(1000, 2200), (820, 2700), (380, 3300), (250, 4100)], 12) + ln([(820, 2700), (1500, 2800), (2300, 3300)], 12), 2, .2)]
        # 湾をめぐる道と鉄道
        L += [(ASPH, ln([(-7600, -2300), (-5200, -2250), (-4100, -3050), (-3000, -3200), (-1900, -3300), (-700, -3250), (400, -2900), (1500, -2350), (2500, -1600), (2700, -700), (2650, 400), (2800, 1500), (3300, 2100), (5200, 2500), (7600, 3300), (10000, 5000)], 13), 2, .15), (BARE, ln([(-7600, -2210), (-5200, -2150), (-4150, -2950), (-3000, -3100), (-1900, -3200), (-700, -3150), (380, -2810), (1450, -2270), (2420, -1540), (2600, -700), (2560, 380), (2720, 1540), (3250, 2180), (5200, 2600)], 8), 1.5, .2)]
    if i == 4:
        L += [(LAWN, [[wh(-520, -330), wh(640, -330), wh(700, -20), wh(-520, -20)]], 14, .35), (GRASS, [[wh(-430, 60), wh(900, 60), wh(1250, 420), wh(900, 780), wh(-250, 760)]], 26, .35), (CONC, [[wh(-440, -34), wh(500, -34), wh(500, 118), wh(-440, 118)]], 2, .13), ((.150, .142, .076), [[wh(-300, 230), wh(1000, 250), wh(1020, 330), wh(-280, 320)]], 40, .3), (ASPH, ln([wh(-560, -75), wh(720, -75)], 11) + ln([wh(-480, -190), wh(620, -190)], 9) + ln([wh(-480, -300), wh(620, -300)], 9) + sum([ln([wh(u, -75), wh(u, -310)], 8) for u in (-440, -220, 0, 220, 440)], []), 1.5, .2)]
    return L
def paint(i, C, F, W, new): # W: 1=水面。new: 桟橋など、新しく陸にした所
    x0, z0, x1, z1, d, da = PT[i]; t0 = time.time(); s = 2
    for col, polys, soft, nz in layers(i):
        q = np.concatenate([np.array(p) for p in polys]); m = soft * 3 + 12; a0 = max(0, int((q[:, 0].min() - m - x0) / da)); a1 = min(C.shape[1], int((q[:, 0].max() + m - x0) / da) + 2); b0 = max(0, int((q[:, 1].min() - m - z0) / da)); b1 = min(C.shape[0], int((q[:, 1].max() + m - z0) / da) + 2)
        if a1 <= a0 or b1 <= b0: continue
        im = Image.new('L', ((a1 - a0) * s, (b1 - b0) * s)); g = ImageDraw.Draw(im); [g.polygon([(((px - x0) / da + .5 - a0) * s, ((pz - z0) / da + .5 - b0) * s) for px, pz in p], fill=255) for p in polys]; k = np.asarray(im.resize((a1 - a0, b1 - b0), Image.BOX), np.float32) / 255; X, Z = np.meshgrid(x0 + np.arange(a0, a1) * da, z0 + np.arange(b0, b1) * da)
        if soft > da: k = blur(k, soft / da * .6)
        if soft > 6: k = np.clip((k - .5) * 2.4 + .5 + (wn(X, Z, 60, 41, 4) - .5) * 1.2 * (k > .02) * (k < .98), 0, 1)
        n = wn(X, Z, 46, 43, 5) * .6 + wn(X, Z, 9, 44, 3) * .4; c = np.array(col, np.float32) * (1 + nz * 2 * (n - .5))[..., None]; k = k * np.clip((.62 - bilinear(W, (X - x0) / d, (Z - z0) / d)) * 4, 0, 1); old = np.asarray(C[b0:b1, a0:a1], np.float32); C[b0:b1, a0:a1] = old * (1 - k[..., None]) + c * k[..., None]
    print('  paint', i, round(time.time() - t0, 1), 's', flush=True)
def shape(i, h, W, X, Z):
    """塗った所のうち水面は水の色のまま。桟橋は陸に、ドックは掘りこむ"""
    if i == 3:
        for p in [stripp((290, 1290), (600, 790), 17), stripp((655, 830), (560, 990), 14), stripp((770, 815), (640, 1040), 14), stripp((850, 880), (720, 1110), 16), stripp((930, 960), (790, 1200), 16)]:
            im = Image.new('L', (h.shape[1], h.shape[0])); ImageDraw.Draw(im).polygon([((a - PT[3][0]) / 5, (b - PT[3][1]) / 5) for a, b in p], fill=1); k = np.asarray(im) > 0; h = np.where(k, 2.4, h); W = np.where(k, 0, W)
        for (cx, cz), a, l, w in DOCKS:
            t = math.radians(a); u = (X - cx) * math.sin(t) - (Z - cz) * math.cos(t); v = (X - cx) * math.cos(t) + (Z - cz) * math.sin(t); near = (np.abs(u) < l / 2 + 26) & (np.abs(v) < w / 2 + 40); h = np.where(near, 2.6, h); W = np.where(near, 0, W); k = (np.abs(u) < l / 2 + 1) & (np.abs(v) < w / 2 + 1); h = np.where(k, -17., h)
    if i == 4: u = (X - W0[0]) * WU[0] + (Z - W0[1]) * WU[1]; v = (X - W0[0]) * WV[0] + (Z - W0[1]) * WV[1]; k = smooth(-760, -480, u) * smooth(1500, 1000, u) * smooth(-520, -340, v) * smooth(1000, 760, v); h = h * (1 - k) + (h[(k > .9)].mean() + (u - 200) * -.004) * k # 飛行場をならす
    return h.astype(np.float32), W.astype(np.float32)
class Path: # 多角形の内側かどうか
    def __init__(s, P): s.P = np.asarray(P, float)
    def contains_point(s, p): a = s.P; b = np.roll(a, -1, 0); k = (a[:, 1] > p[1]) != (b[:, 1] > p[1]); return bool(np.count_nonzero(k & (p[0] < (b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) / np.where(b[:, 1] == a[:, 1], 1, b[:, 1] - a[:, 1]) + a[:, 0])) % 2)
def main():
    r = np.random.default_rng(1941); M = json.load(open(OUT + '/models.json')); ID = {k: v['id'] for k, v in M.items()}; R = []; H = {i: np.load(f'{TMP}/h{i}.npy') for i in (2, 3, 4)}; WA = {i: np.load(f'{TMP}/w{i}.npy') for i in (2, 3, 4)}
    def smp(A, x, z):
        for i in (3, 4, 2):
            x0, z0, x1, z1, d, _ = PT[i]
            if x0 < x < x1 and z0 < z < z1: return float(bilinear(A[i], np.array([(x - x0) / d]), np.array([(z - z0) / d]))[0])
        return 0.
    def put(m, x, z, yaw, sc=1., y=None, tint=None, dy=0., jit=.06):
        g = smp(H, x, z) if y is None else y; sx, sy, sz = (sc,) * 3 if np.isscalar(sc) else sc; q = r.uniform(1 - jit, 1 + jit) * 128; t = float(np.uint32(0x3f000000 | int(min(q, 160)) << 16 | int(min(q, 160)) << 8 | int(min(q, 160))).view(np.float32)) if tint is None else tint; R.append([x, g + dy - (x*x + z*z) / 2 / 6371000., z, yaw, sx, sy, sz, ID[m], t, 0, r.random() * 100, 1, 0, 0, 0, 0])
    dirv = lambda a: np.array([math.sin(math.radians(a)), -math.cos(math.radians(a))]) # 方位→(東, 南)
    occ = []
    def free(x, z, rad): return all((x - a) ** 2 + (z - b) ** 2 > (rad + c) ** 2 for a, b, c in occ)
    def bld(m, x, z, yaw, rad=0, **k): put(m, x, z, yaw, **k); occ.append((x, z, rad or max(M[m]['max'][0], M[m]['max'][2]) * .8))
    # ---- 戦艦をつなぐ台（フォード島の両側）
    ax = dirv(48.5); nn = dirv(138.5)
    for k, (bx, bz) in enumerate([(1212, -255), (1036, -100), (860, 55), (684, 210), (440, 330), (190, 600)]):
        for s in (-62, 62): p = np.array([bx, bz]) + ax * s - nn * (24 if k not in (2, 3) else 24); put('quay', p[0], p[1], az(48.5), y=0)
    for bx, bz in ((-26, -773), (-158, -637), (-290, -500), (-422, -363)):
        for s in (-55, 55): p = np.array([bx, bz]) + dirv(44) * s + dirv(134) * 22; put('quay', p[0], p[1], az(44), y=0)
    # ---- フォード島
    y41 = az(41)
    for x, z, a, m in ((-330, -130, 131, 'hang0'), (-250, -225, 131, 'hang0'), (-420, 640, 60, 'hang1'), (-300, 760, 60, 'hang1'), (-180, 640, 60, 'hang0'), (-520, 780, 60, 'hang0'), (-90, 700, 60, 'hang2')): bld(m, x, z, az(a), 52)
    bld('ctower', -80, 520, az(41), 14); put('wtowerc', 240, 120, 0); occ.append((240, 120, 14)); bld('wtower', -10, -470, 0, 14)
    for x, z, m in ((60, 420, 'off0'), (150, 300, 'off1'), (330, 170, 'off2'), (470, 110, 'off0'), (590, 60, 'off1'), (150, -560, 'off1'), (260, -610, 'off0'), (20, -330, 'off2'), (380, 40, 'off2')): bld(m, x, z, az(48 + (0 if r.random() < .5 else 90)), 26)
    for k in range(16): t = k / 15; bld(f'bung{k % 4}', 520 + 330 * t - 60 * (k % 2), -390 + 60 * (k % 2) + 60 * math.sin(t * 3), az(60 + r.uniform(-12, 12)), 12)
    for k in range(9): bld(f'bung{k % 4}', 850 - 14 * k, -300 + 34 * k, az(110), 12)
    # ---- 海軍工廠
    ga = 32 # 工廠の並びの方位
    for (cx, cz), a, l, w in DOCKS: put('ddock', cx, cz, az(a), y=2.6, dy=0, jit=0); occ.append((cx, cz, 92)); occ.append((cx + math.sin(math.radians(a)) * 95, cz - math.cos(math.radians(a)) * 95, 60)); occ.append((cx - math.sin(math.radians(a)) * 95, cz + math.cos(math.radians(a)) * 95, 60))
    put('hammer', 588, 1062, az(122)); occ.append((588, 1062, 24))
    for x, z, a in ((352, 1235, 302), (430, 1110, 302), (512, 975, 302), (335, 1395, 240), (175, 1265, 60), (118, 1455, 240), (-40, 1325, 60), (742, 960, 60), (862, 1070, 60), (690, 1000, 60)): put('gantry', x, z, az(a)); occ.append((x, z, 9))
    def fill(poly, ga, plan, seed, keep=(), gap=9.): # 敷地 poly を、方位 ga にそろえた建物でうめる。plan=[(模型, 個数)]
        q = np.random.default_rng(seed); pp = Path(poly); u, v = dirv(ga), dirv(ga + 90); P = np.array(poly, float); U0, U1 = (P @ u).min(), (P @ u).max(); V0, V1 = (P @ v).min(), (P @ v).max(); B = []; n = 0
        for m, cnt in plan:
            ok = 0
            for _ in range(cnt * 60):
                if ok >= cnt: break
                name = f"{m}{q.integers(4 if m == 'bigs' else 6 if m == 'shop' else 3)}" if m in ('bigs', 'shop', 'shed', 'pile', 'off') else m; mx = M[name]['max']; rot = q.random() < (.25 if m in ('bigs', 'shop') else .5); a, b = (mx[2], mx[0]) if rot else (mx[0], mx[2]); g = gap if m in ('bigs', 'shop', 'off') else 3.; cu, cv = round(q.uniform(U0 + a, U1 - a) / 3) * 3, round(q.uniform(V0 + b, V1 - b) / 3) * 3
                if any(abs(cu - x) < a + c + g and abs(cv - y) < b + d + g for x, y, c, d in B): continue
                p = u * cu + v * cv
                if not all(pp.contains_point(p + u * s * (a + 5) + v * t * (b + 5)) for s in (-1, 0, 1) for t in (-1, 0, 1)): continue
                if not free(*p, min(a, b) + 3) or not all(free(*(p + u * s * a * .8 + v * t * b * .8), 4) for s in (-1, 1) for t in (-1, 1)): continue
                put(name, p[0], p[1], az(ga + (90 if rot else 0) + (180 if q.random() < .5 else 0))); B.append((cu, cv, a, b)); ok += 1; n += 1
        for x, y, c, d in B: p = u * x + v * y; L = max(c, d); w = u if c > d else v; [occ.append((*(p + w * k * (L - min(c, d))), min(c, d) + 2)) for k in (-1, 0, 1)]
        return n
    P = np.array(YARDP); py = Path(P); u, v = dirv(ga), dirv(ga + 90)
    for (cx, cz), a, l, w in DOCKS: # ドックのまわりに小屋と資材
        for k in range(26): t = r.uniform(-140, 140); sd = r.choice([-1, 1]) * r.uniform(36, 44); p = np.array([cx, cz]) + dirv(a) * t + dirv(a + 90) * sd; put(f"{r.choice(['pile', 'pile', 'shed'])}{r.integers(3)}", p[0], p[1], az(a + 90 * r.integers(2)))
    for x, z in ((410, 1500), (450, 1530), (760, 1430)): occ.append((x, z, 6))
    for x, z in ((-560, 1800), (-640, 1840), (-520, 1890), (-470, 1790), (1180, 1640), (300, 1900)): occ.append((x, z, 26))
    print('yard', fill(YARDP, ga, [('bigs', 17), ('shop', 46), ('off', 14), ('shed', 90), ('pile', 70), ('van', 40)], 7))
    for x, z in ((410, 1500), (450, 1530), (760, 1430)): put('stackY', x, z, 0)
    for x, z in ((-560, 1800), (-640, 1840), (-520, 1890), (-470, 1790)): bld('off1', x, z, az(20), 24) # 病院
    for x, z in ((1090, 1470), (1230, 1550), (1330, 1640), (1020, 1530)): bld(f'off{r.integers(3)}', x, z, az(120), 26)
    bld('wtower', 1180, 1640, 0, 14); bld('wtowerc', 300, 1900, 0, 14)
    for k, (x, z, a) in enumerate([(-395, 20, 131), (-360, -20, 131), (-300, -60, 131), (-215, -170, 131), (-180, -205, 131), (-470, 860, 30), (-430, 880, 20), (-380, 890, 10), (-560, 850, 40), (-590, 800, 50), (-520, 700, 60), (-250, 880, 330), (-200, 860, 330), (-150, 830, 330), (-690, 470, 300), (-720, 420, 300)]): put('pby', x, z, az(a + r.uniform(-6, 6)), dy=1.6); occ.append((x, z, 15))
    for k in range(20): x, z = 1000 + (k % 7) * 58 + r.uniform(-5, 5), 1400 + (k % 7) * 32 + (k // 7) * 52; (free(x, z, 13) and py.contains_point((x, z))) and bld(f'bung{k % 4}', x, z, az(120), 13)
    # ---- 倉庫のある半島（クアフア）と潜水艦基地
    pk = Path(np.array(KUA)); print('kuahua', fill(KUA, 47, [('bigs', 9), ('shop', 26), ('off', 3), ('shed', 30), ('pile', 34), ('van', 16)], 8))
    bld('subt', 1840, 1010, az(40), 14)
    for x, z, a in ((1800, 1080, 95), (1900, 1080, 95), (1990, 960, 5), (1960, 840, 95), (2080, 1050, 95), (2130, 900, 5), (2040, 740, 60)): bld(f'off{r.integers(3)}', x, z, az(a), 26)
    SB = [(1735, 1095), (1985, 580), (2170, 410), (2150, 780), (2330, 900), (2330, 1120), (2080, 1160), (1735, 1130)]; print('sub', fill(SB, 40, [('shop', 5), ('off', 12), ('shed', 16), ('pile', 10), ('van', 12)], 9))
    # ---- 石油タンク（丘側・工廠の裏）
    for i in range(5):
        for j in range(5): x, z = 2170 + i * 84 + (j % 2) * 30, 330 + j * 88 + i * 26; (free(x, z, 30)) and bld('tankA' if (i + j) % 3 else 'tankB', x, z, r.uniform(0, 6), 32, dy=-.2); put('berm', x, z, 0)
    for i in range(6):
        for j in range(3): x, z = 1180 + i * 88 + j * 22, 1800 + i * 40 + j * 86; (free(x, z, 30)) and bld('tankA' if (i * j) % 2 else 'tankB', x, z, r.uniform(0, 6), 32, dy=-.2); put('berm', x, z, 0)
    # ---- ヒッカム飛行場
    for x, z, a in ((470, 3300, 28), (420, 3420, 28), (820, 3620, 99), (930, 3605, 99), (1090, 3590, 99), (1200, 3570, 99), (1400, 3440, 99), (1620, 3440, 99), (1740, 3420, 99), (1880, 3400, 99)): put('hang1', x, z, az(a)); occ.append((x, z, 46))
    bld('hickt', 620, 2880, 0, 14)
    for x, z, a in ((960, 2960, 28), (1060, 3010, 28), (1160, 3060, 28), (980, 3060, 118), (1080, 3110, 118)): bld('off0', x, z, az(a), 30)
    for k in range(70): x, z = 1650 + (k % 10) * 56 + r.uniform(-6, 6), 2900 + (k // 10) * 52 + (k % 10) * 18; free(x, z, 13) and bld(f'bung{k % 4}', x, z, az(28 + 90 * (k % 2)), 13)
    # ---- ホイラー飛行場
    yw = math.atan2(-WU[1], WU[0])
    for k in range(5): p = wh(-330 + k * 178, -70 + 22); put('hang1', *p, yw); occ.append((*p, 50))
    for k in range(10): p = wh(-470 + k * 112, -132); bld(f'off{k % 3}', *p, yw, 24)
    for k in range(60): p = wh(-470 + (k % 20) * 54 + r.uniform(-4, 4), -215 - (k // 20) * 38); bld(f'bung{k % 4}', *p, yw, 12)
    p = wh(420, -52); bld('ctower', *p, yw, 12); p = wh(560, -140); bld('wtower', *p, 0, 12)
    # ---- 木: 岸や空き地のやぶ、宿舎のヤシ
    n0 = len(R); pf = Path(np.array(FORD))
    for k in range(260):
        x, z = r.uniform(-700, 950), r.uniform(-780, 950); pal = (x > 380 and z < 60) or z < -430 or (x > 60 and z > 60)
        if pf.contains_point((x, z)) and pal and free(x, z, 5) and smp(WA, x, z) < .3: put(f'palm{r.integers(4)}', x, z, r.uniform(0, 6.28), r.uniform(.8, 1.25))
    pts = [(1000 + 9 * k, 1420 + 5 * k) for k in range(80)] + [(-800 + 6 * k, 1980 - 3 * k) for k in range(60)] + [(1700 + 9 * k, 1160 - 9 * k) for k in range(60)] + [(600 + 12 * k, 2820 + 5 * k) for k in range(70)]
    for x, z in pts: x += r.normal() * 40; z += r.normal() * 30; free(x, z, 5) and smp(WA, x, z) < .3 and put(f'palm{r.integers(4)}', x, z, r.uniform(0, 6.28), r.uniform(.8, 1.2))
    for k in range(150): p = wh(r.uniform(-560, 720), r.uniform(-335, -95)); free(*p, 6) and put(f'palm{r.integers(4)}' if r.random() < .5 else f'kia{r.integers(3)}', *p, r.uniform(0, 6.28), r.uniform(.8, 1.2))
    for k in range(9000):
        x, z = r.uniform(-4800, 5200), r.uniform(-3400, 5600); d = float(wn(np.array([[x]]), np.array([[z]]), 700, 18, 6)[0, 0])
        if r.random() < (d - .34) * 2.6 and smp(WA, x, z) < .2 and free(x, z, 9) and not (pf.contains_point((x, z)) or py.contains_point((x, z)) or pk.contains_point((x, z)) or (100 < x < 2300 and 2600 < z < 4700)): put(f'kia{r.integers(3)}', x, z, r.uniform(0, 6.28), (r.uniform(.8, 1.7),) * 3)
    for k in range(700):
        x, z = r.uniform(-9500, -6500), r.uniform(-14500, -11500); q = np.array([x, z]) - W0; uu, vv = q @ WU, q @ WV
        if not (-560 < uu < 1300 and -350 < vv < 800) and smp(WA, x, z) < .2: put(f'kia{r.integers(3)}', x, z, r.uniform(0, 6.28), r.uniform(.8, 1.7))
    A = np.array(R, np.float32); P = PackW(OUT); P.put('set.harbor', A); P.close(); print('set.harbor', len(A), 'trees', len(R) - n0)
if __name__ == '__main__': main()
