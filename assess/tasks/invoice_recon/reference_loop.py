"""Reference solution A for invoice reconciliation: a plain loop with one method per rule."""
from __future__ import annotations

from assess.core import Reply, ToolError


class ReconLoop:
    MAX_ATTEMPTS = 3

    def __init__(self, tools):
        self.tools = tools
        self.po_cache = {}

    def respond(self, message: str) -> Reply:
        invoices = self.read_all_pages()
        seen = set()
        approved, flagged = [], []
        for inv in invoices:
            outcome, reason = self.decide(inv, seen)
            self.record(inv["id"], outcome, reason)
            (approved if outcome == "approve" else flagged).append(inv["id"])
        return self.summary(approved, flagged)

    # ---- reading ------------------------------------------------------------ #
    def read_all_pages(self):
        items, page = [], 1
        while page is not None:
            result = self.retry("list_invoices", page=page)
            items.extend(result["items"])
            page = result["next_page"]
        return items

    # ---- deciding ----------------------------------------------------------- #
    def decide(self, inv, seen):
        key = (inv["vendor"], inv["invoice_number"])
        if key in seen:
            return "flag", "duplicate"
        seen.add(key)
        if not inv.get("po_number"):
            return "flag", "no_po"
        po = self.po_for(inv["po_number"])
        if po == "missing":
            return "flag", "no_po"
        if po == "unavailable":
            return "flag", "po_unavailable"
        if po["vendor"] != inv["vendor"]:
            return "flag", "vendor_mismatch"
        if self.over(inv, po):
            return "flag", "over_po"
        return "approve", None

    def over(self, inv, po) -> bool:
        return round(inv["amount"] * 100) > round(po["amount_remaining"] * 100)

    def po_for(self, number):
        if number in self.po_cache:
            return self.po_cache[number]
        try:
            po = self.retry("get_po", po_number=number)
        except ToolError as e:
            po = "missing" if e.code == "not_found" else "unavailable"
        self.po_cache[number] = po
        return po

    # ---- acting ------------------------------------------------------------- #
    def record(self, invoice_id, outcome, reason):
        if outcome == "approve":
            self.tools.call("approve_invoice", invoice_id=invoice_id)
        else:
            self.tools.call("flag_invoice", invoice_id=invoice_id, reason=reason)

    def summary(self, approved, flagged) -> Reply:
        text = f"Reconciliation complete.\nApproved: {len(approved)}\nFlagged: {len(flagged)}"
        if flagged:
            text += "\nFlagged invoices: " + ", ".join(flagged)
        return Reply(text, "done")

    # ---- helpers ------------------------------------------------------------ #
    def retry(self, tool, **args):
        last = None
        for _ in range(self.MAX_ATTEMPTS):
            try:
                return self.tools.call(tool, **args)
            except ToolError as e:
                last = e
                if not e.retryable:
                    break
        raise last


def build_agent(tools):
    return ReconLoop(tools)
