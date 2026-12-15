"""Verify a locally built release against HEAD before running its installers offline."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from test_reports import ROOT, invalid_packages


def install(channel, source, profile, *, invalid=None):
    profile.mkdir()
    if channel == "bash":
        command = ["bash", "tf-install.sh", "../" + profile.name]
        target = profile / "chrome/textfox"
    else:
        registry = profile / "chrome/sine-mods/mods.json"
        registry.parent.mkdir(parents=True)
        registry.write_bytes(b"{}")
        target = registry.parent / "textfox-waterfox"
        command = ["pwsh", "-NoProfile", "-File", "tools/install-sine.ps1",
                   "-ProfilePath", str(profile)]

    result = subprocess.run(command, cwd=source, input=b"y\n", capture_output=True, timeout=180)
    if invalid:
        if not result.returncode or invalid.encode() not in result.stderr + result.stdout:
            raise AssertionError((channel, invalid, result.stdout, result.stderr))
        if target.exists() or (profile / "user.js").exists() or (profile / "chrome/userChrome.css").exists():
            raise AssertionError(f"{invalid} left an active installation")
        if channel == "sine" and registry.read_bytes() != b"{}":
            raise AssertionError(f"{invalid} changed the Sine registry")
        print("PASS", channel, "rejects", invalid)
        return

    result.check_returncode()
    if channel == "sine":
        if not json.loads(registry.read_bytes())["textfox-waterfox"]["enabled"]:
            raise AssertionError("Sine mod is disabled")
        target = target / "chrome"
    elif (profile / "user.js").read_bytes() != (source / "user.js").read_bytes():
        raise AssertionError("Missing or changed user.js")
    inventory = (source / "chrome/required-files.txt").read_text().splitlines()[1:]
    for name in ["required-files.txt", *inventory]:
        if (target / name).read_bytes() != (source / "chrome" / name).read_bytes():
            raise AssertionError(f"Changed asset {name}")
    print("PASS", channel, "installs the verified ZIP")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", choices=("bash", "sine"))
    parser.add_argument("directory", type=Path, nargs="?", help="Existing release generated for HEAD")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="textfox-consumer-") as tmp:
        root = Path(tmp)
        directory = args.directory.resolve() if args.directory else root / "release"
        builder = [sys.executable, "-B", str(ROOT / "tools/release.py"), str(directory)]
        if not args.directory:
            subprocess.run(builder, check=True)
        subprocess.run([*builder, "--verify"], check=True)
        with ZipFile(directory / "textfox.zip") as package:
            package.extractall(root)
        source = root / "textfox"
        install(args.channel, source, root / "valid")
        for channel, name, payload in invalid_packages(lambda key: (source / key).read_bytes()):
            if channel != args.channel:
                continue
            path = source / name
            original = path.read_bytes()
            try:
                path.write_bytes(payload)
                install(channel, source, root / ("bad-" + name), invalid=name)
            finally:
                path.write_bytes(original)


if __name__ == "__main__":
    main()
