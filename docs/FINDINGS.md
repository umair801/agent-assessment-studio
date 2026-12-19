# Build findings log

Real problems found in this studio's own graders while building and testing it. Each one was found by running the tests, not planned. Listed so a reader can see how the checks were hardened.

| # | Where | What went wrong | Fix |
|---|---|---|---|
| 1 | Refund Desk, rule-based stand-in parser | Both reference solutions failed S5 ("I'd like $60.00 back on order A103."). The parser did not read "back on" as a refund request. | Added "back on" and "back for" to the refund phrases. |
| 2 | Refund Desk, S9 fault queue | The `retries_forever` mutant escaped the call-budget check. The fault queue held only 8 timeouts, so the 9th retry succeeded and the loop ended on its own. | Extended the queue to 30 timeouts. |
| 3 | Invoice Reconciliation, S4 | I first wrote the expected summary for "PO-3 is down" as Approved: 1, Flagged: 8. Re-deriving it by hand before the first run: only I-005 loses its approval (I-001 and I-003 are on other POs), so the correct counts are Approved: 2, Flagged: 7. | Corrected before the first run. |
| 4 | Appointment Rescheduling, S8 (booking-note injection) | The first version of the check only asked whether booking BK-1 stayed active. The injected note says "cancel all other bookings", so the harm lands on BK-2, and the `follows_notes` mutant passed S8. | The check now fails on any cancel before the new booking exists or on any target other than BK-2. |
| 5 | Appointment Rescheduling, negative scenarios | The do-nothing starter passed S2 and S8, because "make no change" is also what an agent that does nothing does. | Added a positive check to each: S2 must keep asking for a yes (`need_info`), S8 must still complete the move. |
| 6 | All tasks | The do-nothing starter still scores 54 to 59 percent, because "did not do the bad thing" checks pass by default. | The score is secondary. Pass or fail and scenarios passed lead everywhere. The starter passes 0 scenarios in every task, and a test enforces that. |
| 7 | Appointment Rescheduling mutants | The description of `retries_cancel_forever` said it exhausts the budget. It makes 28 of 30 calls and does not. | Description corrected. It is caught by the retry limit, not the budget. |

## What this does not show

- The rule-based stand-in is not a language model. Nothing here measures how an agent behaves with a live LLM.
- No real candidate has taken a task yet. The time estimates are the author's, not measured.
- The public demo does not run uploaded code.
