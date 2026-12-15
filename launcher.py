"""TraceLite Launcher - Double-click to run any feature.

This tkinter-based launcher lets you run the main TraceLite features
without opening PowerShell or typing commands.

Author: Ram Charan
"""

import sys
import os
import subprocess
import tkinter as tk
from tkinter import messagebox

# CRITICAL: Ensure tracelite is always importable from this exe
sys.path.insert(0, r"F:\tracelite")
import tracelite as tl


def ensure_database():
    """Ensure traces.db exists, initialize if not."""
    db_path = r"F:\tracelite\traces.db"
    if not os.path.exists(db_path):
        try:
            tl.init(db_path)
            return True
        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to initialize database:\n{e}")
            return False
    return True


def run_report():
    """Run tracelite report in a subprocess."""
    try:
        # Ensure database exists first
        ensure_database()
        
        result = subprocess.run(
            [sys.executable, "-m", "tracelite", "report"],
            cwd=r"F:\tracelite",
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        output = result.stdout[:400] if result.stdout else ""
        error = result.stderr[:300] if result.stderr else ""
        msg = "TraceLite Report\n\n"
        if output:
            msg += f"Output:\n{output}\n"
        if error:
            msg += f"Errors/Info:\n{error}\n"
        if not output and not error:
            msg += "No trace data found. Run an LLM call first (e.g., python examples/real_ollama.py)."
        messagebox.showinfo("TraceLite Report", msg)
    except subprocess.TimeoutExpired:
        messagebox.showerror("Error", "Report timed out after 30 seconds.\n\nMake sure Ollama is running and your model is loaded.")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to run report:\n{e}")


def run_dashboard():
    """Run tracelite dashboard in a subprocess."""
    try:
        # Ensure database exists first
        ensure_database()
        
        # Dashboard runs continuously, so we start it in a new console window
        proc = subprocess.Popen(
            [sys.executable, "-m", "tracelite", "dashboard"],
            cwd=r"F:\tracelite",
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
        messagebox.showinfo(
            "Dashboard Starting",
            "TraceLite dashboard is starting!\n\n"
            "1. A new terminal window will open\n"
            "2. Open your browser to: http://localhost:8765\n"
            "3. The page will auto-refresh every 3 seconds\n"
            "4. Close the terminal when you're done\n"
            "5. Then close this launcher window"
        )
    except Exception as e:
        messagebox.showerror("Error", f"Failed to start dashboard:\n{e}")


def run_diff_save():
    """Run tracelite diff --save."""
    try:
        # Ensure database exists first
        ensure_database()
        
        result = subprocess.run(
            [sys.executable, "-m", "tracelite", "diff", "--save"],
            cwd=r"F:\tracelite",
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        output = result.stdout[:400] if result.stdout else ""
        msg = "Baseline Saved Successfully!\n\n"
        if output:
            msg += f"Saved prompts:\n{output}\n"
        else:
            msg += "(No prompts found - run an LLM call first)"
        messagebox.showinfo("Baseline Saved", msg)
    except subprocess.TimeoutExpired:
        messagebox.showerror("Error", "Baseline saving timed out after 60 seconds.\n\nMake sure Ollama is running.")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to save baseline:\n{e}")


def run_diff():
    """Run tracelite diff (compare vs baseline)."""
    try:
        # Ensure database exists first
        ensure_database()
        
        result = subprocess.run(
            [sys.executable, "-m", "tracelite", "diff"],
            cwd=r"F:\tracelite",
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        output = result.stdout[:500] if result.stdout else ""
        has_changes = "CHANGED" in output if output else False
        title = "Regression Comparison" if has_changes else "No Changes Detected"
        msg = f"{title}\n\n"
        if output:
            msg += f"{output}\n"
        else:
            msg += "(No output - baseline may not be set or prompts are empty)"
        messagebox.showinfo(title, msg)
    except Exception as e:
        messagebox.showerror("Error", f"Failed to compare:\n{e}")


def main():
    """Main launcher window."""
    root = tk.Tk()
    root.title("TraceLite - LLM Observability Tool")
    root.geometry("500x520")
    root.resizable(False, False)

    # ===== Header =====
    header_frame = tk.Frame(root, bg="#2c3e50", pady=20)
    header_frame.pack(fill="x")

    title_label = tk.Label(
        header_frame,
        text="TraceLite",
        font=("Helvetica", 26, "bold"),
        bg="#2c3e50",
        fg="white"
    )
    title_label.pack()

    subtitle_label = tk.Label(
        header_frame,
        text="LLM Observability & Regression Testing",
        font=("Helvetica", 9),
        bg="#2c3e50",
        fg="#ecf0f1"
    )
    subtitle_label.pack(pady=3)

    # ===== Main Frame =====
    main_frame = tk.Frame(root, padx=20, pady=20)
    main_frame.pack(expand=True, fill="both")

    # Instructions
    inst_label = tk.Label(
        main_frame,
        text="Click a feature to run:",
        font=("Helvetica", 10),
        bg="#ecf0f1",
        fg="#2c3e50"
    )
    inst_label.pack(pady=(0, 12))

    # Button style
    btn_style = {
        "font": ("Helvetica", 11, "bold"),
        "bg": "#34495e",
        "fg": "white",
        "activebackground": "#2c3e50",
        "activeforeground": "white",
        "cursor": "hand2",
        "bd": 0,
        "padx": 15,
        "pady": 8
    }

    # ===== Button 1: Report =====
    btn_report = tk.Button(
        main_frame,
        text="1. Generate Report\n(cost / latency / error rate)",
        command=run_report,
        **btn_style
    )
    btn_report.pack(pady=6, fill="x")

    # ===== Button 2: Dashboard =====
    btn_dashboard = tk.Button(
        main_frame,
        text="2. Launch Dashboard\n(localhost:8765 auto-refresh)",
        command=run_dashboard,
        **btn_style
    )
    btn_dashboard.pack(pady=6, fill="x")

    # ===== Button 3: Save Baseline =====
    btn_diff_save = tk.Button(
        main_frame,
        text="3. Save Baseline\n(regression testing start)",
        command=run_diff_save,
        **btn_style
    )
    btn_diff_save.pack(pady=6, fill="x")

    # ===== Button 4: Compare =====
    btn_diff_compare = tk.Button(
        main_frame,
        text="4. Compare vs Baseline\n(show changed answers)",
        command=run_diff,
        **btn_style
    )
    btn_diff_compare.pack(pady=6, fill="x")

    # ===== Footer =====
    footer_frame = tk.Frame(root, bg="#ecf0f1", pady=10)
    footer_frame.pack(fill="x")

    footer_info = (
        "TraceLite - Zero-dependency LLM observability\n"
        "Python stdlib only | SQLite + HTTP server | pip installable"
    )
    footer_label = tk.Label(
        footer_frame,
        text=footer_info,
        font=("Helvetica", 8),
        bg="#ecf0f1",
        fg="#7f8c8d"
    )
    footer_label.pack()

    # Keep window on top until user interacts
    root.attributes('-topmost', True)
    root.mainloop()


if __name__ == "__main__":
    main()
