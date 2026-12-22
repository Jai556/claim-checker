"""Cases where splitting a statement or changing one word can reverse a verdict."""

import unittest

from checker import check_answer


POLICY = (
    "Full refunds are available, but clearance items are excluded. "
    "Gold members only. Express shipping is free. Standard delivery takes approx. 14 days. "
    "Extra cards cost $8. Customers must not share their PIN. Pickup is free. Bring your order number."
)
ANSWER = (
    "Full refunds are available. Express shipping is free. Express delivery takes approx. 14 days. "
    "Extra cards cost $2. Customers must share their PIN. Pickup is free and bring your order number."
)


class AdversarialTests(unittest.TestCase):
    def test_requirement_paraphrases_keep_the_original_evidence(self):
        for passive, active in [
            ("A receipt is required for returns.", "Returns require a receipt."),
            ("A receipt is not required for exchanges.", "Exchanges don't require a receipt."),
        ]:
            for policy, reply in [(passive, active), (active, passive)]:
                with self.subTest(policy=policy):
                    report = check_answer(policy, reply, [policy])
                    self.assertEqual(report["overall_verdict"], "SUPPORTED")
                    self.assertEqual(report["claims"][0]["evidence"], [policy])
                    self.assertEqual(report["missing_required"], [])

    def test_reversing_a_requirement_is_a_conflict(self):
        for policy, reply in [
            ("A receipt is required for returns.", "Returns do not require a receipt."),
            ("Returns require a receipt.", "A receipt is not required for returns."),
        ]:
            with self.subTest(reply=reply):
                report = check_answer(policy, reply, [policy])
                self.assertEqual(report["overall_verdict"], "CONTRADICTED")
                self.assertEqual(report["missing_required"], [policy])

    def test_nearby_requirements_are_not_interchangeable(self):
        for policy, reply in [
            ("A receipt is required for returns.", "Exchanges require a receipt."),
            ("An original receipt is required for returns.", "Returns require a receipt."),
            ("A receipt is required for returns over $50.", "Returns require a receipt."),
            ("A receipt is required for returns.", "Returns may require a receipt."),
        ]:
            with self.subTest(policy=policy, reply=reply):
                self.assertEqual(check_answer(policy, reply)["overall_verdict"], "UNSUPPORTED")

    def test_later_benefits_keep_the_membership_rule(self):
        for separator in [" ", "\n"]:
            with self.subTest(separator=separator):
                policy = separator.join(["Gold members only.", "Pickup is free.",
                                         "Delivery is free.", "Gift wrapping is free."])
                result = check_answer(policy, "Delivery is free. Gift wrapping is free.")
                self.assertEqual([c["verdict"] for c in result["claims"]],
                                 ["UNSUPPORTED", "UNSUPPORTED"])
                scoped = "Gold members only. Delivery is free. Gift wrapping is free."
                result = check_answer(policy, scoped)
                self.assertEqual([c["verdict"] for c in result["claims"]],
                                 ["SUPPORTED", "SUPPORTED"])

    def test_membership_switch_and_reversed_benefit(self):
        policy = ("Gold members only:\nPickup is free. Delivery is free.\n"
                  "Silver members only:\nGift wrapping is free. Delivery is not free.")
        for reply, expected in [
            ("Gold members only. Delivery is free.", "SUPPORTED"),
            ("Silver members only. Delivery is not free.", "SUPPORTED"),
            ("Silver members only. Delivery is free.", "CONTRADICTED"),
            ("Gold members only. Delivery is not free.", "CONTRADICTED"),
            ("Silver members only. Pickup is free.", "UNSUPPORTED"),
        ]:
            with self.subTest(reply=reply):
                self.assertEqual(check_answer(policy, reply)["overall_verdict"], expected)

    def test_blank_line_ends_a_membership_section(self):
        policy = "Gold members only.\nPickup is free. Delivery is free.\n\nReturns require a receipt."
        self.assertEqual(check_answer(policy, "Returns require a receipt.")["overall_verdict"],
                         "SUPPORTED")

    def test_combined_answer(self):
        result = check_answer(POLICY, ANSWER, ["Bring your order number."])
        self.assertEqual([c["verdict"] for c in result["claims"]], [
            "UNSUPPORTED", "UNSUPPORTED", "UNSUPPORTED",
            "CONTRADICTED", "CONTRADICTED", "SUPPORTED", "SUPPORTED",
        ])
        self.assertEqual(result["claims"][2]["claim"], "Express delivery takes approx. 14 days.")
        self.assertEqual(result["missing_required"], [])

    def test_context_cannot_be_dropped(self):
        for policy, answer in [
            ("Full refunds are available, but clearance items are excluded.",
             "Full refunds are available."),
            ("Gold members only.\nExpress shipping is free.", "Express shipping is free."),
            ("Standard delivery takes approx. 14 days.", "Express delivery takes approx. 14 days."),
            ("Standard delivery takes approx. 14 days.", "14 days."),
            ("Customers must not enter and bring a guest.", "Bring a guest."),
            ("Customers mustn't enter and bring a guest.", "Bring a guest."),
            ("Customers cannot enter and bring a guest.", "Bring a guest."),
        ]:
            with self.subTest(policy=policy, answer=answer):
                self.assertEqual(check_answer(policy, answer)["overall_verdict"], "UNSUPPORTED")
                self.assertEqual(check_answer(policy, policy)["overall_verdict"], "SUPPORTED")

    def test_opposites_in_both_directions(self):
        for policy, answer in [
            ("Extra cards cost $8.", "Extra cards cost $2."),
            ("The return window is 1 day.", "The return window is 30 days."),
            ("Customers must not share their PIN.", "Customers must share their PIN."),
            ("Guests may not enter.", "Guests may enter."),
            ("Do not share the code.", "Share the code."),
            ("Do not ever share the code.", "Share the code."),
            ("Customers do not pay a fee.", "Customers pay a fee."),
            ("Never share your PIN.", "Share your PIN."),
            ("Delivery costs $10 if ordered on weekends.", "Delivery costs $2 if ordered on weekends."),
        ]:
            with self.subTest(policy=policy):
                for reference, claim in [(policy, answer), (answer, policy)]:
                    result = check_answer(reference, claim)
                    self.assertEqual(result["overall_verdict"], "CONTRADICTED")
                    self.assertEqual(result["claims"][0]["evidence"], [reference])

    def test_different_conditions_do_not_conflict(self):
        policy = "Delivery costs $10 if ordered on weekends."
        for answer in ["Delivery costs $2 if ordered on weekdays.", "Delivery costs $2.",
                       "Delivery costs $10.", "Delivery costs $10 if ordered on weekdays."]:
            with self.subTest(answer=answer):
                self.assertEqual(check_answer(policy, answer)["overall_verdict"], "UNSUPPORTED")

    def test_only_fixed_values_in_matching_units_conflict(self):
        for policy, answer in [
            ("Extra cards do not cost $8.", "Extra cards do not cost $2."),
            ("Extra cards may cost $8.", "Extra cards may cost $2."),
            ("The return window is 1 day.", "The return window is 30 business days."),
            ("Use form 5.0.", "Use form 5."),
        ]:
            with self.subTest(policy=policy):
                self.assertEqual(check_answer(policy, answer)["overall_verdict"], "UNSUPPORTED")

    def test_imperative_is_a_required_fact(self):
        result = check_answer("Pickup is free. Bring your order number.",
                              "Pickup is free and bring your order number.",
                              ["Bring your order number."])
        self.assertEqual(result["overall_verdict"], "SUPPORTED")
        self.assertEqual(len(result["claims"]), 2)
        self.assertEqual(result["missing_required"], [])

    def test_equivalent_duration(self):
        result = check_answer("The waiting period is 5.0 days.", "The waiting period is 5 days.")
        self.assertEqual(result["overall_verdict"], "SUPPORTED")

    def test_compound_requirement_needs_all_parts(self):
        fact = "Store pickup is free and delivery costs $5."
        for answer in [fact, "Store pickup is free. Delivery costs $5."]:
            self.assertEqual(check_answer(fact, answer, [fact])["missing_required"], [])
        for answer in ["Store pickup is free.", "Store pickup is free and delivery costs $8."]:
            self.assertEqual(check_answer(fact, answer, [fact])["missing_required"], [fact])
