---
name: fomc-statement
description: On an FOMC decision day, wait on federalreserve.gov for the statement, grab it the moment it appears, and give the operator a Polish summary, the key takeaways and a dovish/hawkish verdict judged against the previous statement. Use it shortly before the 2:00 p.m. ET release (19:00 Warsaw in winter, 20:00 in summer; 19:00 when Europe has already left DST and the US has not), or when asked ("oświadczenie FOMC", "decyzja Fed", "czekaj na Fed", "FOMC statement", "gołąb czy jastrząb"). Not for minutes, speeches or the press conference transcript.
---

# FOMC statement

Speed comes from the script, not from the reading: `poll.py` watches four doors at once — the statement page, its PDF,
the monetary RSS feed and the press-release JSON — because Cloudflare caches a 404 for a while and any one door can lag
the others by seconds. It needs only stdlib `python3`.

1. **Start the watch a minute or two before the release, in the background** (`run_in_background: true`, so the
   notification wakes you the moment it exits):

   ```
   python3 -I .claude/skills/fomc-statement/poll.py --out <scratchpad>/fomc-<YYYYMMDD>
   ```

   `--date YYYYMMDD` for a meeting that is not today; `--minutes` (40) is when it gives up. It first fetches the previous
   statement (found on the FOMC calendar), then prints one line a minute while it waits. Exit 0: the statement and the
   sentence-level changes against the previous one are on stdout. Exit 2: nothing by the deadline — check the calendar,
   the date may be wrong or the release delayed. Exit 3: seen but the page is not readable yet — read the PDF it names.

2. **Read stdout and answer at once, in Polish**, short enough to read in thirty seconds:
   - **Decyzja** — the rate move and the new target range, and the vote (who dissented and which way they wanted to go).
   - **Skrót** — three or four sentences of what the statement says.
   - **Co się zmieniło** — from the diff, only changes that carry meaning: a word on inflation, labour, growth, risks,
     forward guidance or the balance sheet. Quote the English phrase, then say what it means.
   - **Wnioski** — two or three for markets (rates path, USD, US100/US500, gold), as reasoning, not advice.
   - **Sentyment** — a scale from −2 (very dovish) to +2 (very hawkish), plus the direction *against the previous
     statement*, which is what moves the market. Justify it in one sentence. The decision itself is mostly priced in;
     dissents, guidance and the inflation wording are where the surprise lives.

3. **Send the short version to Telegram** — `send_telegram_message` (`tc-telegram`), destination `operator`, bot
   `ema12_m5_demo_bot` (the name exists under several bots, so `bot` is required): the decision and vote, the sentiment
   score with its direction, two or three takeaways, under ~600 characters. Once — nothing deduplicates. A desktop
   `PushNotification` is no substitute: it is skipped while the operator is at the screen and reaches no phone without
   Remote Control.

The press conference starts half an hour after the statement; this skill ends at the statement.
