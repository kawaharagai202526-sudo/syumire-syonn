#!/usr/bin/env python3
"""完成 MP4 の機械的な確認（Opus 監査の前に走らせ、結果を監査に渡す。Opus は判断が要る項目に集中する）。

  python3 series/tools/check_video.py VIDEO.mp4 [--timings out/timings.json] [--frames DIR] [--every 2.0]

確認する項目:
  - 縦長 1080x1920・30fps・映像 H.264・音声 AAC があること
  - 尺が 55〜62 秒、映像と音声の長さの差が 0.2 秒以内
  - 音量（最大が 0dB に張り付いていない／平均が極端に小さくない）、1秒以上の無音がどこにあるか
  - timings.json の合計秒と音声の長さの差（--timings を付けたとき）
  - --frames を付けると、DIR に every 秒ごとのフレーム画像（JPEG）と、4枚ずつ並べた一覧 tile_*.jpg を書き出す
終了コード: すべて OK なら 0、1つでも NG なら 1。結果は JSON でも最後に出す。
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    r = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path])
    if r.returncode != 0:
        print("ffprobe 失敗:", r.stderr[:300])
        sys.exit(2)
    return json.loads(r.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--timings")
    ap.add_argument("--frames")
    ap.add_argument("--every", type=float, default=2.0)
    ap.add_argument("--min", type=float, default=55.0)
    ap.add_argument("--max", type=float, default=62.0)
    a = ap.parse_args()

    results = []  # (項目, OK?, 詳細)

    def chk(name, ok, detail):
        results.append({"item": name, "ok": bool(ok), "detail": detail})

    info = probe(a.video)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    chk("映像ストリーム", v is not None, v and f'{v["codec_name"]} {v["width"]}x{v["height"]}')
    chk("音声ストリーム", au is not None, au and f'{au["codec_name"]} {au.get("sample_rate")}Hz')
    if v:
        chk("解像度 1080x1920", (v["width"], v["height"]) == (1080, 1920), f'{v["width"]}x{v["height"]}')
        num, den = (int(x) for x in v["r_frame_rate"].split("/"))
        fps = num / den if den else 0
        chk("30fps", abs(fps - 30) < 0.01, f"{fps:.2f}fps")
        chk("映像コーデック H.264", v["codec_name"] == "h264", v["codec_name"])
    if au:
        chk("音声コーデック AAC", au["codec_name"] == "aac", au["codec_name"])
    dur = float(info["format"]["duration"])
    chk(f"尺 {a.min:.0f}〜{a.max:.0f} 秒", a.min <= dur <= a.max, f"{dur:.2f}秒")
    if v and au:
        vd = float(v.get("duration") or dur)
        ad = float(au.get("duration") or dur)
        chk("映像と音声の長さの差 0.2秒以内", abs(vd - ad) <= 0.2, f"映像 {vd:.2f} / 音声 {ad:.2f}")

    if au:
        r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", a.video, "-af", "volumedetect", "-vn", "-f", "null", "-"])
        mean = re.search(r"mean_volume: (-?[\d.]+) dB", r.stderr)
        mx = re.search(r"max_volume: (-?[\d.]+) dB", r.stderr)
        if mean and mx:
            m, x = float(mean.group(1)), float(mx.group(1))
            chk("音割れなし（最大 -0.5dB 未満）", x < -0.5, f"最大 {x} dB")
            chk("音が小さすぎない（平均 -30dB より大きい）", m > -30, f"平均 {m} dB")
        r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", a.video, "-af", "silencedetect=n=-45dB:d=1.0", "-vn", "-f", "null", "-"])
        sil = re.findall(r"silence_start: ([\d.]+)", r.stderr)
        ends = re.findall(r"silence_end: ([\d.]+) \| silence_duration: ([\d.]+)", r.stderr)
        # 1秒以上の無音は、冒頭・末尾の余白以外は要確認（NG にはせず、詳細に出す）
        detail = [f"{s}s〜" + (f"{e[0]}s({e[1]}s)" if i < len(ends) else "末尾") for i, (s, e) in enumerate(zip(sil, ends + [("", "")] * len(sil)))]
        chk("1秒以上の無音（要確認。冒頭・末尾の余白は可）", True, ", ".join(detail) or "なし")

    if a.timings:
        t = json.load(open(a.timings, encoding="utf-8"))
        if au:
            chk("timings.json の合計と音声の長さの差 0.2秒以内", abs(t["total_sec"] - float(au.get("duration") or dur)) <= 0.2,
                f'timings {t["total_sec"]} / 音声 {float(au.get("duration") or dur):.2f}')
        chk("timings.json のセリフ数", len(t["lines"]) > 0, f'{len(t["lines"])}セリフ')

    if a.frames:
        os.makedirs(a.frames, exist_ok=True)
        r = run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.video, "-vf", f"fps=1/{a.every},scale=540:-1",
                 "-q:v", "3", os.path.join(a.frames, "f_%03d.jpg")])
        files = sorted(glob.glob(os.path.join(a.frames, "f_*.jpg")))
        for i in range(0, len(files), 4):
            grp = files[i:i + 4]
            cmd = ["ffmpeg", "-y", "-loglevel", "error"]
            for f in grp:
                cmd += ["-i", f]
            cmd += ["-filter_complex", f"hstack=inputs={len(grp)}" if len(grp) > 1 else "null",
                    "-q:v", "3", os.path.join(a.frames, f"tile_{i // 4 + 1:02d}.jpg")]
            run(cmd)
        chk("フレーム書き出し", len(files) > 0, f"{len(files)}枚（{a.every}秒ごと）→ {a.frames}（tile_*.jpg は4枚並べ）")

    width = max(len(r["item"]) for r in results)
    for r in results:
        print(("OK " if r["ok"] else "NG ") + r["item"].ljust(width) + "  " + str(r["detail"]))
    print(json.dumps({"all_ok": all(r["ok"] for r in results), "results": results}, ensure_ascii=False))
    sys.exit(0 if all(r["ok"] for r in results) else 1)


if __name__ == "__main__":
    main()
