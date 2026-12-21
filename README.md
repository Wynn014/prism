# Prism

Prism splits one question across multiple models and synthesizes their perspectives into one best answer.

Ask one question. Three AI models (Claude, DeepSeek, Grok) answer it **at the same time**, streaming into side-by-side panels. Then a **judge** model scores each answer from 1 to 10 and writes one best final answer. Every run is saved as a Markdown report in `reports/`.

## Setup

You need Python 3.9+ and an OpenRouter API key from https://openrouter.ai/keys.

### Arch Linux
```bash
git clone https://github.com/Wynn014/prism.git
cd prism
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export OPENROUTER_API_KEY=sk-or-...      # paste your key
python prism.py "What should a first-year IT student build at a hackathon?"
```

### Windows PowerShell
```powershell
git clone https://github.com/Wynn014/prism.git
cd prism
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:OPENROUTER_API_KEY="sk-or-..."      # paste your key
python prism.py "What should a first-year IT student build at a hackathon?"
```
(If PowerShell blocks the Activate script, just use `.\.venv\Scripts\python.exe prism.py ...` instead.)

Run it with no question and it will ask you for one:
```bash
python prism.py
```

## Options

| Flag | What it does |
|---|---|
| `--mock` | Demo with fake streamed answers. No API key or internet needed. |
| `--free` | Use free `:free` models (no credits needed, but rate-limited). |
| `--models a,b,c` | Pick your own member models. |
| `--judge x` | Pick your own judge model. |

Try the demo right now: `python prism.py --mock "test question"`

## Changing models

Edit the config at the top of `prism.py` (`DEFAULT_MEMBERS`, `DEFAULT_JUDGE`, `FREE_MEMBERS`, `FREE_JUDGE`), or pass flags:
```bash
python prism.py --free "Explain TCP vs UDP"
python prism.py --models anthropic/claude-sonnet-5.5,deepseek/deepseek-chat,x-ai/grok-4.6 --judge google/gemini-4-neon "Explain TCP vs UDP"
```
Current defaults (checked on OpenRouter's model list, Dec 17, 2026):
- Members: `anthropic/claude-sonnet-5.5`, `deepseek/deepseek-v4.1-flash`, `x-ai/grok-4.7`
- Judge: `google/gemini-4-neon`
- Free members: `z-ai/glm-5.3:free`, `google/gemma-4-31b-it:free`, `nvidia/nemotron-3-ultra-550b-a55b:free`
- Free judge: `nvidia/nemotron-3.5-super-vl:free`

Model IDs change over time. Copy current ones from https://openrouter.ai/models.

## If something goes wrong

- If one model errors or times out (120 s), its panel turns red and shows the error, and the run carries on with the others.
- If the judge doesn't return clean JSON, the app pulls out what it can and shows the raw judge text as the final answer.
- Free models sometimes return rate-limit errors. Wait a bit and retry, or use `--mock`.

## Example output

```
╭────────── Prism ───────────╮
│ Explain TCP vs UDP         │
╰────────────────────────────╯
╭── claude-sonnet-5.5 ──╮╭── deepseek-v4.1-flash ──╮╭────── grok-4.7 ──────╮
│ TCP is connection-... ││ UDP is connectionless.. ││ Think of TCP as a... │
╰──── done |  4.2s ─────╯╰───── done |  2.8s ──────╯╰──── done |  3.5s ────╯
                         Scoreboard (judge: gemini-4-neon)
┏━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Member                   ┃ Score ┃  Time ┃ Judge's reason              ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ WINNER claude-sonnet-5.5 │ 9/10  │  4.2s │ Clear, structured...        │
│ deepseek-v4.1-flash      │ 7/10  │  2.8s │ Practical but less...       │
│ grok-4.7                 │ 8/10  │  3.5s │ Good focus on the user...   │
└──────────────────────────┴───────┴───────┴─────────────────────────────┘
╔══════════════ Final answer ══════════════╗
║ ...the judge's synthesized best answer... ║
╚══════════════════════════════════════════╝
Report saved: .../prism/reports/prism-20261217-203000.md
```
