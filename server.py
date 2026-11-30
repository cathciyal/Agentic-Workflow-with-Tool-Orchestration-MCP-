from pathlib import Path
import subprocess, sys
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("dev-tools")
ROOT = Path(__file__).parent / "sandbox"
RESULTS = ROOT / "last_run.txt"


@mcp.tool()
def search_specs(query: str) -> str:
    """Search the spec documents for a feature or keyword (e.g. 'login').
    Returns matching specs, including the 'Tests:' line naming the test file to run."""
    words = [w.rstrip("s") for w in query.lower().split() if len(w) >= 4]
    hits = []
    for p in sorted((ROOT / "specs").glob("*.md")):
        text = p.read_text(encoding="utf-8")
        if any(w in (p.stem + " " + text).lower() for w in words):
            hits.append(f"### {p.name}\n{text}")
    if hits:
        return "\n\n".join(hits)
    names = ", ".join(p.name for p in (ROOT / "specs").glob("*.md"))
    return f"No spec matched '{query}'. Available specs: {names}"


@mcp.tool()
def run_tests(test_file: str) -> str:
    """Run pytest on ONE test file, e.g. 'tests/test_auth.py'.
    Use 'tests' only to run the whole project.
    Saves the output. Call read_results afterwards to see which tests failed."""
    path = (ROOT / test_file).resolve()
    if not path.is_relative_to(ROOT.resolve()) or not path.exists():
        files = ", ".join(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("test_*.py"))
        return (f"Invalid test_file '{test_file}'. Valid options: tests, {files}. "
                f"To check a single test, run its file and look for its name in read_results.")
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pytest", test_file, "-v", "--tb=short", "-p", "no:cacheprovider"],
            cwd=ROOT, capture_output=True, text=True, timeout=60,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return "Tests timed out after 60s."
    RESULTS.write_text(r.stdout + r.stderr, encoding="utf-8")
    return f"Tests finished with exit code {r.returncode} (0 = all passed). Call read_results for details."


@mcp.tool()
def read_results() -> str:
    """Read the output of the last run_tests call (passed/failed tests and errors)."""
    if not RESULTS.exists():
        return "No results yet. Call run_tests first."
    return RESULTS.read_text(encoding="utf-8")[-3000:]


if __name__ == "__main__":
    mcp.run()   # talks to the client over stdin/stdout