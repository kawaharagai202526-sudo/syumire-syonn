#!/usr/bin/env python3
"""放射状バー12本のローディングスピナー(iOS 風)の背景透過動画を書き出す。

元画像(128x128, 12フレーム, 1フレーム 50ms)を計測した値を再現している:
  - バー: 長方形(角ばった端)、幅 8、半径 31〜57  (128px 基準。--size に合わせて拡大)
  - 色  : 先頭が黒(0)で、1本ずつ薄くなり最後は白(255)。灰色の段階は元 GIF と同じ
  - 動き: 先頭が 1フレームごとに 30° ずつ時計回りに進む。1周 0.6 秒(50ms × 12)

出力:
  bars_spinner.webm            VP9 + アルファ(Web 向け)
  bars_spinner.mov             ProRes 4444 + アルファ(Premiere / DaVinci / Final Cut / AE 向け)
  bars_spinner_white.mp4       H.264 / 背景白(編集ソフトで「乗算」合成にすると白が抜ける)
  bars_spinner_greenscreen.mp4 H.264 / 背景グリーン(クロマキーで抜く)

MP4(H.264)はアルファチャンネルを持てないため、mp4 は上の2種の代替版になる。

使い方:
  python3 make_bars_spinner.py [--size 512] [--loops 5] [--out .]
"""
import argparse
import subprocess
from pathlib import Path

import numpy as np

SS = 4              # アンチエイリアス用のスーパーサンプリング倍率
N_BARS = 12
FPS = 60            # 元は 20fps(50ms)。60fps で 1 ステップ = 3 フレーム保持して同じ見た目にする
HOLD = 3
# 先頭からの距離 n(0=先頭)ごとの灰色。元 GIF から計測した値
LEVELS = [0, 24, 47, 70, 93, 116, 140, 163, 186, 209, 232, 255]
# 128px 基準の寸法(中央 = 64,64)
R_IN, R_OUT, BAR_W, BASE = 31.0, 57.0, 8.0, 128.0


def bar_coverages(size):
    """バー12本それぞれの被覆率(0..1, float32)を返す。k=0 が 12時、時計回りに 30° ずつ。"""
    big = size * SS
    k_scale = size / BASE
    r_in, r_out, half_w = R_IN * k_scale, R_OUT * k_scale, BAR_W * k_scale / 2
    ctr = size / 2.0
    p = (np.arange(big, dtype=np.float32) + 0.5) / SS      # ピクセル座標(ピクセル端基準)
    dx = (p - ctr)[None, :]
    dy = (p - ctr)[:, None]
    covs = []
    for k in range(N_BARS):
        th = np.deg2rad(30.0 * k)
        radial = dx * np.sin(th) - dy * np.cos(th)
        tang = dx * np.cos(th) + dy * np.sin(th)
        m = ((radial >= r_in) & (radial <= r_out) & (np.abs(tang) <= half_w)).astype(np.float32)
        covs.append(m.reshape(size, SS, size, SS).mean(axis=(1, 3)))
    return covs


def step_frames(covs):
    """12ステップぶんの (alpha, 事前乗算RGB[0..255]) を返す。"""
    steps = []
    for f in range(N_BARS):
        alpha = np.zeros_like(covs[0])
        premul = np.zeros_like(covs[0])
        for k in range(N_BARS):
            g = LEVELS[(f - k) % N_BARS]          # f ステップ目: 先頭は位置 f、後ろほど薄い
            alpha += covs[k]
            premul += covs[k] * g
        steps.append((np.clip(alpha, 0, 1), premul))
    return steps


def to_rgba(alpha, premul):
    h, w = alpha.shape
    out = np.zeros((h, w, 4), np.uint8)
    safe = np.where(alpha > 1e-6, alpha, 1.0)
    gray = np.where(alpha > 1e-6, premul / safe, 0.0)       # ストレートアルファの灰色
    out[..., :3] = np.round(np.clip(gray, 0, 255))[..., None].astype(np.uint8)
    out[..., 3] = np.round(alpha * 255).astype(np.uint8)
    return out.tobytes()


def to_rgb_over(alpha, premul, bg):
    bgc = np.array(bg, np.float32)
    out = premul[..., None] + bgc * (1 - alpha[..., None])
    return np.round(np.clip(out, 0, 255)).astype(np.uint8).tobytes()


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
    ap.add_argument("--loops", type=int, default=5, help="何周ぶんの長さにするか(1周 0.6 秒)")
    ap.add_argument("--out", default=str(Path(__file__).parent))
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    s = args.size
    print(f"render {N_BARS} steps @ {s}x{s} ...")
    steps = step_frames(bar_coverages(s))

    def hold(seq):  # 各ステップを HOLD フレームずつ並べる(= 1周 36 フレーム = 0.6 秒 @60fps)
        return [b for b in seq for _ in range(HOLD)]

    def base(pix_in):
        return ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "rawvideo", "-pix_fmt", pix_in, "-s", f"{s}x{s}",
                "-r", str(FPS), "-i", "-"]

    rgba = hold([to_rgba(a, pm) for a, pm in steps])
    encode(base("rgba") + ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p",
                           "-auto-alt-ref", "0", "-b:v", "0", "-crf", "18",
                           str(out / "bars_spinner.webm")], rgba, args.loops)
    print("  ->", "bars_spinner.webm")

    encode(base("rgba") + ["-c:v", "prores_ks", "-profile:v", "4444",
                           "-pix_fmt", "yuva444p10le", "-alpha_bits", "16",
                           "-vendor", "apl0", str(out / "bars_spinner.mov")],
           rgba, args.loops)
    print("  ->", "bars_spinner.mov")

    bt709 = ["-vf", "scale=out_color_matrix=bt709:out_range=tv",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    for name, bg in (("bars_spinner_white.mp4", (255, 255, 255)),
                     ("bars_spinner_greenscreen.mp4", (0, 255, 0))):
        rgb = hold([to_rgb_over(a, pm, bg) for a, pm in steps])
        encode(base("rgb24") + ["-c:v", "libx264", "-preset", "slow", "-crf", "14",
                                "-pix_fmt", "yuv420p", *bt709,
                                "-movflags", "+faststart", str(out / name)],
               rgb, args.loops)
        print("  ->", name)


if __name__ == "__main__":
    main()
