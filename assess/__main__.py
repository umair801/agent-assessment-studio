"""Command line: grade a candidate file, run the mutation report, lint a task.

    python -m assess list
    python -m assess grade --task refund_desk --agent starter.py
    python -m assess mutation --task refund_desk
    python -m assess lint --task refund_desk
"""
from __future__ import annotations

import argparse
import json
import sys

from assess.core import grade, load_agent_factory, mutation_report
from assess.lint import lint_task
from assess.tasks import all_tasks, get_task


def _print_grade(g: dict) -> None:
    print(f"Task {g['task']}: {g['verdict'].upper()}  score {g['score']}  "
          f"checks {g['checks_passed']}/{g['checks_total']}  scenarios {g['scenarios_passed']}/{g['scenarios_total']}")
    for rid, b in g["by_requirement"].items():
        if b["total"]:
            mark = "ok " if b["passed"] == b["total"] else "FAIL"
            print(f"  {mark} {rid}: {b['passed']}/{b['total']}  {b['text']}")
    for f in g["failures"]:
        print(f"\n  FAILED {f['id']} ({f['req']}): {f['text']}\n    {f['evidence']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="assess")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for name in ("grade", "mutation", "lint"):
        p = sub.add_parser(name)
        p.add_argument("--task", required=True)
        if name == "grade":
            p.add_argument("--agent", required=True)
            p.add_argument("--json", action="store_true")
        if name in ("mutation", "lint"):
            p.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.cmd == "list":
        for t in all_tasks().values():
            print(f"{t.id}\t{t.level}\t{t.title}")
        return 0
    task = get_task(args.task)
    if args.cmd == "grade":
        g = grade(task, load_agent_factory(args.agent))
        print(json.dumps(g, indent=2)) if args.json else _print_grade(g)
        return 0 if g["verdict"] == "pass" else 1
    if args.cmd == "mutation":
        r = mutation_report(task)
        if args.json:
            print(json.dumps(r, indent=2))
        else:
            print(f"References all pass: {r['references_all_pass']}")
            for n, m in r["mutants"].items():
                print(f"  {'caught' if m['caught'] and m['expected_all_failed'] else 'MISSED'}  {n}: {m['description']}")
            print(f"Mutants caught: {r['mutants_caught']}/{r['mutants_total']}")
        return 0 if r["references_all_pass"] and r["mutants_caught"] == r["mutants_total"] else 1
    if args.cmd == "lint":
        r = lint_task(task)
        print(json.dumps(r, indent=2)) if args.json else print(
            f"requirements {r['requirements']}, checks {r['checks']}, problems {len(r['problems'])}, vague words {len(r['vague_words'])}"
        )
        for p in r["problems"]:
            print("  problem:", p)
        for v in r["vague_words"]:
            print("  vague:", v)
        return 0 if r["clean"] else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
