// 読み上げ文の音声記号列を表示する（言語監査・読みの確認用）。
//   node k2k.mjs "読み上げ文" ...        … 引数の文を変換
//   node k2k.mjs lines.json              … lines.json の各 reading を変換して id 付きで表示
import fs from 'fs';
import { load } from 'kanji2koe-openjtalk';
const k = await load();
const args = process.argv.slice(2);
if (args.length === 1 && args[0].endsWith('.json')) {
  for (const l of JSON.parse(fs.readFileSync(args[0], 'utf8')).lines) console.log(String(l.id).padStart(2, '0'), l.voice, '|', k.convert(l.reading));
} else {
  for (const t of args) console.log(k.convert(t));
}
