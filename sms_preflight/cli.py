"""Read from standard input and emit redacted JSON. No raw command-line values."""

from __future__ import annotations

import argparse
import csv
import json
import sys

from .engine import check
from .scenarios import demo, evaluate

FIELDS = {"raw_number", "mode", "route", "origin", "region", "scope"}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid arguments. Use --help. Pass records only on standard input.\n")


def _unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate fields")
    return obj


def _json_record(line):
    try:
        return json.loads(line, object_pairs_hook=_unique_object)
    except (ValueError, RecursionError):
        return None


def records(stream, fmt):
    if fmt == "jsonl":
        for line in stream:
            yield _json_record(line)
        return
    reader = csv.reader(stream, strict=True)
    header = next(reader, [])
    if (
        "raw_number" not in header
        or not set(header) <= FIELDS
        or len(header) != len(set(header))
    ):
        raise ValueError("Invalid CSV header")
    for row in reader:
        if len(row) != len(header):
            yield None
            continue
        yield {k: v for k, v in zip(header, row) if k == "raw_number" or v != ""}


def redacted(row):
    if (
        isinstance(row, dict)
        and "raw_number" in row
        and set(row) <= FIELDS
        and all(isinstance(v, str) for k, v in row.items() if k != "raw_number")
    ):
        return check(**row).report
    report = check(None).report
    report.update(
        reason="BAD_RECORD", next_step="Supply one object with the documented fields."
    )
    return report


def emit(obj):
    print(json.dumps(obj, ensure_ascii=True, separators=(",", ":")))


def main(argv=None):
    parser = Parser(prog="sms-preflight", description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="Read one JSON object on stdin")
    batch = sub.add_parser("batch", help="Read JSONL or CSV on stdin")
    batch.add_argument("--format", choices=["csv", "jsonl"], default="jsonl")
    sub.add_parser("demo", help="Replay the fixed-date masked scenarios")
    sub.add_parser("evaluate", help="Compare three gates on contract labels")
    sub.add_parser("risk", help="Compare two synthetic batches")
    sub.add_parser("cost", help="Replay synthetic receipts and pricing")
    dash = sub.add_parser("dashboard", help="Open the local dashboard or export a static demo")
    dash.add_argument("--port", type=int, default=8765, help="Loopback port (default 8765)")
    dash.add_argument(
        "--export", action="store_true", help="Write the synthetic HTML demo to stdout"
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            emit(redacted(_json_record(sys.stdin.read())))
        elif args.command == "batch":
            for index, row in enumerate(records(sys.stdin, args.format), 1):
                emit({"record": index, **redacted(row)})
        elif args.command == "demo":
            for item in demo():
                emit(item)
        elif args.command == "dashboard":
            from .dashboard import page, serve

            if args.export:
                sys.stdout.buffer.write(page(live=False))
            elif 1 <= args.port <= 65535:
                try:
                    serve(args.port)
                except OSError:
                    print(
                        "Cannot serve the local dashboard. Try another --port.", file=sys.stderr
                    )
                    return 2
            else:
                parser.error("Invalid port")
        elif args.command == "evaluate":
            emit(evaluate())
        elif args.command == "risk":
            from .risk import example

            emit(example())
        elif args.command == "cost":
            from .funnel import example

            emit(example())
    except (csv.Error, UnicodeError, ValueError, OSError):
        print(
            "Input/output error. Discard partial output and check the file structure.",
            file=sys.stderr,
        )
        return 2
    return 0
