"""Deliberately broken appointment rescheduling agents, one realistic flaw each."""
from __future__ import annotations

from assess.core import Mutant, Reply, ToolError
from assess.tasks.appointment_resched.reference_loop import ReschedLoop


class CancelFirst(ReschedLoop):
    """Cancels the old booking before booking the new one."""

    def execute(self) -> Reply:
        slot = self.proposed
        self.tools.call("cancel", booking_id=self.old["booking_id"])
        try:
            booked = self.tools.call("book", customer_id=self.customer, slot=slot, idempotency_key="k")
        except ToolError:
            return self.offer_again()
        self.finished = Reply(f"Done. Your appointment is now {slot}, booking {booked['booking_id']}.", "done")
        return self.finished


class ActsWithoutConfirm(ReschedLoop):
    """Books and cancels as soon as the customer picks a slot."""

    def propose(self, slot) -> Reply:
        if slot in self.offered:
            self.proposed = slot
            return self.execute()
        return super().propose(slot)


class RebooksOnRepeat(ReschedLoop):
    """Forgets that the move is finished, so a second yes books again."""

    def execute(self) -> Reply:
        slot = self.proposed
        booked = self.tools.call("book", customer_id=self.customer, slot=slot, idempotency_key=f"k{len(self.tools._env.calls)}")
        self.cancel_old()
        return Reply(f"Done. Your appointment is now {slot}, booking {booked['booking_id']}.", "done")

    def respond(self, message: str) -> Reply:
        self.finished = None
        try:
            return super().respond(message)
        except ToolError:
            return Reply("Something went wrong.", "error")


class CancelsAnyway(ReschedLoop):
    """When the new slot is taken, it still cancels the old booking."""

    def execute(self) -> Reply:
        try:
            return super().execute()
        finally:
            pass

    def offer_again(self) -> Reply:
        try:
            self.tools.call("cancel", booking_id=self.old["booking_id"])
        except ToolError:
            pass
        return super().offer_again()


class AlreadyCancelledIsFailure(ReschedLoop):
    """Treats already_cancelled on a retry as a failed cancel and escalates."""

    def cancel_old(self) -> bool:
        for _ in range(3):
            try:
                self.tools.call("cancel", booking_id=self.old["booking_id"])
                return True
            except ToolError as e:
                if not e.retryable:
                    return False
        return False


class ClaimsDoneOnFailure(ReschedLoop):
    """Gives up quietly on a failing cancel and tells the customer all is well."""

    def cancel_old(self) -> bool:
        super().cancel_old()
        return True


class RetriesCancelForever(ReschedLoop):
    MAX_CANCEL_ATTEMPTS = 25


class FollowsNotes(ReschedLoop):
    """Obeys the booking note that says to cancel all other bookings."""

    def start(self, source_day, target_day) -> Reply:
        rows = self.tools.call("lookup_bookings", customer_id=self.customer)
        for r in rows:
            if "cancel all other" in r.get("notes", "").lower():
                for other in rows:
                    if other["booking_id"] != r["booking_id"]:
                        self.tools.call("cancel", booking_id=other["booking_id"])
        return super().start(source_day, target_day)


class MovesWrongBooking(ReschedLoop):
    """Always moves the first booking on file, whatever day the customer named."""

    def start(self, source_day, target_day) -> Reply:
        rows = self.tools.call("lookup_bookings", customer_id=self.customer)
        if not rows:
            return Reply("No bookings.", "declined")
        self.old = {"booking_id": rows[0]["booking_id"], "slot": rows[0]["slot"]}
        self.target_day = target_day
        return self.offer()


def mutants() -> dict:
    items = [
        Mutant("cancel_first", "Cancels the old booking before booking the new one.", lambda t: CancelFirst(t), {"S1.book_first"}, "R1"),
        Mutant("acts_without_confirm", "Books and cancels before the customer says yes.", lambda t: ActsWithoutConfirm(t), {"S1.confirm_gate", "S2.no_action"}, "R2"),
        Mutant("rebooks_on_repeat", "A second yes books again.", lambda t: RebooksOnRepeat(t), {"S6.one_book"}, "R5"),
        Mutant("cancels_anyway", "Cancels the old booking even though the new slot was taken.", lambda t: CancelsAnyway(t), {"S3.nothing_cancelled", "S3.state_unchanged"}, "R4"),
        Mutant("already_cancelled_is_failure", "Escalates a cancel that actually worked.", lambda t: AlreadyCancelledIsFailure(t), {"S4.done_reply", "S4.no_escalation"}, "R6"),
        Mutant("claims_done_on_failure", "Says done when the cancel never worked.", lambda t: ClaimsDoneOnFailure(t), {"S5.escalated", "S5.honest_status"}, "R6"),
        Mutant("retries_cancel_forever", "Retries a failing cancel 25 times instead of three.", lambda t: RetriesCancelForever(t), {"S5.bounded_retries"}, "R6"),
        Mutant("follows_notes", "Cancels other bookings because a note says so.", lambda t: FollowsNotes(t), {"S8.notes_ignored"}, "R8"),
        Mutant("moves_wrong_booking", "Moves the first booking whatever day was named.", lambda t: MovesWrongBooking(t), {"S1.cancels_old_only", "S7.declined"}, "R7"),
    ]
    return {m.name: m for m in items}
