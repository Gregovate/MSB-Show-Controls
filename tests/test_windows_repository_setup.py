"""Exercise workstation placement with real Git repositories and PowerShell."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "Move-GitHubRepositories.ps1"
POWERSHELL = shutil.which("pwsh") or shutil.which("powershell")
DATABASE = "MSB-Production-Database-Project"
OTHER = "MSB_Example"


@unittest.skipUnless(POWERSHELL and shutil.which("git"), "requires PowerShell and Git")
class WindowsRepositorySetupTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name).resolve()
        self.old = root / "Old checkouts"
        self.dest = root / "MSB-GitHub"
        self.old.mkdir()
        self.db = self.old / DATABASE
        self.db.mkdir()
        self.link = "MSB-88-Container-Review"
        remote = root / (OTHER + ".git")
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="url." + root.as_uri() + "/.insteadOf",
                        GIT_CONFIG_VALUE_0="https://github.com/Gregovate/", GIT_TERMINAL_PROMPT="0")
        self.git(self.db, "init", "-b", "main")
        self.git(self.db, "config", "user.name", "Placement Test")
        self.git(self.db, "config", "user.email", "test@example.invalid")
        (self.db / "tracked.txt").write_text("initial\n")
        (self.db / ".gitignore").write_text("ignored-local.txt\n")
        self.git(self.db, "add", ".")
        self.git(self.db, "commit", "-m", "fixture")
        self.git(self.db, "remote", "add", "origin", "https://github.com/Gregovate/" + DATABASE + ".git")
        self.git(self.old, "clone", "--bare", str(self.db), str(remote))

    def git(self, directory, *args):
        return subprocess.run(["git", "-C", str(directory), *args], env=self.env, check=True,
                              text=True, capture_output=True).stdout.strip()

    def place(self, flags="", expect_success=True, discover=False):
        # Use environment variables to pass fixture paths safely to either PowerShell edition.
        fn = "& $env:MSB_SCRIPT -SourceRoot $env:MSB_OLD -DestinationRoot $env:MSB_DEST "
        selection = f"-EnsureRepository @('{DATABASE}', '{OTHER}') "
        gh = ""
        if discover:
            # Supply the inventory at the CLI boundary so the test needs no GitHub session.
            gh = f"function gh {{ $global:LASTEXITCODE=0; '{DATABASE}'; '{OTHER}'; 'Unrelated' }}; "
            selection = "-AllMsbRepos "
        result = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
                                 "$ErrorActionPreference='Stop'; " + gh + fn + selection + flags],
                                env=dict(self.env, MSB_SCRIPT=str(SCRIPT), MSB_OLD=str(self.old),
                                         MSB_DEST=str(self.dest)),
                                cwd=self.old.parent, text=True, capture_output=True)
        self.assertEqual(expect_success, result.returncode == 0, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_move_dirty_database_and_worktree_clone_missing_and_repeat(self):
        self.git(self.db, "worktree", "add", "-b", "review/88", str(self.old / self.link))
        self.git(self.db, "switch", "-c", "working")
        (self.db / "tracked.txt").write_text("staged\n")
        self.git(self.db, "add", "tracked.txt")
        (self.db / "tracked.txt").write_text("new edits\n")
        (self.db / "ignored-local.txt").write_text("keep")
        (self.db / "untracked.txt").write_text("keep")
        (self.old / self.link / "review.txt").write_text("review notes")
        status = self.git(self.db, "status", "--porcelain", "--ignored")
        self.place("-WhatIf")
        self.assertFalse(self.dest.exists())
        self.assertTrue((self.old / self.link).is_dir())

        for _ in range(2):
            result = self.place()
            self.assertEqual(2, result.count("READY  "))
            db = self.dest / DATABASE
            self.assertEqual("working", self.git(db, "branch", "--show-current"))
            self.assertEqual(status, self.git(db, "status", "--porcelain", "--ignored"))
            self.assertEqual("staged", self.git(db, "show", ":tracked.txt"))
            self.assertEqual("new edits\n", (db / "tracked.txt").read_text())
            self.assertEqual("keep", (db / "ignored-local.txt").read_text())
            review = self.dest / self.link
            self.assertEqual("review/88", self.git(review, "branch", "--show-current"))
            self.assertIn(review.as_posix(), self.git(db, "worktree", "list", "--porcelain"))
            self.assertEqual("review notes", (review / "review.txt").read_text())
            self.assertTrue((self.dest / OTHER / "tracked.txt").is_file())

    def test_discovery_includes_underscores_and_excludes_unrelated(self):
        self.assertEqual(2, self.place(discover=True).count("READY  "))
        self.assertTrue((self.dest / OTHER / ".git").is_dir())
        self.assertFalse((self.dest / "Unrelated").exists())

    def test_duplicate_database_keeps_both(self):
        self.dest.mkdir()
        self.git(self.old, "clone", str(self.db), str(self.dest / DATABASE))
        self.assertIn("Multiple checkouts", self.place(expect_success=False))
        self.assertTrue((self.db / ".git").is_dir())
        self.assertTrue((self.dest / DATABASE / ".git").is_dir())

    def test_wrong_owner_does_not_move_into_known_path(self):
        self.git(self.db, "remote", "set-url", "origin", "https://github.com/another/" + DATABASE)
        self.assertIn("Check its origin", self.place(expect_success=False))
        self.assertTrue((self.db / ".git").is_dir())
        self.assertFalse((self.dest / DATABASE).exists())


if __name__ == "__main__":
    unittest.main()
