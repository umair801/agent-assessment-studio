"""The same four guarantees for every task: references pass, mutants are caught, starter fails, lint is clean."""
import pytest

from assess.core import grade, load_agent_factory, mutation_report
from assess.lint import lint_task
from assess.report import build_report
from assess.tasks import all_tasks, get_task

IDS = sorted(all_tasks())
PAIRS = [(t, r) for t in IDS for r in sorted(get_task(t).references)]
MUTANTS = [(t, m) for t in IDS for m in sorted(get_task(t).mutants)]


def test_three_tasks_registered():
    assert IDS == ["appointment_resched", "invoice_recon", "refund_desk"]


@pytest.mark.parametrize("task_id,ref", PAIRS)
def test_reference_passes_every_check(task_id, ref):
    task = get_task(task_id)
    g = grade(task, task.references[ref])
    assert g["failures"] == [], g["failures"]
    assert g["verdict"] == "pass" and g["score"] == 100.0


@pytest.mark.parametrize("task_id,name", MUTANTS)
def test_mutant_caught_on_expected_checks(task_id, name):
    task = get_task(task_id)
    m = task.mutants[name]
    g = grade(task, m.factory)
    failed = {f["id"] for f in g["failures"]}
    assert g["verdict"] == "fail"
    assert m.expected_fail <= failed, f"{name}: expected {m.expected_fail}, failed {failed}"


@pytest.mark.parametrize("task_id", IDS)
def test_mutation_report_all_caught(task_id):
    r = mutation_report(get_task(task_id))
    assert r["references_all_pass"] is True
    assert r["mutants_caught"] == r["mutants_total"]


@pytest.mark.parametrize("task_id", IDS)
def test_starter_fails(task_id):
    task = get_task(task_id)
    g = grade(task, load_agent_factory(task.starter_path))
    assert g["verdict"] == "fail"
    assert g["scenarios_passed"] == 0


@pytest.mark.parametrize("task_id", IDS)
def test_lint_is_clean(task_id):
    r = lint_task(get_task(task_id))
    assert r["problems"] == [], r["problems"]
    assert r["vague_words"] == [], r["vague_words"]


@pytest.mark.parametrize("task_id", IDS)
def test_grading_is_deterministic(task_id):
    task = get_task(task_id)
    ref = sorted(task.references)[0]
    a = grade(task, task.references[ref])
    b = grade(task, task.references[ref])
    assert a == b


def test_candidate_report():
    task = get_task("invoice_recon")
    g = grade(task, load_agent_factory(task.starter_path))
    r = build_report(task, 140, ["What counts as a duplicate?"], "R5", "harder", g)
    assert r["revise_task_text"] is True
    assert r["result"]["verdict"] == "fail"
    assert r["hardest_requirement"]["id"] == "R5"
    bad = build_report(task, None, [], "R99", "weird")
    assert len(bad["input_problems"]) == 2
