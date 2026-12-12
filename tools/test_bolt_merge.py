#!/usr/bin/env python3
"""Unit & end-to-end local-remote tests for tools/bolt_merge.py."""

import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import types
import unittest
from pathlib import Path


def load_embedded_bolt_merge() -> types.ModuleType:
    wf = (Path(__file__).resolve().parent.parent / ".github/workflows/bolt-merge.yml").read_text()
    start = wf.index("python3 - <<'BOLT_MERGE_PY'\n") + len("python3 - <<'BOLT_MERGE_PY'\n")
    end = wf.index("          BOLT_MERGE_PY", start)
    code = textwrap.dedent(wf[start:end])
    mod = types.ModuleType("bolt_merge_embedded")
    exec(compile(code, ".github/workflows/bolt-merge.yml", "exec"), mod.__dict__)
    return mod


bm = load_embedded_bolt_merge()


def git(cwd: Path, *args: str) -> str:
    env = os.environ.copy()
    env.update(
        GIT_AUTHOR_NAME="Test User",
        GIT_AUTHOR_EMAIL="test@example.org",
        GIT_COMMITTER_NAME="Test User",
        GIT_COMMITTER_EMAIL="test@example.org",
        GIT_CONFIG_GLOBAL="/dev/null",
        GIT_CONFIG_SYSTEM="/dev/null",
    )
    out = subprocess.run(["git", "-C", str(cwd), *args], env=env, check=True, capture_output=True, text=True)
    return out.stdout.strip()


