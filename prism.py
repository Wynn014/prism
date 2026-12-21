#!/usr/bin/env python3
"""Prism: ask one question, watch 3 AI models answer in parallel (streamed,
side by side), then a judge model scores them and synthesizes their perspectives into
one best answer."""
import argparse, asyncio, json, os, random, re, sys, time
from datetime import datetime
from pathlib import Path

from rich import box
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

# ---------------------------------------------------------------- config
BASE_URL = "https://openrouter.ai/api/v1"
# Default (paid) models. All IDs were checked against OpenRouter's model list on Dec 17, 2026.
DEFAULT_MEMBERS = [
    "anthropic/claude-sonnet-5.5",
    "deepseek/deepseek-v4.1-flash",
    "x-ai/grok-4.7",
]
DEFAULT_JUDGE = "google/gemini-4-neon"
# Free models for --free (no credits needed, but free models are rate-limited).
FREE_MEMBERS = [
    "z-ai/glm-5.3:free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
]
FREE_JUDGE = "nvidia/nemotron-3.5-super-vl:free"
TIMEOUT_S = 120        # per model call
MAX_TOKENS = 1200
COLORS = ["magenta", "cyan", "green", "yellow"]

console = Console()


class Member:
    """State of one model shown in its panel."""
    def __init__(self, model, color):
        self.model, self.color = model, color
        self.text, self.error, self.status = "", None, "waiting"
        self.start = self.end = None

    @property
    def elapsed(self):
        if self.start is None:
            return 0.0
        return (self.end or time.time()) - self.start

    @property
    def ok(self):
        return self.status == "done" and bool(self.text.strip())


def short_name(model):
    return model.split("/")[-1]


# ---------------------------------------------------------------- model calls
async def stream_member(client, m: Member, question, mock, idx=0):
    m.start, m.status = time.time(), "streaming"
    try:
        if mock:
            await mock_stream(m, question, idx)
        else:
            stream = await asyncio.wait_for(client.chat.completions.create(
                model=m.model,
                messages=[
                    {"role": "system", "content": "You are one of several AI models answering the same question. "
                     "Answer clearly and concisely (under ~250 words), using Markdown if helpful."},
                    {"role": "user", "content": question},
                ],
                max_tokens=MAX_TOKENS, stream=True,
            ), timeout=TIMEOUT_S)
            async for chunk in stream:
                if time.time() - m.start > TIMEOUT_S:
                    raise asyncio.TimeoutError()
                if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                    m.text += chunk.choices[0].delta.content
            if not m.text.strip():
                raise RuntimeError("empty response")
        m.status = "done"
    except asyncio.TimeoutError:
        m.error, m.status = f"Timed out after {TIMEOUT_S}s", "error"
    except Exception as e:  # one model failing must not stop the run
        m.error, m.status = f"{type(e).__name__}: {str(e)[:300]}", "error"
    finally:
        m.end = time.time()


async def mock_stream(m, question, idx=0):
    """Fake streamed answer for --mock (no API key needed)."""
    canned = [
        f"Great question. On '{question}', I'd start by breaking it into small steps: "
        "define the goal, pick the simplest tools, then build a tiny working version first. "
        "Iterate from there and test early.\n\n**Key idea:** ship something small, then improve it.",
        f"Regarding '{question}': the practical path is to research what already exists, "
        "reuse open-source pieces, and focus on one demo-worthy feature. Keep costs low "
        "by using free tiers while prototyping.",
        f"Here's my take on '{question}': think about who uses it and what 'done' looks like. "
        "Build the core flow end to end, measure it, and only then polish. "
        "A clear demo beats a half-finished big idea.",
    ]
    words = canned[idx % 3].split(" ")
    for w in words:
        await asyncio.sleep(random.uniform(0.02, 0.08))
        m.text += w + " "


JUDGE_PROMPT = """You are the judge of Prism, which splits one question across multiple models and synthesizes their perspectives. Question from the user:
{question}

Answers from the models:
{answers}

Evaluate each answer. Reply with ONLY a JSON object (no code fences) in this exact shape:
{{"scores": [{{"member": 1, "score": 8, "reason": "one short line"}}, ...],
  "final_answer": "the best possible synthesized answer in Markdown, combining the strongest points"}}
Use member numbers 1..{n} in the order given. Scores are integers 1-10."""


