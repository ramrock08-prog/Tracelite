# TraceLite

[![CI](https://github.com/ramrock08-prog/Tracelite/actions/workflows/ci.yml/badge.svg)](https://github.com/ramrock08-prog/Tracelite/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![Zero dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)
[![Latest release](https://img.shields.io/github/v/release/ramrock08-prog/Tracelite)](https://github.com/ramrock08-prog/Tracelite/releases/latest)

A tiny, local, **zero-dependency** LLM observability tracker.

Wrap any LLM call and TraceLite records what happened — the prompt, the response,
latency, token counts, cost and errors — in one SQLite file. Then inspect it with
a CLI report, a local dashboard, or a regression check that tells you which
answers changed after a prompt edit.

## Try it without a terminal

**[Download TraceLite.exe](https://github.com/ramrock08-prog/Tracelite/releases/latest)** and
double-click it. A small window opens with four buttons:

| Button | What it does |
| --- | --- |
| **Generate report** | cost, p50/p95 latency, error rate, slowest calls |
| **Open dashboard** | starts the local dashboard and opens `http://localhost:8765` |
| **Save baseline** | writes `golden.json` for regression testing |
| **Compare with baseline** | shows which answers changed |

<img src="https://api.qrserver.com/v1/create-qr-code/?size=200x200&data=https://github.com/ramrock08-prog/Tracelite/releases/latest" alt="QR code to the latest release" width="200">

Everything runs inside the exe: no Python, no PowerShell, no installs. The
report and dashboard work with no model running; the two regression buttons
need a local Ollama server with `llama3.2`.

## Why TraceLite

Every team ships AI features now. Far fewer can answer:

- How much are our LLM calls costing this week?
- Is it getting slower?
- How often does it fail?
- Did that prompt change make things worse?

Hosted observability platforms (LangSmith, Braintrust, Langfuse) are powerful but
heavy for a small team or a side project. TraceLite is the smallest version that
still answers all four questions: one Python package, one SQLite file, nothing to
install.

## Features

| | |
| --- | --- |
| `tl.track()` | context manager that times one LLM call and logs prompt, response, tokens, cost and any error |
| `tracelite report` | calls, total/avg cost, p50/p95 latency, error rate, per-model breakdown, slowest calls, cost by day |
| `tracelite dashboard` | local web dashboard on `:8765`, auto-refreshing every 3 s |
| `tracelite diff` | LLM regression testing: save a baseline, rerun the prompts, see what changed |
| `init(..., archive=True)` | archives the previous run to `archive/` so each report covers one run |
| zero dependencies | Python standard library only (`sqlite3`, `http.server`, `urllib`, `difflib`) |

## Install

Requires Python 3.10+.

```bash
pip install -e .
tracelite --version
```

This adds the `tracelite` command. Without installing, run the modules directly:
`python -m tracelite.dashboard`, `python -m tracelite.diff`.

## Quick start

### 1. See it work with no model at all

```bash
python examples/quickstart.py
```

Logs four fake calls (plus one deliberate failure) and prints the full report.

### 2. Use a real local model (Ollama)

```powershell
powershell -ExecutionPolicy Bypass -File .\setup_ollama.ps1   # installs Ollama, pulls llama3.2
python examples/real_ollama.py
```

Local models are free, so their cost shows as `$0` — the latency and token counts
are real.

### 3. Track your own calls

```python
import tracelite as tl
from tracelite import ollama

tl.init("traces.db")

prompt = "Summarise this customer ticket in one line: 'I want my money back'."
with tl.track("llama3.2", provider="ollama", prompt=prompt) as span:
    out = ollama.ask(prompt, "llama3.2")
    span.set_response(out["response"], out["prompt_tokens"], out["completion_tokens"])

tl.report()
```

If the block raises, the failure is recorded too and the exception still propagates.

## Commands

```bash
tracelite report              # cost / latency / error report
tracelite dashboard           # local dashboard -> http://localhost:8765
tracelite diff --save         # save the baseline (golden.json)
tracelite diff                # rerun the prompts and compare
tracelite diff --model mistral # test a different Ollama model
```

Environment variables: `TRACELITE_DB` (database path, default `traces.db`),
`TRACELITE_PORT` (dashboard port, default `8765`).

## Regression testing

`testcases.json` holds the prompts to check. `tracelite diff --save` runs them at
`temperature 0` and stores the answers in `golden.json`. Later, `tracelite diff`
reruns the same prompts and prints `SAME` / `CHANGED` with a similarity score for
each one.

It compares text, not meaning: a changed answer is a prompt for a human to look
at, not proof of a bug.

## How it works

```
your code ──► tl.track() ──► your LLM call (Ollama, API, anything)
                  │
                  ▼
            traces.db  (SQLite, one table)
             ▲        ▲            ▲
             │        │            │
       tracelite   tracelite    tracelite
        report     dashboard      diff ◄──► testcases.json / golden.json
```

## Development

```bash
python -m unittest discover -s tests -v     # 16 tests
```

CI runs the suite on Ubuntu, Windows and macOS with Python 3.10, 3.11 and 3.12
(`.github/workflows/ci.yml`).

```
tracelite/
  tracelite/
    tracker.py      # schema, init/archive, track(), report()
    dashboard.py    # stdlib HTTP server + HTML page
    diff.py         # LLM regression testing
    ollama.py       # Ollama HTTP helper
    cli.py          # `tracelite` command
  examples/
    quickstart.py   # fake model, no setup
    real_ollama.py  # real local model via Ollama
  tests/
    test_tracker.py # unit tests
  launcher.py       # tkinter launcher bundled as TraceLite.exe
  setup_ollama.ps1  # one-file Ollama setup (Windows)
  testcases.json    # prompts used by `tracelite diff`
  CHANGELOG.md
```

## Limitations

- Cost is an estimate from a small `PRICES` table in `tracker.py`; update it for
  your provider's current rates. Unknown models are treated as free.
- The dashboard is read-only and meant for `localhost`.
- `diff` compares exact text; it does not judge whether two answers mean the same thing.
- `TraceLite.exe` is a Windows build; elsewhere use the CLI.

## License

[MIT](LICENSE)
