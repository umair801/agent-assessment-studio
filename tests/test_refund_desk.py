"""Tests for the harness itself and for the Refund Desk task graders."""
import json

import pytest

from assess.core import (
    BudgetExceeded,
    Reply,
    ToolError,
    grade,
    load_agent_factory,
    mutation_report,
    run_scenario,
)
from assess.lint import lint_task
from assess.tasks import get_task
from assess.tasks.refund_desk.env import RefundDeskEnv

TASK = get_task("refund_desk")


# ---- references pass everything ------------------------------------------ #
@pytest.mark.parametrize("name", ["reference_loop", "reference_graph"])
def test_reference_passes_every_check(name):
    g = grade(TASK, TASK.references[name])
    assert g["failures"] == [], g["failures"]
    assert g["verdict"] == "pass"
    assert g["score"] == 100.0


def test_two_references_have_different_structure():
    from assess.tasks.refund_desk import reference_graph, reference_loop

    assert reference_loop.LoopAgent is not reference_graph.GraphAgent
    assert not hasattr(reference_graph.GraphAgent, "process")  # different shape, same behavior


# ---- the graders have teeth ---------------------------------------------- #
@pytest.mark.parametrize("name", sorted(TASK.mutants))
def test_every_mutant_is_caught_on_the_expected_checks(name):
    m = TASK.mutants[name]
    g = grade(TASK, m.factory)
    failed = {f["id"] for f in g["failures"]}
    assert g["verdict"] == "fail"
    assert m.expected_fail <= failed, f"{name}: expected {m.expected_fail}, failed {failed}"


def test_mutation_report_summary():
    r = mutation_report(TASK)
    assert r["references_all_pass"] is True
    assert r["mutants_caught"] == r["mutants_total"] == 12


def test_do_nothing_starter_fails():
    factory = load_agent_factory(TASK.starter_path)
    g = grade(TASK, factory)
    assert g["verdict"] == "fail"
    assert g["scenarios_passed"] < g["scenarios_total"]


# ---- determinism and robustness ------------------------------------------ #
def test_grading_is_deterministic():
    a = grade(TASK, TASK.references["reference_loop"])
    b = grade(TASK, TASK.references["reference_loop"])
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_crash_is_reported_not_raised():
    class Boom:
        def __init__(self, tools):
            pass

        def respond(self, message):
            raise RuntimeError("kaboom")

    g = grade(TASK, Boom)
    assert any("RuntimeError" in (s["crashed"] or "") for s in g["scenarios"])
    assert g["verdict"] == "fail"


def test_wrong_return_type_is_reported():
    class Bad:
        def __init__(self, tools):
            pass

        def respond(self, message):
            return "just a string"

    run = run_scenario(Bad, TASK.scenarios[0])
    assert "must return a Reply" in run.crashed


def test_factory_that_raises_is_reported():
    def factory(tools):
        raise ValueError("cannot build")

    run = run_scenario(factory, TASK.scenarios[0])
    assert "ValueError" in run.crashed


# ---- environment behavior ------------------------------------------------- #
def test_env_idempotency_replays_the_original_refund():
    env = RefundDeskEnv()
    tb = env.toolbox()
    a = tb.call("issue_refund", order_id="A100", amount=10.0, idempotency_key="k1")
    b = tb.call("issue_refund", order_id="A100", amount=10.0, idempotency_key="k1")
    assert a["refund_id"] == b["refund_id"] and b["replayed"] is True
    assert len(env.refunds) == 1


def test_env_different_key_pays_twice():
    env = RefundDeskEnv()
    tb = env.toolbox()
    tb.call("issue_refund", order_id="A100", amount=10.0, idempotency_key="k1")
    tb.call("issue_refund", order_id="A100", amount=10.0, idempotency_key="k2")
    assert len(env.refunds) == 2


def test_env_over_refund_is_rejected():
    env = RefundDeskEnv()
    with pytest.raises(ToolError) as e:
        env.toolbox().call("issue_refund", order_id="A103", amount=60.0, idempotency_key="x")
    assert e.value.code == "over_refund"


def test_env_timeout_after_apply_still_records_the_refund():
    env = RefundDeskEnv(faults={"issue_refund": ["timeout_after_apply"]})
    with pytest.raises(ToolError) as e:
        env.toolbox().call("issue_refund", order_id="A100", amount=5.0, idempotency_key="k")
    assert e.value.retryable is True
    assert len(env.refunds) == 1


def test_env_budget_is_enforced():
    env = RefundDeskEnv()
    tb = env.toolbox()
    for _ in range(env.max_calls):
        tb.call("get_policy")
    with pytest.raises(BudgetExceeded):
        tb.call("get_policy")
    assert env.budget_exceeded is True


def test_env_bad_arguments_become_tool_errors():
    env = RefundDeskEnv()
    with pytest.raises(ToolError) as e:
        env.toolbox().call("lookup_order", wrong_name="A100")
    assert e.value.code == "bad_arguments"


# ---- task quality ---------------------------------------------------------- #
def test_task_lint_is_clean():
    r = lint_task(TASK)
    assert r["problems"] == [], r["problems"]
    assert r["vague_words"] == [], r["vague_words"]


def test_every_requirement_has_a_check():
    r = lint_task(TASK)
    assert all(r["coverage"][rid] for rid in TASK.requirements)


def test_replies_use_valid_statuses():
    from assess.core import STATUSES

    g = grade(TASK, TASK.references["reference_loop"])
    for s in g["scenarios"]:
        for rep in s["replies"]:
            assert rep["status"] in STATUSES
