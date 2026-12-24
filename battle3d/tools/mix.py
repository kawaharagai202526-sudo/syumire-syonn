"""語り・曲・効果音を混ぜる。使い方: mix.py <作品> <events.json> <music.wav> <sfx.wav> <out.wav>"""
import json, sys, subprocess, numpy as np, soundfile as sf, os
from scipy.signal import butter, sosfilt, fftconvolve
SR = 48000; W = '/home/user/work'; name, ev, fm, fs, out = sys.argv[1:6]; E = json.load(open(ev)); T = E['T']; n = int(T*SR); db = lambda x: 10**(x/20); rms = lambda a: 20*np.log10(np.sqrt((a**2).mean())+1e-9)
v = np.zeros(n); on = np.zeros(n)
for k, L in E['TL'].items(): a, sr = sf.read(f'{W}/tts/{name}_proc/{k}.wav'); assert sr == SR; i = int(L['a']*SR); m = min(len(a), n-i); v[i:i+m] += a[:m]; on[i:i+m] = 1
v = sosfilt(butter(2, 80, 'high', fs=SR, output='sos'), v); v = v + .30*sosfilt(butter(1, [2300, 5200], 'band', fs=SR, output='sos'), v); env = np.sqrt(np.convolve(v**2, np.ones(4800)/4800, 'same')+1e-9); ref = np.percentile(env[on > 0], 70); g = np.minimum(1.6, (ref/np.maximum(env, ref*.18))**.35); v = v*np.convolve(g, np.ones(2400)/2400, 'same')
r = np.random.default_rng(2); q = int(SR*.35); I = r.normal(size=(q, 2))*np.exp(-np.arange(q)/SR/.055)[:, None]; I = sosfilt(butter(1, [300, 4500], 'band', fs=SR, output='sos'), I, axis=0); I /= np.sqrt((I**2).sum(0)); V = v[:, None]*[1, 1] + .055*np.stack([fftconvolve(v, I[:, c])[:n] for c in (0, 1)], 1); V *= db(-19)/db(rms(V[on > 0]))
def smooth(x, up, dn): # 語りの間だけ下げるための包絡（20ミリ秒ごとに計算）
    h = 960; y = x[::h]; o = np.zeros(len(y)); s = 0.; a, b = 1-np.exp(-.02/up), 1-np.exp(-.02/dn)
    for i, z in enumerate(y): s += (z-s)*(a if z > s else b); o[i] = s
    return np.interp(np.arange(len(x)), np.arange(len(y))*h, o)
look = int(.22*SR); d = smooth(np.concatenate([on[look:], np.zeros(look)]), .10, .55)
def load(f): a, sr = sf.read(f); a = a[:n]; return np.concatenate([a, np.zeros((n-len(a), 2))])
def level(a, tgt, k): # 場面ごとの大きさの差をほどよく縮める
    e = np.sqrt(np.convolve((a**2).mean(1)[::48], np.ones(1500)/1500, 'same')+1e-10); g = (db(tgt)/np.maximum(e, db(tgt-14)))**k; g = np.convolve(np.pad(g, 750, 'edge'), np.ones(1500)/1500, 'valid')[:len(e)]; return a*np.interp(np.arange(n), np.arange(len(g))*48, g)[:, None]
mu = level(load(fm), -21, .45)*db(-1.5); fx = level(load(fs), -23, .55)*db(-3.5); cut = sosfilt(butter(1, [900, 3600], 'band', fs=SR, output='sos'), mu, axis=0); mu = mu - .30*cut*d[:, None]; a = V + mu*db(-8.5*d)[:, None] + fx*db(-9.5*d)[:, None]
print('語りの間: 語り', round(rms(V[on > 0]), 1), '曲', round(rms((mu*db(-8.5*d)[:, None])[on > 0]), 1), '効果音', round(rms((fx*db(-9.5*d)[:, None])[on > 0]), 1), '/ 語りのない間: 曲', round(rms(mu[on == 0]), 1), '効果音', round(rms(fx[on == 0]), 1))
f = int(SR*2.2); a[-f:] *= np.linspace(1, 0, f)[:, None]; sf.write(out + '.raw.wav', a.astype(np.float32), SR, subtype='FLOAT')
p = subprocess.run(['ffmpeg', '-hide_banner', '-i', out + '.raw.wav', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr; I0 = float([l for l in p.split('\n') if 'I:' in l][-1].split()[1]); g = -15.0 - I0; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', out + '.raw.wav', '-af', f'volume={g}dB,alimiter=limit=0.84:attack=4:release=90:level=false', '-c:a', 'pcm_s24le', out], check=True); p = subprocess.run(['ffmpeg', '-hide_banner', '-i', out, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr; print([l.strip() for l in p.split('\n') if 'I:' in l or 'LRA:' in l or 'Peak:' in l][-3:]); os.remove(out + '.raw.wav')
