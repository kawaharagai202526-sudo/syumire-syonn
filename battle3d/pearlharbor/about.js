// 「この作品について」の欄と、ページの説明
export default {
  id: 'pearlharbor', page: '真珠湾3D', title: '真珠湾攻撃', head: '真珠湾攻撃', sub: '1941年12月', poster: 126.8,
  lead: '日曜日の朝、ハワイの軍港で何が起きたのか。実際に測った地形の上に、当時の港と船、飛行機の動きを立体で再現しました。約5分15秒、音が出ます。',
  alt: '真珠湾攻撃を再現した3D映像。場面の説明は字幕と語りで流れます。',
  search: '真珠湾攻撃（1941年12月）を、実際の地形データの上に再現した、ブラウザで動く3D映像。語り・音楽・字幕つきで約5分15秒。章ごとの再生と、視点の見まわしができる。',
  notes: [
    ['実際のデータを使ったところ', '地面の高さと、地面や海の色は、人工衛星などで測ったデータです。いまの町や空港、あとからできた埋め立て地は取りのぞき、1941年ごろの姿に近づけました。'],
    ['推定で作ったところ', '船や飛行機、建物の細かい形と位置、飛行機の並び方、煙や水しぶきは、資料をもとにした推定です。実際の写真や映像ではありません。'],
    ['日付と時刻について', '攻撃の日の日付と時刻は、ハワイのものです。ハワイの12月7日午前7時55分は、日本では12月8日午前3時25分でした。暗号の電報にある「8日」は、日本の日付です。'],
    ['数字について', ['アメリカ側で亡くなった人の数は、資料によって2390人や2403人とされています。市民の数、沈んだ船や壊れた船の数え方にも、ちがいがあります。', 'オクラホマに当たった魚雷の数や、第二波の飛行機の数にも、いくつかの説があります。', '日本側の64人は、飛行機の乗員55人と、小型潜水艦の乗員9人を合わせた数です。']],
    ['印について', '国や部隊の印は描いていません。両軍は、色と文字で見分けられるようにしました（アメリカ軍は青、日本軍は赤）。'],
  ],
  sources: [
    ['当日の時間の流れ（アメリカ国立公園局）', 'https://www.nps.gov/perl/learn/historyculture/timeline.htm'],
    ['真珠湾攻撃のあらまし（アメリカ国立公園局）', 'https://www.nps.gov/articles/pearlattackww2.htm'],
    ['戦艦の並び Battleship Row（アメリカ国立公園局）', 'https://www.nps.gov/valr/learn/historyculture/battleship-row.htm'],
    ['オパナのレーダー跡（アメリカ国立公園局）', 'https://www.nps.gov/articles/opana-radar-site.htm'],
    ['亡くなった軍人の数（アメリカ国立公園局）', 'https://www.nps.gov/valr/learn/historyculture/military-casualties.htm'],
    ['亡くなった市民の数（アメリカ国立公園局）', 'https://www.nps.gov/valr/learn/historyculture/civilian-casualties.htm'],
    ['「真珠湾作戦に関する計画、命令の要旨」の解説（防衛研究所）', 'https://www.nids.mod.go.jp/publication/senshi/pdf/202204/01-2.pdf'],
    ['真珠湾攻撃（Wikipedia 日本語版）', 'https://ja.wikipedia.org/wiki/%E7%9C%9F%E7%8F%A0%E6%B9%BE%E6%94%BB%E6%92%83'],
    ['真珠湾攻撃（Wikipedia 英語版）', 'https://en.wikipedia.org/wiki/Attack_on_Pearl_Harbor'],
  ],
  credits: [
    '地形: USGS 3DEP（courtesy of the U.S. Geological Survey）、Mapzen Terrain Tiles（AWS。3DEP・SRTM・GMTED2010 は U.S. Geological Survey、ETOPO1 は U.S. National Oceanic and Atmospheric Administration）',
    '衛星画像: Sentinel-2 cloudless – https://s2maps.eu by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016 &amp; 2017)、NASA Blue Marble',
    '語り: 合成音声（Qwen3-TTS）　音楽・効果音: このために作ったもの（FluidR3 GM 音源）',
    '文字: Zen Kaku Gothic New、しっぽり明朝（SIL Open Font License）',
  ],
};
