---
name: load-vendor-price-list
description: Load a vendor's new price list (PDF, xlsx, csv, or pasted) into the reseller price list, or apply a price change to a vendor's articles. Use when the user hands over a vendor price file, says a vendor raised prices, or asks to add a new vendor or supplier to the price list.
---

# Load a vendor's price list

Needs the `helpdesk` MCP server (Account › Agent tokens in the app).

## Before writing

1. `get_workbook_sync_status`. If it is `conflict`, say so first: new edits pile onto
   the conflict. Offer to merge it (the `merge-sync-conflict` skill) before going on.
2. `list_fields` for the columns a write may set, and `get_vendor` for the vendor's
   current rows, discount template and per-SKU exceptions. An unknown vendor name is
   a new vendor — confirm the spelling with the user.
3. Read the file on this machine. Map it to our columns; keep the vendor's SKU as
   written.

## Rules that bite

- Only list price and the discounts are stored. EP, reseller prices A/B/C and the
  EUR/CHF columns are calculated — never try to set them.
- A discount is percent off list. Negative is a markup, and is normal.
- Devart has the licence form blank on every row; it is in the product name
  ("... 2 years Subscription", "... Renewal"). When selecting by licence form, search
  the product name too and compare your count with the vendor's total.
- New rows take the vendor's existing discounts unless the user says otherwise:
  copy from a comparable row (`basedOnId`) rather than leaving them blank.

## Two ways to write

- **The whole list** — `put_vendor_price_list` with every row. It replaces the
  vendor's list: rows left out are **archived**. Use it only when the file really is
  the vendor's complete list.
- **Some rows** — `update_articles`, `create_articles`, `archive_articles`.

Always a dry run first. Show the user the result — added, updated, archived, a few
rows with before and after, anything surprising (a price moving more than ~30 %, far
more archived than expected) — and apply with `dryRun: false` only once they agree.

The change reaches the SharePoint workbook within about a minute; nothing to do.
