import asyncio
import io
import json
import time
from types import SimpleNamespace as NS

import openai
import pytest
from rich.console import Console

from prism import cli, core
from prism.config import Settings
from prism.desktop import copy_to_clipboard
from prism.theme import ansi_theme


def judge_json(final="Best", reason="fine", scores=None):
    if scores is None:
        scores = [{"member": 1, "score": 8, "reason": reason}]
    return json.dumps({"scores": scores, "final_answer": final})


class FakeClient:
    """Stands in for AsyncOpenAI; never touches the network."""

    def __init__(self, judge, stall=0):
        self.judge, self.stall = judge, stall
        self.chat = NS(completions=self)

    async def create(self, **kwargs):
        if kwargs.get("stream"):
            return self.chunks()
        if isinstance(self.judge, Exception):
            raise self.judge
        return NS(choices=[NS(message=NS(content=self.judge))])

    async def chunks(self):
        yield NS(choices=[NS(delta=NS(content="member answer"))])
        await asyncio.sleep(self.stall)

    async def close(self):
        pass


@pytest.fixture
def run_core(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")
    monkeypatch.setattr(core, "console", core.console)
    monkeypatch.setattr(core, "theme", core.theme)

    def _run(judge, **settings):
        monkeypatch.setattr(openai, "AsyncOpenAI", lambda **_kwargs: FakeClient(judge))
        out = io.StringIO()
        core.configure_ui(Console(file=out, width=200), ansi_theme())
        settings.setdefault("reports_dir", tmp_path / "reports")
        try:
            path, _final = asyncio.run(core.run(Settings(**settings), "q", ["a/one", "b/two"], "c/judge"))
        except SystemExit as exc:
            return exc.code, out.getvalue()
        return path, out.getvalue()

    return _run


def test_markup_in_judge_reason_is_literal(run_core):
    path, out = run_core(judge_json(reason="uses [/x] and [red]"))
    assert "uses [/x] and [red]" in out
    assert "uses [/x] and [red]" in path.read_text(encoding="utf-8")


def test_markup_in_judge_error_keeps_answers(run_core):
    path, out = run_core(RuntimeError("bad [/x]"))
    assert "RuntimeError: bad [/x]" in out
    assert "member answer" in path.read_text(encoding="utf-8")


def test_notify_with_symbol_only_answer(run_core, monkeypatch):
    sent = []
    monkeypatch.setattr(core, "send_notification", lambda title, body: (sent.append(body) or True, ""))
    run_core(judge_json(final="***"), notify=True)
    assert sent == ["Run finished"]


def test_stalled_stream_times_out(monkeypatch):
    monkeypatch.setattr(core, "TIMEOUT_S", 0.2)
    member = core.Member("a/one", "red")
    start = time.time()
    asyncio.run(core.stream_member(FakeClient("", stall=5), member, "q", False))
    assert time.time() - start < 2
    assert member.status == "error"
    assert "Timed out" in member.error


def test_malformed_scores_keep_final_answer():
    assert core.parse_judge('{"scores": 5, "final_answer": "Best"}', 2) == ([None, None], "Best", True)


def test_reports_in_same_second_do_not_overwrite(run_core, monkeypatch):
    class FixedDatetime(core.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 2, 3, 4, 5)

    monkeypatch.setattr(core, "datetime", FixedDatetime)
    first, _ = run_core(judge_json(final="first"))
    second, _ = run_core(judge_json(final="second"))
    assert first != second
    assert "first" in first.read_text(encoding="utf-8")
    assert "second" in second.read_text(encoding="utf-8")


def test_unwritable_reports_dir_still_copies(run_core, tmp_path, monkeypatch):
    blocker = tmp_path / "file"
    blocker.write_text("")
    copied = []
    monkeypatch.setattr(core, "copy_to_clipboard", lambda text: (copied.append(text) or True, "copied"))
    code, out = run_core(judge_json(final="Best"), reports_dir=blocker, copy=True)
    assert code == 1
    assert "Report not saved:" in out
    assert copied == ["Best"]


def _main_with_stdio(monkeypatch, tmp_path, judge, stdin):
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")
    monkeypatch.setattr(core, "console", core.console)
    monkeypatch.setattr(core, "theme", core.theme)
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **_kwargs: FakeClient(judge))
    monkeypatch.setattr("sys.stdin", stdin)
    monkeypatch.setattr("sys.stdout", io.TextIOWrapper(io.BytesIO(), encoding="utf-8"))
    cli.main(["--reports-dir", str(tmp_path / "reports"), "--theme", "ansi", "why"])
    (report,) = (tmp_path / "reports").glob("*.md")
    return report.read_text(encoding="utf-8")


def test_lone_surrogate_does_not_lose_report(xdg_home, tmp_path, monkeypatch):
    text = _main_with_stdio(monkeypatch, tmp_path, judge_json(final="Best \ud83d end"), io.StringIO(""))
    assert "Best ? end" in text


def test_closed_stdin_does_not_crash(xdg_home, tmp_path, monkeypatch):
    assert "Best" in _main_with_stdio(monkeypatch, tmp_path, judge_json(), None)


@pytest.mark.parametrize("errors", ["strict", "surrogateescape"])
def test_invalid_utf8_pipe_is_kept(xdg_home, tmp_path, monkeypatch, errors):
    stdin = io.TextIOWrapper(io.BytesIO(b"boom \xff log"), encoding="utf-8", errors=errors)
    assert "boom \ufffd log" in _main_with_stdio(monkeypatch, tmp_path, judge_json(), stdin)


def test_copy_reports_failure_for_unencodable_text():
    ok, message = copy_to_clipboard("bad \ud83d", which=lambda _name: "/usr/bin/wl-copy")
    assert ok is False
    assert "failed" in message
