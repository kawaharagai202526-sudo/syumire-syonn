#!/usr/bin/env python3
"""覇者4 架空3将軍 ― 実戦プレイ再現動画ジェネレータ

assets/ の戦闘スクショ（ダメージ表示の瞬間）を「途中の1コマ」として、
その前後（ユニット選択 → スキル発動 → 攻撃 → ダメージ → 行動終了／敵ターン）を
覇者4のゲームの流れに沿ってアニメーションで再現する。

  python3 make_gameplay.py            # hasha4_gameplay.mp4 を書き出す
  python3 make_gameplay.py --preview  # 確認用の静止画シートだけ作る
"""
import math
import os
import random
import subprocess
import sys
import tempfile
import wave
from functools import lru_cache
from multiprocessing import get_context

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_video as mv  # noqa: E402  文字・パネル・効果音の部品を再利用

W, H, FPS = mv.W, mv.H, mv.FPS
HERE = mv.HERE
ASSETS = mv.ASSETS
OUT = os.path.join(HERE, "hasha4_gameplay.mp4")
GOLD, WHITE = mv.GOLD, mv.WHITE
clamp, ease, back_out = mv.clamp, mv.ease, mv.back_out


# =====================================================================
# 素材の下ごしらえ（ダメージ数字・選択枠・飛行機を消した「直前の画面」と、動かす部品）
# =====================================================================
def load(fn):
    return np.asarray(Image.open(os.path.join(ASSETS, fn)).convert("RGB")).astype(np.float32)


def to_img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def dilate(m, r):
    if r <= 0:
        return m
    return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * r + 1))) > 127


def box_mask(shape, box):
    m = np.zeros(shape[:2], bool)
    x0, y0, x1, y1 = box
    m[y0:y1, x0:x1] = True
    return m


