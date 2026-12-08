#!/usr/bin/env python3
"""ローディングスピナー(ぐるぐる)の背景透過動画を書き出す。

出力:
  loading_spinner.webm            VP9 + アルファ(Web / Chrome・Firefox・Edge 向け)
  loading_spinner.mov             ProRes 4444 + アルファ(Premiere / DaVinci / Final Cut / AE 向け)
  loading_spinner_black.mp4       H.264 / 背景黒(編集ソフトで「スクリーン」「加算」合成にすると透過扱い)
  loading_spinner_greenscreen.mp4 H.264 / 背景グリーン(クロマキー合成で抜く)

MP4(H.264)はアルファチャンネルを持てないため、mp4 は上記2種の代替版になる。

使い方:
  python3 make_spinner.py [--size 512] [--fps 60] [--period 1.0] [--loops 3] [--color FFFFFF] [--out .]
"""
import argparse
import subprocess
from pathlib import Path

import numpy as np

SS = 3  # アンチエイリアス用のスーパーサンプリング倍率


def render_alpha_frames(size, n_frames, tail_deg=270.0):
    """1周ぶんのアルファ(0..1, float32)フレーム列を返す。"""
    big = size * SS
    c = (big - 1) / 2.0
    ys, xs = np.mgrid[0:big, 0:big].astype(np.float32)
    x, y = xs - c, ys - c
    r = np.hypot(x, y) / big            # 0..~0.7(画像の一辺を1とした半径)
    theta = np.arctan2(y, x)            # y 下向きなので、角度が増える方向 = 時計回り

    r_mid, half_w = 0.360, 0.040        # リング中心半径と太さの半分
    ring = (np.abs(r - r_mid) <= half_w).astype(np.float32)
    tail = np.deg2rad(tail_deg)

    frames = []
    for i in range(n_frames):
        head = 2 * np.pi * i / n_frames
        d = np.mod(head - theta, 2 * np.pi)           # 先頭から後ろへ何ラジアンか
        a = np.clip(1.0 - d / tail, 0.0, 1.0) ** 1.2   # 先頭=1 → しっぽ=0 に消えていく
        a *= ring
        # 先頭を丸める
        hx, hy = r_mid * big * np.cos(head), r_mid * big * np.sin(head)
        cap = (np.hypot(x - hx, y - hy) <= half_w * big).astype(np.float32)
        a = np.maximum(a, cap)
        # SS×SS ブロック平均でダウンサンプル
        a = a.reshape(size, SS, size, SS).mean(axis=(1, 3))
        frames.append(a.astype(np.float32))
    return frames


def to_rgba(alpha, color):
    h, w = alpha.shape
    out = np.empty((h, w, 4), np.uint8)
    out[..., :3] = color            # ストレートアルファ(RGB は常に指定色)
    out[..., 3] = np.round(alpha * 255).astype(np.uint8)
    return out.tobytes()


def to_rgb_over(alpha, color, bg):
    col = np.array(color, np.float32)
    bgc = np.array(bg, np.float32)
    a = alpha[..., None]
    return np.round(col * a + bgc * (1 - a)).astype(np.uint8).tobytes()


def encode(cmd, frames_bytes, loops):
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for _ in range(loops):
        for fb in frames_bytes:
            p.stdin.write(fb)
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f"ffmpeg failed: {' '.join(cmd)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--period", type=float, default=1.0, help="1周にかかる秒数")
    ap.add_argument("--loops", type=int, default=3, help="何周ぶんの長さにするか")
    ap.add_argument("--color", default="FFFFFF", help="スピナー色 (RRGGBB)")
    ap.add_argument("--out", default=str(Path(__file__).parent))
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    color = tuple(int(args.color[i:i + 2], 16) for i in (0, 2, 4))
    n = round(args.fps * args.period)
    s = args.size

    print(f"render {n} frames @ {s}x{s} ...")
    alphas = render_alpha_frames(s, n)

    def base(pix_in):
        return ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "rawvideo", "-pix_fmt", pix_in, "-s", f"{s}x{s}",
                "-r", str(args.fps), "-i", "-"]

    rgba = [to_rgba(a, color) for a in alphas]
    encode(base("rgba") + ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p",
                           "-auto-alt-ref", "0", "-b:v", "0", "-crf", "18",
                           str(out / "loading_spinner.webm")], rgba, args.loops)
    print("  ->", "loading_spinner.webm")

    encode(base("rgba") + ["-c:v", "prores_ks", "-profile:v", "4444",
                           "-pix_fmt", "yuva444p10le", "-alpha_bits", "16",
                           "-vendor", "apl0", str(out / "loading_spinner.mov")],
           rgba, args.loops)
    print("  ->", "loading_spinner.mov")

    bt709 = ["-vf", "scale=out_color_matrix=bt709:out_range=tv",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    for name, bg in (("loading_spinner_black.mp4", (0, 0, 0)),
                     ("loading_spinner_greenscreen.mp4", (0, 255, 0))):
        rgb = [to_rgb_over(a, color, bg) for a in alphas]
        encode(base("rgb24") + ["-c:v", "libx264", "-preset", "slow", "-crf", "14",
                                "-pix_fmt", "yuv420p", *bt709,
                                "-movflags", "+faststart", str(out / name)],
               rgb, args.loops)
        print("  ->", name)


if __name__ == "__main__":
    main()
