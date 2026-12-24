"""模型の一覧をつくって world_ph に書き出す。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../tools')
from basem import *; import planes as PL; from bake import PackW
def spray(seed): # 船首の波しぶき
    M = Mesh(); r = np.random.default_rng(seed)
    for _ in range(90): a = r.uniform(-1.2, 1.2); d = r.uniform(.5, 6); h = r.uniform(0, 1) * 3.2 * np.exp(-d * .22); c = np.array([-d * .9, h, a * d]); s = r.uniform(.05, .22); u = r.normal(size=3); u /= np.linalg.norm(u); v = np.cross(u, r.normal(size=3)); v /= np.linalg.norm(v); M.quad(c - u*s - v*s, c + u*s - v*s, c + u*s + v*s, c - u*s + v*s, (236, 240, 242), 'foam')
    return M
def hawtree(seed): # 枝を広げた木（キアヴェ・モンキーポッドの形）
    r = np.random.default_rng(seed); M = Mesh(); h = 5.5 + 1.6 * seed; M.cyl((0, -.4, 0), (r.uniform(-.5, .5), h * .55, r.uniform(-.5, .5)), .34, .22, (92, 80, 66), 'wood', 7); g0 = np.array([(82, 100, 52), (74, 96, 46), (96, 104, 60)][seed % 3], float)
    for k in range(4): a = k * 1.7 + r.uniform(0, 1); M.cyl((0, h * .45, 0), (np.cos(a) * h * .45, h * .82, np.sin(a) * h * .45), .16, .07, (92, 80, 66), 'wood', 5)
    for k in range(150): a = r.uniform(0, 6.28); q = np.sqrt(r.uniform(0, 1)) * h * .78; y = h * (.72 + .30 * (1 - (q / (h * .78)) ** 2) * r.uniform(.4, 1.)) + r.uniform(-.3, .3); c = np.array([np.cos(a) * q, y, np.sin(a) * q]); s = r.uniform(.5, 1.05); u = np.array([r.normal(), r.normal() * .35, r.normal()]); u /= np.linalg.norm(u); v = np.cross(u, r.normal(size=3)); v /= np.linalg.norm(v); M.quad(c - u*s - v*s*.7, c + u*s - v*s*.7, c + u*s*.8 + v*s*.7, c - u*s*.8 + v*s*.7, tuple(np.clip(g0 * r.uniform(.72, 1.28), 0, 255)), 'leaf')
    return M
def pile(seed): # 野積みの資材
    M = Mesh(); r = np.random.default_rng(seed + 50)
    for k in range(9): x, z = (k % 3 - 1) * 5.4 + r.uniform(-.6, .6), (k // 3 - 1) * 4.2 + r.uniform(-.5, .5); h = r.uniform(.9, 2.8); M.box((x, h/2, z), (r.uniform(2.6, 5), h, r.uniform(1.8, 3.6)), tuple(np.array([(128, 104, 76), (104, 100, 94), (118, 86, 66), (92, 98, 92)][r.integers(4)]) * r.uniform(.8, 1.15)), 'wood' if r.random() < .5 else 'paint')
    [M.cyl((-7, .45 + .8 * j, 8 + i * .95 + .45 * j), (7, .45 + .8 * j, 8 + i * .95 + .45 * j), .44, .44, (92, 80, 72), 'steel', 8) for j in range(2) for i in range(4 - j)]; return M
def buoy(): M = Mesh(); M.cyl((0, -1, 0), (0, 1.0, 0), 1.6, 1.6, (150, 96, 70), 'paint', 14); return M
def shaft(): M = Mesh(); M.cyl((0, -1, 0), (0, 1, 0), 1, 1, (255, 255, 255), 'fire', 12); return M
def build(P):
    if 'leaf' not in MATS: mat('leaf', .9, 0, .02, 10, 1.4)
    L = Lib(); A = L.add
    for k, f, ao in [('bbP', lambda: battleship('penn', aw=False), 9), ('bbA', lambda: battleship('penn', aw=True), 9), ('bbN', lambda: battleship('nev', 178, 29), 9), ('bbO', lambda: battleship('nev', 178, 29), 9), ('bbT', lambda: battleship('tenn', 190, 29.7), 9), ('bbC', lambda: battleship('tenn', 190, 29.7, True), 9), ('bbW', lambda: battleship('wv', 190, 29.7), 9), ('bbM', lambda: battleship('wv', 190, 29.7, True), 9), ('utah', utah, 8), ('cru', cruiser, 7), ('cruL', lambda: cruiser(168), 7), ('tone', lambda: cruiser(201, J1, J2, True), 7), ('mahan', destroyer, 5), ('four', lambda: destroyer('four'), 4), ('kage', lambda: destroyer('kagero'), 5), ('sub', submarine, 3), ('vestal', auxship, 6), ('tanker', lambda: auxship('tanker'), 7), ('oglala', lambda: auxship('oglala'), 6), ('tender', lambda: auxship('tender'), 6), ('curtiss', lambda: auxship('curtiss'), 6), ('freight', lambda: auxship('freight'), 6), ('launch', launch, 1.5), ('tug', tugboat, 3), ('akagi', carrier, 10), ('hiryu', lambda: carrier('hiryu'), 9), ('shokaku', lambda: carrier('shokaku'), 9), ('york', lambda: carrier('yorktown'), 9), ('kongo', jbattleship, 9), ('midget', midget, 1.5), ('torp', torpedo, 0)]: A(k, f(), ao, False)
    for k, f in [('zero', PL.zero), ('zeroG', lambda: PL.zero(False)), ('kate', PL.kate), ('kateB', lambda: PL.kate(True, 'bomb')), ('kate0', lambda: PL.kate(True, None)), ('kateG', lambda: PL.kate(False)), ('val', PL.val), ('val0', lambda: PL.val(True, False)), ('valG', lambda: PL.val(False)), ('p40', PL.p40), ('p40F', lambda: PL.p40(True)), ('pby', PL.multi), ('b17', lambda: PL.multi('b17')), ('b18', lambda: PL.multi('b18')), ('b17F', lambda: PL.multi('b17', True))]: A(k, f(), 3 if 'b1' not in k and k != 'pby' else 5, False)
    for i in range(4): A(f'wplane{i}', PL.wreckplane(i), 2)
    A('quay', quay(), 4); A('hang0', hangar(64, 56, 12), 10); A('hang1', hangar(76, 62, 14, (186, 180, 162)), 12); A('hang2', hangar(54, 48, 11, (164, 160, 146)), 9)
    for i, (w, l, h) in enumerate([(24, 62, 12), (32, 66, 15), (18, 54, 9), (28, 58, 17), (22, 70, 11), (36, 62, 14)]): A(f'shop{i}', shop(w, l, h, i, [(150, 142, 126), (138, 134, 124), (158, 148, 128), (128, 128, 122), (146, 132, 116), (152, 150, 142)][i]), 9)
    for i, (w, l, h) in enumerate([(42, 132, 19), (52, 104, 22), (34, 148, 15), (46, 88, 18)]): A(f'bigs{i}', shop(w, l, h, i + 11, [(146, 140, 126), (132, 130, 122), (154, 146, 128), (140, 134, 120)][i], [(112, 114, 112), (96, 100, 102), (124, 116, 106), (106, 110, 110)][i]), 12)
    for i, (w, l, h) in enumerate([(9, 22, 6), (12, 30, 7), (8, 14, 5)]): A(f'shed{i}', shop(w, l, h, i + 21, [(150, 142, 124), (134, 132, 126), (120, 116, 104)][i], [(118, 100, 86), (108, 110, 108), (92, 94, 92)][i]), 5)
    for i in range(3): A(f'pile{i}', pile(i), 3)
    for i, (w, l, n) in enumerate([(14, 46, 2), (13, 34, 3), (16, 40, 2)]): A(f'off{i}', office(w, l, n, [(188, 182, 164), (178, 170, 150), (194, 190, 176)][i], [(124, 84, 66), (96, 100, 96), (112, 104, 92)][i], i), 7)
    for i in range(4): A(f'bung{i}', bungalow(i), 3)
    A('tankA', tank(), 8); A('tankB', tank((156, 164, 150)), 8); A('berm', berm(), 2); A('hammer', hammerhead(), 9); A('gantry', gantry(), 5); A('ddock', drydock(), 9); A('fdock', floatdock(), 7); A('wtowerc', watertower(True), 5); A('wtower', watertower(False), 5); A('ctower', ctower(), 5); A('hickt', hicktower(), 6); A('subt', subtower(), 5); A('stackY', SM.stack(58, 2.4, 3), 5); A('radar', radar(), 3); A('van', van(), 2); A('memo', memorial(), 5, False); A('wreckA', arizwreck(), 5, False); A('salv', salvage(), 3, False)
    for i in range(4): A(f'palm{i}', palm(i, 9 + 1.6 * i), 3)
    for i in range(3): A(f'kia{i}', hawtree(i), 3)
    for i in range(2): A(f'spray{i}', spray(i), 0)
    A('buoy', buoy(), 1); A('manS', SM.man((196, 194, 184)), .8); A('manK', SM.man((150, 138, 104)), .8); A('bomb', SM.bomb(), 0)
    M = Mesh(); M.sph((0, 0, 0), .42, (255, 250, 236), 'fire', 8, 5); A('flare', M, 0); M = Mesh(); M.cyl((-4.2, 0, 0), (4.2, 0, 0), .045, .06, (255, 190, 110), 'fire', 5); A('tracer', M, 0)
    for i in range(4): A(f'grass{i}', SM.grass(i, straw=i == 3), 0)
    i = L.write(P); print(len(i), 'models', sum(v['tris'] for v in i.values()), 'tris'); return i
if __name__ == '__main__':
    import time; t = time.time(); P = PackW('/home/user/work/world_ph'); I = build(P); P.close(); print(round(time.time() - t, 1), 's')
