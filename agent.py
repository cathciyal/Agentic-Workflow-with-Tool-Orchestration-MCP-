import asyncio, json, sys
from pathlib import Path
from ollama import AsyncClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MODEL = "llama3.1:8b"
MAX_STEPS = 8
HERE = Path(__file__).parent

SYSTEM_PROMPT = """You are a QA agent that checks code against its specs.

RULE 1 - If the question contains any of these words: test, tests, pass, fail, meet
  you MUST run the tests:
  1. Call search_specs to find the 'Tests:' line (skip this if a test name is given).
  2. Call run_tests with that ONE test file (use 'tests' for the whole project
     or when the question names a single test).
  3. Call read_results.
  4. Answer with exact test names (e.g. test_vat), never the rule text,
     and say which spec rule each failure breaks.

RULE 2 - Otherwise the question is only about the spec (a rule, number, or file):
  call search_specs and answer directly. Do NOT run tests.

Answer exactly the question asked. Never guess - use the tools.
When done, reply with the final answer and no tool call."""


def to_ollama_tools(mcp_tools):
    """Convert MCP tool descriptions into the format Ollama expects."""
    return [
        {"type": "function",
         "function": {"name": t.name,
                      "description": t.description or "",
                      "parameters": t.inputSchema}}
        for t in mcp_tools
    ]

def parse_text_tool_call(content):
    """Fallback: some models write the tool call as JSON text instead of a real tool call."""
    if not content:
        return None
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        data = json.loads(content[start:end + 1])
    except json.JSONDecodeError:
        return None
    if isinstance(data, dict) and "name" in data:
        return data["name"], data.get("parameters") or data.get("arguments") or {}
    return None


async def run_agent(task: str, model: str = MODEL, verbose: bool = True) -> dict:
    (HERE / "sandbox" / "last_run.txt").unlink(missing_ok=True)   # no stale results
    llm = AsyncClient()
    trace = []

    # 1. Start server.py and connect to it as an MCP client
    params = StdioServerParameters(command=sys.executable, args=[str(HERE / "server.py")])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # 2. Ask the server which tools it has
            tools = to_ollama_tools((await session.list_tools()).tools)

            messages = [{"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": task}]

            # 3. The agent loop
            for step in range(1, MAX_STEPS + 1):
                resp = await llm.chat(model=model, messages=messages, tools=tools,
                                      options={"temperature": 0, "seed": 42})
                msg = resp.message
                messages.append(msg)

                calls = [(c.function.name, c.function.arguments) for c in (msg.tool_calls or [])]
                if not calls:
                    fallback = parse_text_tool_call(msg.content)
                    if fallback is None:                     # really a final answer
                        return {"answer": msg.content, "tool_calls": trace}
                    calls = [fallback]
                    if verbose:
                        print("          (parsed tool call from text)")

                for name, args in calls:
                
                    if isinstance(args, str):                # small models sometimes send a string
                        try:
                            args = json.loads(args)
                        except json.JSONDecodeError:
                            args = {}
                    trace.append(f"{name}({args})")
                    if verbose:
                        print(f"[step {step}] -> {name}({args})")

                    try:                                      # 4. Execute via MCP
                        result = await session.call_tool(name, args)
                        text = "\n".join(c.text for c in result.content if hasattr(c, "text"))
                    except Exception as e:                    # feed errors back so the LLM can retry
                        text = f"ERROR calling {name}: {e}. Fix the arguments and try again."

                    if verbose:
                        print(f"          <- {text[:150]!r}")
                    messages.append({"role": "tool", "content": text, "tool_name": name})

    return {"answer": "Stopped: reached max steps without a final answer.", "tool_calls": trace}


if __name__ == "__main__":
    task = " ".join(sys.argv[1:]) or "Does the login feature meet its spec? Which tests fail and why?"
    out = asyncio.run(run_agent(task))
    print("\nFINAL ANSWER:\n" + out["answer"])