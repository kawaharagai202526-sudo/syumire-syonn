"""ナレーションを1行ずつ作る（Qwen3-TTS, Apache-2.0）。基準の声を1つ決め、全行を同じ声で読ませる。使い方: tts.py <作品> [行id,...]"""
import json, sys, os, time, torch, soundfile as sf, numpy as np
from qwen_tts import Qwen3TTSModel
W = '/home/user/work'; name = sys.argv[1]; only = sys.argv[2].split(',') if len(sys.argv) > 2 else None; out = f'{W}/tts/{name}'; os.makedirs(out, exist_ok=True); torch.set_num_threads(int(os.environ.get('TH', 4)))
L = json.load(open(f'{os.path.dirname(os.path.abspath(__file__))}/../{name}/script.json'))['lines']; REF = '歴史をふり返ります。大きな川のほとりに、一つの町がありました。' # 基準の声（ref_m1.wav）で実際に読まれている文と完全に一致させる
m = Qwen3TTSModel.from_pretrained(f'{W}/models/base', device_map='cpu', dtype=torch.bfloat16); P = m.create_voice_clone_prompt(ref_audio=f'{W}/tts/ref_m1.wav', ref_text=REF)
for l in L:
    f = f"{out}/{l['id']}.wav"
    if (only and l['id'] not in only) or (not only and os.path.exists(f)): continue
    t = time.time(); torch.manual_seed(int(os.environ.get('SEED', 21))); w, sr = m.generate_voice_clone(text=l['r'], language='Japanese', voice_clone_prompt=P, max_new_tokens=512); a = np.asarray(w[0], np.float32); sf.write(f + '.tmp.wav', a, sr); os.replace(f + '.tmp.wav', f); print(l['id'], round(len(a)/sr, 2), 's  took', round(time.time()-t, 1), flush=True)
print('all done', flush=True)
