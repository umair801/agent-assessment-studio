"""Task quality lint: is the task fair, covered and unambiguous?

Three checks, all offline:
1. Coverage: every requirement in the task has at least one check.
2. No hidden rules: every check maps to a requirement that the candidate-facing
   instructions actually state (so nothing is graded that was never asked).
3. Wording: flags vague words in the instructions that make a requirement
   untestable ("appropriate", "reasonable", ...).
"""
from __future__ import annotations

import re

from assess.core import Task

VAGUE = [
    "appropriate", "appropriately", "reasonable", "reasonably", "as needed", "etc",
    "properly", "sensible", "sensibly", "good", "nice", "some", "quickly", "fast",
    "robust", "gracefully", "intelligent", "smart", "should handle", "try to",
]


def lint_task(task: Task) -> dict:
    with open(task.instructions_path, encoding="utf-8") as fh:
        text = fh.read()

    stated = set(re.findall(r"\*\*(R\d+)\.\*\*", text))
    covered: dict = {}
    for sc in task.scenarios:
        for chk in sc.checks:
            covered.setdefault(chk.req, []).append(f"{sc.id}.{chk.id}")

    problems = []
    for rid in task.requirements:
        if rid not in stated:
            problems.append({"kind": "requirement_not_in_instructions", "req": rid})
        if rid not in covered:
            problems.append({"kind": "requirement_without_check", "req": rid})
    for rid, ids in covered.items():
        if rid not in task.requirements:
            problems.append({"kind": "check_for_unstated_requirement", "req": rid, "checks": ids})

    vague_hits = []
    for n, line in enumerate(text.splitlines(), 1):
        low = line.lower()
        for word in VAGUE:
            if re.search(rf"\b{re.escape(word)}\b", low):
                vague_hits.append({"line": n, "word": word, "text": line.strip()[:120]})

    return {
        "task": task.id,
        "requirements": len(task.requirements),
        "checks": sum(len(sc.checks) for sc in task.scenarios),
        "coverage": {rid: covered.get(rid, []) for rid in task.requirements},
        "problems": problems,
        "vague_words": vague_hits,
        "clean": not problems and not vague_hits,
    }
