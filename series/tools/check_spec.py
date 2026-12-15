#!/usr/bin/env python3
"""仕様（series/）の整合チェック。CI（.github/workflows/ci.yml）から呼ぶ。ファイルは書き換えない。

  python3 series/tools/check_spec.py        リポジトリのどこから実行してもよい

確認すること:
  1. 仕様の文書が指す series/ 内のファイル（common/…md、daitoa/series.md など、series/tools/… の道具）が存在する
  2. state.py の SERIES（開始日・全回数）と、各 {series}/series.md の「回の番号」の式・「全回数」・テーマ一覧が一致する
  3. テーマ一覧が 1 から全回数まで欠けず、重複なく並んでいる
  4. .claude/agents/*.md の見出し（name / description / model）がそろっている
  5. 追跡されているテキストファイルに、メールアドレスや認証情報らしい文字列が入っていない
     （公開リポジトリなので、個人情報や鍵を誤って入れていないかを見る）

終了コード: 問題なし 0 / 問題あり 1。
"""
import ast
import datetime
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERIES_DIR = ROOT / "series"
problems = []


def problem(msg):
    problems.append(msg)


def read(path):
    return Path(path).read_text(encoding="utf-8")


# ---------- 1. 参照されているファイルの存在 ----------
DOC_REF = re.compile(r"`((?:series/)?(?:common|daitoa|germany)/[A-Za-z0-9_\-]+\.md|series/README\.md)`")
TOOL_REF = re.compile(r"`(?:series/tools/|tools/)([A-Za-z0-9_\-]+\.(?:py|mjs|sh))`")


def check_references():
    docs = sorted(SERIES_DIR.rglob("*.md")) + [ROOT / "CLAUDE.md", ROOT / "README.md"]
    docs += sorted((ROOT / ".claude" / "agents").glob("*.md"))
    for doc in docs:
        if not doc.exists():
            continue
        text = read(doc)
        for m in DOC_REF.finditer(text):
            ref = m.group(1)
            target = ROOT / ref if ref.startswith("series/") else SERIES_DIR / ref
            if not target.is_file():
                problem(f"{doc.relative_to(ROOT)}: 参照先がない: {ref}")
        for m in TOOL_REF.finditer(text):
            if not (SERIES_DIR / "tools" / m.group(1)).is_file():
                problem(f"{doc.relative_to(ROOT)}: 道具の参照先がない: tools/{m.group(1)}")


