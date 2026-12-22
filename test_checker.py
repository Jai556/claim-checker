"""Regression cases for the demo, comparison rules, and command-line entry point."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

from checker import check_answer


ROOT = Path(__file__).resolve().parent


def run_cli(*args, lines=""):
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), *args],
        input=lines, capture_output=True, encoding="utf-8", check=True, timeout=10,
    )
    return result.stdout


class CheckerTests(unittest.TestCase):
    def test_all_examples(self):
        cases = json.loads((ROOT / "examples.json").read_text(encoding="utf-8"))
        for case in cases:
            with self.subTest(case=case["name"]):
                result = check_answer(case["reference"], case["answer"], case.get("required", []))
                self.assertEqual([c["verdict"] for c in result["claims"]], case["expected"])
                self.assertEqual(result["missing_required"], case.get("expected_missing", []))

    def test_two_sentences_preserve_order_and_evidence(self):
        policy = "Every box has a label. Delivery is free."
        result = check_answer(policy, "DELIVERY is  free! Returns are free.")
        first, second = result["claims"]
        self.assertEqual(result["overall_verdict"], "MIXED")
        self.assertEqual(first["evidence"], ["Delivery is free."])
        self.assertEqual(second["evidence"], [])
        self.assertEqual(second["verdict"], "UNSUPPORTED")

    def test_amounts_use_the_correct_fee(self):
        result = check_answer("The fee is $5.25. Postage costs $5.", "The fee is $5.")
        self.assertEqual(result["overall_verdict"], "CONTRADICTED")
        self.assertEqual(result["claims"][0]["evidence"], ["The fee is $5.25."])

    def test_equivalent_money(self):
        self.assertEqual(check_answer("The fee is $5.00.", "The fee is $5.")["overall_verdict"],
                         "SUPPORTED")

    def test_cannot_is_not_can(self):
        result = check_answer("You can't cancel.", "You can cancel.")
        self.assertEqual(result["overall_verdict"], "CONTRADICTED")

    def test_unsafe_near_matches_are_not_supported(self):
        for reference, answer in [
            ("Delivery takes 5 days.", "Delivery takes 5 months."),
            ("Returns are allowed within 30 days.", "Returns are allowed within 60 days."),
            ("The fee is $10.", "The fee is €10."),
            ("Only members can cancel.", "Members can cancel."),
            ("We accept unopened items.", "We accept opened items."),
            ("If you subscribe, pickup is free and shipping is free.", "Shipping is free."),
            ("Pickup is free and shipping is free for members.", "Pickup is free."),
            ("Pickup is free.", "Pickup is free on Sundays."),
            ("The buyer pays the seller.", "The seller pays the buyer."),
        ]:
            with self.subTest(answer=answer):
                self.assertEqual(check_answer(reference, answer)["overall_verdict"], "UNSUPPORTED")

    def test_conflicting_reference_needs_review(self):
        result = check_answer("Pickup is free. Pickup is not free.", "Pickup is free.")
        self.assertEqual(result["overall_verdict"], "UNSUPPORTED")
        self.assertEqual(len(result["claims"][0]["evidence"]), 2)

    def test_only_configured_facts_are_required(self):
        fact = "Bring your receipt."
        reference = f"{fact} The store closes at noon."
        self.assertEqual(check_answer(reference, fact, [fact])["missing_required"], [])
        self.assertEqual(check_answer(reference, "", [fact])["missing_required"], [fact])
        with self.assertRaises(ValueError):
            check_answer(reference, "", ["Bring your passport."])

    def test_empty_inputs(self):
        self.assertEqual(check_answer("A fact.", "  ")["overall_verdict"], "NO_CLAIMS")
        self.assertEqual(check_answer("", "A fact.")["overall_verdict"], "UNSUPPORTED")

    def test_cli_json(self):
        output = run_cli(
            "--reference", "Pickup is free.", "--answer", "Pickup is free and delivery is free.",
            "--json",
        )
        self.assertEqual(json.loads(output)["overall_verdict"], "MIXED")

    def test_required_sentence_from_cli(self):
        fact = "Store pickup is free and delivery costs $5."
        output = run_cli("--reference", fact, "--answer", fact, "--required", fact, "--json")
        report = json.loads(output)
        self.assertEqual(report["overall_verdict"], "SUPPORTED")
        self.assertEqual(report["missing_required"], [])

    def test_quick_entry_with_optional_quotes(self):
        for reference, answer in [
            ('"Pickup is free."', "Pickup is free."),
            ("Pickup is free.", "'Pickup is free.'"),
            ("Pickup is free.", "Pickup is free."),
            ('"You can\'t cancel."', "You can't cancel."),
        ]:
            with self.subTest(answer=answer):
                output = run_cli(lines=f"1\n{reference}\n{answer}\n")
                self.assertLess(output.index("Reference policy:"), output.index("AI answer:"))
                self.assertIn("Overall: SUPPORTED", output)

    def test_menu_default_and_blank_input_retry(self):
        output = run_cli(lines='9\n\n""\nThe fee is $5.\n\nThe fee is $7.\n')
        self.assertIn("Please choose", output)
        self.assertEqual(output.count("Please enter some text."), 2)
        self.assertIn("Overall: CONTRADICTED", output)

    def test_pasted_command(self):
        output = run_cli(lines='2\npython main.py --reference "Pickup is free." '
                               '--answer "Pickup is free. Shipping is free."\n')
        self.assertIn("Overall: MIXED", output)

    def test_command_without_quotes(self):
        args = "--reference Pickup is free. --answer Pickup is free."
        self.assertIn("Overall: SUPPORTED", run_cli(*args.split()))
        self.assertIn("Overall: SUPPORTED", run_cli(lines=f"2\n{args}\n"))

    def test_menu_examples_and_direct_examples(self):
        direct = run_cli("--examples")
        self.assertEqual(direct.count("Overall:"), 7)
        self.assertIn(direct, run_cli(lines="3\nexit\n"))
        self.assertEqual(len(json.loads(run_cli("--json"))), 7)

    def test_guided_repeat_and_verdict_guide(self):
        output = run_cli(lines="\nThe fee is $5.\nThe fee is $5.\n"
                               "\nThe fee is $7.\nThe fee is $9.\nexit\n")
        guide = output.split("Choose 1, 2 or 3")[0]
        for label in ("SUPPORTED", "CONTRADICTED", "UNSUPPORTED", "MIXED"):
            self.assertIn(label, guide)
        self.assertEqual(output.count("Suppose the policy"), 1)
        self.assertEqual(output.count("Overall:"), 2)
        self.assertEqual(output.count("New check"), 2)
        self.assertEqual(output.count("Check complete"), 2)
        self.assertLess(output.index("Check complete"), output.rindex("New check"))
        self.assertIn("Overall: SUPPORTED", output)
        self.assertIn("Overall: CONTRADICTED", output)
        self.assertIn("Press Enter to check another answer", output)
        self.assertTrue(output.strip().endswith("Goodbye!"))

    def test_back_from_result_and_command_repeat(self):
        output = run_cli(lines="1\nPickup is free.\nPickup is free.\n4\n2\n"
                               "--reference A. --answer B.\n\n"
                               "--reference C. --answer C.\nexit\n")
        self.assertEqual(output.count("Choose 1, 2 or 3"), 2)
        self.assertEqual(output.count("Overall:"), 3)
        self.assertIn("Overall: UNSUPPORTED", output)
        self.assertEqual(output.count("Overall: SUPPORTED"), 2)

    def test_back_and_exit_during_entry(self):
        output = run_cli(lines="1\n4\n1\nPartial policy.\n4\n2\n4\n1\nEXIT\n")
        self.assertEqual(output.count("Choose 1, 2 or 3"), 4)
        self.assertNotIn("Overall:", output)
        self.assertIn("Goodbye!", output)

    def test_quoted_navigation_words_are_data(self):
        output = run_cli(lines='1\n"exit"\n"exit"\n\n"4"\n"4"\nexit\n')
        self.assertEqual(output.count("Overall: SUPPORTED"), 2)

    def test_invalid_command_does_not_close_session(self):
        output = run_cli(lines="2\n--reference Incomplete.\n\n"
                               "--reference A. --answer A.\nexit\n")
        self.assertIn("Overall: SUPPORTED", output)

    def test_interrupted_entry(self):
        self.assertIn("Cancelled.", run_cli(lines="1\nPickup is free.\n"))


if __name__ == "__main__":
    unittest.main()
