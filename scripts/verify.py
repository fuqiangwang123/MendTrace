"""Run deterministic G0 checks with private, isolated process state."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="Also run the offline scripted demo")
    parser.add_argument("--short-temp", action="store_true", help="Use a fresh short private temporary root for Windows path-depth limits")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    outputs = root / ".local" / "verification"
    outputs.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix="run-", dir=outputs))
    home = run / "home"
    home.mkdir()
    temporary = Path(tempfile.mkdtemp(prefix="mt-v-")) if args.short_temp else run / "temp"
    if not args.short_temp:
        temporary.mkdir()
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("MENDTRACE_", "CORECODER_", "OPENAI_", "DEEPSEEK_"))
           and key not in {"PYTHONPATH", "PYTEST_ADDOPTS"}}
    env.update(HOME=str(home), USERPROFILE=str(home), TEMP=str(temporary), TMP=str(temporary),
               COLUMNS="200", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    commands = [
        [sys.executable, "scripts/check_engineering.py"],
        [sys.executable, "-m", "pytest", "tests", "-q", "-ra", f"--junitxml={run / 'pytest.xml'}"],
        [sys.executable, "-m", "ruff", "check", "mendtrace", "tests", "examples", "scripts"],
        [sys.executable, "-m", "compileall", "-q", "mendtrace", "tests"],
        [sys.executable, "-m", "pip", "check"],
    ]
    if args.demo:
        commands.append([sys.executable, "-m", "mendtrace", "--demo"])
    if args.short_temp:
        commands[1].append("--basetemp=" + str(temporary / "pytest"))
    (run / "environment.json").write_text(json.dumps({"home":str(home),"temporary":str(temporary),
        "short_temp":args.short_temp,"cleanup":"preserved for inspection; no existing paths removed"}, indent=2), encoding="utf-8")
    results = []
    for index, command in enumerate(commands):
        started = time.monotonic()
        result = subprocess.run(command, check=False, cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        (run / f"{index}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        results.append({"command":command,"cwd":str(root),"exit_code":result.returncode,"seconds":time.monotonic()-started})
        print(" ".join(command), "=>", result.returncode)
        print((result.stdout + result.stderr)[-2500:])
    (run / "commands.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Evidence:", run)
    return int(any(result["exit_code"] for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
