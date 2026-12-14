"""Measure parent memory and detect retained UI across repeated script reloads."""

from gecko_session import browser_argument, gecko_profile
from waterfox import ROOT


SNAPSHOT = """
return (async () => {
  const memory = Cc["@mozilla.org/memory-reporter-manager;1"].getService(Ci.nsIMemoryReporterManager);
  await new Promise(resolve => memory.minimizeMemoryUsage(resolve));
  Cu.forceGC();
  Cu.forceCC();
  Cu.forceGC();
  const live = window.textfoxRefs.filter(ref => ref.deref() !== undefined).length;
  return {resident: memory.resident, heap: memory.heapAllocated, live};
})();
"""


def main():
    browser = browser_argument(__doc__).browser
    scripts = ["tab-move-menu", "tab-drop-position", "pinned-favicons"]
    source = "\n".join((ROOT / f"chrome/{name}.uc.js").read_text(encoding="utf-8") for name in scripts)
    prefs = {"sidebar.revamp": True, "sidebar.verticalTabs": True,
             "browser.tabs.verticalTabs.tree.enabled": True}
    with gecko_profile(browser, preferences=prefs, theme_dir=ROOT, command_timeout=60) as (_, _, execute):
        print("Waterfox", execute("return Services.appinfo.version;"))
        execute("""
window.textfoxRefs = [];
const tabs = Array.from({length: 20}, () =>
  gBrowser.addTrustedTab("about:blank", {skipAnimation: true, createLazyBrowser: true}));
for (let i = 1; i < tabs.length; i++) gBrowser.TreeTabsService.attachTab(tabs[i], tabs[0]);
""")
        cycle = """
return (async () => {
  const cleanups = [];
  const move = gBrowser.moveTabForward;
  const drag = TreeTabsDnD.getAttachTarget;
  window.addUnloadListener = callback => cleanups.push(callback);
  try {
""" + source + """
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    if (cleanups.length !== 3) throw new Error("Missing unload callbacks");
    for (const id of ["textfox-move-tab-back", "textfox-tab-drop-position"]) {
      window.textfoxRefs.push(new WeakRef(document.getElementById(id)));
    }
  } finally {
    for (const cleanup of cleanups.reverse()) cleanup();
    delete window.addUnloadListener;
  }
  const tabs = gBrowser.tabContainer;
  return move === gBrowser.moveTabForward && drag === TreeTabsDnD.getAttachTarget &&
    !tabs.hasAttribute("textfox-pinned-favicons-active") && !tabs.hasAttribute("textfox-tree-disclosure") &&
    !document.querySelector("#textfox-move-tab-back, #textfox-tab-drop-position, [textfox-tree-line]");
})();
"""
        for _ in range(5):
            assert execute(cycle), "Warm-up cleanup failed"
        for count in range(0, 51, 10):
            if count:
                for _ in range(10):
                    assert execute(cycle), "Native behavior or UI was not restored"
            sample = execute(SNAPSHOT)
            if not count:
                baseline = sample
            values = {key: round(sample[key] / 2**20, 2) for key in ("resident", "heap")}
            print(count, "cycles, parent MiB", values, "live nodes", sample["live"], flush=True)
        assert not sample["live"], "Script UI still reachable after collection"
        print("PASS 50 reloads, post-collection delta MiB",
              {key: round((sample[key] - baseline[key]) / 2**20, 2) for key in ("resident", "heap")})


if __name__ == "__main__":
    main()