async def ask_judge(client, judge_model, question, members, mock):
    good = [(i, m) for i, m in enumerate(members) if m.ok]
    answers = "\n\n".join(f"### Member {k+1}: {m.model}\n{m.text}" for k, (_, m) in enumerate(good))
    prompt = JUDGE_PROMPT.format(question=question, answers=answers, n=len(good))
    if mock:
        await asyncio.sleep(1.5)
        canned = [(9, "Clear, structured, actionable steps."), (7, "Practical but less specific."),
                  (8, "Good focus on the user and the demo.")]
        scores = [{"member": k + 1, "score": s, "reason": r} for k, (s, r) in enumerate(canned[:len(good)])]
        raw = json.dumps({"scores": scores, "final_answer":
            f"## Best answer\n\nFor **{question}**, start small: define the goal and the user, "
            "reuse existing tools, build the core flow end to end, then test and polish.\n\n"
            "- Ship a tiny working version first\n- Measure, then improve\n- A clear demo wins"})
    else:
        resp = await asyncio.wait_for(client.chat.completions.create(
            model=judge_model, messages=[{"role": "user", "content": prompt}],
            max_tokens=MAX_TOKENS * 2,
        ), timeout=TIMEOUT_S)
        raw = resp.choices[0].message.content or ""
    return parse_judge(raw, len(good)), good


def parse_judge(raw, n):
    """Parse the judge's JSON; fall back gracefully if it isn't valid JSON."""
    data = None
    cleaned = re.sub(r"^\s*```(?:json)?|```\s*$", "", raw.strip(), flags=re.M)
    for candidate in (cleaned, raw[raw.find("{"): raw.rfind("}") + 1]):
        try:
            data = json.loads(candidate)
            break
        except Exception:
            continue
    scores = [None] * n
    if isinstance(data, dict):
        for s in data.get("scores", []) or []:
            try:
                k = int(s.get("member")) - 1
                if 0 <= k < n:
                    scores[k] = {"score": float(s.get("score", 0)), "reason": str(s.get("reason", ""))}
            except Exception:
                pass
        final = str(data.get("final_answer") or "").strip()
        if final:
            return scores, final, True
    # Fallback: pull any score numbers, and show the raw text as the final answer.
    for k, val in enumerate(re.findall(r'"?score"?\s*[:=]\s*"?(\d+(?:\.\d+)?)', raw)[:n]):
        scores[k] = {"score": float(val), "reason": "(parsed from raw judge output)"}
    final = raw
    m = re.search(r'"final_answer"\s*:\s*"(.*)', raw, re.S)
    if m:
        final = m.group(1).replace('\\n', '\n').replace('\\"', '"').rstrip('" \n}')
    return scores, final.strip() or "(judge returned nothing)", False


# ---------------------------------------------------------------- rendering
def member_panel(m: Member, height):
    icon = {"waiting": "...", "streaming": "typing", "done": "done", "error": "failed"}[m.status]
    if m.error:
        body = Text(m.error, style="bold red")
    else:
        body = Markdown(m.text or " ")
    border = "red" if m.error else m.color
    return Panel(body, title=f"[{m.color}]{short_name(m.model)}[/]", height=height,
                 subtitle=f"{icon} | {m.elapsed:4.1f}s", border_style=border, box=box.ROUNDED)


