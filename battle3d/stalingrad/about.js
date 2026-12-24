// 「この作品について」の欄と、ページの説明
export default {
  id: 'stalingrad', page: 'スターリングラード3D', title: 'スターリングラードの戦い', head: 'スターリングラード<wbr>の戦い', sub: '1942年7月 — 1943年2月', poster: 67.2,
  lead: 'ヴォルガ川ぞいの工業都市をめぐる、半年あまりの戦い。実際に測った地形の上に、当時の町と部隊の動きを立体で再現しました。約4分40秒、音が出ます。',
  alt: 'スターリングラードの戦いを再現した3D映像。場面の説明は字幕と語りで流れます。',
  search: 'スターリングラードの戦い（1942年7月〜1943年2月）を、実際の地形データの上に再現した、ブラウザで動く3D映像。語り・音楽・字幕つきで約4分40秒。章ごとの再生と、視点の見まわしができる。',
  notes: [
    ['実際のデータを使ったところ', '地面の高さと地面の色は、人工衛星などで測ったデータです。戦後にできた大きなダム湖は、当時の川の形に戻してあります（川の細かい曲がり方は推定です）。'],
    ['推定で作ったところ', '建物の一つ一つの位置や形、部隊の細かい並び、煙や炎は、資料をもとにした推定です。実際の写真や映像ではありません。'],
    ['数字について', ['市民の死者は「約4万人」とされることが多い一方、記録が少なく、はっきりしていません。', '包囲された人数、両軍の損害、捕虜の数にも、いくつかの説があります。画面では、広く使われている数に「約」を付けて示しました。']],
    ['印について', '国や部隊の印は描いていません。両軍は、色と文字で見分けられるようにしました（ドイツ軍は青、ソ連軍は赤）。'],
  ],
  sources: [
    ['E. F. Ziemke, M. E. Bauer「Moscow to Stalingrad: Decision in the East」（米陸軍戦史センター）', 'https://ibiblio.org/hyperwar/USA/USA-EF-Decision/USA-EF-Decision-19.html'],
    ['スターリングラードへの空輸の統計（stalingrad.net）', 'https://stalingrad.net/german-hq/the-stalingrad-airlift/airstat.html'],
    ['スターリングラードの戦い（Wikipedia 英語版）', 'https://en.wikipedia.org/wiki/Battle_of_Stalingrad'],
    ['スターリングラード爆撃（Wikipedia 英語版）', 'https://en.wikipedia.org/wiki/Bombing_of_Stalingrad'],
    ['市民への影響（Wikipedia 英語版）', 'https://en.wikipedia.org/wiki/Battle_of_Stalingrad%27s_impacts_on_civilians'],
    ['ピトムニク飛行場（Wikipedia 英語版）', 'https://en.wikipedia.org/wiki/Pitomnik_Airfield'],
  ],
  credits: [
    '地形: Copernicus DEM GLO-30（© DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA; all rights reserved）、Mapzen Terrain Tiles（AWS）',
    '衛星画像: Sentinel-2 cloudless – https://s2maps.eu by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016 &amp; 2017)、NASA Blue Marble',
    '海岸線・川: Natural Earth',
    '語り: 合成音声（Qwen3-TTS）　音楽・効果音: このために作ったもの（FluidR3 GM 音源）',
    '文字: Zen Kaku Gothic New、しっぽり明朝（SIL Open Font License）',
  ],
};
