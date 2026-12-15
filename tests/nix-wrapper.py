"""Start the packaged browser and verify its own AutoConfig publishes both bundles."""

import fcntl
import hashlib
import os
import signal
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
        chrome = profile / "chrome"
        args = [str(browser), "-headless", "-no-remote", "-offline", "-profile", str(profile)]
        # The initial AutoConfig restart exits the launcher and leaves a
        # replacement browser holding the profile. Give this test its own
        # process group so cleanup cannot affect another Firefox session.
        with subprocess.Popen([*args, "about:blank"], start_new_session=True) as launcher:
            try:
                launcher.wait(timeout=60)
                assert launcher.returncode == 0
                assert (chrome / "userContent.css").is_file()
            finally:
                try:
                    os.killpg(launcher.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass

        def installed():
            assert not list(chrome.glob(".textfox-nix-*.pending"))
            timestamps = []
            for name in ("userChrome.css", "userContent.css"):
                sheet = chrome / name
                header, body = sheet.read_bytes().split(b"\n", 1)
                assert header.decode() == f"/* Textfox Nix SHA-256: {hashlib.sha256(body).hexdigest()} */"
                assert b"--tf-border-width" in body
                timestamps.append(sheet.stat().st_mtime_ns)
            return timestamps

        first = installed()
        # Wait for the Linux profile lock to be released before reopening.
        deadline = time.monotonic() + 20
        with (profile / ".parentlock").open("a") as lock:
            while True:
                try:
                    fcntl.lockf(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise RuntimeError("The restarted Firefox still holds the test profile")
                    time.sleep(0.2)
        subprocess.run([*args, "-screenshot", str(screenshot), "about:blank"], check=True, timeout=90)
        assert screenshot.is_file() and screenshot.stat().st_size > 0, "Repeat launch did not render"
        assert installed() == first, "Unchanged stylesheets were rewritten"
        print("PASS wrapped Firefox startup, integrity and repeat launch")


if __name__ == "__main__":
    main()
