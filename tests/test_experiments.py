import unittest
from dataclasses import replace
from decimal import Decimal

from sms_preflight import check, funnel, risk
from sms_preflight.config import settings
from sms_preflight.funnel import Attempt, Receipt, Request, Tariff, estimate, summarize
from sms_preflight.risk import Mix, Window, assess
from sms_preflight.scenarios import DAY, evaluate, evaluation_cases, synthetic

GOOD = Attempt(1, True, (Receipt(1, "DELIVERED", 0.1),))
BAD = Attempt(1, True, (Receipt(1, "FAILED", 1),))
KEY = ("demo", "CN", "otp", "weekday-10-local")
BASE = Window(KEY, 100, Mix(20, 100), Mix(18, 90), 10, 3)
LARGE = Window(KEY, 400, Mix(200, 400), Mix(72, 360), 165, 14)


class Risk(unittest.TestCase):
    def test_R1_same_share_different_evidence(self):
        tiny, large = risk.example()["small"], risk.example()["large"]
        for batch in (tiny, large):
            self.assertEqual(batch["mix"]["original"]["observed"]["share_known"], 0.5)
        self.assertEqual(tiny["signals"], [])
        self.assertIn("original_share_increase", large["signals"])
        self.assertNotIn("current_share_increase", large["signals"])
        self.assertIn("CHECK_DECLARED_CAMPAIGN", large["notes"])
        self.assertEqual(large["mix"]["current"]["observed"]["unknown"], 40)

    def test_R1_isolation(self):
        raw = synthetic("86131", 13)
        before = check(raw, as_of=DAY)
        signals = assess([BASE] * 4, LARGE)
        self.assertNotIn("decision", signals)
        self.assertTrue(signals["signals"])
        self.assertEqual(check(raw, as_of=DAY), before)

    def test_R1_cold_start_and_scope(self):
        for index in range(4):
            key = list(KEY)
            key[index] = "other"
            report = assess([replace(BASE, key=tuple(key))] * 10, LARGE)
            self.assertIn("COLD_START", report["notes"])
            self.assertEqual(report["signals"], [])
        self.assertEqual(assess([replace(BASE, campaign=True)] * 6, LARGE)["windows"], 0)

    def test_R1_no_real_time_data(self):
        batch = risk.example()["large_without_provider_lookup"]
        self.assertEqual(batch["mix"]["current"]["observed"]["unknown"], 400)
        self.assertIsNone(batch["mix"]["current"]["observed"]["share_known"])
        self.assertNotIn("current_share_increase", batch["signals"])
        self.assertIn("OTP_FEEDBACK_UNKNOWN", batch["notes"])

    def test_R1_missing_carrier(self):
        result = assess([BASE] * 5, replace(LARGE, current=Mix(0, 0)))
        self.assertIsNone(result["mix"]["current"]["observed"]["share_known"])
        self.assertIn("current_low_coverage", result["notes"])
        self.assertNotIn("current_share_increase", result["signals"])

    def test_R1_bad_counts(self):
        with self.assertRaises(ValueError):
            replace(BASE, original=Mix(101, 100))
        with self.assertRaises(ValueError):
            replace(BASE, otp_verified=42)

    def test_R2_optional_conversion(self):
        demo = risk.example()
        self.assertIn("OTP_FEEDBACK_UNKNOWN", demo["large"]["notes"])
        self.assertNotIn("OTP_CONVERSION_DROP", demo["large"]["signals"])
        self.assertIn(
            "OTP_CONVERSION_DROP", demo["large_with_synthetic_customer_feedback"]["signals"]
        )


