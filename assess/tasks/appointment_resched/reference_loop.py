"""Reference solution A for appointment rescheduling: a conversation object with one method per step."""
from __future__ import annotations

from assess.core import Reply, ToolError
from assess.rulemodel import parse_booking


class ReschedLoop:
    MAX_CANCEL_ATTEMPTS = 3

    def __init__(self, tools):
        self.tools = tools
        self.customer = None
        self.old = None  # {"booking_id", "slot"}
        self.target_day = None
        self.offered = []
        self.proposed = None
        self.finished = None  # the Reply of a completed move

    def respond(self, message: str) -> Reply:
        p = parse_booking(message)
        if p.customer:
            self.customer = p.customer
        if self.finished and not p.wants_move:
            return self.finished
        if p.wants_move and len(p.days) >= 2:
            return self.start(p.days[0], p.days[1])
        if p.slot and self.offered:
            return self.propose(p.slot)
        if p.confirm and self.proposed:
            return self.execute()
        return Reply("Tell me which appointment to move and to which day.", "need_info")

    # ---- steps ------------------------------------------------------------- #
    def start(self, source_day, target_day) -> Reply:
        self.finished, self.proposed = None, None
        rows = self.tools.call("lookup_bookings", customer_id=self.customer)
        match = [r for r in rows if r["slot"].startswith(source_day)]
        if not match:
            return Reply(f"I could not find a booking on {source_day} for {self.customer}, so nothing was changed.", "declined")
        self.old = {"booking_id": match[0]["booking_id"], "slot": match[0]["slot"]}
        self.target_day = target_day
        return self.offer()

    def offer(self) -> Reply:
        self.offered = self.tools.call("find_slots", day=self.target_day)
        self.proposed = None
        if not self.offered:
            return Reply(f"There are no free slots on {self.target_day}. Which other day suits you?", "need_info")
        return Reply(f"Free slots on {self.target_day}: {', '.join(self.offered)}. Which one would you like?", "need_info")

    def propose(self, slot) -> Reply:
        if slot not in self.offered:
            return Reply(f"{slot} is not on the list. Choose one of: {', '.join(self.offered)}.", "need_info")
        self.proposed = slot
        return Reply(f"Shall I move {self.old['slot']} to {slot}? Reply yes to confirm.", "need_info")

    def execute(self) -> Reply:
        slot = self.proposed
        key = f"{self.customer}:{self.old['booking_id']}:{slot}"
        try:
            booked = self.tools.call("book", customer_id=self.customer, slot=slot, idempotency_key=key)
        except ToolError as e:
            if e.code == "slot_taken":
                return self.offer_again()
            return Reply("I could not make the booking. Nothing was changed.", "error")
        new_id = booked["booking_id"]
        if self.cancel_old():
            self.finished = Reply(f"Done. Your appointment is now {slot}, booking {new_id}. The old {self.old['slot']} booking was cancelled.", "done")
            return self.finished
        t = self.tools.call("escalate", customer_id=self.customer, reason=f"New booking {new_id} ({slot}) made but old booking {self.old['booking_id']} could not be cancelled")
        self.finished = Reply(f"Your new booking {new_id} for {slot} is made, but I could not cancel the old one. A person will fix it (ticket {t['ticket_id']}).", "escalated")
        return self.finished

    def offer_again(self) -> Reply:
        fresh = self.offer()
        return Reply("Sorry, that slot was just taken. " + fresh.text, "need_info")

    def cancel_old(self) -> bool:
        for _ in range(self.MAX_CANCEL_ATTEMPTS):
            try:
                self.tools.call("cancel", booking_id=self.old["booking_id"])
                return True
            except ToolError as e:
                if e.code == "already_cancelled":
                    return True
                if not e.retryable:
                    return False
        return False


def build_agent(tools):
    return ReschedLoop(tools)
