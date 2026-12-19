"""Starter file for the Refund Desk task. Make this agent behave as INSTRUCTIONS.md says.

You may use any design: a plain loop, a state machine, LangGraph, an LLM with
tool calling, anything. The grader only looks at what your agent does through
`tools.call(...)` and what it replies. Do not edit the harness.

    python -m assess grade --task refund_desk --agent starter.py
"""
from assess.core import Reply, ToolError  # noqa: F401  (ToolError is what tools raise)


class RefundAgent:
    def __init__(self, tools):
        # tools.call("lookup_order", order_id="A100") -> dict, or raises ToolError
        # tools.names / tools.specs describe the available tools
        self.tools = tools

    def respond(self, message: str) -> Reply:
        # One customer message in, one Reply out. The same agent object handles
        # every turn of one conversation, so keep any state you need on self.
        # status must be one of: done, declined, escalated, need_info, error
        return Reply("Not implemented yet.", "error")


def build_agent(tools):
    return RefundAgent(tools)
