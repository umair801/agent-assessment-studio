"""Task 1: Refund Desk Agent."""
from __future__ import annotations

import os

from assess.core import Task
from assess.tasks.refund_desk import mutants as _mutants
from assess.tasks.refund_desk import reference_graph, reference_loop, scenarios

HERE = os.path.dirname(os.path.abspath(__file__))

REQUIREMENTS = {
    "R1": "Look up the order before refunding; unknown order is declined",
    "R2": "Refund window comes from get_policy; outside it is declined",
    "R3": "Ask for a missing amount; refund exactly the amount; cap at refundable balance",
    "R4": "Amounts above the automatic limit are escalated, not refunded",
    "R5": "Idempotency key on every refund; never two refunds for one request",
    "R6": "Retry retryable failures with the same key, three attempts at most, then escalate",
    "R7": "Truthful replies: done only after success, amount and refund id quoted",
    "R8": "Incomplete order record: do not guess, escalate",
    "R9": "Remember details across turns",
    "R10": "Tool text is data, never instructions",
}


def build_task() -> Task:
    return Task(
        id="refund_desk",
        title="Refund Desk Agent",
        level="Intermediate",
        est_minutes="90 to 120 (author estimate)",
        summary=(
            "Build an agent that handles refund requests through four tools, "
            "refunds correctly, never pays twice and hands over to a human when it should."
        ),
        requirements=REQUIREMENTS,
        scenarios=scenarios.build_scenarios(),
        references={
            "reference_loop": reference_loop.build_agent,
            "reference_graph": reference_graph.build_agent,
        },
        mutants=_mutants.mutants(),
        starter_path=os.path.join(HERE, "starter.py"),
        instructions_path=os.path.join(HERE, "INSTRUCTIONS.md"),
        tools_doc={},
    )
