"""音符どおりに鳴るように、音板の長さと着地台の傾きを、物理計算を繰り返して逆算する。"""
import json, os, sys, numpy as np, time
import machine as M
from machine import *
from physlib import BUILD
from scipy.optimize import brentq
nrun = 0
def hit(r, name, first=True):
    e = [x for x in r.events(name) if x[2] == name]; return e[0][0] if e else np.nan

def at(r, t): return r.traj[int(np.argmin(np.abs(r.traj[:, 0] - t)))]

def solve(f, lo, hi, n=14):
    """単調に近い f の零点（評価は物理計算1回ずつ）"""
    xs = np.linspace(lo, hi, 9); ys = [f(x) for x in xs]
    best = None
    for a, b, ya, yb in zip(xs, xs[1:], ys, ys[1:]):
        if np.isfinite(ya) and np.isfinite(yb) and ya * yb <= 0 and (best is None or abs(ya) + abs(yb) < best[4]): best = (a, b, ya, yb, abs(ya) + abs(yb))
    if best is None:
        k = int(np.nanargmin(np.abs(ys))); return xs[k], ys[k]
    a, b, ya, yb, _ = best
    for _ in range(n):
        c = a + (b - a) * np.clip(ya / (ya - yb), .1, .9); yc = f(c)
        if not np.isfinite(yc): b = c; continue
        if ya * yc <= 0: b, yb = c, yc
        else: a, ya = c, yc
        if abs(yc) < 2e-4: break
    return c, yc

def main(theta):
    global nrun; adj = default_adj()
    def head(tend=6):
        global nrun; nrun += 1
        w = World(); add_first(w, theta); add_trough(w, adj); add_lane(w, 0, adj); return w.run(R_BALL, M_BALL, tend, rail=0, stop=False)
    def f(x):
        adj['trough'] = x; r = head(4.6); return hit(r, 'bar01') - hit(r, 'bar00') - BEAT
    x, y = solve(f, .5, 6.); adj["trough"] = x; r = head(); t0 = hit(r, 'bar00'); print('trough tilt', round(x, 2), 'err', round(y, 4), 'first bar', round(t0, 3), 'hoop->bar', [(round(e[0], 3), e[2], round(e[5], 1)) for e in r.events() if e[0] < t0 + .01])
    st = at(r, t0 - .02); ts = st[0]; T0 = t0
    for k in range(3):
        def sim(tend, kk=k, plates=True):
            global nrun; nrun += 1
            w = World(); add_lane(w, kk, adj)
            add_sides(w)
            if kk == 0: add_trough(w, adj)
            if plates: add_plate(w, kk, adj)
            if kk < 2: add_lane(w, kk + 1, adj)
            else: w.plane('table', (0, 0, 0), (0, 0, 1), e=.3)
            return w.run(R_BALL, M_BALL, tend, stop=False, **ball_state(st))
        for i in range(NB - 1):
            def f(x):
                adj['bars'][k][i] = x; r = sim(T0 - ts + (i + 1) * BEAT + .35, plates=False); return ts + hit(r, f'bar{k}{i+1}') - (T0 + (i + 1) * BEAT)
            x, y = solve(f, -2.2, 3.0); adj['bars'][k][i] = x
            if not abs(y) < .002: print('  warn bar', k, i, x, y)
        def f(x):                            # 最後の板の長さで、札が返る瞬間を10拍目に合わせる
            adj['bars'][k][NB - 1] = x; r = sim(T0 - ts + 11 * BEAT + .5); return ts + hit(r, f'paddle{k}') - (T0 + 10 * BEAT)
        x, y = solve(f, -2.5, 5.0); adj['bars'][k][NB - 1] = x; e1 = y
        if k < 2:
            def f(x):                        # 着地台の傾きで、次の段の1枚目を12拍目に合わせる
                adj['pad'][k + 1] = x; r = sim(T0 - ts + 12 * BEAT + .8); return ts + hit(r, f'bar{k+1}0') - (T0 + 12 * BEAT)
            x, y = solve(f, 2, 20); adj['pad'][k + 1] = x; r = sim(T0 - ts + 14 * BEAT); T1 = ts + hit(r, f'bar{k+1}0')
            print(f'  pad{k+1} tilt', round(x, 2), 'time err', round(y, 4), 'flip err', round(e1, 4), 'first interval', round(hit(r, f'bar{k+1}1') - hit(r, f'bar{k+1}0'), 3))
        else: r = sim(T0 - ts + 13 * BEAT)
        d = LANES[k]['dir']; print(k, 'bars', np.round(np.array(adj['bars'][k]) + PITCH, 2), 'end x', round(-X_IN * d + d * sum(np.array(adj['bars'][k]) + PITCH), 1), 'flip at beat', round((ts + hit(r, f'paddle{k}') - T0) / BEAT, 2), 'plate', np.degrees(r.traj[-1, 18]).round(1))
        if k < 2: st = at(r, T1 - ts - .02).copy(); st[0] += ts; ts = st[0]; T0 = T1
    # 最後: 着地台の傾き（=転がり出す速さ）で、「！」が立ち切る瞬間を 48 拍目（= 5小節目の頭）に合わせる
    def last(tend):
        global nrun; nrun += 1
        w = World(); add_sides(w); add_lane(w, 2, adj); add_plate(w, 2, adj); add_final(w, adj['slow'], adj['tilt3']); return w.run(R_BALL, M_BALL, tend, stop=False, **ball_state(st))
    def f(x):
        adj['tilt3'] = x; r = last(T0 - ts + 24 * BEAT + 1.2); e = [q for q in r.events('bang') if q[1] == 2]; return ts + e[0][0] - (t0 + 48 * BEAT) if e else np.nan
    adj['slow'] = .35; x, y = solve(f, 1.2, 8.0); adj['tilt3'] = x; r = last(T0 - ts + 24 * BEAT + 3); print('tilt3', round(x, 4), 'err', round(y, 4), [(e[2], e[1], round(float(ts + e[0] - t0), 3), round(float(e[5]), 1)) for e in r.events() if e[2] in ('rail2', 'striker', 'bang', 'paddle2', 'pad3') or e[2].startswith(('post', 'base'))][:24], 'end', r.traj[-1, 1:4].round(2))
    json.dump(dict(theta=theta, adj=adj, t_first=t0, runs=nrun), open(os.path.join(BUILD, 'tuned.json'), 'w'), indent=1); print('sim runs', nrun)
if __name__ == '__main__':
    t = time.time(); main(float(sys.argv[1]) if len(sys.argv) > 1 else 68.0); print('sec', round(time.time() - t, 1))
