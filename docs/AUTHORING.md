# Authoring a new task

1. **Write the requirements first.** Number them R1, R2, ... in `INSTRUCTIONS.md` as `**R1.** ...`. State exact tool names, argument names, reply statuses and counts. Avoid words the lint flags as vague. R0 (no crash, within the call budget) is added to every scenario automatically.
2. **Build the simulated environment** (`env.py`) as a `SimEnv` subclass. Tools are methods named `t_<tool>(..., fault=None)`. Queue faults per tool: `timeout` (nothing applied), `timeout_after_apply` (applied, answer lost), or a tool-specific fault. Keep data synthetic and deterministic.
3. **Write scenarios** (`scenarios.py`). Each scenario has the customer turns, an environment factory and checks. Each check names the one requirement it verifies. Give every negative check ("did not do X") a positive partner ("and still did Y"), or a do-nothing agent will pass it.
4. **Write two correct solutions with different structure.** Both must pass every check. If you cannot write a second one in a different shape, the checks probably test structure.
5. **Write mutants**, one realistic flaw each, with the check ids that must fail. A mutant that escapes shows a check that is too weak.
6. **Register the task** in `assess/tasks/__init__.py` and run `python -m pytest`. The generic tests cover references, mutants, starter, lint and determinism for every registered task.
7. **Record what you found.** Any grader bug the tests caught goes in `docs/FINDINGS.md`.
