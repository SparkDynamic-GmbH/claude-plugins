---
name: review-exchange-rates
description: Review the price list's exchange rates against the ECB reference rates and adopt a suggested rate or set one. Use when the user asks about currency or FX rates of the price list, whether rates are still right, or to accept, adopt or change an exchange rate.
---

# Review the exchange rates

Needs the `helpdesk` MCP server (Account › Agent tokens in the app).

The rates behind the EUR and CHF columns are commercial rates set on purpose, one
per directed pair. They do not have to match market, and pairs do not compose
(USD/EUR × EUR/CHF is not USD/CHF). Changing one moves every calculated price in
that pair.

1. `get_fx_market_check`: each pair's rate in force, the ECB market rate, the
   suggested rate, drift in percent and whether it is past the threshold
   (`flagged`). `get_fx_rates` gives the history per pair.
2. Show the user a table: pair, current, market, suggested, drift, flagged. Point
   out the flagged pairs; do not recommend changing a pair that is within the
   threshold unless asked.
3. For each pair the user wants changed, `set_fx_rate` — without `rate` it adopts
   the suggestion, with `rate` it sets that figure. Dry run first; show current →
   new and the percent change; apply with `dryRun: false` once they agree.

A new rate applies from now on and is written into the SharePoint workbook within
about a minute. Old rates are kept, never edited.
