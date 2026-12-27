import io
import os
import subprocess
import sys
from pathlib import Path

from prism.cli import build_parser, read_stdin_if_piped, resolve_question
from prism.desktop import copy_to_clipboard, send_notification


ROOT = Path(__file__).resolve().parents[1]


def test_parser_accepts_new_flags():
    args = build_parser().parse_args([
        "--mock", "--copy", "--notify", "--theme", "ansi",
        "--reports-dir", "/tmp/prism-reports", "hello",
    ])
    assert args.mock is True
    assert args.copy is True
    assert args.notify is True
    assert args.theme == "ansi"
    assert args.reports_dir == "/tmp/prism-reports"
    assert args.question == ["hello"]

    short = build_parser().parse_args(["-c", "-n", "--output", "/tmp/out", "q"])
    assert short.copy is True
    assert short.notify is True
    assert short.reports_dir == "/tmp/out"


def test_question_from_args_and_piped_stdin():
    combined = resolve_question(["why", "failing?"], "Traceback: boom", is_tty=False, prompt=lambda: "")
    assert combined.startswith("why failing?")
    assert "Piped input:" in combined
    assert "Traceback: boom" in combined


def test_piped_stdin_alone_becomes_question():
    assert resolve_question([], "just the log", is_tty=False, prompt=lambda: "nope") == "just the log"


def test_prompt_used_when_tty_and_no_input():
    assert resolve_question([], "", is_tty=True, prompt=lambda: " typed ") == "typed"


def test_read_stdin_skips_tty():
    class FakeTTY(io.StringIO):
        def isatty(self):
            return True

    assert read_stdin_if_piped(FakeTTY("ignored")) == ""


def test_read_stdin_reads_pipe():
    class FakePipe(io.StringIO):
        def isatty(self):
            return False

    assert read_stdin_if_piped(FakePipe("from pipe")) == "from pipe"


def test_clipboard_and_notify_fall_back_cleanly():
    ok, message = copy_to_clipboard("answer", which=lambda _name: None)
    assert ok is False
    assert "wl-copy" in message

    ok, message = send_notification("Prism", "done", which=lambda _name: None)
    assert ok is False
    assert "notify-send" in message


def _run_prism(args, *, env, stdin=None, cwd=None):
    merged = os.environ.copy()
    merged.update(env)
    # Keep the interpreter's site-packages visible even if a test overrides HOME.
    extra_paths = [str(ROOT), *[p for p in sys.path if p]]
    merged["PYTHONPATH"] = os.pathsep.join(extra_paths)
    return subprocess.run(
        [sys.executable, "-m", "prism", *args],
        input=stdin,
        text=True,
        capture_output=True,
        cwd=cwd or ROOT,
        env=merged,
        timeout=30,
    )


def test_mock_end_to_end_writes_xdg_report(xdg_home, tmp_path):
    env = {
        "XDG_CONFIG_HOME": str(xdg_home["config"]),
        "XDG_DATA_HOME": str(xdg_home["data"]),
        "XDG_STATE_HOME": str(xdg_home["state"]),
        "HOME": str(xdg_home["root"] / "home"),
        "NO_COLOR": "1",
        "PYTHONPATH": str(ROOT),
    }
    result = _run_prism(["--mock", "test question"], env=env, cwd=tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    reports = list((xdg_home["data"] / "prism" / "reports").glob("prism-*.md"))
    assert len(reports) == 1
    text = reports[0].read_text(encoding="utf-8")
    assert "test question" in text
    assert "Final answer" in text
    assert "Best answer" in text
    assert "Scoreboard" in result.stdout or "Final answer" in result.stdout
    assert "Report saved:" in result.stdout


def test_mock_reads_piped_stdin(xdg_home, tmp_path):
    env = {
        "XDG_CONFIG_HOME": str(xdg_home["config"]),
        "XDG_DATA_HOME": str(xdg_home["data"]),
        "XDG_STATE_HOME": str(xdg_home["state"]),
        "HOME": str(xdg_home["root"] / "home"),
        "NO_COLOR": "1",
        "PYTHONPATH": str(ROOT),
    }
    result = _run_prism(
        ["--mock", "why is this failing?"],
        env=env,
        stdin="ERROR: widget exploded\n",
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    reports = list((xdg_home["data"] / "prism" / "reports").glob("prism-*.md"))
    text = reports[0].read_text(encoding="utf-8")
    assert "why is this failing?" in text
    assert "widget exploded" in text


def test_mock_copy_and_notify_degrade_gracefully(xdg_home, tmp_path):
    env = {
        "XDG_CONFIG_HOME": str(xdg_home["config"]),
        "XDG_DATA_HOME": str(xdg_home["data"]),
        "XDG_STATE_HOME": str(xdg_home["state"]),
        "HOME": str(xdg_home["root"] / "home"),
        "NO_COLOR": "1",
        "PYTHONPATH": str(ROOT),
        "PATH": "/usr/bin:/bin",
    }
    result = _run_prism(["--mock", "--copy", "--notify", "desktop helpers"], env=env, cwd=tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    combined = result.stdout + result.stderr
    assert "Report saved:" in combined
    assert "wl-copy" in combined or "Copied final answer" in combined
    assert "notify-send" in combined or "Desktop notification" in combined or "Prism finished" in combined


def test_output_flag_overrides_reports_dir(xdg_home, tmp_path):
    reports = tmp_path / "custom-reports"
    env = {
        "XDG_CONFIG_HOME": str(xdg_home["config"]),
        "XDG_DATA_HOME": str(xdg_home["data"]),
        "XDG_STATE_HOME": str(xdg_home["state"]),
        "HOME": str(xdg_home["root"] / "home"),
        "NO_COLOR": "1",
        "PYTHONPATH": str(ROOT),
    }
    result = _run_prism(["--mock", "--output", str(reports), "override dir"], env=env, cwd=tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert list(reports.glob("prism-*.md"))
    assert not (xdg_home["data"] / "prism" / "reports").exists()
