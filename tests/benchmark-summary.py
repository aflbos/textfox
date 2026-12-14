"""Validate schema 1 reports before emitting any Markdown."""

from datetime import datetime
import json
from math import isfinite
from pathlib import Path
from statistics import linear_regression
import sys


DEPTHS = (1, 11)
SIZES = (100, 300, 500)
MODES = ("native", "css", "scripts")
IDENTITY = ("browser", "version", "build", "revision", "system", "arch", "run")


def require(condition, field):
    if not condition:
        raise ValueError(f"Invalid or missing {field}")


def number(data, key, path, *, integer=False, signed=False):
    value = data.get(key)
    valid = type(value) is int or (not integer and type(value) is float and isfinite(value))
    require(valid and (signed or value >= 0), f"{path}.{key}")
    return value


def section(data, key, path):
    require(isinstance(data.get(key), dict), f"{path}.{key}")
    return data[key]


def load(directory, name):
    file = directory / (name + ".json")
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"{file.name}: {exc}") from exc
    require(isinstance(data, dict), name)
    require(number(data, "schema", name, integer=True) == 1, f"{name}.schema")
    expected = "performance" if name == "performance" else "memory"
    require(data.get("kind") == expected, f"{name}.kind")
    for key in IDENTITY + ("utc",):
        if key == "run" and key in data and data[key] is None:
            continue
        value = data.get(key)
        require(isinstance(value, str) and value.strip() and value.isprintable(), f"{name}.{key}")
    require(data["browser"].lower() == "waterfox", f"{name}.browser")
    try:
        stamp = datetime.fromisoformat(data["utc"])
    except ValueError as exc:
        raise ValueError(f"Invalid {name}.utc") from exc
    require(stamp.tzinfo is not None, f"{name}.utc")
    return data


def timing(data, path, median="medianMs", tail="p95Ms"):
    low = number(data, median, path)
    high = number(data, tail, path)
    require(high >= low, f"{path}.{tail} (below {median})")


def validate_performance(data):
    drag = section(data, "drag", "performance")
    timing(drag, "drag", "dragMedianMs", "dragP95Ms")
    require(number(drag, "dropVerifiedMs", "drag") > 0, "drag.dropVerifiedMs")
    number(data, "faviconScenarioMs", "performance")
    require(isinstance(data.get("trees"), list), "performance.trees")
    rows = {}
    for index, row in enumerate(data["trees"]):
        path = f"trees[{index}]"
        require(isinstance(row, dict), path)
        depth = number(row, "depth", path, integer=True)
        tabs = number(row, "tabs", path, integer=True)
        mode = row.get("mode")
        require(depth in DEPTHS and tabs in SIZES and mode in MODES, f"{path} scenario")
        key = depth, tabs, mode
        path += f" ({depth}/{tabs}/{mode})"
        require(key not in rows, f"duplicate {path}")
        rows[key] = row
        expected = tabs if mode == "scripts" else 0
        require(number(row, "painted", path, integer=True) == expected, f"{path}.painted")
        require(number(row, "mutationsPerPaint", path) == 0, f"{path}.mutationsPerPaint")
        for metric in ("toggle", "flush", "total", "guides", "stablePaint"):
            if mode != "scripts" and metric in ("guides", "stablePaint") and metric not in row:
                continue
            timing(section(row, metric, path), f"{path}.{metric}")
    require(len(rows) == len(DEPTHS) * len(SIZES) * len(MODES), "complete tree matrix")
    return rows


def validate_memory(data, name, windows, perf):
    for key in IDENTITY:
        require(data[key] == perf[key], f"{name}.{key} (different run or build)")
    for key, expected in (("windows", windows), ("tabsPerWindow", 20 if windows == 1 else 100)):
        require(number(data, key, name, integer=True) == expected, f"{name}.{key}")
    number(data, "warmup", name, integer=True)
    cycles = number(data, "cycles", name, integer=True)
    require(cycles >= 10 and cycles % 10 == 0, f"{name}.cycles")
    samples = data.get("samples")
    require(isinstance(samples, list) and len(samples) == cycles // 10 + 1, f"{name}.samples")
    previous = 0
    for index, sample in enumerate(samples):
        path = f"{name}.samples[{index}]"
        require(isinstance(sample, dict), path)
        require(number(sample, "cycles", path, integer=True) == index * 10, f"{path}.cycles")
        seconds = number(sample, "seconds", path)
        require(seconds >= previous, f"{path}.seconds (time moved backwards)")
        previous = seconds
        number(sample, "childProcesses", path, integer=True)
        live = section(sample, "live", path)
        for key in ("nodes", "callbacks"):
            count = number(live, key, path + ".live", integer=True)
            if index == len(samples) - 1:
                require(count == 0, f"{path}.live.{key} (retained objects)")
        for key in ("resident", "heap", "children"):
            number(sample, key, path, integer=True)

    # Recompute both signed aggregates from the raw byte counts.
    for key in ("resident", "heap", "children"):
        values = [sample[key] / 2**20 for sample in samples]
        slope = linear_regression(range(0, cycles + 1, 10), values).slope
        for field, expected in (("deltaMiB", values[-1] - values[0]), ("slopeMiBPer100Cycles", slope * 100)):
            path = f"{name}.{field}"
            actual = number(section(data, field, name), key, path, signed=True)
            require(actual == round(expected, 2), f"{path}.{key} (inconsistent with samples)")


def main(directory):
    perf = load(directory, "performance")
    rows = validate_performance(perf)
    memory = []
    for name, windows in (("memory", 1), ("extended", 2)):
        data = load(directory, name)
        validate_memory(data, name, windows, perf)
        memory.append(data)

    print(f"## Waterfox {perf['version']} ({perf['build']}) on {perf['system']} {perf['arch']}")
    print(f"\nRevision `{perf['revision']}`\n")
    print("Collapse and expand, median milliseconds per pair\n")
    print("|Depth|Tabs|Native|CSS|Scripts + CSS|Scripts + CSS p95|")
    print("|---:|---:|---:|---:|---:|---:|")
    for depth in DEPTHS:
        for size in SIZES:
            values = [rows[depth, size, mode]["total"]["medianMs"] for mode in MODES]
            values.append(rows[depth, size, "scripts"]["total"]["p95Ms"])
            print(f"|{depth}|{size}|" + "|".join(f"{v:.2f}" for v in values) + "|")
    print("\nPost-collection changes in MiB\n")
    print("|Windows|Cycles|Resident|Heap|Child processes combined|Live nodes / callbacks|")
    print("|---:|---:|---:|---:|---:|---:|")
    for data in memory:
        delta = data["deltaMiB"]
        live = data["samples"][-1]["live"]
        print(f"|{data['windows']}|{data['cycles']}|{delta['resident']}|{delta['heap']}|{delta['children']}|"
              f"{live['nodes']} / {live['callbacks']}|")


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]))
    except (ValueError, OSError, OverflowError) as exc:
        raise SystemExit(str(exc)) from exc
