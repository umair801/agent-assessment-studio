"""Task registry. Each task package exposes build_task()."""
from __future__ import annotations

from assess.core import Task


def _load() -> dict:
    from assess.tasks import appointment_resched, invoice_recon, refund_desk

    tasks = {
        "refund_desk": refund_desk.build_task(),
        "invoice_recon": invoice_recon.build_task(),
        "appointment_resched": appointment_resched.build_task(),
    }
    return tasks


_CACHE: dict = {}


def all_tasks() -> dict:
    if not _CACHE:
        _CACHE.update(_load())
    return _CACHE


def get_task(task_id: str) -> Task:
    tasks = all_tasks()
    if task_id not in tasks:
        raise KeyError(f"unknown task {task_id!r}; available: {', '.join(tasks)}")
    return tasks[task_id]
