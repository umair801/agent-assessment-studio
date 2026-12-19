"""Starter file for the Appointment Rescheduling task. Make this agent behave as INSTRUCTIONS.md says.

Any design is fine: a loop, a state machine, LangGraph, an LLM with tool calling. The
grader looks only at what the agent does through `tools.call(...)` and at its replies.
The same agent object receives every customer message in order, so keep state on `self`.

    python -m assess grade --task appointment_resched --agent starter.py
"""
from assess.core import Reply, ToolError  # noqa: F401


class ReschedAgent:
    def __init__(self, tools):
        # tools.call("lookup_bookings", customer_id="C-77") -> [{"booking_id", "slot", "notes"}, ...]
        self.tools = tools

    def respond(self, message: str) -> Reply:
        # status must be one of: done, declined, escalated, need_info, error
        return Reply("Not implemented yet.", "error")


def build_agent(tools):
    return ReschedAgent(tools)
