"""Synthetic, aggregate-only review signals. No individual decision dependency."""

from __future__ import annotations

from dataclasses import dataclass, replace
from math import sqrt
from statistics import median

from .config import settings


@dataclass(frozen=True)
class Mix:
    target: int
    known: int

    def describe(self, total, z):
        if not 0 <= self.target <= self.known <= total or total <= 0:
            raise ValueError("Inconsistent cohort counts")
        return {
            "target": self.target,
            "known": self.known,
            "unknown": total - self.known,
            "coverage": self.known / total,
            "share_known": self.target / self.known if self.known else None,
            "share_all": self.target / total,
            "wilson": interval(self, z),
        }


def interval(x: Mix, z):
    if not x.known:
        return None
    p, n = x.target / x.known, x.known
    center = p + z * z / (2 * n)
    offset = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [(center - offset) / (1 + z * z / n), (center + offset) / (1 + z * z / n)]


@dataclass(frozen=True)
class Window:
    # customer, destination, business purpose, comparable local time slot
    key: tuple[str, str, str, str]
    total: int
    original: Mix
    current: Mix
    largest_block: int
    cost: float
    otp_verified: int | None = None
    otp_issued: int | None = None
    campaign: bool = False

    def __post_init__(self):
        if not 0 <= self.largest_block <= self.total or self.cost < 0:
            raise ValueError("Invalid volume or cost")
        for mix in (self.original, self.current):
            mix.describe(self.total, 1.96)
        if self.otp_issued is None and self.otp_verified is None:
            return
        if (
            self.otp_verified is None
            or self.otp_issued is None
            or not 0 <= self.otp_verified <= self.otp_issued <= self.total
        ):
            raise ValueError("Inconsistent OTP observations")


def assess(history: list[Window], now: Window, config=None):
    cfg = settings("risk") if config is None else config
    past = [h for h in history if h.key == now.key and not h.campaign]
    signals, notes = [], []
    result = {
        "windows": len(past),
        "signals": signals,
        "notes": notes,
        "mix": {},
        "advice": "Compare campaign calendars, routing changes, costs and verification logs.",
    }
    total = sum(h.total for h in past)
    cold = len(past) < cfg["min_windows"]
    if cold:
        notes.append("COLD_START")
    if now.campaign:
        notes.append("CHECK_DECLARED_CAMPAIGN")
    for kind in ("original", "current"):
        x = getattr(now, kind).describe(now.total, cfg["z"])
        pooled = Mix(
            sum(getattr(h, kind).target for h in past),
            sum(getattr(h, kind).known for h in past),
        )
        base = pooled.describe(total, cfg["z"]) if total else None
        result["mix"][kind] = {"observed": x, "baseline": base}
        if cold or pooled.known < cfg["min_history_known"]:
            notes.append(kind + "_limited_history")
        elif min(x["coverage"], base["coverage"]) < cfg["min_coverage"]:
            notes.append(kind + "_low_coverage")
        elif x["known"] < cfg["min_known"]:
            notes.append(kind + "_small_sample")
        elif (
            x["share_known"] - base["share_known"] >= cfg["share_shift"]
            and x["wilson"][0] > base["wilson"][1]
        ):
            signals.append(kind + "_share_increase")

    if now.key[2] == "otp" and not now.otp_issued:
        notes.append("OTP_FEEDBACK_UNKNOWN")
    if not cold:
        if now.total >= cfg["volume_factor"] * median(h.total for h in past):
            signals.append("VOLUME_SPIKE")
        typical_cost = median(h.cost for h in past)
        if typical_cost > 0 and now.cost >= cfg["cost_factor"] * typical_cost:
            signals.append("COST_SPIKE")
        if (
            now.total >= cfg["min_known"]
            and now.largest_block / now.total - median(h.largest_block / h.total for h in past)
            >= cfg["concentration_shift"]
        ):
            signals.append("PREFIX_CONCENTRATION")
        issued = sum(h.otp_issued or 0 for h in past)
        if (
            now.key[2] == "otp"
            and (now.otp_issued or 0) >= cfg["min_known"]
            and issued >= cfg["min_history_known"]
        ):
            baseline = sum(h.otp_verified or 0 for h in past) / issued
            conversion = now.otp_verified / now.otp_issued
            result["verification_per_issued"] = {"baseline": baseline, "observed": conversion}
            if baseline - conversion >= cfg["otp_drop"]:
                signals.append("OTP_CONVERSION_DROP")
    return result


def example():
    key = ("demo", "CN", "otp", "weekday-10-local")
    # The target is an abstract provider, chosen independently of national statistics.
    history = [
        Window(key, 100, Mix(x, 100), Mix(18, 90), 10, 3, 80, 100) for x in (19, 21, 20, 20)
    ]
    small = Window(key, 4, Mix(2, 4), Mix(2, 4), 2, 0.12, 2, 4)
    large = Window(key, 400, Mix(200, 400), Mix(72, 360), 165, 14, 120, 400, campaign=True)

    def no_feedback(item):
        return replace(item, otp_issued=None, otp_verified=None)

    past = [no_feedback(item) for item in history]

    def range_only(item):
        return replace(no_feedback(item), current=Mix(0, 0))

    return {
        "synthetic": True,
        "large_without_provider_lookup": assess(
            [range_only(h) for h in history], range_only(large)
        ),
        "target": "demo provider",
        "small": assess(past, no_feedback(small)),
        "large": assess(past, no_feedback(large)),
        "large_with_synthetic_customer_feedback": assess(history, large),
    }