def inpaint(img, mask, iters=500):
    """マスク部分をピラミッド初期値＋ヤコビ反復で滑らかに埋める（周辺だけ処理）"""
    ys, xs = np.where(mask)
    y0, y1 = max(0, ys.min() - 24), min(img.shape[0], ys.max() + 25)
    x0, x1 = max(0, xs.min() - 24), min(img.shape[1], xs.max() + 25)
    sub, m = img[y0:y1, x0:x1].copy(), mask[y0:y1, x0:x1]

    def solve(a, mm, init=None, it=iters):
        out = a.copy()
        out[mm] = init[mm] if init is not None else a[~mm].mean(0)
        for _ in range(it):
            p = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
            out[mm] = ((p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)[mm]
        return out

    h, w = m.shape
    small = to_img(np.where(m[..., None], 0, sub)).resize((max(2, w // 4), max(2, h // 4)), Image.BILINEAR)
    ms = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize(small.size, Image.BILINEAR)) > 20
    s = solve(np.asarray(small).astype(np.float32), ms, it=600)
    init = np.asarray(to_img(s).resize((w, h), Image.BILINEAR)).astype(np.float32)
    out = img.copy()
    out[y0:y1, x0:x1] = solve(sub, m, init)
    return out


def add_texture(img, filled, mask, dx, dy, gain=1.0):
    """近くの領域 (dx,dy ずらし) の細かい模様を重ねて、のっぺり感を消す"""
    src = np.roll(np.roll(img, -dy, 0), -dx, 1)
    blur = np.asarray(to_img(src).filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
    out = filled.copy()
    out[mask] += (src - blur)[mask] * gain
    return out


def compose(orig, filled, mask, r=2):
    a = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32)
    a = np.maximum(a / 255, mask.astype(np.float32))[..., None]
    return orig * (1 - a) + filled * a


def red_text(img, box):
    R, G, B = img[..., 0], img[..., 1], img[..., 2]
    return box_mask(img.shape, box) & (R > 140) & (G < 100) & (B < 100) & (R - G > 80)


def white_text(img, box):
    mn, mx = img.min(-1), img.max(-1)
    return box_mask(img.shape, box) & (mn > 195) & (mx - mn < 40)


def bracket_core(img, outer, inset=44, excl_circle=None):
    """黄色い選択枠（面の黄色＋下側のオレンジのふち）"""
    R, G, B = img[..., 0], img[..., 1], img[..., 2]
    x0, y0, x1, y1 = outer
    frame = box_mask(img.shape, outer) & ~box_mask(img.shape, (x0 + inset, y0 + inset, x1 - inset, y1 - inset))
    face = (R > 225) & (G > 200) & (B < 140)
    rim = (R > 195) & (G > 110) & (B < 45) & (R - G > 15)
    m = frame & (face | rim)
    if excl_circle:
        (cx, cy), r = excl_circle
        yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
        m &= (xx - cx) ** 2 + (yy - cy) ** 2 > r * r
    return m


def make_sprite(img, alpha_mask, feather=0.8):
    """元画像から部品を切り出す（RGBA、bbox 左上の座標つき）"""
    a = Image.fromarray((alpha_mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(feather))
    a = np.maximum(np.asarray(a), (alpha_mask * 255).astype(np.uint8))
    ys, xs = np.where(a > 4)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgba = np.dstack([img[y0:y1, x0:x1], a[y0:y1, x0:x1]]).clip(0, 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA"), (int(x0), int(y0))


def find_ring(img, approx, color, rmin=22, rmax=58):
    """国旗バッジまわりの HP リング（色帯）の中心・外径・内径を測る"""
    cx0, cy0 = approx
    R, G, B = img[..., 0], img[..., 1], img[..., 2]
    if color == "red":
        m = (R > 170) & (G < 80) & (B < 80)
    else:
        m = (G > 150) & (G - R > 60) & (B < 190)
    pts = []
    for a in np.linspace(0, 2 * np.pi, 180, endpoint=False):
        last = None
        for r in range(rmin, rmax):
            x, y = int(round(cx0 + r * math.cos(a))), int(round(cy0 + r * math.sin(a)))
            if m[y, x]:
                last = (x, y, r)
        if last:
            pts.append(last)
    rs = np.array([p[2] for p in pts])
    med = np.median(rs)
    P = np.array([(p[0], p[1]) for p in pts if abs(p[2] - med) <= 3], float)
    A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]
    b = (P ** 2).sum(1)
    cx, cy, c = np.linalg.lstsq(A, b, rcond=None)[0]
    r_out = math.sqrt(c + cx * cx + cy * cy)
    inner = []
    for a in np.linspace(0, 2 * np.pi, 120, endpoint=False):
        for r in np.arange(r_out - 1.5, r_out - 18, -0.5):
            x, y = int(round(cx + r * math.cos(a))), int(round(cy + r * math.sin(a)))
            if not m[y, x]:
                inner.append(r)
                break
    r_in = float(np.median(inner)) if inner else r_out - 8
    return (float(cx), float(cy)), r_out + 0.5, r_in + 0.5


# 飛行機（MISS の場面）の輪郭：4倍拡大図 (原点 1400,380) で読み取った座標
PLANE_POLY = [(135, 112), (158, 112), (162, 165), (250, 172), (318, 96), (438, 88), (448, 182), (560, 232), (700, 270),
              (728, 244), (802, 236), (842, 250), (842, 306), (832, 398), (778, 396), (732, 348), (700, 332), (560, 322),
              (424, 312), (398, 402), (348, 510), (238, 512), (192, 472), (168, 332), (150, 304), (94, 304), (78, 294),
              (72, 202), (98, 192), (92, 178), (128, 182), (128, 118)]


def build_assets():
    t = {}
    # --- 川原 vs ウラジオストク
    img = load("map_kawahara_849.jpg")
    num = red_text(img, (1750, 325, 1935, 410))
    brc = bracket_core(img, (1298, 392, 1594, 664), excl_circle=((1440, 590), 60))
    nm, bm = dilate(num, 3), dilate(brc, 4)
    f = add_texture(img, inpaint(img, nm), nm, 0, -80)
    f = inpaint(f, bm, 600)
    t["849"] = dict(
        plate=to_img(compose(img, f, nm | bm)),
        number=make_sprite(img, dilate(num, 2)),
        bracket=make_sprite(img, dilate(brc, 2)),
        rings={"target": find_ring(img, (1802, 607), "red"), "self": find_ring(img, (1395, 615), "green")},
    )
    # --- 川原 済南（敵の航空攻撃 → MISS）
    img = load("map_kawahara_miss.jpg")
    miss = white_text(img, (1500, 530, 1600, 590))
    poly = Image.new("L", (img.shape[1], img.shape[0]), 0)
    ImageDraw.Draw(poly).polygon([(1400 + x / 4, 380 + y / 4) for x, y in PLANE_POLY], fill=255)
    plane = np.asarray(poly) > 127
    mm, pm = dilate(miss, 3), dilate(plane, 4)
    f = inpaint(img, mm)
    f = inpaint(f, pm, 700)
    grain = np.asarray(to_img(np.random.default_rng(3).normal(128, 9, img.shape)).filter(ImageFilter.GaussianBlur(0.8))).astype(np.float32) - 128
    f[pm] += grain[pm]
    # 飛行機の翼に隠れていた国旗バッジ（日本・左右対称）は反対側から映して復元
    (bcx, bcy), br_out, _ = find_ring(img, (1520, 392), "green")
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    fix = pm & ((xx - bcx) ** 2 + (yy - bcy) ** 2 <= (br_out + 4) ** 2)
    mx = np.clip((2 * bcx - xx).round().astype(int), 0, img.shape[1] - 1)
    f[fix] = img[yy[fix], mx[fix]]
    t["miss"] = dict(
        plate=to_img(compose(img, f, mm | pm)),
        number=make_sprite(img, dilate(miss, 2)),
        plane=make_sprite(img, dilate(plane, 1), 0.6),
        rings={},
    )
    # --- 三木 vs 西安
    img = load("map_miki_225.jpg")
    num = white_text(img, (775, 18, 920, 92))
    brc = bracket_core(img, (1252, 596, 1514, 828))
    nm, bm = dilate(num, 4), dilate(brc, 4)
    f = inpaint(img, nm, 500)
    f = inpaint(f, bm, 600)
    t["225"] = dict(
        plate=to_img(compose(img, f, nm | bm)),
        number=make_sprite(img, dilate(num, 2)),
        bracket=make_sprite(img, dilate(brc, 2)),
        rings={"target": find_ring(img, (811, 265), "red")},
    )
    # --- 木村 vs アメリカ潜水艦
    img = load("map_kimura_1014.jpg")
    num = red_text(img, (1520, 320, 1780, 420))
    nm = dilate(num, 3)
    f = add_texture(img, inpaint(img, nm), nm, 0, -120)
    t["1014"] = dict(
        plate=to_img(compose(img, f, nm)),
        number=make_sprite(img, dilate(num, 2)),
        rings={"target": find_ring(img, (1623, 567), "red")},
    )
    # 木村の戦艦用の選択枠：川原の枠の四隅を切り出して、任意サイズに組み直す
    bsp, _ = t["849"]["bracket"]
    hw, hh = bsp.width // 2, bsp.height // 2
    t["corners"] = [bsp.crop((0, 0, hw, hh)), bsp.crop((hw, 0, bsp.width, hh)),
                    bsp.crop((0, hh, hw, bsp.height)), bsp.crop((hw, hh, bsp.width, bsp.height))]
    # スキルのバッジ画像（プロフィール画面のスロットから切り出し、2000px座標）
    icons = {}
    for g, base in (("kawahara", "kawahara_base.jpg"), ("miki", "miki_base.jpg"), ("kimura", "kimura_base.jpg")):
        im = Image.open(os.path.join(ASSETS, base)).convert("RGB")
        s = im.width / 2000
        for slot, cx in ((1, 856), (2, 1100)):
            icons[(g, slot)] = im.crop(tuple(round(v * s) for v in (cx - 120, 718, cx + 120, 868)))
    t["icons"] = icons
    return t


ASSET = None  # build_assets() の結果（親プロセスで作ってからフォークで共有）


def generic_bracket(box):
    """四隅のパーツで任意サイズの選択枠を作る"""
    x0, y0, x1, y1 = box
    w, h = int(x1 - x0), int(y1 - y0)
    tl, tr, bl, br = ASSET["corners"]
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    im.alpha_composite(tl, (0, 0))
    im.alpha_composite(tr, (w - tr.width, 0))
    im.alpha_composite(bl, (0, h - bl.height))
    im.alpha_composite(br, (w - br.width, h - br.height))
    return im, (int(x0), int(y0))


# =====================================================================
# セグメント（1シーン＝1つの戦闘）の定義   時刻は「アクション時間」（静止の前後で連続）
# =====================================================================
SEGMENTS = [
    dict(kind="intro", dur=3.8),
    dict(kind="chapter", g="kawahara", dur=2.2, title="実戦記録 ― ウラジオストク攻略"),
    dict(
        kind="map", key="849", g="kawahara", dur=10.0, freeze=(7.4, 1.2),
        kf=[(0, 1350, 540, 1920, "io"), (1.5, 1350, 540, 1920, "io"), (2.4, 1470, 520, 1000, "io"),
            (4.4, 1470, 520, 1000, "io"), (5.4, 1630, 510, 900, "io"), (7.9, 1650, 505, 860, "lin"),
            (10.0, 1500, 540, 1400, "io")],
        events=[
            dict(type="banner", t=0.25, dur=1.4, title="第90ターン", sub="日本の手番"),
            dict(type="tap", t=2.3, pos=(1440, 525)),
            dict(type="bracket", on=2.36, off=8.6),
            dict(type="ring_glow", key="self", on=2.9, off=4.4, label="体力 50%以下"),
            dict(type="skill", t=3.35, dur=1.9, anchor=(1445, 470), g="kawahara", slot=1, title="立て直し", sub="攻撃力 +35%"),
            dict(type="reticle", key="target", on=4.9, off=6.3),
            dict(type="tap", t=5.85, pos=(1810, 560)),
            dict(type="fire", t=6.3, pos=[(1632, 508)], size=34),
            dict(type="shell", t0=6.32, t1=6.52, a=(1632, 508), b=(1810, 525), arc=0),
            dict(type="explosion", t=6.52, pos=(1812, 528), size=95),
            dict(type="shake", t=6.52, amp=26),
            dict(type="number", t=6.62, rest=7.75, end=8.5, rise=50),
            dict(type="ring", key="target", t0=7.5, t1=8.05, f0=1.0, f1=0.38),
            dict(type="caption", t0=2.45, t1=3.3, text="川原晴仁の戦車部隊を選択"),
            dict(type="caption", t0=3.4, t1=4.8, text="体力が半分以下 → スキル「立て直し」で攻撃力 +35%"),
            dict(type="caption", t0=4.9, t1=6.3, text="目標：ウラジオストクのソ連軍"),
            dict(type="caption", t0=7.5, t1=8.6, text="-849！ 立て直しが乗った大ダメージ"),
            dict(type="caption", t0=8.65, t1=9.9, text="行動終了"),
        ],
        sfx=[(0.25, "banner"), (2.3, "tap"), (2.36, "select"), (3.35, "skill"), (4.9, "lock"), (5.85, "tap"),
             (6.3, "cannon"), (6.52, "boom"), (8.6, "tap")],
    ),
    dict(
        kind="map", key="miss", g="kawahara", dur=6.8, freeze=(4.1, 1.1),
        kf=[(0, 1500, 540, 1920, "io"), (1.2, 1500, 540, 1920, "io"), (2.1, 1600, 545, 1100, "io"),
            (4.1, 1555, 550, 980, "lin"), (6.8, 1540, 560, 1150, "io")],
        events=[
            dict(type="banner", t=0.2, dur=1.4, title="敵のターン", sub="中華民国軍の行動", enemy=True),
            dict(type="plane", t_pass=4.1, speed=300),
            dict(type="bombs", t=2.6, fall=0.55, targets=[(1478, 668), (1622, 612), (1590, 712)]),
            dict(type="explosion", t=3.15, pos=(1478, 668), size=52),
            dict(type="explosion", t=3.19, pos=(1622, 612), size=52),
            dict(type="explosion", t=3.23, pos=(1590, 712), size=52),
            dict(type="shake", t=3.18, amp=10),
            dict(type="number", t=3.22, rest=4.7, end=5.4, rise=0),
            dict(type="skill", t=4.2, dur=1.8, anchor=(1550, 610), g="kawahara", slot=2, title="薄い影", sub="航空攻撃を受けない"),
            dict(type="caption", t0=1.7, t1=3.4, text="敵の航空攻撃！ 狙いは済南の川原部隊"),
            dict(type="caption", t0=4.2, t1=6.7, text="スキル「薄い影」― 航空攻撃は当たらない → MISS"),
        ],
        sfx=[(0.2, "banner_enemy"), (2.5, "plane"), (2.6, "bomb_whistle"), (3.15, "boom_small"), (3.23, "boom_small"),
             (3.22, "miss"), (4.2, "skill")],
    ),
    dict(kind="chapter", g="miki", dur=2.2, title="実戦記録 ― 西安への遠距離攻撃"),
    dict(
        kind="map", key="225", g="miki", dur=10.0, freeze=(7.45, 1.2),
        kf=[(0, 1260, 540, 1920, "io"), (1.5, 1260, 540, 1920, "io"), (2.4, 1390, 650, 960, "io"),
            (3.4, 1390, 640, 960, "io"), (4.5, 1110, 450, 1680, "io"), (5.6, 1110, 450, 1680, "io"),
            (6.45, 870, 230, 1000, "io"), (8.0, 880, 225, 960, "lin"), (10.0, 1150, 460, 1600, "io")],
        events=[
            dict(type="banner", t=0.25, dur=1.4, title="第91ターン", sub="日本の手番"),
            dict(type="tap", t=2.3, pos=(1385, 700)),
            dict(type="bracket", on=2.36, off=8.8),
            dict(type="skill", t=3.0, dur=1.8, anchor=(1390, 640), g="miki", slot=1, title="覇未珍", sub="射程 +3"),
            dict(type="range", t0=3.3, t1=4.4, off=5.9, center=(1385, 700), r=860),
            dict(type="reticle", key="target", on=4.6, off=5.9),
            dict(type="tap", t=5.4, pos=(840, 215)),
            dict(type="fire", t=5.7, pos=[(1352, 655), (1448, 684), (1398, 735)], size=16),
            dict(type="fire", t=5.85, pos=[(1330, 700), (1425, 655)], size=16),
            dict(type="shell", t0=5.75, t1=6.45, a=(1370, 660), b=(830, 205), arc=330),
            dict(type="shell", t0=5.9, t1=6.55, a=(1420, 690), b=(880, 230), arc=300),
            dict(type="explosion", t=6.45, pos=(830, 205), size=60),
            dict(type="explosion", t=6.55, pos=(882, 232), size=55),
            dict(type="shake", t=6.5, amp=16),
            dict(type="number", t=6.58, rest=7.75, end=8.5, rise=40),
            dict(type="ring", key="target", t0=7.5, t1=7.95, f0=1.0, f1=0.8),
            dict(type="caption", t0=2.45, t1=3.0, text="三木蒼大の歩兵部隊を選択"),
            dict(type="caption", t0=3.0, t1=4.6, text="スキル「覇未珍」で射程 +3 → 西安まで届く"),
            dict(type="caption", t0=4.6, t1=5.7, text="目標：西安の中華民国軍"),
            dict(type="caption", t0=7.5, t1=8.8, text="遠距離から -225！"),
            dict(type="caption", t0=8.85, t1=9.9, text="行動終了"),
        ],
        sfx=[(0.25, "banner"), (2.3, "tap"), (2.36, "select"), (3.0, "skill"), (4.6, "lock"), (5.4, "tap"),
             (5.7, "rifle"), (5.75, "mortar"), (5.9, "mortar"), (6.0, "whistle"), (6.45, "boom"), (6.55, "boom_small"),
             (8.8, "tap")],
    ),
    dict(kind="chapter", g="kimura", dur=2.2, title="実戦記録 ― 太平洋の海戦"),
    dict(
        kind="map", key="1014", g="kimura", dur=10.9, freeze=(6.45, 1.2),
        kf=[(0, 1460, 520, 1640, "io"), (1.4, 1460, 520, 1640, "io"), (2.3, 1330, 500, 1000, "io"),
            (3.6, 1330, 500, 1000, "io"), (4.4, 1480, 480, 1000, "io"), (7.3, 1480, 475, 940, "lin"),
            (8.3, 1560, 500, 1050, "io"), (10.9, 1520, 500, 1300, "io")],
        events=[
            dict(type="banner", t=0.25, dur=1.3, title="第90ターン", sub="日本の手番"),
            dict(type="tap", t=2.2, pos=(1300, 492)),
            dict(type="gbracket", on=2.26, off=4.98, box=(1105, 395, 1480, 615)),
            dict(type="reticle", key="target", on=2.9, off=5.0),
            dict(type="skill", t=3.45, dur=1.8, anchor=(1300, 450), g="kimura", slot=2, title="井の中の蛙", sub="水上の敵へ ダメージ+200%"),
            dict(type="tap", t=4.6, pos=(1662, 490)),
            dict(type="fire", t=5.0, pos=[(1212, 478), (1258, 474), (1376, 474)], size=30),
            dict(type="fire", t=5.08, pos=[(1236, 476), (1402, 480)], size=26),
            dict(type="shell", t0=5.02, t1=5.42, a=(1258, 474), b=(1640, 488), arc=90),
            dict(type="shell", t0=5.06, t1=5.48, a=(1376, 474), b=(1690, 492), arc=70),
            dict(type="shell", t0=5.1, t1=5.52, a=(1236, 476), b=(1600, 494), arc=100),
            dict(type="splash", t=5.42, pos=(1600, 500), size=46),
            dict(type="explosion", t=5.46, pos=(1660, 488), size=90),
            dict(type="splash", t=5.52, pos=(1735, 500), size=40),
            dict(type="shake", t=5.46, amp=24),
            dict(type="number", t=5.55, rest=6.9, end=7.7, rise=45),
            dict(type="ring", key="target", t0=6.5, t1=7.1, f0=1.0, f1=0.09),
            dict(type="skill", t=7.1, dur=1.7, anchor=(1662, 440), g="kimura", slot=1, title="毒舌", sub="「鬱」状態を付与"),
            dict(type="status", t=7.5, pos=(1578, 532), text="鬱"),
            dict(type="banner", t=8.5, dur=1.3, title="敵のターン", sub="アメリカ軍の行動", enemy=True),
            dict(type="float_text", t=9.5, dur=1.3, pos=(1662, 430), text="鬱… 動けない！"),
            dict(type="caption", t0=2.35, t1=2.9, text="木村一馬の戦艦を選択"),
            dict(type="caption", t0=2.9, t1=3.45, text="目標：アメリカ潜水艦（水上）"),
            dict(type="caption", t0=3.45, t1=5.0, text="スキル「井の中の蛙」― 水上の敵へのダメージ +200%"),
            dict(type="caption", t0=7.1, t1=8.5, text="スキル「毒舌」― 敵を「鬱」状態に（士気低下）"),
            dict(type="caption", t0=9.5, t1=10.8, text="「鬱」の潜水艦は移動も反撃もできない"),
        ],
        sfx=[(0.25, "banner"), (2.2, "tap"), (2.26, "select"), (2.9, "lock"), (3.45, "skill"), (4.6, "tap"),
             (5.0, "salvo"), (5.42, "splash"), (5.46, "boom"), (5.52, "splash"), (7.1, "skill"), (7.5, "gloom"),
             (8.5, "banner_enemy"), (9.5, "gloom")],
    ),
    dict(kind="ending", dur=4.6),
]

for _s in SEGMENTS:
    if _s.get("freeze"):
        _s["real_dur"] = _s["dur"] + _s["freeze"][1]
    else:
        _s["real_dur"] = _s["dur"]
STARTS = []
_t = 0.0
for _s in SEGMENTS:
    STARTS.append(_t)
    _t += _s["real_dur"]
TOTAL = _t
NFRAMES = round(TOTAL * FPS)


def action_time(seg, lt):
    """静止（実際のスクショの瞬間）の間はアクション時間を止める"""
    if not seg.get("freeze"):
        return lt
    tf, pause = seg["freeze"]
    if lt < tf:
        return lt
    if lt < tf + pause:
        return tf
    return lt - pause


def to_real(seg, ta):
    if not seg.get("freeze"):
        return ta
    tf, pause = seg["freeze"]
    return ta if ta <= tf else ta + pause


# =====================================================================
# 描画
# =====================================================================
class View:
    """スクショ座標 → 画面座標の変換"""

    def __init__(self, x0, y0, w):
        self.x0, self.y0, self.w = x0, y0, w
        self.k = W / w

    def p(self, x, y):
        return (x - self.x0) * self.k, (y - self.y0) * self.k

    def s(self, v):
        return v * self.k


def shake(seg, ta):
    dx = dy = 0.0
    zoom = 1.0
    for ev in seg["events"]:
        if ev["type"] != "shake":
            continue
        dt = ta - ev["t"]
        if 0 <= dt < 0.8:
            a = ev["amp"] * math.exp(-6 * dt)
            dx += a * math.sin(73 * dt)
            dy += a * math.cos(91 * dt) * 0.7
            zoom = min(zoom, 1 - 0.035 * math.exp(-5 * dt))
    return dx, dy, zoom


def camera(seg, ta):
    plate = ASSET[seg["key"]]["plate"]
    cx, cy, w = mv.cam(seg["kf"], ta)
    dx, dy, zoom = shake(seg, ta)
    w = min(w * zoom, plate.width, plate.height * 16 / 9)
    h = w * 9 / 16
    x0 = clamp(cx - w / 2 + dx * w / W, 0, plate.width - w)
    y0 = clamp(cy - h / 2 + dy * w / W, 0, plate.height - h)
    return View(x0, y0, w)


def paste_sprite(frame, sprite, origin, V, scale=1.0, alpha=1.0, offset=(0, 0), anchor=None):
    """スクショ座標の部品を画面に貼る（anchor を中心に scale 倍）"""
    if alpha <= 0.003:
        return
    sw, sh = sprite.width * V.k * scale, sprite.height * V.k * scale
    if anchor is None:
        anchor = (origin[0] + sprite.width / 2, origin[1] + sprite.height / 2)
    ax, ay = V.p(anchor[0] + offset[0], anchor[1] + offset[1])
    rx = (origin[0] - anchor[0]) * V.k * scale
    ry = (origin[1] - anchor[1]) * V.k * scale
    x, y = ax + rx, ay + ry
    if x > W or y > H or x + sw < 0 or y + sh < 0:
        return
    sp = sprite.resize((max(1, round(sw)), max(1, round(sh))), Image.BICUBIC)
    if alpha < 0.998:
        sp.putalpha(sp.getchannel("A").point(lambda v: int(v * alpha)))
    frame.paste(sp, (round(x), round(y)), sp)


def circle(cx, cy, r):
    return (cx - r, cy - r, cx + r, cy + r)


def draw_tap(d, V, pos, dt):
    if not 0 <= dt < 0.55:
        return
    cx, cy = V.p(*pos)
    for k, delay in ((0, 0), (1, 0.12)):
        u = (dt - delay) / 0.4
        if 0 <= u <= 1:
            r = 14 + 70 * ease("out", u)
            d.ellipse(circle(cx, cy, r), outline=(255, 255, 255, int(230 * (1 - u))), width=5)
    if dt < 0.25:
        d.ellipse(circle(cx, cy, 16), fill=(255, 255, 255, int(200 * (1 - dt / 0.25))))


def draw_ring_depletion(d, V, ring, f):
    """HP リング：残りは12時から反時計回り。減った分を暗く塗る"""
    if f >= 0.999:
        return
    (cx, cy), r_out, r_in = ring
    x, y = V.p(cx, cy)
    ro = V.s(r_out)
    width = max(1, round(V.s(r_out - r_in + 0.8)))
    d.arc(circle(x, y, ro), -90, -90 + (1 - f) * 360, fill=(46, 46, 48, 255), width=width)


def draw_reticle(d, V, ring, ta, on, off):
    if not on <= ta < off:
        return
    (cx, cy), r_out, _ = ring
    x, y = V.p(cx, cy - 40)
    u = ease("out", (ta - on) / 0.3)
    pulse = 1 + 0.06 * math.sin((ta - on) * 2 * math.pi * 1.6)
    R = V.s(92) * pulse * (1.6 - 0.6 * u)
    a = int(235 * u * clamp((off - ta) / 0.15))
    rot = (ta - on) * 60
    for k in range(4):
        st = rot + k * 90 + 15
        d.arc(circle(x, y, R), st, st + 60, fill=(255, 60, 45, a), width=max(3, round(V.s(4))))
    for k in range(4):
        ang = math.radians(rot + k * 90 + 45)
        p1 = (x + math.cos(ang) * R * 0.78, y + math.sin(ang) * R * 0.78)
        p2 = (x + math.cos(ang) * R * 1.12, y + math.sin(ang) * R * 1.12)
        d.line((p1, p2), fill=(255, 80, 60, a), width=max(3, round(V.s(4))))


def draw_ring_glow(frame, d, V, ring, ta, on, off, label):
    if not on <= ta < off:
        return
    (cx, cy), r_out, _ = ring
    x, y = V.p(cx, cy)
    u = ease("out", (ta - on) / 0.25) * clamp((off - ta) / 0.2)
    pulse = 0.6 + 0.4 * math.sin((ta - on) * 2 * math.pi * 2)
    for i in range(5):
        d.ellipse(circle(x, y, V.s(r_out) + 4 + i * 4), outline=(255, 90, 70, int(160 * u * pulse / (1 + i))), width=4)
    sp = mv.make_text(label, 40, ((255, 255, 255), (255, 200, 190), (150, 10, 10)), stroke=4)
    mv.paste_c(frame, sp, x - V.s(r_out) - sp.width / 2 + 10, y + V.s(r_out) + 26, alpha=u)


def draw_flash_star(d, cx, cy, R, a, n=8, rot=0.0, col=(255, 250, 200)):
    pts = []
    for i in range(n * 2):
        r = R if i % 2 == 0 else R * 0.38
        ang = math.pi * i / n + rot
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=col + (a,))


def draw_fire(d, V, positions, size, dt):
    if not 0 <= dt < 0.16:
        return
    u = dt / 0.16
    for i, pos in enumerate(positions):
        x, y = V.p(*pos)
        R = V.s(size) * (0.7 + 0.6 * u)
        a = int(255 * (1 - u))
        d.ellipse(circle(x, y, R * 1.3), fill=(255, 200, 80, a // 3))
        draw_flash_star(d, x, y, R, a, rot=i * 0.4)
        d.ellipse(circle(x, y, R * 0.35), fill=(255, 255, 255, a))


def bezier(a, b, arc, u):
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - arc
    x = (1 - u) ** 2 * a[0] + 2 * (1 - u) * u * mx + u * u * b[0]
    y = (1 - u) ** 2 * a[1] + 2 * (1 - u) * u * my + u * u * b[1]
    return x, y


def draw_shell(d, V, ev, ta):
    t0, t1 = ev["t0"], ev["t1"]
    if not t0 <= ta <= t1:
        return
    u = (ta - t0) / (t1 - t0)
    for k in range(7):
        uu = u - k * 0.035
        if uu < 0:
            break
        x, y = V.p(*bezier(ev["a"], ev["b"], ev["arc"], uu))
        r = max(2.5, V.s(5)) * (1 - k * 0.11)
        d.ellipse(circle(x, y, r), fill=(255, 230 - k * 20, 120 - k * 12, int(255 * (1 - k / 7))))


def soft_layer(frame, cx, cy, R, base=(255, 170, 70)):
    """(cx,cy) まわり半径 R の作業レイヤー。描いたあと soft_paste でぼかして貼る"""
    x0, y0 = int(max(0, cx - R)), int(max(0, cy - R))
    x1, y1 = int(min(W, cx + R)), int(min(H, cy + R))
    if x1 <= x0 or y1 <= y0:
        return None
    lay = Image.new("RGBA", (x1 - x0, y1 - y0), base + (0,))
    return lay, ImageDraw.Draw(lay, "RGBA"), x0, y0


def soft_paste(frame, L, blur):
    lay, _, x0, y0 = L
    lay = lay.filter(ImageFilter.GaussianBlur(blur))
    frame.paste(lay, (x0, y0), lay)


def fireball(d, x, y, r, k, a):
    """中心が明るい火の玉（3重の円で疑似グラデーション）"""
    outer = (255, int(150 - 90 * k), int(40 - 30 * k))
    mid = (255, int(205 - 110 * k), int(80 - 60 * k))
    inner = (255, int(250 - 120 * k), int(200 - 160 * k))
    d.ellipse(circle(x, y, r), fill=outer + (int(a * 0.75),))
    d.ellipse(circle(x, y - r * 0.08, r * 0.7), fill=mid + (int(a * 0.9),))
    d.ellipse(circle(x, y - r * 0.12, r * 0.38), fill=inner + (a,))


EXPLOSION_LEN = 0.8


def draw_explosion(frame, V, pos, size, dt, seed):
    if not 0 <= dt < EXPLOSION_LEN:
        return
    cx, cy = V.p(*pos)
    S = V.s(size)
    L = soft_layer(frame, cx, cy, S * 2.4)
    if L is None:
        return
    lay, d, ox, oy = L
    x, y = cx - ox, cy - oy
    rng = random.Random(seed)
    u = dt / EXPLOSION_LEN
    for i in range(9):  # 煙：火の玉のあとに残って、上へ昇りながら消える
        ang = rng.uniform(0, 2 * math.pi)
        dist = S * rng.uniform(0.1, 0.55)
        r = S * rng.uniform(0.25, 0.42) * (0.7 + 0.7 * u)
        a = int(140 * clamp((dt - 0.12) / 0.12) * clamp(1 - u) ** 1.3)
        g = rng.randint(70, 105)
        d.ellipse(circle(x + math.cos(ang) * dist * (0.6 + u), y + math.sin(ang) * dist * 0.5 - S * 0.6 * u, r),
                  fill=(g, g - 6, g - 12, a))
    fire_u = clamp(dt / 0.42)
    if fire_u < 1:  # 火の玉
        for i in range(8):
            ang = rng.uniform(0, 2 * math.pi)
            dist = S * rng.uniform(0.0, 0.45) * ease("out", min(1, dt * 6))
            r = S * rng.uniform(0.25, 0.45) * (0.55 + 0.75 * ease("out", min(1, dt * 7)))
            fireball(d, x + math.cos(ang) * dist, y + math.sin(ang) * dist - S * 0.25 * fire_u, r, fire_u,
                     int(255 * (1 - fire_u) ** 0.8))
    if dt < 0.09:
        d.ellipse(circle(x, y, S * (0.55 + dt * 5)), fill=(255, 255, 240, int(255 * (1 - dt / 0.09))))
    soft_paste(frame, L, max(1.2, S * 0.05))
    d2 = ImageDraw.Draw(frame, "RGBA")
    if dt < 0.3:  # 衝撃波と火花はくっきり
        uu = dt / 0.3
        d2.ellipse(circle(cx, cy, S * (0.35 + 1.4 * ease("out", uu))), outline=(255, 250, 225, int(170 * (1 - uu))),
                   width=max(2, round(S * 0.05)))
        for i in range(14):
            ang = rng.uniform(0, 2 * math.pi)
            r1 = S * (0.35 + 1.5 * uu)
            r0 = r1 * 0.72
            d2.line(((cx + math.cos(ang) * r0, cy + math.sin(ang) * r0), (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)),
                    fill=(255, 225, 130, int(255 * (1 - uu))), width=max(2, round(S * 0.04)))


SPLASH_LEN = 0.8


def draw_splash(frame, V, pos, size, dt, seed):
    if not 0 <= dt < SPLASH_LEN:
        return
    cx, cy = V.p(*pos)
    S = V.s(size)
    L = soft_layer(frame, cx, cy - S * 1.2, S * 3.0, base=(235, 245, 255))
    if L is None:
        return
    lay, d, ox, oy = L
    x, y = cx - ox, cy - oy
    rng = random.Random(seed)
    u = dt / SPLASH_LEN
    hgt = S * 2.3 * math.sin(math.pi * min(1, u * 1.25))
    a = int(235 * (1 - u) ** 0.7)
    for i in range(5):
        offx = (i - 2) * S * 0.22 + rng.uniform(-1, 1) * S * 0.05
        hh = hgt * rng.uniform(0.6, 1.0)
        wd = S * rng.uniform(0.17, 0.27) * (1 + 0.5 * u)
        d.ellipse((x + offx - wd, y - hh, x + offx + wd, y + S * 0.1), fill=(238, 246, 255, a))
    for i in range(12):
        ang = rng.uniform(math.pi * 1.1, math.pi * 1.9)
        sp = S * rng.uniform(1.0, 2.0)
        d.ellipse(circle(x + math.cos(ang) * sp * u, y + math.sin(ang) * sp * u + S * 2.6 * u * u, max(2, S * 0.07)),
                  fill=(255, 255, 255, a))
    d.ellipse((x - S * (0.6 + u), y - S * 0.15, x + S * (0.6 + u), y + S * 0.2), outline=(230, 245, 255, a),
              width=max(2, round(S * 0.06)))
    soft_paste(frame, L, max(1.0, S * 0.035))


def draw_range(d, V, ev, ta):
    if not ev["t0"] <= ta < ev["off"]:
        return
    u = ease("out", (ta - ev["t0"]) / (ev["t1"] - ev["t0"]))
    fade = clamp((ev["off"] - ta) / 0.3)
    x, y = V.p(*ev["center"])
    R = V.s(ev["r"]) * u
    d.ellipse(circle(x, y, R), fill=(120, 220, 255, int(38 * fade)), outline=(190, 245, 255, int(220 * fade)),
              width=max(3, round(V.s(5))))
    d.ellipse(circle(x, y, R * 0.985), outline=(255, 255, 255, int(90 * fade)), width=2)


@lru_cache(maxsize=None)
def skill_sprite(g, slot, title, sub):
    icon = ASSET["icons"][(g, slot)]
    ih = 116
    icon = icon.resize((round(icon.width * ih / icon.height), ih), Image.LANCZOS)
    a = mv.make_text("スキル発動！", 30, WHITE, stroke=3, shadow=False)
    b = mv.make_text(title, 62, GOLD)
    c = mv.make_text(sub, 34, WHITE, stroke=3, shadow=False)
    tw = max(a.width, b.width, c.width)
    pw = icon.width + tw + 50
    ph = max(ih + 28, a.height + b.height + c.height - 14)
    im = mv.panel(pw, ph, 16).copy()
    im.paste(icon, (16, (ph - ih) // 2))
    x = icon.width + 30
    y = (ph - (a.height + b.height + c.height - 18)) // 2
    im.alpha_composite(a, (x, y))
    im.alpha_composite(b, (x, y + a.height - 10))
    im.alpha_composite(c, (x, y + a.height + b.height - 18))
    return im


def draw_skill(frame, d, V, ev, ta):
    dt = ta - ev["t"]
    if not 0 <= dt < ev["dur"]:
        return
    x, y = V.p(*ev["anchor"])
    if dt < 0.6:  # 発動の光
        u = dt / 0.6
        for i in range(16):
            ang = i * math.pi / 8 + dt * 2
            r0, r1 = 30 + 120 * u, 60 + 260 * u
            d.line(((x + math.cos(ang) * r0, y + math.sin(ang) * r0), (x + math.cos(ang) * r1, y + math.sin(ang) * r1)),
                   fill=(255, 225, 120, int(200 * (1 - u))), width=6)
        d.ellipse(circle(x, y, 40 + 200 * u), outline=(255, 240, 170, int(220 * (1 - u))), width=6)
    sp = skill_sprite(ev["g"], ev["slot"], ev["title"], ev["sub"])
    sc = back_out(dt / 0.35)
    al = clamp(dt / 0.12) * clamp((ev["dur"] - dt) / 0.25)
    px = clamp(x, sp.width / 2 + 20, W - sp.width / 2 - 20)
    py = clamp(y - 210 - (1 - al) * 20, sp.height / 2 + 120, H - sp.height / 2 - 160)
    mv.paste_c(frame, sp, px, py, scale=sc, alpha=al)


@lru_cache(maxsize=None)
def status_sprite(text, r):
    im = Image.new("RGBA", (2 * r + 12, 2 * r + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((6, 6, 6 + 2 * r, 6 + 2 * r), fill=(96, 48, 150, 255), outline=(255, 255, 255, 255), width=4)
    t = mv.make_text(text, int(r * 1.25), ((255, 255, 255), (230, 210, 255), (40, 10, 70)), stroke=3, shadow=False)
    im.alpha_composite(t, ((im.width - t.width) // 2, (im.height - t.height) // 2))
    return im


def draw_status(frame, V, ev, ta):
    dt = ta - ev["t"]
    if dt < 0:
        return
    x, y = V.p(*ev["pos"])
    sp = status_sprite(ev["text"], 30)
    bob = math.sin(dt * 3) * 4
    mv.paste_c(frame, sp, x, y + bob, scale=back_out(dt / 0.4) * V.k / 2.0, alpha=clamp(dt / 0.15))


def draw_float_text(frame, V, ev, ta):
    dt = ta - ev["t"]
    if not 0 <= dt < ev["dur"]:
        return
    x, y = V.p(*ev["pos"])
    sp = mv.make_text(ev["text"], 52, ((235, 220, 255), (170, 130, 230), (30, 10, 60)), stroke=5)
    mv.paste_c(frame, sp, x, y - 50 * ease("out", dt / ev["dur"]), scale=back_out(dt / 0.3),
               alpha=clamp(dt / 0.1) * clamp((ev["dur"] - dt) / 0.3))


def draw_bombs(d, V, ev, ta, plane_pos):
    for i, tg in enumerate(ev["targets"]):
        t0 = ev["t"] + i * 0.04
        dt = ta - t0
        if not 0 <= dt <= ev["fall"]:
            continue
        sx, sy = plane_pos(t0)
        sx, sy = sx + 10 + i * 18, sy + 15
        u = dt / ev["fall"]
        x = sx + (tg[0] - sx) * u
        y = sy + (tg[1] - sy) * (u ** 1.6)
        X, Y = V.p(x, y)
        r = V.s(7) * (1 - 0.35 * u)
        d.ellipse((X - r * 0.6, Y - r * 1.3, X + r * 0.6, Y + r * 1.3), fill=(40, 40, 44, 255), outline=(15, 15, 15, 255))


def plane_offset(ev, ta):
    vx, vy = -0.9986, -0.0526  # 機首方向（左、わずかに上）
    s = ev["speed"] * (ta - ev["t_pass"])
    bob = math.sin(ta * 4.0) * 2.0 * (1 if abs(ta - ev["t_pass"]) > 0.05 else 0)
    return vx * s, vy * s + bob


@lru_cache(maxsize=None)
def banner_sprite(title, sub, enemy):
    w, h = W + 40, 150
    ys = np.linspace(0, 1, h)[:, None, None]
    top = np.array([120, 20, 20, 225]) if enemy else np.array([24, 56, 104, 225])
    bot = np.array([60, 6, 8, 235]) if enemy else np.array([8, 20, 46, 235])
    arr = np.broadcast_to(top * (1 - ys) + bot * ys, (h, w, 4)).astype(np.uint8)
    im = Image.fromarray(arr, "RGBA")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 5), fill=(222, 176, 70, 255))
    d.rectangle((0, h - 6, w, h), fill=(222, 176, 70, 255))
    a = mv.make_text(title, 84, GOLD)
    b = mv.make_text(sub, 58, WHITE, stroke=4)
    tw = a.width + b.width + 30
    x = (w - tw) // 2
    im.alpha_composite(a, (x, (h - a.height) // 2))
    im.alpha_composite(b, (x + a.width + 30, (h - b.height) // 2))
    return im


def draw_banner(frame, ev, ta):
    dt = ta - ev["t"]
    if not 0 <= dt < ev["dur"]:
        return
    sp = banner_sprite(ev["title"], ev["sub"], ev.get("enemy", False))
    if dt < 0.3:
        off = (1 - ease("out", dt / 0.3)) * W
    elif dt > ev["dur"] - 0.3:
        off = -ease("in", (dt - ev["dur"] + 0.3) / 0.3) * W
    else:
        off = 0
    frame.paste(sp, (int(-20 + off), 300), sp)


@lru_cache(maxsize=None)
def caption_sprite(text):
    size = 46
    while True:
        t = mv.make_text(text, size, WHITE, stroke=3, shadow=False)
        if t.width < 1700 or size <= 30:
            break
        size -= 2
    im = mv.panel(t.width + 70, t.height + 20, 14).copy()
    im.alpha_composite(t, (35, 10))
    return im


def draw_caption(frame, ev, ta):
    if not ev["t0"] <= ta < ev["t1"]:
        return
    sp = caption_sprite(ev["text"])
    a = clamp((ta - ev["t0"]) / 0.15) * clamp((ev["t1"] - ta) / 0.15)
    mv.paste_c(frame, sp, W / 2, H - 70 - sp.height / 2 + (1 - a) * 20, alpha=a)


@lru_cache(maxsize=None)
def freeze_tag():
    t = mv.make_text("実際のプレイ画面", 46, WHITE, stroke=3, shadow=False)
    dot = 26
    im = Image.new("RGBA", (t.width + dot + 60, t.height + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), 12, fill=(200, 24, 30, 235), outline=(255, 255, 255, 255), width=3)
    d.ellipse((20, (im.height - dot) // 2, 20 + dot, (im.height + dot) // 2), fill=(255, 255, 255, 255))
    im.alpha_composite(t, (dot + 36, 8))
    return im


@lru_cache(maxsize=None)
def tag_sprite(g):
    return mv.tag_sprite(g)


def render_map(seg, lt):
    A = ASSET[seg["key"]]
    ta = action_time(seg, lt)
    V = camera(seg, ta)
    h = V.w * 9 / 16
    frame = A["plate"].resize((W, H), Image.BICUBIC, box=(V.x0, V.y0, V.x0 + V.w, V.y0 + h))
    d = ImageDraw.Draw(frame, "RGBA")
    ev = seg["events"]
    get = lambda typ: [e for e in ev if e["type"] == typ]  # noqa: E731
    # HP リング（減った分）
    for e in get("ring"):
        f = e["f0"] if ta < e["t0"] else (e["f1"] if ta >= e["t1"] else
                                          e["f0"] + (e["f1"] - e["f0"]) * ease("io", (ta - e["t0"]) / (e["t1"] - e["t0"])))
        draw_ring_depletion(d, V, A["rings"][e["key"]], f)
    # 選択枠
    for e in get("bracket") + get("gbracket"):
        if e["on"] <= ta < e["off"]:
            sp, org = A["bracket"] if e["type"] == "bracket" else generic_bracket(e["box"])
            dt = ta - e["on"]
            sc = 1 + 0.35 * (1 - ease("out", dt / 0.22))
            paste_sprite(frame, sp, org, V, scale=sc, alpha=clamp(dt / 0.08))
    # 射程
    for e in get("range"):
        draw_range(d, V, e, ta)
    # 飛行機と爆弾
    for e in get("plane"):
        sp, org = A["plane"]
        ox, oy = plane_offset(e, ta)
        paste_sprite(frame, sp, org, V, offset=(ox, oy))

        def plane_pos(t, e=e, org=org, sp=sp):
            px, py = plane_offset(e, t)
            return org[0] + sp.width * 0.45 + px, org[1] + sp.height * 0.55 + py
        for b in get("bombs"):
            draw_bombs(d, V, b, ta, plane_pos)
    # 照準
    for e in get("reticle"):
        draw_reticle(d, V, A["rings"][e["key"]], ta, e["on"], e["off"])
    for e in get("ring_glow"):
        draw_ring_glow(frame, d, V, A["rings"][e["key"]], ta, e["on"], e["off"], e["label"])
    # 攻撃
    for e in get("shell"):
        draw_shell(d, V, e, ta)
    for i, e in enumerate(get("fire")):
        draw_fire(d, V, e["pos"], e["size"], ta - e["t"])
    for i, e in enumerate(get("splash")):
        draw_splash(frame, V, e["pos"], e["size"], ta - e["t"], 100 + i)
    for i, e in enumerate(get("explosion")):
        draw_explosion(frame, V, e["pos"], e["size"], ta - e["t"], 7 + i)
    # ダメージ数字（スクショから切り出した本物）
    for e in get("number"):
        dt = ta - e["t"]
        if dt >= 0 and ta < e["end"]:
            sp, org = A["number"]
            sc = 1 + 0.55 * (1 - back_out(dt / 0.28)) if dt < 0.28 else 1.0
            if ta < e["rest"]:
                rise, al = 0, clamp(dt / 0.06)
            else:
                u = (ta - e["rest"]) / (e["end"] - e["rest"])
                rise, al = -e["rise"] * ease("out", u), clamp(1 - u * 1.1)
            paste_sprite(frame, sp, org, V, scale=sc, alpha=al, offset=(0, rise))
    for e in get("status"):
        draw_status(frame, V, e, ta)
    for e in get("skill"):
        draw_skill(frame, d, V, e, ta)
    for e in get("float_text"):
        draw_float_text(frame, V, e, ta)
    for e in get("tap"):
        draw_tap(d, V, e["pos"], ta - e["t"])
    # UI
    sp = tag_sprite(seg["g"])
    frame.paste(sp, (36, 34), sp)
    for e in get("banner"):
        draw_banner(frame, e, ta)
    for e in get("caption"):
        draw_caption(frame, e, ta)
    # 実際のスクショの瞬間（静止）
    if seg.get("freeze"):
        tf, pause = seg["freeze"]
        if tf <= lt < tf + pause:
            u = lt - tf
            d2 = ImageDraw.Draw(frame, "RGBA")
            a = int(255 * clamp(u / 0.1) * clamp((tf + pause - lt) / 0.15))
            d2.rectangle((14, 14, W - 15, H - 15), outline=(255, 255, 255, a), width=10)
            tag = freeze_tag()
            mv.paste_c(frame, tag, W - 40 - tag.width / 2, 40 + tag.height / 2, scale=back_out(u / 0.3),
                       alpha=clamp(u / 0.1) * clamp((tf + pause - lt) / 0.15))
            if u < 0.18:
                frame = Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), 0.6 * (1 - u / 0.18))
    # セグメント頭のフラッシュ
    if lt < 0.22:
        frame = Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), 0.45 * (1 - lt / 0.22) ** 1.5)
    return frame


def render_chapter(seg, lt):
    G = mv.GEN[seg["g"]]
    frame = mv.chapter_bg().copy()
    mv.draw_rays(frame, lt)
    p = mv.portrait_sprite(seg["g"], 700)
    u = ease("out", lt / 0.5)
    mv.paste_c(frame, p, 170 + p.width / 2 - (1 - u) * 900, 548)

    def put(sprite, y, delay):
        uu = ease("out", (lt - delay) / 0.45)
        s = mv._fade(sprite, uu) if uu < 1 else sprite
        frame.paste(s, (int(1000 + (1 - uu) * 700), int(y)), s)

    put(mv.make_text(f"{G['rank']}　{G['name']}", 64, WHITE, stroke=4), 280, 0.1)
    put(mv.make_text(seg["title"].split("―")[0].strip(), 92, GOLD), 380, 0.2)
    put(mv.make_text("― " + seg["title"].split("―")[1].strip(), 60, GOLD), 510, 0.3)
    fade = clamp((seg["real_dur"] - lt) / 0.25)
    frame = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), frame, fade)
    return Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), 0.5 * clamp(1 - lt / 0.2) ** 1.5)


def render_intro(seg, lt):
    frame = ASSET["849"]["plate"].resize((W, H), Image.BICUBIC, box=(300 + lt * 40, 0, 300 + lt * 40 + 1920, 1080))
    frame = Image.blend(frame, Image.new("RGB", (W, H), (6, 14, 32)), 0.62).filter(ImageFilter.GaussianBlur(2))
    mv.draw_rays(frame, lt, cx=W / 2, cy=300, alpha=24, speed=5)
    mv.paste_c(frame, mv.make_text("覇者4　架空3将軍", 170, GOLD), W / 2, 190,
               scale=0.7 + 0.3 * back_out((lt - 0.15) / 0.6), alpha=clamp((lt - 0.15) / 0.2))
    mv.paste_c(frame, mv.make_text("― 実戦プレイ再現 ―", 80, WHITE, stroke=5), W / 2, 350, alpha=clamp((lt - 0.6) / 0.3))
    for i, g in enumerate(("kawahara", "miki", "kimura")):
        t0 = 1.3 + 0.35 * i
        if lt >= t0:
            mv.paste_c(frame, mv.portrait_sprite(g, 320, True), 420 + 540 * i, 700,
                       scale=back_out((lt - t0) / 0.45), alpha=clamp((lt - t0) / 0.15))
    fade = clamp((seg["real_dur"] - lt) / 0.3)
    frame = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), frame, fade)
    return Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), 0.6 * clamp(1 - lt / 0.25) ** 1.5)


def render_ending(seg, lt):
    frame = mv.chapter_bg().copy()
    mv.draw_rays(frame, lt + 3, cx=W / 2, cy=520, alpha=40, speed=6)
    mv.paste_c(frame, mv.make_text("覇者4　架空3将軍", 110, GOLD), W / 2, 120, alpha=clamp(lt / 0.3))
    for i, g in enumerate(("kawahara", "miki", "kimura")):
        t0 = 0.3 + 0.3 * i
        if lt >= t0:
            mv.paste_c(frame, mv.portrait_sprite(g, 400, True), 400 + 560 * i, 520,
                       scale=back_out((lt - t0) / 0.45), alpha=clamp((lt - t0) / 0.15))
    mv.paste_c(frame, mv.make_text("実際のプレイ画面の前後を、覇者4の流れに沿って再現", 44, WHITE, stroke=3), W / 2, 880,
               alpha=clamp((lt - 1.3) / 0.4))
    mv.paste_c(frame, mv.make_text("― 完 ―", 84, GOLD), W / 2, 985,
               scale=0.7 + 0.3 * back_out((lt - 1.8) / 0.6), alpha=clamp((lt - 1.8) / 0.3))
    fade = clamp((seg["real_dur"] - lt) / 0.9)
    frame = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), frame, fade)
    return Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), 0.5 * clamp(1 - lt / 0.2) ** 1.5)


