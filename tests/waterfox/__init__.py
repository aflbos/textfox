"""Shared helpers for disposable Waterfox sessions."""

import json
from pathlib import Path
import time


ROOT = Path(__file__).resolve().parents[2]


_manifest = json.loads((ROOT / "theme.json").read_text(encoding="utf-8"))
SCRIPTS = tuple(name.removesuffix(".uc.js") for name in _manifest["scripts"]["chrome"])


def chrome_script(name):
    return (ROOT / f"chrome/{name}.uc.js").read_text(encoding="utf-8")


# Use one DataTransfer per simulated gesture, with consistent client and screen
# coordinates. Each scenario chooses when to capture its target geometry.
DRAG_EVENTS = """
const transfer = new DataTransfer();
const dragEvent = (type, x, y, shiftKey = false, altKey = false) => new DragEvent(type, {
  bubbles: true, cancelable: true, dataTransfer: transfer, shiftKey, altKey,
  clientX: x, clientY: y, screenX: window.mozInnerScreenX + x, screenY: window.mozInnerScreenY + y,
});
"""


def wait_for(read, condition, description):
    deadline = time.monotonic() + 5
    while True:
        result = read()
        if result is not None and condition(result):
            return result
        if time.monotonic() >= deadline:
            raise AssertionError(f"{description}: {result}")
        time.sleep(0.05)
