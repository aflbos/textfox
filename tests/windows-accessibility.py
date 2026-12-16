"""Native high contrast and NVDA speech probe for a disposable hosted Windows runner."""

from base64 import b64decode
from contextlib import contextmanager
import ctypes as c
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import time

from accessibility_evidence import NARROW_LIMIT, validate_row
from gecko_session import gecko_profile
from waterfox import ROOT, appearance, moves, wait_for


class Contrast(c.Structure):
    _fields_ = [("size", c.c_uint), ("flags", c.c_uint), ("scheme", c.c_wchar_p)]


@contextmanager
def high_contrast():
    def call(action, value):
        if not c.windll.user32.SystemParametersInfoW(action, c.sizeof(value), c.byref(value), 3 if action == 67 else 0):
            raise c.WinError()
        return value

    def current():
        return call(66, Contrast(c.sizeof(Contrast)))

    original = current()
    saved = Contrast(original.size, original.flags, original.scheme)
    try:
        call(67, Contrast(original.size, original.flags | 1, "High Contrast Black"))
        active = current()
        assert active.flags & 1, "Windows high contrast did not activate"
        yield active.scheme
    finally:
        call(67, saved)
        assert current().flags == saved.flags


# Observe NVDA's own output before synthesis. Never transcribe other applications.
PLUGIN = """
import api
import globalPluginHandler
from pathlib import Path
from speech.extensions import pre_speechQueued
import versionInfo

class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        self.folder = Path(__file__).parent
        pre_speechQueued.register(self.record)
        (self.folder / 'ready').write_text(str(versionInfo.version), encoding='utf8')

    def record(self, speechSequence, **kwargs):
        if api.getForegroundObject().appModule.appName.lower() != 'waterfox':
            return
        words = ' '.join(piece for piece in speechSequence if isinstance(piece, str)).strip()
        if words:
            with (self.folder / 'speech').open('a', encoding='utf8') as f:
                print(words, file=f)

    def terminate(self):
        pre_speechQueued.unregister(self.record)
        super().terminate()
"""


# Sample the unfocused placeholder while the tab has focus. Keep the text
# out of the geometry record. Canvas width is an estimate, not a visual verdict.
ADDRESS = """
const input = document.getElementById("urlbar-input");
const css = getComputedStyle(input, "::placeholder");
const style = getComputedStyle(input);
const ctx = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas").getContext("2d");
ctx.font = css.font || style.font || style.fontSize + " " + style.fontFamily;
return {viewport: innerWidth, scale: devicePixelRatio,
        available: Math.floor(input.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)),
        hint: input.placeholder ? Math.ceil(ctx.measureText(input.placeholder).width) : null};
"""


