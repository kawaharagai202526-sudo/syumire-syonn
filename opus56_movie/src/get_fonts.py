"""画面の文字に使うフォント（どちらも SIL Open Font License）を Google Fonts から取ってくる。"""
import os, re, urllib.request
OUT = os.environ.get('OM_FONTS', os.path.dirname(os.path.abspath(__file__)) + '/../fonts'); os.makedirs(OUT, exist_ok=True)
for name, q, w in [('MPLUSRounded1c', 'M+PLUS+Rounded+1c', 700), ('MPLUSRounded1c', 'M+PLUS+Rounded+1c', 800), ('MPLUSRounded1c', 'M+PLUS+Rounded+1c', 900), ('JetBrainsMono', 'JetBrains+Mono', 700)]:
    p = f'{OUT}/{name}-{w}.ttf'
    if os.path.exists(p): continue
    css = urllib.request.urlopen(urllib.request.Request(f'https://fonts.googleapis.com/css2?family={q}:wght@{w}', headers={'User-Agent': 'Mozilla/4.0'}), timeout=30).read().decode()      # 古い名乗り方をすると、分割されていない ttf が返る
    open(p, 'wb').write(urllib.request.urlopen(re.findall(r'url\((https://[^)]+)\)', css)[0], timeout=60).read()); print(p)
