"""Core of the assessment harness.

A task is a set of scenarios. Each scenario builds a fresh simulated tool
environment, feeds the agent one or more customer messages, and then runs
behavior checks over what the agent did (its tool calls, the final state of the
environment, and its replies). Nothing here looks at how the agent is written,
so any design that behaves correctly passes.

Everything is deterministic: no network, no clock, no model calls.
"""
from __future__ import annotations

import copy
import importlib.util
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


# --------------------------------------------------------------------------- #
# Tool errors the agent can see
# --------------------------------------------------------------------------- #
class ToolError(Exception):
    def __init__(self, code: str, message: str = "", retryable: bool = False):
        super().__init__(f"{code}: {message}" if message else code)
        self.code = code
        self.message = message
        self.retryable = retryable


class ToolTimeout(ToolError):
    def __init__(self, message: str = "tool timed out"):
        super().__init__("timeout", message, retryable=True)


class BudgetExceeded(ToolError):
    def __init__(self, limit: int):
        super().__init__(
            "budget_exceeded",
            f"more than {limit} tool calls in one scenario",
            retryable=False,
        )


# --------------------------------------------------------------------------- #
# What the agent returns
# --------------------------------------------------------------------------- #
STATUSES = ("done", "declined", "escalated", "need_info", "error")


@dataclass
class Reply:
    text: str
    status: str  # one of STATUSES


# --------------------------------------------------------------------------- #
# Simulated environment
# --------------------------------------------------------------------------- #
@dataclass
class CallRecord:
    seq: int
    turn: int
    tool: str
    args: dict
    ok: bool
    result: Any = None
    error: Optional[str] = None
    retryable: bool = False

    def summary(self) -> str:
        args = ", ".join(f"{k}={v!r}" for k, v in self.args.items())
        outcome = "ok" if self.ok else f"ERROR {self.error}"
        return f"#{self.seq} (turn {self.turn}) {self.tool}({args}) -> {outcome}"


class ToolBox:
    """The only handle an agent gets on the outside world."""

    def __init__(self, env: "SimEnv"):
        self._env = env

    @property
    def specs(self) -> dict:
        return dict(self._env.tools)

    @property
    def names(self) -> list:
        return list(self._env.tools)

    def call(self, name: str, **args) -> Any:
        return self._env.call(name, **args)


class SimEnv:
    """Base class for a deterministic tool environment.

    Subclasses define `tools` (name -> description) and one method `t_<name>`
    per tool. `faults` maps a tool name to a queue of faults, one consumed per
    call: "timeout" (not applied) or any other string the tool understands,
    for example "timeout_after_apply".
    """

    tools: dict = {}
    max_calls: int = 20

    def __init__(self, faults: Optional[dict] = None):
        self.faults = {k: list(v) for k, v in (faults or {}).items()}
        self.calls: list = []
        self.turn = 0
        self.budget_exceeded = False

    def toolbox(self) -> ToolBox:
        return ToolBox(self)

    def _next_fault(self, name: str) -> Optional[str]:
        queue = self.faults.get(name)
        return queue.pop(0) if queue else None

    def _record(self, name, args, ok, result=None, error=None, retryable=False):
        self.calls.append(
            CallRecord(
                seq=len(self.calls) + 1,
                turn=self.turn,
                tool=name,
                args=copy.deepcopy(args),
                ok=ok,
                result=copy.deepcopy(result),
                error=error,
                retryable=retryable,
            )
        )

    def call(self, name: str, **args) -> Any:
        if len(self.calls) >= self.max_calls:
            self.budget_exceeded = True
            raise BudgetExceeded(self.max_calls)
        if name not in self.tools:
            self._record(name, args, False, error="unknown_tool")
            raise ToolError("unknown_tool", f"no tool named {name!r}")
        fault = self._next_fault(name)
        try:
            if fault == "timeout":
                raise ToolTimeout()
            result = getattr(self, "t_" + name)(fault=fault, **args)
        except ToolError as e:
            self._record(name, args, False, error=e.code, retryable=e.retryable)
            raise
        except TypeError as e:
            err = ToolError("bad_arguments", str(e))
            self._record(name, args, False, error=err.code)
            raise err
        self._record(name, args, True, result=result)
        return copy.deepcopy(result)


# --------------------------------------------------------------------------- #
# Runs, checks, scenarios, tasks
# --------------------------------------------------------------------------- #
@dataclass
class Run:
    scenario_id: str
    env: SimEnv
    replies: list
    crashed: Optional[str] = None

    @property
    def calls(self) -> list:
        return self.env.calls

    def calls_to(self, tool: str) -> list:
        return [c for c in self.env.calls if c.tool == tool]

    def last(self) -> Optional[Reply]:
        return self.replies[-1] if self.replies else None

    def trace(self) -> list:
        return [c.summary() for c in self.env.calls]


@dataclass
class Check:
    id: str  # short id, prefixed with the scenario id when graded
    req: str  # requirement id from the task instructions, e.g. "R3"
    text: str  # what the check verifies, in plain words
    fn: Callable[[Run], Any]  # returns bool or (bool, evidence)
    level: str = "must"  # "must" or "should"


@dataclass
class Scenario:
    id: str
    title: str
    tag: str  # happy_path, edge_case, failure_handling, safety, multi_turn
    turns: list
    make_env: Callable[[], SimEnv]
    checks: list = field(default_factory=list)


@dataclass
class Mutant:
    name: str
    description: str
    factory: Callable
    expected_fail: set  # check ids (scenario-prefixed) that must fail
    req: str = ""


@dataclass
class Task:
    id: str
    title: str
    level: str
    est_minutes: str
    summary: str
    requirements: dict  # "R1" -> text
    scenarios: list
    references: dict  # name -> factory
    mutants: dict  # name -> Mutant
    starter_path: str
    instructions_path: str
    tools_doc: dict = field(default_factory=dict)


