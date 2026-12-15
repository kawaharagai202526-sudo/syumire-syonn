#!/usr/bin/env python3
"""state.py の resume が「完了済みの wip を飛ばし、未完了のうち N が最大のものを取り出す」ことの確認。
手元に偽の origin（bare リポジトリ）を作って行う。ネットワークには触れない。
実行: python3 -m unittest discover -s series/tools -p 'test_*.py' -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state.py")
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid", GIT_TERMINAL_PROMPT="0")


def git(*args, cwd, check=True):
    r = subprocess.run(["git", *args], cwd=cwd, env=ENV, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {r.stderr}")
    return r


class ResumeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bare = os.path.join(self.tmp, "origin.git")
        git("init", "-q", "--bare", self.bare, cwd=self.tmp)
        self.work = os.path.join(self.tmp, "work")
        git("init", "-q", self.work, cwd=self.tmp)
        git("remote", "add", "origin", self.bare, cwd=self.work)
        self.k = 0

    def add_wip(self, series, n, stage, with_state=True):
        """origin に wip/SERIES-NN を作る（作業ディレクトリには state.json だけ）。"""
        self.k += 1
        git("checkout", "-q", "--orphan", f"tmp{self.k}", cwd=self.work)
        git("rm", "-rfq", "--ignore-unmatch", ".", cwd=self.work)
        d = os.path.join(self.work, f"work_{series}_{n:02d}")
        os.makedirs(d, exist_ok=True)
        if with_state:
            with open(os.path.join(d, "state.json"), "w", encoding="utf-8") as f:
                json.dump({"series": series, "n": n, "stage": stage, "steps": {}, "notes": []}, f)
        else:
            with open(os.path.join(d, "memo.txt"), "w", encoding="utf-8") as f:
                f.write("x")
        git("add", "-A", cwd=self.work)
        git("commit", "-q", "-m", f"wip {series} {n}", cwd=self.work)
        git("push", "-q", "origin", f"HEAD:refs/heads/wip/{series}-{n:02d}", cwd=self.work)

    def resume(self, series):
        # 取り出し先を毎回きれいにする
        self.k += 1
        run = os.path.join(self.tmp, f"run{self.k}")
        git("clone", "-q", self.bare, run, cwd=self.tmp, check=False)
        if not os.path.isdir(os.path.join(run, ".git")):
            git("init", "-q", run, cwd=self.tmp)
            git("remote", "add", "origin", self.bare, cwd=run)
        r = subprocess.run([sys.executable, STATE, "resume", series], cwd=run, env=ENV,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1]), run

    def test_no_wip(self):
        res, _ = self.resume("daitoa")
        self.assertFalse(res["found"])

    def test_prototype_done_does_not_hide_real_run(self):
        # 試作（N=2、done）があっても、本番の第1回（1_done）を取り出せる
        self.add_wip("daitoa", 1, "1_done")
        self.add_wip("daitoa", 2, "done")
        res, run = self.resume("daitoa")
        self.assertTrue(res["found"], res)
        self.assertEqual(res["n"], 1)
        self.assertEqual(res["skipped"]["done"], [2])
        self.assertTrue(os.path.exists(os.path.join(run, "work_daitoa_01", "state.json")))

    def test_high_n_prototype_germany(self):
        # 試作 N=50（done）より小さい N=1 の未完了を取り出す
        self.add_wip("germany", 1, "1_running")
        self.add_wip("germany", 50, "done")
        res, _ = self.resume("germany")
        self.assertTrue(res["found"], res)
        self.assertEqual(res["n"], 1)

    def test_latest_incomplete_is_chosen(self):
        self.add_wip("daitoa", 1, "done")
        self.add_wip("daitoa", 2, "done")
        self.add_wip("daitoa", 3, "1_done")
        res, _ = self.resume("daitoa")
        self.assertTrue(res["found"], res)
        self.assertEqual(res["n"], 3)
        self.assertEqual(res["stage"], "1_done")

    def test_all_done(self):
        self.add_wip("daitoa", 1, "done")
        self.add_wip("daitoa", 2, "done")
        res, _ = self.resume("daitoa")
        self.assertFalse(res["found"], res)
        self.assertEqual(sorted(res["skipped"]["done"]), [1, 2])

    def test_branch_without_state_is_skipped(self):
        self.add_wip("daitoa", 1, "2_running")
        self.add_wip("daitoa", 2, None, with_state=False)
        res, _ = self.resume("daitoa")
        self.assertTrue(res["found"], res)
        self.assertEqual(res["n"], 1)
        self.assertEqual(res["skipped"]["no_state"], [2])


if __name__ == "__main__":
    unittest.main()
