#!/usr/bin/env python3
"""Exercise the AutoConfig installer with Gecko's actual profile file APIs."""

import hashlib
import json
from pathlib import Path

from gecko_session import browser_argument, gecko_profile


ROOT = Path(__file__).resolve().parents[1]
STYLESHEETS = ("userChrome.css", "userContent.css")
INSTALLER = (ROOT / "nix/pkgs/install-profile.js").read_text(encoding="utf-8")


def package(directory, version):
    directory.mkdir()
    for name in STYLESHEETS:
        body = (f"/* {name}: {version} — " + ("áßπ" * 800) + " */\n").encode()
        checksum = hashlib.sha256(body).hexdigest()
        (directory / name).write_bytes(
            f"/* Textfox Nix SHA-256: {checksum} */\n".encode() + body
        )
    return directory


def installer_script(source):
    return """
const nativeServices = Services;
const messages = [];
let restarts = 0;
((Services) => {
""" + INSTALLER + """
installTextfoxProfile(""" + json.dumps(str(source)) + """);
})({
  dirsvc: nativeServices.dirsvc,
  console: {logStringMessage(message) { messages.push(message); }},
  startup: {quit() { restarts += 1; }}
});
return {messages, restarts, version: nativeServices.appinfo.version};
"""


def check_profile(work, profile, execute):
    def install(source):
        return execute(installer_script(source))

    def check_stylesheets(source):
        for name in STYLESHEETS:
            assert (chrome / name).read_bytes() == (source / name).read_bytes(), name

    chrome = profile / "chrome"
    first = package(work / "first", "v1")
    second = package(work / "second", "v2")
    corrupt = package(work / "corrupt", "v3")
    (corrupt / "userContent.css").write_bytes(b"/* bad checksum */\n")

    # Force a failure between the two safe-stream commits, using real Gecko files.
    hook = "publish(change.output, change.stillOwned);"
    script = installer_script(first)
    assert script.count(hook) == 1
    interrupted = script.replace(hook, """
        if (change.destination.leafName === "userContent.css") throw Error("test interruption");
    """ + hook)
    for _ in range(2):
        result = execute(interrupted)
        assert not result["restarts"] and "test interruption" in str(result["messages"]), result
        assert not (chrome / "userChrome.css").exists()
        assert (chrome / "userContent.css").read_bytes() == b"/* Textfox Nix: pending stylesheet */\n"
    print("PASS repeated second-publication failures leave no active first sheet")

    result = install(first)
    assert result["restarts"] == 1 and not result["messages"], result
    assert not list(chrome.glob(".textfox-nix-*.pending"))
    check_stylesheets(first)
    print(f"PASS fresh profile with byte-exact CSS (Gecko {result['version']})")

    # Crash after safe-stream finish but before releasing the reservation.
    marker = chrome / ".textfox-nix-userChrome.css.pending"
    marker.mkdir()
    result = install(first)
    assert not marker.exists() and not result["messages"] and result["restarts"] == 0, result
    published = chrome / "userChrome.css"
    published.write_bytes(b"")
    result = install(second)
    assert result["restarts"] == 0 and published.read_bytes() == b"", result
    assert (chrome / "userContent.css").read_bytes() == (first / "userContent.css").read_bytes()
    published.write_bytes((first / "userChrome.css").read_bytes())
    print("PASS stale publication marker cannot authorize overwriting a later empty edit")

    for name in STYLESHEETS:
        stale = chrome / f".textfox-nix-{name}.pending"
        stale.mkdir()
        sheet = chrome / name
        sheet.write_bytes(b"")
        result = install(second)
        assert result["messages"] and not result["restarts"] and not stale.exists(), result
        assert sheet.read_bytes() == b""
        sheet.write_bytes((first / name).read_bytes())
        check_stylesheets(first)
    print("PASS empty edits before recovery survive stale markers on either sheet")

    # Simulate a crash after reserving an entry but before safe-stream finish.
    reserved = chrome / "userContent.css"
    marker = chrome / ".textfox-nix-userContent.css.pending"
    marker.mkdir()
    reserved.write_bytes(b"/* Textfox Nix: pending stylesheet */\n")
    result = install(first)
    assert result["restarts"] == 1 and not result["messages"], result
    assert not marker.exists()
    check_stylesheets(first)
    print("PASS interrupted initial write resumes from an exact placeholder")

    pair = chrome / ".textfox-nix-pair.pending"
    pair.mkdir()
    published.write_bytes((second / "userChrome.css").read_bytes())
    result = install(second)
    assert not pair.exists() and result["restarts"] == 1 and not result["messages"], result
    check_stylesheets(second)
    print("PASS crash between publications resumes the pair on startup")
    install(first)

    unrelated = chrome / "unrelated.css"
    unrelated.write_bytes(b"/* user custom file */\n")
    result = install(second)
    assert result["restarts"] == 1 and not result["messages"], result
    check_stylesheets(second)
    assert unrelated.read_bytes() == b"/* user custom file */\n"
    print("PASS managed upgrade preserves unrelated files")

    result = install(second)
    assert result["restarts"] == 0 and not result["messages"], result
    print("PASS reapplying the same version is a no-op")

    result = install(corrupt)
    assert result["restarts"] == 0 and any(
        "Invalid Nix package stylesheet" in item for item in result["messages"]
    ), result
    check_stylesheets(second)
    print("PASS invalid package leaves both stylesheets intact")

    edited = chrome / "userContent.css"
    content = edited.read_bytes() + b"/* local rule */\n"
    edited.write_bytes(content)
    result = install(first)
    assert result["restarts"] == 0 and any(
        "Keeping userContent.css" in item for item in result["messages"]
    ), result
    assert edited.read_bytes() == content
    assert (chrome / "userChrome.css").read_bytes() == (second / "userChrome.css").read_bytes()
    print("PASS edited CSS blocks changes to both stylesheets")


def main():
    with gecko_profile(browser_argument(__doc__).browser) as (work, profile, execute):
        check_profile(work, profile, execute)


if __name__ == "__main__":
    main()
