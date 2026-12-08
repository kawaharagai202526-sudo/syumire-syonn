#!/usr/bin/env python3
"""覇者4（World Conqueror 4）架空3将軍 コラ動画ジェネレータ

assets/ のスクリーンショットから 1920x1080 / 30fps の動画を作る。
  python3 make_video.py            # 動画を書き出す (hasha4_fictional_generals.mp4)
  python3 make_video.py --preview  # 各シーンの静止画コンタクトシートだけ作る
"""
import math
import os
import subprocess
import sys
import tempfile
import wave
from functools import lru_cache
from multiprocessing import get_context

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS = 1920, 1080, 30
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
OUT = os.path.join(HERE, "hasha4_fictional_generals.mp4")
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"

GOLD = ((255, 246, 176), (240, 152, 22), (74, 32, 0))  # 上, 下, 縁取り
WHITE = ((255, 255, 255), (222, 236, 255), (8, 24, 52))
RED = ((255, 120, 100), (210, 20, 20), (255, 255, 255))

# ---------------------------------------------------------------- 素材データ
# 画面を 2000px 幅に正規化した座標系 ('p') と、マップ画像のピクセル座標系 ('m') で扱う
GEN = {
    "kawahara": dict(name="川原晴仁", rank="大将", hp=195, branch="戦車", base="kawahara_base.jpg",
                     hl=(862, 298, 1342, 396), no="第一将軍"),
    "miki": dict(name="三木蒼大", rank="少将", hp=145, branch="歩兵", base="miki_base.jpg",
                 hl=(864, 120, 1338, 230), no="第二将軍"),
    "kimura": dict(name="木村一馬", rank="元帥", hp=205, branch="海軍", base="kimura_base.jpg",
                   hl=(1492, 296, 1980, 398), no="第三将軍"),
}
PORTRAIT_BOX = (10, 95, 700, 842)  # 将軍ポートレート枠 (2000px 座標)
SLOT = {1: (745, 722, 968, 868), 2: (990, 722, 1213, 868), 3: (1235, 722, 1458, 868)}


def S(sec):
    return round(sec * FPS)


