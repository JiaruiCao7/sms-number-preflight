# Measuring value without changing delivery

Start with the data that a delivery platform can observe. The API can record an original recipient request, submission and acceptance. A supplier may later report a delivery outcome. Code entry occurs in an application. A carrier receipt cannot reveal whether the recipient typed the code, whether it was correct or whether the customer completed a transaction.

## Keep the denominators visible

Use `sms-preflight cost` for a deterministic synthetic replay. All numbers in the replay are counts or illustrative credits.

| Metric | Numerator | Denominator | Unit and interpretation |
|---|---|---|---|
| Delivered per 100 original | Confirmed delivered original requests | All original recipient requests | Higher is generally useful, but affected by traffic mix |
| Delivered per 100 submitted | Same confirmed count | Unique originals submitted at least once | Conditional delivery. Easier to inflate by excluding recipients |
| Conclusive receipt coverage | Confirmed + conclusive failed | Unique originals accepted at least once | Percent with conclusive outcomes. Monitor alongside missing receipts |
| Entry per 100 issued | OTP requests with at least one recorded entry | Unique issued OTP requests | Example customer-side metric. Higher suggests fewer abandoned entries under comparable conditions |
| Verified per 100 issued | OTP requests with a successful verification | Unique issued OTP requests | Separate example measuring successful checks |
| Entry per 100 delivered OTP | Delivered OTP requests with an entry | Delivered OTP requests | Conditional on confirmation. Missing DLRs change the cohort |

`input_rate` denotes the business term for OTP backfill. The specific attribution window, entry vs successful check, resend unit and denominator require a customer definition. It stays `UNKNOWN` even when multiple candidate rates can be computed. Keep issued/entered/verified flags only when those events were actually instrumented. A known issued cohort may be provided without entry or verification. An unknown cohort must not be interpreted as zero demand. Missing feedback differs from an observed false. A candidate rate with incomplete event coverage stays unknown. Empty delivery denominators yield JSON null.

In the example, 6 original requests become 1 rejection, 1 review and 4 submissions in 5 attempts. Three were accepted at least once. One was delivered, one failed and one remains unknown. A separate synthetic customer join on that identical replay gives 2 entries and 1 successful verification among 3 issued requests. Receipt-only measurement cannot recover either count.

### Hand calculation

Suppose 100 requests produce 80 confirmed deliveries and 20 confirmed failures. In a hypothetical second run, hold back 10 of the failures while keeping every success. Delivered per 100 submissions changes from 80/100 = 80% to 80/90 = 88.89%. Delivered per 100 original stays 80 and total confirmations stay 80. The example assumes we already know those ten outcomes. An enforcing system cannot observe the counterfactual for withheld requests.

## Replay contract

1. Assign an opaque ID per original recipient request, including one per recipient in a multi-recipient send. Associate retries with that ID, using a stable attempt index. Identical request records deduplicate. Inconsistent copies are errors. A corrected customer submission receives a new ID.
2. Supply a closed cohort with attempts made inside the observation window. Treat receipt hours as elapsed time from the original intake to ingestion. The demo freezes at 24 hours inclusive. Count late events separately. Recompute an explicitly dated revision for late evidence. Rebuild the attempt set if the window changes.
3. Keep the expected segment count per attempt. Exact duplicate events collapse. Repeated same-state notifications have no effect. Conflicting terminal states for one segment leave that attempt unknown. A confirmed failed segment prevents full delivery. All segments must succeed in one attempt. Never splice segments across retries.
4. One complete successful attempt settles the request as delivered. Otherwise an unresolved accepted attempt keeps it unknown. Then use conclusive failure, followed by never accepted. Rejections, reviews and allowed-but-unsubmitted requests have no downstream outcome. Here review is an initial hold. Record later resolution separately in a deployment.
5. The simulator consumes already reconciled terminal events. Map vendor states with product documentation. When only a message-level receipt exists, do not invent per-segment receipts. Persist the evidence granularity. Authenticate and deduplicate callbacks before admission. Zero, absent and conflicting observations need distinct handling.

Try competing explanations by segmenting on time, destination, carrier evidence coverage, declared route, sender registration, content class, encoding and retry count. Investigate service outages, expired validity, unreachable devices, filtering and callback delays before attributing failures to numbering. Reading and current ownership are unobserved.

## Independent contract comparison

Run `sms-preflight evaluate`. [Manual cases](../sms_preflight/scenarios.py) label five requests ALLOW, nine REJECT and three REVIEW using wire contracts, scoped plan structure and the evidence register. Labels are written explicitly before the gates run. No library output generates truth. This is a small designed regression suite with no independent delivery ground truth.

