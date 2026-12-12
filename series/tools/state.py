#!/usr/bin/env python3
"""定期ジョブの「今回は第何回か」「どこまで進んだか」「作業の保存と再開」を扱う道具。

使い方（リポジトリのルートで実行する。series は daitoa か germany）:
  python3 series/tools/state.py n SERIES                 今回の回の番号 N を求める（JST の今日から）
  python3 series/tools/state.py init SERIES N            作業ディレクトリ work_SERIES_NN/ と state.json を作る
  python3 series/tools/state.py mark SERIES N STEP [メモ]  ステップの完了を記録する（STEP 例: s1.script）
  python3 series/tools/state.py stage SERIES N VALUE     段階を設定する（1_running / 1_done / 2_running / done）
  python3 series/tools/state.py note SERIES N 文章       最終報告に使うメモを追記する（監査で直した点など）
  python3 series/tools/state.py show SERIES N            state.json を表示する
  python3 series/tools/state.py save SERIES N [メッセージ] 作業ディレクトリを wip/SERIES-NN ブランチへ保存（push）する
  python3 series/tools/state.py resume SERIES            最新の wip ブランチから作業ディレクトリを取り出す（後半ジョブ・再実行用）

保存のしくみ: 作業中のブランチ・インデックス・作業ツリーには触れず、一時インデックスで
「origin の main（または前回の wip）＋ work_SERIES_NN/」のコミットを作って wip/SERIES-NN へ push する。
大きい中間ファイル（フレーム画像・mp4 など）は保存しない。環境変数 SERIES_DRY=1 だと push しない。
"""
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import time

JST = datetime.timezone(datetime.timedelta(hours=9))
SERIES = {
    "daitoa": {"start": datetime.date(2026, 12, 4), "total": 53},    # 2026-12-04(金)=第1回
    "germany": {"start": datetime.date(2026, 12, 5), "total": 55},   # 2026-12-05(土)=第1回
}
EXCLUDE = ["out/frames", "out/check", "node_modules", "__pycache__", "*.mp4", "*.mov", "*.webm"]
MAX_FILE_MB = 20


def die(msg):
    print(json.dumps({"error": msg}, ensure_ascii=False))
    sys.exit(1)


