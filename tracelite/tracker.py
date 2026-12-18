"""Core of TraceLite: log LLM calls to SQLite, then report on them.

Standard library only, on purpose. No installs, no API keys required to start.
"""

import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone

# Where traces are stored. Override with init("some/other.db") or the
# TRACELITE_DB environment variable (used by the CLI and the dashboard).
_DB_PATH = os.environ.get("TRACELITE_DB", "traces.db")

# Old databases are moved here when init(path, archive=True) is used.
ARCHIVE_DIR = "archive"

# Rough price in USD per 1,000,000 tokens: (input, output).
# These change often -- update them as you learn. Local models are free.
PRICES = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "claude-3-5-sonnet": (3.00, 15.00),
    "llama3": (0.0, 0.0),  # running locally via Ollama = no cost
}


def _archive_existing(path):
    """Move an existing database into archive/ so a new run starts clean.

    Returns the new path, or None if there was nothing worth keeping.
    """
    if not os.path.exists(path):
        return None

    # Only archive databases that actually hold rows.
    conn = sqlite3.connect(path)
    try:
        count = conn.execute("SELECT COUNT(*) FROM traces").fetchone()[0]
    except sqlite3.Error:
        count = 0
    finally:
        conn.close()  # Windows will not let us move a file that is still open
    if count == 0:
        return None

    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    base = os.path.splitext(os.path.basename(path))[0]
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    dest = os.path.join(ARCHIVE_DIR, f"{base}_{stamp}.db")
    counter = 1
    while os.path.exists(dest):
        dest = os.path.join(ARCHIVE_DIR, f"{base}_{stamp}_{counter}.db")
        counter += 1

    os.replace(path, dest)
    return dest


def init(path=None, archive=False):
    """Create the trace database / point TraceLite at it.

    With no path, TRACELITE_DB is used if set, otherwise "traces.db".
    With archive=True, an existing database is first moved to archive/ and a
    brand-new one is created, so each run reports only its own calls while the
    old data is still kept on disk.

        tl.init("traces.db", archive=True)   # fresh run, keeps history
    """
    if path is None:
        path = os.environ.get("TRACELITE_DB", "traces.db")
    global _DB_PATH
    archived = _archive_existing(path) if archive else None
    _DB_PATH = path
    with _db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS traces (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                ts                TEXT    NOT NULL,
                model             TEXT,
                provider          TEXT,
                prompt            TEXT,
                response          TEXT,
                latency_ms        REAL,
                prompt_tokens     INTEGER,
                completion_tokens INTEGER,
                cost_usd          REAL,
                status            TEXT,
                error             TEXT
            )
            """
        )
    if archived:
        print(f"Archived previous traces to {archived}")
    return _DB_PATH


def _connect():
    return sqlite3.connect(_DB_PATH)


@contextmanager
def _db():
    """Open the trace database, save changes on success, always close it.

    Closing matters on Windows: an open file handle stops us from moving or
    deleting the database file.
    """
    conn = sqlite3.connect(_DB_PATH)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def estimate_cost(model, prompt_tokens=0, completion_tokens=0):
    """Estimate USD cost for a call, using the PRICES table."""
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    return (prompt_tokens / 1_000_000) * price_in + (
        completion_tokens / 1_000_000
    ) * price_out


class _Span:
    """Collects the details of one call while it runs."""

    def __init__(self, model, provider, prompt):
        self.model = model
        self.provider = provider
        self.prompt = prompt
        self.response = None
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.started_at = 0.0

    def set_response(self, text, prompt_tokens=0, completion_tokens=0):
        """Call this inside the `with` block once you have the model's reply."""
        self.response = text
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens


@contextmanager
def track(model, provider="unknown", prompt=""):
    """Time and log one LLM call.

    Usage:
        with tl.track("llama3", provider="ollama", prompt=my_prompt) as span:
            reply, pt, ct = call_the_model(my_prompt)
            span.set_response(reply, pt, ct)
    """
    span = _Span(model, provider, prompt)
    span.started_at = time.perf_counter()
    status = "ok"
    error = None
    try:
        yield span
    except Exception as exc:  # record the failure, then let it bubble up
        status = "error"
        error = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        latency_ms = (time.perf_counter() - span.started_at) * 1000
        cost = estimate_cost(span.model, span.prompt_tokens, span.completion_tokens)
        with _db() as conn:
            conn.execute(
                """
                INSERT INTO traces
                    (ts, model, provider, prompt, response, latency_ms,
                     prompt_tokens, completion_tokens, cost_usd, status, error)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    span.model,
                    span.provider,
                    span.prompt,
                    span.response,
                    latency_ms,
                    span.prompt_tokens,
                    span.completion_tokens,
                    cost,
                    status,
                    error,
                ),
            )


def _percentile(sorted_values, pct):
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (pct / 100) * (len(sorted_values) - 1)
    low = int(rank)
    high = min(low + 1, len(sorted_values) - 1)
    frac = rank - low
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * frac


def report():
    """Print a summary of everything logged so far."""
    if not os.path.exists(_DB_PATH):
        print("No traces yet -- run `python examples/quickstart.py` first.")
        return

    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT latency_ms, cost_usd, status FROM traces"
            ).fetchall()
    except sqlite3.Error:
        print("No traces yet -- run `python examples/quickstart.py` first.")
        return

    if not rows:
        print("No traces yet -- run `python examples/quickstart.py` first.")
        return

    latencies = sorted(r[0] for r in rows)
    total_cost = sum(r[1] or 0.0 for r in rows)
    errors = sum(1 for r in rows if r[2] != "ok")

    print("TraceLite report")
    print("-" * 34)
    print(f"calls        : {len(rows)}")
    print(f"total cost   : ${total_cost:.6f}")
    print(f"avg cost/call: ${total_cost / len(rows):.6f}")
    print(f"latency p50  : {_percentile(latencies, 50):.1f} ms")
    print(f"latency p95  : {_percentile(latencies, 95):.1f} ms")
    print(f"errors       : {errors} ({errors / len(rows) * 100:.1f}%)")

    # Week 2: per-model breakdown
    with _db() as conn:
        by_model = conn.execute(
            """
            SELECT model, COUNT(*), SUM(cost_usd), AVG(latency_ms)
            FROM traces
            GROUP BY model
            ORDER BY SUM(cost_usd) DESC
            """
        ).fetchall()

    print()
    print("By model")
    print("-" * 34)
    for model, count, cost, avg_latency in by_model:
        print(
            f"{model:<14} {count:>3} calls  "
            f"{avg_latency:>7.1f} ms avg  ${(cost or 0.0):.6f}"
        )

    # Week 2: the slowest calls
    with _db() as conn:
        slowest = conn.execute(
            """
            SELECT model, latency_ms, prompt
            FROM traces
            ORDER BY latency_ms DESC
            LIMIT 3
            """
        ).fetchall()

    print()
    print("Slowest calls")
    print("-" * 34)
    for model, latency, prompt in slowest:
        snippet = (prompt or "")[:32]
        print(f"{latency:>7.1f} ms  [{model}]  {snippet}")

    # Week 2: cost per day
    with _db() as conn:
        daily = conn.execute(
            """
            SELECT substr(ts, 1, 10) AS day, COUNT(*), SUM(cost_usd)
            FROM traces
            GROUP BY day
            ORDER BY day
            """
        ).fetchall()

    print()
    print("Cost by day")
    print("-" * 34)
    for day, count, cost in daily:
        print(f"{day}  {count:>3} calls  ${(cost or 0.0):.6f}")