RENDER = {"map": render_map, "chapter": render_chapter, "intro": render_intro, "ending": render_ending}


def render_frame(i):
    t = i / FPS
    idx = max(k for k, st in enumerate(STARTS) if st <= t + 1e-9)
    seg = SEGMENTS[idx]
    return RENDER[seg["kind"]](seg, min(t - STARTS[idx], seg["real_dur"] - 1e-3))


# =====================================================================
# 音
# =====================================================================
SR = mv.SR
_rng = np.random.default_rng(11)


def _t(d):
    return np.arange(int(d * SR)) / SR


def sfx_tap():
    t = _t(0.05)
    return np.sin(2 * np.pi * 1900 * t) * np.exp(-t / 0.008) * 0.5


def sfx_select():
    a = mv.pop() * 0.6
    t = _t(0.16)
    b = np.zeros(len(t))
    for i, f in enumerate((880, 1320)):
        s = int(i * 0.06 * SR)
        tt = t[: len(t) - s]
        b[s:] += np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.04) * 0.35
    out = np.zeros(max(len(a), len(b)))
    out[: len(a)] += a
    out[: len(b)] += b
    return out


def sfx_lock():
    t = _t(0.25)
    return (np.sin(2 * np.pi * 660 * t) * (t < 0.08) + np.sin(2 * np.pi * 990 * t) * (t > 0.1)) * np.exp(-t / 0.12) * 0.3


