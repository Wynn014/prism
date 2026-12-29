"""Command-line entry point for Prism."""
from __future__ import annotations

import argparse
import asyncio
import sys

from rich.console import Console

from prism.config import load_settings, resolve_run_models
from prism.core import configure_ui, run
from prism.theme import no_color_requested, resolve_theme


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Prism: splits one question across multiple models, then a judge scores them and synthesizes their perspectives into one best answer."
    )
    parser.add_argument("question", nargs="*", help="the question (you'll be asked if omitted)")
    parser.add_argument("--mock", action="store_true", help="fake streamed answers, no API key needed")
    parser.add_argument("--free", action="store_true", help="use free (:free) OpenRouter models")
    parser.add_argument("--models", help="comma-separated member model IDs, e.g. a,b,c")
    parser.add_argument("--judge", help="judge model ID")
    parser.add_argument("--config", help="path to config.toml (default: $XDG_CONFIG_HOME/prism/config.toml)")
    parser.add_argument("--output", "--reports-dir", dest="reports_dir",
                        help="directory for Markdown reports (default: $XDG_DATA_HOME/prism/reports)")
    parser.add_argument("-c", "--copy", action="store_true",
                        help="copy the final synthesized answer to the clipboard with wl-copy")
    parser.add_argument("-n", "--notify", action="store_true",
                        help="send a desktop notification with notify-send when the run finishes")
    parser.add_argument("--theme", choices=["auto", "ansi", "caelestia"],
                        help="color source: auto (Caelestia if present, else ANSI), ansi, or caelestia")
    return parser


def read_stdin_if_piped(stdin=None) -> str:
    stdin = sys.stdin if stdin is None else stdin
    if stdin is None or stdin.isatty():
        return ""
    try:
        if hasattr(stdin, "reconfigure"):
            stdin.reconfigure(errors="replace")  # logs may contain invalid UTF-8
        return stdin.read()
    except Exception:
        return ""


def resolve_question(question_parts, piped: str, *, is_tty: bool, prompt) -> str:
    question = " ".join(question_parts).strip()
    piped = (piped or "").strip()
    if question and piped:
        return f"{question}\n\nPiped input:\n{piped}"
    if question:
        return question
    if piped:
        return piped
    if is_tty:
        try:
            return prompt().strip()
        except (EOFError, KeyboardInterrupt):
            return ""
    return ""


def main(argv: list[str] | None = None) -> None:
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # an unprintable character must not end the run

    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        settings = load_settings(cli={
            "config": args.config,
            "models": args.models,
            "judge": args.judge,
            "free": args.free,
            "reports_dir": args.reports_dir,
            "copy": args.copy,
            "notify": args.notify,
            "theme": args.theme,
            "mock": args.mock,
        })
    except Exception as exc:
        print(f"Failed to read config: {exc}", file=sys.stderr)
        sys.exit(1)

    resolved_theme = resolve_theme(settings.theme)
    console = Console(no_color=resolved_theme.no_color or no_color_requested())
    configure_ui(console, resolved_theme)

    members, judge_model = resolve_run_models(
        settings, cli_models=args.models, cli_judge=args.judge, cli_free=args.free
    )

    piped = read_stdin_if_piped()
    question = resolve_question(
        args.question,
        piped,
        is_tty=sys.stdin is not None and sys.stdin.isatty(),
        prompt=lambda: console.input(f"[{resolved_theme.prompt}]Ask Prism:[/] "),
    )
    if not question:
        console.print(f"[{resolved_theme.error}]No question given.[/]")
        sys.exit(1)
    try:
        asyncio.run(run(settings, question, members, judge_model))
    except KeyboardInterrupt:
        console.print(f"\n[{resolved_theme.winner}]Cancelled.[/]")
