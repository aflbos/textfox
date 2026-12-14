"""Measure repeated tree paints in a disposable Waterfox session."""

import os
from time import monotonic
from unittest.mock import patch

from gecko_session import browser_argument, gecko_profile
from waterfox import ROOT, pinned, trees


BATCH_SIZE = 25
COMMAND_TIMEOUT = 30
SESSION_LIMIT = 240


def main():
    args = browser_argument(__doc__)
    prefs = {"sidebar.revamp": True, "sidebar.verticalTabs": True,
             "browser.tabs.verticalTabs.tree.enabled": True}
    script = (ROOT / "chrome/tab-move-menu.uc.js").read_text(encoding="utf-8")
    # Expose the actual painter only inside this disposable benchmark window.
    hook = "function paintTreeLines()"
    assert script.count(hook) == 1
    # Synthetic drag coordinates must stay on screen. A 768px viewport
    # scrolls under the pointer before the last target can receive the drop.
    with (
        patch.dict(os.environ, MOZ_HEADLESS_HEIGHT="1440"),
        gecko_profile(args.browser, preferences=prefs, theme_dir=ROOT) as (_, _, execute),
    ):
        execute(script)
        execute((ROOT / "chrome/tab-drop-position.uc.js").read_text(encoding="utf-8"))
        trees.check_dragged_parent_carries_branch(execute, length=12)
        start = monotonic()
        pinned.check_pinned_favicon_cache(execute)
        print("Favicon scenario including offline navigation ms", round((monotonic() - start) * 1000, 2))
    for deep in (False, True):
        measure(args, prefs, script, hook, deep)


def measure(args, prefs, script, hook, deep):
    deadline = monotonic() + SESSION_LIMIT
    with gecko_profile(args.browser, preferences=prefs, theme_dir=ROOT,
                       command_timeout=COMMAND_TIMEOUT) as (_, _, execute):
        execute(script.replace(hook, "window.measurePaint = paintTreeLines; " + hook))
        print("Waterfox", execute("return Services.appinfo.version;"))
        count = 0
        for size in (100, 300, 500):
            started = monotonic()
            while count < size:
                if monotonic() >= deadline:
                    raise TimeoutError(f"Benchmark exceeded {SESSION_LIMIT}s after {count} tabs")
                target = min(size, count + BATCH_SIZE)
                print(f"Preparing tabs {count + 1}-{target} of {size}", flush=True)
                count = execute("""
const tabs = window.measureTabs ??= [];
while (tabs.length < arguments[0]) {
  const tab = gBrowser.addTrustedTab("about:blank", {skipAnimation: true, createLazyBrowser: true});
  const index = tabs.length;
  if (arguments[1]) {
    if (index % 12) gBrowser.TreeTabsService.attachTab(tab, tabs[index - 1]);
  } else if (index % 5) gBrowser.TreeTabsService.attachTab(tab, tabs[index - index % 5]);
  tabs.push(tab);
}
return tabs.length;
""", target, deep)
                assert count == target, (count, target)
            print(f"Measuring {size} tabs after {monotonic() - started:.2f}s of setup", flush=True)
            result = execute("""
const observer = new MutationObserver(() => {});
observer.observe(gBrowser.tabContainer, {attributes: true, subtree: true,
  attributeFilter: ["style", "textfox-tree-color", "textfox-tree-line",
    "textfox-tree-color-root", "textfox-tree-color-auto"]});
for (let i = 0; i < 5; i++) window.measurePaint();
observer.takeRecords();
const samples = [];
for (let i = 0; i < 40; i++) {
  const start = performance.now();
  window.measurePaint();
  samples.push(performance.now() - start);
}
samples.sort((a, b) => a - b);
const mutations = observer.takeRecords().length;
observer.disconnect();
const tree = gBrowser.TreeTabsService;
const depth = Math.max(...window.measureTabs.map(tab => tree.getAncestors(tab).length));
return {depth, painted: window.measureTabs.filter(t => t.hasAttribute("textfox-tree-line")).length,
  mutationsPerPaint: mutations / samples.length,
  medianMs: (samples[19] + samples[20]) / 2, p95Ms: samples[37]};
""")
            print(size, result, flush=True)
            assert result["depth"] == (11 if deep else 1), result
            assert result["painted"] == size, result
            assert result["mutationsPerPaint"] == 0, result
            if deep:
                print(size, execute("""
const root = window.measureTabs[0];
const samples = [];
for (let i = 0; i < 20; i++) {
  const start = performance.now();
  for (let j = 0; j < 2; j++) {
    gBrowser.TreeTabsService.toggleCollapsed(root);
    window.measurePaint();
    window.measureTabs[12].getBoundingClientRect();
    if (window.measureTabs[1].visible !== Boolean(j)) throw Error("Unexpected collapse state");
  }
  samples.push(performance.now() - start);
}
samples.sort((a,b) => a - b);
return {collapseExpandLayoutMedianMs: (samples[9]+samples[10])/2, p95Ms: samples[18]};
"""), flush=True)


if __name__ == "__main__":
    main()
