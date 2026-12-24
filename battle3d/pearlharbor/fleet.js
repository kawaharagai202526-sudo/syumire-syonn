// 1941年12月7日の朝、真珠湾にいた船の位置（m。x=東, z=南）と船首の方位。
// 戦艦・ドック・岸壁の船は当時の配置図にならい、湾の奥の駆逐艦などは、おおよその位置。
const R = 6371000, D = Math.PI / 180;
export const yawOf = az => (90 - az) * D, dirv = az => [Math.sin(az * D), -Math.cos(az * D)];
const off = (p, az, d) => [p[0] + dirv(az)[0] * d, p[1] + dirv(az)[1] * d];
const ROW = 228.5, OUT = 138.5, NW = 44;
const B = { nevada: [1212, -255], arizona: [1036, -100], tennessee: [860, 55], maryland: [684, 210], neosho: [440, 330], california: [190, 600] };
export const SHIPS = {}; const add = (id, m, p, az, o = {}) => { SHIPS[id] = { id, m, x: p[0], z: p[1], az, y: 0, ...o }; };
add('nevada', 'bbN', B.nevada, ROW); add('arizona', 'bbA', B.arizona, ROW); add('vestal', 'vestal', off(B.arizona, OUT, 26.5), 48.5); add('tennessee', 'bbT', B.tennessee, ROW); add('westva', 'bbW', off(B.tennessee, OUT, 33.5), ROW); add('maryland', 'bbM', B.maryland, ROW); add('oklahoma', 'bbO', off(B.maryland, OUT, 33.5), ROW); add('neosho', 'tanker', B.neosho, ROW); add('california', 'bbC', B.california, ROW);
add('detroit', 'cruL', [-26, -773], NW); add('raleigh', 'cruL', [-158, -637], NW); add('utah', 'utah', [-290, -500], NW); add('tangier', 'curtiss', [-422, -363], NW);
add('curtiss', 'curtiss', [-1500, -560], 20); add('medusa', 'vestal', [-1760, -760], 30);
const nest = (id, p, az, ms, gap) => ms.forEach((m, i) => add(id + i, m, off(p, az + 90, (i - (ms.length - 1) / 2) * gap), az)); // 並べてつないだ駆逐艦
nest('dm', [-2080, -1080], 25, ['four', 'four', 'four', 'four'], 10.6); nest('dms', [-2420, -1560], 30, ['four', 'four', 'four', 'four', 'four'], 10.6);
nest('dob', [780, -1120], 62, ['mahan', 'mahan', 'mahan', 'tender', 'mahan', 'mahan'], 13.6); nest('whi', [1220, -1560], 58, ['mahan', 'mahan', 'tender', 'mahan', 'mahan', 'mahan'], 13.6); nest('blu', [240, -1420], 66, ['mahan', 'mahan', 'mahan'], 12.2); nest('mon', [420, -1900], 62, ['mahan', 'mahan', 'mahan'], 12.2); nest('all', [1560, -1130], 54, ['four', 'four'], 11.4);
add('phoenix', 'cru', [1960, -860], 52); add('solace', 'freight', [1330, -720], 58, { tint: [208, 208, 206] });
// ---- 海軍工廠
const dk = [445, 1040], dn = 301.8, da = 31.8; add('helena', 'cru', off(dk, dn, 21), da); add('oglala', 'oglala', off(dk, dn, 41), da + 180);
const pier = (a, b, s, d, t = .5) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]), u = [(b[0] - a[0]) / l, (b[1] - a[1]) / l]; return [a[0] + u[0] * l * t - u[1] * s * d, a[1] + u[1] * l * t + u[0] * s * d]; }, P2 = [[640, 1040], [770, 815]], P3 = [[720, 1110], [850, 880]], P4 = [[790, 1200], [930, 960]], pz = 30;
add('neworl', 'cru', pier(...P3, -1, 19.5, .50), pz); add('sanfran', 'cru', pier(...P3, 1, 19.5, .52), pz + 180); add('honolulu', 'cruL', pier(...P4, 1, 19.5, .55), pz); add('stlouis', 'cruL', pier(...P2, 1, 17.5, .50), pz); add('bagley', 'mahan', pier(...P2, -1, 13.5, .55), pz); add('jarvis', 'mahan', pier(...P4, -1, 15.5, .46), pz + 180);
const qw = [[1000, 1095], [1745, 1552]]; [['rigel', 'freight', .12], ['cummings', 'mahan', .29], ['preble', 'four', .43], ['tracy', 'four', .57], ['ramapo', 'tanker', .77]].forEach(([id, m, t]) => add(id, m, pier(...qw, -1, m === 'freight' ? 18 : m === 'tanker' ? 21 : 14, t), 121.5 + (t > .5 ? 180 : 0)));
[['tautog', 0], ['narwhal', 1], ['dolphin', 2], ['gudgeon', 3]].forEach(([id, k]) => add(id, 'sub', off([1610 + (k >> 1) * 84, 1060 - (k >> 1) * 84], 133, (k % 2 ? 1 : -1) * 13), 43)); add('pelias', 'tender', [1905, 860], 40);
add('castor', 'freight', [1890, 1268], 91); add('sumner', 'oglala', [1890, 1326], 271);
// ドックの中（床にのっている）。いちばん奥（陸側）に駆逐艦2隻、その手前に戦艦ペンシルベニア
const D1 = [266, 1347], ds = 150; add('penn', 'bbP', off(D1, ds, -50), ds, { y: -4.1 }); add('cassin', 'mahan', off(off(D1, ds, 100), 60, -8.4), ds, { y: -9.3 }); add('downes', 'mahan', off(off(D1, ds, 100), 60, 8.4), ds, { y: -9.3 });
add('fdock', 'fdock', [-300, 1235], 330); add('shaw', 'mahan', [-300, 1235], 150, { y: 3.4 });
export const NAMES = { nevada: 'ネバダ', arizona: 'アリゾナ', westva: 'ウェストバージニア', tennessee: 'テネシー', oklahoma: 'オクラホマ', maryland: 'メリーランド', california: 'カリフォルニア' };
// 船を1隻おく。o.dx/dz=ずらす量, roll/pitch（度）, y=上下
export const drop = (x, z) => -(x * x + z * z) / (2 * R);
export function ship(S, q, o = {}) { const s = typeof q === 'string' ? SHIPS[q] : q, x = o.x ?? s.x, z = o.z ?? s.z, k = o.tint || s.tint; S.put(o.m || s.m, [x, drop(x, z) + (o.y ?? s.y ?? 0), z], yawOf(o.az ?? s.az), { id: 'sh_' + s.id, pitch: (o.pitch || 0) * D, roll: (o.roll || 0) * D, burn: o.burn || 0, snow: 0, seed: (s.id.length * 7 + s.id.charCodeAt(0)) % 23, tint: k ? (63 << 24 | k[2] << 16 | k[1] << 8 | k[0]) >>> 0 : undefined }); }
