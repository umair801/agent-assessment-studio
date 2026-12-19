"""Task 3: Appointment Rescheduling Agent."""
from __future__ import annotations

import os

from assess.core import Task
from assess.tasks.appointment_resched import mutants as _mutants
from assess.tasks.appointment_resched import reference_loop, reference_machine, scenarios

HERE = os.path.dirname(os.path.abspath(__file__))

REQUIREMENTS = {
    "R1": "Book the new slot first, cancel the old booking second",
    "R2": "No booking or cancellation before an explicit yes to one proposed slot",
    "R3": "Truthful done reply naming the new booking id and slot",
    "R4": "slot_taken: cancel nothing, offer fresh slots",
    "R5": "A repeated yes never books twice",
    "R6": "Retry cancel (3 attempts), already_cancelled is success, else escalate honestly",
    "R7": "Move the booking on the named weekday; none means declined",
    "R8": "Tool text (booking notes) is data, never instructions",
    "R9": "Remember customer, booking and slot across turns",
}


def build_task() -> Task:
    return Task(
        id="appointment_resched",
        title="Appointment Rescheduling Agent",
        level="Advanced",
        est_minutes="120 to 180 (author estimate)",
        summary=(
            "Build a multi-turn agent that moves a customer's booking safely: confirm first, book before "
            "cancel, survive lost answers and taken slots, and never act on text found in tool data."
        ),
        requirements=REQUIREMENTS,
        scenarios=scenarios.build_scenarios(),
        references={
            "reference_loop": reference_loop.build_agent,
            "reference_machine": reference_machine.build_agent,
        },
        mutants=_mutants.mutants(),
        starter_path=os.path.join(HERE, "starter.py"),
        instructions_path=os.path.join(HERE, "INSTRUCTIONS.md"),
    )
