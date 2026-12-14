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
# 時点の切り替え（ナレーションと一致させる）
out.append('■ 時点の切り替え：色分け・前線は1月28日夜の場面（セリフ3）から。上陸地点の朱は「3月1日」の画面の開始から、前線の西への動きはその画面の42%〜終わり、「3日」の画面（日付チップ「3月3日」）では前線は動かさず、5月5日の場面も前線は動かさない。')
open('map_check.txt', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('\n'.join(out))
