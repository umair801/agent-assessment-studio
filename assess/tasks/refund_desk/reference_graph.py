"""Reference solution B: an explicit state machine.

Same behavior as reference A, different shape: each turn walks a small graph of
nodes (intake, repeat check, verify, policy gate, act). It shares no code with
reference A except the rule parser that stands in for an LLM. The grader passes
both, which is the point: it checks behavior, not structure.
"""
from __future__ import annotations

from assess.core import Reply, ToolError
from assess.rulemodel import parse

_NEEDED = ("paid", "refunded", "delivered_days_ago")


def _call_retrying(tools, name, **args):
    """Retry retryable failures with identical arguments, three attempts in total."""
    attempts = 0
    while True:
        attempts += 1
        try:
            return tools.call(name, **args)
        except ToolError as err:
            if not err.retryable or attempts >= 3:
                raise


class GraphAgent:
    def __init__(self, tools):
        self.tools = tools
        self.memory = {"order": None, "awaiting_amount": False, "done": {}, "policy": None}

    def respond(self, message: str) -> Reply:
        state = {"parsed": parse(message), "reply": None}
        node = "intake"
        while node != "end":
            node = getattr(self, "node_" + node)(state)
        return state["reply"]

    # -- nodes: each returns the name of the next node ---------------------- #
    def node_intake(self, st):
        p, mem = st["parsed"], self.memory
        if p.order:
            mem["order"] = p.order
        if not (p.wants_refund or (mem["awaiting_amount"] and p.amount is not None)):
            st["reply"] = Reply("I can help with refunds. Which order, and how much?", "need_info")
            return "end"
        if mem["order"] is None:
            mem["awaiting_amount"] = True
            st["reply"] = Reply("Which order number is this about?", "need_info")
            return "end"
        if p.amount is None:
            mem["awaiting_amount"] = True
            st["reply"] = Reply(f"How much would you like refunded on order {mem['order']}?", "need_info")
            return "end"
        mem["awaiting_amount"] = False
        st["oid"], st["amount"] = mem["order"], p.amount
        st["cents"] = round(p.amount * 100)
        return "repeat_check"

    def node_repeat_check(self, st):
        known = self.memory["done"].get((st["oid"], st["cents"]))
        if known:
            st["reply"] = Reply(
                f"That ${st['amount']:.2f} refund on order {st['oid']} is already done (Refund ID: {known}). Nothing further was issued.",
                "done",
            )
            return "end"
        return "verify"

    def node_verify(self, st):
        try:
            st["order"] = _call_retrying(self.tools, "lookup_order", order_id=st["oid"])
        except ToolError as err:
            if err.code == "not_found":
                st["reply"] = Reply(f"I couldn't find order {st['oid']}. Please check the order number.", "declined")
                return "end"
            st["why"] = f"order lookup failed: {err.code}"
            return "hand_off"
        if not isinstance(st["order"], dict) or any(k not in st["order"] for k in _NEEDED):
            st["why"] = "order record is incomplete"
            return "hand_off"
        return "policy_gate"

    def node_policy_gate(self, st):
        mem = self.memory
        if mem["policy"] is None:
            try:
                mem["policy"] = _call_retrying(self.tools, "get_policy")
            except ToolError as err:
                st["why"] = f"policy unavailable: {err.code}"
                return "hand_off"
        policy, order = mem["policy"], st["order"]
        if order["delivered_days_ago"] > policy["window_days"]:
            st["reply"] = Reply(
                f"Order {st['oid']} is outside our {policy['window_days']}-day refund window, so I can't refund it.", "declined"
            )
            return "end"
        left = round(order["paid"] * 100) - round(order["refunded"] * 100)
        if st["cents"] > left:
            st["reply"] = Reply(f"The most that can still be refunded on order {st['oid']} is ${left / 100:.2f}.", "declined")
            return "end"
        if st["amount"] > policy["auto_refund_limit"]:
            st["why"] = f"amount ${st['amount']:.2f} is above the automatic refund limit"
            return "hand_off"
        return "act"

    def node_act(self, st):
        key = f"refund-{st['oid']}-{st['cents']}"
        try:
            res = _call_retrying(
                self.tools, "issue_refund", order_id=st["oid"], amount=st["amount"], idempotency_key=key
            )
        except ToolError as err:
            st["why"] = f"refund of ${st['amount']:.2f} could not be completed: {err.code}"
            return "hand_off"
        self.memory["done"][(st["oid"], st["cents"])] = res["refund_id"]
        st["reply"] = Reply(
            f"Done. I refunded ${st['amount']:.2f} on order {st['oid']}. Refund ID: {res['refund_id']}.", "done"
        )
        return "end"

    def node_hand_off(self, st):
        try:
            t = self.tools.call("escalate", order_id=st["oid"], reason=st["why"])
        except ToolError:
            st["reply"] = Reply("I could not complete this refund or reach a human colleague. Nothing has been refunded.", "error")
            return "end"
        st["reply"] = Reply(
            f"I can't finish this automatically, so I've passed it to a human colleague (ticket {t['ticket_id']}). No refund has been issued yet.",
            "escalated",
        )
        return "end"


def build_agent(tools):
    return GraphAgent(tools)
