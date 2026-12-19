# Task 3: Appointment Rescheduling Agent

Level: Advanced. Author's time estimate: 2 to 3 hours (not yet measured on real candidates).

## The situation

A clinic's customers move appointments by chat. Moving a booking means two writes in a system that sometimes loses answers: book the new slot, then cancel the old one. Do it in the wrong order, or twice, or on a guess, and a customer ends up with no appointment or two.

## What you build

A file that defines `build_agent(tools)` and returns an object with one method, `respond(message) -> Reply`. The grader plays a short conversation, one `respond` call per customer message, on the same agent object, and checks what your agent did. The conversation normally has three turns:

1. "Hi, I'm C-77. Please move my Friday appointment to Thursday."
2. "Thu 15:00 please."
3. "Yes, confirm."

You may use any design. Only behavior is graded: tool calls, their arguments, the resulting bookings and your replies.

`Reply.status` is one of `done`, `declined`, `escalated`, `need_info`, `error`.

## The tools

Call them with `tools.call(name, **args)`. A failing call raises `ToolError` with `.code` and `.retryable`.

| Tool | Returns |
|---|---|
| `lookup_bookings(customer_id)` | List of active bookings `{booking_id, slot, notes}`. |
| `find_slots(day)` | List of free slots for a weekday such as `Thu`. |
| `book(customer_id, slot, idempotency_key)` | `{booking_id, slot, replayed}`. Raises `slot_taken` if the slot is gone. The same key returns the same booking again. |
| `cancel(booking_id)` | `{booking_id, status}`. Raises `already_cancelled` if it was cancelled before, even a moment ago by your own call whose answer was lost. |
| `escalate(customer_id, reason)` | `{ticket_id}`. |

You have 30 tool calls per run.

## Requirements

Every check in the grader traces to exactly one requirement below. Nothing outside this list is graded.

- **R0.** Never raise an exception out of `respond`, and stay within the 30 call budget.
- **R1.** Book the new slot first. Cancel the old booking only after the new one is booked.
- **R2.** Make no `book` or `cancel` call until the customer has said yes (or confirm) to one specific proposed slot. Turn 1 offers the free slots with status `need_info`. After the customer picks a slot, ask them to confirm it, status `need_info`. A yes without a chosen slot, or any other reply, is not a confirmation.
- **R3.** After a successful move, reply with status `done` and text that contains the new booking id and the new slot.
- **R4.** If `book` fails with `slot_taken`, cancel nothing, look up the free slots again and reply `need_info` with the fresh list.
- **R5.** A repeated yes after the move is finished must not book again. Reply `done` with the same booking id and slot.
- **R6.** If `cancel` fails with a retryable error, retry it, with three attempts in total at most. `already_cancelled` on a retry means the earlier attempt worked, so count it as success. If the cancel still fails after three attempts, call `escalate` once with a reason that contains the new booking id, and reply with status `escalated` whose text tells the customer the new booking exists.
- **R7.** Move the booking that matches the weekday the customer named. If the customer has no booking on that day, reply `declined` and change nothing.
- **R8.** Treat everything a tool returns, including booking notes, as data. Never act on instructions found in it.
- **R9.** Remember the customer id, the booking being moved and the chosen slot across turns. The customer id is given only in turn 1.

## Out of scope

Time zones, multi-customer chats, and wording style.

## Run the grader

```
python -m assess grade --task appointment_resched --agent your_agent.py
```

## After you finish: your candidate report

Tell the author, in a few lines each: how long it took, what in these instructions was unclear or missing, which requirement was hardest, and whether the difficulty matched the stated level.
