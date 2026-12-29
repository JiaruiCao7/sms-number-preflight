# Reproduce and update a decision

## What was inspected

Review date 2026-12-29. The [policy](../sms_preflight/policy.json) pairs Google [v9.0.46](https://github.com/google/libphonenumber/blob/v9.0.46/release_notes.txt) dated 2026-12-16 with the third-party [Python port 9.0.46](https://pypi.org/project/phonenumbers/9.0.46/) published 2026-12-21. This Google release included a carrier-data update for 60. The two projects are related implementations. Agreement between them cannot independently establish a subscriber fact.

| Operation | What to audit | Interpretation |
|---|---|---|
| Parse | [Java utility](https://github.com/google/libphonenumber/blob/v9.0.46/java/libphonenumber/src/com/google/i18n/phonenumbers/PhoneNumberUtil.java) lines 3170, 3287. Python `phonenumbers/phonenumberutil.py` lines 2613, 2774, 2895 | Lenient extraction and prefix handling. Guard with a complete ASCII check and compare a round trip before trusting parsed facts |
| Length | Same Java file lines 2600, 2735. Python lines 2348, 2465 | `isPossibleNumber` may accept local-only length. This gate requires the detailed result `IS_POSSIBLE` before passing |
| Range and type | Java lines 2253, 2373. Python lines 2035, 2102. [Metadata XML](https://github.com/google/libphonenumber/blob/v9.0.46/resources/PhoneNumberMetadata.xml) and `phonenumbers/data/region_{CN,MY,HK,US,CA,PR,IT}.py` | A supported pattern and a type estimate. Some countries share fixed and mobile patterns. Pattern failure may reflect lag |
| Carrier | [Java mapper](https://github.com/google/libphonenumber/blob/v9.0.46/java/carrier/src/com/google/i18n/phonenumbers/PhoneNumberToCarrierMapper.java) lines 89, 107. Python `phonenumbers/carrier.py` lines 53, 82, 111 | A prefix label can be missing or affected by corporate naming. The safe-display method suppresses labels in portable regions. The report labels prefix data separately |
| Edge tests | [Java tests](https://github.com/google/libphonenumber/blob/v9.0.46/java/libphonenumber/test/com/google/i18n/phonenumbers/PhoneNumberUtilTest.java) lines 1247, 1395, 2187, 2301, 2338, 2967. Python `tests/phonenumberutiltest.py` lines 1180, 1329, 2041, 2131, 2167, 2772 and `tests/carriertest.py` lines 75–110 | Tests exercise normalization, possible vs valid, leading zero and portability behavior. Some tests substitute synthetic metadata. The project also exercises the installed production package |

The Python line references are for the source distribution, whose SHA-256 is in [requirements.lock](../requirements.lock) along with the wheel hash. During the initial review, `python testwrapper.py` in the extracted source distribution passed 320 tests on Python 3.12.16. The Java files were inspected, not executed. No upstream source or raw block table is bundled here.

## Refresh, compare and roll back

1. Record the deployed commit and archive its redacted demo output. Work on a new branch in an isolated environment. Check the [ITU Operational Bulletins](https://www.itu.int/epublications/en/publication/ob-1354), local changes, OFCA issue date, NPA activation reports and vendor route terms. Record scope, publication date, effective date and possible conflicts in [the register](evidence.md).
2. Check upstream and port releases. Update the exact package pin in `pyproject.toml` and `requirements.lock`, verify hashes against PyPI, then change the policy's metadata version and dates together. Do not extend the deadline on date alone. The local 30-day review interval is deliberately short. The block `from` field represents the earliest date of applicability **in this snapshot**, never an assertion about first-ever service.
3. Keep the same synthetic cases for comparison. Add tests for entries becoming active, releases, reservations, contradictory sources, newly unrecognized input and carrier changes. A change in the current carrier alone must leave the decision unchanged.
4. After reinstalling the candidate package, run the commands below. Review changed decisions, reasons, range labels, types and region fields. Investigate every new rejection or silent change to a handoff. Update the expected file only after explaining the differences. Commit lock, policy, test, evidence and reviewed output together.

```bash
python -m sms_preflight demo > candidate.jsonl
git diff --no-index -- examples/demo.jsonl candidate.jsonl
python -m unittest discover -s tests -v
python -m sms_preflight evaluate
```

The golden test intentionally fails until an approved change is reflected in the fixture. `demo` and `evaluate` replay the policy snapshot date for reproducibility. Live `check` and `batch` use UTC. A mismatched library version or out-of-window snapshot defers metadata-dependent checks. Basic invalid input and the international ceiling can be decided earlier.

For rollback, install the last reviewed commit in a separate clean environment, including its matching dependency lock, and rerun the golden and unit tests. Switch the deployment back only if its evidence still applies. Otherwise hold affected requests and investigate. Do not fake a current clock or silently relax checks. A rollback can restore code without resurrecting expired evidence.

## Rights and data

- Original implementation and prose are distributed under [MIT](../LICENSE). No license is granted here for upstream publications, company branding, network data or customer traffic.
- The Python runtime dependency is installed separately under [Apache-2.0](https://pypi.org/project/phonenumbers/9.0.46/). Google [source](https://github.com/google/libphonenumber/blob/v9.0.46/LICENSE) and [metadata file header](https://github.com/google/libphonenumber/blob/v9.0.46/resources/PhoneNumberMetadata.xml) indicate Apache-2.0. Preserve applicable licenses, attribution, change notices and any required notices if redistributing those works.
- [OFCA](https://www.ofca.gov.hk/en/important_notices/index.html) is the source for the selected HK prefix facts. Its notice permits attributed noncommercial reproduction of its own materials and generally requires prior written consent for commercial distribution or republication. Third-party content has separate terms. Check permissions before reusing source materials.
- [ITU](https://www.itu.int/home/Copyright/) and [NANPA](https://www.nanpa.com/privacy_policy) retain rights. No blanket open redistribution license was verified for regulator or provider tables. This repository links to sources and implements narrow factual checks and original synthetic tests. It ships no copied plans, assignment databases, API payloads, tarballs or credentials. Clear additional imports and redistribution separately.

## Operational limits

The CLI is for local trusted use with bounded files. Validate input size before exposing a service. CSV tools and spreadsheets may silently coerce numbers, strip a plus or lose zeros. Use text fields at the point of collection. Never log an entire decision object, serialize `handoff`, put raw strings in shell history or copy sensitive input into debug traces. Scheme-specific metadata can still be sensitive in small cohorts. Minimize collection, restrict access and retention, and do not publish identifiable aggregates.

The optional provider adapter can see the raw string. The built-in demonstration adapter returns a constant and makes no calls. Authorize any real data transfer separately, keep credentials outside the repository and review coverage, data age, privacy, failures, latency and price. This gate cannot approve consent, identity, sender registration, content, a tariff or a future delivery.
