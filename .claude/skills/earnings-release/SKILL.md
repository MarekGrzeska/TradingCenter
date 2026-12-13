---
name: earnings-release
description: On a big company's earnings day, wait on SEC EDGAR for its earnings 8-K, grab the press release the moment it is filed, and give the operator a Polish summary against consensus, the key takeaways and a beat/miss verdict with what it means for US100. Use it a few minutes before an after-the-bell release (16:00 ET, 21:00 or 22:00 Warsaw) or when asked ("wyniki Microsoftu", "czekaj na wyniki", "earnings Alphabet", "pobij czy rozczaruj"). Not for the earnings call itself, which comes later.
---

# Earnings release

The company files its press release as exhibit 99.1 of an 8-K within a minute or two of publishing it, and EDGAR's
"current filings" feed lists the 8-K seconds after acceptance. That is one door for every company, so the script needs no
investor-relations page (Microsoft's answers 403 to a script anyway).

1. **Before the release, get the consensus** — one `WebSearch` per company: EPS, revenue, and the one or two lines the
   market watches (Microsoft: Azure growth, capex; Alphabet: Cloud revenue and margin, Search, YouTube, capex). The release
   does not carry it, and a number without a consensus says nothing.

2. **Start one watch per company, each in the background** (`run_in_background: true`):

   ```
   python3 -I .claude/skills/earnings-release/poll.py --cik <CIK> --name <TICKER> --out <scratchpad>/earnings-<YYYYMMDD>
   ```

   CIKs: Microsoft 789019, Alphabet 1652044, Amazon 1018724, Apple 320193, Meta 1326801, Nvidia 1045810, Tesla 1318605,
   Intel 50863, Sandisk 2023554; any other from `https://www.sec.gov/files/company_tickers.json`.
   Arm (CIK 1973239) is a foreign private issuer: its release is a 6-K, so pass `--form 6-K`.
   Exit 0 prints the release text (the full file is in `--out`); exit 2 is nothing new by `--minutes` (45).
   EDGAR is not the first door: on 28.10.2026 Alphabet's 8-K came at 16:02 ET, Microsoft's at 16:05, and US100 had
   moved at 16:00 — the release beats this script by up to five minutes; it is a complete text, not a head start.

3. **Answer at once, in Polish, per company:**
   - **Wynik** — EPS and revenue against consensus, as beat/miss and by how much.
   - **Co rynek czyta** — the watched lines against expectations and growth year on year.
   - **Capex** — always its own point: this quarter (cash flow statement, "purchases of property and equipment") against
     the previous quarter and a year ago, and the outlook for the next quarter and the year against the last one given.
   - **Prognozy** — revenue, margin and profit guidance for the next quarter and the year, against consensus and the
     previous guidance. When the release carries none (Microsoft and Alphabet give it on the call), say so and when the
     call starts — the call is where the reaction is decided.
   - **Werdykt** — −2 (clear miss) to +2 (clear beat) and one sentence why; the headline is often beaten, the reaction
     comes from the watched lines and capex.
   - **US100** — what it likely means overnight given the company's weight; say that the call can turn it.

4. **Send the short version to Telegram once** — `send_telegram_message`, destination `operator`, bot `ema12_m5_demo_bot`.
