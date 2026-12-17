# 動画シリーズ定期ジョブ（入口）

「大東亜戦争」（毎週金曜）と「WW2ドイツ」（毎週土曜）の、縦長・約60秒・3D表現・音声付きの解説動画を作る定期ジョブの仕様。
スケジュールタスクの命令文は短い呼び出し文だけにして、決まりごとはすべてこのフォルダに置く（命令文を毎回覚え直さなくてよいようにするため）。

## 起動したら最初にやること
1. 起動文から次の2つを受け取る：`series`（`daitoa`＝大東亜戦争／`germany`＝WW2ドイツ）と `stage`（`all`＝通し／`1`＝前半／`2`＝後半。通常は通しで起動し、後半は通しが止まったときの保険）。
2. リポジトリのルート（この `series/` がある場所）で、次の順に読む：
   1. `common/roles.md` … 役割分担・監査ラウンド・保存・上限に達したとき
   2. `common/flow.md` … 通し・前半・後半の手順（**これに従って進める**）
   3. `{series}/series.md` … そのシリーズ固有の設定・テーマ一覧・追加ルール
3. 各ステップで必要な個別の決まりは、`flow.md` が指すファイルを、その担当のエージェントに「このファイルを読んで従え」とパスで渡す（内容を貼り付けない）。

## ファイル
| ファイル | 内容 |
|---|---|
| `common/roles.md` | 役割分担（Haiku／Sonnet／Opus）、監査は各班最大3ラウンド＋最終監査1回、申し送りファイル、保存と再開、上限に達したとき |
| `common/flow.md` | 通しジョブ・前半ジョブ・後半ジョブの手順（ステップ番号つき） |
| `common/env.md` | 実行環境の前提（Web取得、ツール、音声の準備、参照用の実例） |
| `common/policy.md` | 表現の方針（共通） |
| `common/team-research.md` | ネタ作り班（Haiku・Sonnet・Opus）の仕事 |
| `common/team-build.md` | 作成班（Haiku・Sonnet・Opus）の仕事 |
| `common/team-description.md` | 概要欄班（Haiku・Sonnet・Opus）の仕事 |
| `common/audit-language.md` | 言語監査（3班のOpus監査すべてに含める） |
| `common/photos.md` | 写真の使い方（共通） |
| `common/map.md` | 地図の色分け・前線・部隊名の表示（共通） |
| `common/notices.md` | 注意書き・備考・クレジットの置き場所（共通） |
| `common/delivery.md` | 提出・投稿・最終報告 |
| `daitoa/series.md` | 大東亜戦争：設定・53テーマ・固有ルール |
| `germany/series.md` | WW2ドイツ：設定・55テーマ・固有ルール |
| `tools/` | 道具（下記） |

## 道具（`tools/`）
| コマンド | 用途 |
|---|---|
| `python3 series/tools/state.py n SERIES` | 今回の回の番号 N を求める |
| `python3 series/tools/state.py init／mark／stage／note／show／save／resume …` | 進み具合の記録、`wip/…` ブランチへの保存、後半ジョブでの再開（詳しくは `python3 series/tools/state.py` を引数なしで実行） |
| `sh series/tools/setup_tts.sh` | AquesTalk の準備（最初に一度） |
| `sh series/tools/tts.sh lines.json audio [速度]` | 各セリフの wav を作る |
| `python3 series/tools/mix_lines.py lines.json audio out` | 音声のミックスと実測タイムライン（`out/voice.wav`、`out/timings.json`） |
| `cd /tmp/aq && node k2k.mjs /path/lines.json` | 各 reading の音声記号列（言語監査用） |
| `python3 series/tools/check_video.py out/final.mp4 --timings out/timings.json --frames out/check` | 動画の機械チェックとフレーム書き出し |
| `python3 series/tools/check_spec.py` | 仕様の整合チェック（参照先・開始日と全回数・テーマ一覧・エージェント定義・秘密情報）。プルリクエストと `main` への push で GitHub Actions（`.github/workflows/ci.yml`）が自動で実行する |

## このフォルダの直し方
決まりごとを変えるときは、命令文（スケジュールタスク）ではなく、ここのファイルを直す。次の回から自動で反映される。
