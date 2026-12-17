"""Command-line entry point for TraceLite:  `tracelite <command>`."""

import argparse

from . import __version__


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="tracelite",
        description="A tiny, local, zero-dependency LLM observability tracker.",
    )
    parser.add_argument(
        "--version", action="version", version=f"tracelite {__version__}"
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("report", help="print the cost / latency / error report")
    sub.add_parser("dashboard", help="serve the local web dashboard")
    diff_parser = sub.add_parser("diff", help="LLM regression check vs the saved baseline")
    diff_parser.add_argument(
        "--save", action="store_true", help="save current answers as the baseline"
    )
    diff_parser.add_argument(
        "--model", default=None, help="Ollama model to test (default: llama3.2)"
    )

    args = parser.parse_args(argv)

    if args.command == "report":
        from .tracker import report

        report()
    elif args.command == "dashboard":
        from .dashboard import main as run_dashboard

        run_dashboard()
    elif args.command == "diff":
        from . import diff

        diff.run(save=args.save, model=args.model or diff.MODEL)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
