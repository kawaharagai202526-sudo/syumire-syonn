"""描画プログラムの試し描き用クライアント。JSON風の辞書を送って .ppm → 画像にする"""
import subprocess, numpy as np, json, sys, os
class Kino:
    def __init__(s, worlds, threads=4, log=None): s.p = subprocess.Popen(['/home/user/work/build/kino', worlds, str(threads)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log or sys.stderr); s.m = json.load(open(worlds.split(',')[0] + '/models.json')) if os.path.exists(worlds.split(',')[0] + '/models.json') else {}
    def send(s, d, inst=None, vol=None, light=None, seg=None, stroke=None, poly=None):
        A = [np.zeros((0, w), np.float32) if a is None else np.asarray(a, np.float32).reshape(-1, w) for a, w in ((inst, 36), (vol, 20), (light, 8), (seg, 8), (stroke, 16), (poly, 4))]; d = dict(d); d.update(zip(('ninst', 'nvol', 'nlight', 'nseg', 'nstroke', 'npoly'), [len(a) for a in A])); t = ''.join(('$' + k + ' ' + v if isinstance(v, str) else k + ' ' + ' '.join('%.9g' % x for x in np.atleast_1d(v))) + '\n' for k, v in d.items()) + 'end\n'; s.p.stdin.write(t.encode()); [s.p.stdin.write(a.tobytes()) for a in A]; s.p.stdin.flush(); l = s.p.stdout.readline(); assert l.startswith(b'done'), l
    def close(s): s.p.stdin.close(); s.p.wait()
def look(eye, at, up=(0, 1, 0)): f = np.array(at, float) - eye; f /= np.linalg.norm(f); r = np.cross(f, up); r /= np.linalg.norm(r); return {'cp0': eye, 'cf0': f, 'cr0': r, 'cu0': np.cross(r, f)}
def inst(model, p, yaw=0, pitch=0, roll=0, sc=1., tint=0x3f808080, seed=0., snow=1., burn=0., emis=0., nosh=0):
    cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll); R = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[cp, -sp, 0], [sp, cp, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]]); m = np.concatenate([R * sc, np.array(p, float)[:, None]], 1).ravel(); return np.concatenate([m, m, [model, np.uint32(tint).view(np.float32), emis, seed, snow, burn, nosh, 0, 0, 0, 0, 0]]).astype(np.float32)
def sun(az, el): a, e = np.radians(az), np.radians(el); return (np.sin(a) * np.cos(e), np.sin(e), -np.cos(a) * np.cos(e)) # 方位は北0・東90
def topng(ppm, out, w=None, q=88):
    from PIL import Image; im = Image.open(ppm); im = im if w is None else im.resize((w, round(w * im.height / im.width)), Image.LANCZOS); im.save(out, quality=q); os.remove(ppm)
