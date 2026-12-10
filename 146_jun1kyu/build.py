#!/usr/bin/env python3
"""第146回 情報処理技能検定試験（表計算）準1級 の解答書式を作る。

出力（このファイルと同じフォルダ）:
  index.html                              … コピー＆ダウンロード用のページ（1ファイルで動く）
  第146回_表計算準1級_解答書式.xlsx         … 入力データ入り
  第146回_表計算準1級_解答書式_見出しのみ.xlsx … 見出しと罫線だけ

セルの配置は協会の模範解答と同じにしてある。
  出力形式1 貸室料金計算表     A1:I12
  貸室テーブル                 K2:M7
  出力形式2 会員別請求金額一覧表 O1:X12
  ＯＰ率テーブル               Z2:AA7
  割引率表                     Z9:AA13
  出力形式3                    AC2:AD3

実行: python3 build.py
"""
from __future__ import annotations

import base64
import html
import io
import json
import math
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.utils.indexed_list import IndexedList

HERE = Path(__file__).resolve().parent
EXAM = "第146回（令和8年10月）情報処理技能検定試験（表計算）準1級"
XLSX_NAMES = {
    "data": "第146回_表計算準1級_解答書式.xlsx",
    "blank": "第146回_表計算準1級_解答書式_見出しのみ.xlsx",
    "answer": "第146回_表計算準1級_模範解答.xlsx",
}

# ---------------------------------------------------------------- 問題のデータ
# 番号, 会員名, 貸ＣＯ, 時間, ＯＰ
MEMBERS = [
    (101, "書道愛好会", 13, 7, "A"),
    (102, "健康クラブ", 14, 9, "D"),
    (103, "青少年会議", 13, 6, "B"),
    (201, "演劇研究会", 12, 5, "C"),
    (202, "あすか銀行", 11, 8, "A"),
    (203, "住民相談会", 11, 9, "C"),
    (301, "銀行連合会", 14, 10, "A"),
    (302, "ＪＰＡ住宅", 12, 8, "B"),
]
ROOMS = [(11, "ひまわり", 6286), (12, "カトレア", 5742), (13, "あじさい", 4983), (14, "コスモス", 4817)]
OP_RATES = [("A", "0.027"), ("B", "0.023"), ("C", "0.019"), ("D", "0.015")]
# 問題では「100番台」。表検索（近似一致）で使えるよう、模範解答と同じく数値 100/200/300 にする。
DISCOUNTS = [(100, "0.061"), (200, "0.053"), (300, "0.045")]

HEAD1 = ["番号", "会員名", "貸ＣＯ", "貸室名", "基本単価", "時間", "基本料金", "超過料金", "利用料金"]
HEAD2 = ["番号", "会員名", "利用料金", "光熱費", "ＯＰ", "ＯＰ料金", "割引率", "割引額", "請求金額", "評価"]
LABEL3 = ["利用料金が40,000円以下の請求金額の平均", "割引額が1,900円以上の光熱費の合計"]

# 列幅（Excel の文字数単位）。模範解答の列幅に合わせた目安。
WIDTHS = {
    "A": 5.6, "B": 12.0, "C": 7.8, "D": 10.0, "E": 10.0, "F": 5.7, "G": 10.0, "H": 10.0, "I": 10.0,
    "J": 4.0, "K": 7.8, "L": 10.0, "M": 10.0, "N": 4.0,
    "O": 5.6, "P": 12.0, "Q": 10.0, "R": 7.8, "S": 5.7, "T": 10.0, "U": 7.8, "V": 7.8, "W": 10.0,
    "X": 5.6, "Y": 4.0, "Z": 7.0, "AA": 7.9, "AB": 4.0, "AC": 42.0, "AD": 10.0,
}


