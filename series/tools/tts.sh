#!/bin/sh
# 各セリフの wav を作る。
#   sh series/tools/tts.sh lines.json 出力フォルダ [速度=100] [セリフid]
# 出力フォルダに 01.wav, 02.wav, … ができる。続けて mix_lines.py でミックスする：
#   python3 series/tools/mix_lines.py lines.json 出力フォルダ out
AQ_DIR="${AQ_DIR:-/tmp/aq}"
L="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
mkdir -p "$2" && O="$(cd "$2" && pwd)"
cd "$AQ_DIR" && node tts_aq.mjs "$L" "$O" "${3:-100}" $4