def sfx_cannon():
    t = _t(0.9)
    nz = _rng.standard_normal(len(t))
    crack = np.diff(nz, prepend=0) * np.exp(-t / 0.025) * 0.9
    return mv.boom()[: len(t)] * 0.9 + crack


def sfx_salvo():
    out = np.zeros(int(1.4 * SR))
    for i, dt in enumerate((0.0, 0.07, 0.15)):
        s = sfx_cannon()
        k = int(dt * SR)
        out[k: k + len(s)] += s[: len(out) - k] * (0.8 if i else 1.0)
    return out * 0.8


def sfx_rifle():
    out = np.zeros(int(0.7 * SR))
    for k in range(9):
        st = int(_rng.uniform(0, 0.45) * SR)
        t = _t(0.06)
        burst = np.diff(_rng.standard_normal(len(t) + 1)) * np.exp(-t / 0.01) * 0.6
        out[st: st + len(burst)] += burst
    return out


def sfx_mortar():
    t = _t(0.3)
    f = 60 + 90 * np.exp(-t / 0.04)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09) * 0.8


def sfx_whistle(d=0.55, f0=1500, f1=650):
    t = _t(d)
    f = f0 + (f1 - f0) * (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / d) * 0.18


def sfx_splash():
    t = _t(0.8)
    nz = _rng.standard_normal(len(t))
    lo = np.convolve(nz, np.ones(10) / 10, "same")
    return (lo * 1.8 + np.diff(nz, prepend=0) * 0.25) * np.exp(-t / 0.22) * np.minimum(1, t / 0.01)


