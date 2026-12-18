"""TraceLite Launcher - double-click me to use TraceLite.

Everything runs INSIDE this program. No PowerShell, no subprocesses.

Why this matters
----------------
When PyInstaller freezes this file into TraceLite.exe, sys.executable points at
TraceLite.exe itself (not at python.exe). So an old version that did

    subprocess.run([sys.executable, "-m", "tracelite", "report"])

actually re-launched TraceLite.exe -> the same 4 buttons appeared again.

The fix: call the TraceLite library directly in this process, capture what it
prints, and show it in a window. Simple and reliable.

Author: Ram Charan
"""

import contextlib
import io
import os
import sys
import threading
import webbrowser

# --------------------------------------------------------------------------
# 1. Work out where the project lives, and make that the working directory.
#    (traces.db / testcases.json / golden.json are all relative paths.)
# --------------------------------------------------------------------------
def _find_app_dir():
    """Find the folder that contains the tracelite package."""
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = []
    if getattr(sys, "frozen", False):              # running as TraceLite.exe
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        candidates += [os.path.dirname(exe_dir), exe_dir]
    candidates += [here, os.getcwd()]

    for folder in candidates:
        if folder and os.path.isdir(os.path.join(folder, "tracelite")):
            return folder
    return "F:\\tracelite" if os.path.isdir("F:\\tracelite") else os.getcwd()


APP_DIR = _find_app_dir()
os.chdir(APP_DIR)                       # so relative db paths resolve
DB_PATH = os.path.join(APP_DIR, "traces.db")
os.environ.setdefault("TRACELITE_DB", DB_PATH)
sys.path.insert(0, APP_DIR)

import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

import tracelite as tl
from tracelite import dashboard as dash
from tracelite import diff as diffmod

# --------------------------------------------------------------------------
# 2. Small helpers
# --------------------------------------------------------------------------
def _ensure_db():
    """Create traces.db if it is missing (cheap, idempotent)."""
    try:
        tl.init(DB_PATH)
    except Exception as exc:
        messagebox.showerror("Database error", f"Could not open the database:\n{exc}")
        return False
    return True


