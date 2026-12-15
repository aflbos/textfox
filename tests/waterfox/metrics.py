"""Shared metadata and serialization for offline Waterfox measurements."""

import argparse
from datetime import datetime, timezone
import json
from math import ceil
import os
from pathlib import Path
import platform
from statistics import median
import subprocess

from . import ROOT
from benchmark_contract import METHODOLOGY, SCHEMA


PREFS = {"sidebar.revamp": True, "sidebar.verticalTabs": True,
         "browser.tabs.verticalTabs.tree.enabled": True}


def arguments(description, *, memory=False):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("browser", type=Path)
    parser.add_argument("--json", type=Path, help="Write a machine-readable report")
    if memory:
        parser.add_argument("--extended", action="store_true", help="Two windows and tab churn")
        parser.add_argument("--cycles", type=int)
    args = parser.parse_args()
    args.browser = args.browser.resolve()
    if not args.browser.is_file():
        parser.error("Invalid browser path")
    if memory:
        if args.cycles is None:
            args.cycles = 200 if args.extended else 50
        if args.cycles < 10 or args.cycles % 10:
            parser.error("Use a positive multiple of 10 cycles")
    return args


def report(execute, kind):
    name, version, build = execute("return [Services.appinfo.name, Services.appinfo.version, Services.appinfo.appBuildID]")
    assert name.lower() == "waterfox", name
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                           stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = None
    print(name, version, build, kind, flush=True)
    ci = os.getenv("GITHUB_ACTIONS") == "true"
    return dict(schema=SCHEMA, methodology=METHODOLOGY, kind=kind, revision=revision,
                origin="github-actions" if ci else "local",
                run=os.environ["GITHUB_RUN_ID"] if ci else None,
                attempt=os.environ["GITHUB_RUN_ATTEMPT"] if ci else None,
                utc=datetime.now(timezone.utc).isoformat(), system=platform.system(),
                arch=platform.machine(), browser=name, version=version, build=build)


def timings(values):
    return dict(medianMs=round(median(values), 4),
                p95Ms=round(sorted(values)[ceil(len(values) * .95) - 1], 4))


def save(path, data):
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
