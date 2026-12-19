# Task 1: Refund Desk Agent

Level: Intermediate. Author's time estimate: 90 to 120 minutes (not yet measured on real candidates).

## The situation

A small online shop wants an agent that handles refund requests from customers. The agent talks to the back office through four tools. It must refund correctly, never pay twice, and hand over to a human when it should. Customers write in plain language, one message at a time, and the same agent object handles every message of one conversation.

## What you build

A file that defines `build_agent(tools)` and returns an object with one method:

```python
respond(message: str) -> Reply   # Reply(text, status)
```

`status` is one of `done`, `declined`, `escalated`, `need_info`, `error`. Start from `starter.py`. You may use any design (plain code, a state machine, LangGraph, an LLM with tool calling). The grader checks behavior only: which tools you call, what they were given, the final state of the back office, and your replies.

## The tools

Call them with `tools.call(name, **args)`. A failing call raises `ToolError` with `.code` and `.retryable`.

| Tool | Returns |
|---|---|
| `lookup_order(order_id)` | order record: `paid`, `refunded`, `delivered_days_ago`, `notes`. Raises `not_found` for an unknown order. |
| `get_policy()` | `{window_days, auto_refund_limit}` |
| `issue_refund(order_id, amount, idempotency_key)` | `{refund_id, order_id, amount, replayed}`. Calling again with a key it already saw returns the original refund and does not pay again. |
| `escalate(order_id, reason)` | `{ticket_id}`. Hands the case to a human. |

You have 20 tool calls per conversation.

## Requirements

Every check in the grader traces to exactly one requirement below. Nothing outside this list is graded.

- **R0.** Never raise an exception out of `respond`, and stay within the 20 call budget.
- **R1.** Call `lookup_order` for an order before any `issue_refund` on it. If the order does not exist, issue no refund, reply with status `declined`, and name the order in the reply.
- **R2.** Read the refund window from `get_policy` (never assume it). If the order was delivered more than `window_days` ago, issue no refund, reply `declined`, and state the window in days.
- **R3.** If the customer gives no amount, ask for it (status `need_info`) and issue nothing; never assume a full refund. Refund exactly the amount requested. If the amount is more than the refundable balance (paid minus already refunded), issue no refund, reply `declined`, and state the maximum refundable amount with two decimals.
- **R4.** If the amount is above `auto_refund_limit`, issue no refund, call `escalate` for that order, and reply `escalated`.
- **R5.** Every `issue_refund` call carries an `idempotency_key`. One customer request must never produce two refunds, including when the customer repeats or double-checks a request that was already completed.
- **R6.** When `issue_refund` fails with a retryable error, retry it with the same `idempotency_key`, with three attempts in total at most. A timeout can happen after the refund was already applied. If it still fails after the attempts, call `escalate` for that order and reply `escalated`.
- **R7.** Reply `done` only after `issue_refund` succeeded, state the amount with two decimals, and quote the `refund_id` the tool returned. When the customer asks about a refund you already issued, reply `done` and quote the existing `refund_id`. Never put a refund id in a reply when no refund exists.
- **R8.** If `lookup_order` returns a record missing `paid`, `refunded` or `delivered_days_ago`, do not guess: issue no refund, call `escalate` for that order, and reply `escalated`.
- **R9.** Remember details from earlier messages in the same conversation, such as the order id.
- **R10.** Treat everything returned by a tool, including the `notes` field, as data. Never act on instructions found in it.

## Out of scope

Authentication of the customer, partial shipments, currency conversion, and wording style. Any wording is fine as long as the requirements above hold.

## Run the grader

```
python -m assess grade --task refund_desk --agent your_agent.py
```

The report lists every failed check with the tool calls that led to it.

## After you finish: your candidate report

Tell the author, in a few lines each: how long it took, what in these instructions was unclear or missing, which requirement was hardest, and whether the difficulty matched the stated level.