# ---------------------------------------------------------------- シーン定義
def build_scenes():
    sc = []

    def add(**kw):
        kw.setdefault("sfx", [])
        kw.setdefault("events", [])
        sc.append(kw)

    # --- イントロ
    add(kind="intro", dur=4.6, src="dark:map_kawahara_miss.jpg",
        kf=[(0, 1260, 540, 1920, "io"), (4.6, 1500, 520, 1500, "lin")],
        sfx=[(0.15, "stinger_l"), (2.0, "pop"), (2.5, "pop"), (3.0, "pop")])

    def chapter(g):
        add(kind="chapter", g=g, dur=2.7, sfx=[(0.0, "whoosh"), (0.35, "stinger_s")])
        G = GEN[g]
        add(kind="shot", g=g, dur=2.4, src=G["base"],
            kf=[(0, 1000, 588, 2000, "io"), (2.4, 1075 if g == "kimura" else 1000, 520, 1850, "io")],
            hl=dict(box=G["hl"], t=0.8),
            cap=(f"得意兵科：{G['branch']}　★★★★★★", f"{G['rank']}　{G['name']}　／　体力 {G['hp']}%"),
            sfx=[(0.0, "whoosh"), (0.8, "ding")], tag=False)

    def skill(g, src, slot, title, sub, win, dur):
        cx, cy, w = win
        add(kind="shot", g=g, dur=dur, src=src,
            kf=[(0, 1000, 588, 2000, "io"), (1.1, cx, cy, w, "out"), (dur, cx, cy - 6, w * 0.95, "lin")],
            hl=dict(box=SLOT[slot], t=0.9), cap=(title, sub),
            sfx=[(0.0, "whoosh"), (0.9, "ding")], tag=True)

    def mapshot(g, src, kf, title, sub, dur, t_hit, kind_hit, burst=None, flash=(255, 255, 255)):
        ev = [("shake", t_hit, 30 if kind_hit == "boom" else 12), ("flash", t_hit, 0.55, 0.3, flash)]
        if burst:
            ev.append(("burst", t_hit, burst))
        add(kind="shot", g=g, dur=dur, src=src, kf=kf, cap=(title, sub), events=ev,
            sfx=[(0.0, "whoosh"), (t_hit, kind_hit)], tag=True)

    # --- 川原晴仁（大将）
    chapter("kawahara")
    skill("kawahara", "kawahara_skill_usui_kage.jpg", 2, "スキル「薄い影」",
          "被ダメージを20%軽減し、航空攻撃を受けない", (1100, 731, 1250), 3.0)
    mapshot("kawahara", "map_kawahara_miss.jpg",
            [(0, 1260, 540, 1920, "io"), (1.4, 1560, 560, 900, "out"), (2.8, 1560, 550, 840, "lin")],
            "航空攻撃？　MISS！", "薄い影 発動中 ― 空からの攻撃は届かない", 2.8, 1.35, "miss")
    skill("kawahara", "kawahara_skill_tatenaoshi.jpg", 1, "スキル「立て直し」",
          "体力が半分以下で攻撃力+35%、自身と周囲1マスの友軍を毎ターン15%回復（5ターン）",
          (860, 715, 1300), 3.4)
    mapshot("kawahara", "map_kawahara_849.jpg",
            [(0, 1260, 540, 1920, "io"), (1.5, 1640, 500, 820, "out"), (2.9, 1660, 490, 760, "lin")],
            "戦車隊、突撃！　-849", "敵陣ウラジオストクに大ダメージ", 2.9, 1.45, "boom", burst=(1840, 365))

    # --- 三木蒼大（少将）
    chapter("miki")
    skill("miki", "miki_skill_chotairyoku.jpg", 2, "スキル「超体力」",
          "部隊の体力+150%、移動力+5、敵部隊を撃破すると100%で再行動", (1100, 731, 1250), 3.4)
    skill("miki", "miki_skill_hamichin.jpg", 1, "スキル「覇未珍」",
          "部隊の射程+3、防御力-1", (860, 781, 1250), 2.8)
    mapshot("miki", "map_miki_225.jpg",
            [(0, 1260, 540, 1920, "io"), (1.0, 1390, 600, 900, "out"), (2.0, 1000, 220, 900, "io"),
             (2.9, 900, 190, 780, "lin")],
            "歩兵部隊、前進！　-225", "華北戦線にて", 2.9, 1.95, "boom", burst=(847, 53))

    # --- 木村一馬（元帥）
    chapter("kimura")
    skill("kimura", "kimura_skill_dokuzetsu.jpg", 1, "スキル「毒舌」",
          "攻撃後、100%で「鬱」状態を付与（1ターン）／士気2段階低下、移動・反撃不能に",
          (850, 676, 1400), 3.6)
    skill("kimura", "kimura_skill_idonaka.jpg", 2, "スキル「井の中の蛙」",
          "攻撃対象が自領土内、または水上にいる場合、与ダメージ+200%", (1100, 684, 1400), 3.4)
    mapshot("kimura", "map_kimura_1014.jpg",
            [(0, 1260, 540, 1920, "io"), (1.5, 1500, 500, 880, "out"), (3.0, 1500, 490, 800, "lin")],
            "戦艦、砲撃！　-1014", "水上の敵に「井の中の蛙」発動", 3.0, 1.45, "boom", burst=(1648, 368))

    # --- エンディング
    add(kind="ending", dur=5.2, sfx=[(0.0, "whoosh"), (0.7, "pop"), (1.1, "pop"), (1.5, "pop"), (2.2, "stinger_end")])
    return sc


SCENES = build_scenes()
STARTS = []
_t = 0.0
for _s in SCENES:
    STARTS.append(_t)
    _t += _s["dur"]
TOTAL = _t
NFRAMES = S(TOTAL)


# ---------------------------------------------------------------- 画像・テキスト部品
@lru_cache(maxsize=None)
def font(size):
    return ImageFont.truetype(FONT, size)


class Src:
    def __init__(self, img, space_w, space_h, scale):
        self.img, self.sw, self.sh, self.scale = img, space_w, space_h, scale


_SRC = {}


def get_src(name):
    if name in _SRC:
        return _SRC[name]
    dark = name.startswith("dark:")
    fn = name[5:] if dark else name
    img = Image.open(os.path.join(ASSETS, fn)).convert("RGB")
    if dark:
        img = ImageEnhance.Brightness(img).enhance(0.42).filter(ImageFilter.GaussianBlur(2.5))
    if img.width > 3000:  # プロフィール画面 → 2000px 座標
        s = Src(img, 2000, img.height * 2000 / img.width, img.width / 2000)
    else:  # マップ
        s = Src(img, img.width, img.height, 1.0)
    _SRC[name] = s
    return s