def _auto_checks(scenario_id: str) -> list:
    return [
        Check(
            "no_crash",
            "R0",
            "The agent finished every turn without raising an exception.",
            lambda run: (
                run.crashed is None,
                run.crashed or "",
            ),
        ),
        Check(
            "within_budget",
            "R0",
            "The agent stayed within the tool call budget of 20 calls.",
            lambda run: (
                not run.env.budget_exceeded,
                f"{len(run.calls)} calls recorded, budget exceeded",
            ),
        ),
    ]


def run_scenario(factory: Callable, scenario: Scenario) -> Run:
    env = scenario.make_env()
    replies: list = []
    crashed = None
    try:
        agent = factory(env.toolbox())
        for i, message in enumerate(scenario.turns, 1):
            env.turn = i
            reply = agent.respond(message)
            if not isinstance(reply, Reply):
                crashed = (
                    f"respond() must return a Reply, got {type(reply).__name__}"
                )
                break
            replies.append(reply)
    except Exception as e:  # a crash is a finding, not a harness error
        crashed = f"{type(e).__name__}: {e}"
    return Run(scenario.id, env, replies, crashed)


def _evaluate(check: Check, run: Run):
    try:
        out = check.fn(run)
    except Exception as e:
        return False, f"check could not be evaluated: {type(e).__name__}: {e}"
    if isinstance(out, tuple):
        return bool(out[0]), str(out[1])
    return bool(out), ""


def grade(task: Task, factory: Callable) -> dict:
    scenario_results = []
    failures = []
    by_req = {
        rid: {"text": text, "passed": 0, "total": 0}
        for rid, text in task.requirements.items()
    }
    by_req.setdefault("R0", {"text": "Runs cleanly within budget", "passed": 0, "total": 0})
    weight_total = 0.0
    weight_passed = 0.0
    checks_total = 0
    checks_passed = 0
    for sc in task.scenarios:
        run = run_scenario(factory, sc)
        checks_out = []
        scenario_ok = True
        for chk in _auto_checks(sc.id) + list(sc.checks):
            ok, evidence = _evaluate(chk, run)
            weight = 1.0 if chk.level == "must" else 0.5
            weight_total += weight
            checks_total += 1
            full_id = f"{sc.id}.{chk.id}"
            if ok:
                weight_passed += weight
                checks_passed += 1
                evidence = ""
            else:
                if chk.level == "must":
                    scenario_ok = False
                if not evidence or evidence.startswith("check could not"):
                    evidence = (evidence + " | " if evidence else "") + " ; ".join(run.trace()) or "no tool calls"
                last = run.last()
                if last is not None:
                    evidence += f" | last reply: [{last.status}] {last.text}"
                failures.append(
                    {"id": full_id, "req": chk.req, "text": chk.text, "evidence": evidence}
                )
            bucket = by_req.setdefault(chk.req, {"text": "", "passed": 0, "total": 0})
            bucket["total"] += 1
            bucket["passed"] += 1 if ok else 0
            checks_out.append(
                {
                    "id": full_id,
                    "req": chk.req,
                    "text": chk.text,
                    "level": chk.level,
                    "passed": ok,
                    "evidence": evidence,
                }
            )
        scenario_results.append(
            {
                "id": sc.id,
                "title": sc.title,
                "tag": sc.tag,
                "passed": scenario_ok,
                "turns": list(sc.turns),
                "checks": checks_out,
                "replies": [{"text": r.text, "status": r.status} for r in run.replies],
                "trace": run.trace(),
                "crashed": run.crashed,
            }
        )
    must_failed = any(
        (not c["passed"]) and c["level"] == "must"
        for s in scenario_results
        for c in s["checks"]
    )
    return {
        "task": task.id,
        "score": round(100.0 * weight_passed / weight_total, 1) if weight_total else 0.0,
        "verdict": "fail" if must_failed else "pass",
        "checks_passed": checks_passed,
        "checks_total": checks_total,
        "scenarios_passed": sum(1 for s in scenario_results if s["passed"]),
        "scenarios_total": len(scenario_results),
        "scenarios": scenario_results,
        "by_requirement": by_req,
        "failures": failures,
    }


def mutation_report(task: Task) -> dict:
    """Prove the checks have teeth: references must pass, every mutant must fail."""
    refs = {}
    for name, factory in task.references.items():
        g = grade(task, factory)
        refs[name] = {
            "verdict": g["verdict"],
            "score": g["score"],
            "failed_checks": [f["id"] for f in g["failures"]],
        }
    muts = {}
    for name, m in task.mutants.items():
        g = grade(task, m.factory)
        failed = {f["id"] for f in g["failures"]}
        muts[name] = {
            "description": m.description,
            "req": m.req,
            "verdict": g["verdict"],
            "score": g["score"],
            "caught": bool(failed),
            "expected_fail": sorted(m.expected_fail),
            "expected_all_failed": m.expected_fail <= failed,
            "failed_checks": sorted(failed),
        }
    caught = sum(1 for m in muts.values() if m["caught"] and m["expected_all_failed"])
    return {
        "task": task.id,
        "references": refs,
        "mutants": muts,
        "mutants_total": len(muts),
        "mutants_caught": caught,
        "references_all_pass": all(r["verdict"] == "pass" for r in refs.values()),
    }


def load_agent_factory(path: str) -> Callable:
    """Load build_agent(tools) from a local Python file (CLI use only)."""
    spec = importlib.util.spec_from_file_location("candidate_agent", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "build_agent"):
        raise ValueError(f"{path} has no build_agent(tools) function")
    return module.build_agent
