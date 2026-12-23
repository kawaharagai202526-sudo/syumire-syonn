#!/bin/bash
# 動画をゼロから作り直す（途中で止めても、描き終えたコマの続きから再開する）
set -e
cd "$(dirname "$0")/src"
python3 get_fonts.py
[ -f ../build/tuned.json ] || python3 tune.py
[ -f ../build/runs.npz ] || python3 runs.py
python3 film.py 0 1800 1080 0 ../frames
python3 audio.py ../sound.wav
ffmpeg -y -framerate 30 -i ../frames/%05d.png -i ../sound.wav -c:v libx264 -preset veryslow -crf 21 -profile:v high -level 4.2 -g 60 -bf 3 -refs 4 \
  -x264-params "aq-mode=3:aq-strength=0.9:deblock=0,0:vbv-maxrate=30000:vbv-bufsize=40000" -pix_fmt yuv420p \
  -vf "scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int" -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -aac_coder fast -aac_tns 0 -aac_pns 0 -aac_is 0 -b:a 320k -ar 48000 -movflags +faststart -t 60 ../opus56.mp4      # 音の設定は、鋭い音でも崩れにくいもの（ずれを測って選んだ）