class Funnel(unittest.TestCase):
    def test_F1_recipients_and_receipts(self):
        report = funnel.example()["receipts_only"]
        self.assertEqual(report["original"], 6)
        self.assertEqual(report["submitted"], 4)
        self.assertEqual(report["attempts"], 5)
        self.assertEqual(report["accepted"], 3)
        self.assertEqual(report["confirmed_delivered"], 1)
        self.assertEqual(report["failed_dlr"], 1)
        self.assertEqual(report["not_accepted"], 1)
        self.assertEqual(report["timeout_or_unknown"], 1)
        self.assertEqual(report["late_events"], 1)
        self.assertEqual(report["conclusive_dlr_per_100_accepted"], 66.6667)

    def test_F1_duplicate_ids(self):
        row = Request("a", "ALLOW", (GOOD,))
        self.assertEqual(summarize([row, row])["original"], 1)
        self.assertEqual(estimate([row, row]), estimate([row]))
        with self.assertRaises(ValueError):
            summarize([row, Request("a", "REVIEW")])

    def test_F1_duplicate_missing_conflict_and_late(self):
        first = Receipt(1, "DELIVERED", 1)
        second = Receipt(2, "DELIVERED", 25)
        a = Attempt(2, True, (second, first, first))
        self.assertEqual(a.outcome(24), "UNKNOWN")
        self.assertEqual(a.outcome(25), "DELIVERED")
        failed = Receipt(2, "FAILED", 2)
        b = Attempt(2, True, (first, second, failed))
        self.assertEqual(b.outcome(24), "FAILED")
        self.assertEqual(b.outcome(25), "UNKNOWN")

    def test_F1_no_splicing_across_retries(self):
        a = Attempt(2, True, (Receipt(1, "DELIVERED", 1),))
        b = Attempt(2, True, (Receipt(2, "DELIVERED", 2),))
        self.assertEqual(Request("x", "ALLOW", (a, b)).outcome(24), "UNKNOWN")
        self.assertEqual(Request("x", "ALLOW", (BAD, GOOD, GOOD)).outcome(24), "DELIVERED")

    def test_F1_empty_and_invalid_states(self):
        self.assertIsNone(summarize([])["delivered_per_100_original"])
        self.assertIsNone(
            summarize([Request("x", "REJECT")])["conclusive_dlr_per_100_accepted"]
        )
        with self.assertRaises(ValueError):
            Request("bad", "REJECT", (GOOD,))
        with self.assertRaises(ValueError):
            Attempt(1, True, (Receipt(2, "DELIVERED", 1),))
        with self.assertRaises(ValueError):
            Attempt(1, False, GOOD.receipts)

    def test_F2_denominator(self):
        result = funnel.example()["denominator_example"]
        before = result["before"]["metrics"]
        after = result["after"]["metrics"]
        self.assertEqual(before["confirmed_delivered"], after["confirmed_delivered"])
        self.assertEqual(
            before["delivered_per_100_original"], after["delivered_per_100_original"]
        )
        self.assertEqual(before["delivered_per_100_submitted"], 80)
        self.assertEqual(after["delivered_per_100_submitted"], 88.8889)

    def test_R2_dlr_does_not_supply_otp(self):
        result = funnel.example()
        for key in (
            "input_rate",
            "entered",
            "verified",
            "entered_per_100_issued",
            "verified_per_100_issued",
        ):
            self.assertEqual(result["receipts_only"]["otp"][key], "UNKNOWN")
        joined = result["with_synthetic_customer_feedback"]["otp"]
        self.assertEqual(joined["entered_per_100_issued"], 66.6667)
        self.assertEqual(joined["verified_per_100_issued"], 33.3333)

    def test_R2_missing_feedback_is_not_zero(self):
        a = Request("a", "ALLOW", (GOOD,), issued=True, entered=False)
        b = Request("b", "ALLOW", (GOOD,), issued=True)
        self.assertEqual(summarize([a])["otp"]["entered_per_100_issued"], 0)
        self.assertEqual(summarize([a, b])["otp"]["entered_per_100_issued"], "UNKNOWN")
        self.assertEqual(summarize([a, b])["otp"]["entered_observed"], 1)

    def test_B1_triggers_segment_refund_retry(self):
        row = Request("a", "ALLOW", (BAD, Attempt(2, True, ()), GOOD))
        price = Tariff("submitted", "segment", "2", "0.5", True, False)
        self.assertEqual(price.charge(row, 24), Decimal("8.5"))
        self.assertEqual(replace(price, refund_failed=True).charge(row, 24), Decimal("6.5"))
        self.assertEqual(replace(price, bill_retries=False).charge(row, 24), Decimal("2.5"))
        self.assertEqual(replace(price, trigger="delivered").charge(row, 24), Decimal("2.5"))
        self.assertEqual(
            replace(price, trigger="original", basis="request").charge(
                Request("x", "REJECT"), 24
            ),
            Decimal(2),
        )
        with self.assertRaises(ValueError):
            replace(price, trigger="original")

    def test_B1_customer_and_cost_separate(self):
        estimate1 = funnel.example()["estimate"]
        self.assertEqual(estimate1["customer_charges"], "0.100")
        self.assertEqual(estimate1["platform_total"], "0.147")
        self.assertEqual(
            estimate([Request("x", "REJECT", false_block=True)])["platform_total"], "1.000"
        )
        cfg = settings("billing")
        cfg["customer"]["unit"] = "100"
        self.assertEqual(
            estimate([Request("x", "ALLOW", (GOOD,))], cfg)["platform_total"], "0.018"
        )


class Evaluation(unittest.TestCase):
    def test_E1_manual_cases(self):
        for case, label in evaluation_cases():
            with self.subTest(rule=case.name):
                self.assertEqual(
                    check(case.raw, as_of=DAY, **case.options).report["decision"], label
                )

    def test_E1_comparison(self):
        results = evaluate(2)["results"]
        self.assertEqual(results["no_preflight"]["missed_blocks"], 9)
        self.assertEqual(results["library_only"]["missed_blocks"], 6)
        self.assertEqual(results["rules"]["correct_blocks"], 9)
        self.assertEqual(results["rules"]["false_blocks"], 0)
        self.assertEqual(results["rules"]["review_share"], 3 / 17)
