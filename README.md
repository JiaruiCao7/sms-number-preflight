# SMS Number Preflight

[![Offline checks](https://github.com/JiaruiCao7/sms-number-preflight/actions/workflows/ci.yml/badge.svg)](https://github.com/JiaruiCao7/sms-number-preflight/actions/workflows/ci.yml)

**If a customer submits `+8525470XXXX` and we reject it, what exactly are we asking them to change?**

I’d start with the `+`. If our API only accepts digits, I’d ask the customer to resubmit. But if we agreed to accept the `+` and then chose a route that can’t take it, I’d check our route first.

Either way, the customer gave us exactly the same number.

I built this tool to see which problems we could catch before passing an international A2P SMS request to a supplier. It checks the number **exactly as submitted** and suggests a next step. The built-in checks run offline. They never edit the number, send an SMS, contact a carrier or charge anyone.

[Try the dashboard](examples/dashboard.html) · [Walk through a batch](docs/dashboard.md) · [中文说明](docs/guide.zh-CN.md) · [Check the sources](docs/evidence.md) · [Reproduce the results](docs/measurement.md)

## Try the same number three ways

On GitHub, open [dashboard.html](examples/dashboard.html), choose **Download raw file** and open the saved file in your browser. You can run the examples without installing Python.

In **Number check**, choose **Plus under plus**. Leave the number alone. Change just one setting at a time.

| Input contract | Downstream route | Result | What I’d do next |
|---|---|---|---|
| Plus format | Sandbox | `ALLOW / UNCHANGED` | Keep the `+` and the zero in `5470`. Both belong in this submission. |
| Digits only | Sandbox | `REJECT / BAD_SYNTAX` | Ask the customer to resubmit in the agreed format. |
| Plus format | Digits only | `REJECT / ROUTE_FORMAT` | Check whether another route accepts the original input. |

Use **Restore case** before the last row. The four `X` characters hide the last four digits. A literal `X` will fail the format check.

Now choose **Expired**. I wouldn’t reject a customer’s number just because our own records are out of date. The engine returns `REVIEW` and holds the request until we can check the evidence it needs.

## Try it in two minutes

Use Python 3.10 or later for the command line, the local dashboard or the Python API.

```bash
git clone https://github.com/JiaruiCao7/sms-number-preflight.git
cd sms-number-preflight
python -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock
python -m pip install --no-deps .
python -m sms_preflight demo
python -m unittest discover -s tests -v
```

On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1`.

Compare the demo output with [the 25 redacted cases](examples/demo.jsonl). You should see **14 passes, 6 reviews and 5 rejections**. For each pass, `same_input` tells you whether the engine handed back the very same string object. The demo builds synthetic numbers in memory. Never send messages to them. A generated number could still belong to someone.

### Start the dashboard

```bash
python -m sms_preflight dashboard
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/) on the same computer. For a new request, choose **Number check → Local input**. For a file, use **Batch check → Run locally**. The local service returns a redacted report. Keep it on loopback and press **Ctrl+C** in the terminal to stop it.

The overview starts with simulated traffic. Choose **Batch check → Open 25 test cases** to count each example once. Click a decision and then a reason to find the affected rows. The [dashboard guide](docs/dashboard.md) explains which panels use your batch.

### A few more cases to try

| Masked input or scenario | Mode and route | Decision | Reason |
|---|---|---|---|
| `008525470XXXX` | `idd` from CN / `sandbox` | ALLOW | UNCHANGED |
| `0085205470XXXX` | `idd` from CN / `sandbox` | REJECT | HK_EXTRA_ZERO |
| `+8523120XXXX` | `plus` / `sandbox` | ALLOW | UNCHANGED |
| `+8523120XXXX` | `plus` / `plus-hk` | REJECT | HK_FIXED_ROUTE |
| Mobile number with a different simulated current provider | `digits` / `sandbox` | ALLOW | UNCHANGED |
| Subscriber check after the policy expires | `digits` / `sandbox` | REVIEW | STALE_SNAPSHOT |

Look at the position of the zero in the first two rows. In `5470` it’s part of the local number. In the second row there’s an extra zero between `852` and the eight subscriber digits. The tool flags it and leaves the correction to the customer.

The demo replays the policy on **2026-12-29**, except for the expiry case. New checks use the current UTC date. This snapshot covers **2026-12-29 to 2027-01-28 inclusive**. I chose that review window for this project. If you see `STALE_SNAPSHOT`, follow the [refresh procedure](docs/maintenance.md).

## Use the CLI

```bash
sms-preflight check < examples/single.json
sms-preflight batch --format csv < examples/input.csv
sms-preflight batch --format jsonl < examples/input.jsonl
sms-preflight evaluate
sms-preflight risk
sms-preflight cost
```

You can substitute `python -m sms_preflight` for `sms-preflight`. In PowerShell, use `Get-Content examples/input.csv | sms-preflight batch --format csv`.

Pass one JSON object to `check`. For `batch`, use UTF-8 CSV with a header or one JSON object per line. Keep phone numbers as text from the start. A spreadsheet may already have dropped a plus sign or a leading zero by the time you export the file. The [input examples](examples) include incomplete and masked strings so you can try the error paths. Use `demo` to see passing examples.

| Field | What to supply |
|---|---|
| `raw_number` | The original string. The engine won’t trim spaces, normalise characters, convert numbers to text or strip punctuation or extensions. |
| `mode` | `digits` (default), `plus`, `idd` or `national` |
| `origin` | Required for `idd`. The example uses `00` for CN, MY and IT, and `011` for US, CA and PR. |
| `region` | Required for `national`. Use an uppercase region code from the [policy](sms_preflight/policy.json). |
| `scope` | Defaults to `subscriber`. Other services need a separate review. |
| `route` | `sandbox` (default), `digits-only` or `plus-hk`. An unknown route needs review. |

`digits` takes the calling code followed by the national significant number, all in ASCII digits. `plus` adds one leading `+`. `idd` uses the international access prefix for the declared origin instead. `national` expects the full domestic form in digits. The engine parses a copy and checks that the digits still match the declared format.

The sandbox accepts all four modes. `digits-only` accepts just `digits`. `plus-hk` requires `plus` and restricts Hong Kong fixed lines when the block and number type agree. These are example routes. In an integration, let trusted code choose the route, scope and clock. An uploaded row shouldn’t control production routing.

Try `{"raw_number":"0060","mode":"idd"}`. We need the dialling origin to interpret the prefix. Here’s the relevant part of the report.

```json
{"decision":"REVIEW","category":"INSUFFICIENT_EVIDENCE","reason":"ORIGIN_REQUIRED","target":"REQUEST"}
```

Each redacted JSON result includes the rule and library versions, evidence IDs, individual checks and a next step. Batch results also include `record`, starting at 1. Use it to find the row in the original file.

A malformed JSON row, duplicate JSON key or missing CSV field gives `BAD_RECORD`. A broken CSV stream or invalid header exits with code 2. Discard partial output in that case. A completed `REJECT` or `REVIEW` is a normal result. Keep recipient numbers out of command arguments, logs and issue reports.

## Integrate locally

```python
from sms_preflight import check

def inspect_recipient(raw_number: str):
    result = check(raw_number, mode="digits", route="digits-only")
    if result.report["decision"] == "ALLOW":
        assert result.handoff is raw_number
    else:
        assert result.handoff is None
    return result.report
```

Use `report` for the audit trail. `handoff` can contain the original number, so never serialise the whole result. For a trusted replay, Python also accepts `as_of` and `policy`. `load_policy()` returns a fresh copy. An optional `ProviderLookup` can add a current provider label without changing the decision. The default installation makes no lookup.

| Decision and category | What to do |
|---|---|
| ALLOW / PREFLIGHT_PASSED | Keep the original string. Check consent, sender, content, destination and product rules separately. |
| REJECT / INVALID_INPUT | Ask for a fresh submission in the agreed format. |
| REJECT / NUMBER_PLAN_CONFLICT | Point out the specific conflict with the numbering plan. |
| REJECT / ROUTE_UNSUPPORTED | Look for a compatible route or ask for a new submission. |
| REVIEW / INSUFFICIENT_EVIDENCE | Check the missing context, service scope, dates or conflicting sources before proceeding. |

Look at `layers` if you need to explain a decision. A range can match the numbering plan while the current provider, activation, SMS capability and delivery all remain `UNKNOWN`. A pass tells you only that the request cleared these checks.

## What did the extra checks catch?

Run `sms-preflight evaluate` to compare the three methods on [17 hand-labelled cases](sms_preflight/scenarios.py). Parsing and checking the number range caught three of the nine requests that should have failed. Four more broke the input format. The remaining two needed route information. The full check caught all nine, passed five and held three for review.

These cases exercise specific rules. I can’t use them to estimate how often we’d block a request that should have gone through.

There’s a similar catch with delivery rates. In **Delivery & cost**, move **Failures withheld** from 0 to 10. The rate per submission rises from 80% to 88.9% on screen. **How many more messages got a delivery confirmation?** We still have 80, exactly where we started. With supplier receipts alone, we also can’t tell who entered a verification code.

The [measurement notes](docs/measurement.md) show the arithmetic, the assumptions behind the charges and how I’d test the rules alongside existing traffic.

## Scope and files

- The [engine](sms_preflight/engine.py) and [policy](sms_preflight/policy.json) cover mainland China, Malaysia, Hong Kong, Italy and four area codes under `+1` in the US, Canada and Puerto Rico. The policy lists just three Hong Kong prefixes. It doesn’t check every exchange or individual assignment.
- The [batch risk](sms_preflight/risk.py) and [delivery and cost](sms_preflight/funnel.py) examples use [synthetic inputs](sms_preflight/experiment.json). Neither changes a recipient’s decision.
- The [dashboard](sms_preflight/dashboard.py) uses the same engine as the CLI. [CI](.github/workflows/ci.yml) runs the [tests](tests) and checks the [portable HTML](examples/dashboard.html) against a fresh export from the [interface](sms_preflight/ui).
- The [evidence register](docs/evidence.md) links each rule to its sources and limits. There’s no live database of number portability, activation, SIM status, consent, ownership or delivery.

[MIT](LICENSE) covers the original work in this repository. External materials keep their own terms. See the [third-party notices](docs/maintenance.md#rights-and-data).
