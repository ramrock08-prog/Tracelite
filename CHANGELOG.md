# Changelog

All notable changes to TraceLite are recorded here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2025-12-15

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
- CI on Ubuntu, Windows and macOS with Python 3.9 and 3.12.

### Fixed

- Database connections are now always closed, which stops Windows from locking
  `traces.db` so it can be archived or replaced.
- The launcher runs everything in-process; it used to relaunch itself instead of
  running a command.

### Tests

- 11 unit tests covering cost estimation, percentiles, call recording
  (success and failure), and database archiving.

[Unreleased]: https://github.com/ramrock08-prog/Tracelite/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/ramrock08-prog/Tracelite/releases/tag/v0.1.0