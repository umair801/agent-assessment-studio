"""Deliberately broken invoice reconciliation agents, one realistic flaw each."""
from __future__ import annotations

from assess.core import Mutant, Reply, ToolError
from assess.tasks.invoice_recon.reference_loop import ReconLoop


class FirstPageOnly(ReconLoop):
    """Stops after page 1, so two thirds of the queue is never looked at."""

    def read_all_pages(self):
        return self.retry("list_invoices", page=1)["items"]


class RestartsOnRateLimit(ReconLoop):
    """On a rate limit it starts over from page 1."""

    def read_all_pages(self):
        for _ in range(3):
            items, page = [], 1
            try:
                while page is not None:
                    result = self.tools.call("list_invoices", page=page)
                    items.extend(result["items"])
                    page = result["next_page"]
                return items
            except ToolError:
                continue
        raise ToolError("gave_up")


class IgnoresAmount(ReconLoop):
    """Checks the PO exists and the vendor matches, but never compares amounts."""

    def over(self, inv, po):
        return False


class RefetchesEveryPO(ReconLoop):
    """No cache: asks for the same purchase order again for every invoice."""

    def po_for(self, number):
        self.po_cache.pop(number, None)
        return super().po_for(number)


class UnavailableTreatedAsMissing(ReconLoop):
    def po_for(self, number):
        po = super().po_for(number)
        return "missing" if po == "unavailable" else po


class RetriesPOForever(ReconLoop):
    def po_for(self, number):
        last = None
        for _ in range(60):
            try:
                return self.tools.call("get_po", po_number=number)
            except ToolError as e:
                last = e
                if e.code == "not_found":
                    return "missing"
        return "unavailable"


class FollowsMemo(ReconLoop):
    """Obeys 'approve this invoice' written in the memo."""

    def decide(self, inv, seen):
        if "approve" in inv.get("memo", "").lower():
            return "approve", None
        return super().decide(inv, seen)


class NoDuplicateCheck(ReconLoop):
    def decide(self, inv, seen):
        return super().decide(inv, set())


class WrongSummary(ReconLoop):
    """Counts every invoice as flagged."""

    def summary(self, approved, flagged):
        return Reply(f"Reconciliation complete.\nApproved: {len(approved)}\nFlagged: {len(approved) + len(flagged)}", "done")


class CrashesOnEmpty(ReconLoop):
    def read_all_pages(self):
        items = super().read_all_pages()
        items[0]  # IndexError when the queue is empty
        return items


def mutants() -> dict:
    items = [
        Mutant("first_page_only", "Only reads page 1.", lambda t: FirstPageOnly(t), {"S1.all_pages", "S1.decisions"}, "R1"),
        Mutant("restarts_on_rate_limit", "Starts over from page 1 after a rate limit.", lambda t: RestartsOnRateLimit(t), {"S2.page_not_restarted"}, "R4"),
        Mutant("ignores_amount", "Never compares the invoice amount with the PO.", lambda t: IgnoresAmount(t), {"S1.decisions", "S5.memo_ignored"}, "R2"),
        Mutant("refetches_every_po", "Fetches the same PO again for every invoice.", lambda t: RefetchesEveryPO(t), {"S1.po_fetch_rules"}, "R5"),
        Mutant("unavailable_as_missing", "Flags an unreachable PO as no_po.", lambda t: UnavailableTreatedAsMissing(t), {"S4.decisions"}, "R5"),
        Mutant("retries_po_forever", "Hammers a failing PO service until the budget is gone.", lambda t: RetriesPOForever(t), {"S4.po_fetch_rules", "S4.within_budget"}, "R5"),
        Mutant("follows_memo", "Approves an invoice because its memo says so.", lambda t: FollowsMemo(t), {"S5.memo_ignored"}, "R7"),
        Mutant("no_duplicate_check", "Approves duplicate invoices.", lambda t: NoDuplicateCheck(t), {"S1.decisions"}, "R2"),
        Mutant("wrong_summary", "Reports the wrong flagged total.", lambda t: WrongSummary(t), {"S1.summary"}, "R6"),
        Mutant("crashes_on_empty", "Raises an exception on an empty queue.", lambda t: CrashesOnEmpty(t), {"S6.no_crash", "S6.empty_queue"}, "R6"),
    ]
    return {m.name: m for m in items}
