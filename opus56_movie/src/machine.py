"""装置全体（物理側）。design.py の寸法から、衝突の相手になる形を並べる。"""
import numpy as np
from design import *
from physlib import World, rot

YL = -4.6                                   # 木琴の段の面（玉の中心の y）
BEAT = 0.25                                 # 8分音符の長さ（秒）
BAR_T, BAR_W, GAP = 1.5, 6.2, .35           # 音板の厚み・奥行き・すき間
NB, PITCH, DROP, TILT = 10, 7.0, .55, -2.2  # 1段の枚数、標準の長さ、1枚ごとの段差、板の傾き（少し登り）
LANES = [dict(dir=+1, z0=86.0), dict(dir=-1, z0=66.0), dict(dir=+1, z0=46.0)]
X_IN = 36.0                                 # 1枚目の板が始まる位置（左右対称）
PAD_L, PAD_TILT, PAD_UP = 10.2, 9.0, .75    # 着地台の長さ・傾き・1枚目の板との段差
X_WALL = 46.6                               # 左右の側板
AX_Y, PLATE_X = -12.2, 24.0                  # 札の軸の奥行き・札の中心
PLATE_W, PLATE_H, PLATE_T = 18.6, 8.6, .7
PAD_X, PADDLE_W, PADDLE_L = 40.6, 5.2, 8.6  # 羽根の位置・幅・長さ
J_PLATE = 800.0
TRAY_X, TRAY_Y = 53.0, -36.0                # 受け皿の半幅・手前のふち
SIDE_Y, SIDE_D, SIDE_Z = -10.2, 17.6, 101.5   # 側板の奥行き方向の中心・奥行き・高さ

def default_adj(): return dict(bars=[[0.0] * NB for _ in range(3)], pad=[PAD_TILT] * 3, dz=[0.0] * 3, trough=3.0)

def lane_bars(k, adj):
    """段ごとの音板: (中心x, 上面z, 長さ)。adj は拍どおりに鳴るように求めた長さの補正。"""
    L = LANES[k]; x = -L['dir'] * X_IN; out = []
    for i in range(NB):
        ln = PITCH + adj['bars'][k][i]; out.append((x + L['dir'] * ln / 2, L['z0'] - i * DROP, ln)); x += L['dir'] * ln
    return out

def add_sides(w):
    """左右の側板（床から輪の下まで）"""
    for nm, sx in (('side_l', -1), ('side_r', 1)): w.box(nm, (sx * (X_WALL + .45), SIDE_Y, SIDE_Z / 2), (.9, SIDE_D, SIDE_Z), e=.28, mu=.28)

def add_first(w, theta):
    a, info = rail_for(theta); w.rail('rail1', a, R_ROLL, CRR)
    w.plane('table', (0, 0, 0), (0, 0, 1), e=.42, mu=.35, crr=.02)
    w.plane('wall', (0, 0, 0), (0, -1, 0), e=.4, mu=.3)
    w.box('lip_f', (0, TRAY_Y - .6, 1.3), (2 * TRAY_X, 1.2, 2.6), e=.3, mu=.3)     # 受け皿のふち
    for nm, sx in (('lip_l', -1), ('lip_r', 1)): w.box(nm, (sx * (TRAY_X - .6), TRAY_Y / 2, 1.3), (1.2, -TRAY_Y, 2.6), e=.3, mu=.3)
    w.torus('hoop', HOOP, (0, 0, 1), HOOP_R, HOOP_RT, e=.55, mu=.2)
    add_sides(w)
    return a, info

def add_trough(w, adj):
    R = rot('y', adj['trough']) @ rot('x', -21.0)     # 右と奥へ下がる受け皿
    w.box('trough', (-40.6, -10.4, 88.6), (12.4, 14.6, 1.0), R=R, e=.12, mu=.55, crr=.02)
    w.box('trough_f', (-40.4, -18.0, 92.7), (13, .8, 4.6), e=.3, mu=.2)
    w.box('trough_r', (-33.9, -12.9, 90.7), (.8, 10.4, 5.6), e=.3, mu=.2)

