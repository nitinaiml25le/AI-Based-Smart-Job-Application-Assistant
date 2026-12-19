"""Isolated Practical Code & SQL Sandbox for Competency Arena.

Security guarantees:
- Never executes untrusted submissions inside the FastAPI server process.
- Python submissions undergo static AST inspection to reject OS, filesystem,
  network, subprocess, and dynamic-import primitives, then run in an isolated
  `python -I -S` child process with a strict timeout and bounded output.
- SQL submissions execute read-only SELECT/WITH queries against an ephemeral
  in-memory SQLite database populated strictly for that test run.
- Non-executable tracks (Java, architectural/project rubrics) are explicitly
  marked as rubric-evaluated so limitations are never hidden.
"""
import ast
import json
import sqlite3
import subprocess
import sys
import tempfile
from typing import Any, Dict, List


FORBIDDEN_IMPORTS = {
    "os", "sys", "subprocess", "socket", "http", "urllib", "requests", "httpx",
    "pathlib", "shutil", "ctypes", "importlib", "builtins", "multiprocessing",
    "threading", "asyncio", "tempfile", "pickle", "marshal", "pty", "signal",
}
FORBIDDEN_CALLS = {
    "open", "eval", "exec", "__import__", "compile", "getattr", "setattr",
    "delattr", "globals", "locals", "vars", "dir", "breakpoint", "input",
}


def validate_python_ast(code: str) -> str:
    """Return empty string if safe, or a clear reason if dangerous syntax is present."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f"SyntaxError: {exc.msg} (line {exc.lineno})"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_pkg = alias.name.split(".")[0]
                if root_pkg in FORBIDDEN_IMPORTS:
                    return f"Blocked import '{root_pkg}' inside isolated arena sandbox."
        elif isinstance(node, ast.ImportFrom):
            root_pkg = (node.module or "").split(".")[0]
            if root_pkg in FORBIDDEN_IMPORTS:
                return f"Blocked import '{root_pkg}' inside isolated arena sandbox."
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                return f"Blocked builtin call '{node.func.id}()' inside isolated arena sandbox."
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") and node.attr.endswith("__"):
                return f"Blocked dunder attribute access '{node.attr}'."
    return ""


def evaluate_python_submission(
    code: str,
    function_name: str,
    test_cases: List[Dict[str, Any]],
    timeout_sec: float = 2.5,
) -> Dict[str, Any]:
    """Execute untrusted Python solution in an isolated `python -I -S` child process."""
    block_reason = validate_python_ast(code)
    if block_reason:
        return {
            "executed_safely": False,
            "blocked_reason": block_reason,
            "passed": 0,
            "total": len(test_cases),
            "test_results": [],
            "stderr": block_reason,
        }

    runner = f"""
import json
SAFE_BUILTINS = {{
    "abs": abs, "all": all, "any": any, "bool": bool, "dict": dict,
    "enumerate": enumerate, "float": float, "int": int, "len": len,
    "list": list, "max": max, "min": min, "range": range, "reversed": reversed,
    "round": round, "set": set, "sorted": sorted, "str": str, "sum": sum,
    "tuple": tuple, "zip": zip, "print": print,
    "ValueError": ValueError, "TypeError": TypeError, "KeyError": KeyError,
    "IndexError": IndexError, "ZeroDivisionError": ZeroDivisionError,
}}
ns = {{"__builtins__": SAFE_BUILTINS}}
user_code = {json.dumps(code)}
tests = {json.dumps(test_cases)}
fn_name = {json.dumps(function_name)}
exec(compile(user_code, "<arena>", "exec"), ns, ns)
fn = ns.get(fn_name)
if not callable(fn):
    print(json.dumps({{"error": f"Expected function '{{fn_name}}' was not defined."}}))
    raise SystemExit(0)
results = []
passed = 0
for idx, t in enumerate(tests):
    try:
        actual = fn(*t["args"])
        ok = actual == t["expected"]
        if ok:
            passed += 1
        results.append({{"case": idx + 1, "args": t["args"], "expected": t["expected"], "actual": actual, "passed": ok}})
    except Exception as exc:
        results.append({{"case": idx + 1, "args": t["args"], "expected": t["expected"], "error": str(exc), "passed": False}})
print(json.dumps({{"passed": passed, "total": len(tests), "test_results": results}}))
"""
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-c", runner],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            cwd=tempfile.gettempdir(),
            env={},
        )
    except subprocess.TimeoutExpired:
        return {
            "executed_safely": False,
            "blocked_reason": f"Execution timed out after {timeout_sec}s limit.",
            "passed": 0,
            "total": len(test_cases),
            "test_results": [],
            "stderr": "TimeoutExpired",
        }

    stdout = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()[:400]
    if proc.returncode != 0 or not stdout:
        return {
            "executed_safely": False,
            "blocked_reason": stderr or "Runtime error in isolated sandbox.",
            "passed": 0,
            "total": len(test_cases),
            "test_results": [],
            "stderr": stderr,
        }

    try:
        last_line = stdout.splitlines()[-1]
        data = json.loads(last_line)
        if "error" in data:
            return {
                "executed_safely": False,
                "blocked_reason": data["error"],
                "passed": 0,
                "total": len(test_cases),
                "test_results": [],
                "stderr": data["error"],
            }
        return {
            "executed_safely": True,
            "blocked_reason": "",
            "passed": int(data.get("passed", 0)),
            "total": int(data.get("total", len(test_cases))),
            "test_results": data.get("test_results", []),
            "stderr": stderr,
        }
    except Exception:
        return {
            "executed_safely": False,
            "blocked_reason": "Failed to parse sandbox output.",
            "passed": 0,
            "total": len(test_cases),
            "test_results": [],
            "stderr": stdout[:300],
        }


def evaluate_sql_submission(
    sql_query: str,
    schema_sql: str,
    seed_sql: str,
    expected_rows: List[List[Any]],
) -> Dict[str, Any]:
    """Execute read-only SQL SELECT/WITH query inside an ephemeral in-memory SQLite DB."""
    stripped = (sql_query or "").strip()
    upper = stripped.upper()
    if not (upper.startswith("SELECT") or upper.startswith("WITH")):
        return {
            "executed_safely": False,
            "blocked_reason": "Only read-only SELECT / WITH queries are permitted in the SQL Arena.",
            "passed": 0,
            "total": 1,
            "test_results": [],
        }
    for banned in ("DROP ", "DELETE ", "INSERT ", "UPDATE ", "ALTER ", "ATTACH ", "PRAGMA ", ";--"):
        if banned in upper:
            return {
                "executed_safely": False,
                "blocked_reason": f"Blocked SQL keyword '{banned.strip()}' in read-only arena.",
                "passed": 0,
                "total": 1,
                "test_results": [],
            }

    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(schema_sql)
        conn.executescript(seed_sql)
        cur = conn.execute(stripped.rstrip(";"))
        rows = [list(r) for r in cur.fetchmany(50)]
        ok = rows == expected_rows
        return {
            "executed_safely": True,
            "blocked_reason": "",
            "passed": 1 if ok else 0,
            "total": 1,
            "test_results": [{
                "case": 1,
                "expected": expected_rows,
                "actual": rows,
                "passed": ok,
            }],
        }
    except Exception as exc:
        return {
            "executed_safely": False,
            "blocked_reason": f"SQL error: {exc}",
            "passed": 0,
            "total": 1,
            "test_results": [],
        }
    finally:
        conn.close()
