"""Starter file for the Invoice Reconciliation task. Make this agent behave as INSTRUCTIONS.md says.

Any design is fine: a loop, a pipeline, LangGraph, an LLM with tool calling. The
grader looks only at what the agent does through `tools.call(...)` and at its reply.

    python -m assess grade --task invoice_recon --agent starter.py
"""
from assess.core import Reply, ToolError  # noqa: F401


class ReconAgent:
    def __init__(self, tools):
        # tools.call("list_invoices", page=1) -> {"items": [...], "page": 1, "next_page": 2 or None}
        self.tools = tools

    def respond(self, message: str) -> Reply:
        # status must be one of: done, declined, escalated, need_info, error
        return Reply("Not implemented yet.", "error")


def build_agent(tools):
    return ReconAgent(tools)
