#!/usr/bin/env python3
"""地図の史実照合（map.md）：主要地点が各時点でどちらの色になるか／前線の多角形が補間の途中でも自己交差しないか。結果は map_check.txt"""
import math, sys, io
sys.argv = ['x']
import importlib.util
spec = importlib.util.spec_from_file_location('r', 'render.py'); r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)
PLACES = [('閘北', 121.455, 31.285), ('虹口（共同租界内）', 121.505, 31.272), ('江湾', 121.510, 31.325), ('呉淞', 121.490, 31.400),
          ('真茹', 121.400, 31.250), ('南翔', 121.310, 31.290), ('嘉定', 121.250, 31.380), ('七了口（上陸地点）', 121.215, 31.565),
          ('共同租界の中心', 121.46, 31.235)]
STAGES = [('1/28夜〜3/1（前線F0、上陸前）', 0.0, 0.0), ('3/1 上陸直後（朱の上陸地点が最大、前線F0）', 0.0, r.PATCH_R), ('退却の途中（u=0.5）', 0.5, r.PATCH_R), ('3/3ごろ以降（u=1、前線F2）', 1.0, r.PATCH_R)]
out = []
def state(lon, lat, u, pr):
    if r.pip((lon, lat), r.CON_LL): return '灰（共同租界・塗らない）'
    blue, band, patch = r.region_polys(u, pr, 1)
    p = r.M(lon, lat)
    if patch and r.pip(p, patch): return '朱（上陸地点）'
    if band and r.pip(p, band): return '朱'
    if r.pip(p, blue): return '青'
    return '塗らない'
for name, u, pr in STAGES:
    out.append('■ ' + name)
    for nm, lon, lat in PLACES: out.append('  %-16s %s' % (nm, state(lon, lat, u, pr)))
# 前線の自己交差と、F0とF_uの交差
def seg_x(a, b, c, d):
    def o(p, q, s): return (q[0]-p[0])*(s[1]-p[1]) - (q[1]-p[1])*(s[0]-p[0])
    return o(a,b,c)*o(a,b,d) < 0 and o(c,d,a)*o(c,d,b) < 0
def self_x(poly):
    n = len(poly); c = 0
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1: continue
            if seg_x(poly[i], poly[(i+1) % n], poly[j], poly[(j+1) % n]): c += 1
    return c
bad = 0
for k in range(0, 101):
    u = k / 100
    blue, band, patch = r.region_polys(u, r.PATCH_R, 1)
    bad += self_x(blue) + (self_x(band) if band else 0)
out.append('■ 前線・領域の多角形の自己交差（u=0〜1を101段階）：%d 件' % bad)
# 前線F_uがF0より常に西（band が正しい向き）
ok = all(r.front_lon(u / 20, lat) <= r.front_lon(0.0, lat) + 1e-9 for u in range(21) for lat in (31.26, 31.30, 31.34, 31.38, 31.42))
out.append('■ 前線はF0より西にだけ動く（帯が反転しない）：%s' % ('OK' if ok else 'NG'))
# 黄浦江の西岸／東岸（虹口・江湾・呉淞は西岸にあること）
def river_lon(lat):
    pts = r.HUANGPU_LL; best = None
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if (y1 - lat) * (y2 - lat) <= 0 and y1 != y2: best = x1 + (x2 - x1) * (lat - y1) / (y2 - y1)
    return best
out.append('■ 黄浦江の下流（北上して虹口の東で東へ曲がり、呉淞で長江に出る）に対する位置')
allok = True
for nm, lon, lat in (('虹口', 121.505, 31.272), ('江湾', 121.510, 31.325), ('呉淞', 121.490, 31.400)):
    rl = river_lon(lat); west = lon < rl; allok &= west
    out.append('  %-4s 経度%.3f／川の経度%.3f → %s岸（余裕 %.1fkm）' % (nm, lon, rl, '西' if west else '東', (rl - lon) * 95))
