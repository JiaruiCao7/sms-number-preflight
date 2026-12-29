"""Check the browser payload and exercise the local request handler without a listener."""

import io
import json
import unittest
from contextlib import redirect_stderr
from types import SimpleNamespace
from unittest.mock import patch

from sms_preflight import dashboard
from sms_preflight.engine import check
from sms_preflight.scenarios import DAY, cases


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch("socket.socket", side_effect=AssertionError("Network access")):
            cls.static = dashboard.page(live=False)
            cls.live = dashboard.page(live=True)
        cls.model = json.loads(
            cls.static.split(b'<script id="model" type="application/json">')[1].split(
                b"</script>"
            )[0]
        )

    def test_one_self_contained_file_per_mode(self):
        self.assertFalse(self.model["live"])
        self.assertEqual(self.static.replace(b'"live":false', b'"live":true'), self.live)
        for marker in (
            b"/*DATA*/",
            b"/*STYLE*/",
            b"/*APP*/",
            b"<script src=",
            b'rel="stylesheet"',
        ):
            self.assertNotIn(marker, self.static)
        self.assertIn(b"createDashboard", self.static)
        self.assertIn("送达与费用", self.static.decode("utf-8"))

    def test_no_complete_destinations_or_handoffs(self):
        for case in cases():
            self.assertFalse(case.raw.encode() in self.static)
        for report in self.model["reports"]:
            self.assertFalse({"raw_number", "handoff"} & report.keys())
        for item in self.model["catalog"]:
            self.assertTrue(item["masked"].endswith("••••"))

    def test_all_replay_options_match_the_python_engine(self):
        policy = self.model["policy"]
        reports = self.model["reports"]
        self.assertEqual(len(self.model["catalog"]), 25)
        for fixture, item in zip(cases(), self.model["catalog"], strict=True):
            opts = {"as_of": DAY, **fixture.options}
            self.assertEqual(reports[item["base"]], check(fixture.raw, **opts).report)
            contexts = {
                "digits": [""],
                "plus": [""],
                "national": ["", *policy["regions"]],
                "idd": ["", *policy["idd"]],
            }
            for mode, regions in contexts.items():
                for region in regions:
                    for route in policy["routes"]:
                        idx = item["variants"][f"{mode}/{region}/{route}"]
                        expected = check(
                            fixture.raw,
                            mode=mode,
                            route=route,
                            origin=region or None if mode == "idd" else None,
                            region=region or None if mode == "national" else None,
                            as_of=opts["as_of"],
                            lookup=opts.get("lookup"),
                        )
                        self.assertEqual(reports[idx], expected.report)

    def test_one_mask_three_contracts(self):
        variants = self.model["catalog"][2]["variants"]
        self.assertEqual(
            [
                self.model["reports"][variants[k]]["reason"]
                for k in ("plus//sandbox", "digits//sandbox", "plus//digits-only")
            ],
            ["UNCHANGED", "BAD_SYNTAX", "ROUTE_FORMAT"],
        )

    def test_history_is_a_fixed_weighting_of_positive_counts(self):
        timeline = self.model["timeline"]
        self.assertEqual(len(timeline), 56)
        self.assertEqual(timeline[-1]["day"], DAY.isoformat())
        for day in timeline:
            self.assertEqual(len(day["counts"]), len(cases()))
            self.assertTrue(all(x >= 0 for x in day["counts"]))
        self.assertEqual(sum(sum(day["counts"]) for day in timeline[-14:]), 17791)

    def test_only_changing_the_denominator(self):
        for n, scenario in enumerate(self.model["sweep"]):
            m = scenario["metrics"]
            self.assertEqual(m["submitted"], 100 - n)
            self.assertEqual(m["confirmed_delivered"], 80)
            self.assertAlmostEqual(m["delivered_per_100_submitted"], 8000 / (100 - n), places=4)
        self.assertEqual(len(self.model["sweep"]), 21)

    def test_demo_keeps_carrier_and_customer_unknowns_explicit(self):
        mix = self.model["risk"]["large_without_provider_lookup"]["mix"]
        self.assertEqual(mix["current"]["observed"]["unknown"], 400)
        self.assertEqual(mix["original"]["observed"]["share_known"], 0.5)
        self.assertEqual(self.model["cost"]["receipts_only"]["otp"]["entered"], "UNKNOWN")
        self.assertEqual(
            self.model["cost"]["with_synthetic_customer_feedback"]["otp"]["entered"], 2
        )
        self.assertEqual(self.model["evaluation"]["rules"]["correct_blocks"], 9)


class MemoryConnection:
    def __init__(self, request):
        self.request = io.BytesIO(request)
        self.output = io.BytesIO()

    def makefile(self, *args):
        return self.request

    def settimeout(self, timeout):
        pass

    def sendall(self, data):
        self.output.write(data)


