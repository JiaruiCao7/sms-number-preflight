"""Self-contained demo and loopback-only companion to the offline CLI."""

from __future__ import annotations

import csv
import io
import json
from datetime import timedelta
from functools import lru_cache
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from random import Random

from . import funnel, risk
from .cli import records, redacted
from .engine import MODES, check, load_policy
from .scenarios import DAY, cases, evaluate

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 2500


def _contexts(mode, policy):
    if mode == "national":
        return [None, *policy["regions"]]
    if mode == "idd":
        return [None, *policy["idd"]]
    return [None]


def _replays(policy):
    """Run the actual engine. Only a masked example and an index of redacted reports leave here."""
    reports, indexes, catalog = [], {}, []
    for case in cases():
        opts = {"as_of": DAY, **case.options}
        mode = opts.get("mode", policy["default_mode"])
        route = opts.get("route", policy["default_route"])
        context = opts.get("origin") or opts.get("region")
        variants = {}
        for fmt in MODES:
            for ctx in _contexts(fmt, policy):
                for profile in policy["routes"]:
                    settings = {
                        "mode": fmt,
                        "route": profile,
                        "as_of": opts["as_of"],
                        "lookup": opts.get("lookup"),
                        "origin": ctx if fmt == "idd" else None,
                        "region": ctx if fmt == "national" else None,
                    }
                    decision = check(case.raw, **settings)
                    report = decision.report
                    key = json.dumps(report, sort_keys=True)
                    if key not in indexes:
                        indexes[key] = len(reports)
                        reports.append(report)
                    variants[f"{fmt}/{ctx or ''}/{profile}"] = indexes[key]
        catalog.append(
            {
                "name": case.name,
                "masked": case.raw[:-4] + "••••",
                "mode": mode,
                "route": route,
                "context": context or "",
                "variants": variants,
                "base": variants[f"{mode}/{context or ''}/{route}"],
            }
        )
    return catalog, reports


def _timeline(catalog, reports):
    """A fictional calendar weights actual case results. Never infer historical performance."""
    rng = Random(771)
    groups = {name: [] for name in ("ALLOW", "REVIEW", "REJECT")}
    for idx, case in enumerate(catalog):
        groups[reports[case["base"]]["decision"]].append(idx)
    # The last 14 and preceding 14 dates illustrate different traffic patterns.
    volumes = [rng.randint(620, 1380) for _ in range(28)] + [
        628,
        851,
        759,
        1061,
        923,
        824,
        1130,
        930,
        861,
        1238,
        1109,
        918,
        1285,
        1188,
        818,
        1004,
        932,
        1254,
        1116,
        1420,
        1281,
        1044,
        1208,
        1568,
        1361,
        1411,
        1750,
        1624,
    ]
    timeline = []
    for day, volume in enumerate(volumes):
        review = rng.randint(65, 154)
        reject = rng.randint(28, 96)
        counts = [0] * len(catalog)
        for keys, qty in zip(groups.values(), (volume - review - reject, review, reject)):
            for key in rng.choices(keys, k=qty):
                counts[key] += 1
        timeline.append(
            {
                "day": (DAY - timedelta(days=len(volumes) - day - 1)).isoformat(),
                "counts": counts,
            }
        )
    return timeline


def _cost_sweep():
    """Recalculate the known-outcome thought experiment at each slider stop."""
    success = funnel.Attempt(1, True, (funnel.Receipt(1, "DELIVERED", 1),))
    failure = funnel.Attempt(1, True, (funnel.Receipt(1, "FAILED", 2),))
    rows = [
        funnel.Request(str(i), "ALLOW", (success if i < 80 else failure,)) for i in range(100)
    ]
    values = []
    for held in range(21):
        cohort = rows[: 100 - held] + [
            funnel.Request(str(i), "REJECT") for i in range(100 - held, 100)
        ]
        values.append({"metrics": funnel.summarize(cohort), "charges": funnel.estimate(cohort)})
    return values


