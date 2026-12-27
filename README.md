# Prism

Prism splits one question across multiple models and synthesizes their perspectives into one best answer.

Ask one question. Three AI models (Claude, DeepSeek, Grok) answer it **at the same time**, streaming into side-by-side panels. Then a **judge** model scores each answer from 1 to 10 and writes one best final answer. Every run is saved as a Markdown report.

## Setup

You need Python 3.9+ and an OpenRouter API key from https://openrouter.ai/keys.

### Arch Linux + Hyprland

Install globally with `pipx`, `uv`, or the included `PKGBUILD`:

```bash
git clone https://github.com/Wynn014/prism.git
cd prism

# pipx
pipx install .

# or uv
uv tool install .

# or a local Arch package
makepkg -si

export OPENROUTER_API_KEY=sk-or-...      # paste your key
prism "What should a first-year IT student build at a hackathon?"
```

Optional desktop helpers:

```bash
sudo pacman -S wl-clipboard libnotify
```

`wl-clipboard` provides `wl-copy` for `--copy`. `libnotify` provides `notify-send` for `--notify`.

### Windows PowerShell

```powershell
git clone https://github.com/Wynn014/prism.git
cd prism
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
$env:OPENROUTER_API_KEY="sk-or-..."      # paste your key
prism "What should a first-year IT student build at a hackathon?"
```

If PowerShell blocks the Activate script, use `.\.venv\Scripts\python.exe -m prism ...` instead.

You can still run the compatibility launcher: `python prism.py "question"`.

Run it with no question and it will ask you for one:

```bash
prism
```

## XDG config and reports

Prism follows the XDG Base Directory spec, so it can be run from any working directory:

| What | Default path | Override |
|---|---|---|
| Config | `$XDG_CONFIG_HOME/prism/config.toml` (`~/.config/prism/config.toml`) | `--config PATH` |
| Reports | `$XDG_DATA_HOME/prism/reports/` (`~/.local/share/prism/reports/`) | `--output DIR` / `--reports-dir DIR` |

CLI flags override config. Copy [`examples/config.toml`](examples/config.toml) to get started:

```bash
mkdir -p ~/.config/prism
cp examples/config.toml ~/.config/prism/config.toml
```

Example config:

```toml
[models]
members = [
  "anthropic/claude-sonnet-5.5",
  "deepseek/deepseek-v4.1-flash",
  "x-ai/grok-4.7",
]
judge = "google/gemini-4-neon"

[output]
reports_dir = "~/.local/share/prism/reports"
copy = false
notify = false

[theme]
source = "auto"
```

## Theming

By default Prism uses the terminal's semantic ANSI colors, so it follows whatever palette your terminal already has. On a Caelestia desktop, `--theme auto` (the default) also reads the active Material You scheme from `$XDG_STATE_HOME/caelestia/scheme.json` (`~/.local/state/caelestia/scheme.json`) and falls back to ANSI if that file is missing or unreadable.

```bash
prism --theme ansi "Explain TCP vs UDP"
prism --theme caelestia "Explain TCP vs UDP"
NO_COLOR=1 prism --mock "test question"
```

`NO_COLOR` disables color entirely.

## Options

| Flag | What it does |
|---|---|
| `--mock` | Demo with fake streamed answers. No API key or internet needed. |
| `--free` | Use free `:free` models (no credits needed, but rate-limited). |
| `--models a,b,c` | Pick your own member models. |
| `--judge x` | Pick your own judge model. |
| `--output DIR`, `--reports-dir DIR` | Write Markdown reports to `DIR`. |
| `--config PATH` | Read a specific `config.toml`. |
| `--theme auto\|ansi\|caelestia` | Choose the color source. |
| `-c`, `--copy` | Copy the final synthesized answer with `wl-copy`. |
| `-n`, `--notify` | Send a desktop notification with `notify-send` when the run finishes. |

Try the demo right now: `prism --mock "test question"`

## Hyprland / terminal workflow

Pipe logs or snippets straight into Prism:

```bash
cat error.log | prism "why is this failing?"
echo "Name three uses for a local SQLite cache" | prism
prism --mock --copy --notify "summarize this" < notes.txt
```

If a question is given and stdin is piped, the pipe is appended as extra context. If no question is given, the piped text becomes the question.

`--copy` uses `wl-copy` on Wayland and prints a short message if it is unavailable. `--notify` uses `notify-send` the same way.

## Changing models

Set preferred members and the judge in `~/.config/prism/config.toml`, or pass flags:

```bash
prism --free "Explain TCP vs UDP"
prism --models anthropic/claude-sonnet-5.5,deepseek/deepseek-chat,x-ai/grok-4.6 --judge google/gemini-4-neon "Explain TCP vs UDP"
```

Current defaults (checked on OpenRouter's model list, Dec 17, 2026):

- Members: `anthropic/claude-sonnet-5.5`, `deepseek/deepseek-v4.1-flash`, `x-ai/grok-4.7`
- Judge: `google/gemini-4-neon`
- Free members: `z-ai/glm-5.3:free`, `google/gemma-4-31b-it:free`, `nvidia/nemotron-3-ultra-550b-a55b:free`
- Free judge: `nvidia/nemotron-3.5-super-vl:free`

Model IDs change over time. Copy current ones from https://openrouter.ai/models.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
prism --mock "test question"
```

## If something goes wrong

- If one model errors or times out (120 s), its panel turns red and shows the error, and the run carries on with the others.
- If the judge doesn't return clean JSON, the app pulls out what it can and shows the raw judge text as the final answer.
- Free models sometimes return rate-limit errors. Wait a bit and retry, or use `--mock`.
- If `--copy` or `--notify` cannot find `wl-copy` or `notify-send`, the run still finishes and the report is saved.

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
Report saved: ~/.local/share/prism/reports/prism-20261217-203000.md
```
