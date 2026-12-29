import json
import subprocess
import sys
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from sms_preflight.cli import main, records, redacted
from sms_preflight.scenarios import demo, synthetic

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SECRET = synthetic("8525470", 11)


class Cli(unittest.TestCase):
    def invoke(self, args, message):
        out, err = StringIO(), StringIO()
        with (
            patch("sys.stdin", StringIO(message)),
            patch("sys.stdout", out),
            patch("sys.stderr", err),
        ):
            status = main(args)
        self.assertNotIn(SECRET, out.getvalue() + err.getvalue())
        return status, [json.loads(line) for line in out.getvalue().splitlines()]

    def test_X1_golden(self):
        samples = (EXAMPLES / "demo.jsonl").read_text(encoding="utf8").splitlines()
        self.assertEqual(list(demo()), list(map(json.loads, samples)))

    def test_X1_examples(self):
        outputs = []
        for fmt in ("csv", "jsonl"):
            text = (EXAMPLES / ("input." + fmt)).read_text(encoding="utf8")
            status, result = self.invoke(["batch", "--format", fmt], text)
            self.assertEqual(status, 0)
            self.assertEqual(len(result), 4)
            outputs.append(result)
        self.assertEqual(outputs[0], outputs[1])

    def test_X2_malformed_no_echo(self):
        for text in [
            SECRET,
            '{"raw_number":"' + SECRET,
            "{}",
            "[]",
            json.dumps({"raw_number": 123}),
            '{"raw_number":"a","raw_number":"b"}',
            json.dumps({"raw_number": SECRET, "as_of": "x"}),
        ]:
            status, rows = self.invoke(["check"], text)
            self.assertEqual(status, 0)
            self.assertEqual(rows[0]["category"], "INVALID_INPUT")
        self.assertEqual(redacted({"raw_number": SECRET, "mode": []})["reason"], "BAD_RECORD")

    def test_X2_redact_valid_and_nonstandard(self):
        for fields in ({}, {"mode": SECRET}, {"route": SECRET}, {"scope": SECRET}):
            status, rows = self.invoke(["check"], json.dumps({"raw_number": SECRET, **fields}))
            self.assertEqual(status, 0)
            self.assertEqual(len(rows), 1)

    def test_X2_csv_whitespace_and_multiline(self):
        raw = "00" + SECRET
        cells = list(
            records(StringIO("raw_number,mode\n" + raw + ',idd\n" ' + raw + '\n",idd\n'), "csv")
        )
        self.assertTrue(cells[0]["raw_number"] == raw)
        self.assertTrue(cells[1]["raw_number"] == " " + raw + "\n")
        self.assertEqual(redacted(cells[1])["reason"], "BAD_SYNTAX")

    def test_X2_bad_csv(self):
        for data in ("raw_number,raw_number\n", SECRET + "\n", 'raw_number\n"' + SECRET):
            status, _ = self.invoke(["batch", "--format", "csv"], data)
            self.assertEqual(status, 2)

    def test_X2_batch_bad_row_does_not_shift_ids(self):
        _, rows = self.invoke(["batch"], '{}\n\n{"raw_number":"123"}\n')
        self.assertEqual([r["record"] for r in rows], [1, 2, 3])
        self.assertEqual(rows[-1]["decision"], "REVIEW")

    def test_X2_reject_argv_safely(self):
        proc = subprocess.run(
            [sys.executable, "-m", "sms_preflight", "check", SECRET],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn(SECRET, proc.stderr + proc.stdout)

    def test_X2_all_entrypoints_offline(self):
        with patch("socket.socket", side_effect=AssertionError("Network access")):
            for command in ["check", "batch", "risk", "cost", "demo", "evaluate"]:
                status, rows = self.invoke([command], json.dumps({"raw_number": SECRET}))
                self.assertEqual(status, 0)
                self.assertTrue(rows)