def _capture(func, *args, **kwargs):
    """Run func() and return everything it printed (stdout + stderr)."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
        try:
            func(*args, **kwargs)
        except Exception as exc:                      # never crash the GUI
            print(f"\nError: {type(exc).__name__}: {exc}")
    return buffer.getvalue()


def _show_output(title, text):
    """Open a scrollable read-only window with the given text."""
    win = tk.Toplevel(_root)
    win.title(title)
    win.geometry("760x480")

    box = scrolledtext.ScrolledText(
        win,
        wrap="word",
        font=("Consolas", 10),
        bg="#11151c",
        fg="#d7dde5",
        insertbackground="#d7dde5",
        relief="flat",
    )
    box.pack(fill="both", expand=True, padx=10, pady=10)
    box.insert("1.0", text if text.strip() else "(no output)")
    box.configure(state="disabled")

    ttk.Button(win, text="Close", command=win.destroy).pack(pady=(0, 10))


# --------------------------------------------------------------------------
# 3. The four features - each one calls the library directly
# --------------------------------------------------------------------------
def run_report():
    if not _ensure_db():
        return
    text = _capture(tl.report)
    _show_output("TraceLite report", text)


def run_dashboard():
    """Serve the dashboard in a background thread, then open the browser."""
    global _server
    if not _ensure_db():
        return

    if _server is not None:
        webbrowser.open(f"http://localhost:{dash.PORT}")
        _set_status(f"Dashboard already running on port {dash.PORT}")
        return

    try:
        httpd = dash.HTTPServer(("localhost", dash.PORT), dash.Handler)
    except OSError:
        # Port busy: assume it is already our dashboard and just open it.
        webbrowser.open(f"http://localhost:{dash.PORT}")
        _set_status(f"Port {dash.PORT} already in use - opened the browser.")
        return

    _server = httpd
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    webbrowser.open(f"http://localhost:{dash.PORT}")
    _set_status(f"Dashboard running at http://localhost:{dash.PORT} (click Stop to end)")


def stop_dashboard():
    global _server
    if _server is None:
        _set_status("Dashboard is not running.")
        return
    try:
        _server.shutdown()
        _server.server_close()
    finally:
        _server = None
    _set_status("Dashboard stopped.")


def run_diff_save():
    if not _ensure_db():
        return
    text = _capture(diffmod.run, save=True)
    _show_output("Save baseline (golden.json)", text)


def run_diff():
    if not _ensure_db():
        return
    text = _capture(diffmod.run, save=False)
    _show_output("Compare with baseline", text)


def _set_status(message):
    status_var.set(message)


# --------------------------------------------------------------------------
# 4. The window
# --------------------------------------------------------------------------
def main():
    global _root, status_var, _server
    _server = None

    _root = tk.Tk()
    _root.title("TraceLite - LLM observability")
    _root.geometry("560x560")
    _root.resizable(False, False)
    _root.configure(bg="#0f1115")

    header = tk.Frame(_root, bg="#2c3e50", pady=18)
    header.pack(fill="x")
    tk.Label(
        header, text="TraceLite", font=("Helvetica", 26, "bold"),
        bg="#2c3e50", fg="white",
    ).pack()
    tk.Label(
        header, text="LLM observability & regression testing",
        font=("Helvetica", 9), bg="#2c3e50", fg="#ecf0f1",
    ).pack(pady=(2, 0))

    body = tk.Frame(_root, bg="#0f1115", padx=18, pady=16)
    body.pack(expand=True, fill="both")

    tk.Label(
        body, text="Choose a feature:", font=("Helvetica", 10),
        bg="#0f1115", fg="#9aa4b2",
    ).pack(pady=(0, 10))

    style = {
        "font": ("Helvetica", 11, "bold"),
        "bg": "#34495e",
        "fg": "white",
        "activebackground": "#3d566e",
        "activeforeground": "white",
        "cursor": "hand2",
        "bd": 0,
        "padx": 14,
        "pady": 9,
    }

    tk.Button(
        body, text="1.  Generate report\n(cost / latency / errors)",
        command=run_report, **style,
    ).pack(fill="x", pady=5)

    tk.Button(
        body, text="2.  Open dashboard\n(http://localhost:8765)",
        command=run_dashboard, **style,
    ).pack(fill="x", pady=5)

    tk.Button(
        body, text="3.  Save baseline\n(golden.json)",
        command=run_diff_save, **style,
    ).pack(fill="x", pady=5)

    tk.Button(
        body, text="4.  Compare with baseline\n(what changed?)",
        command=run_diff, **style,
    ).pack(fill="x", pady=5)

    tk.Button(
        body, text="Stop dashboard", command=stop_dashboard,
        font=("Helvetica", 9), bg="#7f8c8d", fg="white",
        activebackground="#95a5a6", bd=0, cursor="hand2",
    ).pack(fill="x", pady=(10, 0))

    status_var = tk.StringVar(value=f"Project folder: {APP_DIR}")
    tk.Label(
        _root, textvariable=status_var, font=("Helvetica", 8),
        bg="#0f1115", fg="#7f8c8d", wraplength=520, justify="center",
    ).pack(side="bottom", pady=8)

    # Close the dashboard cleanly when the window is closed.
    def on_close():
        if _server is not None:
            try:
                _server.shutdown()
            except Exception:
                pass
        _root.destroy()

    _root.protocol("WM_DELETE_WINDOW", on_close)
    _root.mainloop()


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        # Headless check: verify paths + report work without opening a window.
        # Writes to a file because a --windowed exe has no console.
        lines = [
            f"APP_DIR: {APP_DIR}",
            f"DB exists: {os.path.exists(DB_PATH)}",
            f"Dashboard module: {dash.__name__} (port {dash.PORT})",
            f"Diff module: {diffmod.__name__}",
            "",
        ]
        tl.init(DB_PATH)
        lines.append(_capture(tl.report))
        # A frozen exe sits next to its own folder; a script run should write
        # into the project, not into the Python installation directory.
        if getattr(sys, "frozen", False):
            report_dir = os.path.dirname(os.path.abspath(sys.executable))
        else:
            report_dir = os.path.dirname(os.path.abspath(__file__))
        report_path = os.path.join(report_dir, "selftest.txt")
        with open(report_path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines))
        sys.exit(0)
    main()