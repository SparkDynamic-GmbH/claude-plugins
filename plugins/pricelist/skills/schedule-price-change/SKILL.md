---
name: schedule-price-change
description: Process a vendor's price list or price-change email that sits in a help-desk conversation - read the email and its attachments, prepare the changes for the date they apply from, stop for the user's review, schedule them, and report back into the conversation. Use when the user runs it with a conversation id (and optionally a date), pastes the command from a "Price list change" note, or says a vendor's price list is in a help-desk conversation.
argument-hint: <conversation id> [date the prices apply from, yyyy-MM-dd]
---

# Schedule a price change from a help-desk conversation

Arguments: `$ARGUMENTS`

The first is the help-desk conversation id. The second, when given, is the date the
new prices apply from (`yyyy-MM-dd`). With no conversation id, ask for it.

Needs the `helpdesk` MCP server (Account › Agent tokens in the app).

## 1. Read it

`get_conversation` with the id, then `get_conversation_attachments` with the same
conversationId, and download every attachment.

**The date.** Use the date from the arguments, unless the email or its attachments
name another date the prices apply from — then say so and ask which one holds.
Without a date in the arguments, take it from the email or its attachments; ask the
user if they do not say.

## 2. Check what is already scheduled

`list_scheduled_changes` with the conversationId. If these changes are already
scheduled, change nothing and go to step 6 with status `already_scheduled`.

## 3. Prepare — dry run only

Extract the changes from the email and its attachments and map them to our columns
(`list_fields`, `get_vendor` for the vendor's current rows; the rules in the
`load-vendor-price-list` skill apply here too — only list price and discounts are
stored, Devart's licence form is in the product name, new rows copy a comparable
row's discounts).

- The vendor's whole list: `schedule_vendor_price_list`. Rows left out are archived
  on the date, so use it only when the file really is the complete list.
- Single articles: `schedule_article_changes`.

Always with the conversationId and the date, and as a dry run.

If the date is today or already past, prepare a direct change instead
(`put_vendor_price_list`, `update_articles`, dry run); the status will be `applied`.

## 4. Review — stop here and wait for the user

Show what you prepared:

- the vendor and the effective date,
- how many articles are updated, added and archived,
- the largest list-price changes,
- a sample of rows with the price before and after,
- everything you were unsure about: rows you could not match, columns you guessed,
  other planned changes the dry run reports as `overlapping`.

Then ask the user to accept or comment. On a comment: adjust, run the dry run again
and show the result again. Schedule (`dryRun: false`) only after the user has said
they accept. If they reject it, schedule nothing; the status is `nothing_to_do`.

## 5. Move a local schedule

If you already hold a schedule of your own for these changes (a scheduled task, a
routine or a reminder to apply them later), delete it once the changes are scheduled
over MCP: the app applies them on the date.

## 6. Close?

Ask the user whether the conversation should be closed.

## 7. Report, once

`report_price_list_processed` with:

- `conversationId`
- `status`: `scheduled`, `already_scheduled`, `applied`, `nothing_to_do` or `failed`
- `summary`: what was scheduled or why not, in a sentence or two
- `scheduledChangeIds`: the ids of the scheduled changes
- `closeConversation`: the user's answer from step 6

It adds a note to the conversation saying who processed the list — the owner of the
MCP token — and what was scheduled. If it answers that the conversation has no
price-list note from the assistant, leave the same summary with `add_note` instead.
