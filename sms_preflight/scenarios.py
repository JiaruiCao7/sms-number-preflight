"""Generate synthetic strings in memory. Never publish a routable fixture list."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import median
from time import perf_counter_ns

import phonenumbers as pn

from .engine import check, load_policy

DAY = date.fromisoformat(load_policy()["snapshot"])


def synthetic(prefix: str, width: int) -> str:
    """Pad only inside this synthetic fixture factory, never in the engine."""
    return prefix.ljust(width, "0")


class PortedDemo:
    def current_provider(self, raw_number, mode, region):
        return "Demo Network"


@dataclass(frozen=True)
class Case:
    name: str
    raw: str = field(repr=False)
    options: dict = field(default_factory=dict)


def cases():
    hk = synthetic("8525470", 11)
    fixed = "+" + synthetic("8523120", 11)
    my = synthetic("123", 9)
    return [
        Case("HK embedded zero", hk),
        Case("Plus under digits", "+" + hk),
        Case("Plus under plus", "+" + hk, {"mode": "plus"}),
        Case("Plus to digits route", "+" + hk, {"mode": "plus", "route": "digits-only"}),
        Case("HK fixed sandbox", fixed, {"mode": "plus"}),
        Case("HK fixed restricted", fixed, {"mode": "plus", "route": "plus-hk"}),
        Case("HK extra zero", "008520" + hk[3:], {"mode": "idd", "origin": "CN"}),
        Case("MY national", "0" + my, {"mode": "national", "region": "MY"}),
        Case("MY international", "60" + my),
        Case("MY plus", "+60" + my, {"mode": "plus"}),
        Case("MY IDD", "0060" + my, {"mode": "idd", "origin": "CN"}),
        Case("MY long", synthetic("601123", 12)),
        Case("IT meaningful zero", synthetic("3902", 12)),
        Case("US", synthetic("1202234", 11)),
        Case("CA", synthetic("1416234", 11)),
        Case("PR 787", synthetic("1787234", 11)),
        Case("PR 939", synthetic("1939234", 11)),
        Case("CN ported simulation", synthetic("86131", 13), {"lookup": PortedDemo()}),
        Case(
            "Expired",
            hk,
            {"as_of": date.fromisoformat(load_policy()["review_by"]) + timedelta(days=1)},
        ),
        Case("Unreviewed NPA", synthetic("1212234", 11)),
        Case("Fictional range", synthetic("120255501", 11)),
        Case("NANP exchange", synthetic("1202123", 11)),
        Case("Global service", synthetic("8001234", 11)),
        Case("Extra trunk", "600" + my),
        Case("Missing context", "0" + my, {"mode": "national"}),
    ]


def demo():
    for case in cases():
        result = check(case.raw, **{"as_of": DAY, **case.options})
        report = result.report
        yield {
            "case": case.name,
            "decision": report["decision"],
            "reason": report["reason"],
            "same_input": None if result.handoff is None else result.handoff is case.raw,
            **{
                k: report["layers"][k]
                for k in (
                    "region",
                    "length",
                    "plan_match",
                    "number_type",
                    "allocation",
                    "original_carrier",
                    "current_provider",
                    "route_support",
                )
            },
        }


def _library_only(case):
    """A common naive gate. Pass the original if the parsed range is valid."""
    mode = case.options.get("mode", "digits")
    context = case.options.get("origin") if mode == "idd" else case.options.get("region")
    try:
        number = pn.parse("+" + case.raw if mode == "digits" else case.raw, context)
    except pn.NumberParseException:
        return "REJECT"
    return "ALLOW" if pn.is_valid_number(number) else "REJECT"


def evaluation_cases():
    # Labels are manually specified contract/structural expectations, never delivery truth.
    hk = synthetic("8525470", 11)
    allow = [
        Case("H2 digits", hk),
        Case("H2 plus", "+" + hk, {"mode": "plus"}),
        Case("H2 IDD", "00" + hk, {"mode": "idd", "origin": "CN"}),
        Case("H2 national", hk[3:], {"mode": "national", "region": "HK"}),
        Case("H2 fixed on sandbox", synthetic("8522120", 11)),
    ]
    reject = [
        Case("D1 plus", "+" + hk),
        Case("D1 space", hk + " "),
        Case("D1 non-ASCII", "８" + hk[1:]),
        Case("D1 separator", hk[:3] + "-" + hk[3:]),
        Case("P1 too long", synthetic("86", 16)),
        Case("N1 exchange", synthetic("1202123", 11)),
        Case("H1 extra zero", "8520" + hk[3:]),
        Case("D2 wire mismatch", "+" + hk, {"mode": "plus", "route": "digits-only"}),
        Case(
            "D3 fixed route",
            "+" + synthetic("8523120", 11),
            {"mode": "plus", "route": "plus-hk"},
        ),
    ]
    review = [
        Case("D1 no origin", "00" + hk, {"mode": "idd"}),
        Case("N3 reserved", synthetic("120255501", 11)),
        Case("D1 no route", hk, {"route": "unlisted"}),
    ]
    return [
        (case, target)
        for group, target in [(allow, "ALLOW"), (reject, "REJECT"), (review, "REVIEW")]
        for case in group
    ]


def evaluate(rounds=50):
    corpus = evaluation_cases()
    gates = {
        "no_preflight": lambda _: "ALLOW",
        "library_only": _library_only,
        "rules": lambda c: check(c.raw, as_of=DAY, **c.options).report["decision"],
    }
    output = {"synthetic": True, "requests": len(corpus), "rounds": rounds, "results": {}}
    for name, gate in gates.items():
        predictions = [(label, gate(case)) for case, label in corpus]
        timings = []
        for _ in range(rounds):
            start = perf_counter_ns()
            for case, _ in corpus:
                gate(case)
            timings.append((perf_counter_ns() - start) / len(corpus) / 1000)

        def count(expected, actual, pairs=predictions):
            return pairs.count((expected, actual))

        output["results"][name] = {
            "correct_blocks": count("REJECT", "REJECT"),
            "false_blocks": count("ALLOW", "REJECT"),
            "missed_blocks": count("REJECT", "ALLOW"),
            "review_cases_rejected": count("REVIEW", "REJECT"),
            "review_cases_allowed": count("REVIEW", "ALLOW"),
            "deferred_rejects": count("REJECT", "REVIEW"),
            "deferred_allows": count("ALLOW", "REVIEW"),
            "review_share": sum(a == "REVIEW" for _, a in predictions) / len(corpus),
            "median_batch_us_per_record": round(median(timings), 3),
        }
    return output
