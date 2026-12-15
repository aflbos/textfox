"""Compare native Waterfox, Textfox CSS and Textfox with all three scripts."""

import os
from time import monotonic
from unittest.mock import patch

from benchmark_contract import TREE_WARMUP
from gecko_session import gecko_profile
from waterfox import ROOT, SCRIPTS, chrome_script, metrics, pinned, trees


BATCH_SIZE = 25
COMMAND_TIMEOUT = 30
SESSION_LIMIT = 240


def main():
    args = metrics.arguments(__doc__)
    with (
        patch.dict(os.environ, MOZ_HEADLESS_HEIGHT="1440"),
        gecko_profile(args.browser, preferences=metrics.PREFS, theme_dir=ROOT) as (_, _, execute),
    ):
        data = metrics.report(execute, "performance")
        data["warmup"] = TREE_WARMUP
        execute(chrome_script("tab-move-menu"))
        execute(chrome_script("tab-drop-position"))
        data["drag"] = trees.check_dragged_parent_carries_branch(execute, length=12)
        start = monotonic()
        pinned.check_pinned_favicon_cache(execute)
        data["faviconScenarioMs"] = round((monotonic() - start) * 1000, 2)
    data["trees"] = []
    for deep in (False, True):
        for mode in ("native", "css", "scripts"):
            measure(args.browser, mode, deep, data["trees"])
    metrics.save(args.json, data)


def measure(browser, mode, deep, rows):
    deadline = monotonic() + SESSION_LIMIT
    with gecko_profile(browser, preferences=metrics.PREFS, theme_dir=None if mode == "native" else ROOT,
                       command_timeout=COMMAND_TIMEOUT) as (_, _, execute):
        print(mode, "deep" if deep else "shallow", flush=True)
        if mode == "scripts":
            for name in SCRIPTS:
                source = chrome_script(name)
                if name == "tab-move-menu":
                    hook = "function paintTreeLines()"
                    assert source.count(hook) == 1
                    source = source.replace(hook, "window.measurePaint = paintTreeLines; " + hook)
                execute(source)
        assert execute("""
const tabs = gBrowser.tabContainer;
const themed = getComputedStyle(document.documentElement).getPropertyValue("--tf-bg").trim();
return Boolean(themed) === (arguments[0] !== "native") &&
  (arguments[0] !== "scripts" || (typeof window.measurePaint === "function" &&
   document.getElementById("textfox-tab-drop-position") && tabs.hasAttribute("textfox-pinned-favicons-active")));
""", mode), mode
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
            setup = monotonic() - started
            print(f"Measuring {size} tabs after {setup:.2f}s of setup", flush=True)
            result = execute(MEASURE, mode == "scripts", TREE_WARMUP)
            assert result["depth"] == (11 if deep else 1), result
            assert result["painted"] == (size if mode == "scripts" else 0), result
            assert result["mutationsPerPaint"] == 0, result
            samples = result.pop("samples")
            row = dict(mode=mode, tabs=size, setupSeconds=round(setup, 3), **result)
            for key in samples:
                if samples[key]:
                    row[key] = metrics.timings(samples[key])
            rows.append(row)
            print(row, flush=True)


# Measure synchronous calls. Native code may itself flush layout, so the final
# geometry read measures only the remaining style/layout work, not rasterization.
MEASURE = """
const scripted = arguments[0];
const warmup = arguments[1];
const tabs = window.measureTabs;
const tree = gBrowser.TreeTabsService;
const samples = {stablePaint: [], toggle: [], guides: [], flush: [], total: []};
let mutations = 0;
if (scripted) {
  for (let i = 0; i < warmup.stablePaints; i++) window.measurePaint();
  const observer = new MutationObserver(() => {});
  observer.observe(gBrowser.tabContainer, {attributes: true, subtree: true,
    attributeFilter: ["style", "textfox-tree-color", "textfox-tree-line",
      "textfox-tree-color-root", "textfox-tree-color-auto"]});
  for (let i = 0; i < 40; i++) {
    const start = performance.now();
    window.measurePaint();
    samples.stablePaint.push(performance.now() - start);
  }
  mutations = observer.takeRecords().length;
  observer.disconnect();
}
const depth = Math.max(...tabs.map(tab => tree.getAncestors(tab).length));
const painted = tabs.filter(t => t.hasAttribute("textfox-tree-line")).length;
const probe = tabs[12];
probe.getBoundingClientRect();
for (let i = -warmup.pairs; i < 20; i++) {
  let toggle = 0, guides = 0, flush = 0;
  const start = performance.now();
  for (let j = 0; j < 2; j++) {
    const t0 = performance.now();
    tree.toggleCollapsed(tabs[0]);
    const t1 = performance.now();
    if (scripted) window.measurePaint();
    const t2 = performance.now();
    probe.getBoundingClientRect();
    const t3 = performance.now();
    if (tabs[1].visible !== Boolean(j)) throw Error("Unexpected collapse state");
    toggle += t1 - t0;
    guides += t2 - t1;
    flush += t3 - t2;
  }
  if (i >= 0) {
    samples.total.push(performance.now() - start);
    samples.toggle.push(toggle);
    if (scripted) samples.guides.push(guides);
    samples.flush.push(flush);
  }
}
return {depth, painted, mutationsPerPaint: mutations / 40, samples};
"""


if __name__ == "__main__":
    main()
