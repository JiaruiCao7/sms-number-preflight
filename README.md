# SMS Number Preflight

[![Offline checks](https://github.com/JiaruiCao7/sms-number-preflight/actions/workflows/ci.yml/badge.svg)](https://github.com/JiaruiCao7/sms-number-preflight/actions/workflows/ci.yml)

**Can this A2P SMS recipient request go to this route exactly as submitted?**

A Hong Kong mobile number can contain a zero. A plus sign can be required on one interface and forbidden on another. A well-formed fixed-line number can fail a specific SMS route. Each case calls for a different response to the customer.

The Python library, CLI and bilingual dashboard explain each decision and preserve the original input. Checks run offline. The project never sends a message, probes a handset, queries a live network or bills a customer.

**[Try the offline dashboard](examples/dashboard.html)** · [Dashboard guide](docs/dashboard.md)

On GitHub, choose **Download raw file** on the linked file, then open `dashboard.html` locally in a modern browser. No installation is needed for the synthetic demo. In **Number check**, switch **Plus under plus** to **Digits only** and watch the reason change. To process your own input locally, install the Python package below.

[中文设计说明](docs/guide.zh-CN.md) · [Rule evidence](docs/evidence.md) · [Evaluation and costs](docs/measurement.md) · [Metadata and rollback](docs/maintenance.md)

## Try it in two minutes

Use Python 3.10 or later. Run from the repository root.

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

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1`. For redirected input use `Get-Content examples/input.csv | sms-preflight batch --format csv`. Use UTF-8 input and preserve text columns when exporting CSV. The demo generates synthetic test strings in memory. Never send them, as a generated string could coincide with a subscriber.

### Start the dashboard

```bash
python -m sms_preflight dashboard
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/) on the same machine. Stop with **Ctrl+C**. Choose **Run check** for one original string or **Batch check → Run locally** for CSV or JSONL. The local service returns a redacted report. It binds only to loopback. Keep it off public networks.

The overview starts with **simulated traffic**. Choose **Batch check → Open 25 test cases** to count each case once. Click a decision, then a reason, to see which records need correction or route review. In **Delivery & cost**, move the slider to see why a higher submitted delivery rate can coexist with exactly 80 confirmed deliveries.

### What the demo checks

Each row below represents a separate request. `X` hides digits in this table. `demo` uses a fixed replay date of 2026-12-29 and compares the actual input with the in-memory handoff.

| Input shown masked | Declared mode and route | Decision | Reason |
|---|---|---|---|
| `+8525470XXXX` | digits / sandbox | REJECT | BAD_SYNTAX |
| Same input | plus / sandbox | ALLOW | UNCHANGED |
| Same input | plus / digits-only | REJECT | ROUTE_FORMAT |
| `008525470XXXX` | idd from CN / sandbox | ALLOW | UNCHANGED |
| `0085205470XXXX` | idd from CN / sandbox | REJECT | HK_EXTRA_ZERO |
| `+8523120XXXX` | plus / sandbox | ALLOW | UNCHANGED |
| Same input | plus / plus-hk | REJECT | HK_FIXED_ROUTE |
| Mobile example with a different simulated current provider | digits / sandbox | ALLOW | UNCHANGED |
| Normal subscriber after the policy window | digits / sandbox | REVIEW | STALE_SNAPSHOT |

See [all 25 redacted scenarios](examples/demo.jsonl). A live check uses UTC and the bundled snapshot, valid for this experiment from **2026-12-29 through 2027-01-28** inclusive. After that, checks needing metadata defer until an audited update. This review deadline is an engineering choice. See the [refresh procedure](docs/maintenance.md).

## Use the CLI

```bash
sms-preflight check < examples/single.json
sms-preflight batch --format csv < examples/input.csv
sms-preflight batch --format jsonl < examples/input.jsonl
sms-preflight evaluate
sms-preflight risk
sms-preflight cost
```

`python -m sms_preflight` is equivalent to `sms-preflight`. One JSON object goes to `check`. A CSV with a header or one JSON object per line goes to `batch`. Output is redacted JSON, one object per record. Input examples intentionally include incomplete or masked strings to exercise failure paths. Literal `X` fails the interface. Use `demo` for positive paths.

| Field | Contract |
|---|---|
| `raw_number` | Required string, no trimming, Unicode normalization, punctuation, extension or implicit numeric conversion |
| `mode` | `digits` by default, or `plus`, `idd`, `national` |
| `origin` | Required for `idd`. Reviewed access prefixes are `00` for CN, MY and IT, `011` for US, CA and PR |
| `region` | Required for `national`. Use an uppercase reviewed region. The profile expects the complete domestic digit presentation |
| `scope` | Defaults to `subscriber`. Other scopes go to the special-service review queue |
| `route` | Defaults to `sandbox`. Also `digits-only` or `plus-hk`. Unknown profiles defer |

`digits` expects ASCII calling code + national significant number. `plus` requires one leading `+`. `idd` requires the declared origin's access prefix instead. `national` compares digits against the library's domestic display on a copy. None of these modes rewrites the handoff. Context is explicit. Origin and default region apply only in their respective modes.

The sandbox accepts all four presentations. The digits-only example accepts one. The plus-only example adds a Hong Kong fixed-line restriction. These are **teaching profiles**. A trusted integration should set the profile, scope and clock itself. Never let an untrusted row select a production route. The CLI is an offline scenario player.

For example, `{"raw_number":"0060","mode":"idd"}` produces the following projection. The full record also includes versions, evidence IDs, layers and a customer action.

```json
{"decision":"REVIEW","category":"INSUFFICIENT_EVIDENCE","reason":"ORIGIN_REQUIRED","target":"REQUEST"}
```

Batch results use a 1-based `record` ordinal. Missing columns, duplicate JSON keys and malformed JSON rows fail as `BAD_RECORD`. A broken CSV stream or header exits with code 2. Discard partial output on a stream failure. A processed REJECT or REVIEW is data and exits normally. No phone numbers belong in command arguments, logs or issue reports.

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

Use only `report` for audit output. `handoff` is private delivery data. Do not serialize the entire object. `as_of` and `policy` are Python-only controls for trusted replay. `load_policy()` returns a fresh copy. An optional `ProviderLookup` can add a provider label without changing the decision. No adapter is installed by default.

| Decision | Meaning and next action |
|---|---|
| ALLOW / PREFLIGHT_PASSED | The scoped checks passed. Preserve the input and separately enforce consent, sender, content, destination and product policies |
| REJECT / INVALID_INPUT | The declared interface failed. Request a fresh submission |
| REJECT / NUMBER_PLAN_CONFLICT | The submitted structure conflicts with a scoped rule. Return the specific issue |
| REJECT / ROUTE_UNSUPPORTED | This route cannot take the unchanged request. Choose a compatible route or request resubmission |
| REVIEW / INSUFFICIENT_EVIDENCE | Resolve missing context, unsupported scope, stale evidence or conflicting sources before proceeding |

`layers` separates interface, parser round trip, possible length, library match, structural check, plan region, area status, block evidence, number type, allocation label, current provider, parent, settlement, activation, SMS capability, route and delivery. Unknown facts remain `UNKNOWN`. A preflight pass makes no promise of delivery or ownership.

## What the experiment can measure

On the 17 hand-labelled [contract cases](sms_preflight/scenarios.py), the library-only gate missed six of nine expected rejections. The rule engine caught nine, passed five and deferred three. These cases exercise known rules. They provide no estimate of production accuracy, cost savings or fraud.

The risk example compares 2/4 with 200/400 in the same cohort. The cost example shows how 80 confirmed deliveries can turn into an apparent increase from 80% to 88.89% by changing the denominator. With only carrier receipts, OTP entry and verification stay unknown.

## Scope and files

- [Engine](sms_preflight/engine.py) and [policy](sms_preflight/policy.json) cover CN, MY, HK, IT and four reviewed NANP areas in US, CA and PR. Other areas defer. The three HK block examples are deliberately sparse.
- [Batch risk](sms_preflight/risk.py) and [funnel and charges](sms_preflight/funnel.py) use [synthetic parameters](sms_preflight/experiment.json). They have no path into recipient decisions.
- [Dashboard](sms_preflight/dashboard.py) assembles the [interface](sms_preflight/ui) and synthetic replay from the same engine used by the CLI. The [portable HTML](examples/dashboard.html) is regenerated and compared in CI.
- [Tests](tests), [CLI examples](examples) and [CI](.github/workflows/ci.yml) support independent replay.
- [Evidence](docs/evidence.md) records the sources and uncertainties. This project has no live portability, activation, current assignment, SIM, consent or recipient-level delivery database.

[MIT](LICENSE) covers original project work. External materials retain their own terms. See [third-party notices](docs/maintenance.md#rights-and-data).