| Gate | Expected rejects stopped | Incorrectly stopped allows | Expected rejects passed | Deferred | Expected reviews rejected / passed |
|---|---:|---:|---:|---:|---:|
| Pass all | 0/9 | 0/5 | 9/9 | 0/17 | 0 / 3 |
| Parse + valid range | 3/9 | 0/5 | 6/9 | 0/17 | 1 / 2 |
| Rules and range evidence | 9/9 | 0/5 | 0/9 | 3/17 | 0 / 0 |

“Missed” means an expected rejection actually passed. The report breaks out expected rejects and allows deferred to review. Latency is the median of 50 warm in-process batch timings divided by 17, in microseconds per record. Excludes startup, I/O, external queries and manual work. Compare on the same host. Running time varies.

### Shadow study

Run all three gates in parallel with the already authorized production decision. Leave every existing submission, restriction and route unchanged. Never send a held number to obtain a label. Store policy version, opaque ID, decision, evidence keys and elapsed time separately from access-controlled outcome data. Predefine windows, strata and a rule-specific false-block budget before examining results.

- Review a stratified sample of all three outcomes with independent adjudicators blinded to gate output. Verify contracts, route and dated numbering evidence. Use design weights when sampling fractions differ. Report unresolved cases, confidence intervals and review time.
- A confirmed delivery on a would-block request deserves investigation. A provider may have silently repaired the input. Examine what was actually sent and whether the contract held. A failure alone supplies no invalid-number label.
- The shadow sample covers only historically permitted traffic. Keep previously blocked traffic censored. Use an untouched later cohort and compare per-original delivery, confirmed recoveries after resubmission, costs and customer disputes. A causal lift claim needs a separate approved study among eligible requests.
- For OTP feedback, agree on an opaque request key, consent and permitted use, the numerator and denominator, event window and resend policy. Prefer aggregate feedback when enough. Never collect the OTP value. Keep raw numbers, callback payloads and business records out of this repository.

## Separate bills and costs

Edit a local copy of `settings("billing")` and pass it to `estimate`, or supply a `Billing` adapter per party. The default [parameters](../sms_preflight/experiment.json) are illustrative.

- The customer pays 0.050 once per qualifying accepted request. Conclusive failures are refunded in this scenario. The supplier costs 0.018 per submitted segment, including retries, plus 0.002 per failed or declined attempt. This simplified model uses a settlement window and assumes unresolved attempts stay charged when eligible.
- For each side, pick `original`, `submitted`, `accepted` or `delivered`. A per-original fee applies exactly once without downstream adjustments. Otherwise choose request or segment basis. When retry charging is off, the first eligible nonrefunded attempt pays the base. The failure fee applies separately to every failed or declined attempt in this toy model.
- In the six-request example the customer pays 0.100 credits. Platform cost is 0.114 supplier + 0.008 queries + 0.025 review = 0.147. For the denominator example, the supplier cost drops from 1.840 to 1.640 under the assumed terms. A hypothetical false-block cost of 1.000 alone exceeds that difference. This sensitivity changes a cost assumption without simulating a replacement DLR.
- Obtain both agreements, actual unit schedules, invoice events, tax, currency, failure exceptions, refund and retry rules. Reconcile real segment counts and pricing tiers. Add query cost, manual time, support burden and independently estimated lost value. Changes to customer charges and platform costs belong in separate columns.

## Batch review experiment

`sms-preflight risk` uses aggregate windows only. Group by customer, destination, business purpose and comparable local time. Exclude known campaign windows from ordinary history. Derive each window's largest prefix count using the same authorized prefix granularity. Preserve separately observed original and current provider counts. If only range labels are available, supply zero known current providers. A billing supplier label does not establish the current provider.

The first scenario, `large_without_provider_lookup`, leaves all 400 current providers unknown and has no OTP feedback. The other scenarios use explicitly simulated provider attribution. Four synthetic windows supply a pooled original share of 80/400. The current provider baseline is 72/360 with 40 unknown. At 2/4, the illustrative 95% Wilson interval spans 15.0%–85.0%. At 200/400 it spans 45.1%–54.9%. The larger batch also has 72/360 current, 40 unknown, a larger top block and a declared campaign. There is no current-provider shift. OTP signals appear only in the optional linked simulation.

The illustrative share rule needs four comparable windows, at least 200 known historical and 40 known current-window observations, at least 80% coverage in both, a rise of 15 percentage points or more and the observed Wilson lower bound above the pooled upper bound. These round choices expose sample-size effects. They have no production calibration. Cold starts suppress comparisons. Low coverage suppresses that mix signal. Separate flags use double median volume or cost, a 25-point rise in top-block share and, when instrumented, a 15-point drop in successful checks per issued OTP.

Intervals here are descriptive. Repeated recipients, campaigns and correlated traffic violate simple independence. Before use, backtest on time-separated cohorts and seasonal controls. Tune thresholds against a review budget and adjudicated false alarms, account for repeated comparisons and combine adjacent alerts. Investigate changes in coverage, campaign schedules, routes and billing delay. Without labels, report signal counts only. The batch module has no recipient decision path.
