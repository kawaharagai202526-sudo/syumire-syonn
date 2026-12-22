"""光の設計（空の光・窓・日ざし）と、光の地図の焼き込み。"""
import os, time, hashlib, numpy as np
from physlib import BUILD
SUN_D = np.array([-.36, -.78, .51]); SUN_D /= np.linalg.norm(SUN_D); SUN_C = np.array([1.0, .79, .54]) * 4.9
_e1 = np.cross([0, 0, 1], SUN_D); _e1 /= np.linalg.norm(_e1); _e2 = np.cross(SUN_D, _e1); GS = 1 / 222.; CEN = np.array([2., -6., 104.])
def set_env(r): r.env(up=(.44, .50, .62), mid=(.33, .35, .39), down=(.21, .20, .19), kd=(-.60, -.60, .53), ka=.46, kb=.62, kL=(2.75, 2.90, 3.10), fd=(.80, -.55, .22), fcos=.80, fL=(.60, .60, .60))
def set_sun(r, gobo, sw=(0., 0.), k=1.): r.sun(SUN_D, SUN_C * k, ang=.0085, gobo=gobo, gs=GS, gu=.5 - CEN @ _e1 * GS, gv=.5 - CEN @ _e2 * GS, s1=sw[0], s2=sw[1])
def probes_grid(): return np.arange(-60, 61, 5.), np.array([-46, -34, -26, -20, -15, -11, -7.5, -4.5, -2.2, -.8]), np.r_[.6, np.arange(4, 210, 5.)]
def light(S, q='final'):
    r = S.r; set_env(r); set_sun(r, S.T['gobo']); key = hashlib.md5(open(os.path.dirname(os.path.abspath(__file__)) + '/scene.py', 'rb').read() + open(__file__, 'rb').read() + open(BUILD + '/tuned.json', 'rb').read() + q.encode()).hexdigest()[:10]; f = f'{BUILD}/bake_{key}.npz'
    if os.path.exists(f): r.load(f); print('bake: cached'); return
    t = time.time(); n = dict(draft=(16, 48, 2), final=(64, 256, 4))[q]; r.bake(*n); print('bake', round(time.time() - t, 1), 's'); t = time.time(); r.probes(*probes_grid(), n=512 if q == 'draft' else 2048); print('probes', round(time.time() - t, 1), 's', flush=True); r.save(f)
