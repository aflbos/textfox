"""Build and verify a portable source ZIP directly from committed Git blobs."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
INVENTORY = "required-files.txt"
PACKAGE_PATH = r"((content|icons)/)?[a-zA-Z0-9_-][a-zA-Z0-9_.-]*"
INSTALLERS = ("tools/profile-installer.sh", "tools/install-sine.ps1")
REQUIRED = (*INSTALLERS, "theme.json", "preferences.json", "user.js", "LICENSE", "flake.nix", "flake.lock",
            "tf-install.sh", "tf-uninstall.sh", "readme.md", "MAINTENANCE.md",
            "misc/waterfox-tree-tabs.png", "misc/vertical-tabs.png", "misc/horizontal-tabs.png")


def pinned_installers(listing, read):
    # Normalize Git checkout line endings, preserving the installer bytes otherwise.
    digest = sha256(listing.replace(b"\r\n", b"\n")).hexdigest()
    updated = {}
    for path in INSTALLERS:
        data = read(path)
        if path.endswith(".sh"):
            fields = {"local inventory_sha256=": digest, "local package_path=": f"'^{PACKAGE_PATH}$'"}
        else:
            fields = {"$inventorySha256 = ": f'"{digest}"', "$packagePath = ": rf"'\A{PACKAGE_PATH}\z'"}
        for key, value in fields.items():
            prefix = ("  " + key).encode()
            data, count = re.subn(rb"(?m)^" + re.escape(prefix) + rb"[^\r\n]*",
                                  lambda _: prefix + value.encode(), data)
            if count != 1:
                raise ValueError(f"Expected one {key.strip()} declaration in {path}")
        updated[path] = data
    return updated


def check_installers(listing, read):
    for path, expected in pinned_installers(listing, read).items():
        if read(path) != expected:
            raise ValueError(f"Stale digest or path rule in {path}. Run tools/release.py --inventory")


def inventory(files):
    paths = sorted(name for name in files if name != INVENTORY)
    if len({name.lower() for name in paths}) != len(paths):
        raise ValueError("Duplicate or case-colliding chrome paths")
    for name in paths:
        if not re.fullmatch(PACKAGE_PATH, name) or name.lower() == INVENTORY:
            raise ValueError(f"Unsupported chrome path: {name}")
    return "\n".join([str(len(paths)), *paths]) + "\n"


# Local dependencies in the project's CSS dialect, including quoted imports.
REFERENCES = re.compile(
    r"""@import\s+["']([^"']+)["']|\burl\(\s*(?:"([^"]+)"|'([^']+)'|([^\s)'"]+))\s*\)""", re.I)


def validate_chrome(files, theme):
    if files[INVENTORY].decode().splitlines() != inventory(files).splitlines():
        raise ValueError("Regenerate chrome/required-files.txt with tools/release.py --inventory")
    scripts = {name for name in files if name.endswith(".uc.js")}
    registry = theme.get("scripts")
    declared = registry.get("chrome") if isinstance(registry, dict) else None
    if not scripts or not isinstance(declared, dict) or scripts != set(declared):
        raise ValueError("theme.json scripts differ from chrome inventory")
    for name, script in declared.items():
        if (not re.fullmatch(r"[a-zA-Z0-9_-]+\.uc\.js", name) or not isinstance(script, dict)
                or script.get("include") != ["chrome://browser/content/browser.xhtml"]):
            raise ValueError(f"Invalid theme.json script: {name}")
    for key in ("chrome", "content"):
        entry = theme["style"][key]
        if not entry.startswith("chrome/") or entry[7:] not in files:
            raise ValueError(f"Missing entry point: {entry}")
    for name, data in files.items():
        if not data:
            raise ValueError(f"Empty chrome file: {name}")
        if not name.endswith(".css"):
            continue
        source = re.sub(r"/\*.*?\*/", "", data.decode(), flags=re.S)
        for match in REFERENCES.finditer(source):
            ref = next(value for value in match.groups() if value)
            if re.match(r"^(?:[a-z][\w+.-]*:|#|//)", ref, re.I):
                continue
            path = re.split(r"[?#]", ref)[0]
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
            if target not in files or target == INVENTORY:
                raise ValueError(f"{name}: missing local dependency {ref}")


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def validate_user_js(payload):
    # The shipped defaults have a deliberately narrow grammar. Never evaluate JS.
    required = {"toolkit.legacyUserProfileCustomizations.stylesheets",
                "svg.context-properties.content.enabled", "layout.css.has-selector.enabled"}
    enabled = {}
    for line_number, raw in enumerate(payload.decode("utf-8").split("\n"), 1):
        line = raw.strip(" \t\r")
        if not line or line.startswith("//"):
            continue
        match = re.fullmatch(r'user_pref\s*\(\s*"([\w.-]+)"\s*,\s*(true|false)\s*\)\s*;', line, re.ASCII)
        if not match:
            raise ValueError(f"user.js:{line_number}: expected one boolean user_pref declaration")
        enabled[match[1]] = match[2] == "true"
    missing = sorted(key for key in required if not enabled.get(key))
    if missing:
        raise ValueError(f"user.js: missing or inactive preferences: {', '.join(missing)}")


def validate_preferences(items, files):
    if not isinstance(items, list) or not items:
        raise ValueError("preferences.json: expected a non-empty list")
    keys, expected = set(), set()
    for index, item in enumerate(items):
        path = f"preferences.json[{index}]"
        if not isinstance(item, dict) or not nonblank(item.get("label")):
            raise ValueError(f"{path}: missing label")
        kind = item.get("type")
        if kind == "text" and "property" not in item:
            continue
        key = item.get("property")
        if not isinstance(key, str) or not re.fullmatch(r"textfox\.sine\.[A-Za-z0-9_-]+", key) or key in keys:
            raise ValueError(f"{path}: invalid or duplicate property")
        keys.add(key)
        default = item.get("defaultValue")
        if kind == "checkbox" and default is False:
            expected.add((key, ""))
            continue
        options = item.get("options")
        if kind != "dropdown" or not nonblank(default) or not isinstance(options, list) or len(options) < 2:
            raise ValueError(f"{path}: invalid control or default for {key}")
        values = set()
        for option in options:
            if (not isinstance(option, dict) or not nonblank(option.get("label"))
                    or not nonblank(option.get("value")) or option["value"] in values):
                raise ValueError(f"{path}: invalid or duplicate option for {key}")
            values.add(option["value"])
        if default not in values:
            raise ValueError(f"{path}: missing default for {key}")
        expected.update((key, value) for value in values if value != default)

    pattern = re.compile(r'-moz-pref\("(textfox\.sine\.[^"]+)"(?:,\s*"([^"]+)")?\)')
    queries = {query for name, data in files.items() if name.endswith(".css")
               for query in pattern.findall(data.decode())}
    if not keys or queries != expected:
        raise ValueError("preferences.json: controls do not match the distributed CSS")


def distribution_contract(files, read):
    """Validate the same payload from a checkout or a committed ZIP."""
    for name in REQUIRED:
        try:
            if not read(name):
                raise ValueError(f"Empty release file: {name}")
        except (FileNotFoundError, KeyError) as exc:
            raise ValueError(f"Missing release file: {name}") from exc
    theme = json.loads(read("theme.json"))
    if (not isinstance(theme, dict) or theme.get("id") != "textfox-waterfox"
            or not nonblank(theme.get("name")) or not nonblank(theme.get("version"))):
        raise ValueError("theme.json: invalid id, name or version")
    if (theme.get("preferences") != "preferences.json" or
            theme.get("style") != {"chrome": "chrome/userChrome.css", "content": "chrome/userContent.css"}):
        raise ValueError("Unexpected entry points in theme.json")
    if INVENTORY not in files:
        raise ValueError(f"Missing {INVENTORY}")
    validate_chrome(files, theme)
    validate_preferences(json.loads(read("preferences.json")), files)
    validate_user_js(read("user.js"))
    check_installers(files[INVENTORY], read)
    return theme


def checkout_files():
    names = git("ls-files", "-z", "--", "chrome/").decode().split("\0")
    files = {}
    for name in names:
        if not name or name == "chrome/" + INVENTORY:
            continue
        path = ROOT / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular file: {name}")
        files[name[7:]] = path.read_bytes()
    return files


def generated_contract(files, read):
    listing = inventory(files).encode()
    updates = pinned_installers(listing, read)
    distribution_contract({**files, INVENTORY: listing},
                          lambda name: updates[name] if name in updates else read(name))
    return {"chrome/" + INVENTORY: listing, **updates}


def git(*args, data=None):
    return subprocess.check_output(["git", *args], cwd=ROOT, input=data)


def archive(commit):
    entries = git("ls-tree", "-rz", commit, "--", "chrome", "misc", "nix",
                  *REQUIRED).rstrip(b"\0").split(b"\0")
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


def verify(directory, artifacts):
    for name, content in artifacts.items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != content:
            raise ValueError(f"Release mismatch for {name}")


def require_new_directory(directory):
    if directory.exists() or directory.is_symlink():
        raise FileExistsError(f"Choose a new release directory: {directory}")


def publish(directory, artifacts):
    require_new_directory(directory)
    directory.parent.mkdir(parents=True, exist_ok=True)
    # Same filesystem, one rename. TemporaryDirectory owns only the workspace,
    # never the published directory, even if an exception follows the rename.
    with TemporaryDirectory(prefix=".textfox-release-", dir=directory.parent) as scratch:
        staged = Path(scratch) / "package"
        staged.mkdir()
        for name, content in artifacts.items():
            (staged / name).write_bytes(content)
        verify(staged, artifacts)
        require_new_directory(directory)
        staged.rename(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--inventory", action="store_true", help="Regenerate the chrome file list and installer digests")
    args = parser.parse_args()
    if args.inventory:
        if args.directory:
            parser.error("--inventory takes no directory")
        updates = generated_contract(checkout_files(), lambda path: (ROOT / path).read_bytes())
        for path in updates:
            target = ROOT / path
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise ValueError(f"Expected a regular file: {path}")
        for path, data in updates.items():
            target = ROOT / path
            if not target.exists() or target.read_bytes().replace(b"\r\n", b"\n") != data.replace(b"\r\n", b"\n"):
                target.write_bytes(data)
        return
    if not args.directory:
        parser.error("a release directory is required")
    if not args.verify:
        require_new_directory(args.directory)
    commit = git("rev-parse", "HEAD").decode().strip()
    payload = archive(commit)
    with ZipFile(BytesIO(payload)) as package:
        prefix = "textfox/chrome/"
        files = {n[len(prefix):]: package.read(n) for n in package.namelist() if n.startswith(prefix)}
        theme = distribution_contract(files, lambda path: package.read("textfox/" + path))
        version = theme["version"]
    digest = sha256(payload).hexdigest()
    manifest = dict(commit=commit, version=version, sha256=digest, file="textfox.zip")
    artifacts = {"textfox.zip": payload, "SHA256SUMS": f"{digest}  textfox.zip\n".encode(),
                 "release.json": (json.dumps(manifest, indent=2) + "\n").encode()}
    if args.verify:
        verify(args.directory, artifacts)
    else:
        publish(args.directory, artifacts)
    print(json.dumps(manifest))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
