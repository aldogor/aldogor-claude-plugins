"""Tests for publish.py. Run with: python -m unittest test_publish.py (from this folder) or with pytest.

Every test builds a private repository and a public clone in a temporary folder; nothing outside it is read or
written. Git must be on the PATH; commits carry a test identity set through the environment. Fake credentials
are assembled at run time, so this file never matches a secrets scan itself.
"""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import publish as pub  # noqa: E402

GIT_ENV = {"GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.org", "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.org"}
FAKE_AWS = "AKIA" + "IOSFODNN7EXAMPLE"
# The Contributions row of a public copy's README (aldogor-share, section 4), which the publication requires.
ROW = "| Contributions | Welcome as [GitHub Issues](https://github.com/owner/proj/issues), including proposed fixes. This repository is published from the project's private working repository, where changes are made, so it does not take pull requests; an accepted fix appears here with the next update. |\n"


def git(repo: pathlib.Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class PublishTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._tmp.name)
        patcher = mock.patch.dict(os.environ, GIT_ENV)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._tmp.cleanup)
        self.private = self.tmp / "proj-lab"
        self.target = self.tmp / "proj"

    def repo(self, files: dict[str, str], manifest: str) -> pathlib.Path:
        """A private repository with the files and .publishlist committed."""
        self.private.mkdir()
        git(self.private, "init", "-q", "-b", "main")
        for rel, text in {**files, ".publishlist": manifest}.items():
            write(self.private / rel, text)
        git(self.private, "add", "-A")
        git(self.private, "commit", "-q", "-m", "first")
        return self.private

    def published(self) -> list[str]:
        return sorted(git(self.target, "ls-files").split())

    def run_publish(self, **kw):
        kw.setdefault("message", "Add the first files")
        return pub.publish(self.private, log=lambda *_: None, **kw)

    def test_publishes_the_listed_files_with_renames_and_nothing_else(self):
        self.repo(
            {"app/main.py": "x", "app/__pycache__/m.pyc": "c", "public/README.md": "public readme\n" + ROW, "public/meta/m.json": "{}", "docs/notes.md": "private", "CLAUDE.md": "rules"},
            "target: ../proj\napp/**\nCLAUDE.md\npublic/README.md -> README.md\npublic/meta/** -> .meta/\n",
        )
        commit, target = self.run_publish()
        self.assertEqual(target, self.target.resolve())
        self.assertIn("Add the first files", commit)
        self.assertEqual(self.published(), [".meta/m.json", "CLAUDE.md", "README.md", "app/main.py"])
        # the same state publishes nothing new
        self.assertEqual(self.run_publish()[0], None)

    def test_a_publication_needs_a_message_written_for_the_public(self):
        self.repo({"a.md": "a"}, "target: ../proj\na.md\n")
        refused = {
            "": "no commit message",
            "Publish 59f9eab: the README": "commit hash",
            "Merge pull request #18 from owner/review-2026-11-22": "merge line",
            "tool 0.23.0": "only names and versions",
            "tool 0.25.0, other 0.13.0": "only names and versions",
        }
        for message, reason in refused.items():
            with self.subTest(message=message), self.assertRaises(pub.PublishError) as e:
                self.run_publish(message=message)
            self.assertIn(reason, str(e.exception))
        self.assertFalse(self.target.exists())  # nothing was written before the refusals
        # a version with what changed, and ordinary words made of the letters a to f, publish
        commit, _ = self.run_publish(message="tool 0.25.0: a faded decade of accepted changes")
        self.assertIn("tool 0.25.0", commit)

    def test_two_message_options_make_subject_and_body_as_in_git(self):
        self.repo({"a.md": "a"}, "target: ../proj\na.md\n")
        with mock.patch.object(pub, "publish", return_value=(None, self.target)) as called:
            pub.main(["--repo", str(self.private), "-m", "tool 1.1.0: a clearer page", "-m", "The page says what changed."])
        self.assertEqual(called.call_args.args[2], "tool 1.1.0: a clearer page\n\nThe page says what changed.")

    def test_check_alone_needs_no_message(self):
        self.repo({"a.md": "a"}, "target: ../proj\na.md\n")
        self.assertEqual(pub.publish(self.private, check_only=True, log=lambda *_: None)[0], None)

    def test_a_file_dropped_from_the_list_leaves_the_public_tree(self):
        self.repo({"a.md": "a", "b.md": "b"}, "target: ../proj\na.md\nb.md\n")
        self.run_publish()
        write(self.private / ".publishlist", "target: ../proj\na.md\n")
        git(self.private, "commit", "-qam", "drop b")
        self.run_publish()
        self.assertEqual(self.published(), ["a.md"])

    def test_globs_hold_back_never_public_files(self):
        self.repo({"README.md": "r\n" + ROW, "JOURNAL.md": "j", "CLAUDE.local.md": "l", "literature/bibliography.json": "[]", "literature/Smith_2020.md": "text"}, "target: ../proj\n*.md\nliterature/**\n")
        logs = []
        pub.publish(self.private, message="Add the readme and the bibliography", log=logs.append)
        self.assertEqual(self.published(), ["README.md", "literature/bibliography.json"])
        self.assertTrue(any("held back" in l and "JOURNAL.md" in l and ".publishlist" not in l for l in logs))

    def test_an_explicit_never_public_file_stops_the_publication(self):
        self.repo({"JOURNAL.md": "j"}, "target: ../proj\nJOURNAL.md\n")
        with self.assertRaises(pub.PublishError) as ctx:
            self.run_publish()
        self.assertIn("JOURNAL.md never goes public", str(ctx.exception))
        self.assertFalse(self.target.exists())

    def test_a_stale_rule_or_a_credential_stops_the_publication(self):
        self.repo({"a.md": "a", "cfg.py": f"KEY = '{FAKE_AWS}'"}, "target: ../proj\na.md\ngone/**\n")
        with self.assertRaises(pub.PublishError) as ctx:
            self.run_publish()
        self.assertIn("rule matches no committed file: gone/**", str(ctx.exception))
        write(self.private / ".publishlist", "target: ../proj\na.md\ncfg.py\n")
        git(self.private, "commit", "-qam", "fix")
        with self.assertRaises(pub.PublishError) as ctx:
            self.run_publish()
        self.assertIn("AWS access key in cfg.py", str(ctx.exception))
        self.assertNotIn(FAKE_AWS, str(ctx.exception))

    def test_a_local_value_in_another_shape_stops_the_publication_without_being_printed(self):
        # The failure on record: a test held the file ID of the link in local.properties, inside a different URL.
        file_id = "1abcDEF" + "234ghiJKL567mnoPQR890"
        self.repo({".gitignore": "local.properties\n", "UpdateTest.kt": f"val url = \"https://host.example/file/d/{file_id}/view\"\n", "a.md": "a"}, "target: ../proj\n*.kt\na.md\n")
        write(self.private / "local.properties", f"# the update link\nUPDATE_URL=https://host.example/uc?export=download&id={file_id}\n")
        with self.assertRaises(pub.PublishError) as ctx:
            self.run_publish()
        self.assertIn("UpdateTest.kt holds the value of UPDATE_URL from local.properties", str(ctx.exception))
        self.assertNotIn(file_id, str(ctx.exception))
        self.assertFalse(self.target.exists())

    def test_a_whole_value_from_an_ignored_env_file_stops_the_publication(self):
        secret = "s3cret" + "-value"
        self.repo({".gitignore": ".env\n", "conf/app.py": f"PASSWORD = '{secret}'\n"}, "target: ../proj\nconf/**\n")
        write(self.private / ".env", f"export DB_PASSWORD=\"{secret}\"\n")
        with self.assertRaises(pub.PublishError) as ctx:
            self.run_publish(check_only=True)
        self.assertIn("conf/app.py holds the value of DB_PASSWORD from .env", str(ctx.exception))
        self.assertNotIn(secret, str(ctx.exception))

    def test_placeholders_ordinary_settings_and_tracked_templates_publish(self):
        self.repo(
            {".gitignore": ".env\n", ".env.example": "API_KEY=your_key_here\n", "app.py": "MODE = 'production'\nNAME = 'MyApplication'\nKEY = 'your_key_here'\nBASE = 'http://localhost:3000/api'\nDB = 'postgresql+psycopg://app:app@localhost:5432/app'\n"},
            "target: ../proj\napp.py\n.env.example\n",
        )
        write(self.private / ".env", "NODE_ENV=production\nAPP_NAME=MyApplication\nAPI_KEY=your_key_here\nBASE_URL=http://localhost:3000/api\nDATABASE_URL=postgresql+psycopg://app:app@localhost:5432/app\nPORT=3000\n# OLD=a-commented-value-1234\n")
        self.assertIsNotNone(self.run_publish()[0])

    def test_a_variable_declared_public_publishes(self):
        host = "https://api.example.org/" + "v2"
        self.repo({".gitignore": ".env\n", "README.md": f"The service answers at {host}.\n" + ROW}, f"target: ../proj\npublic-value: SERVICE_URL\nREADME.md\n")
        write(self.private / ".env", f"SERVICE_URL={host}\n")
        self.assertIsNotNone(self.run_publish()[0])

    def test_only_committed_content_is_published(self):
        self.repo({"a.md": "committed"}, "target: ../proj\na.md\n")
        write(self.private / "a.md", "not yet committed")
        self.run_publish()
        self.assertEqual((self.target / "a.md").read_text(encoding="utf-8"), "committed")

    def test_check_mode_writes_nothing_and_commands_run(self):
        self.repo({"a.md": "a"}, f"target: ../proj\ncheck: {{python}} -c \"import sys; sys.exit(0)\"\na.md\n")
        self.assertEqual(self.run_publish(check_only=True)[0], None)
        self.assertFalse(self.target.exists())
        write(self.private / ".publishlist", "target: ../proj\ncheck: {python} -c \"import sys; sys.exit(3)\"\na.md\n")
        git(self.private, "commit", "-qam", "failing check")
        with self.assertRaises(pub.PublishError):
            self.run_publish()

    def test_validate_runs_on_the_written_tree_before_the_commit(self):
        self.repo({"a.md": "a"}, "target: ../proj\nvalidate: {python} -c \"import pathlib, sys; sys.exit(0 if pathlib.Path(sys.argv[1], 'a.md').exists() else 1)\" {target}\na.md\n")
        commit, _ = self.run_publish()
        self.assertIsNotNone(commit)

    def test_main_reports_findings_with_exit_code_1(self):
        self.repo({"a.md": "a"}, "target: ../proj\nmissing.md\n")
        with mock.patch("sys.stdout.reconfigure", create=True):
            self.assertEqual(pub.main(["--repo", str(self.private)]), 1)

    def test_a_readme_without_the_contributions_row_stops_the_publication(self):
        # a Bug reports row alone is not the standard: the row that refuses pull requests must be there
        self.repo({"README.md": "| Bug reports | [GitHub Issues](https://github.com/owner/proj/issues) |\n"}, "target: ../proj\nREADME.md\n")
        with self.assertRaises(pub.PublishError) as caught:
            self.run_publish()
        self.assertIn("no Contributions row", str(caught.exception))
        self.assertFalse(self.target.exists())  # nothing was written

    def test_a_published_claude_md_with_the_open_list_stops_the_publication(self):
        # The open list is the project's private state; a CLAUDE.md without it may go public.
        self.repo({"CLAUDE.md": "# Proj\n\nRules.\n\n## Open\n\n- the grant, waits on the call\n"}, "target: ../proj\nCLAUDE.md\n")
        with self.assertRaises(pub.PublishError) as caught:
            self.run_publish()
        self.assertIn("CLAUDE.md holds the open list", str(caught.exception))
        self.assertFalse(self.target.exists())
        write(self.private / "CLAUDE.md", "# Proj\n\nRules.\n")
        git(self.private, "commit", "-qam", "open list kept private")
        self.assertIsNotNone(self.run_publish()[0])

    def test_open_pull_requests_on_the_public_repository_stop_the_publication(self):
        self.repo({"a.md": "a"}, "target: ../proj\na.md\n")
        self.run_publish()  # a first publication creates the clone, which has no origin yet: nothing to ask
        git(self.target, "remote", "add", "origin", "https://github.com/owner/proj.git")
        write(self.private / "a.md", "b")
        git(self.private, "commit", "-q", "-am", "second")
        with mock.patch.object(pub, "pull_requests_open", return_value=True) as asked:
            with self.assertRaises(pub.PublishError) as caught:
                self.run_publish()
        asked.assert_called_once_with("owner/proj")
        self.assertIn("pull requests are open on owner/proj", str(caught.exception))
        # turned off, or GitHub not answering, lets the publication through
        for answer in (False, None):
            with mock.patch.object(pub, "pull_requests_open", return_value=answer):
                self.run_publish()

    def test_the_pull_requests_setting_is_read_from_gh(self):
        done = lambda out, code=0: subprocess.CompletedProcess([], code, stdout=out, stderr="")
        for out, code, expected in (("true\n", 0, True), ("false\n", 0, False), ("", 1, None), ("null\n", 0, None)):
            with mock.patch.object(pub.subprocess, "run", return_value=done(out, code)) as run:
                self.assertIs(pub.pull_requests_open("owner/proj"), expected)
            self.assertEqual(run.call_args.args[0][:3], ["gh", "api", "repos/owner/proj"])
        with mock.patch.object(pub.subprocess, "run", side_effect=FileNotFoundError):  # no gh CLI on this machine
            self.assertIsNone(pub.pull_requests_open("owner/proj"))


if __name__ == "__main__":
    unittest.main()
