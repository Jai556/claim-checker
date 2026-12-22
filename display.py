"""Terminal layout for Claim Checker. No external packages or animations."""

import os
import shutil
import sys
import textwrap


COLORS = {
    "SUPPORTED": "92", "CONTRADICTED": "91", "UNSUPPORTED": "93",
    "MIXED": "96", "Missing required": "93", "NO_CLAIMS": "90",
    "muted": "90", "accent": "96", "bold": "1",
}

# The two halves share a baseline and take up three terminal rows.
TITLE = (
    ("█▀▀▀ █    █▀▀█ ▀█▀ █▄ ▄█", "█▀▀▀ █  █ █▀▀▀ █▀▀▀ █ ▄▀ █▀▀▀ █▀▀█"),
    ("█    █    █▀▀█  █  █ ▀ █", "█    █▀▀█ █▀▀  █    █▀▄  █▀▀  █▀█▀"),
    ("▀▀▀▀ ▀▀▀▀ ▀  ▀ ▀▀▀ ▀   ▀", "▀▀▀▀ ▀  ▀ ▀▀▀▀ ▀▀▀▀ ▀  ▀ ▀▀▀▀ ▀  ▀"),
)


def supports_color() -> bool:
    if not sys.stdout.isatty() or os.getenv("NO_COLOR") or os.getenv("TERM") == "dumb":
        return False
    if os.name != "nt":
        return True
    # Older Windows consoles need virtual terminal processing enabled for ANSI colors.
    import ctypes
    import msvcrt

    handle = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdout.fileno()))
    kernel = ctypes.windll.kernel32
    mode = ctypes.c_ulong()
    if not kernel.GetConsoleMode(handle, ctypes.byref(mode)):
        return False
    return bool(mode.value & 4 or kernel.SetConsoleMode(handle, mode.value | 4))


class Console:
    def __init__(self):
        self.color = supports_color()
        self.blocks = sys.stdout.isatty() and sys.stdout.encoding.lower() == "utf-8"
        self.resize()

    def resize(self):
        columns = shutil.get_terminal_size().columns
        self.width = max(20, min(88, columns - 2))
        self.margin = " " * max(0, (columns - self.width) // 2)

    def style(self, text: str, role: str) -> str:
        return f"\033[{COLORS[role]}m{text}\033[0m" if self.color else text

    def title(self):
        print()
        if self.blocks and self.width >= 63:
            for row, (left, right) in enumerate(TITLE):
                gap = "  ─  " if row == 1 else "     "
                pad = (self.width - len(left + gap + right)) // 2
                print(self.margin + " " * pad + self.style(left, "bold")
                      + self.style(gap + right, "accent"))
        else:
            name = "C L A I M   -   C H E C K E R" if self.width >= 30 else "CLAIM CHECKER"
            print(self.margin + self.style(name.center(self.width), "accent"))
        print()

    def divider(self, label: str):
        line = "─" if self.blocks else "-"
        title = f" {label} " if len(label) + 2 <= self.width else label
        print(self.margin + self.style(title.center(self.width, line), "muted"))

    def note(self, text: str, role=""):
        for line in textwrap.wrap(text, self.width - 2):
            print(self.margin + "  " + (self.style(line, role) if role else line))

    def field(self, label: str, text: str, indent=2, role="muted"):
        """Wrap plain text first so invisible color codes never affect alignment."""
        if self.width < 48:
            indent = 2
        column = 14 if self.width >= 48 else max(len(label) + 1, 10)
        offset = indent + column
        prefix = self.margin + " " * indent + self.style(label, role)
        if self.width - offset < 18:
            print(prefix)
            offset = indent + 2
            prefix = self.margin + " " * offset
        else:
            prefix += " " * (column - len(label))
        lines = textwrap.wrap(text, self.width - offset) or [""]
        print(prefix + lines[0])
        for line in lines[1:]:
            print(self.margin + " " * offset + line)

    def guide(self):
        self.title()
        self.divider("Verdicts")
        self.note('Suppose the policy says "The fee is $5."')
        print()
        for label, meaning in [
            ("SUPPORTED", 'The policy agrees. Example: "The fee is $5."'),
            ("CONTRADICTED", 'The policy disagrees. Example: "The fee is $9."'),
            ("UNSUPPORTED", 'No clear evidence. Example: "Delivery is free."'),
            ("MIXED", "The claims have different verdicts."),
        ]:
            self.field(label, meaning, role=label)

    def report(self, report: dict):
        claims = report["claims"]
        verdict = report["overall_verdict"]
        count = f"{len(claims)} claim" + ("" if len(claims) == 1 else "s")
        self.divider(f"Results  /  {count}")
        if self.width < 24:
            self.note("Overall:", role="muted")
            self.note(verdict, role=verdict)
        else:
            print(self.margin + "  " + self.style("Overall: ", "muted") + self.style(verdict, verdict))
        for number, item in enumerate(claims, 1):
            print()
            label = item["verdict"]
            print(self.margin + self.style(f"  {number:02}  ", "muted") + self.style(label, label))
            self.field("Claim:", item["claim"], indent=6)
            self.field("Reason:", item["reason"], indent=6)
            for fact in item["evidence"]:
                self.field("Evidence:", fact, indent=6)
        if report["missing_required"]:
            print()
            print(self.margin + "  " + self.style("Missing required", "Missing required"))
            for fact in report["missing_required"]:
                self.field("Policy:", fact, indent=6)
        print()
        self.divider("Check complete")
