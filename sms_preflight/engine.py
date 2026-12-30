"""Check the original number against the input format, numbering plan and route."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from importlib.resources import files
from typing import Protocol

import phonenumbers as pn
from phonenumbers import carrier

UNKNOWN = "UNKNOWN"
MODES = ("digits", "plus", "idd", "national")


def load_policy() -> dict:
    """Return a fresh policy so a replay can’t change later checks."""
    return json.loads(files(__package__).joinpath("policy.json").read_text(encoding="utf8"))


_DEFAULT = load_policy()


class ProviderLookup(Protocol):
    """Return only the provider label. Keep subscriber identifiers out of the report."""

    def current_provider(self, raw_number: str, mode: str, region: str) -> str: ...


@dataclass(frozen=True, slots=True)
class Decision:
    report: dict
    handoff: str | None = field(default=None, repr=False)


def _layers() -> dict:
    return dict.fromkeys(
        (
            "interface",
            "round_trip",
            "length",
            "plan_match",
            "structure",
            "region",
            "npa_status",
            "allocation",
            "number_type",
            "range_holder",
            "original_carrier",
            "current_provider",
            "current_line_type",
            "physical_location",
            "parent_company",
            "settlement_party",
            "active",
            "sms_capability",
            "route_support",
            "delivery",
            "metadata_state",
        ),
        UNKNOWN,
    )


def _facts(number, layers):
    """Record what the library found before checking the other sources."""
    layers.update(
        length=pn.ValidationResult.to_string(pn.is_possible_number_with_reason(number)),
        plan_match="MATCH" if pn.is_valid_number(number) else "NO_MATCH",
        number_type=pn.PhoneNumberType.to_string(pn.number_type(number)),
        region=pn.region_code_for_number(number) or UNKNOWN,
        original_carrier=carrier.name_for_number(number, "en") or UNKNOWN,
    )


def _lookup(adapter, raw, mode, region):
    # Provider details are optional. An error may expose the number, so keep it private.
    try:
        label = adapter.current_provider(raw, mode, region)
        if isinstance(label, str) and re.fullmatch(r"[A-Za-z][A-Za-z ._-]{0,47}", label):
            return label
    except Exception:  # noqa: BLE001 - optional adapter errors may contain raw data
        return UNKNOWN
    return UNKNOWN


def check(
    raw_number: object,
    *,
    mode: str | None = None,
    origin: str | None = None,
    region: str | None = None,
    route: str | None = None,
    scope: str = "subscriber",
    as_of: date | None = None,
    policy: dict | None = None,
    lookup: ProviderLookup | None = None,
) -> Decision:
    """Check a copy and return the original string only if the request passes.

    Trusted code chooses the policy, date and optional provider lookup.
    Display only the report. The handoff can contain the full number.
    """
    cfg = _DEFAULT if policy is None else policy
    day = as_of or datetime.now(timezone.utc).date()
    mode = cfg["default_mode"] if mode is None else mode
    route = cfg["default_route"] if route is None else route
    profiles = cfg["routes"]
    route_cfg = profiles.get(route) if isinstance(route, str) else None
    layers = _layers()
    evidence = ["D1"]
    report = {
        "rules": cfg["version"],
        "library": pn.__version__,
        "as_of": day.isoformat(),
        "snapshot": cfg["snapshot"],
        "mode": mode if mode in MODES else UNKNOWN,
        "route": route if route_cfg else UNKNOWN,
        "layers": layers,
        "evidence": evidence,
    }

    def finish(action, category, reason, target, advice):
        report.update(
            decision=action, category=category, reason=reason, target=target, next_step=advice
        )
        return Decision(report, raw_number if action == "ALLOW" else None)

    def invalid(reason, advice):
        layers["interface"] = "FAIL"
        return finish("REJECT", "INVALID_INPUT", reason, "INPUT", advice)

    def review(reason, advice):
        return finish("REVIEW", "INSUFFICIENT_EVIDENCE", reason, "REQUEST", advice)

    def conflict(reason, advice):
        layers["structure"] = "CONFLICT"
        return finish("REJECT", "NUMBER_PLAN_CONFLICT", reason, "SUBMITTED_STRUCTURE", advice)

    def unsupported(reason):
        layers["route_support"] = "UNSUPPORTED"
        return finish(
            "REJECT",
            "ROUTE_UNSUPPORTED",
            reason,
            "ROUTE",
            "Choose a route that accepts the number as submitted, or ask the customer to resubmit.",
        )

    if not isinstance(raw_number, str) or not raw_number:
        return invalid(
            "MISSING_OR_NOT_TEXT", "Submit the number as text and keep any leading zeros."
        )
    if mode not in MODES:
        return review("UNKNOWN_MODE", "Check which number format the interface expects.")
    syntax = r"\+[0-9]+" if mode == "plus" else r"[0-9]+"
    if re.fullmatch(syntax, raw_number) is None:
        return invalid(
            "BAD_SYNTAX",
            "Use digits 0–9 without separators. Add one leading + only in plus mode.",
        )
    if scope != "subscriber":
        return review(
            "OUT_OF_SCOPE", "Check the rules for this service or short code separately."
        )

    # Use the declared format to find the digits to check. Keep raw_number for handoff.
    digits = raw_number
    if mode == "idd":
        evidence.append("P2")
        prefix = cfg["idd"].get(origin) if isinstance(origin, str) else None
        if not prefix:
            return review(
                "ORIGIN_REQUIRED",
                "Specify the dialling origin so we can check the international prefix.",
            )
        if not raw_number.startswith(prefix):
            return invalid(
                "IDD_MISMATCH",
                "Check the international dialling prefix for the selected origin.",
            )
        digits = raw_number[len(prefix) :]
    elif mode == "plus":
        digits = raw_number[1:]
    elif mode == "national":
        if region not in cfg["regions"]:
            return review(
                "REGION_REQUIRED", "Select the region whose national format you’re using."
            )
        if raw_number.startswith("00"):
            return invalid(
                "IDD_IN_NATIONAL",
                "Check whether you meant to use the international dialling format.",
            )
    if mode != "national" and (not digits or digits[0] == "0"):
        evidence.append("P1")
        return invalid(
            "BAD_CC_START",
            "Check the calling code after the prefix. Its first digit must be between 1 and 9.",
        )
    layers["interface"] = "PASS"
    evidence.append("P1")
    if mode != "national" and len(digits) > 15:
        layers["length"] = "TOO_LONG"
        return conflict(
            "OVER_15",
            "Count the calling code and national significant number together. The limit is 15 digits.",
        )
    if len(digits) < 5:
        return review(
            "SHORT_OR_SPECIAL", "Check whether this is a short code or part of a longer number."
        )
    if not (date.fromisoformat(cfg["snapshot"]) <= day <= date.fromisoformat(cfg["review_by"])):
        layers["metadata_state"] = "OUTSIDE_WINDOW"
        return review(
            "STALE_SNAPSHOT",
            "Check the sources for this date and rerun with a policy that covers it.",
        )
    if cfg["metadata"] != pn.__version__:
        layers["metadata_state"] = "VERSION_MISMATCH"
        return review(
            "UNPINNED_METADATA",
            "Install the pinned library version or review the new metadata before using it.",
        )
    layers["metadata_state"] = "IN_WINDOW"
    evidence.append("L1")
    try:
        number = (
            pn.parse(digits, region) if mode == "national" else pn.parse("+" + digits, None)
        )
    except pn.NumberParseException:
        return review(
            "PARSE_UNCERTAIN",
            "Check the calling code and the full number. We’ve left the input unchanged.",
        )
    code = str(number.country_code)
    nsn = pn.national_significant_number(number)
    canonical = code + nsn
    if mode == "national":
        # Require the complete domestic presentation for these seven profiles.
        display = pn.format_number(number, pn.PhoneNumberFormat.NATIONAL)
        same = (
            re.sub("[^0-9]", "", display) == digits
            and pn.country_code_for_region(region) == number.country_code
        )
    else:
        same = canonical == digits
    layers["round_trip"] = "EXACT" if same else "CHANGED"
    if not same:
        return review(
            "PARSE_CHANGED_INPUT",
            "The parser changed the digits. Check the original number and the selected format.",
        )
    if len(canonical) > 15:
        return review(
            "NATIONAL_LENGTH_UNCERTAIN",
            "Check the domestic format and the length of the full international number.",
        )
    _facts(number, layers)
    if mode == "national" and layers["region"] not in (region, UNKNOWN):
        return review(
            "REGION_CONFLICT",
            "Check which region within the shared calling plan the number belongs to.",
        )
    if code == "39":
        evidence.append("P3")
    elif code == "60":
        evidence.append("P2")
    elif code == "852":
        evidence.append("H1")
        if mode != "national" and len(nsn) == 9 and nsn.startswith("0"):
            return conflict(
                "HK_EXTRA_ZERO",
                "Check the eight subscriber digits. There’s an extra zero after 852.",
            )
        if len(nsn) != 8 or nsn.startswith(("0", "1")):
            return review(
                "HK_SPECIAL_OR_LENGTH",
                "Check whether this is a Hong Kong service code or an incomplete subscriber number.",
            )
        block = cfg["hk_blocks"].get(nsn[:4])
        if block:
            evidence.append("H2")
            if day < date.fromisoformat(block["from"]):
                layers["allocation"] = "NOT_YET_EFFECTIVE"
                return review("BLOCK_PENDING", "Check when this number block comes into use.")
            layers.update(allocation="BLOCK_LISTED", range_holder=block["holder"])
            if block["kind"] != layers["number_type"] or layers["plan_match"] != "MATCH":
                return review(
                    "SOURCE_CONFLICT",
                    "Compare the dated allocation record with the library’s range and type.",
                )
    elif code == "1":
        evidence.append("N1")
        if len(nsn) != 10:
            return review(
                "NANP_LENGTH", "Check for a missing area code, extra prefix or service code."
            )
        if not re.fullmatch(r"[2-9][0-9]{2}[2-9][0-9]{6}", nsn):
            return conflict(
                "NANP_NXX",
                "Check the area code and exchange code. Each must start with a digit from 2 to 9.",
            )
        layers["structure"] = "MATCH"
        area = nsn[:3]
        evidence.append("N2")
        if area in cfg["nanp_toll_free"] or layers["number_type"] == "TOLL_FREE":
            layers["npa_status"] = "NON_GEOGRAPHIC"
            layers["region"] = UNKNOWN
            return review("NON_GEOGRAPHIC", "Confirm service-number support separately.")
        area_region = cfg["nanp_reviewed"].get(area)
        if area_region is None:
            return review(
                "NPA_UNREVIEWED",
                "Check the latest area code report and the date the code entered service.",
            )
        layers["npa_status"] = "LISTED_GEOGRAPHIC"
        if layers["region"] not in (area_region, UNKNOWN):
            return review(
                "SOURCE_CONFLICT",
                "Check why the area code and the library point to different regions.",
            )
        if nsn[3:8] == "55501":
            evidence.append("N3")
            layers["allocation"] = "RESERVED_FICTION"
            return review("RESERVED_BLOCK", "Keep fictional test numbers out of delivery.")
    if layers["region"] == "001":
        return review(
            "NON_GEOGRAPHIC",
            "Check the rules for this international service number separately.",
        )
    if layers["length"] != "IS_POSSIBLE" or layers["plan_match"] != "MATCH":
        return review(
            "PLAN_UNCONFIRMED",
            "Check the latest numbering plan. The library couldn’t confirm this range.",
        )
    if layers["region"] not in cfg["regions"]:
        return review(
            "REGION_UNREVIEWED",
            "Check the local numbering rules for this destination before proceeding.",
        )
    if layers["number_type"] not in ("MOBILE", "FIXED_LINE", "FIXED_LINE_OR_MOBILE"):
        return review(
            "SERVICE_OR_UNKNOWN_TYPE", "Check the service type and destination policy."
        )
    if lookup is not None:
        evidence.append("C1")
        layers["current_provider"] = _lookup(lookup, raw_number, mode, layers["region"])
    if route_cfg is None:
        return review(
            "ROUTE_UNKNOWN", "Check whether this route accepts the number exactly as submitted."
        )
    if route_cfg["evidence"] not in evidence:
        evidence.append(route_cfg["evidence"])
    if mode not in route_cfg["modes"]:
        return unsupported("ROUTE_FORMAT")
    if (
        route_cfg.get("block_hk_fixed")
        and code == "852"
        and layers["number_type"] == "FIXED_LINE"
    ):
        if layers["allocation"] != "BLOCK_LISTED":
            return review(
                "FIXED_UNCORROBORATED",
                "Check the allocation record before applying this route’s fixed-line restriction.",
            )
        return unsupported("HK_FIXED_ROUTE")
    layers["route_support"] = "PROFILE_MATCH"
    return finish(
        "ALLOW",
        "PREFLIGHT_PASSED",
        "UNCHANGED",
        "REQUEST",
        "Keep the number as submitted. Check the sender, consent and message content separately.",
    )
