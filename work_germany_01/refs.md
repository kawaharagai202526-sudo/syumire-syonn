# WW2ドイツ 第1回：ナチ党政権成立・ヒトラー首相就任（1933）　参考資料・タイムスタンプ

作成：データ管理（Haiku）。閲覧日は 2026-12-19。ここに載せたものは、本文を開いて内容を確認したものだけ。

## 1. 参考資料・文献（番号順）

1. DHM「LeMO Zeitstrahl」（ドイツ歴史博物館）「Ernennung Hitlers zum Reichskanzler」https://www.dhm.de/lemo/kapitel/ns-regime/etablierung-der-ns-herrschaft/ernennung-hitlers-zum-reichskanzler（閲覧日 2026-12-19）
2. DHM「LeMO Zeitstrahl」（ドイツ歴史博物館）「Reichstagswahl 1933」https://www.dhm.de/lemo/kapitel/ns-regime/etablierung-der-ns-herrschaft/reichstagswahl-1933（閲覧日 2026-12-19）
3. United States Holocaust Memorial Museum「Hitler Comes to Power」https://encyclopedia.ushmm.org/content/en/article/hitler-comes-to-power（閲覧日 2026-12-19）
4. Wikipedia（英語版）「Adolf Hitler's rise to power」https://en.wikipedia.org/wiki/Adolf_Hitler%27s_rise_to_power（閲覧日 2026-12-19）【二次資料】
5. Wikipedia（英語版）「July 1932 German federal election」https://en.wikipedia.org/wiki/July_1932_German_federal_election（閲覧日 2026-12-19）【二次資料】
6. Wikipedia（英語版）「November 1932 German federal election」https://en.wikipedia.org/wiki/November_1932_German_federal_election（閲覧日 2026-12-19）【二次資料】
7. Wikipedia（英語版）「March 1933 German federal election」https://en.wikipedia.org/wiki/March_1933_German_federal_election（閲覧日 2026-12-19）【二次資料】
8. Wikipedia（英語版）「Hitler cabinet」https://en.wikipedia.org/wiki/Hitler_cabinet（閲覧日 2026-12-19）【二次資料】
9. Wikipedia（英語版）「Weimar Republic」https://en.wikipedia.org/wiki/Weimar_Republic（閲覧日 2026-12-19）【二次資料】
10. Wikipedia（日本語版）「パウル・フォン・ヒンデンブルク」https://ja.wikipedia.org/wiki/%E3%83%91%E3%82%A6%E3%83%AB%E3%83%BB%E3%83%95%E3%82%A9%E3%83%B3%E3%83%BB%E3%83%92%E3%83%B3%E3%83%87%E3%83%B3%E3%83%96%E3%83%AB%E3%82%AF（閲覧日 2026-12-19）【二次資料】

注：
- 1〜3 は公的機関・博物館の資料。4〜10 は Wikipedia（二次資料）。
- 3 は「ヒトラーは直接選ばれたのではなく、大統領により任命された」（"not directly elected"）の確認に使った。
- 10 は 1933年1月30日 11時15分の任命と、2月1日の国会解散（ヒトラーの要請）の確認に使った。「要請」は 10 だけが根拠で、DHM（2）は「任命の2日後に解散」を裏づける。概要欄の補足に、その旨を書く。
- 1932年11月の書簡（Industrielleneingabe）の日付は未確認のため、資料に載せず、台本でも使わない。
- 参考：DHM は本文を curl（-L）で取得した。WebFetch は転送で失敗した。
- 写真は使っていないため、「使用した写真」欄は不要。

## 2. 動画内の各シーン開始秒（概算）

出典：`timeline.json` の各シーンと、`script.md` の時刻見出し（概算）。`timeline.json` には start/end の項目が無いため、開始秒は `script.md` の見出し（【1】0〜7秒 など）から取った。音声の実測値（`out/timings.json`）ができたら、この表を差し替える。

| No. | 開始秒 | 終了秒（概算） | 場面（role） |
|---|---|---|---|
| 1 | 0 | 7 | タイトル（title） |
| 2 | 7 | 16 | 背景：恐慌と不安定な政治（bg） |
| 3 | 16 | 26 | 背景：1932年7月の選挙（elec） |
| 4 | 26 | 32 | 首相の座をめぐって（refuse） |
| 5 | 32 | 40 | 保守派の思惑（motive） |
| 6 | 40 | 51 | 1933年1月30日の任命（appoint） |
| 7 | 51 | 57 | 2月1日の国会解散（dissolve） |
| 8 | 57 | 62 | 次回予告（next） |

- 終了秒は次のシーンの開始秒と同じ。最後の 62 秒は概算の全長。
- 実測に差し替えるとき、開始秒は `mix_lines.py` の `timings.json` から取る。
