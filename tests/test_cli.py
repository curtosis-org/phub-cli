import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash")


class CliTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.work = Path(workspace.name)
        self.bin = self.work / "bin"
        self.bin.mkdir()
        self.env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}")
        self.env.update(
            PHUBCLI_PREFIX=str(self.work / "install prefix"),
            PHUBCLI_DOWNLOAD_DIR=str(self.work / "downloads"),
            TMPDIR=str(self.work),
            PYTHONDONTWRITEBYTECODE="1",
        )
        self.env.pop("PHUBCLI_COOKIES_FROM_BROWSER", None)
        self.env.pop("TERMUX_VERSION", None)
        self.env.pop("KITTY_WINDOW_ID", None)
        self.env.update(TERM="xterm-256color")

    def stub(self, name, body):
        path = self.bin / name
        path.write_text(f"#!{BASH}\n{body}\n")
        path.chmod(0o755)

    def run_cli(self, *args, **kwargs):
        return subprocess.run(
            args,
            cwd=self.work,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            **kwargs,
        )

    def run_shell(self, command, *args):
        return self.run_cli(BASH, "-c", command, "bash", *args)

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_usage_and_no_terminal(self):
        launcher = ROOT / "phub-cli"
        result = self.run_cli(launcher, "--help", start_new_session=True)
        self.assert_success(result)
        self.assertIn("search query", result.stdout)
        result = self.run_cli(launcher, start_new_session=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("requires an interactive terminal", result.stderr)

    @unittest.skipUnless(shutil.which("jq"), "requires jq")
    def test_categories_handle_bad_responses_and_sort_valid_rows(self):
        self.stub("curl", 'printf "%s" "$RESPONSE"')
        self.env["RESPONSE"] = "<html>Unavailable</html>"
        command = 'source "$1/modules/categories.sh"; get_categories'
        result = self.run_shell(command, ROOT)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "Unexpected categories API response.\n")
        self.env["RESPONSE"] = json.dumps(
            {
                "categories": [
                    {"id": 2, "category": "z-last"},
                    {"id": 1, "category": "a-first"},
                    None,
                ]
            }
        )
        result = self.run_shell(command, ROOT)
        self.assert_success(result)
        self.assertEqual(result.stdout, "1|A First\n2|Z Last\n")

    def test_player_passes_failures_through_and_cookies_are_opt_in(self):
        self.stub("mpv", 'printf "%s\\n" "$@"; exit 7')
        command = 'source "$1/modules/player.sh"; play_video fixture "$2"'
        result = self.run_shell(command, ROOT, "window")
        self.assertEqual(result.returncode, 7)
        self.assertNotIn("cookies-from-browser", result.stdout)
        self.assertNotIn("--vo=", result.stdout)
        self.env["PHUBCLI_COOKIES_FROM_BROWSER"] = "firefox"
        result = self.run_shell(command, ROOT, "terminal")
        self.assertEqual(result.returncode, 7)
        self.assertIn("--vo=caca,tct", result.stdout)
        self.assertIn("cookies-from-browser=firefox", result.stdout)

    def test_terminal_playback_uses_native_graphics_in_kitty_and_retains_text_mode(
        self,
    ):
        self.stub("mpv", 'printf "%s\\n" "$@"')
        self.env["KITTY_WINDOW_ID"] = "1"
        command = 'source "$1/modules/player.sh"; play_video fixture "$2"'
        for mode, output in (("terminal", "kitty,caca,tct"), ("text", "caca,tct")):
            with self.subTest(mode=mode):
                result = self.run_shell(command, ROOT, mode)
                self.assert_success(result)
                self.assertIn("--vo=" + output, result.stdout)

    def test_download_uses_configured_directory_and_actual_status(self):
        self.stub("yt-dlp", 'printf "%s\\n" "$@"; exit 8')
        command = 'source "$1/modules/player.sh"; download_video fixture 2'
        result = self.run_shell(command, ROOT)
        self.assertEqual(result.returncode, 8)
        self.assertNotIn("cookies-from-browser", result.stdout)
        self.assertIn("height<=720", result.stdout)
        self.assertIn(self.env["PHUBCLI_DOWNLOAD_DIR"], result.stdout)
        self.assertTrue(Path(self.env["PHUBCLI_DOWNLOAD_DIR"]).is_dir())

    def test_search_fails_cleanly_on_http_errors_and_preserves_title_delimiters(self):
        (self.work / "requests.py").write_text('''
import os

class RequestException(Exception):
    pass

class HTTPError(RequestException):
    pass

class Response:
    status_code = int(os.environ["FIXTURE_STATUS"])
    text = """<a href="/view_video.php?viewkey=test123" title="Sample | line&#10;two"></a>
    <a href="/view_video.php?viewkey=test123" title="Sample duplicate"></a>"""

    def raise_for_status(self):
        if self.status_code >= 400:
            error = HTTPError()
            error.response = self
            raise error


def get(url, **options):
    assert options["params"] == {"search": "Sample", "page": 2}
    return Response()
''')
        self.env["PYTHONPATH"] = str(self.work)
        args = (sys.executable, ROOT / "modules/search.py", "Sample", "2")
        self.env["FIXTURE_STATUS"] = "503"
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "Could not load videos (HTTP 503).\n")
        self.env["FIXTURE_STATUS"] = "200"
        result = self.run_cli(*args)
        self.assert_success(result)
        self.assertEqual(result.stdout, "test123|Sample | line two\n")

    def test_update_check_accepts_only_a_different_commit(self):
        (self.work / ".version").write_text("a" * 40 + "\n")
        self.stub("curl", 'printf "%s\\n" "$REMOTE_HASH"; exit "${CURL_STATUS:-0}"')
        command = 'DIR=$2; source "$1/modules/updater.sh"; check_for_update'
        for remote, status, expected in (
            ("a" * 40, "0", 1),
            ("b" * 40, "0", 0),
            ("not a SHA", "0", 1),
            ("b" * 40, "22", 1),
        ):
            with self.subTest(remote=remote, status=status):
                self.env.update(REMOTE_HASH=remote, CURL_STATUS=status)
                result = self.run_shell(command, ROOT, self.work)
                self.assertEqual(result.returncode, expected)

    def test_update_runs_in_checkout_and_cleans_up_on_failure_or_success(self):
        self.stub(
            "git",
            """
[[ "$1" == clone ]] || exit 1
for target; do :; done
cat > "$target/install.sh" <<'INSTALLER'
[[ -f ./checkout-marker ]] || exit 10
printf '%s\\n' "$PWD" "$PHUBCLI_PREFIX" > "$UPDATE_TRACE"
exit "$INSTALL_STATUS"
INSTALLER
: > "$target/checkout-marker"
""",
        )
        trace = self.work / "trace"
        self.env["UPDATE_TRACE"] = str(trace)
        command = 'DIR=$2; source "$1/modules/updater.sh"; do_update'
        for status in ("1", "0"):
            with self.subTest(status=status):
                self.env["INSTALL_STATUS"] = status
                result = self.run_shell(command, ROOT, self.work)
                self.assertEqual(result.returncode, int(status))
                checkout, prefix = trace.read_text().splitlines()
                self.assertFalse(Path(checkout).exists())
                self.assertEqual(prefix, self.env["PHUBCLI_PREFIX"])
                self.assertEqual("Updated successfully" in result.stdout, status == "0")

    def test_updater_keeps_current_install_at_the_same_commit(self):
        commit = "b" * 40
        (self.work / ".version").write_text(commit + "\n")
        self.env["REMOTE_HASH"] = commit
        self.stub(
            "git",
            """
if [[ "$1" == -C ]]; then
    printf '%s\\n' "$REMOTE_HASH"
    exit 0
fi
for target; do :; done
printf 'echo installer-ran\\n' > "$target/install.sh"
""",
        )
        command = 'DIR=$2; source "$1/modules/updater.sh"; do_update'
        result = self.run_shell(command, ROOT, self.work)
        self.assertIn("Already up to date.", result.stdout)
        self.assertNotIn("installer-ran", result.stdout)

    def test_install_upgrade_from_another_directory_and_uninstall(self):
        for command in ("curl", "fzf", "jq", "mpv", "yt-dlp"):
            self.stub(command, "exit 0")
        prefix = Path(self.env.pop("PHUBCLI_PREFIX"))
        self.env["PREFIX"] = str(prefix)
        self.env["TERMUX_VERSION"] = "test"
        self.stub("termux-fix-shebang", 'printf "%s\\n" "$1" > "$TMPDIR/shebang-trace"')
        launcher = prefix / "bin/phub-cli"
        launcher.parent.mkdir(parents=True)
        launcher.write_text("legacy launcher")

        install = self.run_cli(BASH, ROOT / "install.sh")
        self.assert_success(install)
        self.assertTrue(launcher.is_symlink())
        for source in (ROOT / "modules").iterdir():
            if source.suffix in (".sh", ".py"):
                installed = prefix / "share/phub-cli/modules" / source.name
                self.assertEqual(installed.read_bytes(), source.read_bytes())
        self.assertRegex(
            (prefix / "share/phub-cli/.version").read_text(), "^[a-f0-9]{40}\\n$"
        )
        self.assertTrue(
            (self.work / "shebang-trace").read_text().endswith("/phub-cli\n")
        )
        self.assert_success(self.run_cli(launcher, "--help"))
        self.assert_success(self.run_cli(BASH, ROOT / "uninstall.sh"))
        self.assertFalse(launcher.is_symlink())
        self.assertFalse((prefix / "share/phub-cli").exists())


if __name__ == "__main__":
    unittest.main()
