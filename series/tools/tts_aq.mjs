import fs from 'fs';
import { load as loadAq } from 'aquestalk.js';
import { load as loadK2K } from 'kanji2koe-openjtalk';
const [,, linesPath, outDir, speedArg, onlyId] = process.argv;
const speed = Number(speedArg || 100);
const lines = JSON.parse(fs.readFileSync(linesPath, 'utf8')).lines.filter(l => !onlyId || String(l.id) === onlyId);
const VOICE = { '女声2': 'f2', '中性': 'imd1' };
fs.mkdirSync(outDir, { recursive: true });
const k2k = await loadK2K(); const cache = {};
for (const l of lines) {
  const v = VOICE[l.voice]; cache[v] ||= await loadAq(v);
  const wav = cache[v].run(k2k.convert(l.reading), speed);
  fs.writeFileSync(`${outDir}/${String(l.id).padStart(2, '0')}.wav`, wav);
}
for (const v of Object.values(cache)) await v.destroy();
