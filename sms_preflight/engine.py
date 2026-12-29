"""Strict, scoped recipient checks. No network, storage or sending code."""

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
    """Return a separate copy so a replay cannot change later live checks."""
    return json.loads(files(__package__).joinpath("policy.json").read_text(encoding="utf8"))


_DEFAULT = load_policy()


class ProviderLookup(Protocol):
    """Optional trusted adapter. Return a provider label only, never an identifier."""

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
    """Keep the library's answers separate from independent policy evidence."""
    layers.update(
        length=pn.ValidationResult.to_string(pn.is_possible_number_with_reason(number)),
        plan_match="MATCH" if pn.is_valid_number(number) else "NO_MATCH",
        number_type=pn.PhoneNumberType.to_string(pn.number_type(number)),
        region=pn.region_code_for_number(number) or UNKNOWN,
        original_carrier=carrier.name_for_number(number, "en") or UNKNOWN,
    )


def _lookup(adapter, raw, mode, region):
    # This optional evidence is never a prerequisite. Do not propagate provider errors.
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
    """Analyze a copy. Trusted code chooses policy, clock and optional adapter.

    Only report is for display. Never serialize the whole Decision.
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
            "Choose a route accepting the original request or ask for a new submission.",
        )

    if not isinstance(raw_number, str) or not raw_number:
        return invalid(
            "MISSING_OR_NOT_TEXT", "Supply a nonempty string. Preserve leading zeros."
        )
    if mode not in MODES:
        return review("UNKNOWN_MODE", "Confirm the input contract.")
    syntax = r"\+[0-9]+" if mode == "plus" else r"[0-9]+"
    if re.fullmatch(syntax, raw_number) is None:
        return invalid(
            "BAD_SYNTAX", "Resubmit in the declared mode using ASCII digits and no separators."
        )
    if scope != "subscriber":
        return review("OUT_OF_SCOPE", "Use a dedicated service or short-code workflow.")

    # Derive a view of the *declared* international payload, never a repaired destination.
    digits = raw_number
    if mode == "idd":
        evidence.append("P2")
        prefix = cfg["idd"].get(origin) if isinstance(origin, str) else None
        if not prefix:
            return review(
                "ORIGIN_REQUIRED", "Confirm the supported dialing origin and access code."
            )
        if not raw_number.startswith(prefix):
            return invalid(
                "IDD_MISMATCH", "Check the international access code for this origin."
            )
        digits = raw_number[len(prefix) :]
    elif mode == "plus":
        digits = raw_number[1:]
    elif mode == "national":
        if region not in cfg["regions"]:
            return review("REGION_REQUIRED", "Supply the supported national numbering region.")
        if raw_number.startswith("00"):
            return invalid(
                "IDD_IN_NATIONAL", "Check whether this is an international submission."
            )
    if mode != "national" and (not digits or digits[0] == "0"):
        evidence.append("P1")
        return invalid(
            "BAD_CC_START",
            "Start the international payload with a calling code, without another access prefix.",
        )
    layers["interface"] = "PASS"
    evidence.append("P1")
    if mode != "national" and len(digits) > 15:
        layers["length"] = "TOO_LONG"
        return conflict(
            "OVER_15", "Check the calling code and significant digits. The limit is 15."
        )
    if len(digits) < 5:
        return review("SHORT_OR_SPECIAL", "Check for a short code or incomplete destination.")
    if not (date.fromisoformat(cfg["snapshot"]) <= day <= date.fromisoformat(cfg["review_by"])):
        layers["metadata_state"] = "OUTSIDE_WINDOW"
        return review(
            "STALE_SNAPSHOT", "Review current sources and replay with a dated policy."
        )
    if cfg["metadata"] != pn.__version__:
        layers["metadata_state"] = "VERSION_MISMATCH"
        return review(
            "UNPINNED_METADATA", "Restore the pinned package or audit the new snapshot."
        )
    layers["metadata_state"] = "IN_WINDOW"
    evidence.append("L1")
    try:
        number = (
            pn.parse(digits, region) if mode == "national" else pn.parse("+" + digits, None)
        )
    except pn.NumberParseException:
        return review(
            "PARSE_UNCERTAIN", "Confirm the calling code and destination. No repair applied."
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
            "Confirm the full number and mode. The parser changed digits.",
        )
    if len(canonical) > 15:
        return review(
            "NATIONAL_LENGTH_UNCERTAIN",
            "Verify the national number and international applicability.",
        )
    _facts(number, layers)
    if mode == "national" and layers["region"] not in (region, UNKNOWN):
        return review("REGION_CONFLICT", "Confirm the region within the shared calling plan.")
    if code == "39":
        evidence.append("P3")
    elif code == "60":
        evidence.append("P2")
    elif code == "852":
        evidence.append("H1")
        if mode != "national" and len(nsn) == 9 and nsn.startswith("0"):
            return conflict(
                "HK_EXTRA_ZERO",
                "Confirm the eight-digit subscriber number. A leading access code is outside this contract.",
            )
        if len(nsn) != 8 or nsn.startswith(("0", "1")):
            return review(
                "HK_SPECIAL_OR_LENGTH",
                "Check for a Hong Kong service code or incomplete subscriber number.",
            )
        block = cfg["hk_blocks"].get(nsn[:4])
        if block:
            evidence.append("H2")
            if day < date.fromisoformat(block["from"]):
                layers["allocation"] = "NOT_YET_EFFECTIVE"
                return review("BLOCK_PENDING", "Verify the effective date of the block.")
            layers.update(allocation="BLOCK_LISTED", range_holder=block["holder"])
            if block["kind"] != layers["number_type"] or layers["plan_match"] != "MATCH":
                return review(
                    "SOURCE_CONFLICT", "Reconcile the dated block and library snapshot."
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
                "Check the first digit of the area and exchange codes. Both must be 2 through 9.",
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
            return review("NPA_UNREVIEWED", "Check the current NPA report and service date.")
        layers["npa_status"] = "LISTED_GEOGRAPHIC"
        if layers["region"] not in (area_region, UNKNOWN):
            return review("SOURCE_CONFLICT", "Reconcile the area and library region.")
        if nsn[3:8] == "55501":
            evidence.append("N3")
            layers["allocation"] = "RESERVED_FICTION"
            return review("RESERVED_BLOCK", "Keep fictional test numbers out of delivery.")
    if layers["region"] == "001":
        return review("NON_GEOGRAPHIC", "Use a dedicated international service-number policy.")
    if layers["length"] != "IS_POSSIBLE" or layers["plan_match"] != "MATCH":
        return review(
            "PLAN_UNCONFIRMED",
            "Check the latest numbering plan. A library miss is inconclusive.",
        )
    if layers["region"] not in cfg["regions"]:
        return review(
            "REGION_UNREVIEWED", "Check this destination against a reviewed regional policy."
        )
    if layers["number_type"] not in ("MOBILE", "FIXED_LINE", "FIXED_LINE_OR_MOBILE"):
        return review(
            "SERVICE_OR_UNKNOWN_TYPE", "Check the service type and destination policy."
        )
    if lookup is not None:
        evidence.append("C1")
        layers["current_provider"] = _lookup(lookup, raw_number, mode, layers["region"])
    if route_cfg is None:
        return review("ROUTE_UNKNOWN", "Confirm the route contract for unchanged input.")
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
                "Confirm the fixed-line classification for this route.",
            )
        return unsupported("HK_FIXED_ROUTE")
    layers["route_support"] = "PROFILE_MATCH"
    return finish(
        "ALLOW",
        "PREFLIGHT_PASSED",
        "UNCHANGED",
        "REQUEST",
        "Keep the exact input. Recheck sender, consent and message policies separately.",
    )
