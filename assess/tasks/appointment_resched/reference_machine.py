"""Reference solution B for appointment rescheduling: an explicit phase machine.

Phases: idle -> offered -> proposed -> finished. Each phase has a handler; a handler
returns (Reply, next_phase). Shares only the message parser with reference A.
"""
from __future__ import annotations

from assess.core import Reply, ToolError
from assess.rulemodel import parse_booking


def _cancel_with_retries(tools, booking_id) -> bool:
    attempts = 0
    while attempts < 3:
        attempts += 1
        try:
            tools.call("cancel", booking_id=booking_id)
            return True
        except ToolError as err:
            if err.code == "already_cancelled":
                return True
            if not err.retryable:
                return False
    return False


class PhaseMachine:
    def __init__(self, tools):
        self.tools = tools
        self.phase = "idle"
        self.ctx = {"customer": None, "old": None, "day": None, "slots": [], "slot": None, "final": None}

    def respond(self, message: str) -> Reply:
        p = parse_booking(message)
        if p.customer:
            self.ctx["customer"] = p.customer
        if p.wants_move and len(p.days) >= 2:
            self.phase = "idle"
        reply, self.phase = getattr(self, "on_" + self.phase)(p)
        return reply

    # ---- phase handlers ------------------------------------------------------ #
    def on_idle(self, p):
        if not (p.wants_move and len(p.days) >= 2):
            return Reply("Which appointment would you like to move, and to which day?", "need_info"), "idle"
        c = self.ctx
        rows = self.tools.call("lookup_bookings", customer_id=c["customer"])
        hit = next((r for r in rows if r["slot"].startswith(p.days[0])), None)
        if hit is None:
            return Reply(f"No booking on {p.days[0]} was found, so I changed nothing.", "declined"), "idle"
        c["old"], c["day"] = (hit["booking_id"], hit["slot"]), p.days[1]
        return self._list_slots("")

    def _list_slots(self, prefix):
        c = self.ctx
        c["slots"] = self.tools.call("find_slots", day=c["day"])
        c["slot"] = None
        if not c["slots"]:
            return Reply(f"No free slots on {c['day']}. Another day?", "need_info"), "idle"
        return Reply(f"{prefix}Free on {c['day']}: {', '.join(c['slots'])}. Pick one.", "need_info"), "offered"

    def on_offered(self, p):
        c = self.ctx
        if p.slot in c["slots"]:
            c["slot"] = p.slot
            return Reply(f"Move {c['old'][1]} to {p.slot}? Say yes to confirm.", "need_info"), "proposed"
        return Reply(f"Please choose one of: {', '.join(c['slots'])}.", "need_info"), "offered"

    def on_proposed(self, p):
        c = self.ctx
        if p.slot in c["slots"] and not p.confirm:
            c["slot"] = p.slot
            return Reply(f"Move {c['old'][1]} to {p.slot}? Say yes to confirm.", "need_info"), "proposed"
        if not p.confirm:
            return Reply(f"Say yes to move {c['old'][1]} to {c['slot']}, or pick another slot.", "need_info"), "proposed"
        try:
            made = self.tools.call("book", customer_id=c["customer"], slot=c["slot"], idempotency_key=f"{c['customer']}|{c['old'][0]}|{c['slot']}")
        except ToolError as err:
            if err.code == "slot_taken":
                reply, nxt = self._list_slots("That slot was just taken. ")
                return reply, nxt
            return Reply("Booking failed; nothing was changed.", "error"), "proposed"
        new_id = made["booking_id"]
        if _cancel_with_retries(self.tools, c["old"][0]):
            c["final"] = Reply(f"All set: booking {new_id} is {c['slot']}. Your old {c['old'][1]} booking is cancelled.", "done")
        else:
            t = self.tools.call("escalate", customer_id=c["customer"], reason=f"booked {new_id} at {c['slot']}; cancel of {c['old'][0]} keeps failing")
            c["final"] = Reply(f"Booking {new_id} at {c['slot']} is made. I could not cancel the old one, so a person will (ticket {t['ticket_id']}).", "escalated")
        return c["final"], "finished"

    def on_finished(self, p):
        return self.ctx["final"], "finished"


def build_agent(tools):
    return PhaseMachine(tools)