def matrix(root, output, plugins, scheme):
    controls = runpy.run_path(str(ROOT / "tests/gecko-accessibility.py"))["check_controls"]
    browser = root / "wf/core/waterfox.exe"
    speech = plugins / "speech"
    failures = []
    for scale in (1, 2):
        for vertical in (False, True):
            orientation = "vertical" if vertical else "horizontal"
            label = f"{orientation}-{scale * 100}"
            row = dict(os=platform.platform(), scheme=scheme, nvda=(plugins / "ready").read_text(),
                       revision=os.environ["GITHUB_SHA"], orientation=orientation, scale=scale,
                       run=os.environ["GITHUB_RUN_ID"], attempt=os.environ["GITHUB_RUN_ATTEMPT"],
                       speech={}, drag=False)
            prefs = {"sidebar.verticalTabs": vertical, "sidebar.revamp": True,
                     "browser.tabs.verticalTabs.tree.enabled": True, "accessibility.force_disabled": -1,
                     "layout.css.devPixelsPerPx": str(float(scale))}
            offset = 0

            def observe(step):
                nonlocal offset
                time.sleep(1.2)
                lines = speech.read_text(encoding="utf8").splitlines() if speech.exists() else []
                if step != "start":
                    row["speech"][step] = lines[offset:]
                    print(label, step, lines[offset:])
                if step in ("tab", "address", "menu", "collapsed"):
                    png = execute("""
const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
canvas.width = innerWidth * devicePixelRatio;
canvas.height = Math.min(innerHeight, 320) * devicePixelRatio;
const ctx = canvas.getContext("2d");
ctx.scale(devicePixelRatio, devicePixelRatio);
ctx.drawWindow(window, 0, 0, innerWidth, Math.min(innerHeight, 320), "transparent", 1);
return canvas.toDataURL().split(",")[1];
""")
                    (output / f"{label}-{step}.png").write_bytes(b64decode(png))
                if step == "tab":
                    row["address"] = execute(ADDRESS)
                    samples = execute(appearance.PAINTED, True)
                    row["ratios"] = {}
                    for name, (fg, bg) in samples.items():
                        low, high = sorted((appearance.luminance(fg), appearance.luminance(bg)))
                        row["ratios"][name] = round((high + .05) / (low + .05), 3)
                    print(label, samples, row["ratios"])
                offset = len(lines)

            for drag in (False, True):
                try:
                    with gecko_profile(browser, preferences=prefs, theme_dir=ROOT, headless=False,
                                       command_timeout=40) as (_, _, execute):
                        row["browser"] = execute("""
window.focus();
if (arguments[0] && screen.availWidth > 512) {
  window.restore();
  window.resizeTo(512, screen.availHeight);
} else {
  window.maximize();
}
return [Services.appinfo.name, Services.appinfo.version, Services.appinfo.appBuildID];
""", scale == 2 and not drag)
                        wait_for(lambda: execute("return [devicePixelRatio, gBrowser.tabContainer.verticalMode];"),
                                 lambda state: state == [scale, vertical], label)
                        if scale == 2 and not drag:
                            wait_for(lambda: execute("return innerWidth;"), lambda width: 0 < width <= NARROW_LIMIT,
                                     "Expected a narrow 200% window")
                        row["contrast"] = execute("""
const probe = document.createElementNS("http://www.w3.org/1999/xhtml", "span");
probe.style.cssText = "color: CanvasText !important; background-color: Canvas !important";
document.documentElement.append(probe);
const css = getComputedStyle(probe);
const result = {forced: matchMedia("(forced-colors: active)").matches,
  preferred: matchMedia("(prefers-contrast)").matches,
  colors: [css.color, css.backgroundColor]};
probe.remove();
return result;
""")
                        print(label, row["contrast"])
                        if drag:
                            moves.check_tab_drop_position(execute, orientation)
                            row["drag"] = True
                        else:
                            controls(execute, vertical, label, observe)
                            row["focus"] = True
                        # Browser chrome uses the OS palette independently of the
                        # content document forced-colors media feature.
                        assert row["contrast"]["preferred"] or row["contrast"]["forced"], row["contrast"]
                except Exception as exc:
                    print(label, drag, repr(exc))
                    failures.append((label, drag, repr(exc)))
                finally:
                    (output / (label + ".json")).write_text(json.dumps(row, indent=2), encoding="utf8")
    assert not failures, failures
    for label in sorted(output.glob("*.json")):
        validate_row(label.stem, json.loads(label.read_bytes()))


def main():
    if (os.environ.get("GITHUB_ACTIONS"), os.environ.get("TEXTFOX_RUNNER"), platform.system()) != (
            "true", "github-hosted", "Windows"):
        raise SystemExit("Only run on disposable GitHub-hosted Windows desktops")
    root = Path(os.environ["RUNNER_TEMP"])
    output = root / "native-results"
    output.mkdir()
    config = root / "reader/userConfig"
    plugins = config / "scratchpad/globalPlugins"
    plugins.mkdir(parents=True, exist_ok=True)
    (plugins / "textfox.py").write_text(PLUGIN, encoding="utf8")
    (config / "nvda.ini").write_text("[development]\nenableScratchpadDir = True\n"
                                     "[general]\nshowWelcomeDialogAtStartup = False\nlanguage = en\n"
                                     "[speech]\nsynth = silence\n[update]\nautoCheck = False\n", encoding="utf8")
    reader = root / "reader/nvda.exe"
    with high_contrast() as scheme:
        print("Native contrast", scheme)
        process = subprocess.Popen([reader, "--minimal", "--config-path", config, "--log-file", root / "nvda.log"])
        try:
            for _ in range(60):
                if (plugins / "ready").exists():
                    break
                time.sleep(1)
            else:
                log = (root / "nvda.log").read_text(encoding="utf8", errors="replace")
                for line in log.splitlines():
                    if any(term in line for term in ("ERROR", "Error:", "scratchpad", "textfox")):
                        print(line)
                raise RuntimeError(f"NVDA plug-in did not start, exit={process.poll()}")
            matrix(root, output, plugins, scheme)
        finally:
            subprocess.run([reader, "--quit"], timeout=20)


if __name__ == "__main__":
    main()