def add_lane(w, k, adj):
    d = LANES[k]['dir']; z0 = LANES[k]['z0']; bs = lane_bars(k, adj)
    for i, (x, z, ln) in enumerate(bs):
        w.box(f'bar{k}{i}', (x, YL, z - BAR_T / 2), (ln - GAP, BAR_W, BAR_T), R=rot('y', d * TILT), rr=.3, e=.30, mu=.42, crr=.002)
    if k > 0:                                # 着地台（フェルト貼り）
        t = adj['pad'][k]; c = np.cos(np.radians(t)); xin = -d * X_IN
        w.box(f'pad{k}', (xin - d * PAD_L / 2 * c, YL, z0 + PAD_UP + adj['dz'][k] + PAD_L / 2 * np.sin(np.radians(t)) - .5), (PAD_L, BAR_W, 1.0), R=rot('y', d * t), e=.10, mu=.6, crr=.01)
    w.box(f'fence{k}b', (0, YL + 2.2 + .12 + .4, z0 - 1), (2 * X_WALL, .8, 13), rr=.05, e=.1, mu=0)
    xl = -33.4 if k == 0 else -X_WALL         # いちばん上の段の左端は、受け皿から玉が入るので前の囲いを開ける
    w.box(f'fence{k}f', ((xl + X_WALL) / 2, YL - 2.2 - .12 - .4, z0 - 1), (X_WALL - xl, .8, 13), rr=.05, e=.1, mu=0)
    return bs

def lane_end(k, adj): return -LANES[k]['dir'] * X_IN + LANES[k]['dir'] * sum(PITCH + a for a in adj['bars'][k])
def paddle_x(k, adj): return lane_end(k, adj) + LANES[k]['dir'] * 5.4
def plate_z(k): return LANES[k]['z0'] - 8.9

def add_plate(w, k, adj):
    """段の終わりで玉が羽根を踏むと、軸でつながった札が 180° 返る。"""
    d = LANES[k]['dir']; z = plate_z(k); o = (0, AX_Y, z)
    b = w.hinge(f'plate{k}', o, (-1, 0, 0), J_PLATE, c=1100., A2=-17000., lo=0, hi=np.pi, e=.22, dry=1200.)
    w.box(f'paddle{k}', (paddle_x(k, adj), AX_Y + PADDLE_L / 2 + .4, z), (PADDLE_W, PADDLE_L, .5), rr=.15, e=.12, mu=.35, body=b)
    return b

BANG_P = np.array([-3.0, Y_END, 8.6])        # 「！」の棒の回転軸
J_BANG = 18500.0; K_BANG = 1.45e5; BANG_SPAN = (9.0, 29.4)    # 棒の慣性・ぜんまいの強さ・立ったときの下端と上端
def add_final(w, slow=.35, tilt=3.0):
    """着地台 → らせん → 玉が踏み板をたたくと掛け金が外れ、ぜんまいで「！」の棒が起き上がる。"""
    a = build_path2(slow); w.rail('rail2', a, R_ROLL, CRR, catch=.7, span=5.0)
    t = np.radians(tilt); zt = a[0, 3] - R_BALL + .25
    w.box('pad3', (a[0, 1] + 5.6 * np.cos(t) - .2, YL, zt + 5.6 * np.sin(t) - .5), (11.2, BAR_W, 1.0), R=rot('y', -tilt), e=.10, mu=.6, crr=.01)
    w.box('guard3b', (41, YL + 2.2 + .12 + .4, 26), (12, .8, 22), rr=.05, e=.1, mu=0); w.box('guard3f', (41, YL - 2.2 - .12 - .4, 26), (12, .8, 22), rr=.05, e=.1, mu=0)
    # 足もとの台（四角い穴に玉がはまる）と、玉を受け止める2本の柱
    zb = END[2] - R_BALL; H = 1.62
    for nm, c, s in (('b1', (H + 1.6, Y_END), (3.2, 8)), ('b2', (-H - 2.1, Y_END), (4.2, 8)), ('b3', (0, Y_END - H - 1.6), (3.24, 3.2)), ('b4', (0, Y_END + H + 1.6), (3.24, 3.2))):
        w.box('base_' + nm, (c[0], c[1], zb / 2), (s[0], s[1], zb), rr=.12, e=.12, mu=.5, crr=.03)
    for nm, sy in (('p1', -1), ('p2', 1)): w.box('post_' + nm, (-R_BALL - .12 - .45, Y_END + sy * 1.75, zb + 2.4), (.9, 1.3, 4.8), rr=.2, e=.08, mu=.35, crr=.05)
    b = w.hinge('bang', BANG_P, (0, 1, 0), J_BANG, c=2500., k=K_BANG, th0=2.1, lo=0, hi=np.pi / 2, e=.16, dry=900., latched=1, trig=w._id('striker'))
    w.box('striker', (-R_BALL - .02 - .2, Y_END, 5.5), (.4, 1.7, 4.4), rr=.12, e=.08, mu=.2, body=b)
    return a, b

def ball_state(tr): return dict(p0=tr[1:4], v0=tr[8:11], w0=tr[15:18])
