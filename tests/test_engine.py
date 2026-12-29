import json
import unittest
from datetime import date, timedelta
from unittest.mock import Mock, patch

import phonenumbers as pn

from sms_preflight import check, load_policy
from sms_preflight.scenarios import DAY, PortedDemo, synthetic

HK = synthetic("8525470", 11)
MY = synthetic("123", 9)
CN = synthetic("86131", 13)


def run(raw, **kwargs):
    return check(raw, as_of=DAY, **kwargs)


def reason(raw, **kwargs):
    return run(raw, **kwargs).report["reason"]


class Interface(unittest.TestCase):
    def test_D1_text_only(self):
        for raw in (None, 123, True, "", 1.2, [], {}):
            self.assertEqual(reason(raw), "MISSING_OR_NOT_TEXT")

    def test_D1_lexical_before_parse(self):
        with patch("sms_preflight.engine.pn.parse", side_effect=AssertionError):
            for raw in (
                " " + HK,
                HK + " ",
                HK + "\n",
                HK + "\t",
                "８" + HK[1:],
                HK + "\u200b",
                HK + "\x00",
                "tel:" + HK,
                HK + "x1",
                HK + "#",
                HK + ";ext=2",
                "٠",
                HK + "A",
                HK + "-",
            ):
                self.assertEqual(reason(raw), "BAD_SYNTAX")
            self.assertEqual(reason("++" + HK, mode="plus"), "BAD_SYNTAX")

    def test_D1_context(self):
        self.assertEqual(reason("00" + HK, mode="idd"), "ORIGIN_REQUIRED")
        self.assertEqual(reason("0" + MY, mode="national"), "REGION_REQUIRED")
        self.assertEqual(reason(HK, mode="something"), "UNKNOWN_MODE")
        self.assertEqual(reason(HK, route="absent"), "ROUTE_UNKNOWN")
        self.assertEqual(reason("00" + HK, mode="national", region="MY"), "IDD_IN_NATIONAL")
        self.assertEqual(reason(HK, mode="national", region="HK"), "PARSE_CHANGED_INPUT")

    def test_D1_default_and_configuration(self):
        value = "+" + HK
        self.assertEqual(reason(value), "BAD_SYNTAX")
        cfg = load_policy()
        cfg["default_mode"] = "plus"
        self.assertIs(run(value, policy=cfg).handoff, value)
        self.assertEqual(reason(value), "BAD_SYNTAX")

    def test_D2_wire(self):
        value = "+" + HK
        result = run(value, mode="plus", route="digits-only")
        self.assertEqual(result.report["category"], "ROUTE_UNSUPPORTED")
        self.assertEqual(result.report["target"], "ROUTE")
        self.assertIsNone(result.handoff)
        self.assertIs(run(HK, route="digits-only").handoff, HK)

    def test_P1_count_after_idd_and_plus(self):
        for mode, prefix, origin in [
            ("digits", "", None),
            ("plus", "+", None),
            ("idd", "00", "CN"),
            ("idd", "011", "US"),
        ]:
            opts = {"mode": mode, "origin": origin}
            self.assertNotEqual(reason(prefix + synthetic("86", 15), **opts), "OVER_15")
            self.assertEqual(reason(prefix + synthetic("86", 16), **opts), "OVER_15")

    def test_P1_zero_and_repeat(self):
        self.assertEqual(reason("00" + HK), "BAD_CC_START")
        self.assertEqual(reason("+0" + HK, mode="plus"), "BAD_CC_START")
        self.assertEqual(reason("0000" + HK, mode="idd", origin="CN"), "BAD_CC_START")
        self.assertEqual(reason("00" + HK, mode="idd", origin="US"), "IDD_MISMATCH")
        self.assertIsNone(run("852" + HK).handoff)

    def test_P2_four_forms_two_lengths(self):
        for local in (MY, synthetic("1123", 10)):
            options = [
                ("0" + local, {"mode": "national", "region": "MY"}),
                ("60" + local, {}),
                ("+60" + local, {"mode": "plus"}),
                ("0060" + local, {"mode": "idd", "origin": "CN"}),
            ]
            for raw, context in options:
                result = run(raw, **context)
                self.assertIs(result.handoff, raw)
                self.assertEqual(result.report["layers"]["number_type"], "MOBILE")
            self.assertEqual(reason("0" + local), "BAD_CC_START")
            self.assertEqual(reason("0060" + local), "BAD_CC_START")

    def test_P3_italy(self):
        raw = synthetic("3902", 12)
        self.assertIs(run(raw).handoff, raw)
        self.assertEqual(run(raw).report["layers"]["number_type"], "FIXED_LINE")
        self.assertEqual(run(raw[2:], mode="national", region="IT").handoff, raw[2:])

    def test_L1_no_silent_repair(self):
        raw = "600" + MY
        self.assertTrue(pn.is_valid_number(pn.parse("+" + raw, None)))
        self.assertEqual(reason(raw), "PARSE_CHANGED_INPUT")
        self.assertIsNone(run(raw).handoff)
        self.assertEqual(reason("+" + HK + " ", mode="plus"), "BAD_SYNTAX")

    def test_L1_unknown_and_short(self):
        self.assertEqual(reason("9"), "SHORT_OR_SPECIAL")
        self.assertEqual(reason("999", mode="national", region="HK"), "SHORT_OR_SPECIAL")
        self.assertEqual(reason(synthetic("999", 10)), "PARSE_UNCERTAIN")
        self.assertEqual(reason(synthetic("861", 9)), "PLAN_UNCONFIRMED")
        self.assertEqual(reason(HK, scope="access"), "OUT_OF_SCOPE")

    def test_L1_dates_and_version(self):
        cfg = load_policy()
        end = date.fromisoformat(cfg["review_by"])
        self.assertIs(check(HK, as_of=end).handoff, HK)
        for day in (end + timedelta(days=1), DAY - timedelta(days=1)):
            self.assertEqual(check(HK, as_of=day).report["reason"], "STALE_SNAPSHOT")
        cfg["metadata"] = "future"
        self.assertEqual(reason(HK, policy=cfg), "UNPINNED_METADATA")

    def test_L1_library_miss_requires_review(self):
        with patch("sms_preflight.engine.pn.is_valid_number", return_value=False):
            self.assertEqual(reason(CN), "PLAN_UNCONFIRMED")
            self.assertEqual(reason(HK), "SOURCE_CONFLICT")
        with patch(
            "sms_preflight.engine.pn.number_type", return_value=pn.PhoneNumberType.UNKNOWN
        ):
            self.assertEqual(reason(CN), "SERVICE_OR_UNKNOWN_TYPE")

    def test_L1_dont_echo(self):
        for raw in (HK, CN, HK + " ", "00" + HK):
            result = run(raw)
            self.assertNotIn(raw, repr(result))
            self.assertNotIn(raw, json.dumps(result.report))
        result = run(CN, route=HK)
        self.assertNotIn(HK, repr(result))