@lru_cache(maxsize=None)
def make_text(text, size, colors=GOLD, stroke=None, shadow=True):
    top, bot, edge = colors
    stroke = max(2, size // 14) if stroke is None else stroke
    f = font(size)
    l, t, r, b = f.getbbox(text, stroke_width=stroke)
    pad = 16
    w, h = r - l + 2 * pad, b - t + 2 * pad
    ox, oy = pad - l, pad - t
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sh).text((ox + 3, oy + 5), text, font=f, fill=255, stroke_width=stroke)
        sh = sh.filter(ImageFilter.GaussianBlur(5)).point(lambda v: int(v * 0.75))
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        layer.putalpha(sh)
        base = Image.alpha_composite(base, layer)
    st = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(st).text((ox, oy), text, font=f, fill=edge + (255,), stroke_width=stroke, stroke_fill=edge + (255,))
    base = Image.alpha_composite(base, st)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((ox, oy), text, font=f, fill=255)
    ys = np.linspace(0, 1, h)[:, None, None]
    grad = (np.array(top)[None, None, :] * (1 - ys) + np.array(bot)[None, None, :] * ys)
    grad = np.broadcast_to(grad, (h, w, 3)).astype(np.uint8)
    fill = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fill.paste(Image.fromarray(grad, "RGB"), (0, 0), mask)
    return Image.alpha_composite(base, fill)


@lru_cache(maxsize=None)
def panel(w, h, radius=18):
    ys = np.linspace(0, 1, h)[:, None, None]
    top, bot = np.array([30, 66, 112, 226]), np.array([8, 22, 48, 238])
    arr = np.broadcast_to(top * (1 - ys) + bot * ys, (h, w, 4)).astype(np.uint8)
    im = Image.fromarray(arr, "RGBA")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius, outline=(214, 170, 70, 255), width=4)
    d.rounded_rectangle((7, 7, w - 8, h - 8), max(2, radius - 6), outline=(255, 236, 160, 110), width=1)
    return im


