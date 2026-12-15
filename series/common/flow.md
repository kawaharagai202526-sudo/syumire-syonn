# 前半・後半の流れ

1回の制作を2つのジョブに分ける（5時間の利用枠に収めるため）。
- **前半ジョブ（stage=1）**：毎週 金曜（大東亜戦争）／土曜（WW2ドイツ）の23:00 JST。調査・台本・音声・概要欄の下書きまで。
- **後半ジョブ（stage=2）**：翌日の 04:30 JST（利用枠のリセット後）。映像・監査・提出・投稿。前半の続きを `wip/{series}-{NN}` から取り出して行う。後半は「保存された未完了の作業を続ける」ジョブなので、前半が途中で止まっていたときもここから続ける。

回の番号 N は前半ジョブが日付で決める。後半ジョブは日付ではなく、保存（`state.py resume`）から N を知る。
各ステップの後は、必ず `state.py mark` → `state.py save`（`roles.md`）。以下、`SERIES`＝series の値、`NN`＝N の2桁。

## 前半ジョブ（stage=1）

0. **N の決定**：`python3 series/tools/state.py n SERIES`。
   - `status` が `before_start` → 「開始前」とだけ報告して終了。`finished` → 「全◯本のシリーズが完了した」と報告して終了。
   - `existing_wip` が true（この回の保存がすでにある）→ 新規に始めず、後半ジョブの手順（下記の 0〜）で `resume` から続ける。stage が done の保存（完成済みの回、または開始前の試作）があるときは、`resume` が「完了済み」を返して終了する（作り直したいときは、ユーザーがその `wip/SERIES-NN` を消す）。`resume` は stage が done の wip を飛ばし、未完了のもののうち N が最大のものを取り出す。
1. **準備**：`state.py init SERIES N`。`sh series/tools/setup_tts.sh`（AquesTalk。失敗したら `env.md` の代用手順）。`env.md` に従い、参照用の実例（`work_daitoa_43`・`work_germany_33`）を取り出す。あわせて、申し送りファイル（`wip/handoff-SERIES`。無ければ不要）を取り出し、各班に自分の班のファイルを読ませる（`roles.md`）。
   - **保存の動作確認**：init の直後に `state.py save SERIES N "開始"` を実行する。push に失敗したとき（定期ジョブのセッションにこのリポジトリが「許可リポジトリ」として付いていないと、git プロキシが push を拒否する。2回目の実行〔WW2ドイツ第2回の前半、12/12〕で実際にそうなった）は **一括モード**にする：
     - 後半の手順（下の「後半ジョブ」の 1〜6）も同じセッションで**最後まで**続ける。保存できない以上、途中で打ち切ると作業が消える。「後半まで同じセッションでは無理」と自分で判断して止めない（上限に達したときだけ、`roles.md` の手順で止める）。
     - 以後 `save` は試さない（エラーなら無視）。代わりに、**ステップごとの成果物を SendUserFile（status: proactive）で送る**（調査メモ・台本は `s1.script` の後、音声・概要欄の下書きは前半の締めで、監査の指摘一覧も監査のたびに。ファイル名に「_仮」）。止まったときにもその時点の成果物を送ってから終了する。
     - サブエージェント（特に Opus 監査）は前面で呼び（`run_in_background: false`）、結果が戻るまで待つ。`sleep` を繰り返して様子を見たり、催促のメッセージを送ったりしない。
     - 最終報告に「保存できなかったため一括モードで実行した」と原因つきで書く。後半ジョブは `resume` で何も見つからず、終了する。上限で止まったときの救済ができない点も報告に書く。
   - **リポジトリが作業環境に無いとき**：`mcp__claude-code-remote__add_repo`（owner=kawaharagai202526-sudo、repo=syumire-syonn、access=push）で追加してから clone する。`add_repo` のツールがセッションに無い、または追加できないときは、読み取りだけの clone（`git clone https://github.com/kawaharagai202526-sudo/syumire-syonn`）で進め、`save` は一括モードの扱いにする（12/12 の実行では `add_repo` が無かった）。
