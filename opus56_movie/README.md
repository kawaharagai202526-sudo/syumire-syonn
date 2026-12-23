# 「opus5.6は何がすごいの？」— 60秒の動画をつくるプログラム

質問の「？」の点が玉になって転がり、一度しくじり、測って・試して・直して、最後に「！」の点になるまでの60秒です。
縦 1080×1920、30fps。撮影した映像・録音・画像生成は使わず、形・動き・光・音・曲をすべてこのフォルダのプログラムで計算しています。

## 中身

| ファイル | 役割 |
|---|---|
| `src/phys.cpp` `physlib.py` | 玉の物理計算（転がり・滑り・跳ね返り・ちょうつがい） |
| `src/design.py` `machine.py` | からくり装置の寸法と組み立て |
| `src/tune.py` | 30枚の音板が譜面どおりに鳴るよう、寸法を物理計算から逆算する |
| `src/runs.py` | 最初の失敗、121通りの試行、成功の1回を計算して保存する |
| `src/render.cpp` `rlib.py` `light.py` | 光の計算と描画（光線と形の交差判定だけ Embree を使う）。大きくぼけた場面では、ざらついている画素にだけ光線を足していく |
| `src/scene.py` `geom.py` `text.py` `textures.py` | 形・文字・木や真鍮の質感 |
| `src/film.py` | 60秒の筋書き（時刻ごとの玉・文字・カメラ・明かり） |
| `src/score.py` `synth.py` `audio.py` | 譜面、楽器と効果音の合成、ミックス |
| `src/check.py` | 玉の全行程の点検（描き忘れた部品、めり込み、転がる向き）。`python3 check.py` で数分 |

動画の中の失敗は演出用に描いたものではなく、「玉の回転を忘れた計算」で発射台の角度を決めたときの物理計算の結果です（輪まで10.8cm足りない）。
音板が鳴る時刻も、玉がぶつかった時刻をそのまま使っています。

わかっている不正確さ: 一回転の入口（4.3秒と22.7秒、それぞれ1コマほど）で、玉が輪の出口側のレールに約0.5cm重なります。レールの上の玉は決まった曲線に沿わせて計算していて、となりのレールとの衝突は数えていないためです。

## 作り直し方

必要なもの: Linux、g++、Embree 4（`libembree-dev`）、ffmpeg、Python 3.11 以上。

```
pip install numpy scipy numba shapely mapbox_earcut fonttools pillow soundfile
bash make.sh        # 4コアのCPUで7時間ほど
```

途中で止めても、描き終えたコマの続きから再開します。

## 数字の出どころ

- FrontierCode 2.0（47.3% → 57.6%）、BenchCAD 2.1（道具を使える条件、65.3% → 91.4%）、RoboDojo Sim（39.4% → 82.2%）、料金（100万トークンあたり入力$4・出力$20、Opus 5.5 と同じ）:
  Anthropic の公式発表（2026年12月21日、Opus 5.6 の発表記事。https://www.anthropic.com/news から読めます）
- 「10.8cm」「121回」「68°」は、このフォルダの物理計算の結果です。

## 使わせてもらったもの

Embree（Apache-2.0）、NumPy・SciPy・Numba・Shapely・mapbox-earcut・fontTools・Pillow・SoundFile、
フォント M PLUS Rounded 1c と JetBrains Mono（SIL Open Font License、`src/get_fonts.py` が取得）。
