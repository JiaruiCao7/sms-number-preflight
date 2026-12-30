# Would checking the number first make a difference?

Suppose our delivery rate went from 80% to 88.89% after we started checking numbers. The first thing I’d want to know is how many more messages we actually delivered.

In this example, we have exactly the same 80 delivery confirmations.

## Where the extra 8.89 percentage points came from

Run `sms-preflight cost` and look at `denominator_example`. I started with 100 requests, 80 confirmed deliveries and 20 confirmed failures. Then I took ten of those failures out of the submissions.

| What we count | Submit all 100 | Hold back ten known failures |
|---|---:|---:|
| Original requests | 100 | 100 |
| Requests submitted downstream | 100 | 90 |
| Confirmed deliveries | 80 | 80 |
| Confirmed per 100 original requests | 80.00 | 80.00 |
| Confirmed per 100 submitted requests | 80.00 | 88.89 |
| Customer charges in demo credits | 4.000 | 4.000 |
| Supplier charges in demo credits | 1.840 | 1.640 |

The second rate changes because we divide 80 by 90. The supplier charges also fall under the [example terms](../sms_preflight/experiment.json). Both results depend on a very generous assumption. I already knew which ten requests would fail.

Once we actually block a request, we lose the chance to observe what would have happened on that route. That’s why I’d start with a [shadow study](#shadow-study).

## What can we learn from a delivery receipt?

A carrier or supplier can send us a delivery receipt (DLR). The person entering a one-time password (OTP) is interacting with the customer’s application. To measure that step we need feedback from the application or a verification service.

The same `cost` command includes a **separate six-request example**. Compare `receipts_only` with `with_synthetic_customer_feedback`. The messages and the receipts stay exactly the same.

| What happened within 24 hours | What the replay counts |
|---|---|
| Six requests arrived | One rejection, one held for review, four submitted |
| One request was retried | Five attempts across four submitted requests |
| Three requests were accepted at least once | One confirmed delivery, one confirmed failure, one unknown |
| The second segment of request `b` was confirmed at hour 25 | One late event, outside the window |
| Three OTPs were issued | The receipt-only view has no entry or verification results |
| We add synthetic application events | Two entries and one successful verification |

Request `b` is the one I’d look at in [the example](../sms_preflight/funnel.py). The application records an entry, yet at hour 24 we’re still waiting for one of the segment receipts. If I treated a missing receipt as a failed entry, I’d get this case wrong.

### Which rate are we reporting?

| Metric | Numerator | Denominator | What affects the comparison |
|---|---|---|---|
| Confirmed deliveries per 100 original requests | Originals confirmed delivered | All original recipient requests | Traffic mix and the outcome of every processing step |
| Confirmed deliveries per 100 submitted requests | Same confirmed count | Originals submitted at least once | Which requests we pass on |
| Conclusive receipt coverage | Confirmed deliveries plus conclusive failures | Originals accepted at least once | Missing, conflicting or late receipts |
| Entries per 100 issued OTPs | Issued requests with at least one entry | Issued OTP requests | Abandonment and the definition of an entry |
| Verifications per 100 issued OTPs | Issued requests with a successful verification | Issued OTP requests | Whether the check succeeded |
| Entries per 100 delivered OTPs | Confirmed delivered OTP requests with an entry | Confirmed delivered OTP requests | Receipt coverage determines who gets counted |

Here `input_rate` is the business term for OTP entry (回填率). Before reporting a figure under that name, I’d ask the customer which event counts, what goes in the denominator, how to group resends and how long to wait. The replay leaves `input_rate` as `UNKNOWN` even when it can calculate the separately named rates.

Only set `issued`, `entered` and `verified` when the corresponding events are available. If you know how many OTP requests were issued and can identify them but lack entry feedback, leave `entered` unset. An observed `False` means something different. Each candidate OTP rate stays unknown if its cohort is empty or feedback for that event is incomplete. An empty delivery denominator produces JSON `null`. Missing issuance data can’t tell us there was no demand.

## How the replay counts requests

1. **Give each recipient request its own opaque ID.** Split a multi-recipient send into individual requests. Keep retries under that ID with a stable attempt index. A corrected submission gets a new ID. The replay counts identical copies once and rejects conflicting copies. The CLI’s `record` is just a row number within one batch.
2. **Fix the window before counting.** Include attempts made within the window. Measure receipt time from intake to ingestion. The example includes hour 24 and counts later events separately. To revise the result, date the revision and rebuild the attempt set for the new window.
3. **Check the segments within each attempt.** Keep the expected segment count. Repeated copies of a status don’t change the outcome. Conflicting terminal statuses for the same segment leave the attempt unresolved. Otherwise a failed segment prevents full delivery. Every segment must succeed in the same attempt. Don’t combine successful segments across retries.
4. **Count the request once.** A complete success on any attempt settles it as delivered. Otherwise an unresolved accepted attempt takes precedence over a conclusive failure, followed by a request that was never accepted. Rejected, held and allowed-but-unsubmitted requests have no downstream outcome. Record any later review decision separately.
5. **Check what the supplier actually reports.** The simulator expects reconciled terminal events. Authenticate callbacks, remove duplicates and map statuses using the relevant product documentation. If a supplier reports only at message level, keep that granularity. We can’t reconstruct individual segment receipts from it.

If failures cluster, I’d compare the time, destination, carrier coverage, route, sender registration, content, encoding and retries. An outage, an unreachable device, filtering, an expired message or a delayed callback can all affect the result. A failed request alone tells us very little about ownership or whether someone read the message.

## What does the number library miss?

Run `sms-preflight evaluate`. The labels for [17 synthetic cases](../sms_preflight/scenarios.py) come from the agreed input format, the route and the [numbering evidence](evidence.md). Five should pass, nine should be rejected and three need review. The expected decisions are written into the cases before any check runs.

| Method | Expected rejections caught | Passes wrongly rejected | Expected rejections passed | Held for review | Review cases rejected / passed |
|---|---:|---:|---:|---:|---:|
| Pass everything | 0/9 | 0/5 | 9/9 | 0/17 | 0 / 3 |
| Parse and check the range | 3/9 | 0/5 | 6/9 | 0/17 | 1 / 2 |
| Check the rules and the range | 9/9 | 0/5 | 0/9 | 3/17 | 0 / 0 |

It’s worth looking at the six cases in the middle row.

- **Four are format checks.** The digits-only interface received a plus sign, a trailing space, a full-width digit or a separator. A strict check of the original string catches all four.
- **Two need the route.** One route can’t take the leading plus sign. Another excludes the Hong Kong fixed line in the example. Both numbers pass the library check.

The library-only method also has no way to ask for more information. It rejects the case with no dialling origin and passes the reserved number and the request with an unknown route.

I picked these cases to test specific decisions. They tell us whether the code follows those rules. I can’t use 9/9 to estimate accuracy on customer traffic without an independent sample of live outcomes.

The report counts an expected rejection as missed when it passes. It lists deferrals separately. For timing, the CLI runs 50 warm batches, divides each duration by 17 and reports the median in microseconds per record. Compare runs on the same host. Startup, file access, external queries and manual review are outside that timing.

### Shadow study

I’d run all three methods alongside the existing authorised process and leave every submission, restriction and route unchanged. Never send a held request just to get a label.

- Agree on the observation window, comparison groups and acceptable false-block rate for each rule in advance. Record an opaque ID, policy version, decision, evidence keys and elapsed time separately from the restricted outcome data.
- Sample passes, rejections and reviews within each group. Have independent reviewers check the contract, route and dated evidence without seeing the proposed decision. Weight the results if sampling fractions differ. Report unresolved cases, confidence intervals and time spent in review. For an OTP, check how much of its useful lifetime a hold would consume.
- Investigate any confirmed delivery the new rule would have blocked. Did the supplier change the number? Which string actually went downstream? A failed delivery by itself can’t establish that the number was invalid.
- The study only observes delivery on traffic the existing process lets through. Leave the outcomes for blocked requests unknown. Check the results on a later, untouched cohort. Compare confirmations per original request, successful resubmissions, costs and disputes. To attribute a change to preflight itself, we’d need a separate approved study on eligible traffic.
- If the customer can share OTP feedback, agree on consent, permitted use, the matching key, events, denominator, window and treatment of resends. Use aggregate counts when they answer the question. Never collect the code itself. Keep raw numbers, callbacks and business records out of this repository.

## Who actually saves money?

In the 100-request example the supplier charges fall by 0.200 credits. The customer’s bill stays at 4.000. The customer already gets a refund for a confirmed failure under these assumptions.

The [billing example](../sms_preflight/experiment.json) charges the customer 0.050 credits once per qualifying accepted request. The supplier charges 0.018 per submitted segment including retries, plus 0.002 for each failed or declined attempt. Eligible unresolved attempts stay chargeable at the end of the window.

In the six-request replay the customer pays **0.100**. The platform pays **0.147** in total, made up of 0.114 for the supplier, 0.008 for two queries and 0.025 for one review. In the larger example, an assumed loss of 1.000 for one mistaken rejection would more than wipe out the 0.200 reduction. That calculation changes the cost assumption only. It adds no delivery evidence.

To try different terms, edit a local copy of `settings("billing")` and pass it to `estimate`, or provide a `Billing` adapter for each party.

- Choose `original`, `submitted`, `accepted` or `delivered` for each contract. A fee per original request applies once, regardless of later events.
- For other triggers, choose a request or segment basis. If retries are free, the first eligible attempt that isn’t refunded incurs the base fee. The model still adds a separate failure fee for each failed or declined attempt.
- For an actual estimate, reconcile both agreements with invoice events, segment counts, pricing tiers, currency, taxes, exceptions, retries and refunds. Include lookup fees, review time, support work and the estimated cost of mistaken rejections. Keep customer charges and platform costs separate.

## How much does a 50% carrier share tell us?

Run `sms-preflight risk`. In one batch, two of four numbers come from the same carrier’s ranges. In another, it’s 200 of 400. The share is 50% either way.

| Range labels in the sample | Observed share | Illustrative 95% Wilson interval |
|---|---:|---:|
| 2 of 4 | 50% | 15.0%–85.0% |
| 200 of 400 | 50% | 45.1%–54.9% |

I’d check which carrier the figures refer to before investigating the increase. Four comparable historical windows give a range-based share of 80/400. In `large_without_provider_lookup` we have all 400 range labels and **zero known current providers**. There’s no OTP feedback either.

In `large` we add simulated current-provider data. The target provider serves 72 of the 360 known cases, with 40 unknown. That’s exactly the same as its historical share. The batch also has a larger concentration in one prefix and a declared campaign. Only the optional linked scenario adds an OTP verification signal.

### How the example decides what to flag

Compare the same customer, destination, business purpose and local time slot. Exclude known campaign windows from ordinary history. Use the same authorised prefix length throughout. Keep range labels, current providers and billing suppliers separate.

The example requires four comparable windows, at least 200 known historical observations and 40 known observations in the new batch. Both need at least 80% coverage. The share must rise by at least 15 percentage points, with the new Wilson lower bound above the pooled historical upper bound. Too little history or coverage suppresses that comparison.

Other signals check for volume or cost reaching twice the historical median, a 25 percentage point rise in the largest prefix’s share, or a 15 percentage point fall in successful verifications per issued OTP when enough feedback exists. I used round thresholds to show how the checks work. They haven’t been calibrated on real traffic.

Repeated recipients and campaigns can make observations dependent. Treat the intervals as descriptive. Before using alerts, test on separate periods, account for seasonality and repeated comparisons, and group adjacent alerts. Choose thresholds against the team’s review capacity and independently assessed false alarms. Check for changes in coverage, campaigns, routing and billing delays. Without labels we can count signals only. No batch flag changes a recipient’s decision.
