"""Offline QA runner. Does not authorize release or access production DB."""
import argparse
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    results = []
    def run(name, command):
        start = time.monotonic()
        print("RUN", name, flush=True)
        try:
            code = subprocess.run(command, cwd=ROOT, env=env, timeout=600).returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(exc)
            code = 1
        results.append(dict(name=name, status="PASS" if code == 0 else "FAIL",
                            seconds=round(time.monotonic()-start, 2)))
    run("manifest", [sys.executable, "verify.py"])
    run("Python unit/mock", [sys.executable, "-m", "pytest", "-p", "no:cacheprovider",
                             *map(str, sorted((ROOT/"tests").glob("test*.py"))),
                             "audit455/test_execution.py", "audit456/test_policy.py"])
    run("Static contracts", [sys.executable, "tests/static_contract.py"])
    run("HTML CSP and syntax", [sys.executable, "tests/check_html.py"])
    node = shutil.which("node")
    scripts = sorted((ROOT/"tests").glob("test*.cjs"))
    if not scripts or not node:
        results.append(dict(name="Node tests", status="FAIL"))
    else:
        for path in scripts:
            run(path.name, [node, str(path)])
    errors = []
    for path in ROOT.rglob("*.py"):
        if any(p in {".git", ".venv", "node_modules", "__pycache__"} for p in path.relative_to(ROOT).parts):
            continue
        try:
            ast.parse(path.read_bytes(), filename=str(path))
        except (SyntaxError, OSError) as exc:
            errors.append(str(exc))
    results.append(dict(name="Python syntax", status="FAIL" if errors else "PASS", errors=errors))
    report = dict(results=results, releaseGate="BLOCKED",
                  deferred=["PostgreSQL 19 isolated fixtures", "Chromium", "live providers", "Windows acceptance", "soak"])
    print(json.dumps(report, indent=2))
    if args.report:
        args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return int(any(r["status"] != "PASS" for r in results))

if __name__ == "__main__":
    raise SystemExit(main())
