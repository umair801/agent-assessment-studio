"""Candidate report: the three questions the job post asks the author to answer, plus the lint.

The candidate (or reviewer) supplies minutes taken, unclear points, the hardest requirement
and perceived difficulty. The report adds what the tooling knows: lint findings for the
task text, and the grade of the submitted agent when one is given.
"""
from __future__ import annotations

from typing import Optional

from assess.core import Task
from assess.lint import lint_task

STATED_LEVELS = ("Intermediate", "Intermediate to advanced", "Advanced")
PERCEIVED = ("easier", "as stated", "harder")


def build_report(task: Task, minutes: Optional[int], unclear: list, hardest_req: Optional[str], perceived: Optional[str], grade_result: Optional[dict] = None) -> dict:
    problems = []
    if hardest_req and hardest_req not in task.requirements:
        problems.append(f"unknown requirement {hardest_req!r}")
    if perceived and perceived not in PERCEIVED:
        problems.append(f"perceived difficulty must be one of {PERCEIVED}")
    lint = lint_task(task)
    report = {
        "task": task.id,
        "stated_level": task.level,
        "author_estimate": task.est_minutes,
        "minutes_taken": minutes,
        "perceived_difficulty": perceived,
        "hardest_requirement": {"id": hardest_req, "text": task.requirements.get(hardest_req)} if hardest_req else None,
        "unclear_points": [u for u in unclear if u.strip()],
        "lint": lint,
        "input_problems": problems,
    }
    if grade_result:
        report["result"] = {
            "verdict": grade_result["verdict"],
            "score": grade_result["score"],
            "scenarios_passed": grade_result["scenarios_passed"],
            "scenarios_total": grade_result["scenarios_total"],
            "failed_requirements": sorted({f["req"] for f in grade_result["failures"]}),
        }
    report["revise_task_text"] = bool(report["unclear_points"]) or perceived == "harder"
    return report