class Numbering(unittest.TestCase):
    def test_H1_zero_positions(self):
        raw = "00" + HK
        opts = {"mode": "idd", "origin": "CN"}
        self.assertIs(run(raw, **opts).handoff, raw)
        local = HK[3:]
        self.assertIs(run(local, mode="national", region="HK").handoff, local)
        self.assertEqual(reason("008520" + local, **opts), "HK_EXTRA_ZERO")
        self.assertEqual(reason("008520" + local), "BAD_CC_START")
        self.assertEqual(reason("008520" + local, scope="special", **opts), "OUT_OF_SCOPE")

    def test_H1_other_services(self):
        for prefix, width in [("852800", 12), ("852900", 14), ("8521", 8)]:
            self.assertEqual(reason(synthetic(prefix, width)), "HK_SPECIAL_OR_LENGTH")

    def test_H2_block_vs_line(self):
        layers = run(HK).report["layers"]
        self.assertEqual(layers["allocation"], "BLOCK_LISTED")
        self.assertEqual(layers["range_holder"], "HKT")
        for key in (
            "current_provider",
            "settlement_party",
            "parent_company",
            "active",
            "sms_capability",
            "delivery",
        ):
            self.assertEqual(layers[key], "UNKNOWN")

    def test_H2_effective_and_conflict(self):
        cfg = load_policy()
        block = cfg["hk_blocks"]["5470"]
        block["from"] = (DAY + timedelta(days=1)).isoformat()
        self.assertEqual(reason(HK, policy=cfg), "BLOCK_PENDING")
        self.assertIs(check(HK, as_of=DAY + timedelta(days=1), policy=cfg).handoff, HK)
        block["from"] = DAY.isoformat()
        block["kind"] = "FIXED_LINE"
        self.assertEqual(reason(HK, policy=cfg), "SOURCE_CONFLICT")

    def test_D3_hk_fixed_route(self):
        for prefix in ("8522120", "8523120"):
            raw = "+" + synthetic(prefix, 11)
            self.assertIs(run(raw, mode="plus").handoff, raw)
            report = run(raw, mode="plus", route="plus-hk").report
            self.assertEqual(report["reason"], "HK_FIXED_ROUTE")
            self.assertEqual(report["layers"]["plan_match"], "MATCH")
            self.assertEqual(report["layers"]["sms_capability"], "UNKNOWN")
        self.assertEqual(reason("+" + HK, mode="plus", route="plus-hk"), "UNCHANGED")
        self.assertEqual(
            reason("+" + synthetic("8522123", 11), mode="plus", route="plus-hk"),
            "FIXED_UNCORROBORATED",
        )

    def test_N1_shape(self):
        for prefix in ("1102234", "1002234", "1202123", "1202023"):
            result = run(synthetic(prefix, 11))
            self.assertEqual(result.report["reason"], "NANP_NXX")
            self.assertEqual(result.report["category"], "NUMBER_PLAN_CONFLICT")
        self.assertEqual(reason(synthetic("1202", 9)), "NANP_LENGTH")

    def test_N2_shared(self):
        for area, region in {"202": "US", "416": "CA", "787": "PR", "939": "PR"}.items():
            raw = synthetic("1" + area + "234", 11)
            result = run(raw)
            self.assertIs(result.handoff, raw)
            facts = result.report["layers"]
            self.assertEqual(facts["region"], region)
            self.assertEqual(facts["npa_status"], "LISTED_GEOGRAPHIC")
            self.assertEqual(facts["allocation"], "UNKNOWN")
            self.assertEqual(facts["number_type"], "FIXED_LINE_OR_MOBILE")
            self.assertEqual(facts["current_provider"], "UNKNOWN")
            self.assertEqual(run(raw[1:], mode="national", region=region).handoff, raw[1:])
        self.assertEqual(
            reason(synthetic("416234", 10), mode="national", region="US"), "REGION_CONFLICT"
        )

    def test_N2_non_geo_and_unreviewed(self):
        self.assertEqual(reason(synthetic("1800234", 11)), "NON_GEOGRAPHIC")
        self.assertEqual(reason(synthetic("8001234", 11)), "NON_GEOGRAPHIC")
        self.assertEqual(reason(synthetic("1212234", 11)), "NPA_UNREVIEWED")

    def test_N3_fiction_despite_pattern(self):
        raw = synthetic("120255501", 11)
        self.assertTrue(pn.is_valid_number(pn.parse("+" + raw)))
        self.assertEqual(reason(raw), "RESERVED_BLOCK")
        self.assertNotEqual(reason(synthetic("120255502", 11)), "RESERVED_BLOCK")

    def test_C1_mnp(self):
        result = run(CN, lookup=PortedDemo())
        self.assertIs(result.handoff, CN)
        layers = result.report["layers"]
        self.assertEqual(layers["current_provider"], "Demo Network")
        self.assertNotEqual(layers["original_carrier"], layers["current_provider"])
        self.assertEqual(layers["settlement_party"], "UNKNOWN")
        self.assertEqual(layers["active"], "UNKNOWN")

    def test_C1_no_lookup_on_bad_input_and_failure_safe(self):
        adapter = Mock()
        adapter.current_provider.side_effect = RuntimeError(CN)
        run(CN + " ", lookup=adapter)
        adapter.current_provider.assert_not_called()
        result = run(CN, lookup=adapter)
        self.assertIs(result.handoff, CN)
        self.assertNotIn(CN, repr(result))
        self.assertEqual(result.report["layers"]["current_provider"], "UNKNOWN")
        with patch("sms_preflight.engine.carrier.name_for_number", return_value=""):
            self.assertIs(run(CN).handoff, CN)
