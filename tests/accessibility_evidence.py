"""Bind the native Waterfox accessibility matrix to a verified release ZIP."""

import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile


LABELS = {f"{orientation}-{scale * 100}": (orientation, scale)
          for orientation in ("horizontal", "vertical") for scale in (1, 2)}
# A restored vertical Waterfox window can clamp a 512 px request to 661 CSS px.
NARROW_LIMIT = 680
RATIOS = {"navigation": 3, "focus": 3, "address": 4.5, "selected": 4.5}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_row(label, row):
    orientation, scale = LABELS[label]
    require(row["orientation"] == orientation and row["scale"] == scale, f"{label}: wrong case")
    require(row["focus"] is True and row["drag"] is True, f"{label}: focus or drag failed")
    require(row["contrast"]["preferred"] is True or row["contrast"]["forced"] is True, f"{label}: contrast inactive")
    address = row["address"]
    require(address["scale"] == scale and address["available"] > 0 and address["viewport"] > 0
            and (scale == 1 or address["viewport"] <= NARROW_LIMIT), f"{label}: invalid viewport")
    require(address["hint"] is None or address["hint"] > 0, f"{label}: invalid hint width")
    for key, minimum in RATIOS.items():
        ratio = row["ratios"][key]
        require(minimum <= ratio <= 21, f"{label}: invalid {key} contrast")
    expected = {"tab": ("new tab", "selected"), "address": ("combo box",),
                "menu": ("application menu",), "return": ("new tab", "selected")}
    if orientation == "vertical":
        expected.update(expanded=("collapse tree", "expanded"), collapsed=("expand tree", "collapsed"))
    for key, terms in expected.items():
        lines = row["speech"][key]
        require(isinstance(lines, list) and all(isinstance(line, str) for line in lines), f"{label}: {key}")
        words = " ".join(" ".join(lines).lower().split())
        require(all(term in words for term in terms), f"{label}: missing NVDA announcement for {key}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def release_identity(directory, revision):
    meta = json.loads((directory / "release.json").read_bytes())
    require(re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", revision) and meta["commit"] == revision,
            "Wrong release commit")
    archive = directory / "textfox.zip"
    require(meta["file"] == archive.name and digest(archive.read_bytes()) == meta["sha256"],
            "Wrong release ZIP digest")
    with ZipFile(archive) as package:
        require(package.comment == revision.encode() and
                json.loads(package.read("textfox/theme.json"))["version"] == meta["version"],
                "Wrong ZIP commit or version")
    return meta


def evidence(read, meta, run, attempt):
    require(all(re.fullmatch("[1-9][0-9]*", value) for value in (run, attempt)), "Invalid run or attempt")
    files = {}
    environment = None
    table = []
    for label, (orientation, scale) in LABELS.items():
        name = label + ".json"
        files[name] = read(name)
        row = json.loads(files[name])
        validate_row(label, row)
        require((row["revision"], row["run"], row["attempt"]) == (meta["commit"], run, attempt),
                f"{label}: mismatched provenance")
        current = (row["os"], row["scheme"], row["nvda"], *row["browser"])
        require(len(current) == 6 and current[3] == "Waterfox" and all(current)
                and (environment is None or current == environment), f"{label}: mixed environments")
        environment = current
        for step in ("tab", "address", "menu", "collapsed"):
            if step == "collapsed" and orientation == "horizontal":
                continue
            image = f"{label}-{step}.png"
            files[image] = read(image)
            require(files[image].startswith(b"\x89PNG\r\n\x1a\n") and
                    int.from_bytes(files[image][16:20], "big") == row["address"]["viewport"] * scale,
                    f"{image}: missing or mismatched capture")
        address = row["address"]
        hint = address["hint"]
        fit = "unknown" if hint is None else ("may clip" if hint > address["available"] else "fits")
        minimum = min(row["ratios"][key] for key in RATIOS)
        table.append(f"|[{label}]({name})|{address['viewport']}|{address['available']}|{hint or '–'}|"
                     f"{fit}|{minimum:.2f}|[image]({label}-address.png)|")
    os_name, scheme, nvda, browser, version, build = environment
    report = [
        "# Native accessibility evidence", "",
        f"Textfox {meta['version']} · commit `{meta['commit']}`",
        f"ZIP SHA-256 `{meta['sha256']}`", f"Actions run {run}, attempt {attempt}",
        f"{os_name} · {scheme} · NVDA {nvda} · {browser} {version} ({build})", "",
        "|Case and speech|Viewport (CSS px)|Input (CSS px)|Estimated hint (CSS px)|Hint|Lowest ratio|Address|",
        "|---|---:|---:|---:|---|---:|---|", *table, "",
        "All cases passed selection, focus return, NVDA speech checks, contrast and synthetic drag.",
        "Vertical cases also checked both disclosure states. Speech is captured before synthesis.",
        "The disclosure is focused programmatically. Hint fit is an estimate from canvas metrics.", "",
        "Human review pending. Check keyboard reachability, spoken output and visual legibility in both",
        "orientations at each scale. Record results and exceptions in the release notes.", "",
    ]
    files["report.md"] = "\n".join(report).encode()
    manifest = dict(schema=1, release=meta, run=run, attempt=attempt,
                    files={name: digest(data) for name, data in files.items()})
    files["manifest.json"] = json.dumps(manifest, sort_keys=True, indent=2).encode()
    return files


def verify(archive, meta, run, attempt):
    with ZipFile(archive) as package:
        expected = evidence(package.read, meta, run, attempt)
        require(sorted(package.namelist()) == sorted(expected), "Unexpected or duplicate evidence files")
        for name in ("manifest.json", "report.md"):
            require(package.read(name) == expected[name], f"Inconsistent {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--source", type=Path, help="Create a new archive from a successful native run")
    args = parser.parse_args()
    meta = release_identity(args.release, args.revision)
    if args.source:
        files = evidence(lambda name: (args.source / name).read_bytes(), meta, args.run, args.attempt)
        with ZipFile(args.archive, "x", ZIP_DEFLATED) as package:
            for name, data in files.items():
                package.writestr(name, data)
    verify(args.archive, meta, args.run, args.attempt)
    print(f"{digest(args.archive.read_bytes())}  {args.archive.name}")


if __name__ == "__main__":
    main()
