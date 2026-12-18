# Changelog

All notable changes to TraceLite are recorded here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.1] - 2026-12-18

### Fixed

- `TRACELITE_DB` is now honoured by the library and `tracelite report`, not just
  by the dashboard. `tl.init()` with no argument also uses it.
- `python launcher.py --selftest` writes `selftest.txt` into the project folder
  instead of trying to write into the Python installation directory.

### Added

- Two tests (18 total) for the environment-variable database path, including a
  fresh-process CLI check.

## [0.2.0] - 2026-12-18

### Added

- `tracelite --version` and `tracelite.__version__`.
- `--model` option for `tracelite diff` (and `python -m tracelite.diff`), default
  `llama3.2`.
- Dashboard shows the prompt column and an error count; cell text is rendered with
  `textContent` instead of `innerHTML`; the page reports "server unreachable"
  instead of sitting on "loading..." when the API call fails.
- Five new tests (16 in total) covering empty-state report, dashboard, and diff.

### Fixed

- `tracelite report` crashed with `sqlite3.OperationalError: no such table: traces`
  on a fresh checkout and created an empty database as a side effect. It now
  prints "No traces yet" and leaves the filesystem alone.
- `dashboard.collect_traces()` raised the same error when the database did not
  exist yet; it now returns an empty result so the page renders.
- `tracelite diff` crashed with `FileNotFoundError` when run outside the project
  folder; it now says `testcases.json` is missing.
- `diff` and `examples/real_ollama.py` now report a missing Ollama model
  (`ollama pull llama3.2`) and request timeouts distinctly from "Ollama is not
  running".
- Ctrl+C on the dashboard exits with a message instead of a traceback.

### Changed

- README rewritten: correct test count (16), correct Python requirement (3.10+),
  architecture diagram, limitations section.

## [0.1.0] - 2026-12-15

### Added

- `tl.init(path, archive=True)` archives the previous run's database to
  `archive/` and starts a clean one, so a report only shows the current run.
- `tracelite diff` — LLM regression testing: save a baseline, rerun the saved
  prompts, and see which answers changed.
- `tracelite dashboard` — a local web dashboard (stdlib `http.server`, no deps)
  served at `http://localhost:8765`, refreshing every 3 seconds.
- `tracelite report` — calls, cost, latency p50/p95, error rate, per-model
  breakdown, slowest calls, and cost by day.
- `tracelite` console command via `pyproject.toml`.
- A PyInstaller launcher (`launcher.py`) published as a double-clickable
  `TraceLite.exe` release asset.
- CI on Ubuntu, Windows and macOS with Python 3.10, 3.11 and 3.12.

### Fixed

- Database connections are now always closed, which stops Windows from locking
  `traces.db` so it can be archived or replaced.
- The launcher runs everything in-process; it used to relaunch itself instead of
  running a command.

### Tests

- 11 unit tests covering cost estimation, percentiles, call recording
  (success and failure), and database archiving.

[Unreleased]: https://github.com/ramrock08-prog/Tracelite/compare/v0.2.1...HEAD
[0.2.1]: https://github.com/ramrock08-prog/Tracelite/releases/tag/v0.2.1
[0.2.0]: https://github.com/ramrock08-prog/Tracelite/releases/tag/v0.2.0
[0.1.0]: https://github.com/ramrock08-prog/Tracelite/releases/tag/v0.1.0