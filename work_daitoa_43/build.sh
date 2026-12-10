#!/bin/bash
# usage: build.sh                      … Open JTalk の音声で作る
#        SKIP_AUDIO=1 build.sh                … 既存の音声を再利用して映像だけ作り直す（写真カード入り／画像なしは ALLOW_MISSING=1 で許容）
#        AUDIO_DIR=フォルダ build.sh   … 01.mp3〜NN.mp3（1セリフ1ファイル）の音声で作る  ※ /tmp/tts に pyopenjtalk numpy pillow が入っている前提
set -e
cd "$(dirname "$0")"
PY=/tmp/tts/bin/python
if [ "$SKIP_AUDIO" = "1" ]; then
  :                                                      # 既存の out/voice.wav と out/timings.json をそのまま使う（再合成しない）
elif [ -n "$AUDIO_DIR" ]; then
  $PY mix_lines.py lines.json "$AUDIO_DIR" out          # 自分で作った音声（ゆっくりボイス等）を使う
else
  TTS_SPEED=${TTS_SPEED:-1.05} $PY tts_mix.py lines.json out   # Open JTalk で合成
fi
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
