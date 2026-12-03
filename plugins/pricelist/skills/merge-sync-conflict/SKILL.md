---
name: merge-sync-conflict
description: Merge the reseller price list when the SharePoint workbook and the app were both edited and the sync is stuck in a conflict. Use when the user says the price list is in conflict, out of sync, "merge the price list", or when get_workbook_sync_status reports status conflict.
---

# Merge a price-list sync conflict

The price list is edited in two places: the app (screens and MCP tools) and the
`preislistengenerator` workbook in SharePoint. When both changed before a sync,
nothing syncs until the conflict is settled. The app can only pick one side, which
throws the other side's work away. This workflow keeps both: bring the workbook's
edits into the app, then write the app's list over the workbook.

Needs the `helpdesk` MCP server. If its tools are missing, tell the user to connect
it (Account › Agent tokens in the app) and stop.

## 1. Confirm there is a conflict

Call `get_workbook_sync_status`. Go on only when `sync.status` is `conflict`. On
`waiting`, `current`, `imported` or `pushed` the sync is handling it — say so and
stop. On `failed`, show the message and stop.

## 2. Download both copies

Call `get_workbook_downloads`. Keep `workbook.workbookVersion`. Download both files
into a new empty directory in your scratch space:

```bash
curl -fsS -o workbook.xlsx "<workbook.url>"
curl -fsS -o app.xlsx "<app.url>"
```

The links last 15 minutes. Do not paste them into the chat.

## 3. Diff them

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/merge-sync-conflict/scripts/diff_workbooks.py" \
  workbook.xlsx app.xlsx --out diff.json
```

It matches rows on the article identity (SKU, distributor, customer class, licence
form, licence unit, quantity band, OS, language, version, currency, delivery) and
compares the stored columns only. Calculated prices are ignored: they follow from
list price, discounts and the rates. `diff.json` holds:

- `changed` — same article, different values, per column `{workbook, app}`
- `onlyInWorkbook` / `onlyInApp` — articles one side lacks
- `overrides` — hand-typed values in calculated columns that differ while the inputs agree
- `workbookRates` — the workbook's exchange-rate tab, to compare with `get_fx_rates`

## 4. Decide which side made each difference

`appChanges` from step 2 lists the articles the app changed since the two copies
last agreed (`byVendor`, and up to 200 in `listed`; `articles` is the total).

- The article is **not** in `appChanges` → the workbook was edited. Take the workbook's value.
- The article **is** in `appChanges` → the app was edited. Keep the app's value —
  unless the workbook's value looks like a deliberate edit too (a different column
  than the app plausibly touched, or a value that is not simply the old one). That
  is a real conflict: ask the user, per article or per group, which to keep.
- `onlyInWorkbook`, not created or archived in the app → a row someone added in the
  workbook: create it. If `appChanges` shows the article archived → the app
  discontinued it: leave it archived, and mention it.
- `onlyInApp`, article in `appChanges` with `created: true` → added in the app: keep.
  Otherwise the workbook user deleted the row: archive it.
- When `appChanges.articles` is larger than `listed`, you cannot see every article
  the app changed. Use `byVendor`: treat every difference in those vendors as
  unknown and ask the user who edited that vendor where.
- A changed identity column shows up as one row only in the workbook and a similar
  one only in the app. Pair them by SKU and product name before deciding.

If `appChanges` is null there is no last-synced point: ask the user which side wins
per vendor.

## 5. Show the plan, then apply it to the app

Summarise for the user before writing anything: how many workbook edits will be
brought in (by vendor, with a few examples), which app changes stay, and every real
conflict with both values. Wait for their agreement.

Then write the workbook's edits into the app, each as a dry run first:

- `update_articles` for changed columns. Find the article id with `search_articles`
  (query the SKU, filter by vendor) and match the remaining identity columns.
- `create_articles` for rows only in the workbook; `archive_articles` for rows the
  workbook deleted.
- `set_fx_rate` for a rate the workbook changed and the app did not.

Batches are at most 500 rows. If a dry run reports problems, fix or ask — do not
skip rows silently.

## 6. Write the merged list over the workbook

Call `overwrite_workbook` with the `workbookVersion` from step 2, dry run first,
then `dryRun: false`.

- `applied: true` → done. Confirm with `get_workbook_sync_status`.
- Refused because the workbook was edited again → nothing was overwritten. Start
  again from step 2; what you already wrote into the app stays and will simply no
  longer show as a difference.

Finish by telling the user what was merged: counts per vendor, the conflicts and
how each was settled, and anything left for them.