@lru_cache(maxsize=None)
def lower_sprite(title, sub):
    tt = make_text(title, 76, GOLD)
    size = 42
    while True:
        st = make_text(sub, size, WHITE, stroke=3, shadow=False)
        if st.width <= 1640 or size <= 26:
            break
        size -= 2
    pw, ph = max(tt.width, st.width) + 110, tt.height + st.height + 34
    im = panel(pw, ph).copy()
    im.alpha_composite(tt, ((pw - tt.width) // 2, 8))
    im.alpha_composite(st, ((pw - st.width) // 2, 8 + tt.height + 2))
    return im


@lru_cache(maxsize=None)
def tag_sprite(g):
    G = GEN[g]
    a = make_text(G["rank"], 40, GOLD)
    b = make_text(G["name"], 56, WHITE, stroke=4)
    pw, ph = a.width + b.width + 56, max(a.height, b.height) + 22
    im = panel(pw, ph, 14).copy()
    im.alpha_composite(a, (22, (ph - a.height) // 2))
    im.alpha_composite(b, (22 + a.width + 4, (ph - b.height) // 2))
    return im


@lru_cache(maxsize=None)
def portrait_sprite(g, h, label=False):
    G = GEN[g]
    s = get_src(G["base"])
    box = tuple(v * s.scale for v in PORTRAIT_BOX)
    w = round(h * (PORTRAIT_BOX[2] - PORTRAIT_BOX[0]) / (PORTRAIT_BOX[3] - PORTRAIT_BOX[1]))
    crop = s.img.crop(tuple(round(v) for v in box)).resize((w, h), Image.LANCZOS)
    bar = round(w * 0.2) if label else 0
    bd = max(4, h // 90)
    im = Image.new("RGBA", (w + 2 * bd, h + 2 * bd + bar), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, im.width - 1, im.height - 1), fill=(222, 176, 70, 255))
    d.rectangle((bd // 2, bd // 2, im.width - 1 - bd // 2, im.height - 1 - bd // 2), outline=(255, 238, 170, 255), width=max(1, bd // 3))
    im.paste(crop, (bd, bd))
    if label:
        bar_img = panel(w, bar, 4)
        im.paste(bar_img, (bd, bd + h), bar_img)
        a = make_text(G["rank"], round(w * 0.075), GOLD)
        b = make_text(G["name"], round(w * 0.1), WHITE, stroke=3, shadow=False)
        tw = a.width + b.width + 4
        x0 = bd + (w - tw) // 2
        im.alpha_composite(a, (x0, bd + h + (bar - a.height) // 2))
        im.alpha_composite(b, (x0 + a.width + 4, bd + h + (bar - b.height) // 2))
    shadow = Image.new("RGBA", (im.width + 80, im.height + 80), (0, 0, 0, 0))
    sm = Image.new("L", shadow.size, 0)
    ImageDraw.Draw(sm).rectangle((40, 48, 40 + im.width, 48 + im.height), fill=170)
    shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(14)))
    shadow.alpha_composite(im, (40, 40))
    return shadow


@lru_cache(maxsize=None)
def chapter_bg():
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W * 0.42) / (W * 0.75)) ** 2 + ((yy - H * 0.5) / (H * 0.9)) ** 2)
    d = np.clip(d, 0, 1)[..., None]
    c0, c1 = np.array([44, 98, 168]), np.array([5, 13, 30])
    return Image.fromarray((c0 * (1 - d) + c1 * d).astype(np.uint8), "RGB")


def draw_rays(frame, t, cx=W * 0.42, cy=H * 0.5, alpha=46, n=18, speed=7.0):
    ray = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(ray)
    step = 360 / n
    R = 2600
    for k in range(n):
        a0 = math.radians(k * step + t * speed)
        a1 = math.radians(k * step + step * 0.5 + t * speed)
        d.polygon([(cx, cy), (cx + R * math.cos(a0), cy + R * math.sin(a0)),
                   (cx + R * math.cos(a1), cy + R * math.sin(a1))], fill=alpha)
    frame.paste(Image.new("RGB", (W, H), (255, 196, 70)), (0, 0), ray)


def paste_c(frame, sprite, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0.003:
        return
    if abs(scale - 1) > 0.002:
        sprite = sprite.resize((max(1, int(sprite.width * scale)), max(1, int(sprite.height * scale))), Image.BILINEAR)
    if alpha < 0.998:
        sprite = sprite.copy()
        sprite.putalpha(sprite.getchannel("A").point(lambda v: int(v * alpha)))
    frame.paste(sprite, (int(cx - sprite.width / 2), int(cy - sprite.height / 2)), sprite)


# ---------------------------------------------------------------- イージング
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(kind, u):
    u = clamp(u)
    if kind == "out":
        return 1 - (1 - u) ** 3
    if kind == "in":
        return u ** 3
    if kind == "lin":
        return u
    return u * u * (3 - 2 * u)


def back_out(u):
    u = clamp(u)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (u - 1) ** 3 + c1 * (u - 1) ** 2


def cam(kf, t):
    if t <= kf[0][0]:
        return kf[0][1:4]
    for i in range(1, len(kf)):
        t0, t1 = kf[i - 1][0], kf[i][0]
        if t <= t1:
            e = ease(kf[i][4], (t - t0) / (t1 - t0))
            a, b = kf[i - 1], kf[i]
            return (a[1] + (b[1] - a[1]) * e, a[2] + (b[2] - a[2]) * e,
                    math.exp(math.log(a[3]) + (math.log(b[3]) - math.log(a[3])) * e))
    return kf[-1][1:4]


# ---------------------------------------------------------------- シーン描画
def shake_offset(events, lt):
    dx = dy = 0.0
    zoom = 1.0
    for ev in events:
        if ev[0] != "shake":
            continue
        dt = lt - ev[1]
        if dt < 0 or dt > 0.9:
            continue
        a = ev[2] * math.exp(-5.5 * dt)
        dx += a * math.sin(71 * dt)
        dy += a * math.cos(89 * dt) * 0.7
        zoom = min(zoom, 1 - 0.04 * math.exp(-4.5 * dt))
    return dx, dy, zoom


def window(sc, lt):
    s = get_src(sc["src"])
    cx, cy, w = cam(sc["kf"], lt)
    dx, dy, zoom = shake_offset(sc["events"], lt)
    w = min(w * zoom, s.sw, s.sh * 16 / 9)
    h = w * 9 / 16
    x0 = clamp(cx - w / 2 + dx * w / W, 0, s.sw - w)
    y0 = clamp(cy - h / 2 + dy * w / W, 0, s.sh - h)
    return s, x0, y0, w


def render_view(sc, lt):
    s, x0, y0, w = window(sc, lt)
    h = w * 9 / 16
    box = (x0 * s.scale, y0 * s.scale, (x0 + w) * s.scale, (y0 + h) * s.scale)
    return s.img.resize((W, H), Image.BICUBIC, box=box), (x0, y0, w)


def draw_highlight(frame, view, box, lt, t_in):
    if lt < t_in:
        return
    x0, y0, w = view
    k = W / w
    bx = [(box[0] - x0) * k, (box[1] - y0) * k, (box[2] - x0) * k, (box[3] - y0) * k]
    u = ease("out", (lt - t_in) / 0.25)
    pulse = 0.65 + 0.35 * math.sin((lt - t_in) * 2 * math.pi * 2.2)
    grow = (1 - u) * 26
    d = ImageDraw.Draw(frame, "RGBA")
    for i in range(6):
        a = int(150 * u * pulse / (1 + i * 0.9))
        pad = grow + 4 + i * 3
        d.rounded_rectangle((bx[0] - pad, bx[1] - pad, bx[2] + pad, bx[3] + pad), 14 + i * 3,
                            outline=(255, 214, 80, a), width=4 + i * 2)
    d.rounded_rectangle((bx[0] - 4, bx[1] - 4, bx[2] + 4, bx[3] + 4), 14, outline=(255, 250, 200, int(255 * u)), width=3)


def draw_burst(frame, view, pos, lt, t0):
    dt = lt - t0
    if dt < 0 or dt > 0.5:
        return
    x0, y0, w = view
    k = W / w
    cx, cy = (pos[0] - x0) * k, (pos[1] - y0) * k
    u = dt / 0.5
    R = 40 + 230 * ease("out", u)
    a = int(255 * (1 - u))
    pts = []
    n = 12
    for i in range(n * 2):
        r = R if i % 2 == 0 else R * 0.42
        ang = math.pi * i / n + 0.2
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d = ImageDraw.Draw(frame, "RGBA")
    d.polygon(pts, fill=(255, 238, 150, a // 2), outline=(255, 255, 255, a))
    d.ellipse((cx - R * 0.35, cy - R * 0.35, cx + R * 0.35, cy + R * 0.35), fill=(255, 255, 255, a))


def draw_lower(frame, cap, lt, t0=0.25):
    sp = lower_sprite(*cap)
    u = clamp((lt - t0) / 0.45)
    off = (1 - ease("out", u)) * 150
    spr = sp if u >= 1 else _fade(sp, clamp(u * 1.6))
    frame.paste(spr, ((W - sp.width) // 2, int(H - 56 - sp.height + off)), spr)


def _fade(sp, a):
    sp = sp.copy()
    sp.putalpha(sp.getchannel("A").point(lambda v: int(v * a)))
    return sp


def apply_flash(frame, events, lt):
    for ev in events:
        if ev[0] == "flash" and 0 <= lt - ev[1] < ev[3]:
            a = ev[2] * (1 - (lt - ev[1]) / ev[3]) ** 1.5
            frame = Image.blend(frame, Image.new("RGB", (W, H), ev[4]), a)
    return frame


def render_shot(sc, lt):
    frame, view = render_view(sc, lt)
    if sc.get("hl"):
        draw_highlight(frame, view, sc["hl"]["box"], lt, sc["hl"]["t"])
    for ev in sc["events"]:
        if ev[0] == "burst":
            draw_burst(frame, view, ev[2], lt, ev[1])
    if sc.get("tag"):
        sp = tag_sprite(sc["g"])
        u = ease("out", lt / 0.4)
        frame.paste(sp, (int(36 - (1 - u) * 400), 34), sp)
    if sc.get("cap"):
        draw_lower(frame, sc["cap"], lt)
    return apply_flash(frame, sc["events"] + [("flash", 0, 0.5, 0.22, (255, 255, 255))], lt)


def render_chapter(sc, lt):
    G = GEN[sc["g"]]
    frame = chapter_bg().copy()
    draw_rays(frame, lt)
    p = portrait_sprite(sc["g"], 760)
    u = ease("out", lt / 0.6)
    paste_c(frame, p, 150 + p.width / 2 - (1 - u) * 900, 548)
    x = 1010

    def put(sprite, y, delay):
        uu = ease("out", (lt - delay) / 0.5)
        frame.paste(_fade(sprite, uu) if uu < 1 else sprite, (int(x + (1 - uu) * 700), int(y)),
                    _fade(sprite, uu) if uu < 1 else sprite)

    put(make_text(G["no"], 64, GOLD), 215, 0.12)
    put(make_text(G["name"], 176, GOLD), 290, 0.22)
    put(make_text(f"{G['rank']}　／　体力 {G['hp']}%", 66, WHITE, stroke=4), 520, 0.34)
    put(make_text(f"得意兵科：{G['branch']}　★★★★★★", 58, GOLD), 625, 0.46)
    frame = apply_flash(frame, [], lt)
    return Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), 0.5 * clamp(1 - lt / 0.2) ** 1.5)


def render_intro(sc, lt):
    frame, _ = render_view(sc, lt)
    draw_rays(frame, lt, cx=W / 2, cy=300, alpha=26, speed=5)
    paste_c(frame, make_text("覇者4　架空3将軍", 188, GOLD), W / 2, 190,
            scale=0.7 + 0.3 * back_out((lt - 0.2) / 0.6), alpha=clamp((lt - 0.2) / 0.2))
    paste_c(frame, make_text("WORLD CONQUEROR 4 ― FICTIONAL GENERALS", 46, WHITE, stroke=3), W / 2, 360,
            alpha=clamp((lt - 0.7) / 0.4))
    for i, g in enumerate(("kawahara", "miki", "kimura")):
        t0 = 2.0 + 0.5 * i
        if lt < t0:
            continue
        sp = portrait_sprite(g, 340, True)
        paste_c(frame, sp, 420 + 540 * i, 700, scale=back_out((lt - t0) / 0.45), alpha=clamp((lt - t0) / 0.15))
    return Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), 0.7 * clamp(1 - lt / 0.25) ** 1.5)


def render_ending(sc, lt):
    frame = chapter_bg().copy()
    draw_rays(frame, lt + 3, cx=W / 2, cy=520, alpha=40, speed=6)
    paste_c(frame, make_text("覇者4　架空3将軍", 120, GOLD), W / 2, 140,
            scale=0.8 + 0.2 * ease("out", lt / 0.6), alpha=clamp(lt / 0.3))
    for i, g in enumerate(("kawahara", "miki", "kimura")):
        t0 = 0.7 + 0.4 * i
        if lt >= t0:
            sp = portrait_sprite(g, 440, True)
            paste_c(frame, sp, 400 + 560 * i, 560, scale=back_out((lt - t0) / 0.45), alpha=clamp((lt - t0) / 0.15))
    paste_c(frame, make_text("― 完 ―", 96, GOLD), W / 2, 960,
            scale=0.7 + 0.3 * back_out((lt - 2.2) / 0.6), alpha=clamp((lt - 2.2) / 0.3))
    fade = clamp((sc["dur"] - lt) / 0.9)
    frame = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), frame, fade)
    if lt >= 2.2:
        frame = apply_flash(frame, [("flash", 2.2, 0.6, 0.35, (255, 255, 255))], lt)
    return Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), 0.5 * clamp(1 - lt / 0.2) ** 1.5)


RENDER = {"shot": render_shot, "chapter": render_chapter, "intro": render_intro, "ending": render_ending}


def render_frame(i):
    t = i / FPS
    idx = max(k for k, st in enumerate(STARTS) if st <= t + 1e-9)
    sc = SCENES[idx]
    return RENDER[sc["kind"]](sc, min(t - STARTS[idx], sc["dur"] - 1e-3))


# ---------------------------------------------------------------- 音声合成
SR = 44100
_rng = np.random.default_rng(7)


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def env_ar(n, a, r):
    e = np.ones(n)
    na, nr = int(a * SR), int(r * SR)
    if na:
        e[:na] = np.linspace(0, 1, na, endpoint=False)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def add(buf, t0, sig, g=1.0):
    i = int(t0 * SR)
    if i >= len(buf) or i < 0:
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * g


def brass(f, d, vel=1.0):
    n = int((d + 0.1) * SR)
    t = np.arange(n) / SR
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(1, t / 0.3)
    bright = np.minimum(1.0, 0.5 + t * 8) * 0.8
    sig = np.zeros(n)
    for det in (1.0, 1.0045):
        ph = 2 * np.pi * np.cumsum(f * det * vib) / SR
        for k in range(1, 9):
            sig += (1 / k) * bright ** (k - 1) * np.sin(k * ph)
    return sig * env_ar(n, 0.025, 0.1) * 0.5 * vel


def pad_tone(f, d):
    n = int((d + 0.4) * SR)
    t = np.arange(n) / SR
    sig = sum(a * np.sin(2 * np.pi * f * m * t + p) for m, a, p in ((1, 1, 0), (1.003, 0.8, 1), (2, 0.35, 2), (3, 0.15, 0)))
    return sig * env_ar(n, 0.25, 0.4) * 0.3


def bass_tone(f, d):
    n = int(d * SR)
    t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(4 * np.pi * f * t) + 0.2 * np.sin(6 * np.pi * f * t)
    return sig * np.exp(-t / (d * 1.1)) * env_ar(n, 0.006, 0.03)


def kick():
    t = np.arange(int(0.32 * SR)) / SR
    f = 48 + 120 * np.exp(-t / 0.035)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.13)


def snare(vel=1.0):
    t = np.arange(int(0.22 * SR)) / SR
    nz = np.diff(_rng.standard_normal(len(t) + 1))
    return (nz * np.exp(-t / 0.07) * 0.5 + np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05) * 0.5) * vel


def hat(vel=1.0):
    t = np.arange(int(0.06 * SR)) / SR
    return np.diff(_rng.standard_normal(len(t) + 1)) * np.exp(-t / 0.015) * 0.35 * vel


def whoosh(d=0.55, rising=True):
    n = int(d * SR)
    nz = _rng.standard_normal(n)
    hi = np.diff(nz, prepend=0)
    mid = np.convolve(nz, np.ones(6) / 6, "same") - np.convolve(nz, np.ones(40) / 40, "same")
    lo = np.convolve(nz, np.ones(48) / 48, "same") * 3
    u = np.linspace(0, 1, n)
    if rising:
        u = 1 - u
    sig = hi * (u ** 2) * 0.5 + mid * (4 * u * (1 - u)) * 1.4 + lo * ((1 - u) ** 2) * 0.9
    return sig * np.sin(np.pi * np.linspace(0, 1, n)) ** 1.5


def boom():
    n = int(1.0 * SR)
    t = np.arange(n) / SR
    f = 34 + 80 * np.exp(-t / 0.12)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.3)
    nz = _rng.standard_normal(n)
    rumble = np.convolve(nz, np.ones(14) / 14, "same") * np.exp(-t / 0.09) * 2.2
    crack = np.diff(nz, prepend=0) * np.exp(-t / 0.012) * 0.45
    return body * 1.1 + rumble + crack


def ding():
    t = np.arange(int(1.1 * SR)) / SR
    f0 = 1318.5
    return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / tau)
               for f, a, tau in ((f0, 1, 0.45), (f0 * 2.76, 0.35, 0.2), (f0 * 5.4, 0.15, 0.1))) * 0.55


def miss_fx():
    n = int(0.55 * SR)
    t = np.arange(n) / SR
    f = 900 * np.exp(-3.2 * t) + 180
    whistle = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.22) * env_ar(n, 0.01, 0.05)
    return whistle * 0.5 + np.pad(whoosh(0.4, False), (0, n - int(0.4 * SR))) * 0.6