def sfx_plane(d=3.6):
    t = _t(d)
    u = t / d
    f = 92 * (1.06 - 0.12 * u)  # ドップラーで少し下がる
    ph = 2 * np.pi * np.cumsum(f) / SR
    eng = sum(np.sin(k * ph) / k for k in range(1, 7)) * (1 + 0.35 * np.sin(2 * np.pi * 24 * t))
    nz = np.convolve(_rng.standard_normal(len(t)), np.ones(30) / 30, "same") * 2
    env = np.exp(-((u - 0.45) / 0.28) ** 2)
    return (eng * 0.35 + nz * 0.3) * env


def sfx_skill():
    d = mv.ding()
    t = _t(0.5)
    sh = np.zeros(len(t))
    for i, f in enumerate((880, 1108.7, 1318.5, 1760)):
        s = int(i * 0.05 * SR)
        tt = t[: len(t) - s]
        sh[s:] += np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.15) * 0.18
    out = np.zeros(max(len(d), len(sh)))
    out[: len(d)] += d
    out[: len(sh)] += sh
    return out


def sfx_shutter():
    out = np.zeros(int(0.18 * SR))
    for st in (0.0, 0.07):
        t = _t(0.04)
        b = np.diff(_rng.standard_normal(len(t) + 1)) * np.exp(-t / 0.006) * 0.7
        k = int(st * SR)
        out[k: k + len(b)] += b
    return out