2. **[s1.research]** ネタ作り班 Haiku：`team-research.md` の「Haiku」→ `work_SERIES_NN/research.md`。
3. **[s1.script]** ネタ作り班 Sonnet：`team-research.md` の「Sonnet」→ `script.md`（60秒の台本）。
4. **[s1.audit_script]** ネタ作り班 Opus 監査（最大3ラウンド、言語監査を含む）。指摘は Sonnet が直す。
5. **[s1.lines]** 作成班 Haiku：`lines.json` とシーン別タイムライン（`team-build.md` の「Haiku」）。
6. **[s1.audio]** 作成班 Sonnet：音声（`audio/`、`out/voice.wav`、`out/timings.json`。55〜62秒）。音声記号列の確認もここで行う（`team-build.md`）。
7. **[s1.refs]** 概要欄班 Haiku：参考資料一覧とタイムスタンプ（`team-description.md`）。
8. **[s1.description]** 概要欄班 Sonnet：概要欄の下書き（`description.txt`）。地図の注記・使用写真の欄は、映像が完成するまで「予定」と書いておく。
9. **[s1.audit_description]** 概要欄班 Opus 監査（前半の分：最大2ラウンド。URL・書誌・台本との対応・言語監査）。
10. **前半の締め**：`state.py stage SERIES N 1_done` → `save`。読み上げ台本（`make_script_txt.py` の形式）と概要欄（下書き）を SendUserFile（status: proactive）で送る（ファイル名に「_仮」を付ける）。
11. **前半の報告**：最終返信に短く（テーマ名、台本の字幕全文、監査の結果と未解決の指摘、次の手順は後半ジョブ）。報告材料は `state.py note` に書き残す。

## 後半ジョブ（stage=2）

0. **再開**：`python3 series/tools/state.py resume SERIES`。
   - `found` が false → 「再開するものなし（または完了済み）」と報告して終了。
   - ただし、ユーザーが stage が `done` の回のやり直しを指示したときは、終了せずに次のとおり再開する：`git fetch origin wip/SERIES-NN` → `git checkout FETCH_HEAD -- work_SERIES_NN` で作業ディレクトリを取り出し、`python3 series/tools/state.py stage SERIES N 2_running` に戻して、未完了のステップから続ける（mp4・フレームは保存されないので映像は作り直す。音声と台本は保存されている）。
   - true → `path` に作業ディレクトリが復元される。`done_steps` を見て、**未完了のステップから**続ける。`stage` が `1_running` なら前半の残りのステップ（上の 2〜10）から。
   - あわせて `setup_tts.sh` と `env.md` の参照用の実例の取り出しを行う（前半と同じ）。申し送りファイルの取り出し（`roles.md`）も前半と同じ。
1. **[s2.build]** 作成班 Sonnet：映像を作る（写真の取得と確認、地図、字幕、注意書き、結果パネル。`team-build.md`）。最初に完成したら、**監査の前に**仮版を SendUserFile（status: proactive）で送る（ファイル名に「_仮」）。
2. **[s2.audit_video]** 作成班 Opus 監査（最大3ラウンド）。先に `check_video.py` を走らせて結果を渡す。指摘は Sonnet が直し、作り直す。3ラウンドで未合格のときは、`roles.md` に従い、許可をもらえなかった箇所を削除して完成させる（削除でも完成できないときは中断して報告）。
3. **[s2.desc_final]** 概要欄班：Sonnet が、地図の注記・使用写真・タイムスタンプを完成動画に合わせて更新 → Opus の最終ラウンド（映像との一致と言語監査）。3ラウンドで未合格のときは、許可をもらえなかった箇所を除外して完成させる（`roles.md`）。
4. **[s2.final_audit]** 最終監査（+1回）：どれかの班が3ラウンドで未合格だった回だけ行う。除外を終えて完成した版に対して、3班とも Opus が行い、投稿の可否を決める（`roles.md`）。3班とも3ラウンド以内に合格した回は不要。否決のときは、投稿せず、ユーザーに報告して動画・音声・概要欄・読み上げ台本を渡す。
5. **[s2.deliver]** 提出（`delivery.md` の 4-1）。
6. **[s2.post]** 投稿（`delivery.md` の 4-2。条件を満たすときだけ）。
7. **[s2.handoff]** 申し送りファイル（`roles.md`）：各班の Sonnet が書き直し、Opus が3ファイルを1回で確認し、`wip/handoff-SERIES` に保存する。投稿の判断が終わったあと、最終報告の前に行う。
8. **[s2.report]** `state.py stage SERIES N done` → `save`。全体の最終報告（`delivery.md` の 4-3。前半の `state.py note` も使う）。

## 手動での再実行
ユーザーが後半ジョブ（stage=2）を手動で再実行したときも、同じ手順で、保存の続きから進む。