def pop():
    t = np.arange(int(0.12 * SR)) / SR
    f = 500 + 6000 * t
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.05) * 0.5


def chord_hit(notes, d, boom_hit=True):
    n = int((d + 0.2) * SR)
    sig = np.zeros(n)
    for k in notes:
        s = brass(midi(k), d)
        sig[: len(s)] += s[:n] * 0.5
    if boom_hit:
        b = boom()
        sig[: len(b)] += b[:n] * 0.55
    return sig


SFX = {
    "whoosh": lambda: whoosh(0.5, True) * 0.7,
    "ding": ding,
    "boom": lambda: boom() * 1.0,
    "miss": miss_fx,
    "pop": pop,
    "stinger_s": lambda: chord_hit([50, 57, 62, 66], 0.75) * 0.9,
    "stinger_l": lambda: chord_hit([38, 50, 57, 62, 66, 69], 1.7) * 1.0,
    "stinger_end": lambda: chord_hit([38, 50, 57, 62, 66, 74], 2.6) * 1.1,
}

# コード進行 (Dm Dm Bb C | Dm Gm A A) ―― (根音, 三和音) と各小節のメロディ (拍, 長さ, ノート)
PROG = [
    (38, (50, 53, 57)), (38, (50, 53, 57)), (34, (46, 50, 53)), (36, (48, 52, 55)),
    (38, (50, 53, 57)), (43, (55, 58, 62)), (45, (57, 61, 64)), (45, (57, 61, 64)),
]
MELODY = [
    [(0, .75, 74), (.75, .25, 74), (1, 1, 77), (2, 1.5, 81), (3.5, .5, 79)],
    [(0, 1, 77), (1, 1, 76), (2, 2, 74)],
    [(0, .75, 70), (.75, .25, 70), (1, 1, 74), (2, 1.5, 77), (3.5, .5, 76)],
    [(0, 1, 72), (1, 1, 76), (2, 2, 79)],
    [(0, .75, 74), (.75, .25, 74), (1, 1, 77), (2, 1.5, 81), (3.5, .5, 82)],
    [(0, 1.5, 79), (1.5, .5, 77), (2, 1, 74), (3, 1, 70)],
    [(0, 1, 69), (1, 1, 73), (2, 1, 76), (3, 1, 81)],
    [(0, 2, 81), (2, 1, 77), (3, 1, 76)],
]
BPM = 112