def sh(args, env=None, check=True, input_=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    r = subprocess.run(args, capture_output=True, text=True, env=e, input=input_)
    if check and r.returncode != 0:
        die(f"{' '.join(args)} -> {r.returncode}: {r.stderr.strip()[:400]}")
    return r


def check_series(s):
    if s not in SERIES:
        die(f"series は {list(SERIES)} のどちらか: {s}")


def wdir(series, n):
    return f"work_{series}_{n:02d}"


def branch(series, n):
    return f"wip/{series}-{n:02d}"


def spath(series, n):
    return os.path.join(wdir(series, n), "state.json")


def load(series, n):
    p = spath(series, n)
    if not os.path.exists(p):
        die(f"{p} がありません（init か resume が先）")
    return json.load(open(p, encoding="utf-8"))


def dump(series, n, st):
    os.makedirs(wdir(series, n), exist_ok=True)
    json.dump(st, open(spath(series, n), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def now():
    return datetime.datetime.now(JST).isoformat(timespec="seconds")


def remote_wip(series):
    """origin にある wip/SERIES-NN の一覧 {N: sha}"""
    r = sh(["git", "ls-remote", "--heads", "origin", f"refs/heads/wip/{series}-*"], check=False)
    out = {}
    for line in r.stdout.splitlines():
        sha, ref = line.split("\t")
        m = re.search(rf"wip/{series}-(\d+)$", ref)
        if m:
            out[int(m.group(1))] = sha
    return out


def cmd_n(series):
    today = datetime.datetime.now(JST).date()
    cfg = SERIES[series]
    if today < cfg["start"]:
        res = {"today": str(today), "n": None, "status": "before_start"}
    else:
        n = (today - cfg["start"]).days // 7 + 1
        res = {"today": str(today), "n": n, "total": cfg["total"],
               "status": "finished" if n > cfg["total"] else "ok"}
        if res["status"] == "ok":
            res["existing_wip"] = n in remote_wip(series)
    print(json.dumps(res, ensure_ascii=False))


def cmd_init(series, n):
    if os.path.exists(spath(series, n)):
        print(json.dumps({"path": wdir(series, n), "already": True}, ensure_ascii=False))
        return
    dump(series, n, {"series": series, "n": n, "stage": "1_running", "created": now(), "steps": {}, "notes": []})
    print(json.dumps({"path": wdir(series, n), "already": False}, ensure_ascii=False))


def cmd_mark(series, n, step, note=""):
    st = load(series, n)
    st["steps"][step] = {"at": now(), "note": note}
    dump(series, n, st)
    print(json.dumps({"marked": step}, ensure_ascii=False))


def cmd_stage(series, n, value):
    st = load(series, n)
    st["stage"] = value
    dump(series, n, st)
    print(json.dumps({"stage": value}, ensure_ascii=False))


def cmd_note(series, n, text):
    st = load(series, n)
    st["notes"].append({"at": now(), "text": text})
    dump(series, n, st)
    print(json.dumps({"notes": len(st["notes"])}, ensure_ascii=False))


def cmd_show(series, n):
    print(json.dumps(load(series, n), ensure_ascii=False, indent=1))


def cmd_save(series, n, message="checkpoint"):
    load(series, n)  # 存在確認
    wd, br = wdir(series, n), branch(series, n)
    remote = remote_wip(series).get(n)
    if remote:
        sh(["git", "fetch", "-q", "origin", f"refs/heads/{br}"])
        base = sh(["git", "rev-parse", "FETCH_HEAD"]).stdout.strip()
    else:
        sh(["git", "fetch", "-q", "origin", "main"])
        base = sh(["git", "rev-parse", "FETCH_HEAD"]).stdout.strip()
    # 大きすぎるファイルは保存から外す
    extra = []
    for root, _, files in os.walk(wd):
        for f in files:
            p = os.path.join(root, f)
            if os.path.getsize(p) > MAX_FILE_MB * 1024 * 1024:
                extra.append(p)
    excl = []
    for p in EXCLUDE:
        excl += [f":(exclude,glob){wd}/{p}", f":(exclude,glob){wd}/**/{p}"]
    excl += [f":(exclude){p}" for p in extra]
    with tempfile.TemporaryDirectory() as td:
        env = {"GIT_INDEX_FILE": os.path.join(td, "index"),
               "GIT_AUTHOR_NAME": "series-job", "GIT_AUTHOR_EMAIL": "noreply@anthropic.com",
               "GIT_COMMITTER_NAME": "series-job", "GIT_COMMITTER_EMAIL": "noreply@anthropic.com"}
        sh(["git", "read-tree", base], env=env)
        sh(["git", "add", "-A", "-f", "--", wd] + excl, env=env)
        tree = sh(["git", "write-tree"], env=env).stdout.strip()
        base_tree = sh(["git", "rev-parse", f"{base}^{{tree}}"]).stdout.strip()
        if tree == base_tree and remote:
            print(json.dumps({"saved": False, "reason": "変更なし", "branch": br}, ensure_ascii=False))
            return
        commit = sh(["git", "commit-tree", tree, "-p", base, "-m", f"{br}: {message}"], env=env).stdout.strip()
    if os.environ.get("SERIES_DRY") == "1":
        print(json.dumps({"saved": False, "dry": True, "commit": commit, "branch": br}, ensure_ascii=False))
        return
    last = ""
    for i in range(4):
        r = sh(["git", "push", "-q", "origin", f"{commit}:refs/heads/{br}"], check=False)
        if r.returncode == 0:
            print(json.dumps({"saved": True, "commit": commit[:10], "branch": br}, ensure_ascii=False))
            return
        last = r.stderr.strip()[:300]
        time.sleep(2 ** (i + 1))
    die(f"push に失敗: {last}")


def cmd_resume(series):
    wips = remote_wip(series)
    if not wips:
        print(json.dumps({"found": False, "reason": "wip ブランチなし"}, ensure_ascii=False))
        return
    n = max(wips)
    br = branch(series, n)
    sh(["git", "fetch", "-q", "origin", f"refs/heads/{br}"])
    sha = sh(["git", "rev-parse", "FETCH_HEAD"]).stdout.strip()
    # 作業ツリー・インデックスには触れず、作業ディレクトリだけを展開する
    arc = subprocess.run(["git", "archive", sha, wdir(series, n)], capture_output=True)
    if arc.returncode != 0:
        die(f"git archive 失敗: {arc.stderr.decode()[:300]}")
    subprocess.run(["tar", "-x"], input=arc.stdout, check=True)
    st = load(series, n)
    if st.get("stage") == "done":
        print(json.dumps({"found": False, "reason": f"第{n}回は完了済み", "n": n}, ensure_ascii=False))
        return
    print(json.dumps({"found": True, "n": n, "branch": br, "stage": st.get("stage"),
                      "done_steps": sorted(st.get("steps", {})), "path": wdir(series, n)}, ensure_ascii=False))


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__)
        sys.exit(2)
    cmd, series = a[0], a[1]
    check_series(series)
    if cmd == "n":
        cmd_n(series)
    elif cmd == "resume":
        cmd_resume(series)
    else:
        if len(a) < 3:
            die("N が必要です")
        n = int(a[2])
        rest = a[3:]
        if cmd == "init":
            cmd_init(series, n)
        elif cmd == "mark":
            cmd_mark(series, n, rest[0], " ".join(rest[1:]))
        elif cmd == "stage":
            cmd_stage(series, n, rest[0])
        elif cmd == "note":
            cmd_note(series, n, " ".join(rest))
        elif cmd == "show":
            cmd_show(series, n)
        elif cmd == "save":
            cmd_save(series, n, " ".join(rest) or "checkpoint")
        else:
            die(f"不明なコマンド: {cmd}")


if __name__ == "__main__":
    main()