def sfx_gloom():
    t = _t(0.7)
    f = 300 * np.exp(-t * 1.6) + 90
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 + 0.3 * np.sin(2 * np.pi * 7 * t)) * np.exp(-t / 0.35) * 0.45


SFX = {
    "tap": sfx_tap, "select": sfx_select, "lock": sfx_lock, "cannon": sfx_cannon, "salvo": sfx_salvo,
    "rifle": sfx_rifle, "mortar": sfx_mortar, "whistle": lambda: sfx_whistle(), "bomb_whistle": lambda: sfx_whistle(0.55, 1200, 500),
    "boom": lambda: mv.boom(), "boom_small": lambda: mv.boom() * 0.55, "splash": sfx_splash, "plane": sfx_plane,
    "skill": sfx_skill, "shutter": sfx_shutter, "gloom": sfx_gloom, "miss": mv.miss_fx,
    "banner": lambda: mv.chord_hit([50, 57, 62, 66], 0.6, boom_hit=False) * 0.7,
    "banner_enemy": lambda: mv.chord_hit([45, 52, 57, 60], 0.7, boom_hit=False) * 0.7,
    "whoosh": lambda: mv.whoosh(0.5, True) * 0.6, "pop": mv.pop,
    "stinger_l": lambda: mv.chord_hit([38, 50, 57, 62, 66, 69], 1.6), "stinger_end": lambda: mv.chord_hit([38, 50, 57, 62, 66, 74], 2.4),
}


