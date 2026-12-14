"""Build and verify a portable source ZIP directly from committed Git blobs."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]


def git(*args, data=None):
    return subprocess.check_output(["git", *args], cwd=ROOT, input=data)


def archive(commit):
    entries = git("ls-tree", "-rz", commit, "--", "chrome", "misc", "nix", "flake.nix", "flake.lock",
                  "theme.json", "preferences.json", "user.js", "LICENSE", "tf-install.sh",
                  "tf-uninstall.sh", "tools/profile-installer.sh", "tools/install-sine.ps1",
                  "readme.md", "MAINTENANCE.md").rstrip(b"\0").split(b"\0")
    files = []
    for entry in entries:
        info, name = entry.split(b"\t", 1)
        mode, kind, oid = info.split()
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError(f"Unsupported archive entry {name!r}")
        files.append((name.decode(), mode, oid))
    blobs = BytesIO(git("cat-file", "--batch", data=b"".join(oid + b"\n" for _, _, oid in files)))
    output = BytesIO()
    # Fixed ZIP epoch, Unix permissions and stored bytes avoid checkout,
    # timezone, zlib and platform differences.
    with ZipFile(output, "w") as package:
        for name, mode, oid in files:
            actual, kind, size = blobs.readline().split()
            content = blobs.read(int(size))
            if actual != oid or kind != b"blob" or len(content) != int(size) or blobs.read(1) != b"\n":
                raise ValueError(f"Invalid Git object for {name}")
            entry = ZipInfo("textfox/" + name)
            entry.create_system = 3
            entry.external_attr = int(mode, 8) << 16
            package.writestr(entry, content)
        package.comment = commit.encode()
    return output.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    commit = git("rev-parse", "HEAD").decode().strip()
    payload = archive(commit)
    with ZipFile(BytesIO(payload)) as package:
        version = json.loads(package.read("textfox/theme.json"))["version"]
        prefix = "textfox/chrome/"
        inventory = prefix + "required-files.txt"
        count, *files = package.read(inventory).decode().splitlines()
        actual = sorted(name[len(prefix):] for name in package.namelist()
                        if name.startswith(prefix) and name != inventory)
        if count != str(len(files)) or files != actual:
            raise ValueError("chrome/required-files.txt does not match the committed package")
        for file in [*("chrome/" + path for path in files), "preferences.json", "user.js",
                     "tf-install.sh", "tf-uninstall.sh", "tools/profile-installer.sh", "tools/install-sine.ps1",
                     "LICENSE", "misc/waterfox-tree-tabs.png", "misc/vertical-tabs.png", "misc/horizontal-tabs.png"]:
            if not package.getinfo("textfox/" + file).file_size:
                raise ValueError(f"Empty release file: {file}")
    digest = sha256(payload).hexdigest()
    manifest = dict(commit=commit, version=version, sha256=digest, file="textfox.zip")
    artifacts = {"textfox.zip": payload, "SHA256SUMS": f"{digest}  textfox.zip\n".encode(),
                 "release.json": (json.dumps(manifest, indent=2) + "\n").encode()}
    if not args.verify:
        args.directory.mkdir(parents=True, exist_ok=True)
    for name, content in artifacts.items():
        path = args.directory / name
        if args.verify:
            if path.read_bytes() != content:
                raise SystemExit(f"Release mismatch for {name}")
        else:
            with path.open("xb") as stream:
                stream.write(content)
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
