"""Measure repeated tree paints in a disposable Waterfox session."""

from time import monotonic

from gecko_session import browser_argument, gecko_profile
from waterfox import ROOT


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
  if (index % 5) gBrowser.TreeTabsService.attachTab(tab, tabs[index - index % 5]);
  tabs.push(tab);
}
return tabs.length;
""", target)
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
return {painted: window.measureTabs.filter(t => t.hasAttribute("textfox-tree-line")).length,
  mutationsPerPaint: mutations / samples.length,
  medianMs: (samples[19] + samples[20]) / 2, p95Ms: samples[37]};
""")
            print(size, result, flush=True)
            assert result["painted"] == size, result
            assert result["mutationsPerPaint"] == 0, result


if __name__ == "__main__":
    main()
