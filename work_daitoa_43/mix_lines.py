#!/usr/bin/env python3
"""ゆっくりボイスメーカー等で作った「1セリフ1ファイル」の音声（mp3/wav）から、動画用のミックス音声と実測タイムラインを作る。
usage: mix_lines.py lines.json 音声フォルダ out_dir
  音声フォルダには、セリフ番号どおりに 01.mp3, 02.mp3, ... （wav/m4a でも可）を置く。
  環境変数 AUDIO_SPEED=1.25 を付けると、全セリフを1.25倍速にする。
  出力: out_dir/voice.wav  out_dir/timings.json   （tts_mix.py と同じ形式。build.sh が AUDIO_DIR 指定で使う）
"""
import sys, json, os, glob, wave, subprocess
import numpy as np
SR = 48000; GAP = 0.35; HEAD = 0.3
AUDIO_SPEED = float(os.environ.get('AUDIO_SPEED', '1.0'))   # 例: 1.25 で全セリフを1.25倍速（音の高さは変えずに速くする）
lines = json.load(open(sys.argv[1], encoding='utf-8'))['lines']; adir = sys.argv[2]; out = sys.argv[3]
os.makedirs(out, exist_ok=True)

def find(i):
    for pat in (f'{i:02d}.*', f'{i}.*'):
        c = sorted(glob.glob(os.path.join(adir, pat)))
        if c: return c[0]
    sys.exit(f'音声ファイルが見つかりません: セリフ{i} （{adir}/{i:02d}.mp3 など）')

def load(path):
    af = ['-af', f'atempo={AUDIO_SPEED}'] if abs(AUDIO_SPEED - 1.0) > 1e-6 else []
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', path] + af + ['-f', 's16le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    nz = np.where(np.abs(x) > 0.01)[0]          # 前後の無音を削る（0.05秒だけ残す）
    if len(nz): x = x[max(0, nz[0] - int(0.05 * SR)): nz[-1] + int(0.05 * SR)]
    return x

t = HEAD; chunks = [np.zeros(int(HEAD * SR), dtype=np.float32)]; timings = []
for ln in lines:
    x = load(find(ln['id'])); d = len(x) / SR
    timings.append({'id': ln['id'], 'voice': ln['voice'], 'start': round(t, 2), 'end': round(t + d, 2)})
    chunks += [x, np.zeros(int(GAP * SR), dtype=np.float32)]; t += d + GAP
y = np.concatenate(chunks); y = y / max(1e-6, float(np.abs(y).max())) * 0.85
w = wave.open(os.path.join(out, 'voice.wav'), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((y * 32767).astype(np.int16).tobytes()); w.close()
json.dump({'total_sec': round(len(y) / SR, 2), 'lines': timings}, open(os.path.join(out, 'timings.json'), 'w'), ensure_ascii=False, indent=1)
print('total', round(len(y) / SR, 2), 'sec')
