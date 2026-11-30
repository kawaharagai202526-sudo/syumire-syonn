音声の作り方（第43回・ゆっくりボイス版）
1) mkdir /tmp/aq && cd /tmp/aq && npm init -y && npm install --ignore-scripts aquestalk.js@1.0.7 kanji2koe-openjtalk@0.1.0
2) cp tts_aq.mjs /tmp/aq/ && node tts_aq.mjs lines.json 出力フォルダ 100      （声は 女声2→f2、中性→imd1。速度は50〜300、標準100）
3) AUDIO_DIR=出力フォルダ ./build.sh                                           （音声の長さに合わせて字幕・場面を作り直してMP4を作る）
Open JTalk の音声で作るときは AUDIO_DIR を付けずに ./build.sh
AquesTalk は株式会社アクエストの著作物です。動画のクレジットと概要欄に「音声：AquesTalk（株式会社アクエスト）」を入れてください。
