"""Interleave layout controls in one disposable 500-tab Waterfox window."""

import runpy

from benchmark_contract import TREE_WARMUP
from gecko_session import gecko_profile
from waterfox import ROOT, SCRIPTS, chrome_script, metrics


CONTROLS = {
    "incremental": "",
    "full": "",
    "style-probe": "",
    "no-guides": ".tabbrowser-tab[textfox-tree-line]::before { content: none !important; }",
    "no-animation": ".tabbrowser-tab, .tabbrowser-tab * { animation: none !important; transition: none !important; }",
    "no-position": ".tabbrowser-tab, .tabbrowser-tab > .tab-stack { transform: none !important; translate: none !important; }"
                   ".tabbrowser-tab[textfox-tree-line]::before { inset: 0 !important; }",
}

# Verify that a partial refresh produces the same attributes as recomputing
# every row on a different, nested tree. Include hidden children and clearing.
PARITY = """
const tree = gBrowser.TreeTabsService;
const snapshot = () => window.measureTabs.map(t => [
  t.style.getPropertyValue("--textfox-tree-lines"),
  ...["line", "color", "color-root", "color-auto"].map(a => t.getAttribute("textfox-tree-" + a))
]);
window.measurePaint();
for (const index of [15, 12, 12, 15, 0, 0]) {
  tree.toggleCollapsed(window.measureTabs[index]);
  window.measurePaint();
  if (!window.partial) throw Error("Expected incremental refresh at " + index);
  const partial = JSON.stringify(snapshot());
  window.measureFull();
  if (JSON.stringify(snapshot()) !== partial) throw Error("Decoration mismatch at " + index);
}
for (let round = 0; round < 2; round++) {
  for (const index of [0, 12]) tree.toggleCollapsed(window.measureTabs[index]);
  window.measurePaint();
  if (window.partial) throw Error("Batched changes across roots require a full refresh");
}
return true;
"""


def main():
    args = metrics.arguments(__doc__)
    workload = runpy.run_path(str(ROOT / "tests/waterfox-benchmark.py"))["MEASURE"]
    with gecko_profile(args.browser, preferences=metrics.PREFS, theme_dir=ROOT, command_timeout=60) as (_, _, execute):
        report = metrics.report(execute, "layout-diagnostics")
        report["rounds"] = []
        for name in SCRIPTS:
            source = chrome_script(name)
            if name == "tab-move-menu":
                source = source.replace("function paintTreeLines() {", """
window.measurePaint = paintTreeLines;
window.measureFull = () => { fullPaint = true; paintTreeLines(); };
function paintTreeLines() {""").replace("const branch = changedBranch(tree);",
                                       "const branch = changedBranch(tree); window.partial = !!branch;")
            execute(source)
        for count in range(25, 501, 25):
            execute("""
const rows = window.measureTabs ??= [];
while (rows.length < arguments[0]) {
  const tab = gBrowser.addTrustedTab("about:blank", {skipAnimation: true, createLazyBrowser: true});
  if (rows.length % 12) gBrowser.TreeTabsService.attachTab(tab, rows.at(-1));
  rows.push(tab);
}
""", count)
        assert execute(PARITY)
        print("PASS incremental and full tree decorations agree at 500 tabs")
        execute("""
window.controlStyle = document.createElementNS("http://www.w3.org/1999/xhtml", "style");
document.documentElement.append(window.controlStyle);
""")
        for index in range(3):
            series = {}
            names = list(CONTROLS)
            for name in names[index:] + names[:index]:
                execute("window.controlStyle.textContent = arguments[0];", CONTROLS[name])
                script = workload.replace("window.measurePaint()", "window.measureFull()") if name == "full" else workload
                if name == "style-probe":
                    script = (script.replace("flush: []", "style: [], flush: []")
                              .replace("flush = 0;", "flush = 0, style = 0;")
                              .replace("const t2 = performance.now();", """
const styled = performance.now();
getComputedStyle(probe).color;
const t2 = performance.now();
style += t2 - styled;""")
                              .replace("guides += t2", "guides += styled")
                              .replace("samples.flush.push(flush);", "samples.style.push(style); samples.flush.push(flush);"))
                data = execute(script, True, TREE_WARMUP)
                assert data["depth"] == 11 and data["painted"] == 500 and not data["mutationsPerPaint"]
                assert execute("return window.partial;") == (name != "full")
                series[name] = {key: metrics.timings(values) for key, values in data["samples"].items()}
                print(index + 1, name, series[name], flush=True)
            report["rounds"].append(series)
        metrics.save(args.json, report)


if __name__ == "__main__":
    main()
