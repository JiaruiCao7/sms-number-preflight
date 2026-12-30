# Can we reproduce the same decision after an update?

If a request passed yesterday and goes to review today, I’d check the dates before looking at the number. The input can stay exactly the same while a block comes into use, the library changes or our review window expires. The report records `as_of`, `snapshot`, `rules` and `library` so we can tell those explanations apart.

## What was inspected

The review on 2026-12-29 covered two related implementations. The [policy](../sms_preflight/policy.json) pairs Google [v9.0.46](https://github.com/google/libphonenumber/blob/v9.0.46/release_notes.txt) dated 2026-12-16 with the third-party [Python port 9.0.46](https://pypi.org/project/phonenumbers/9.0.46/) published 2026-12-21. Google’s release updated carrier data for calling code `60`. Both implementations draw on the same metadata, so agreement between them gives us no independent evidence about a subscriber.

| Operation | What to audit | Interpretation |
|---|---|---|
| Parse | [Java utility](https://github.com/google/libphonenumber/blob/v9.0.46/java/libphonenumber/src/com/google/i18n/phonenumbers/PhoneNumberUtil.java) lines 3170, 3287. Python `phonenumbers/phonenumberutil.py` lines 2613, 2774, 2895 | The parser can skip characters and change prefixes. Check the entire string against the declared ASCII format, then compare the digits before and after parsing. |
| Length | Same Java file lines 2600, 2735. Python lines 2348, 2465 | `isPossibleNumber` can accept a length that only works locally. This project requires `IS_POSSIBLE` from the detailed length check. |
| Range and type | Java lines 2253, 2373. Python lines 2035, 2102. [Metadata XML](https://github.com/google/libphonenumber/blob/v9.0.46/resources/PhoneNumberMetadata.xml) and `phonenumbers/data/region_{CN,MY,HK,US,CA,PR,IT}.py` | The pattern gives us a type estimate. Fixed and mobile numbers can share a pattern, and the metadata may lag behind a new allocation. |
| Carrier | [Java mapper](https://github.com/google/libphonenumber/blob/v9.0.46/java/carrier/src/com/google/i18n/phonenumbers/PhoneNumberToCarrierMapper.java) lines 89, 107. Python `phonenumbers/carrier.py` lines 53, 82, 111 | A prefix label can be missing or reflect a corporate name. The safe-display method suppresses labels where numbers can be ported. The report keeps the prefix label separate from the current provider. |
| Edge tests | [Java tests](https://github.com/google/libphonenumber/blob/v9.0.46/java/libphonenumber/test/com/google/i18n/phonenumbers/PhoneNumberUtilTest.java) lines 1247, 1395, 2187, 2301, 2338, 2967. Python `tests/phonenumberutiltest.py` lines 1180, 1329, 2041, 2131, 2167, 2772 and `tests/carriertest.py` lines 75–110 | These tests cover normalisation, possible and valid numbers, leading zeros and portability. Some use synthetic metadata, so this project also tests the installed package. |

The Python line numbers refer to the source distribution. [requirements.lock](../requirements.lock) lists the SHA-256 hashes for both the source archive and the wheel. During the initial review, `python testwrapper.py` passed 320 tests on Python 3.12.16 in the extracted source directory. The Java review covered the source files only. This repository includes no upstream source or raw block tables.

## Refresh, compare and roll back

1. **Keep a copy of the starting point.** Record the commit and save its redacted demo output. Use a new branch and an isolated environment. Check the [ITU Operational Bulletins](https://www.itu.int/epublications/en/publication/ob-1354), local changes, OFCA issue date, NPA activation reports and vendor route terms. Record scope, publication date, effective date and possible conflicts in [the register](evidence.md).
2. **Update the dependency and the policy together.** Compare the upstream and Python releases. Pin the exact version in `pyproject.toml` and `requirements.lock` and verify the hashes against PyPI. Update the policy version, metadata version and dates after reviewing the evidence. The 30-day interval is a project choice. A block’s `from` date tells you when this snapshot starts using it. The block may have been in service earlier.
3. **Replay the same inputs.** Add cases for new activations, releases, reservations, conflicting sources, previously recognised ranges that no longer match and changes of carrier. If the only change is the current carrier, the decision should stay the same.
4. **Explain each change.** Install the candidate package and run the commands below. Compare the decisions, reasons, carrier labels, types and regions. Check every new rejection and make sure the handoff still matches the original input exactly. Update the expected output only once you can explain the differences. Commit the lock file, policy, tests, evidence and reviewed output together.

```bash
python -m sms_preflight demo > candidate.jsonl
git diff --no-index -- examples/demo.jsonl candidate.jsonl
python -m unittest discover -s tests -v
python -m sms_preflight evaluate
```

A difference in the saved replay will fail the regression test until you update the fixture. `demo` and `evaluate` use the snapshot date for ordinary examples. `check` and `batch` use the current UTC date. If the library version differs or the date falls outside the review window, requests that need that metadata go to review. A format error or a breach of the international length limit can still be clear earlier in the process.

If you change the examples or rules, [regenerate the dashboard](dashboard.md#privacy-and-reproducibility) as well. CI compares the saved HTML with a fresh export.

**To roll back**, install the last reviewed commit with its matching dependency lock in a clean environment. Rerun the replay and unit tests. Check that the previous evidence still applies today before switching back. If it has expired, hold the affected requests and investigate. Keep the real clock and the original checks in place.

## Rights and data

- Original implementation and prose are distributed under [MIT](../LICENSE). No licence is granted here for upstream publications, company branding, network data or customer traffic.
- The Python runtime dependency is installed separately under [Apache-2.0](https://pypi.org/project/phonenumbers/9.0.46/). Google [source](https://github.com/google/libphonenumber/blob/v9.0.46/LICENSE) and [metadata file header](https://github.com/google/libphonenumber/blob/v9.0.46/resources/PhoneNumberMetadata.xml) indicate Apache-2.0. Preserve applicable licences, attribution, change notices and any required notices if redistributing those works.
- [OFCA](https://www.ofca.gov.hk/en/important_notices/index.html) is the source for the selected HK prefix facts. Its notice permits attributed non-commercial reproduction of its own materials and generally requires prior written consent for commercial distribution or republication. Third-party content has separate terms. Check permissions before reusing source materials.
- [ITU](https://www.itu.int/home/Copyright/) and [NANPA](https://www.nanpa.com/privacy_policy) retain rights. No blanket open redistribution licence was verified for regulator or provider tables. This repository links to sources and implements narrow factual checks and original synthetic tests. It ships no copied plans, assignment databases, API payloads, tarballs or credentials. Clear additional imports and redistribution separately.

## Operational limits

Use the CLI locally with trusted, bounded files. Enforce size limits before accepting requests through a service. Store numbers as text when you first collect them. If a spreadsheet drops a leading zero, the engine can’t recover the original string.

Keep raw input out of shell history, logs and debug traces. Use the redacted `report` and never serialise `handoff` or the entire decision. Even a small aggregate can identify someone. Collect only what you need, limit access and retention, and keep identifiable results private.

The optional provider adapter receives the raw string. The demo returns a fixed label without making a call. Before connecting a real service, obtain separate authorisation for the transfer and check its coverage, data age, privacy terms, error handling, latency and price. Keep credentials outside the repository. A preflight pass leaves identity, consent, sender registration, content, charges and eventual delivery to their own checks.
