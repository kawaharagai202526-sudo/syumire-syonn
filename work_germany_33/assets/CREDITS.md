# 画像クレジットと出典（WW2ドイツ 第33回 スターリングラード攻防戦 試作）

使用画像は Wikimedia Commons 上で「Public domain（パブリックドメイン）」と表示されているものです（2026-12-11 にファイルページのライセンス欄を確認）。
Commons の表示を確認しただけで、各国の法的判断を保証するものではありません。**公開に切り替える前に、12/17 の見直しで再確認してください。**

| # | 動画での使用場面 | Commons ファイル | ライセンス確認メモ |
|---|---|---|---|
| 1 | 0:42ごろ 降伏（全画面 約3秒） | [File:Field Marshal Paulus, General Heitz and other German officers of the 6th Army after its surrender.jpg](https://commons.wikimedia.org/wiki/File:Field_Marshal_Paulus,_General_Heitz_and_other_German_officers_of_the_6th_Army_after_its_surrender.jpg) | Commons表示=PD-Russia（作者不明・無名著作物。1943年2月4日の撮影とされる）。画像内の軍帽・勲章の記章は小さく、鉤十字の形は判別できない（Opus監査：判別できる記章なし） |

**【要再確認・必須】** この写真のファイルページには「PD-Russia」（作者不明の無名著作物）のタグしかなく、**米国でのPDの根拠タグ（PD-1996など）がありません**。出典は二次サイト（erenow.net）で、最初の公表元も書かれていません。
推測：1943年ごろにソ連で無名のまま公表されたものなら、1996年時点でロシアで保護が切れており、米国でもPDになる可能性が高い（URAAの考え方）。ただしページ上で確認できていません。→ 公開前（12/17の見直し）までに最初の公表の事実を確認する。確認できなければ写真なしにする。
下の「使わなかった候補」の基準（米国PDの根拠が確認できないものは使わない）と、この写真の扱いは一貫していません。試作では「撮影日が分かっている・作者不明で保護期間切れの理由が明確」という点で例外的に使いましたが、本番の自動実行では、**米国PDの根拠が確認できない写真は使わない**ことにします。

## 使わなかった候補と理由（ライセンス確認の記録）
- `Soviet infantry in the Red October factory.jpg`：Commons表示はPDだが、作者不明・撮影日不明（Date「?」）で、ページに「米国でのPDの根拠タグ」が無い → 根拠が確認できないため不使用。
- `Pavlov's House.jpg`：PD-RU-exempt（公文書・報道扱い）タグだが、建物の写真に当てはまるか疑わしい → 不使用。
- `Soviet marines-in the battle of stalingrad volga banks.jpg`：「ソ連の軍の撮影者が撮ったので政府のもの」という説明のみ → 不使用。
- `Stalingrad - ruined city.jpg`：撮影者がゲオルギー・ゼリマ（1984年没）と書かれているのに「1956年より前に作者が死亡」のタグが付いており、矛盾 → 不使用。
- `German pows stalingrad 1943.jpg`：書籍のスキャンで、ライセンス欄がファイルページに無い → 不使用。
- ドイツ連邦公文書館（Bundesarchiv）およびRIAN archive の写真：CC BY-SA → 不使用（CC BY / BY-SA は使わない方針）。
- `Stalingrad-dead_bodies.jpg` 等、遺体が写る写真：使わない方針（ドイツ編の追加条件）。
- ナチ党・親衛隊幹部の肖像：この回は本文でその人物自体を説明しないため不使用。

## 注意点
- 画像は動画用に幅1280pxへ縮小したものを `assets/` に置いています（原画はリンク先）。
- Wikimedia Commons の API は連続アクセスで 429（アクセス制限）が続いたため、ファイルページの通常表示（HTML）を間隔を空けて取得して確認しました。User-Agent は個人情報を含まない汎用の名前（HistoryShortVideo）です。