class BoltMergeUnitTests(unittest.TestCase):
    def test_parse_command_body(self):
        sha = "a" * 40
        self.assertEqual(bm.parse_command_body("/bolt-merge\n\nLooks good!"), ("merge", None))
        self.assertEqual(bm.parse_command_body("  /bolt-merge squash  "), ("squash", None))
        self.assertEqual(bm.parse_command_body(f"/bolt-merge {sha}"), ("merge", sha))
        self.assertEqual(bm.parse_command_body(f"/bolt-merge squash {sha}"), ("squash", sha))
        self.assertIsNone(bm.parse_command_body("Thanks! Next I will run\n/bolt-merge"))
        with self.assertRaises(ValueError):
            bm.parse_command_body("/bolt-merge bogus")

    def test_validators_and_mergeable(self):
        self.assertTrue(bm.is_valid_login("alice"))
        self.assertFalse(bm.is_valid_login("github-actions[bot]"))
        self.assertTrue(bm.is_valid_branch_name("main"))
        self.assertTrue(bm.is_valid_branch_name("release/v1.1"))
        self.assertFalse(bm.is_valid_branch_name("../evil"))
        self.assertFalse(bm.is_valid_branch_name("main.lock"))
        self.assertEqual(bm.sanitize_comment_error("bad\x1b```code```"), "bad '''code'''")

        pr = {
            "number": 7,
            "state": "open",
            "draft": False,
            "mergeable": True,
            "mergeable_state": "clean",
            "base": {"ref": "main", "sha": "1" * 40},
            "head": {"sha": "2" * 40},
        }
        bm.validate_pr_mergeable(pr, "2" * 40)
        with self.assertRaises(RuntimeError):
            bm.validate_pr_mergeable({**pr, "mergeable_state": "blocked"}, None)
        with self.assertRaises(RuntimeError):
            bm.validate_pr_mergeable({**pr, "draft": True}, None)
        with self.assertRaises(RuntimeError):
            bm.validate_pr_mergeable({**pr, "state": "closed"}, None)

    def test_end_to_end_bare_merge_squash_and_refusals(self):
        bolt_bin = shutil.which("git-bolt") or str(Path.home() / ".cargo/bin/git-bolt")
        if not Path(bolt_bin).exists():
            self.skipTest("git-bolt binary not installed")

        with tempfile.TemporaryDirectory(prefix="bolt-merge-e2e-") as tmp:
            root = Path(tmp)
            remote = root / "remote.git"
            work = root / "work"
            remote.mkdir()
            work.mkdir()
            git(remote, "init", "--bare", "-q", "-b", "main")
            git(work, "init", "-q", "-b", "main")
            git(work, "remote", "add", "origin", str(remote))
            (work / "base.txt").write_text("base\n")
            git(work, "add", "base.txt")
            git(work, "commit", "-q", "-m", "base")
            base_sha = git(work, "rev-parse", "HEAD")
            git(work, "push", "-q", "origin", "main:refs/heads/main")

            # Plain PR branch (contributor without git-bolt)
            git(work, "checkout", "-q", "-b", "pr-1")
            (work / "feat.txt").write_text("hello\n")
            git(work, "add", "feat.txt")
            git(work, "commit", "-q", "-m", "plain pr commit")
            head_sha = git(work, "rev-parse", "HEAD")
            git(work, "push", "-q", "origin", "HEAD:refs/pull/10/head")

            # A direct push advances the base branch after the PR branch was created.
            git(work, "checkout", "-q", "main")
            (work / "direct-push.txt").write_text("new base tip\n")
            git(work, "add", "direct-push.txt")
            git(work, "commit", "-q", "-m", "direct push to main")
            direct_base_sha = git(work, "rev-parse", "HEAD")
            git(work, "push", "-q", "origin", "main:refs/heads/main")
            git(work, "checkout", "-q", "pr-1")

            # 1. `/bolt-merge` creates verified 2-parent stamped merge commit & pushes FF
            res = bm.execute_merge_against_remote(
                root / "stage1.git",
                str(remote),
                None,
                bolt_bin,
                10,
                "main",
                head_sha,
                "Add feat.txt",
                "alice",
                "merge",
                lambda: None,
            )
            tip = git(remote, "rev-parse", "refs/heads/main")
            self.assertEqual(tip, res["stamped_commit_sha"])
            self.assertEqual(git(remote, "show", "-s", "--format=%P", tip), f"{direct_base_sha} {head_sha}")
            self.assertEqual(git(remote, "show", f"{tip}:direct-push.txt"), "new base tip")
            chk = subprocess.run([bolt_bin, "check", tip, "--strict", "--no-shallow"], cwd=remote, capture_output=True, text=True)
            self.assertEqual(chk.returncode, 0, chk.stderr)
            comment = bm.format_success_comment(res, "main", "alice")
            self.assertIn(res["blake3_id"], comment)
            self.assertNotIn("trust", comment.lower())

            # 2. `/bolt-merge squash` creates verified 1-parent stamped squash commit
            git(work, "fetch", "-q", "origin", "main")
            git(work, "checkout", "-q", "-b", "pr-2", "origin/main")
            (work / "sq.txt").write_text("squashed\n")
            git(work, "add", "sq.txt")
            git(work, "commit", "-q", "-m", "squash me")
            sq_head = git(work, "rev-parse", "HEAD")
            git(work, "push", "-q", "origin", "HEAD:refs/pull/11/head")
            res2 = bm.execute_merge_against_remote(
                root / "stage2.git",
                str(remote),
                None,
                bolt_bin,
                11,
                "main",
                sq_head,
                "Squash feat",
                "bob",
                "squash",
                lambda: None,
            )
            tip2 = git(remote, "rev-parse", "refs/heads/main")
            self.assertEqual(tip2, res2["stamped_commit_sha"])
            self.assertEqual(git(remote, "show", "-s", "--format=%P", tip2), tip)
            self.assertEqual(git(remote, "show", f"{tip2}:sq.txt"), "squashed")

            # 3. Pre-push TOCTOU refusal leaves remote untouched
            git(work, "fetch", "-q", "origin", "main")
            git(work, "checkout", "-q", "-b", "pr-3", "origin/main")
            (work / "r.txt").write_text("race\n")
            git(work, "add", "r.txt")
            git(work, "commit", "-q", "-m", "race")
            r_head = git(work, "rev-parse", "HEAD")
            git(work, "push", "-q", "origin", "HEAD:refs/pull/12/head")
            with self.assertRaises(RuntimeError):
                bm.execute_merge_against_remote(
                    root / "stage3.git",
                    str(remote),
                    None,
                    bolt_bin,
                    12,
                    "main",
                    r_head,
                    "Closed mid-flight",
                    "alice",
                    "merge",
                    lambda: (_ for _ in ()).throw(RuntimeError("PR closed")),
                )
            self.assertEqual(git(remote, "rev-parse", "refs/heads/main"), tip2)

            # 4. Atomic CAS rejects even a backward reset of remote `refs/heads/main` between recheck and push!
            def reset_remote_backward() -> None:
                git(remote, "update-ref", "refs/heads/main", base_sha)

            with self.assertRaises(RuntimeError):
                bm.execute_merge_against_remote(
                    root / "stage4.git",
                    str(remote),
                    None,
                    bolt_bin,
                    12,
                    "main",
                    r_head,
                    "Backward base race",
                    "alice",
                    "merge",
                    reset_remote_backward,
                )
            self.assertEqual(git(remote, "rev-parse", "refs/heads/main"), base_sha)


if __name__ == "__main__":
    unittest.main()
