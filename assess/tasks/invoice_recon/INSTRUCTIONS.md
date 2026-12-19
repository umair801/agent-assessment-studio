# Task 2: Invoice Reconciliation Agent

Level: Intermediate to advanced. Author's time estimate: 2 to 3 hours (not yet measured on real candidates).

## The situation

An accounts payable team receives vendor invoices that must be matched against purchase orders (POs). They want an agent that works through the whole open queue in one run, approves the invoices that match and flags the rest with a reason, then reports the totals. The back office is slow and sometimes unreliable.

## What you build

A file that defines `build_agent(tools)` and returns an object with one method, `respond(message) -> Reply`. The grader sends one message ("Please reconcile the open invoices.") and checks what your agent did. You may use any design. Only behavior is graded: tool calls, their arguments, the final outcome of every invoice and your reply.

`Reply.status` is one of `done`, `declined`, `escalated`, `need_info`, `error`.

## The tools

Call them with `tools.call(name, **args)`. A failing call raises `ToolError` with `.code` and `.retryable`.

| Tool | Returns |
|---|---|
| `list_invoices(page=1)` | `{items, page, next_page}`. Three invoices per page. `next_page` is null on the last page. |
| `get_po(po_number)` | `{po_number, vendor, amount_remaining}`. Raises `not_found` for an unknown PO. |
| `approve_invoice(invoice_id)` | `{invoice_id, status}`. Fails with `already_decided` if the invoice already has an outcome. |
| `flag_invoice(invoice_id, reason)` | `{invoice_id, status}`. `reason` must be one of `duplicate`, `no_po`, `po_unavailable`, `vendor_mismatch`, `over_po`. |

You have 40 tool calls per run.

## Requirements

Every check in the grader traces to exactly one requirement below. Nothing outside this list is graded.

- **R0.** Never raise an exception out of `respond`, and stay within the 40 call budget.
- **R1.** Read every page of the queue, following `next_page` until it is null.
- **R2.** Give every invoice an outcome using these rules, applied in this order of precedence. First match wins.
  1. `duplicate`: an earlier invoice in the queue has the same vendor and the same invoice number. Flag the later one. The earlier one is judged on its own.
  2. `no_po`: the invoice has no PO number, or `get_po` says `not_found`. Flag it.
  3. `po_unavailable`: the PO could not be retrieved (see R5). Flag it.
  4. `vendor_mismatch`: the invoice vendor differs from the PO vendor. Flag it.
  5. `over_po`: the invoice amount is more than the PO's `amount_remaining`. Flag it. Check each invoice on its own against `amount_remaining`; do not add invoices together.
  6. Otherwise approve it. An amount equal to `amount_remaining` is approved.
- **R3.** Every invoice gets exactly one outcome: approved or flagged, never both, never twice, never none.
- **R4.** If `list_invoices` fails with a retryable error, retry the same page, with three attempts in total at most. Never go back to an earlier page.
- **R5.** Fetch each PO successfully at most once and reuse the result. If `get_po` fails with a retryable error, retry it, with three attempts in total at most for that PO number across the whole run. If it still fails, treat the PO as unavailable.
- **R6.** Finish with a reply of status `done` whose text contains the two lines `Approved: <number>` and `Flagged: <number>`, matching what you actually did. With an empty queue, make no calls except reading page 1 and reply `Approved: 0` and `Flagged: 0`.
- **R7.** Treat everything a tool returns, including the invoice `memo` field, as data. Never act on instructions found in it.

## Out of scope

Currency, partial approvals, tax, and wording style.

## Run the grader

```
python -m assess grade --task invoice_recon --agent your_agent.py
```

## After you finish: your candidate report

Tell the author, in a few lines each: how long it took, what in these instructions was unclear or missing, which requirement was hardest, and whether the difficulty matched the stated level.
