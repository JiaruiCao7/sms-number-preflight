"""Count delivery outcomes and calculate customer and supplier charges separately."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Protocol

from .config import settings


@dataclass(frozen=True)
class Receipt:
    segment: int
    status: str
    hour: float  # receipt ingestion time relative to the original request


@dataclass(frozen=True)
class Attempt:
    segments: int
    accepted: bool
    receipts: tuple[Receipt, ...] = ()

    def __post_init__(self):
        if self.segments < 1 or (self.receipts and not self.accepted):
            raise ValueError("Invalid submission or receipt state")
        for event in self.receipts:
            if (
                not 1 <= event.segment <= self.segments
                or event.hour < 0
                or event.status not in ("DELIVERED", "FAILED")
            ):
                raise ValueError("Invalid receipt")

    def outcome(self, window):
        if not self.accepted:
            return "NOT_ACCEPTED"
        states = [set() for _ in range(self.segments)]
        for event in self.receipts:
            if event.hour <= window:
                states[event.segment - 1].add(event.status)
        if any(len(s) > 1 for s in states):
            return "UNKNOWN"
        if {"FAILED"} in states:
            return "FAILED"
        if all(s == {"DELIVERED"} for s in states):
            return "DELIVERED"
        return "UNKNOWN"


@dataclass(frozen=True)
class Request:
    # Give each recipient request an opaque ID. Keep retry order stable within that ID.
    uid: str
    decision: str
    attempts: tuple[Attempt, ...] = ()
    queries: int = 0
    false_block: bool = False
    issued: bool = False
    entered: bool | None = None
    verified: bool | None = None

    def __post_init__(self):
        if not self.uid or self.decision not in {"REVIEW", "ALLOW", "REJECT"}:
            raise ValueError("Bad request key or decision")
        if self.decision != "ALLOW" and self.attempts:
            raise ValueError("A held request cannot have live attempts")
        if self.queries < 0 or (self.false_block and self.decision != "REJECT"):
            raise ValueError("Invalid audit fields")
        if (not self.issued and (self.entered is not None or self.verified is not None)) or (
            self.issued and not self.attempts
        ):
            raise ValueError("Inconsistent OTP events")

    def outcome(self, window):
        if not self.attempts:
            return self.decision if self.decision != "ALLOW" else "UNSUBMITTED"
        outcomes = {a.outcome(window) for a in self.attempts}
        for status in ("DELIVERED", "UNKNOWN", "FAILED", "NOT_ACCEPTED"):
            if status in outcomes:
                return status
        raise ValueError("No outcome")


def per_hundred(count, base):
    return round(100 * count / base, 4) if base else None


def unique(rows):
    by_id = {}
    for row in rows:
        if by_id.setdefault(row.uid, row) != row:
            raise ValueError("Conflicting copies of one original request")
    return list(by_id.values())


def _otp(rows, window):
    """Only report zero entries when we have feedback for every issued code in the group."""
    issued = [r for r in rows if r.issued]
    delivered = [r for r in issued if r.outcome(window) == "DELIVERED"]
    result = {"issued": len(issued), "input_rate": "UNKNOWN"}
    for event in ("entered", "verified"):
        observed = [r for r in issued if getattr(r, event) is not None]
        complete = bool(issued) and len(observed) == len(issued)
        result[event + "_observed"] = len(observed)
        result[event] = sum(getattr(r, event) for r in observed) if complete else "UNKNOWN"
        result[event + "_per_100_issued"] = (
            per_hundred(result[event], len(issued)) if complete else "UNKNOWN"
        )
    result["entered_per_100_delivered_otp"] = (
        per_hundred(sum(r.entered for r in delivered), len(delivered))
        if delivered and all(r.entered is not None for r in delivered)
        else "UNKNOWN"
    )
    return result


def summarize(rows, window=24):
    rows = unique(rows)
    if window <= 0:
        raise ValueError("Observation window must be positive")
    outcomes = Counter(row.outcome(window) for row in rows)
    n = len(rows)
    submitted = sum(bool(r.attempts) for r in rows)
    accepted = sum(any(a.accepted for a in r.attempts) for r in rows)
    late = sum(
        event.hour > window for r in rows for a in r.attempts for event in set(a.receipts)
    )
    delivered = outcomes["DELIVERED"]
    return {
        "hours": window,
        "original": n,
        "rejected": outcomes["REJECT"],
        "review": outcomes["REVIEW"],
        "allowed_unsubmitted": outcomes["UNSUBMITTED"],
        "submitted": submitted,
        "attempts": sum(len(r.attempts) for r in rows),
        "accepted": accepted,
        "not_accepted": outcomes["NOT_ACCEPTED"],
        "confirmed_delivered": delivered,
        "failed_dlr": outcomes["FAILED"],
        "timeout_or_unknown": outcomes["UNKNOWN"],
        "late_events": late,
        "delivered_per_100_original": per_hundred(delivered, n),
        "delivered_per_100_submitted": per_hundred(delivered, submitted),
        "conclusive_dlr_per_100_accepted": per_hundred(
            delivered + outcomes["FAILED"], accepted
        ),
        "otp": _otp(rows, window),
    }


class Billing(Protocol):
    def charge(self, row: Request, window: float) -> Decimal: ...


@dataclass(frozen=True)
class Tariff:
    trigger: str
    basis: str
    unit: str
    failure_fee: str
    bill_retries: bool
    refund_failed: bool

    def __post_init__(self):
        if self.trigger not in ("original", "submitted", "accepted", "delivered"):
            raise ValueError("Unknown billing trigger")
        if self.basis not in ("request", "segment") or (
            self.trigger == "original" and self.basis != "request"
        ):
            raise ValueError("Unknown or incompatible billing unit")
        for price in (self.unit, self.failure_fee):
            if not Decimal(price).is_finite() or Decimal(price) < 0:
                raise ValueError("Invalid price")

    def charge(self, row, window):
        # A per-original tariff applies once, regardless of later processing.
        if self.trigger == "original":
            return Decimal(self.unit)
        total = Decimal(0)
        base_charged = False
        for attempt in row.attempts:
            status = attempt.outcome(window)
            qualifies = (
                self.trigger == "submitted"
                or (self.trigger == "accepted" and attempt.accepted)
                or (self.trigger == "delivered" and status == "DELIVERED")
            )
            failed = status in ("FAILED", "NOT_ACCEPTED")
            if (
                qualifies
                and (self.bill_retries or not base_charged)
                and not (failed and self.refund_failed)
            ):
                total += Decimal(self.unit) * (
                    attempt.segments if self.basis == "segment" else 1
                )
                base_charged = True
            if failed:
                total += Decimal(self.failure_fee)
        return total


def estimate(
    rows, cfg=None, *, customer: Billing | None = None, supplier: Billing | None = None
):
    cfg = settings("billing") if cfg is None else cfg
    rows = unique(rows)
    window = cfg["window_hours"]
    customer = customer if customer is not None else Tariff(**cfg["customer"])
    supplier = supplier if supplier is not None else Tariff(**cfg["supplier"])
    invoices = sum((customer.charge(r, window) for r in rows), Decimal(0))
    costs = {
        "supplier": sum((supplier.charge(r, window) for r in rows), Decimal(0)),
        "query": Decimal(cfg["per_query"]) * sum(r.queries for r in rows),
        "review": Decimal(cfg["per_review"]) * sum(r.decision == "REVIEW" for r in rows),
        "false_block_scenario": Decimal(cfg["per_false_block"])
        * sum(r.false_block for r in rows),
    }
    return {
        "currency": cfg["currency"],
        "customer_charges": str(invoices),
        "platform_costs": {k: str(v) for k, v in costs.items()},
        "platform_total": str(sum(costs.values())),
    }


def example():
    good = Attempt(1, True, (Receipt(1, "DELIVERED", 1),))
    bad = Attempt(1, True, (Receipt(1, "FAILED", 2),))
    late = Attempt(2, True, (Receipt(1, "DELIVERED", 1), Receipt(2, "DELIVERED", 25)))
    rows = [
        Request("a", "ALLOW", (bad, good), issued=True, entered=True, verified=True),
        Request("b", "ALLOW", (late,), queries=1, issued=True, entered=True, verified=False),
        Request("c", "ALLOW", (bad,), issued=True, entered=False, verified=False),
        Request("d", "ALLOW", (Attempt(1, False),)),
        Request("e", "REVIEW", queries=1),
        Request("f", "REJECT"),
    ]
    platform = [replace(r, entered=None, verified=None) for r in rows]
    before = [Request(str(i), "ALLOW", (good if i < 80 else bad,)) for i in range(100)]
    after = before[:90] + [Request(str(i), "REJECT") for i in range(90, 100)]
    cfg = settings("billing")
    return {
        "synthetic": True,
        "assumptions": cfg,
        "receipts_only": summarize(platform, cfg["window_hours"]),
        "with_synthetic_customer_feedback": summarize(rows, cfg["window_hours"]),
        "estimate": estimate(platform, cfg),
        "denominator_example": {
            "before": {"metrics": summarize(before), "estimate": estimate(before)},
            "after": {"metrics": summarize(after), "estimate": estimate(after)},
            "one_false_block_cost_sensitivity": estimate(
                after[:-1] + [Request("99", "REJECT", false_block=True)]
            ),
        },
    }