def grid(members):
    # Fit the panel height to the longest answer so short answers don't leave big empty boxes.
    width = max(20, console.size.width // max(1, len(members)) - 4)
    longest = max(len(m.text or m.error or "") for m in members)
    height = min(max(10, console.size.height - 4), max(8, longest // width * 2 + 6))
    t = Table.grid(expand=True)
    for _ in members:
        t.add_column(ratio=1)
    t.add_row(*[member_panel(m, height) for m in members])
    return t


def scoreboard(members, scores, good, judge_model):
    by_index = {orig: scores[k] for k, (orig, _) in enumerate(good)}
    valid = [s["score"] for s in scores if s]
    best = max(valid) if valid else None
    t = Table(title=f"Scoreboard (judge: {short_name(judge_model)})", box=box.HEAVY_HEAD, expand=True)
    t.add_column("Member", style="bold")
    t.add_column("Score", justify="center")
    t.add_column("Time", justify="right")
    t.add_column("Judge's reason")
    for i, m in enumerate(members):
        if not m.ok:
            t.add_row(short_name(m.model), "-", f"{m.elapsed:.1f}s", Text(m.error or "no answer", style="red"))
            continue
        s = by_index.get(i)
        win = s is not None and best is not None and s["score"] == best
        score = "-" if s is None else f"{s['score']:g}/10"
        t.add_row(("WINNER " if win else "") + short_name(m.model), score, f"{m.elapsed:.1f}s",
                  s["reason"] if s else "(no score)", style="bold yellow" if win else None)
    return t


def save_report(question, members, scores, good, final, judge_model, ok_json):
    out = Path(__file__).resolve().parent / "reports"
    out.mkdir(exist_ok=True)
    path = out / f"prism-{datetime.now():%Y%m%d-%H%M%S}.md"
    by_index = {orig: scores[k] for k, (orig, _) in enumerate(good)}
    lines = ["# Prism Report", "", f"*{datetime.now():%Y-%m-%d %H:%M}*", "",
             "## Question", "", question, "", "## Model answers", ""]
    for i, m in enumerate(members):
        s = by_index.get(i)
        tag = f" - score {s['score']:g}/10" if s else ""
        lines += [f"### {m.model}{tag}", ""]
        if s and s["reason"]:
            lines += [f"> Judge: {s['reason']}", ""]
        lines += [m.text.strip() if m.ok else f"**Error:** {m.error or 'no answer'}", ""]
    lines += [f"## Final answer (judge: {judge_model})", ""]
    if not ok_json:
        lines += ["*(Judge output was not valid JSON; fallback parsing used.)*", ""]
    lines += [final, ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


# ---------------------------------------------------------------- main
async def run(args, question):
    models = args.models.split(",") if args.models else (FREE_MEMBERS if args.free else DEFAULT_MEMBERS)
    judge_model = args.judge or (FREE_JUDGE if args.free else DEFAULT_JUDGE)
    models = [x.strip() for x in models if x.strip()]
    members = [Member(mid, COLORS[i % len(COLORS)]) for i, mid in enumerate(models)]

    client = None
    if not args.mock:
        key = os.environ.get("OPENROUTER_API_KEY")
        if not key:
            console.print("[bold red]OPENROUTER_API_KEY is not set.[/] Set it, or try [bold]--mock[/].")
            sys.exit(1)
        from openai import AsyncOpenAI
        client = AsyncOpenAI(base_url=BASE_URL, api_key=key, default_headers={"X-Title": "Prism"})

    mode = " (mock mode)" if args.mock else ""
    console.print(Panel(Text(question, style="bold"), title="Prism" + mode, border_style="blue"))

    # Stream all members in parallel, redrawing the side-by-side panels as tokens arrive.
    with Live(grid(members), console=console, refresh_per_second=8, transient=True) as live:
        tasks = [asyncio.create_task(stream_member(client, m, question, args.mock, i)) for i, m in enumerate(members)]
        while not all(t.done() for t in tasks):
            live.update(grid(members))
            await asyncio.sleep(0.1)
        live.update(grid(members))
    console.print(grid(members))  # keep the finished panels in the scrollback

    if not any(m.ok for m in members):
        console.print("[bold red]All models failed. Nothing to judge.[/]")
        sys.exit(2)

    with console.status(f"Judge [bold]{short_name(judge_model)}[/] is deliberating..."):
        try:
            (scores, final, ok_json), good = await ask_judge(client, judge_model, question, members, args.mock)
        except Exception as e:
            console.print(f"[bold red]Judge failed:[/] {type(e).__name__}: {e}")
            good = [(i, m) for i, m in enumerate(members) if m.ok]
            scores, ok_json = [None] * len(good), False
            final = "\n\n".join(f"**{m.model}:**\n\n{m.text}" for _, m in good)

    console.print(scoreboard(members, scores, good, judge_model))
    console.print(Panel(Markdown(final), title="Final answer", border_style="gold1", box=box.DOUBLE))
    if not ok_json:
        console.print("[dim]Note: judge output wasn't clean JSON, so fallback parsing was used.[/]")
    path = save_report(question, members, scores, good, final, judge_model, ok_json)
    console.print(f"Report saved: [bold]{path}[/]")
    if client:
        await client.close()


def main():
    if sys.platform == "win32":  # avoid encoding errors with box characters on older consoles
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    p = argparse.ArgumentParser(description="Prism: splits one question across multiple models, then a judge scores them and synthesizes their perspectives into one best answer.")
    p.add_argument("question", nargs="*", help="the question (you'll be asked if omitted)")
    p.add_argument("--mock", action="store_true", help="fake streamed answers, no API key needed")
    p.add_argument("--free", action="store_true", help="use free (:free) OpenRouter models")
    p.add_argument("--models", help="comma-separated member model IDs, e.g. a,b,c")
    p.add_argument("--judge", help="judge model ID")
    args = p.parse_args()
    question = " ".join(args.question).strip()
    if not question:
        try:
            question = console.input("[bold blue]Ask Prism:[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            question = ""
    if not question:
        console.print("[red]No question given.[/]")
        sys.exit(1)
    try:
        asyncio.run(run(args, question))
    except KeyboardInterrupt:
        console.print("\n[yellow]Cancelled.[/]")


if __name__ == "__main__":
    main()
