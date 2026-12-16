"""Validate historical and current Waterfox reports before emitting Markdown."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from math import isfinite
from pathlib import Path
import re
from statistics import linear_regression, median

from benchmark_contract import LEGACY, SUPPORTED


DEPTHS = (1, 11)
SIZES = (100, 300, 500)
MODES = ("native", "css", "scripts")
IDENTITY = ("browser", "version", "build", "revision", "system", "arch", "run")
PROVENANCE = ("schema", "origin", "attempt", "methodology")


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


def protocol(data):
    return SUPPORTED[data["schema"]][data.get("methodology")]


def validate_identity(data, name):
    require(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", data["revision"]), f"{name}.revision")
    require(re.fullmatch(r"[0-9]{14}", data["build"]), f"{name}.build")
    try:
        build = datetime.strptime(data["build"], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise ValueError(f"Invalid {name}.build") from exc
    if data["run"] is not None:
        require(re.fullmatch(r"[1-9][0-9]*", data["run"]), f"{name}.run")
    if data["schema"] == LEGACY:
        require(not any(k in data for k in PROVENANCE[1:]), f"{name}.schema (mixed formats)")
        return build
    method = data.get("methodology")
    require(isinstance(method, str) and method in SUPPORTED[data["schema"]], f"{name}.methodology")
    expected = "local" if data["run"] is None else "github-actions"
    require(data.get("origin") == expected, f"{name}.origin")
    require("attempt" in data, f"{name}.attempt")
    if expected == "local":
        require(data["attempt"] is None, f"{name}.attempt")
    else:
        require(isinstance(data["attempt"], str) and re.fullmatch(r"[1-9][0-9]*", data["attempt"]),
                f"{name}.attempt")
    return build


def load(directory, name):
    file = directory / (name + ".json")
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"{file.name}: {exc}") from exc
    require(isinstance(data, dict), name)
    require(number(data, "schema", name, integer=True) in SUPPORTED, f"{name}.schema")
    expected = "performance" if name == "performance" else "memory"
    require(data.get("kind") == expected, f"{name}.kind")
    for key in IDENTITY + ("utc",):
        if key == "run" and key in data and data[key] is None:
            continue
        value = data.get(key)
        require(isinstance(value, str) and value.strip() and value.isprintable(), f"{name}.{key}")
    require(data["browser"].lower() == "waterfox", f"{name}.browser")
    build = validate_identity(data, name)
    try:
        stamp = datetime.fromisoformat(data["utc"])
    except ValueError as exc:
        raise ValueError(f"Invalid {name}.utc") from exc
    require(stamp.utcoffset() == timedelta(0), f"{name}.utc")
    require(stamp >= build, f"{name}.utc (before browser build, check the system clock)")
    return data


def timing(data, path, median="medianMs", tail="p95Ms"):
    low = number(data, median, path)
    high = number(data, tail, path)
    require(high >= low, f"{path}.{tail} (below {median})")


def validate_performance(data):
    if "warmup" in data or data["schema"] != LEGACY:
        warmup = section(data, "warmup", "performance")
        for key, count in protocol(data).tree_warmup().items():
            require(number(warmup, key, "warmup", integer=True) == count, f"warmup.{key}")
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
        if "setupSeconds" in row or "warmup" in data:
            number(row, "setupSeconds", path)
        expected = tabs if mode == "scripts" else 0
        require(number(row, "painted", path, integer=True) == expected, f"{path}.painted")
        require(number(row, "mutationsPerPaint", path) == 0, f"{path}.mutationsPerPaint")
        for metric in ("toggle", "flush", "total", "guides", "stablePaint"):
            if mode != "scripts" and metric in ("guides", "stablePaint") and metric not in row:
                continue
            timing(section(row, metric, path), f"{path}.{metric}")
        # Each pair encloses these phases. Quantiles preserve that ordering,
        # but are not additive. Stable paints are measured independently.
        for metric in ("toggle", "flush", "guides"):
            if metric not in row:
                continue
            for field in ("medianMs", "p95Ms"):
                require(row["total"][field] + 0.0001 >= row[metric][field],
                        f"{path}.total.{field} (below {metric}.{field})")
    require(len(rows) == len(DEPTHS) * len(SIZES) * len(MODES), "complete tree matrix")
    return rows


def validate_memory(data, name, windows, perf):
    for key in IDENTITY + PROVENANCE:
        require(data.get(key) == perf.get(key), f"{name}.{key} (different run or build)")
    for key, expected in (("windows", windows), ("tabsPerWindow", 20 if windows == 1 else 100)):
        require(number(data, key, name, integer=True) == expected, f"{name}.{key}")
    require(number(data, "warmup", name, integer=True) == protocol(data).memory_cycles, f"{name}.warmup")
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


def read_run(directory):
    perf = load(directory, "performance")
    rows = validate_performance(perf)
    memory = []
    for name, windows in (("memory", 1), ("extended", 2)):
        data = load(directory, name)
        validate_memory(data, name, windows, perf)
        memory.append(data)
    return perf, rows, memory


def late_slope(data, key):
    samples = [s for s in data["samples"] if s["cycles"] * 2 >= data["cycles"]]
    require(len(samples) >= 2, "at least two second-half samples")
    return linear_regression([s["cycles"] for s in samples],
                             [s[key] / 2**20 for s in samples]).slope * 100


def spread(values):
    center = median(values)
    mad = median(abs(v - center) for v in values)
    return f"{center:.2f} | {mad:.2f} | {min(values):.2f} to {max(values):.2f}"


def validate_series(runs):
    require(len(runs) >= 3, "at least three runs")
    first, _, reference = runs[0]
    seen = set()
    for perf, _, memory in runs:
        for key in IDENTITY + PROVENANCE:
            if key not in ("run", "attempt"):
                require(perf.get(key) == first.get(key), f"series.{key}")
        require((perf["run"] is None) == (first["run"] is None), "series.origin")
        require(perf.get("warmup") == first.get("warmup"), "series.warmup")
        for name, report in zip(("performance", "memory", "extended"), (perf, *memory)):
            stamp = name, datetime.fromisoformat(report["utc"])
            require(stamp not in seen, f"duplicate {name} timestamp")
            seen.add(stamp)
        for data, expected in zip(memory, reference):
            for key in ("cycles", "warmup"):
                require(data[key] == expected[key], f"series.{key}")
            require(data["cycles"] >= 20, "series.cycles")


def series(runs):
    validate_series(runs)
    first, _, reference = runs[0]
    print(f"## {len(runs)} runs of Waterfox {first['version']} ({first['build']}) "
          f"on {first['system']} {first['arch']} at `{first['revision']}`")
    print("\nMilliseconds across run medians. MAD is median absolute deviation. "
          "Tail columns summarize per-run p95s.\n")
    print("|Scenario|Median|MAD|Range|Median p95|Worst p95|")
    print("|---|---:|---:|---|---:|---:|")

    def timing_row(label, points):
        centers, tails = zip(*points)
        print(f"|{label}|{spread(centers)}|{median(tails):.2f}|{max(tails):.2f}|")

    for depth in DEPTHS:
        for size in SIZES:
            for mode in MODES:
                rows = [rows[depth, size, mode] for _, rows, _ in runs]
                for metric in ("total", "flush", "guides", "stablePaint", "toggle"):
                    if mode != "scripts" and metric in ("guides", "stablePaint"):
                        continue
                    timing_row(f"{depth}/{size} {mode} {metric}",
                               [(r[metric]["medianMs"], r[metric]["p95Ms"]) for r in rows])
    timing_row("drag", [(p["drag"]["dragMedianMs"], p["drag"]["dragP95Ms"]) for p, _, _ in runs])
    print("\nMemory after warm-up, MiB. Slopes are MiB per 100 cycles.\n")
    print("|Windows|Cycles|Metric|Median|MAD|Range|")
    print("|---:|---:|---|---:|---:|---|")
    for index, ref in enumerate(reference):
        group = [mem[index] for _, _, mem in runs]
        for key in ("resident", "heap", "children"):
            for label, values in (
                ("change", [d["deltaMiB"][key] for d in group]),
                ("slope", [d["slopeMiBPer100Cycles"][key] for d in group]),
                ("second-half slope", [late_slope(d, key) for d in group]),
            ):
                print(f"|{ref['windows']}|{ref['cycles']}|{key} {label}|{spread(values)}|")


def paired(base, candidate, revisions):
    """Validate all measurements before emitting either side of a comparison."""
    require(len(base) == len(candidate) and len(base) % 2 == 0, "balanced pairs")
    require(all(revisions) and revisions[0] != revisions[1], "two distinct revisions")
    first = base[0][0] if base else {}
    for runs, revision in zip((base, candidate), revisions):
        validate_series(runs)
        for perf, _, memory in runs:
            require(perf["revision"] == revision, "paired revision")
            for key in IDENTITY + PROVENANCE:
                if key != "revision":
                    require(perf.get(key) == first.get(key), f"paired.{key}")
            require(perf["schema"] != LEGACY, "paired.schema")
            require([m["cycles"] for m in memory] == [50, 2000], "paired cycles")

    pairs = list(zip(base, candidate))
    last = None
    for i, pair in enumerate(pairs):
        for perf, _, memory in (pair[::-1] if i % 2 else pair):
            for report in (perf, *memory):
                stamp = datetime.fromisoformat(report["utc"])
                require(last is None or stamp > last, "paired order (AB, BA)")
                last = stamp

    print("## Paired comparison (B minus A)")
    print(f"\nA = `{revisions[0]}`, B = `{revisions[1]}`. Extended memory, 2,000 cycles.")
    print("\n|Pair|Order|Side|Samples|Max live nodes|Max live callbacks|Child count|")
    print("|---:|---|---|---:|---:|---:|---|")
    for i, pair in enumerate(pairs):
        for side, (_, _, memory) in zip("AB", pair):
            samples = memory[1]["samples"]
            nodes, callbacks = (max(s["live"][k] for s in samples) for k in ("nodes", "callbacks"))
            counts = [s["childProcesses"] for s in samples]
            print(f"|{i+1}|{'BA' if i % 2 else 'AB'}|{side}|{len(samples)}|{nodes}|{callbacks}|"
                  f"{min(counts)} to {max(counts)}|")
    print("\nSlopes in MiB per 100 cycles. Late starts at cycle 1,000. Differences are paired.")
    print("\n|Metric|A by pair|B by pair|Differences|Median|MAD|Range|")
    print("|---|---|---|---|---:|---:|---|")

    def row(label, measure):
        a, b = ([measure(run) for run in runs] for runs in (base, candidate))
        differences = [y - x for x, y in zip(a, b)]
        cells = [", ".join(f"{v:.3f}" for v in values) for values in (a, b, differences)]
        print(f"|{label}|" + "|".join(cells) + f"|{spread(differences)}|")

    for key in ("resident", "heap", "children"):
        row(key + " change (MiB)", lambda r: r[2][1]["deltaMiB"][key])
        row(key + " slope", lambda r: r[2][1]["slopeMiBPer100Cycles"][key])
        row(key + " late slope", lambda r: late_slope(r[2][1], key))
    for depth in DEPTHS:
        for mode in MODES:
            row(f"{depth}/500 {mode} (ms)", lambda r: r[1][depth, 500, mode]["total"]["medianMs"])
    row("drag (ms)", lambda r: r[0]["drag"]["dragMedianMs"])
    print()
    series(base)
    print()
    series(candidate)


def main(directory, *others, expected=None, paired_base=None, base_revision=None):
    runs = [read_run(path) for path in (directory, *others)]
    for perf, _, _ in runs:
        for key, value in (expected or {}).items():
            require(perf.get(key) == value, f"expected {key} for this checkout or CI job")
    if paired_base is not None:
        base = [read_run(path) for path in paired_base]
        return paired(base, runs, (base_revision, (expected or {}).get("revision")))
    require(base_revision is None, "--paired-base")
    if others:
        return series(runs)
    perf, rows, memory = runs[0]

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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("--paired-base", nargs="+", type=Path)
    parser.add_argument("--base-revision")
    for key in ("revision", "run", "attempt", "build", "schema"):
        parser.add_argument("--expect-" + key, dest=key, type=int if key == "schema" else str)
    args = vars(parser.parse_args())
    directories = args.pop("directories")
    try:
        base = args.pop("paired_base")
        revision = args.pop("base_revision")
        main(*directories, paired_base=base, base_revision=revision,
             expected={k: v for k, v in args.items() if v is not None})
    except (ValueError, OSError, OverflowError) as exc:
        raise SystemExit(str(exc)) from exc
