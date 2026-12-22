"""Run without arguments for a menu, or pass a policy and answer directly."""

import argparse
import json
from pathlib import Path
import shlex
import sys

from checker import check_answer
from display import Console


ui = Console()


class BackToMenu(Exception):
    """Discard a partial check and let the user choose a mode again."""


def ask(label: str) -> str:
    print()
    ui.note(label, role="muted")
    text = input(ui.margin + ui.style("  > ", "accent")).strip()
    if text.casefold() == "exit":
        print("Goodbye!")
        raise SystemExit(0)
    if text == "4":
        raise BackToMenu
    return text


def unquote(text: str) -> str:
    """Remove one matching pair of outer quotes, keeping punctuation inside."""
    text = text.strip()
    pairs = {'"': '"', "'": "'", "“": "”", "‘": "’"}
    if len(text) >= 2 and pairs.get(text[0]) == text[-1]:
        return text[1:-1].strip()
    return text


def prompt_text(label: str) -> str:
    while True:
        value = unquote(ask(label))
        if value:
            return value
        print("Please enter some text.")


def choose_mode(previous: str | None) -> str:
    ui.resize()
    if previous is None:
        print()
        ui.divider("Main menu")
        for key, name in [("1", "Enter a policy and an AI answer (default)"),
                          ("2", "Paste a full command"), ("3", "Run the seven examples")]:
            ui.note(f"{key}.  {name}")
        prompt = "Choose 1, 2 or 3 [1], or type exit:"
    else:
        again = {"1": "check another answer", "2": "paste another command", "3": "rerun examples"}
        prompt = f"Press Enter to {again[previous]} | 4 for menu | exit to quit:"
    while True:
        choice = ask(prompt) or previous or "1"
        if choice in ("1", "2", "3"):
            return choice
        print("Please choose 1, 2 or 3, press 4 for the menu, or type exit.")


def read_inputs(mode: str) -> list[str]:
    ui.resize()
    print()
    if mode == "1":
        ui.divider("New check")
        ui.note("One line each, with or without quotes.  4 for menu | exit to quit", role="muted")
        reference = prompt_text("1/2  Reference policy:")
        answer = prompt_text("2/2  AI answer:")
        return [f"--reference={reference}", f"--answer={answer}"]
    if mode == "3":
        return ["--examples"]

    ui.divider("New command")
    ui.note('Example: python main.py --reference "Pickup is free." --answer "Pickup is free."')
    while True:
        try:
            # Parse text as arguments only. Never run a shell command.
            args = shlex.split(ask("Command:  4 for menu | exit to quit"))
        except ValueError as error:
            print(f"Invalid command ({error}). Try again.")
            continue
        if args[:2] == ["python", "main.py"]:
            args = args[2:]
        if args and args[0].startswith("--"):
            return args
        print("Enter a claim checker command using --reference and --answer.")


def run_check(argv: list[str], *, show_title=False) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--examples", action="store_true", help="Run all examples without the menu")
    parser.add_argument("--reference", nargs="+", metavar="TEXT", help="Policy text")
    parser.add_argument("--answer", nargs="+", metavar="TEXT", help="Answer to check")
    parser.add_argument(
        "--required", action="append", default=[], help="Required policy statement (repeatable)"
    )
    parser.add_argument("--json", action="store_true", help="Print structured results")
    args = parser.parse_args(argv)
    ui.resize()
    if show_title and not args.json:
        ui.title()

    custom = args.reference is not None or args.answer is not None or bool(args.required)
    if args.examples and custom:
        parser.error("Use --examples by itself or with --json.")
    if not custom:
        cases = json.loads(Path(__file__).with_name("examples.json").read_text(encoding="utf-8"))
        reports = [
            check_answer(c["reference"], c["answer"], c.get("required", ())) for c in cases
        ]
        if args.json:
            print(json.dumps(reports, indent=2))
        else:
            for i, (case, report) in enumerate(zip(cases, reports), 1):
                print()
                ui.note(f"Example {i}/{len(cases)}   {case['name']}", role="bold")
                ui.field("Policy:", case["reference"])
                ui.field("AI answer:", case["answer"])
                print()
                ui.report(report)
        return

    if args.reference is None or args.answer is None:
        parser.error("Supply both --reference and --answer, or use --examples.")
    try:
        report = check_answer(" ".join(args.reference), " ".join(args.answer), args.required)
    except ValueError as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        ui.report(report)


def main() -> None:
    if sys.argv[1:]:
        run_check(sys.argv[1:], show_title=sys.stdout.isatty())
        return

    ui.guide()
    mode = None
    while True:
        try:
            mode = choose_mode(mode)
            argv = read_inputs(mode)
        except BackToMenu:
            mode = None
            continue
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")
            return

        print()
        try:
            run_check(argv)
        except SystemExit:
            # argparse exits after help or a bad command. Keep the session open.
            continue


if __name__ == "__main__":
    main()
