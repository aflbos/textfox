"""Check script retention, tab churn and memory trends in disposable Waterfox windows."""

from statistics import linear_regression
from time import monotonic

from benchmark_contract import MEMORY_WARMUP
from gecko_session import gecko_profile
from waterfox import ROOT, SCRIPTS, chrome_script, metrics


SNAPSHOT = """
return (async () => {
  const memory = Cc["@mozilla.org/memory-reporter-manager;1"].getService(Ci.nsIMemoryReporterManager);
  await new Promise(resolve => memory.minimizeMemoryUsage(resolve));
  Cu.forceGC();
  Cu.forceCC();
  Cu.forceGC();
  const proc = await ChromeUtils.requestProcInfo();
  const live = {};
  for (const [key, refs] of Object.entries(window.textfoxRefs)) {
    window.textfoxRefs[key] = refs.filter(ref => ref.deref() !== undefined);
    live[key] = window.textfoxRefs[key].length;
  }
  return {resident: memory.resident, heap: memory.heapAllocated, live,
          children: proc.children.reduce((total, child) => total + child.memory, 0),
          childProcesses: proc.children.length};
})();
"""

SETUP = """
return (async extended => {
  window.textfoxRefs = {nodes: [], callbacks: []};
  window.textfoxWindows = [window];
  if (extended) {
    const w = window.OpenBrowserWindow();
    await new Promise(resolve => {
      const ready = (subject, topic) => {
        if (subject !== w) return;
        Services.obs.removeObserver(ready, topic);
        resolve();
      };
      Services.obs.addObserver(ready, "browser-delayed-startup-finished");
    });
    window.textfoxWindows.push(w);
  }
  for (const w of window.textfoxWindows) {
    const browser = w.gBrowser;
    const tabs = Array.from({length: extended ? 100 : 20}, () =>
      browser.addTrustedTab("about:blank", {skipAnimation: true, createLazyBrowser: true}));
    for (const tab of tabs.slice(1)) browser.TreeTabsService.attachTab(tab, tabs[0]);
  }
  return window.textfoxWindows.length;
})(arguments[0]);
"""

CYCLE = """
return (async () => {
  const refs = window.textfoxRefs;
  const extended = window.textfoxWindows.length > 1;
  const reload = async window => {
    const {document, gBrowser, TreeTabsDnD} = window;
    const initialCount = gBrowser.tabs.length;
    const cleanups = [];
    const move = gBrowser.moveTabForward;
    const drag = TreeTabsDnD.getAttachTarget;
    window.addUnloadListener = callback => cleanups.push(callback);
    try {
      /* scripts */
      if (extended) {
        const tab = gBrowser.addTrustedTab("about:blank", {skipAnimation: true, createLazyBrowser: true});
        gBrowser.pinTab(tab);
        gBrowser.unpinTab(tab);
        gBrowser.removeTab(tab, {animate: false});
      }
      await new Promise(resolve => window.requestAnimationFrame(() => window.requestAnimationFrame(resolve)));
      if (cleanups.length !== 3) throw new Error("Missing unload callbacks");
      for (const id of ["textfox-move-tab-back", "textfox-tab-drop-position"]) {
        refs.nodes.push(new WeakRef(document.getElementById(id)));
      }
      for (const callback of cleanups) refs.callbacks.push(new WeakRef(callback));
    } finally {
      for (const cleanup of cleanups.reverse()) cleanup();
      delete window.addUnloadListener;
    }
    const tabs = gBrowser.tabContainer;
    return gBrowser.tabs.length === initialCount &&
      move === gBrowser.moveTabForward && drag === TreeTabsDnD.getAttachTarget &&
      !tabs.hasAttribute("textfox-pinned-favicons-active") && !tabs.hasAttribute("textfox-tree-disclosure") &&
      !document.querySelector("#textfox-move-tab-back, #textfox-tab-drop-position, [textfox-tree-line]");
  };
  return (await Promise.all(window.textfoxWindows.map(reload))).every(Boolean);
})();
"""


def main():
    args = metrics.arguments(__doc__, memory=True)
    source = "\n".join(chrome_script(name) for name in SCRIPTS)
    cycle = CYCLE.replace("/* scripts */", source)
    with gecko_profile(args.browser, preferences=metrics.PREFS, theme_dir=ROOT, command_timeout=90) as (_, _, execute):
        data = metrics.report(execute, "memory")
        windows = execute(SETUP, args.extended)
        assert windows == (2 if args.extended else 1)
        data.update(windows=windows, cycles=args.cycles, tabsPerWindow=100 if args.extended else 20,
                    warmup=MEMORY_WARMUP, samples=[])
        for _ in range(data["warmup"]):
            assert execute(cycle), "Warm-up cleanup failed"
        start = monotonic()
        for count in range(0, args.cycles + 1, 10):
            if count:
                for _ in range(10):
                    assert execute(cycle), "Native behavior or UI was not restored"
            sample = execute(SNAPSHOT)
            sample.update(cycles=count, seconds=round(monotonic() - start, 2))
            data["samples"].append(sample)
            print(count, "cycles, MiB", {k: round(sample[k] / 2**20, 2) for k in ("resident", "heap", "children")},
                  "live", sample["live"], flush=True)
        if args.extended:
            execute("window.textfoxWindows.pop().close();")
        data["deltaMiB"] = {}
        data["slopeMiBPer100Cycles"] = {}
        for key in ("resident", "heap", "children"):
            values = [row[key] / 2**20 for row in data["samples"]]
            trend = linear_regression([row["cycles"] for row in data["samples"]], values)
            data["deltaMiB"][key] = round(values[-1] - values[0], 2)
            data["slopeMiBPer100Cycles"][key] = round(trend.slope * 100, 2)
        metrics.save(args.json, data)
        assert not any(sample["live"].values()), sample
        print("PASS", args.cycles, "cycles across", windows, "windows, delta MiB", data["deltaMiB"])


if __name__ == "__main__":
    main()