def build_audio(path):
    n = int((TOTAL + 0.5) * SR)
    bgm = np.zeros(n)
    beat = 60 / mv.BPM
    bar = beat * 4
    t_end = STARTS[-1] + 1.8
    k_s, s_s, h_s = mv.kick(), mv.snare(), mv.hat()
    for b in range(int(t_end / bar) + 1):
        t0 = b * bar
        root, tri = mv.PROG[b % 8]
        for bt in range(4):
            tt = t0 + bt * beat
            if tt >= t_end:
                continue
            mv.add(bgm, tt, k_s if bt in (0, 2) else s_s, 0.8 if bt in (0, 2) else 0.45)
            mv.add(bgm, tt + beat / 2, h_s, 0.4)
            mv.add(bgm, tt, mv.bass_tone(mv.midi(root + (7 if bt % 2 else 0)), beat * 0.85), 0.45)
        for nt in tri:
            mv.add(bgm, t0, mv.pad_tone(mv.midi(nt), bar), 0.14)
        for (bt, d, note) in mv.MELODY[b % 8]:
            if t0 + bt * beat < t_end:
                mv.add(bgm, t0 + bt * beat, mv.brass(mv.midi(note), d * beat * 0.95), 0.2)
    cut = int(t_end * SR)
    bgm[cut:] = 0
    bgm[cut - 3000: cut] *= np.linspace(1, 0, 3000)
    sfx = np.zeros(n)
    events = []
    for seg, st in zip(SEGMENTS, STARTS):
        if seg["kind"] == "map":
            for (ta, name) in seg["sfx"]:
                events.append((st + to_real(seg, ta), name))
            events.append((st, "whoosh"))
            if seg.get("freeze"):
                events.append((st + seg["freeze"][0], "shutter"))
        elif seg["kind"] == "chapter":
            events += [(st, "whoosh"), (st + 0.3, "pop")]
        elif seg["kind"] == "intro":
            events += [(st + 0.15, "stinger_l"), (st + 1.3, "pop"), (st + 1.65, "pop"), (st + 2.0, "pop")]
        elif seg["kind"] == "ending":
            events += [(st, "whoosh"), (st + 0.3, "pop"), (st + 0.6, "pop"), (st + 0.9, "pop"), (st + 1.8, "stinger_end")]
    for t0, name in events:
        mv.add(sfx, t0, SFX[name](), 0.8)
    mix = np.tanh((bgm * 0.6 + sfx) * 1.1)
    spec = np.fft.rfft(mix)
    fr = np.fft.rfftfreq(len(mix), 1 / SR)
    spec *= np.clip((16000 - fr) / 4000, 0, 1)
    mix = np.fft.irfft(spec, len(mix))
    tail = int(0.8 * SR)
    mix[-tail:] *= np.linspace(1, 0, tail)
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.7
    st2 = np.stack([mix, mix], axis=1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((st2 * 32767).astype(np.int16).tobytes())
    return path


# =====================================================================
# 書き出し
# =====================================================================
def render_segment(args):
    k, f0, f1, path = args
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-pix_fmt", "yuv420p", "-g", str(FPS), path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(f0, f1):
        p.stdin.write(render_frame(i).tobytes())
    p.stdin.close()
    p.wait()
    return k


def preview(path, times):
    rows = []
    for seg in SEGMENTS:
        if seg["kind"] != "map":
            continue
        row = []
        for ta in times:
            lt = to_real(seg, min(ta, seg["dur"] - 0.05))
            row.append(render_map(seg, lt).resize((480, 270), Image.LANCZOS))
        rows.append(row)
    sheet = Image.new("RGB", (480 * len(times), 270 * len(rows)))
    for r, row in enumerate(rows):
        for c, im in enumerate(row):
            sheet.paste(im, (c * 480, r * 270))
    sheet.save(path)


def main():
    global ASSET
    ASSET = build_assets()
    if "--preview" in sys.argv:
        out = sys.argv[sys.argv.index("--preview") + 1]
        times = [float(x) for x in sys.argv[sys.argv.index("--preview") + 2].split(",")]
        preview(out, times)
        return
    if "--frames" in sys.argv:  # 指定時刻(秒)の単フレームを書き出す
        out_dir = sys.argv[sys.argv.index("--frames") + 1]
        for ts in sys.argv[sys.argv.index("--frames") + 2].split(","):
            render_frame(round(float(ts) * FPS)).save(os.path.join(out_dir, f"frame_{ts}.png"))
        return
    tmp = tempfile.mkdtemp(prefix="hasha4_gp_")
    nseg = 8
    per = math.ceil(NFRAMES / nseg)
    jobs = [(k, k * per, min(NFRAMES, (k + 1) * per), os.path.join(tmp, f"seg{k}.mp4")) for k in range(nseg) if k * per < NFRAMES]
    print(f"{len(SEGMENTS)} segments, {TOTAL:.1f}s, {NFRAMES} frames", flush=True)
    with get_context("fork").Pool(4) as pool:
        for k in pool.imap_unordered(render_segment, jobs):
            print(f"segment {k} done", flush=True)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for j in jobs:
            f.write(f"file '{j[3]}'\n")
    silent = os.path.join(tmp, "silent.mp4")
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    wav = build_audio(os.path.join(tmp, "audio.wav"))
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-c:v", "copy",
                           "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", "-shortest", OUT])
    print("wrote", OUT)


if __name__ == "__main__":
    main()
