"""Run syntax checks and Node and Python contract tests from a Git checkout without launching a browser."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(*command, stdin=None):
    subprocess.run(command, cwd=ROOT, check=True, text=True, input=stdin)


def main():
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode("utf-8")
    files = [Path(name) for name in tracked.split("\0") if name]
    bash = "bash"
    if os.name == "nt":
        # Prefer Git Bash to a WSL launcher that cannot resolve Windows paths.
        candidate = Path(shutil.which("git")).parents[1] / "bin/bash.exe"
        if candidate.is_file():
            bash = str(candidate)
    tests = []
    checked = 0
    for path in files:
        source = ROOT / path
        if path.suffix == ".py":
            compile(source.read_bytes(), str(path), "exec")
        elif path.suffix in {".js", ".mjs"}:
            run("node", "--check", path)
            if path.name.endswith(".test.mjs"):
                tests.append(path)
        elif path.suffix == ".sh":
            run(bash, "-n", path.as_posix())
        elif path.suffix == ".json" or path.name == "flake.lock":
            json.loads(source.read_text(encoding="utf-8-sig"))
        elif path.suffix == ".ps1":
            run("pwsh" if shutil.which("pwsh") else "powershell", "-NoProfile", "-Command",
                "$file = [Console]::In.ReadLine(); $errors = $null; "
                "[void][System.Management.Automation.Language.Parser]::ParseFile("
                "(Resolve-Path -LiteralPath $file).ProviderPath, [ref]$null, [ref]$errors); "
                "if ($errors) { $errors; exit 1 }", stdin=str(path))
        else:
            continue
        checked += 1
    print(f"Syntax OK for {checked} tracked files", flush=True)
    if not tests:
        raise RuntimeError("No Node tests found")
    run("node", "--test", *tests)
    run(sys.executable, "-B", "tests/test_reports.py")
    run(sys.executable, "-B", "tests/test_accessibility_evidence.py")


if __name__ == "__main__":
    main()
