#!/usr/bin/env python3
"""lines.json と out/timings.json（音声の実測値）から「話者付き読み上げ台本」txt を作る。
usage: make_script_txt.py out_file.txt
"""
import json, sys, os
here = os.path.dirname(os.path.abspath(__file__))
meta = json.load(open(os.path.join(here, 'lines.json'), encoding='utf-8'))
tm = {t['id']: t for t in json.load(open(os.path.join(here, 'out/timings.json'), encoding='utf-8'))['lines']}
out = [os.environ.get('SCRIPT_TITLE') or (meta.get('series', '') + '：' + meta.get('theme', '')) + '　話者付き読み上げ台本', '',
       '女声2＝ナレーション（女性の声）／中性＝登場人物の言葉（声の高さを下げて区別）。',
       os.environ.get('SCRIPT_NOTE', '動画の音声は Open JTalk（HTSボイス「Mei」© Nagoya Institute of Technology, CC BY 3.0）で合成（女声2＝ナレーション、中性＝引用の言葉。中性は同じ声を8半音下げた代用）。'),
       '各セリフの開始〜終了秒は、動画の音声の実測値と一致。', '']
for l in meta['lines']:
    t = tm[l['id']]
    out += [f"【{l['id']}】 {t['start']:.2f}秒〜{t['end']:.2f}秒  声：{l['voice']}"]
    if l.get('speaker'): out.append(f"  話者表示：{l['speaker']}")
    out += [f"  字幕表示用：{l['display']}", f"  読み上げ用：{l['reading']}", '']
open(sys.argv[1], 'w', encoding='utf-8').write('\n'.join(out))
print('wrote', sys.argv[1])
