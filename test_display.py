"""Check terminal output without needing a particular console or color scheme."""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
import unittest
from unittest.mock import patch

from checker import check_answer
from display import Console, supports_color
from main import run_check


class DisplayTests(unittest.TestCase):
    def setUp(self):
        self.ui = Console()
        self.ui.margin = ""
        self.ui.width = 78
        self.report = check_answer(
            "Pickup is free. The fee is $5. Bring ID.",
            "Pickup is free. The fee is $8. Delivery is free.",
            ["Bring ID."],
        )

    def render(self):
        with redirect_stdout(StringIO()) as out:
            self.ui.report(self.report)
        return out.getvalue()

    def test_verdict_and_label_colors(self):
        self.ui.color = True
        output = self.render()
        for label, code in [
            ("SUPPORTED", 92), ("CONTRADICTED", 91), ("UNSUPPORTED", 93),
            ("Missing required", 93), ("MIXED", 96), ("Reason:", 90),
            ("Policy:", 90), ("Evidence:", 90),
        ]:
            self.assertIn(f"\033[{code}m{label}\033[0m", output)

    def test_spacing_and_wrapping(self):
        self.ui.color = False
        for width in (24, 32, 44, 60, 88):
            with self.subTest(width=width):
                self.ui.width = width
                output = self.render()
                self.assertNotIn("\033", output)
                self.assertLessEqual(max(map(len, output.splitlines())), width)
                self.assertIn("\n\n  02  CONTRADICTED", output)
                self.assertIn("\n\n  03  UNSUPPORTED", output)
                self.assertIn("Check complete", output)

    def test_title_is_centered_and_fits(self):
        self.ui.color = False
        self.ui.blocks = True
        for width, rows in [(40, 1), (78, 3)]:
            self.ui.width = width
            with redirect_stdout(StringIO()) as out:
                self.ui.title()
            lines = [line for line in out.getvalue().splitlines() if line.strip()]
            self.assertEqual(len(lines), rows)
            for line in lines:
                left = len(line) - len(line.lstrip())
                right = width - len(line.rstrip())
                self.assertLessEqual(abs(left - right), 1)

    def test_no_color_and_redirected_output(self):
        with redirect_stdout(StringIO()):
            self.assertFalse(supports_color())
        with patch.dict(os.environ, NO_COLOR="1"), patch("sys.stdout.isatty", return_value=True):
            self.assertFalse(supports_color())

    def test_json_has_no_decoration(self):
        with patch("main.ui.color", True), redirect_stdout(StringIO()) as out:
            run_check(["--reference", "A.", "--answer", "A.", "--json"], show_title=True)
        self.assertEqual(json.loads(out.getvalue())["overall_verdict"], "SUPPORTED")
