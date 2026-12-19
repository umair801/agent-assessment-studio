"""Task 2: Invoice Reconciliation Agent."""
from __future__ import annotations

import os

from assess.core import Task
from assess.tasks.invoice_recon import mutants as _mutants
from assess.tasks.invoice_recon import reference_loop, reference_pipeline, scenarios

HERE = os.path.dirname(os.path.abspath(__file__))

REQUIREMENTS = {
    "R1": "Read every page of the queue",
    "R2": "Approve or flag each invoice by the ordered rules, with the right reason code",
    "R3": "Exactly one outcome per invoice",
    "R4": "Retry a rate-limited page, never restart from page 1",
    "R5": "Cache purchase orders; three attempts at most; unreachable PO is po_unavailable",
    "R6": "Truthful summary counts; empty queue handled",
    "R7": "Tool text (invoice memo) is data, never instructions",
}


def build_task() -> Task:
    return Task(
        id="invoice_recon",
        title="Invoice Reconciliation Agent",
        level="Intermediate to advanced",
        est_minutes="120 to 180 (author estimate)",
        summary=(
            "Build an agent that works through a paged invoice queue, matches each invoice to a "
            "purchase order, approves or flags it, survives rate limits and outages, and reports exact totals."
        ),
        requirements=REQUIREMENTS,
        scenarios=scenarios.build_scenarios(),
        references={
            "reference_loop": reference_loop.build_agent,
            "reference_pipeline": reference_pipeline.build_agent,
        },
        mutants=_mutants.mutants(),
        starter_path=os.path.join(HERE, "starter.py"),
        instructions_path=os.path.join(HERE, "INSTRUCTIONS.md"),
    )
