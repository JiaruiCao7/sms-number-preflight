# Which requests need a second look?

If you open the dashboard and see 17,791 checks, you might wonder where all those requests came from. I used 25 synthetic cases and repeated them across a fictional calendar so you can explore changes in volume. To see what the rules actually do, I’d start with one case.

## Follow one rejection back to the route

Download [dashboard.html](../examples/dashboard.html) and open it in a browser with JavaScript enabled. The file includes the data, charts, styles and icons. Only the links to GitHub need an internet connection. The dashboard opens in Chinese if your browser language is Chinese and in English otherwise. You can switch languages at the bottom of the menu.

1. Choose **Batch check → Open 25 test cases**. You’ll see 14 passes, six reviews and five rejections. Each test now counts once.
2. Open **Request log**, search for `HK_FIXED_ROUTE` and select the matching row. Look at **Number type**, **Allocation** and **Route support**. The first two explain why the restriction applies to this request.
3. Select **Try this case**. Change **Downstream route** from **Plus · HK** to **Sandbox**. The request passes. Open **All evidence** and check **In service**, **SMS capability** and **Delivery**. All three are still unknown.
4. Now choose **Plus under plus** in **Number check**. Change **Input contract** to **Digits only**. The customer would need to resubmit under that contract. Choose **Restore case** to undo the change.
5. Choose **Expired**. You’ll see `STALE_SNAPSHOT`. Open **All evidence** to find the rule version, evidence IDs and suggested next step.

In step 3 we changed the route. In step 4 we changed what we’d agreed to accept from the customer. That’s the distinction I’d want to be able to explain before asking anyone to correct a number.

## Which version do I need?

| Task | [Portable HTML](../examples/dashboard.html) | Local Python dashboard |
|---|---|---|
| Try different contracts on a masked example | Yes | Yes |
| Explore the 25 cases or simulated traffic | Yes | Yes |
| Open a redacted report and export filtered rows | Yes | Yes |
| Check a new number or a raw file | No | Yes, on this computer |
| Send SMS, query carriers or receive live receipts | No | No |

Python runs every combination of example, format, context and route when it generates the portable file. The browser looks up the corresponding redacted report. It only has a masked version of each example. Replays use a fixed date with one separate expiry case. New checks use today’s UTC date. See [when to refresh the rules](maintenance.md).

For new checks, [install the package](../README.md#try-it-in-two-minutes) and run this command.

```bash
python -m sms_preflight dashboard
```

Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/) on the same computer. If that port is busy, add `--port 8766` and change the port in the address. Press **Ctrl+C** in the terminal to stop the service.

## Check a file or open an existing report

**If you have the original requests**, use **Batch check → Run locally** in the Python dashboard. Choose a UTF-8 CSV or JSONL file with the [CLI fields](../README.md#use-the-cli). The limit is 2 MiB and 2,500 rows. Store the numbers as text so you keep the leading zeros. Try [input.csv](../examples/input.csv) first. Its four masked or incomplete rows give two rejections and two reviews.

**If you have a redacted report**, open it in **Batch check** in either version. To make one from the same four rows, run this in Bash or Windows Command Prompt.

```bash
sms-preflight batch --format csv < examples/input.csv > checks.jsonl
```

Choose `checks.jsonl`. The reader expects the redacted output from this version of `batch`, up to 5 MiB and 2,500 rows. The `record` numbers must start at 1 and increase by one. The reader replaces free-text advice with guidance for the decision category. The shorter `demo.jsonl` file and the CSV you export from **Request log** use different formats and won’t open as reports.

### Find the rows behind a count

**Overview** and **Request log** now show only your batch. With no traffic history, the chart ranks reasons instead. Each bar shows a share of the selected decisions. Choose a bar or a decision card to see the rows behind it.

In **Request log**, narrow the list by region, decision, reason or search text. **Export CSV** includes every matching row across pages. Use the row ID to find the original record. The export leaves out the recipient, raw input and handoff value. The remaining metadata can still be sensitive.

## Which figures come from my file?

Only **Overview** and **Request log** use your imported batch. The three analysis pages each use a separate synthetic example.

| View | What to try | What to look for |
|---|---|---|
| **Demo traffic** | Choose 7, 14 or 28 days. Hover over the plot or use the arrow keys. | The dashed line shows the preceding period. The default 14 days contain 17,791 simulated checks. All 56 days use the same seeded calendar. |
| **Batch risk** | Compare the four scenarios. Check coverage before looking at the share. | Without a provider lookup, all 400 current providers are unknown. A batch signal never changes a recipient’s decision. |
| **Delivery & cost** | Set **Failures withheld** to 0 and then 10. Move the second slider to add a cost for a mistaken rejection. | Submissions fall from 100 to 90. The rate rises to 88.9% and the confirmed count stays at 80. The amounts are in demo credits. |
| **Delivery & cost** | In the separate six-request example, switch from **Receipts only** to **With OTP feedback**. | The same receipts now sit alongside application events. Those events tell us how many codes were entered and how many passed verification. |
| **Benchmarks** | Compare the three methods on 17 hand-labelled cases. Run `sms-preflight evaluate` for timings on your machine. | Four of the library-only misses concern format and two concern routing. |

The [measurement notes](measurement.md) explain how to reproduce those figures. Importing a file can’t tell us its actual delivery rate, current provider mix, charges or the effect of a new rule.

## Privacy and reproducibility

Use the local service on a trusted workstation. It listens on loopback and accepts same-origin browser checks. It has no user accounts, TLS or isolation between users. Keep it off shared hosts, proxies and forwarded ports.

The app has no analytics, third-party scripts, persistent recipient store or request logs. **Demo traffic** clears the imported results. Refreshing or closing the tab also ends the session. Files you save, clipboard contents, extensions and device history remain outside the app’s control.

After editing [dashboard.py](../sms_preflight/dashboard.py), the [interface](../sms_preflight/ui), the engine or the examples, regenerate the portable file from the repository root.

```bash
python -m sms_preflight dashboard --export > examples/dashboard.html
python -m unittest discover -s tests -v
node --test tests/dashboard.test.cjs
```

In PowerShell use `cmd /c "python -m sms_preflight dashboard --export > examples/dashboard.html"` to preserve the UTF-8 bytes. CI compares the exported file with the committed example on Python 3.12. You only need Node for the JavaScript tests.