# ---------- 2・3. 開始日・全回数・テーマ一覧 ----------
def load_series_table():
    """state.py の SERIES を、実行せずに（ast で）読む。"""
    tree = ast.parse(read(SERIES_DIR / "tools" / "state.py"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "SERIES" for t in node.targets):
            out = {}
            for k, v in zip(node.value.keys, node.value.values):
                d = {}
                for kk, vv in zip(v.keys, v.values):
                    if isinstance(vv, ast.Call):  # datetime.date(y, m, d)
                        d[kk.value] = datetime.date(*[a.value for a in vv.args])
                    else:
                        d[kk.value] = vv.value
                out[k.value] = d
            return out
    problem("series/tools/state.py に SERIES が見つからない")
    return {}


THEME_ITEM = re.compile(r"(?:^|\s/\s)(\d+)\s+(?=\S)")


def check_series_consistency():
    table = load_series_table()
    for name, conf in table.items():
        path = SERIES_DIR / name / "series.md"
        if not path.is_file():
            problem(f"{name}: {path.relative_to(ROOT)} がない")
            continue
        text = read(path)
        rel = path.relative_to(ROOT)

        m = re.search(r"N = \(今日\(JST\) − (\d{4})-(\d{2})-(\d{2})\)", text)
        if not m:
            problem(f"{rel}: 「回の番号」の式（N = (今日(JST) − YYYY-MM-DD) …）が見つからない")
        else:
            doc_start = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            if doc_start != conf["start"]:
                problem(f"{rel}: 開始日が state.py と違う（series.md={doc_start}、state.py={conf['start']}）")

        m = re.search(r"\|\s*全回数\s*\|\s*(\d+)", text)
        if not m:
            problem(f"{rel}: 「全回数」の行が見つからない")
        elif int(m.group(1)) != conf["total"]:
            problem(f"{rel}: 全回数が state.py と違う（series.md={m.group(1)}、state.py={conf['total']}）")

        m = re.search(r"^## テーマ一覧[^\n]*\n(.+?)(?=\n## |\Z)", text, re.S | re.M)
        if not m:
            problem(f"{rel}: 「テーマ一覧」の節が見つからない")
            continue
        nums = [int(x) for x in THEME_ITEM.findall(m.group(1).strip())]
        expected = list(range(1, conf["total"] + 1))
        if nums != expected:
            missing = sorted(set(expected) - set(nums))
            extra = sorted(set(nums) - set(expected))
            dup = sorted({n for n in nums if nums.count(n) > 1})
            problem(f"{rel}: テーマ一覧の番号が 1〜{conf['total']} になっていない"
                    f"（不足={missing[:5]} 余分={extra[:5]} 重複={dup[:5]} 件数={len(nums)}）")


# ---------- 4. エージェント定義 ----------
def check_agents():
    agents = sorted((ROOT / ".claude" / "agents").glob("*.md"))
    if not agents:
        problem(".claude/agents/ に定義がない")
    for path in agents:
        text = read(path)
        m = re.match(r"---\n(.*?)\n---\n", text, re.S)
        rel = path.relative_to(ROOT)
        if not m:
            problem(f"{rel}: 先頭の見出し（---）がない")
            continue
        keys = {line.split(":", 1)[0].strip() for line in m.group(1).splitlines() if ":" in line}
        for need in ("name", "description", "model"):
            if need not in keys:
                problem(f"{rel}: 見出しに {need} がない")


# ---------- 5. 個人情報・認証情報らしい文字列 ----------
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
EMAIL_OK_DOMAINS = {"anthropic.com", "example.com", "example.org", "users.noreply.github.com"}
EMAIL_OK_TLDS = (".invalid", ".test", ".example", ".localhost")  # RFC 2606 の予約ドメイン（架空のアドレス）
SECRET_PATTERNS = [
    ("GitHub トークン", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{30,}\b")),
    ("API キー（sk-…）", re.compile(r"\bsk-[A-Za-z0-9_\-]{24,}\b")),
    ("AWS アクセスキー", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Google API キー", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("Slack トークン", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}\b")),
    ("秘密鍵", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY")),
]


def tracked_text_files():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    for raw in out.split(b"\0"):
        if not raw:
            continue
        path = ROOT / raw.decode("utf-8")
        if path.is_file() and path.stat().st_size <= 5_000_000:
            yield path


def check_secrets():
    for path in tracked_text_files():
        if path.name == "check_spec.py":  # このファイル自身はパターンの定義を含む
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # バイナリは対象外
        rel = path.relative_to(ROOT)
        for m in EMAIL.finditer(text):
            domain = m.group(0).rsplit("@", 1)[1].lower()
            if domain not in EMAIL_OK_DOMAINS and not domain.endswith(EMAIL_OK_TLDS):
                line = text.count("\n", 0, m.start()) + 1
                problem(f"{rel}:{line}: メールアドレスらしい文字列（公開リポジトリに載せない）")
        for label, pat in SECRET_PATTERNS:
            for m in pat.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                problem(f"{rel}:{line}: {label}らしい文字列（値は表示しない）")


def main():
    check_references()
    check_series_consistency()
    check_agents()
    check_secrets()
    if problems:
        print(f"NG: {len(problems)} 件の問題")
        for p in problems:
            print(" -", p)
        return 1
    print("OK: 参照・開始日と全回数・テーマ一覧・エージェント定義・秘密情報の確認、すべて問題なし")
    return 0


if __name__ == "__main__":
    sys.exit(main())
