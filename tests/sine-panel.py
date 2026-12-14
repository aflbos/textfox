"""Exercise the installed Sine panel offline against two local Git revisions."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import zipfile

from gecko_session import gecko_profile
from waterfox import ROOT


def wait(execute, condition):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if execute("return " + condition):
            return
        time.sleep(0.25)
    raise AssertionError("Sine panel timed out waiting for " + condition)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("browser", type=Path)
    parser.add_argument("chrome", type=Path, help="Directory containing a trusted Sine JS and utils installation")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="textfox-panel-") as tmp:
        root = Path(tmp)
        # Never launch with an existing profile or copy its mod registry.
        for name in ("JS", "utils"):
            shutil.copytree(args.chrome / name, root / "chrome" / name)
        (root / "chrome/sine-mods").mkdir()
        shutil.copyfile(ROOT / "user.js", root / "user.js")
        manifests = []
        for index, revision in enumerate(("aa2115c", "HEAD")):
            archive = root / f"{index}.zip"
            subprocess.run(["git", "archive", "--format=zip", "--prefix=textfox-main/",
                            f"--output={archive}", revision], cwd=ROOT, check=True)
            with zipfile.ZipFile(archive) as package:
                manifests.append(package.read("textfox-main/theme.json").decode())
        prefs = {"sine.allow-unsafe-js": True, "sine.auto-updates": False}
        with gecko_profile(args.browser.resolve(), preferences=prefs, theme_dir=root,
                           command_timeout=40) as (_, profile, execute):
            panel(execute, root, profile, manifests)


def panel(execute, root, profile, manifests):
    # Substitute only the network responses. Sine's own UI handlers, ZIP
    # extraction, registry, update comparison and script loader run unchanged.
    execute("""
const api = ChromeUtils.importESModule("chrome://userscripts/content/utils/uc_api.sys.mjs").default;
const base = arguments[0], manifests = arguments[1];
window.textfoxRevision = 0;
api.fetch = async url => {
  if (url.endsWith("/theme.json")) return JSON.parse(manifests[window.textfoxRevision]);
  if (url.startsWith("https://api.github.com/repos/aflbos/textfox")) {
    return {updated_at: window.textfoxRevision ? "2026-12-14T00:00:00Z" : "2026-11-01T00:00:00Z"};
  }
  return {};
};
const unpack = api.unpackRemoteArchive.bind(api);
api.unpackRemoteArchive = options => unpack({...options, url: base + "/" + window.textfoxRevision + ".zip"});
window.openPreferences("paneGeneral");
""", root.as_uri(), manifests)
    wait(execute, '!!gBrowser.selectedBrowser.contentDocument?.querySelector("#sineInstallationCustom input")')
    execute("""
const doc = gBrowser.selectedBrowser.contentDocument;
doc.querySelector("#category-sine-mods").click();
doc.querySelector("#sineInstallationCustom input").value = "aflbos/textfox";
doc.querySelector("#sineInstallationCustom .sineMarketplaceItemButton").click();
""")
    registry = profile / "chrome/sine-mods"
    package = registry / "textfox-waterfox"
    lookup = """(async () => {
  const utils = ChromeUtils.importESModule("chrome://userscripts/content/core/utils.sys.mjs").default;
  return (await utils.getMods())["textfox-waterfox"]?.updatedAt;
})()"""
    wait(execute, lookup + '.then(date => date?.startsWith("2026-11"))')
    assert (package / "chrome/userContent.css").is_file()
    assert not (package / "chrome/content-config.css").exists()
    print("PASS Sine panel installed the pre-migration revision")
    execute("""
window.textfoxRevision = 1;
gBrowser.selectedBrowser.contentDocument.querySelector(".manual-update").click();
""")
    wait(execute, lookup + '.then(date => date?.startsWith("2026-12"))')
    metadata = json.loads((registry / "mods.json").read_text(encoding="utf-8"))
    assert metadata["textfox-waterfox"]["enabled"]
    with zipfile.ZipFile(root / "1.zip") as archive:
        for name in archive.namelist():
            if name.startswith("textfox-main/chrome/") and not name.endswith("/"):
                assert (package / name.removeprefix("textfox-main/")).read_bytes() == archive.read(name), name
    print("PASS Sine panel updated all chrome files to HEAD")
    wait(execute, """!!document.getElementById("textfox-move-tab-back") &&
        !!document.getElementById("textfox-tab-drop-position") &&
        gBrowser.tabContainer.hasAttribute("textfox-pinned-favicons-active")""")
    print("PASS Sine loaded all three browser scripts")


if __name__ == "__main__":
    main()
