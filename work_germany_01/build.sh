#!/bin/bash
# usage: build.sh   … 既存の out/voice.wav と out/timings.json（音声は series/tools の tts.sh と mix_lines.py で作成済み）から映像を作る
set -e
cd "$(dirname "$0")"
PY=${PY:-python3}
N=$($PY -c "import json,math;print(math.ceil((json.load(open('out/timings.json'))['total_sec']+0.6)*30))")
Q=$((N/4+1))
for i in 0 1 2 3; do
  a=$((i*Q)); b=$(((i+1)*Q)); [ $b -gt $N ] && b=$N
  $PY render.py lines.json out/timings.json out/seg$i.mp4 out/voice.wav --frames $a:$b &
done
wait
for i in 0 1 2 3; do echo "file 'seg$i.mp4'" ; done > out/list.txt
ffmpeg -loglevel error -y -f concat -safe 0 -i out/list.txt -c copy out/video_only.mp4
ffmpeg -loglevel error -y -i out/video_only.mp4 -i out/voice.wav -c:v copy -c:a aac -b:a 160k -shortest ${OUT_FINAL:-out/final.mp4}
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,duration -of csv=p=0 ${OUT_FINAL:-out/final.mp4}
