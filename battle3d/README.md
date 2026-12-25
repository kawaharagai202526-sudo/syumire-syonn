# battle3d — 戦史の立体再現（スターリングラード・真珠湾）

実際に測った標高の上に、当時の町・船・部隊の動きを再現した映像を、同じ筋書きから2つの形で作る。

- **MP4**: 専用の描画プログラム（`engine/`）で1コマずつ光を計算し、文字と音を重ねる
- **3D版**: ブラウザで動くページ（`web/`）。章えらび、視点の見まわし、字幕、音つき

大きな素材（標高・写真・煙の計算結果・書き出した絵と音）はこのリポジトリに入れない。置き場所は環境変数 `WORK`（既定 `/home/user/work`）。

## フォルダ

| 場所 | 中身 |
|---|---|
| `stalingrad/` `pearlharbor/` | 作品ごとのもの。`film.js`（筋書き：時刻 t → カメラ・天気・物・煙・字幕）、`script.json`（語りの台本）、`terrain.py`（地形）、`models.py` など（模型）、`score.py`（曲）、`sfx.py`（効果音）、`about.js`（3D版の説明・出典・表記） |
| `engine/` | 描画プログラム（`kino.ispc` `kino.cpp`）、書き出し（`render.mjs`）、文字（`overlay.js`）、文字の自動検査（`ovcheck.mjs` `labvis.mjs`）、仕上げ（`final.mjs`） |
| `web/` | 3D版。データづくり（`pack.py` `smokepack.py`）、描画（`shaders.js` `engine.js`）、画面（`app.js` `template.html`）、組み立て（`build.mjs`）、点検（`dev.mjs` `pagetest.mjs`） |
| `tools/` | 共通の道具。標高と座標、模型の形、煙と爆発の計算、語りの声、曲、音の合わせ込み |

## 作る順番

1. 地形と模型: `terrain.py` → `models.py`（スターリングラードは `don.py` `city.py`、真珠湾は `base.py` `globe.py` も使う）
2. 煙と爆発: `python tools/smoke.py <出力> <種類…>`
3. 音: `tools/tts.py <作品>`（語り）→ `tools/timing.py`（区切りの時刻）→ `node tools/events.mjs`（爆発などの時刻）→ `score.py` `sfx.py` → `tools/mix.py`
4. 描画プログラム: `bash engine/build.sh`（ISPC 1.22、Embree 4、TBB、ffmpeg が必要）
5. 絵: `node engine/render.mjs <作品> <開始秒> <終了秒> --size 2560x1440 --spp 8 --ao 4 --out <フォルダ>`。48コマごとに保存し、止まっても同じ命令で続きから進む
   文字やカメラを直したら、次の2つで調べる。`node engine/ovcheck.mjs <作品>`: 文字の重なり・目印との接触・はみ出し（最後に `0` を付けると、急に現れる・消える文字もコマごとに調べる）。`node engine/labvis.mjs <作品>`: 画面の外や字幕の裏にあって、ほとんど見えない名札
6. MP4: `node engine/final.mjs <作品> <絵のフォルダ> <音.wav> <出力.mp4> --size 2560x1440`
   できたら `python tools/flashcheck.py <動画>` で、強い点滅がないか（画面の1/4をこえる広さで1秒に3回まで）を調べる
7. 3D版: `web/pack.py` と `web/smokepack.py` でデータを作り、`node web/build.mjs` で組み立てる

1枚だけ試すとき: `node engine/render.mjs <作品> 0 1 --at 168.6 --size 1280x720 --out <フォルダ>`（3D版は `node web/dev.mjs <作品> <データ> <出力> 168.6`）

座標は x が東、y が上、z が南で、単位は m。原点はスターリングラードがママエフ・クルガンの近く、真珠湾がフォード島。

## 内容の決まり

- 事実を中立に伝える。美化も断罪もしない。両方の側の損害をいっしょに示す
- 数字は出典のあるものだけ。資料で分かれるときは「約〜」「諸説あり」とする
- 遺体や流血は描かない。かぎ十字・SSの印・国の標識や旗は、機体・車両・船・部隊のどれにも描かない（見分けは名札と色で行う）
- 語りの言い回しは中高生に分かるように。漢字と数字の読みを確かめる

## 使った素材（表記は各 `about.js` と映像の最後にある）

- 標高: Mapzen Terrain Tiles（AWS）、Copernicus GLO-30、USGS 3DEP
- 衛星画像: Sentinel-2 cloudless – https://s2maps.eu by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016 & 2017)、NASA Blue Marble
- 海岸線など: Natural Earth
- 表面の質感: Poly Haven、ambientCG（どちらも CC0）
- 書体: Zen Kaku Gothic New、Shippori Mincho（SIL Open Font License）
- 曲の音色: FluidR3 GM（曲は自作）。語り: Qwen3-TTS
