#!/usr/bin/env python3
"""lines.json と out/timings.json（音声の実測値）から「話者付き読み上げ台本」txt を作る。
usage: make_script_txt.py out_file.txt
"""
import json, sys, os
here = os.path.dirname(os.path.abspath(__file__))
meta = json.load(open(os.path.join(here, 'lines.json'), encoding='utf-8'))
tm = {t['id']: t for t in json.load(open(os.path.join(here, 'out/timings.json'), encoding='utf-8'))['lines']}
out = ['大東亜戦争 第43回：レイテ沖海戦　話者付き読み上げ台本', '',
       '女声2＝ナレーション（女性の声）／中性＝登場人物の言葉（中性の声）。',
       os.environ.get('SCRIPT_NOTE', '動画の音声は Open JTalk（HTSボイス「Mei」）で速度1.05、中性は音の高さを8半音下げて合成（tts_mix.py）。'),
       '各セリフの開始〜終了秒は、動画の音声の実測値と一致。', '']
for l in meta['lines']:
    t = tm[l['id']]
    out += [f"【{l['id']}】 {t['start']:.2f}秒〜{t['end']:.2f}秒  声：{l['voice']}"]
    if l.get('speaker'): out.append(f"  話者表示：{l['speaker']}")
    out += [f"  字幕表示用：{l['display']}", f"  読み上げ用：{l['reading']}", '']
open(sys.argv[1], 'w', encoding='utf-8').write('\n'.join(out))
print('wrote', sys.argv[1])