def snapshot():
    policy = load_policy()
    catalog, reports = _replays(policy)
    benchmark = evaluate(rounds=2)
    # Wall-clock timing belongs to the CLI benchmark, never to a frozen replay.
    for model in benchmark["results"].values():
        model.pop("median_batch_us_per_record")
    return {
        "policy": policy,
        "catalog": catalog,
        "reports": reports,
        "timeline": _timeline(catalog, reports),
        "risk": risk.example(),
        "cost": funnel.example(),
        "sweep": _cost_sweep(),
        "evaluation": benchmark["results"],
        "maxRows": MAX_ROWS,
        "maxBytes": MAX_BYTES,
    }


@lru_cache(maxsize=2)
def page(*, live: bool) -> bytes:
    ui = files(__package__).joinpath("ui")
    template = ui.joinpath("index.html").read_text(encoding="utf-8")
    data = json.dumps({**snapshot(), "live": live}, ensure_ascii=True, separators=(",", ":"))
    html = (
        template.replace("/*STYLE*/", ui.joinpath("theme.css").read_text(encoding="utf-8"))
        .replace("/*APP*/", ui.joinpath("app.js").read_text(encoding="utf-8"))
        .replace("/*DATA*/", data.replace("<", r"\u003c"))
    )
    return html.encode("utf-8")


def process(body: bytes, kind: str):
    """Consume one local request without retaining inputs or returning a handoff."""
    if len(body) > MAX_BYTES or kind not in ("single", "csv", "jsonl"):
        raise ValueError("Invalid request")
    stream = io.StringIO(body.decode("utf-8-sig"), newline="")
    results = []
    for i, item in enumerate(records(stream, "jsonl" if kind == "single" else kind), 1):
        if i > MAX_ROWS or (kind == "single" and i != 1):
            raise ValueError("Too many records")
        results.append({"record": i, **redacted(item)})
    if not results:
        raise ValueError("Missing data")
    return results


def allowed(headers, port: int, *, post: bool):
    host = f"127.0.0.1:{port}"
    if headers.get_all("Host") != [host]:
        return False
    return not post or (
        headers.get_all("Origin") == ["http://" + host]
        and headers.get_all("X-Preflight-Request") == ["1"]
        and headers.get_all("Content-Type") == ["application/octet-stream"]
        and len(headers.get_all("Content-Length", [])) == 1
        and "Transfer-Encoding" not in headers
    )


class _Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        # Never log a request path, payload or rejected client input.
        return

    def send_error(self, code, message=None, explain=None):
        # Avoid echoing paths or invalid request lines in default HTML error pages.
        self._send(code)

    def _send(self, status, body=b"{}", mime="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
            "connect-src 'self'; img-src data:; frame-ancestors 'none'; form-action 'none'; base-uri 'none'",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not allowed(self.headers, self.server.server_port, post=False):
            self._send(HTTPStatus.FORBIDDEN)
        elif self.path == "/":
            self._send(HTTPStatus.OK, page(live=True), "text/html")
        else:
            self._send(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        if not allowed(self.headers, self.server.server_port, post=True):
            return self._send(HTTPStatus.FORBIDDEN)
        if self.path not in ("/check/single", "/check/csv", "/check/jsonl"):
            return self._send(HTTPStatus.NOT_FOUND)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BYTES:
                return self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            payload = self.rfile.read(size)
            if len(payload) != size:
                return self._send(HTTPStatus.BAD_REQUEST)
            result = process(payload, self.path.rsplit("/", 1)[1])
        except (ValueError, csv.Error, OSError):
            return self._send(HTTPStatus.BAD_REQUEST)
        self._send(HTTPStatus.OK, json.dumps(result).encode("utf-8"))


def serve(port):
    page(live=True)
    with ThreadingHTTPServer(("127.0.0.1", port), _Handler) as server:
        print(
            f"Open http://127.0.0.1:{server.server_port}/ in your browser. Ctrl+C to stop.",
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
