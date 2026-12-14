"""Start the packaged browser and verify its own AutoConfig publishes both bundles."""

import hashlib
import subprocess
import tempfile
import time
from pathlib import Path

from gecko_session import browser_argument


def main():
    browser = browser_argument(__doc__).browser
    with tempfile.TemporaryDirectory(prefix="textfox-wrapper-") as tmp:
        profile = Path(tmp)
        screenshot = profile / "page.png"
        # The first publication requests a restart. Allow the browser to finish
        # that startup, then check that a second launch leaves both files intact.
        for run in range(2):
            subprocess.run([
                str(browser), "-headless", "-no-remote", "-offline", "-profile", str(profile),
                "-screenshot", str(screenshot), "about:blank",
            ], check=True, timeout=90)
            chrome = profile / "chrome"
            deadline = time.monotonic() + 30
            # The restart requested by the first installation can consume
            # the screenshot command. The idempotent launch must render.
            while not (chrome / "userContent.css").is_file() and time.monotonic() < deadline:
                time.sleep(0.2)
            if run:
                assert screenshot.is_file() and screenshot.stat().st_size > 0, "Repeat launch did not render"
            screenshot.unlink(missing_ok=True)
            assert not list(chrome.glob(".textfox-nix-*.pending"))
            timestamps = []
            for name in ("userChrome.css", "userContent.css"):
                sheet = chrome / name
                header, body = sheet.read_bytes().split(b"\n", 1)
                assert header.decode() == f"/* Textfox Nix SHA-256: {hashlib.sha256(body).hexdigest()} */"
                assert b"--tf-border-width" in body
                timestamps.append(sheet.stat().st_mtime_ns)
            if run:
                assert timestamps == first, "Unchanged stylesheets were rewritten"
            else:
                first = timestamps
        print("PASS wrapped Firefox startup, integrity and repeat launch")


if __name__ == "__main__":
    main()
