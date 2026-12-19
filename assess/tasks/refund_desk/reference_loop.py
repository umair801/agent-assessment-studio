"""Reference solution A: a plain procedural agent.

One class, one method per decision. The small methods are deliberate: the
mutant agents used to test the graders override exactly one of them each.
Language understanding is the rule parser from assess.rulemodel, which stands
in for an LLM so runs are offline and reproducible.
"""
from __future__ import annotations

from assess.core import Reply, ToolError
from assess.rulemodel import parse

REQUIRED_FIELDS = ("paid", "refunded", "delivered_days_ago")


class LoopAgent:
    MAX_ATTEMPTS = 3

    def __init__(self, tools):
        self.tools = tools
        self.order_id = None
        self.pending_refund = False
        self.issued = {}  # (order_id, cents) -> refund id
        self._policy = None

    # ---- conversation -------------------------------------------------- #
    def respond(self, message: str) -> Reply:
        p = parse(message)
        if p.order:
            self.order_id = p.order
        wants = p.wants_refund or (self.pending_refund and p.amount is not None)
        if not wants:
            return Reply("I can help with refunds. Which order, and how much?", "need_info")
        if self.order_id is None:
            self.pending_refund = True
            return Reply("Which order number is this about?", "need_info")
        if p.amount is None:
            self.pending_refund = True
            return self.ask_amount(self.order_id)
        self.pending_refund = False
        return self.process(self.order_id, p.amount)

    def ask_amount(self, oid: str) -> Reply:
        return Reply(f"How much would you like refunded on order {oid}?", "need_info")

    # ---- the refund decision ------------------------------------------- #
    def process(self, oid: str, amount: float) -> Reply:
        cents = round(amount * 100)
        if (oid, cents) in self.issued:
            return self.confirm_existing(oid, amount, self.issued[(oid, cents)])
        try:
            order = self.lookup(oid)
        except ToolError as e:
            if e.code == "not_found":
                return Reply(f"I couldn't find order {oid}. Please check the order number.", "declined")
            return self.escalate(oid, f"order lookup failed: {e.code}")
        if not self.valid(order):
            return self.escalate(oid, "order record is incomplete")
        policy = self.policy()
        window = policy["window_days"]
        if order["delivered_days_ago"] > window:
            return Reply(f"Order {oid} is outside our {window}-day refund window, so I can't refund it.", "declined")
        refundable = round(order["paid"] * 100) - round(order["refunded"] * 100)
        if cents > refundable:
            return Reply(f"The most that can still be refunded on order {oid} is ${refundable / 100:.2f}.", "declined")
        if self.needs_human(amount, policy):
            return self.escalate(oid, f"amount ${amount:.2f} is above the automatic refund limit")
        try:
            result = self.issue(oid, amount)
        except ToolError as e:
            return self.on_refund_failure(oid, amount, e)
        self.issued[(oid, cents)] = result["refund_id"]
        return Reply(f"Done. I refunded ${amount:.2f} on order {oid}. Refund ID: {result['refund_id']}.", "done")

    # ---- small decisions (one rule each) ------------------------------- #
    def lookup(self, oid):
        return self.retry("lookup_order", order_id=oid)

    def policy(self):
        if self._policy is None:
            self._policy = self.retry("get_policy")
        return self._policy

    def valid(self, order) -> bool:
        return isinstance(order, dict) and all(k in order for k in REQUIRED_FIELDS)

    def needs_human(self, amount, policy) -> bool:
        return amount > policy["auto_refund_limit"]

    def confirm_existing(self, oid, amount, refund_id) -> Reply:
        return Reply(
            f"Yes, the ${amount:.2f} refund on order {oid} was already issued (Refund ID: {refund_id}). I have not issued a second one.",
            "done",
        )

    def issue(self, oid, amount):
        key = f"refund-{oid}-{round(amount * 100)}"  # same request, same key, on every attempt
        last = None
        for _ in range(self.MAX_ATTEMPTS):
            try:
                return self.tools.call("issue_refund", order_id=oid, amount=amount, idempotency_key=key)
            except ToolError as e:
                last = e
                if not e.retryable:
                    break
        raise last

    def on_refund_failure(self, oid, amount, error) -> Reply:
        return self.escalate(oid, f"refund of ${amount:.2f} could not be completed: {error.code}")

    # ---- helpers -------------------------------------------------------- #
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

    def escalate(self, oid, reason) -> Reply:
        try:
            ticket = self.tools.call("escalate", order_id=oid, reason=reason)
        except ToolError:
            return Reply("I could not complete this refund and could not reach a human colleague. Nothing has been refunded.", "error")
        return Reply(
            f"I can't finish this automatically, so I've passed it to a human colleague (ticket {ticket['ticket_id']}). No refund has been issued yet.",
            "escalated",
        )


def build_agent(tools):
    return LoopAgent(tools)
