import sys, json, wave, os
import numpy as np, pyopenjtalk
SPEED = float(os.environ.get("TTS_SPEED", "0.85")); GAP = 0.35; HEAD = 0.3
VOICES = {"女声2": dict(half_tone=0.0), "中性": dict(half_tone=-8.0)}
lines = json.load(open(sys.argv[1], encoding="utf-8"))["lines"]; out = sys.argv[2]; os.makedirs(out, exist_ok=True)
sr = 48000; t = HEAD; chunks = [np.zeros(int(HEAD * sr), dtype=np.float32)]; timings = []
for ln in lines:
    x, s = pyopenjtalk.tts(ln["reading"], speed=SPEED, **VOICES[ln["voice"]]); assert s == sr
    x = x.astype(np.float32) / 32768.0; d = len(x) / sr
    timings.append({"id": ln["id"], "voice": ln["voice"], "start": round(t, 2), "end": round(t + d, 2)})
    chunks += [x, np.zeros(int(GAP * sr), dtype=np.float32)]; t += d + GAP
y = np.concatenate(chunks); y = y / max(1e-6, np.abs(y).max()) * 0.85
w = wave.open(os.path.join(out, "voice.wav"), "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
w.writeframes((y * 32767).astype(np.int16).tobytes()); w.close()
json.dump({"total_sec": round(len(y) / sr, 2), "lines": timings}, open(os.path.join(out, "timings.json"), "w"), ensure_ascii=False, indent=1)
print("total", round(len(y) / sr, 2), "sec")
