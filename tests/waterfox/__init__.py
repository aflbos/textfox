"""Shared helpers for disposable Waterfox sessions."""

from pathlib import Path
import time


ROOT = Path(__file__).resolve().parents[2]


def wait_for(read, condition, description):
    deadline = time.monotonic() + 5
    while True:
        result = read()
        if result is not None and condition(result):
            return result
        if time.monotonic() >= deadline:
            raise AssertionError(f"{description}: {result}")
        time.sleep(0.05)
