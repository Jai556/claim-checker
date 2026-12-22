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
