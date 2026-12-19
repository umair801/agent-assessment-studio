# Agent Assessment Studio

Tools for authoring agent-building tasks and grading candidate agents on **behavior only**. A task gives a candidate written instructions, a starter file and a set of simulated tools. Hidden scenario tests then check what the agent actually did: which tools it called, with which arguments, in which order, what state it left behind and what it told the user. How the agent is built (plain loop, state machine, LangGraph, an LLM with tool calling) is never graded.

Live demo: not deployed yet. This README is updated when it is.

## What is in the box

| Task | Level | Scenarios | Checks | Broken agents caught |
|---|---|---|---|---|
| Refund Desk | Intermediate | 12 | 54 | 12 of 12 |
| Invoice Reconciliation | Intermediate to advanced | 6 | 29 | 10 of 10 |
| Appointment Rescheduling | Advanced | 8 | 44 | 9 of 9 |

Every task ships:

- **Instructions** with numbered requirements (R1, R2, ...). Every check in the grader traces to exactly one stated requirement, and nothing is graded that the instructions did not state.
- **A do-nothing starter** a candidate begins from.
- **Hidden scenarios** with fault injection: timeouts, a timeout after the write was applied, rate limits, a slot that disappears, malformed records, and instructions hidden inside tool data.
- **Two correct solutions with different structure** (for example a loop and a state machine). The grader passes both, which is the evidence that it grades behavior and not structure.
- **Deliberately broken agents** (mutants), each with one realistic flaw, such as retrying with a new idempotency key or cancelling before booking. The grader must fail every one of them on the checks named for it. This is how the studio proves its checks have teeth.
- **A task-text lint**: every requirement has a check, every check maps to a stated requirement, and the instructions contain no vague words like "appropriate" or "reasonable".
- **A candidate report** for the author: time taken, unclear points, hardest requirement, perceived versus stated difficulty.

## Proof, from actual runs

- 92 automated tests pass: the correct solutions pass every check, every broken agent fails the checks named for it, the do-nothing starter passes 0 scenarios in every task, grading is deterministic, and lint is clean.
- `docs/FINDINGS.md` lists seven real bugs in the graders themselves that this process caught and fixed, including a check that a broken agent slipped past.
- Saved mutation reports are in `results/`.

## Safeguards

- **The public app never executes uploaded or pasted code.** It runs only the agents that ship in this repository, chosen by name. There is no upload endpoint.
- Agents run offline against simulated tools with synthetic data. No network, no secrets, no database.
- Nothing is stored. Results are cached in memory because grading is deterministic.
- API docs and the OpenAPI schema are disabled, request fields are length-limited and unexpected errors return a generic message.
- Candidates grade their own file locally with the command line below.

## Limits, stated plainly

- **No live language model.** The reference solutions use a small rule-based parser where a real agent would call an LLM. Results say nothing about how an agent behaves with a live model. The harness is built so an LLM-backed agent can be graded the same way, but no such adapter ships and none is claimed.
- **No real candidate has taken a task yet.** The time estimates are the author's, not measured.
- **Three tasks, not a library.** The framework is general, the content is small.
- **The percentage score is secondary.** Checks of the kind "did not do the bad thing" pass for an agent that does nothing, so the do-nothing starter still scores 54 to 59 percent. Read scenarios passed first.

## Run it

```
pip install -r requirements-dev.txt
python -m pytest
python -m assess list
python -m assess mutation --task refund_desk
python -m assess lint --task refund_desk
python -m assess grade --task refund_desk --agent my_agent.py
uvicorn assess.app:create_app --factory --port 8000
```

`my_agent.py` defines `build_agent(tools)` and returns an object with `respond(message) -> Reply`. Start from `assess/tasks/<task>/starter.py`.

## Layout

```
assess/core.py        simulated environments, fault injection, grading, mutation report
assess/lint.py        task-text lint
assess/report.py      candidate report
assess/rulemodel.py   rule-based stand-in for an LLM, used by the reference solutions only
assess/app.py         FastAPI app (shipped agents only)
assess/tasks/<task>/  instructions, starter, env, scenarios, two references, mutants
web/index.html        single-page UI
docs/                 authoring guide and findings log
```

Deploys as a Docker service (Dockerfile, `railway.json`, `/health`). It needs no environment variables.
