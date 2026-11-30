# Agentic Workflow with Tool Orchestration (MCP)

A local QA agent that checks whether code meets its specification.
A Llama 3.1 model (via Ollama) plans multi-step workflows and calls three tools
exposed by a local **MCP server**: search the specs, run the tests and read the results.
A repeatable evaluation measures how reliably the agent answers, and logs every failure.

**Tech stack:** Python · Ollama (Llama 3.1 8B) · MCP Python SDK (v1) · pytest

---

## How it works

```
Ollama (Llama 3.1)  <-->  agent.py (host + MCP client)  <-->  server.py (MCP server)
     HTTP                                                   MCP over stdin/stdout
                                                                    |
                                                                    v
                                                    sandbox/  (specs, code, tests)
```

1. `agent.py` starts `server.py` and connects to it as an MCP client.
2. It fetches the tool list (`tools/list`) and passes it to Llama with the user's question.
3. Llama replies with a tool call, e.g. `search_specs("login")`.
4. The MCP client sends the call to the server (`tools/call`), and the server runs the function.
5. The result is added to the conversation, and Llama decides the next step.
6. The loop repeats (max 8 steps) until Llama answers without a tool call.

**The LLM decides, the client calls, the server executes.**

### Tools (`server.py`)

| Tool | What it does |
|---|---|
| `search_specs(query)` | Finds matching spec files, including the `Tests:` line with the test file to run |
| `run_tests(test_file)` | Runs pytest on one test file (or `tests` for all) and saves the output |
| `read_results()` | Returns the output of the last test run |

`run_tests` only accepts paths inside `sandbox/`.

---

## Project structure

```
agent-mcp/
├── agent.py              # agent loop: Ollama + MCP client
├── server.py             # MCP server with the 3 tools
├── requirements.txt
├── sandbox/              # demo project the agent checks (not an isolated sandbox)
│   ├── pytest.ini
│   ├── specs/            # expected behaviour: login.md, payment.md, cart.md
│   ├── src/              # real code (one bug per feature, planted on purpose)
│   └── tests/            # real pytest tests
└── eval/
    ├── run_eval.py       # runs tasks, scores them, logs failures
    ├── tasks.jsonl       # dev set: 20 reference tasks
    ├── holdout.jsonl     # held-out set: 20 new tasks in the same style
    ├── must_fail.jsonl   # known limitations (expected to fail)
    ├── results_*.json    # full answers and tool calls per run
    ├── failures_*.md     # failure log per run
    └── history.csv       # score history across runs
```

The sandbox has 9 tests: 6 pass and 3 fail on purpose
(`test_lockout`, `test_refund_limit`, `test_max_quantity`). The planted bugs give the
evaluation a known ground truth.

---

## Setup (Windows / PowerShell)

1. Install [Ollama](https://ollama.com) and pull the model:
   ```powershell
   ollama pull llama3.1:8b
   ```
2. Create and activate a virtual environment, then install the dependencies:
   ```powershell
   python -m venv venv
   venv\Scripts\Activate
   python -m pip install -r requirements.txt
   ```
   > The code uses **MCP SDK v1** (`from mcp.server.fastmcp import FastMCP`).
   > MCP v2 renamed this API, so keep `mcp[cli]<2`.
3. Check the sandbox (expect `3 failed, 6 passed`):
   ```powershell
   cd sandbox; pytest -q; cd ..
   ```

## Usage

Ask the agent a question:
```powershell
python agent.py "Does the payment feature meet its spec?"
```

Example output:
```
[step 1] -> search_specs({'query': 'payment'})
[step 2] -> run_tests({'test_file': 'tests/test_payment.py'})
[step 3] -> read_results({})

FINAL ANSWER:
The payment feature does not meet its spec. test_refund_limit fails,
breaking the rule 'A refund may not exceed the original payment amount.'
```

Run the evaluation:
```powershell
python eval/run_eval.py                           # dev set
python eval/run_eval.py --tasks holdout.jsonl     # held-out set
python eval/run_eval.py --model llama3.2:3b       # compare models
python eval/run_eval.py --limit 3                 # quick check
```

---

## Evaluation

Each task defines:
- `expected`: phrases the answer must contain
- `not_expected`: phrases it must **not** contain (catches wrong claims such as "does not pass")
- `expected_tools`: tools that must have been called (catches correct-looking guesses)

A task passes only if all three checks pass. Settings: `temperature=0`, `seed=42`.

### Results (llama3.1:8b, CPU)

| Run | Change | Dev set (20) |
|---|---|---|
| 1 | Baseline prompt (always run tests) | 14/20 (70%) |
| 2 | 3-branch prompt (spec-only branch first) | 12/20 (60%), a regression |
| 3 | Keyword-based prompt + tool fixes + argument logging | 20/20 (100%) |

| Held-out set (20) | _TBD: fill in after a single run_ |
|---|---|

> The dev-set score is optimistic: the prompt was tuned on those tasks.
> The held-out score is the more honest number.

### Failures found and fixed

| Problem | Station at fault | Fix |
|---|---|---|
| Model wrote the tool call as plain text | Model | Fallback parser for JSON tool calls in text |
| Wrong argument name (`test_file` vs `target`) silently ran all tests | Tool design | Renamed parameter to `test_file`, removed the default |
| Passing test names hidden by `pytest -q` | Tool output | Switched to `-v --tb=short` |
| Subprocess hung on Windows | Tool | `stdin=subprocess.DEVNULL` + timeout |
| Ran tests for spec-only questions | Prompt | Separate rules for spec questions and test questions |
| `"refunds"` didn't match `"refund"` | Tool | Strip a trailing "s" from search words |
| Repeated invalid `run_tests` calls until max steps | Tool error message | Error now lists valid test files |
| `0.50` vs `0.5` marked as wrong | Evaluation | Looser expected value |
| "does not pass" counted as a pass | Evaluation | Added `not_expected` |

Debugging rule used: **① tool output → ② agent's use of it → ③ evaluation's judgement.**
Fix the first station that is wrong.

---

## Limitations

- **Keyword routing:** the prompt decides whether to run tests based on English keywords
  (test, pass, fail, meet). Questions phrased differently, or in German, can skip the tests
  (see `eval/must_fail.jsonl`).
- **No code access:** the agent cannot read or edit `src/` files; it only sees specs and test results.
- **Not a real sandbox:** tests run on the host machine with normal permissions.
- **Simple spec search:** keyword matching, no stemming or embeddings.
- **Small benchmark:** 20 + 20 tasks on a toy project; scores can vary between runs.

## Possible next steps

- Run the tests in Docker (no network, read-only filesystem, time limit)
- Add `read_file` / `write_file` tools so the agent can propose and verify fixes
- Replace keyword routing with a more robust approach (larger model, or an explicit planning step)
- Embedding-based spec search
- Port the loop to LangGraph, or migrate to MCP SDK v2