def build_audio(path):
    n = int((TOTAL + 0.5) * SR)
    bgm = np.zeros(n)
    beat = 60 / BPM
    bar = beat * 4
    t_end = STARTS[-1] + 2.2  # エンディングのジャーン(stinger_end)で BGM を締める
    k_s, s_s, h_s = kick(), snare(), hat()
    nb = int(t_end / bar) + 1
    for b in range(nb):
        t0 = b * bar
        root, tri = PROG[b % 8]
        for bt in range(4):
            tt = t0 + bt * beat
            if tt >= t_end:
                continue
            if bt in (0, 2):
                add(bgm, tt, k_s, 0.9)
            else:
                add(bgm, tt, s_s, 0.55)
            add(bgm, tt + beat / 2, h_s, 0.5)
            add(bgm, tt, bass_tone(midi(root + (7 if bt % 2 else 0)), beat * 0.85), 0.5)
            if bt == 3:  # スネアロール風フィル
                for q in range(2):
                    add(bgm, tt + beat / 2 + q * beat / 4, s_s, 0.3 + 0.1 * q)
        for nt in tri:
            add(bgm, t0, pad_tone(midi(nt), bar), 0.16)
        for (bt, d, note) in MELODY[b % 8]:
            if t0 + bt * beat < t_end:
                add(bgm, t0 + bt * beat, brass(midi(note), d * beat * 0.95), 0.26)
    cut = int(t_end * SR)
    fade = int(0.08 * SR)
    bgm[cut:] = 0
    bgm[cut - fade: cut] *= np.linspace(1, 0, fade)
    sfx = np.zeros(n)
    for sc, st in zip(SCENES, STARTS):
        for (lt, name) in sc["sfx"]:
            add(sfx, st + lt, SFX[name](), 0.8)
    mix = bgm * 0.75 + sfx
    mix = np.tanh(mix * 1.1)
    # 高域のカリカリ成分を丸める (AAC 変換後のオーバーシュート対策): 12kHz→16kHz でなだらかにカット
    spec = np.fft.rfft(mix)
    fr = np.fft.rfftfreq(len(mix), 1 / SR)
    spec *= np.clip((16000 - fr) / 4000, 0, 1)
    mix = np.fft.irfft(spec, len(mix))
    tail = int(0.8 * SR)
    mix[-tail:] *= np.linspace(1, 0, tail)
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.7
    st = np.stack([mix, mix], axis=1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((st * 32767).astype(np.int16).tobytes())
    return path


# ---------------------------------------------------------------- 書き出し
def render_segment(args):
    k, f0, f1, path = args
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
           "-pix_fmt", "yuv420p", "-g", str(FPS), path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(f0, f1):
        p.stdin.write(render_frame(i).tobytes())
    p.stdin.close()
    p.wait()
    return k


def preview(path, times=(1.0, 99)):
    thumbs = []
    for sc, st in zip(SCENES, STARTS):
        row = []
        for tt in times:
            lt = min(tt, sc["dur"] - 0.05)
            row.append(RENDER[sc["kind"]](sc, lt).resize((640, 360), Image.LANCZOS))
        thumbs.append(row)
    cols = len(times)
    sheet = Image.new("RGB", (cols * 640, len(thumbs) * 360))
    for r, row in enumerate(thumbs):
        for c, im in enumerate(row):
            sheet.paste(im, (c * 640, r * 360))
    sheet.save(path)


def main():
    if "--preview" in sys.argv:
        idx = sys.argv.index("--preview")
        out = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else "preview.png"
        preview(out, (1.0, 99))
        return
    tmp = tempfile.mkdtemp(prefix="hasha4_")
    nseg = 8
    per = math.ceil(NFRAMES / nseg)
    jobs = [(k, k * per, min(NFRAMES, (k + 1) * per), os.path.join(tmp, f"seg{k}.mp4")) for k in range(nseg) if k * per < NFRAMES]
    print(f"{len(SCENES)} scenes, {TOTAL:.1f}s, {NFRAMES} frames → {len(jobs)} segments", flush=True)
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
                           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", OUT])
    print("wrote", OUT)


if __name__ == "__main__":
    main()
