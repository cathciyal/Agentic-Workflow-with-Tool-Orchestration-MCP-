import argparse, asyncio, json, sys, time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))          # so we can import agent.py
from agent import run_agent, MODEL


def check(task, result):
    """PASS only if: all expected items present, no not_expected items present,
    and all expected tools were called."""
    answer = (result["answer"] or "").lower()
    missing = [e for e in task["expected"] if e.lower() not in answer]
    wrong = [n for n in task.get("not_expected", []) if n.lower() in answer]
    called = [c.split("(")[0] for c in result["tool_calls"]]
    missing_tools = [t for t in task.get("expected_tools", []) if t not in called]
    reasons = []
    if missing:
        reasons.append(f"answer missing {missing}")
    if wrong:
        reasons.append(f"answer contains wrong claim {wrong}")
    if missing_tools:
        reasons.append(f"tools not called {missing_tools}")
    return not reasons, "; ".join(reasons)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default=MODEL)
    p.add_argument("--tasks", default="tasks.jsonl", help="task file inside eval/")
    p.add_argument("--limit", type=int, help="run only the first N tasks")
    args = p.parse_args()

    name = Path(args.tasks).stem                   # "tasks" or "holdout"
    lines = (HERE / args.tasks).read_text(encoding="utf-8").splitlines()
    tasks = [json.loads(l) for l in lines if l.strip()][: args.limit]

    results = []
    for t in tasks:
        start = time.time()
        try:
            r = asyncio.run(run_agent(t["task"], model=args.model, verbose=False))
        except Exception as e:
            r = {"answer": f"CRASH: {e}", "tool_calls": []}
        ok, reason = check(t, r)
        secs = round(time.time() - start, 1)
        print(f"Task {t['id']:>2}  {'PASS' if ok else 'FAIL'}  ({secs}s)  {reason}")
        results.append({**t, "passed": ok, "reason": reason, "seconds": secs,
                        "tool_calls": r["tool_calls"], "answer": r["answer"]})

    passed = sum(r["passed"] for r in results)
    total = len(results)
    score = f"{passed}/{total} = {passed / total:.0%}"
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    print(f"\n{'-' * 30}\nSet: {name}\nModel: {args.model}\nPassed: {score}")

    (HERE / f"results_{name}.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    with open(HERE / f"failures_{name}.md", "w", encoding="utf-8") as f:
        f.write(f"# Failures - {name} - {stamp} - {args.model} - {score}\n\n")
        for r in results:
            if not r["passed"]:
                f.write(f"## Task {r['id']}: {r['task']}\n"
                        f"- Tool calls: {r['tool_calls']}\n"
                        f"- Expected: {r['expected']}\n"
                        f"- Reason: {r['reason']}\n"
                        f"- Answer: {r['answer']}\n"
                        f"- Fix idea: \n\n")

    with open(HERE / "history.csv", "a", encoding="utf-8") as f:
        f.write(f"{stamp},{name},{args.model},{passed},{total}\n")


if __name__ == "__main__":
    main()