import sys, json, os, glob, wave, subprocess
import numpy as np
SR = 48000; GAP = 0.35; HEAD = 0.3
lines = json.load(open(sys.argv[1], encoding='utf-8'))['lines']; adir = sys.argv[2]; out = sys.argv[3]; os.makedirs(out, exist_ok=True)
def load(path):
    raw = subprocess.run(['ffmpeg','-loglevel','error','-i',path,'-f','s16le','-ac','1','-ar',str(SR),'-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    nz = np.where(np.abs(x) > 0.01)[0]
    return x[max(0, nz[0]-int(0.05*SR)): nz[-1]+int(0.05*SR)] if len(nz) else x
t = HEAD; chunks = [np.zeros(int(HEAD*SR), dtype=np.float32)]; timings = []
for ln in lines:
    x = load(sorted(glob.glob(os.path.join(adir, f"{ln['id']:02d}.*")))[0]); d = len(x)/SR
    timings.append({'id': ln['id'], 'voice': ln['voice'], 'start': round(t,2), 'end': round(t+d,2)})
    chunks += [x, np.zeros(int(GAP*SR), dtype=np.float32)]; t += d + GAP
y = np.concatenate(chunks); y = y / max(1e-6, float(np.abs(y).max())) * 0.85
w = wave.open(os.path.join(out,'voice.wav'),'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype(np.int16).tobytes()); w.close()
json.dump({'total_sec': round(len(y)/SR,2), 'lines': timings}, open(os.path.join(out,'timings.json'),'w'), ensure_ascii=False, indent=1)
print('total', round(len(y)/SR,2), 'sec')
