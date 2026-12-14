"""Validate the three benchmark reports and print a Markdown run summary."""

import json
from pathlib import Path
import sys


def load(directory, name):
    data = json.loads((directory / (name + ".json")).read_text(encoding="utf-8"))
    if data["schema"] != 1 or not data["revision"]:
        raise ValueError(f"Invalid report metadata for {name}")
    return data


def main(directory):
    perf = load(directory, "performance")
    if perf["kind"] != "performance" or not perf["drag"]["dropVerifiedMs"]:
        raise ValueError("Incomplete performance report")
    print(f"## Waterfox {perf['version']} ({perf['build']}) on {perf['system']} {perf['arch']}")
    print(f"\nRevision `{perf['revision']}`\n")
    print("Collapse and expand, median milliseconds per pair\n")
    print("|Depth|Tabs|Native|CSS|Scripts + CSS|Scripts + CSS p95|")
    print("|---:|---:|---:|---:|---:|---:|")
    rows = {(r["depth"], r["tabs"], r["mode"]): r for r in perf["trees"]}
    if len(rows) != 18 or len(perf["trees"]) != 18:
        raise ValueError("Expected three modes, two depths and three tab counts")
    for depth in (1, 11):
        for size in (100, 300, 500):
            values = []
            for mode in ("native", "css", "scripts"):
                row = rows[depth, size, mode]
                values.append(row["total"]["medianMs"])
                if row["mutationsPerPaint"] or row["painted"] != (size if mode == "scripts" else 0):
                    raise ValueError("Unexpected tree decoration")
            values.append(row["total"]["p95Ms"])
            print(f"|{depth}|{size}|" + "|".join(f"{v:.2f}" for v in values) + "|")
    print("\nPost-collection changes in MiB\n")
    print("|Windows|Cycles|Resident|Heap|Child processes combined|Live nodes / callbacks|")
    print("|---:|---:|---:|---:|---:|---:|")
    for name, windows in (("memory", 1), ("extended", 2)):
        data = load(directory, name)
        if data["kind"] != "memory" or data["windows"] != windows or any(
            data[k] != perf[k] for k in ("build", "revision", "run", "system", "arch")
        ):
            raise ValueError("Mismatched memory report")
        if [s["cycles"] for s in data["samples"]] != list(range(0, data["cycles"] + 1, 10)):
            raise ValueError("Incomplete memory series")
        delta = data["deltaMiB"]
        live = data["samples"][-1]["live"]
        print(f"|{windows}|{data['cycles']}|{delta['resident']}|{delta['heap']}|{delta['children']}|"
              f"{live['nodes']} / {live['callbacks']}|")
        if live["nodes"] or live["callbacks"]:
            raise ValueError("Retained script objects")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
