# 実行環境の前提

このジョブはクラウドの作業環境で、毎回新しいセッションとして動く。

## 連絡手段
- ユーザーへの連絡は SendUserFile（ファイル送付）と最終返信の本文（日本語）。SendUserMessage ツールは無いので、「報告する」は最終返信の本文で行う。返答・報告はすべて日本語。
- git の commit / push は、`wip/*`（作業の保存。`roles.md`）と、投稿手順での `posting/*`（作成と、投稿後の削除。`delivery.md`）を除き、しない。

## Web
- WebSearch は使える。WebFetch は DNS 解決に失敗して開けないことがある。その場合は Bash の curl（例：`curl -sL -m 20 -A 'Mozilla/5.0' URL`。HTML は python3 で本文テキストを取り出して読む）。サブエージェントにも同じ手順（WebFetch → 失敗したら curl → それでも駄目なら WebSearch）を指示する。
- 許可済みのドメイン：ja.wikipedia.org、en.wikipedia.org、www.jacar.archives.go.jp（WebFetch は403だが curl は開ける。`-L` を付ける）、www.nids.mod.go.jp、dl.ndl.go.jp（JavaScript表示で本文が取れないことが多い）、www.britannica.com・www.iwm.org.uk（ボット拒否の403で開けない）、encyclopedia.ushmm.org、www.dhm.de、www.archives.gov（転送されることがあるので `-L`）、commons.wikimedia.org・upload.wikimedia.org（写真用。`photos.md`）。
- どの方法でも内容を確認できなかった資料は「確認できていない」として扱い、概要欄に載せない。
- 権限の確認で拒否された取得は、別の経路で回避しない（サブエージェントにもそう指示し、回避した報告があれば最終報告に書いて、その内容は使わない）。

## 動画・音声ツール
ffmpeg／ffprobe、python3（numpy・PIL）、node、Playwright＋Chromium がインストール済み。pip・npm のパッケージ取得は可能（three.js は npm で入れて node_modules から読む。CDN は使えない）。Blender は無い。日本語フォントは `/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc`。Skill「anthropic-skills:video-making」はこの環境に無いので使わない。

## 動画の作り方の実例（参照用）
リポジトリの別ブランチ `claude/clever-bardeen-cuvxxe` に、完成例がある。作業ツリーに取り出すだけで、そのブランチへは push しない：

```
git fetch origin claude/clever-bardeen-cuvxxe && git checkout FETCH_HEAD -- work_daitoa_43 work_germany_33
```
（すでに作業ディレクトリにあるときは不要。取り出すと `git status` に出るが、`state.py save` は作業ディレクトリ以外に触れないので問題ない。）

- `work_daitoa_43/`（大東亜戦争 第43回 レイテ沖海戦）：`render.py`＝PIL＋numpy の透視投影による疑似3Dレンダラ、`tts_aq.mjs`＝AquesTalk の音声合成、`mix_lines.py`＝音声のミックスと実測タイムライン、`build.sh`＝音声→4並列レンダリング→MP4、`lines.json`＝台本データ、`README_音声.txt`＝手順。写真を重ねる仕組み（`render.py` の `photo_cards`／`pin_cards`、`photos.json`＝写真カードの設定、`assets/`＝画像と `CREDITS.md`、`make_script_txt.py`＝読み上げ台本の作成）もある。
- `work_germany_33/`（WW2ドイツ 第33回 スターリングラード攻防戦。より新しい共通の仕組み）：東部戦線の地図と、近づいたときに地面が消えない描画（`poly_clip`）、両陣営の支配地域の色分け・前線の移動・凡例・軍集団の名札と引き出し線（`render.py` の `FRONT`／`front_at`／`territory`／`draw_land`／`line_clip`／`legend`／`tag_leader`）、包囲・空輸・救援作戦・降伏の表現、冒頭と最後の注意書き（`lines.json` の `notice_open`／`notice_close`）、写真の直前の警告バナー（`photos.json` のカードの `"warn"`）、人数の棒グラフの結果パネル（`result_title`／`result_items`）、字幕・ラベルのはみ出し防止（`fit_font`）、次回予告の板（`next_card`）、概要欄・読み上げ台本・`assets/CREDITS.md` の書き方の実例。
- 地図と部隊の動きはその回専用なので、テーマごとに作り直す。仕組み・注意書き・結果パネル・字幕のはみ出し防止などは流用してよい（作業ディレクトリにあれば流用。無ければ同様に自作する）。1080×1920×30fps×60秒のレンダリングは4並列で約1分。

## 音声（AquesTalk）
- ゆっくりボイス（AquesTalk、旧ライセンス版 Win32 DLL を npm「aquestalk.js」が Node 内で実行する方式）で作る。ナレーション＝女声2（f2）、登場人物の言葉＝中性（imd1）。速度は標準の100から始める（合計が55〜62秒になるよう90〜110の範囲で調整してよい。台本を短くする方を優先する）。
- 準備：`sh series/tools/setup_tts.sh`（`/tmp/aq` に入れる。インストールスクリプトは実行しない）。合成：`sh series/tools/tts.sh lines.json audio 100`。ミックス：`python3 series/tools/mix_lines.py lines.json audio out`（`out/voice.wav` と `out/timings.json`）。
- lines.json は台本順の `{"lines":[{"id":1,"voice":"女声2"または"中性","display":"字幕","reading":"読み上げ用テキスト（ひらがな・カタカナ）"}, …]}`。
- AquesTalk の著作権は株式会社アクエストに帰属する。使用許諾書の条件に従い、動画の最後の場面と概要欄に「音声：AquesTalk（株式会社アクエスト）」を必ず入れる。収益化など商用利用はアクエスト社のライセンス規定（https://www.a-quest.com/licence.html）の確認が必要なので、最終報告で一言触れる。
- **代用手順**：AquesTalk の実行が失敗した場合や、権限の確認で止まった場合は、回避しようとせず、pyopenjtalk（Open JTalk、HTSボイス「Mei」。`python3 -m venv /tmp/tts && /tmp/tts/bin/pip install -q pyopenjtalk numpy`）で女声を作り、中性の声は音の高さを8半音下げて代用し、その旨と原因を最終報告に書く。その場合のクレジットは「音声：Open JTalk（HTSボイス「Mei」© Nagoya Institute of Technology, CC BY 3.0）」。