# ---------------------------------------------------------------- 模範解答の値（答え合わせ用）
def compute_answers():
    room = {co: (name, price) for co, name, price in ROOMS}
    op = {k: Decimal(v) for k, v in OP_RATES}
    disc = {k: Decimal(v) for k, v in DISCOUNTS}
    t1, t2 = [], []
    for no, name, co, hours, o in MEMBERS:
        rname, price = room[co]
        base = price * 5
        over = math.floor(Decimal(price) * (hours - 5) * Decimal("0.58"))
        use = base + over
        t1.append(dict(no=no, name=name, co=co, rname=rname, price=price, hours=hours, base=base, over=over, use=use))
        heat = int((Decimal(use) * Decimal("0.015") / 10).quantize(Decimal("1"), ROUND_HALF_UP) * 10)
        opf = math.ceil(Decimal(use) * op[o])
        rate = disc[no // 100 * 100]
        d = math.floor((use + heat) * rate)
        t2.append(dict(no=no, name=name, use=use, heat=heat, op=o, opf=opf, rate=rate, disc=d,
                       bill=use + heat + opf - d, ev="＊" if use <= 40000 and opf >= 800 else ""))
    t2.sort(key=lambda r: -r["disc"])  # 割引額の多い順
    bills = [r["bill"] for r in t2 if r["use"] <= 40000]
    avg = int((Decimal(sum(bills)) / len(bills)).quantize(Decimal("1"), ROUND_HALF_UP))
    heat_sum = sum(r["heat"] for r in t2 if r["disc"] >= 1900)
    return t1, t2, avg, heat_sum


# ---------------------------------------------------------------- シートの中身
# 種類: title（表題・結合して中央）, head（中央揃え）, text（左揃え）,
#       num（数値・書式なし）, int（#,##0）, pct（0.0%）
@dataclass
class Cell:
    value: object
    kind: str


@dataclass
class Sheet:
    cells: dict = field(default_factory=dict)    # (行, 列) -> Cell
    borders: dict = field(default_factory=dict)  # (行, 列) -> {"top": "thin"|"medium", ...}
    merges: list = field(default_factory=list)   # (行1, 列1, 行2, 列2)

    def set(self, ref: str, value, kind: str):
        self.cells[parse_ref(ref)] = Cell(value, kind)

    def title(self, rng: str, text: str):
        (r1, c1), (r2, c2) = parse_range(rng)
        self.merges.append((r1, c1, r2, c2))
        self.cells[(r1, c1)] = Cell(text, "title")

    def box(self, rng: str, outer: str = "medium", inner: str = "thin"):
        """範囲に罫線を引く（外枠 outer・内側 inner）。"""
        (r1, c1), (r2, c2) = parse_range(rng)
        for r in range(r1, r2 + 1):
            for c in range(c1, c2 + 1):
                self.borders[(r, c)] = {
                    "top": outer if r == r1 else inner,
                    "bottom": outer if r == r2 else inner,
                    "left": outer if c == c1 else inner,
                    "right": outer if c == c2 else inner,
                }

    @property
    def max_row(self):
        return max(r for r, _ in [*self.cells, *self.borders])

    @property
    def max_col(self):
        return max(c for _, c in [*self.cells, *self.borders])


def parse_ref(ref: str):
    m = re.fullmatch(r"([A-Z]+)(\d+)", ref)
    return int(m.group(2)), column_index_from_string(m.group(1))


def parse_range(rng: str):
    a, b = rng.split(":")
    return parse_ref(a), parse_ref(b)


def col(c: int) -> str:
    return get_column_letter(c)


def build_sheet(mode: str) -> Sheet:
    """mode: data（入力データ入り）/ blank（見出しのみ）/ answer（模範解答の値）"""
    s = Sheet()
    data = mode in ("data", "answer")
    ans = mode == "answer"
    t1, t2, avg, heat_sum = compute_answers()

    # 出力形式1 貸室料金計算表
    s.title("A1:I1", "貸　室　料　金　計　算　表")
    for i, h in enumerate(HEAD1):
        s.set(f"{col(1 + i)}2", h, "head")
    for i, (no, name, co, hours, _op) in enumerate(MEMBERS):
        r = 3 + i
        if data:
            s.set(f"A{r}", no, "num")
            s.set(f"B{r}", name, "text")
            s.set(f"C{r}", co, "num")
            s.set(f"F{r}", hours, "num")
        if ans:
            a = t1[i]
            s.set(f"D{r}", a["rname"], "text")
            for c, k in zip("EGHI", ("price", "base", "over", "use")):
                s.set(f"{c}{r}", a[k], "int")
    s.set("B12", "合　計", "head")
    if ans:
        s.set("F12", sum(a["hours"] for a in t1), "num")
        for c, k in zip("GHI", ("base", "over", "use")):
            s.set(f"{c}12", sum(a[k] for a in t1), "int")
    s.box("A2:I12")

    # 貸室テーブル
    s.set("K2", "＜貸室テーブル＞", "text")
    for c, h in zip("KLM", ("貸ＣＯ", "貸室名", "基本単価")):
        s.set(f"{c}3", h, "head")
    if data:
        for i, (co, name, price) in enumerate(ROOMS):
            s.set(f"K{4 + i}", co, "num")
            s.set(f"L{4 + i}", name, "text")
            s.set(f"M{4 + i}", price, "int")
    s.box("K3:M7", outer="thin")

    # 出力形式2 会員別請求金額一覧表（並べ替えは解答者が行うので、入力データは問題の順）
    s.title("O1:X1", "会　員　別　請　求　金　額　一　覧　表")
    for i, h in enumerate(HEAD2):
        s.set(f"{col(15 + i)}2", h, "head")
    rows2 = t2 if ans else [dict(no=m[0], op=m[4]) for m in MEMBERS]
    for i, a in enumerate(rows2):
        r = 3 + i
        if data:
            s.set(f"O{r}", a["no"], "num")
            s.set(f"S{r}", a["op"], "text")
        if ans:
            s.set(f"P{r}", a["name"], "text")
            for c, k in zip("QRTVW", ("use", "heat", "opf", "disc", "bill")):
                s.set(f"{c}{r}", a[k], "int")
            s.set(f"U{r}", a["rate"], "pct")
            s.set(f"X{r}", a["ev"], "head")
    s.set("P12", "合　計", "head")
    if ans:
        for c, k in zip("QRTVW", ("use", "heat", "opf", "disc", "bill")):
            s.set(f"{c}12", sum(a[k] for a in t2), "int")
    s.box("O2:X12")

    # ＯＰ率テーブル・割引率表
    s.set("Z2", "＜ＯＰ率テーブル＞", "text")
    s.set("Z3", "ＯＰ", "head")
    s.set("AA3", "ＯＰ率", "head")
    s.set("Z9", "＜割引率表＞", "text")
    s.set("Z10", "番号", "head")
    s.set("AA10", "割引率", "head")
    if data:
        for i, (k, v) in enumerate(OP_RATES):
            s.set(f"Z{4 + i}", k, "text")
            s.set(f"AA{4 + i}", Decimal(v), "pct")
        for i, (k, v) in enumerate(DISCOUNTS):
            s.set(f"Z{11 + i}", k, "num")
            s.set(f"AA{11 + i}", Decimal(v), "pct")
    s.box("Z3:AA7", outer="thin")
    s.box("Z10:AA13", outer="thin")

    # 出力形式3
    s.set("AC2", LABEL3[0], "text")
    s.set("AC3", LABEL3[1], "text")
    if ans:
        s.set("AD2", avg, "int")
        s.set("AD3", heat_sum, "int")
        # データベース関数の検索条件（模範解答と同じ位置）
        s.set("AD5", "利用料金", "head")
        s.set("AD6", "<=40000", "text")
        s.set("AD7", "割引額", "head")
        s.set("AD8", ">=1900", "text")
        s.box("AD5:AD8")
    s.box("AC2:AD3")
    return s


# ---------------------------------------------------------------- 表示用の文字
def display(cell: Cell) -> str:
    v = cell.value
    if cell.kind == "int":
        return f"{v:,}"
    if cell.kind == "pct":
        return f"{Decimal(v) * 100:.1f}%"
    return str(v)


ALIGN = {"title": "center", "head": "center", "text": "left", "num": "right", "int": "right", "pct": "right"}
XL_FORMAT = {"int": "#,##0", "pct": "0.0%"}


# ---------------------------------------------------------------- xlsx
def add_pie_chart(ws):
    """処理条件14：出力形式2の請求金額を会員名別の円グラフに（タイトル・凡例・％表示）。"""
    pie = PieChart()
    pie.title = "請求金額の構成比"
    pie.add_data(Reference(ws, min_col=23, min_row=2, max_row=10), titles_from_data=True)  # W2:W10
    pie.set_categories(Reference(ws, min_col=16, min_row=3, max_row=10))  # P3:P10 会員名
    pie.dataLabels = DataLabelList(numFmt="0.0%", showPercent=True, showVal=False, showCatName=False,
                                   showSerName=False, showLegendKey=False)
    pie.legend.position = "r"
    pie.width, pie.height = 14, 9
    ws.add_chart(pie, "AF2")


def to_xlsx(sheet: Sheet, chart: bool = False) -> bytes:
    wb = Workbook()
    font = Font(name="游ゴシック", size=11, family=3, charset=128)
    wb._fonts = IndexedList([font])  # ブックの既定フォント（標準スタイル）を游ゴシックにする
    wb._named_styles["Normal"].font = font
    ws = wb.active
    ws.title = "Sheet1"
    sides = {k: Side(style=k) for k in ("thin", "medium")}

    for (r, c), b in sheet.borders.items():
        ws.cell(r, c).border = Border(**{k: sides[v] for k, v in b.items()})
    for (r, c), cell in sheet.cells.items():
        x = ws.cell(r, c)
        x.value = float(cell.value) if isinstance(cell.value, Decimal) else cell.value
        x.alignment = Alignment(horizontal=ALIGN[cell.kind], vertical="center")
        if cell.kind in XL_FORMAT:
            x.number_format = XL_FORMAT[cell.kind]
    for r1, c1, r2, c2 in sheet.merges:
        ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
    for letter, w in WIDTHS.items():
        ws.column_dimensions[letter].width = w
    ws.page_setup.orientation = "landscape"
    if chart:
        add_pie_chart(ws)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------- クリップボード用（Excel 向け HTML と TSV）
CLIP_BORDER = {"thin": ".5pt solid #000000", "medium": "1.0pt solid #000000"}
CLIP_FORMAT = {"int": "\\#\\,\\#\\#0", "pct": "0\\.0%"}


def merged_skip(sheet: Sheet):
    """結合で隠れるセルと、結合の左上セルの列数。"""
    skip, span = set(), {}
    for r1, c1, r2, c2 in sheet.merges:
        span[(r1, c1)] = c2 - c1 + 1
        for c in range(c1 + 1, c2 + 1):
            skip.add((r1, c))
    return skip, span


def to_clip_html(sheet: Sheet, borders: dict = CLIP_BORDER) -> str:
    skip, span = merged_skip(sheet)
    out = ['<table style="border-collapse:collapse">']
    for r in range(1, sheet.max_row + 1):
        out.append("<tr>")
        for c in range(1, sheet.max_col + 1):
            if (r, c) in skip:
                continue
            style = ["white-space:nowrap"]
            b = dict(sheet.borders.get((r, c), {}))
            if (r, c) in span:  # 結合セルの右端の罫線は右端セルから取る
                b["right"] = sheet.borders.get((r, c + span[(r, c)] - 1), {}).get("right")
            for side in ("top", "right", "bottom", "left"):
                if b.get(side):
                    style.append(f"border-{side}:{borders[b[side]]}")
            cell = sheet.cells.get((r, c))
            text = ""
            attrs = f' colspan="{span[(r, c)]}"' if (r, c) in span else ""
            if cell:
                style.append(f"text-align:{ALIGN[cell.kind]}")
                if cell.kind in CLIP_FORMAT:
                    style.append(f'mso-number-format:"{CLIP_FORMAT[cell.kind]}"')
                if cell.kind in ("num", "int", "pct"):
                    # 数値そのものも渡す（x:num は Excel、sdval/sdnum は LibreOffice が読む）
                    attrs += f' x:num="{cell.value}" sdval="{cell.value}"'
                    if cell.kind in XL_FORMAT:
                        attrs += f' sdnum="1041;0;{XL_FORMAT[cell.kind]}"'
                text = html.escape(display(cell))
            out.append(f'<td{attrs} style="{html.escape(";".join(style))}">{text}</td>')
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


def to_tsv(sheet: Sheet) -> str:
    lines = []
    for r in range(1, sheet.max_row + 1):
        row = [display(sheet.cells[(r, c)]) if (r, c) in sheet.cells else "" for c in range(1, sheet.max_col + 1)]
        lines.append("\t".join(row).rstrip("\t"))
    return "\r\n".join(lines) + "\r\n"


# ---------------------------------------------------------------- 貼り付け用ファイル
# ブラウザで開いて Ctrl+A → Ctrl+C すると、ブラウザが描画結果の書式（罫線・揃え・フォント）ごとコピーする。
# 罫線は描画で丸められない整数 px にしておく（2px ≒ 1.5pt が太線、1px が細線として Excel に入る）。
PASTE_BORDER = {"thin": "1px solid #000000", "medium": "2px solid #000000"}
PASTE_NAMES = {
    "data": ("貼り付け用_入力データ入り.html", "貼り付け用_入力データ入り.txt"),
    "blank": ("貼り付け用_見出しのみ.html", "貼り付け用_見出しのみ.txt"),
    "answer": ("貼り付け用_模範解答.html", "貼り付け用_模範解答.txt"),
}


def to_paste_page(sheet: Sheet) -> str:
    """表だけのページ。Excel の［ファイル］→［開く］で直接開くこともできる。"""
    widths = [col_px(col(c)) for c in range(1, sheet.max_col + 1)]
    cols = "".join(f'<col style="width:{w}px">' for w in widths)
    table = to_clip_html(sheet, PASTE_BORDER).replace(
        '<table style="border-collapse:collapse">',
        f'<table style="border-collapse:collapse;table-layout:fixed;width:{sum(widths)}px"><colgroup>{cols}</colgroup>', 1)
    return (
        '<!DOCTYPE html>\n<html lang="ja" xmlns:x="urn:schemas-microsoft-com:office:excel">\n<head>\n'
        '<meta charset="utf-8">\n'
        "<title>貼り付け用：Ctrl+A → Ctrl+C → Excel の A1 で Ctrl+V</title>\n"
        "<style>body{margin:0;font-family:\"游ゴシック\",\"Yu Gothic\",Meiryo,sans-serif;font-size:11pt;color:#000;background:#fff}"
        "td{padding:0 3px;height:18pt;vertical-align:middle}</style>\n"
        f"</head>\n<body>{table}</body>\n</html>\n"
    )


# ---------------------------------------------------------------- 画面のプレビュー
PREVIEW_BORDER = {"thin": "1px solid #1f2328", "medium": "2px solid #000"}


def col_px(letter: str) -> int:
    return round(WIDTHS.get(letter, 8.43) * 7 + 5)


def to_preview(sheet: Sheet) -> str:
    skip, span = merged_skip(sheet)
    ncol = sheet.max_col
    out = ['<table class="grid"><colgroup><col class="rh">']
    out += [f'<col style="width:{col_px(col(c))}px">' for c in range(1, ncol + 1)]
    out.append('</colgroup><thead><tr><th class="corner"></th>')
    out += [f"<th>{col(c)}</th>" for c in range(1, ncol + 1)]
    out.append("</tr></thead><tbody>")
    for r in range(1, sheet.max_row + 1):
        out.append(f'<tr><th class="rh">{r}</th>')
        for c in range(1, ncol + 1):
            if (r, c) in skip:
                continue
            style = []
            b = dict(sheet.borders.get((r, c), {}))
            if (r, c) in span:
                b["right"] = sheet.borders.get((r, c + span[(r, c)] - 1), {}).get("right")
            for side in ("top", "right", "bottom", "left"):
                if b.get(side):
                    style.append(f"border-{side}:{PREVIEW_BORDER[b[side]]}")
            cell = sheet.cells.get((r, c))
            text = ""
            if cell:
                style.append(f"text-align:{ALIGN[cell.kind]}")
                text = html.escape(display(cell))
            attrs = f' colspan="{span[(r, c)]}"' if (r, c) in span else ""
            st = f' style="{";".join(style)}"' if style else ""
            out.append(f"<td{attrs}{st}>{text}</td>")
        out.append("</tr>")
    out.append("</tbody></table>")
    return "".join(out)


# ---------------------------------------------------------------- ページ
def build_page(sheets: dict, xlsx: dict) -> str:
    payload = {
        mode: {
            "html": to_clip_html(sheets[mode]),
            "tsv": to_tsv(sheets[mode]),
            "xlsx": base64.b64encode(xlsx[mode]).decode(),
            "filename": XLSX_NAMES[mode],
        }
        for mode in ("data", "blank", "answer")
    }
    t1, t2, avg, heat_sum = compute_answers()
    total = sum(r["bill"] for r in t2)
    pie = "".join(
        f"<tr><td>{html.escape(r['name'])}</td><td class=r>{r['bill'] / total * 100:.1f}%</td></tr>" for r in t2
    )
    template = (HERE / "page_template.html").read_text(encoding="utf-8")
    return (
        template.replace("{{EXAM}}", html.escape(EXAM))
        .replace("{{PREVIEW_DATA}}", to_preview(sheets["data"]))
        .replace("{{PREVIEW_BLANK}}", to_preview(sheets["blank"]))
        .replace("{{PREVIEW_ANSWER}}", to_preview(sheets["answer"]))
        .replace("{{ANS_AVG}}", f"{avg:,}")
        .replace("{{ANS_HEAT}}", f"{heat_sum:,}")
        .replace("{{PIE_ROWS}}", pie)
        .replace("{{PAYLOAD}}", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"))
    )


def main():
    sheets = {m: build_sheet(m) for m in ("data", "blank", "answer")}
    xlsx = {m: to_xlsx(sheets[m], chart=(m == "answer")) for m in ("data", "blank", "answer")}
    for mode, name in XLSX_NAMES.items():
        (HERE / name).write_bytes(xlsx[mode])
    (HERE / "index.html").write_text(build_page(sheets, xlsx), encoding="utf-8")
    for mode, (html_name, txt_name) in PASTE_NAMES.items():
        (HERE / html_name).write_text(to_paste_page(sheets[mode]), encoding="utf-8")
        # メモ帳で文字化けしないよう BOM つき UTF-8、改行は CRLF
        (HERE / txt_name).write_bytes(("\ufeff" + to_tsv(sheets[mode])).encode("utf-8"))
    names = [*XLSX_NAMES.values(), "index.html", *[n for pair in PASTE_NAMES.values() for n in pair]]
    print("作成しました:", ", ".join(names))


if __name__ == "__main__":
    main()
