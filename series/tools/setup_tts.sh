#!/bin/sh
# AquesTalk（ゆっくりボイス）の合成環境を作る（最初に一度だけ）。インストールスクリプトは実行しない。
#   sh series/tools/setup_tts.sh        … /tmp/aq に作る（環境変数 AQ_DIR で場所を変えられる）
AQ_DIR="${AQ_DIR:-/tmp/aq}"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$AQ_DIR" && cd "$AQ_DIR" || exit 1
[ -f package.json ] || npm init -y >/dev/null
if [ ! -d node_modules/aquestalk.js ] || [ ! -d node_modules/kanji2koe-openjtalk ]; then
  npm install --ignore-scripts --no-audit --no-fund aquestalk.js@1.0.7 kanji2koe-openjtalk@0.1.0 || exit 1
fi
cp "$HERE/tts_aq.mjs" "$HERE/k2k.mjs" "$AQ_DIR/"
echo "ready: $AQ_DIR"
