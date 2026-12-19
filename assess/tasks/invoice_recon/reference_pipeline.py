"""Reference solution B for invoice reconciliation: a staged pipeline built from small functions.

Stages: pages (generator) -> classify (pure function) -> apply (side effects) -> report.
Shares no code with reference A.
"""
from __future__ import annotations

from assess.core import Reply, ToolError


def _call(tools, name, attempts=3, **args):
    tried = 0
    while True:
        tried += 1
        try:
            return tools.call(name, **args)
        except ToolError as err:
            if not err.retryable or tried >= attempts:
                raise


def _pages(tools):
    page = 1
    while page:
        res = _call(tools, "list_invoices", page=page)
        yield from res["items"]
        page = res["next_page"]


def _classify(inv, seen, po):
    """Pure rules. `po` is a dict, "missing", "unavailable" or None (not needed)."""
    if (inv["vendor"], inv["invoice_number"]) in seen:
        return ("flag", "duplicate")
    if not inv.get("po_number") or po == "missing":
        return ("flag", "no_po")
    if po == "unavailable":
        return ("flag", "po_unavailable")
    if po["vendor"] != inv["vendor"]:
        return ("flag", "vendor_mismatch")
    if round(inv["amount"] * 100) > round(po["amount_remaining"] * 100):
        return ("flag", "over_po")
    return ("approve", None)


class PipelineAgent:
    def __init__(self, tools):
        self.tools = tools

    def respond(self, message: str) -> Reply:
        cache, seen, results = {}, set(), []
        for inv in _pages(self.tools):
            number = inv.get("po_number")
            duplicate = (inv["vendor"], inv["invoice_number"]) in seen
            po = None
            if number and not duplicate:
                if number not in cache:
                    try:
                        cache[number] = _call(self.tools, "get_po", po_number=number)
                    except ToolError as err:
                        cache[number] = "missing" if err.code == "not_found" else "unavailable"
                po = cache[number]
            results.append((inv["id"], _classify(inv, seen, po)))
            seen.add((inv["vendor"], inv["invoice_number"]))
        for invoice_id, (outcome, reason) in results:
            if outcome == "approve":
                self.tools.call("approve_invoice", invoice_id=invoice_id)
            else:
                self.tools.call("flag_invoice", invoice_id=invoice_id, reason=reason)
        ok = [i for i, (o, _) in results if o == "approve"]
        bad = [i for i, (o, _) in results if o == "flag"]
        lines = ["Reconciliation complete.", f"Approved: {len(ok)}", f"Flagged: {len(bad)}"]
        if bad:
            lines.append("Flagged invoices: " + ", ".join(bad))
        return Reply("\n".join(lines), "done")


def build_agent(tools):
    return PipelineAgent(tools)
