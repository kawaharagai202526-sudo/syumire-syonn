#!/bin/bash
# 動画をゼロから作り直す（途中で止めても、描き終えたコマの続きから再開する）
set -e
cd "$(dirname "$0")/src"
python3 get_fonts.py
[ -f ../build/tuned.json ] || python3 tune.py
[ -f ../build/runs.npz ] || python3 runs.py
python3 film.py 0 1800 1080 0 ../frames
python3 audio.py ../sound.wav
ffmpeg -y -framerate 30 -i ../frames/%05d.png -i ../sound.wav -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p \
  -vf "scale=out_color_matrix=bt709:out_range=tv" -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a aac -b:a 256k -movflags +faststart -t 60 ../opus56.mp4
