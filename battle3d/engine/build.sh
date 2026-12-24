#!/bin/bash
# 描画プログラムを作る: ISPC 1.22 / Embree 4 / TBB が必要（Ubuntu 24.04: libembree-dev ispc libtbb-dev g++ ffmpeg）
set -e; cd "$(dirname "$0")"; B=${BUILD:-/home/user/work/build}; mkdir -p "$B"
ispc -O3 --opt=fast-math --target=avx512skx-x16 --arch=x86-64 --pic -I/usr/include kino.ispc -o "$B/kino_ispc.o" -h "$B/kino_ispc.h" 2> "$B/ispc.log" || { grep -A3 Error "$B/ispc.log" | cut -c1-300 | head -40; exit 1; }
g++ -std=c++20 -O3 -march=native -ffast-math -I"$B" kino.cpp "$B/kino_ispc.o" -o "$B/kino" -lembree4 -ltbb 2> "$B/gpp.log" || { grep -E 'error' -A3 "$B/gpp.log" | cut -c1-300 | head -40; exit 1; }
echo built