class LocalChecks(unittest.TestCase):
    def send(self, path, payload=b"", method="POST", **changes):
        headers = {
            "Host": "127.0.0.1:8765",
            "Origin": "http://127.0.0.1:8765",
            "Content-Type": "application/octet-stream",
            "X-Preflight-Request": "1",
            "Content-Length": str(len(payload)),
            **changes,
        }
        header = "".join(f"{k}: {v}\r\n" for k, v in headers.items() if v is not None)
        conn = MemoryConnection(f"{method} {path} HTTP/1.1\r\n{header}\r\n".encode() + payload)
        err = io.StringIO()
        with (
            redirect_stderr(err),
            patch("socket.socket", side_effect=AssertionError("Network access")),
        ):
            dashboard._Handler(conn, ("127.0.0.1", 0), SimpleNamespace(server_port=8765))
        self.assertFalse(err.getvalue())
        head, body = conn.output.getvalue().split(b"\r\n\r\n", 1)
        self.assertFalse(cases()[0].raw.encode() in head + body)
        self.assertIn(b"Cache-Control: no-store", head)
        return int(head.split()[1]), body

    def test_serve_only_the_app(self):
        self.assertEqual(self.send("/", method="GET"), (200, dashboard.page(live=True)))
        self.assertEqual(self.send("/" + cases()[0].raw, method="GET"), (404, b"{}"))
        self.assertEqual(self.send("/check/single", method="GET")[0], 404)
        self.assertEqual(self.send("/send", b"{}")[0], 404)

    def test_bind_only_loopback(self):
        with (
            patch.object(dashboard, "ThreadingHTTPServer") as server,
            patch("sys.stdout", io.StringIO()),
        ):
            dashboard.serve(8765)
        server.assert_called_once_with(("127.0.0.1", 8765), dashboard._Handler)

    def test_reject_other_hosts_or_origins(self):
        for changes in (
            {"Host": "example.com"},
            {"Origin": None},
            {"Origin": "null"},
            {"Origin": "http://127.0.0.1:8764"},
            {"Content-Type": "text/plain"},
            {"X-Preflight-Request": None},
            {"Transfer-Encoding": "chunked"},
            {"Content-Length": "2\r\nContent-Length: 2"},
        ):
            self.assertEqual(self.send("/check/single", b"{}", **changes), (403, b"{}"))
        self.assertEqual(self.send("/", method="GET", Host="example.com")[0], 403)

    def test_single_result_matches_engine_and_does_not_echo(self):
        raw = cases()[0].raw
        for text in (raw, raw + " ", "+" + raw):
            code, body = self.send("/check/single", json.dumps({"raw_number": text}).encode())
            self.assertEqual(code, 200)
            self.assertEqual(json.loads(body), [{"record": 1, **check(text).report}])

    def test_csv_and_jsonl_use_the_same_checks(self):
        raw = cases()[0].raw
        data = (
            "\ufeffraw_number,mode\r\n" + raw + ",digits\r\n" + raw + " ,digits\r\n"
        ).encode()
        lines = "\n".join(
            json.dumps({"raw_number": x, "mode": "digits"}) for x in (raw, raw + " ")
        )
        csv_reply = self.send("/check/csv", data)
        self.assertEqual(csv_reply[0], 200)
        self.assertEqual(csv_reply, self.send("/check/jsonl", lines.encode()))
        self.assertEqual(json.loads(csv_reply[1])[-1]["reason"], "BAD_SYNTAX")

    def test_bad_rows_are_redacted_and_preserve_order(self):
        status, body = self.send(
            "/check/jsonl", b'\n{"raw_number":"123"}\n{"raw_number":"1","raw_number":"2"}'
        )
        self.assertEqual(status, 200)
        self.assertEqual([r["record"] for r in json.loads(body)], [1, 2, 3])
        self.assertEqual(
            [r["reason"] for r in json.loads(body)],
            ["BAD_RECORD", "SHORT_OR_SPECIAL", "BAD_RECORD"],
        )

    def test_broken_stream_has_no_partial_result(self):
        for fmt, body in (
            ("csv", b"raw_number\n"),
            ("csv", b'raw_number\n123\n"open'),
            ("csv", b"other\n123"),
            ("jsonl", b"\xff"),
            ("single", b"{}\n{}"),
        ):
            self.assertEqual(self.send("/check/" + fmt, body), (400, b"{}"))

    def test_limits_and_truncation(self):
        self.assertEqual(self.send("/check/jsonl", b"{}\n" * (dashboard.MAX_ROWS + 1))[0], 400)
        self.assertEqual(self.send("/check/jsonl", b"{}", **{"Content-Length": "20"})[0], 400)
        self.assertEqual(
            self.send("/check/csv", **{"Content-Length": str(dashboard.MAX_BYTES + 1)})[0], 413
        )
        with self.assertRaises(ValueError):
            dashboard.process(b" " * (dashboard.MAX_BYTES + 1), "csv")
