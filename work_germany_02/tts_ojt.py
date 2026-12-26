#!/usr/bin/env python3
"""AquesTalk の代用（series/common/env.md）。使い方: tts_ojt.py lines.json 出力フォルダ [速度=100] [id]
女声2＝Open JTalk（HTSボイス Mei）、中性＝同じ声を8半音下げる。"""
import json, sys, wave, os
import numpy as np, pyopenjtalk
lines = json.load(open(sys.argv[1], encoding='utf-8'))['lines']
out = sys.argv[2]; os.makedirs(out, exist_ok=True)
speed = float(sys.argv[3]) / 100 if len(sys.argv) > 3 else 1.0
only = sys.argv[4] if len(sys.argv) > 4 else None
for l in lines:
    if only and str(l['id']) != only: continue
    x, sr = pyopenjtalk.tts(l['reading'], speed=speed, half_tone=-8.0 if l['voice'] == '中性' else 0.0)
    x = np.clip(x, -32768, 32767).astype(np.int16)
    with wave.open(f"{out}/{int(l['id']):02d}.wav", 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes())
