# Working through a batch

The dashboard answers three operational questions. Which requests need attention? Who can resolve each issue? How much of an apparent improvement in delivery comes from sending fewer requests?

## Pick an edition

| Task | [Portable HTML](../examples/dashboard.html) | Local Python dashboard |
|---|---|---|
| Replay a masked example under different contracts | Yes | Yes |
| Explore the 25 scenarios or simulated traffic | Yes | Yes |
| Read a redacted batch report in the browser | Yes | Yes |
| Export the filtered request log | Yes | Yes |
| Check a new original number or raw file | Unavailable | Yes, on the same computer |
| Send SMS, query carriers or receive live receipts | Unavailable | Unavailable |

Download the portable file and open it in a current browser with JavaScript enabled. It includes all styles, icons, charts and demo data. Only the links to GitHub require a connection. The interface defaults to the browser language for Chinese and to English otherwise. Use the language button at the bottom of the navigation menu to switch.

For new checks, [install the package](../README.md#try-it-in-two-minutes), then run the following command.

```bash
python -m sms_preflight dashboard
```

Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/) in the browser on that computer. Use `--port 8766` if the first port is occupied. Press **Ctrl+C** in the terminal to stop the listener.

## Diagnose a request

1. In **Batch check**, choose **Open 25 test cases**. Each case gets one vote. The 14 passes, six reviews and five rejections describe these fixtures only.
2. Select **Fixed line restricted**. Open the record to see `HK_FIXED_ROUTE`. The allocation and line type support the finding, and the restriction applies to the selected route.
3. Select **Try this case**, then change **Downstream route** from **Plus · HK** to **Sandbox**. The same input now passes. A different route can change the decision while activation, SMS capability and actual delivery remain unknown.
4. In **Number check**, select **Plus under plus**. Change the input contract to **Digits only**. This time the customer needs to resubmit. **Restore case** returns to the original contract.
5. Select **Expired** to see how a metadata-dependent request is held for review. **All evidence** shows the policy version, source IDs and next action.

Every combination in the portable demo is evaluated in Python during export. The file stores a masked string and an index of redacted results. The rule date is fixed, including a separate expiry scenario. The installed engine uses the current UTC date for new checks. See [snapshot maintenance](maintenance.md) for the review deadline.

## Bring a batch to the local edition

In **Batch check → Run locally**, select a UTF-8 CSV or JSONL file with the [CLI fields](../README.md#use-the-cli). Limits are 2 MiB and 2,500 rows. For a safe trial use [input.csv](../examples/input.csv). Its four deliberately incomplete or masked requests exercise two rejections and two reviews. Keep leading zeros by storing the original as text.

To explore a report in either edition, first run the CLI in a shell with byte-preserving redirection. The following command works in Bash and Windows Command Prompt.

```bash
sms-preflight batch --format csv < examples/input.csv > checks.jsonl
```

In **Batch check**, select the result file. The reader accepts this version's redacted batch output, up to 5 MiB and 2,500 rows, with consecutive `record` ordinals starting at 1. It discards free-text advice in favor of category guidance. The compact `demo.jsonl` fixture and the CSV export have different schemas. Neither is an input report.

The overview and request log now use only the selected batch. Untimed rows have a ranked reason chart. Each bar shows its share of the selected decisions. Select a bar or a status card to see the underlying requests. Use **Request log** to narrow the results by region, decision, search text and reason. **Export CSV** includes every matching row across pages. Row IDs retain the original order for reconciliation. The file excludes recipients, original text and handoff values. Treat exported metadata as sensitive.

## Read the numbers

- **Demo traffic** uses a seeded, fictional 56-day calendar with repeated cases. Choose 7, 14 or 28 days. The dashed line covers the preceding window. Hover over the plot or use the arrow keys. All dates, counts and changes in this view are illustrative. The default 17,791 checks count simulated requests. Several can refer to the same fixture.
- **Batch risk** compares four simulated cohorts. Look at carrier coverage before interpreting a share. Without current-provider data, all 400 current providers are unknown. No batch flag changes a recipient decision.
- **Delivery & cost** holds the 80 confirmed deliveries fixed. Removing ten known failures takes downstream submissions from 100 to 90. The submitted rate rises to 88.9% while the rate per original request remains 80%. The second slider applies an additional assumed loss in demo credits. The separate six-request replay shows why OTP entry and verification require customer-side events.
- **Benchmarks** uses 17 hand-labelled contract cases, independent of the overview. Run `sms-preflight evaluate` for machine-specific timing. The [measurement notes](measurement.md) explain what these comparisons support.

Risk, cost and benchmarks always use their own synthetic inputs. Importing a batch does not estimate its delivery, treatment effect, current carrier mix or actual charges.

## Privacy and reproducibility

Use the local listener only on a trusted workstation. It has no user accounts, TLS or multi-user isolation. Keep it on loopback and avoid proxies, shared hosts and port forwarding. It accepts same-origin browser checks and returns redacted reports. The app has no analytics, third-party scripts, persistent recipient store or request logs. Files you save, clipboard contents, browser extensions and device history are outside its control. **Demo traffic** clears the imported batch from the app. Closing or refreshing the tab also discards the session.

The portable example is generated from [dashboard.py](../sms_preflight/dashboard.py) and [the UI files](../sms_preflight/ui). Regenerate from the repository root after changing the engine, scenarios or interface. The JavaScript tests use Node's built-in test runner. Node is optional for dashboard users.

```bash
python -m sms_preflight dashboard --export > examples/dashboard.html
python -m unittest discover -s tests -v
node --test tests/dashboard.test.cjs
```

For PowerShell, use `cmd /c "python -m sms_preflight dashboard --export > examples/dashboard.html"` to preserve the UTF-8 bytes. CI checks the exported file against the committed example on Python 3.12.