out.append('  → 虹口・江湾・呉淞が西岸：%s' % ('OK' if allok else 'NG'))
out.append('  共同租界の東端（CON_LL）が川の西側：%s' % ('OK' if all(p[0] < river_lon(p[1]) for p in r.CON_LL if p[1] > 31.25) else 'NG'))
out.append('  上海派遣軍・陸戦隊のアイコンが租界内（川の上でない）：%s' % ('OK' if r.pip(r.SHPA_LL, r.CON_LL) and r.pip(r.MARINE_LL, r.CON_LL) else 'NG'))
# 江湾・呉淞の各時点の前線側
out.append('■ 江湾・呉淞の前線側（前線は経度、東＝前線の東側）。前線の線は、F0から動いた部分と閘北付近（緯度31.305以南）だけ描く')
for name, u, pr in STAGES:
    for nm, lon, lat in (('江湾', 121.510, 31.325), ('呉淞', 121.490, 31.400)):
        fl = r.front_lon(u, lat)
        drawn = (lat <= 31.305) or (u > 0 and fl < r.front_lon(0.0, lat) - 0.006)
        out.append('  %s／%s：前線の経度%.3f → %s側、その地点の前線の線は%s、色は%s' % (name[:12], nm, fl, '東' if lon > fl else '西', '描く' if drawn else '描かない', state(lon, lat, u, pr)))
# 第11師団のアイコン（七了口から動く）が常に朱の範囲にあり、嘉定・南翔の点に乗らないこと
bad = 0; mn = 99
for k in range(0, 101):
    u = k / 100; lon, lat = r.jp11_ll(u)
    blue, band, patch = r.region_polys(u, r.PATCH_R, 1); p = r.M(lon, lat)
    inred = (patch and r.pip(p, patch)) or (band and r.pip(p, band))
    dj = math.hypot((lon - 121.25) * 95, (lat - 31.38) * 111); dn = math.hypot((lon - 121.31) * 95, (lat - 31.29) * 111)
    if u > 0.4: mn = min(mn, dj, dn)
    if not inred or (u > 0.4 and (dj < 6.5 or dn < 5)): bad += 1
out.append('■ 第11師団のアイコン（u=0〜1の101段階）が朱の範囲の中にあり、嘉定の点から6.5km・南翔の点から5km以上離れる：違反 %d 件（最小の距離 %.1fkm）' % (bad, mn))
out.append('■ 虹口の文字（点の下）・名札（点の下に置き、引き出し線で虹口の点を指す）は黄浦江の西側（川の経度 %.3f／虹口の点 121.505／名札の中心はその西〜真下）' % river_lon(31.272))
# 上陸地点の朱の範囲が、前線F_uより西（青の側）に出ないこと（前線が通り過ぎた後：u=0.95〜1。辺の上も20点ずつ調べる）
def patch_overshoot(u, clip=True):
    blue, band, patch = r.region_polys(u, r.PATCH_R, 1); mx = 0.0; cx, cy = r.M(*r.QILIKOU)
    if not clip: patch = [(cx + r.PATCH_R * math.cos(a / 60 * 2 * math.pi), cy + r.PATCH_R * math.sin(a / 60 * 2 * math.pi)) for a in range(60)]
    for i in range(len(patch)):
        a, b = patch[i], patch[(i + 1) % len(patch)]
        for k in range(21):
            x = a[0] + (b[0] - a[0]) * k / 20; y = a[1] + (b[1] - a[1]) * k / 20
            fl = r.front_lon(u, 31.2 + y / r.K)
            if fl is not None: mx = max(mx, (r.M(fl, 31.2)[0] - x) / r.K * 95)       # 前線より西に出た距離（km）
    return mx
ov = {k: patch_overshoot(k / 100) for k in range(95, 101)}
out.append('■ 上陸地点の朱の範囲が前線の外（西側）に出る最大の距離（u=0.95〜1.00）：%s km → %s' % (' / '.join('%.2f' % v for v in ov.values()), 'OK（0.2km以下＝画面で数px以下）' if max(ov.values()) < 0.2 else 'NG'))
out.append('  （参考）切り取りなしでは u=1 で %.1f km（画面で約15px）出る。u=0.7から前線の東側へ切り取り、u=1で完全に東側。七了口の文字は点の右下（朱の側）に置き、前線が文字の上を通る u=0.3〜0.93 の間は文字を出さない。' % patch_overshoot(1.0, False))
# 時点の切り替え（ナレーションと一致させる）
out.append('■ 時点の切り替え：色分け・前線は1月28日夜の場面（セリフ3）から。上陸地点の朱は「3月1日」の画面の開始から、前線の西への動きはその画面の42%〜終わり、「3日」の画面（日付チップ「3月3日」）では前線は動かさず、5月5日の場面も前線は動かさない。')
open('map_check.txt', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('\n'.join(out))
