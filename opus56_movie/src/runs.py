"""本番で使う計算をまとめて走らせて保存する。
  A   … 転がりを忘れた計算で決めた角度（最初の失敗）
  sweep … 25°〜85° を 0.5° きざみで 121 通り
  B   … 直した角度で、「？」から「！」まで一続き"""
import json, os, sys, numpy as np, time
from concurrent.futures import ThreadPoolExecutor
from machine import *
from physlib import BUILD
J = json.load(open(BUILD + '/tuned.json')); adj = J['adj']; TH_B = J['theta']

def naive_angle():
    """「玉は滑る点」とみなした計算: 落差ぶんの速さで飛び出すとして、輪に届く角度を解く。"""
    from scipy.optimize import brentq
    a, info = rail_for(80.); j = int(info['s_jump0'] / .02); ang = np.degrees(np.arctan2(a[j:, 6], -a[j:, 4]))
    def miss(th):
        i = j + int(np.argmin(abs(ang - th))); p = a[i, 1:4]; T = a[i, 4:7]; v = T * np.sqrt(2 * G * (START[2] - p[2]))
        dz = p[2] - HOOP[2]; t = (v[2] + np.sqrt(v[2] ** 2 + 2 * G * dz)) / G; return -(p[0] + v[0] * t - HOOP[0])
    xs = np.arange(60, 79.5, .25); ys = np.array([miss(x) for x in xs]); k = [i for i in range(len(xs) - 1) if ys[i] * ys[i + 1] <= 0][-1]
    th = brentq(lambda q: np.interp(q, xs, ys), xs[k], xs[k + 1]); i = j + int(np.argmin(abs(ang - th))); return th, float(np.sqrt(2 * G * (START[2] - a[i, 3])))

def world(theta, full=False):
    w = World(); add_first(w, theta); add_trough(w, adj)
    for k in range(3): add_lane(w, k, adj)
    for k in range(3): add_plate(w, k, adj)
    add_final(w, adj['slow'], adj['tilt3']); return w

def outcome(r):
    """輪の高さを下向きに通ったときの、輪の中心からのずれ（cm、右がプラス）と、輪に触れたか"""
    t = r.traj; z = t[:, 3]; x = t[:, 1]; y = t[:, 2]; i0 = int(np.argmax(t[:, 13] < 0)); off = np.nan
    for i in range(i0, len(t) - 1):
        if z[i] >= HOOP[2] > z[i + 1]: off = x[i] - HOOP[0]; dy = y[i] - HOOP[1]; break
    hit = any(e[2] == 'hoop' for e in r.events()); inside = np.isfinite(off) and np.hypot(off, dy) < HOOP_R - .3
    trough = any(e[2] == 'trough' for e in r.events()); return off, hit, bool(inside and trough)

if __name__ == '__main__':
    t = time.time(); th, vn = naive_angle(); print('naive', round(th, 2), 'v assumed', round(vn, 1))
    wa = world(th); ra = wa.run(R_BALL, M_BALL, 9., rail=0, stop=True); off, hit, ok = outcome(ra); i = int(np.argmax(ra.traj[:, 13] < 0))
    print('A: real v', np.linalg.norm(ra.traj[i, 8:11]).round(1), 'off', round(off, 2), hit, ok, 'end', ra.traj[-1, :4].round(2)); print([(round(e[0], 3), e[2], round(e[5])) for e in ra.events()][:40])
    angs = np.arange(25, 85.01, .5)
    def one(a):
        r = world(a).run(R_BALL, M_BALL, 5.2, rail=0, stop=False, hz=240); return r.traj[:, [0, 1, 2, 3, 4, 5, 6, 7, 13]].astype(np.float32), outcome(r)
    with ThreadPoolExecutor(4) as ex: res = list(ex.map(one, angs))
    n = min(len(q[0]) for q in res); sw = np.stack([q[0][:n] for q in res]); offs = np.array([q[1][0] for q in res]); hits = np.array([q[1][1] for q in res]); oks = np.array([q[1][2] for q in res])
    print('ok angles', [(float(a), 'touch' if h else 'clean', round(float(o), 1)) for a, h, o, k in zip(angs, hits, offs, oks) if k])
    wb = world(TH_B); rb = wb.run(R_BALL, M_BALL, 24., rail=0, stop=True); print('B end', rb.traj[-1, :4], 'touch hoop', any(e[2] == 'hoop' for e in rb.events()))
    ev = lambda r: np.array(r.ev); names = lambda w: np.array([[str(v), k] for k, v in w.names.items()])
    np.savez(BUILD + '/runs.npz', A=ra.traj, Aev=ev(ra), B=rb.traj, Bev=ev(rb), names=names(wb), namesA=names(wa), sw=sw, swang=angs, swoff=offs, swhit=hits, swok=oks, thA=th, thB=TH_B, vA=vn, t_first=J['t_first'], offA=off, runs=J['runs'] + 123)
    print('sec', round(time.time() - t, 1), sw.shape)
