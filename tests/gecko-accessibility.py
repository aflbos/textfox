"""Check Gecko's accessibility tree and forced colors in disposable profiles."""

from gecko_session import browser_argument, gecko_profile
from waterfox import ROOT, SCRIPTS, chrome_script, moves, wait_for


CHECK = """
const service = Cc["@mozilla.org/accessibilityService;1"].getService(Ci.nsIAccessibilityService);
const tab = gBrowser.selectedTab;
const nodes = [tab, document.getElementById("urlbar-input"), document.getElementById("PanelUI-menu-button")];
return nodes.map(node => {
  const a = service.getAccessibleFor(node);
  if (!a) return null;
  const state = {}, extra = {};
  a.getState(state, extra);
  return [service.getStringRole(a.role), a.name, !!(state.value & Ci.nsIAccessibleStates.STATE_SELECTED),
    !!(state.value & Ci.nsIAccessibleStates.STATE_FOCUSED)];
});
"""


def check_tree(execute):
    labels = []
    for expanded in (True, False, True):
        state = wait_for(lambda: execute("""
const node = gBrowser.selectedTab.querySelector(".tab-tree-disclosure");
const srv = Cc["@mozilla.org/accessibilityService;1"].getService(Ci.nsIAccessibilityService);
const a = node && srv.getAccessibleFor(node);
if (!a) return null;
const state = {}, extra = {};
a.getState(state, extra);
return [node.getAttribute("aria-expanded"), window.testChild.hasAttribute("data-tree-hidden"),
        srv.getStringRole(a.role), a.name,
        !!(state.value & Ci.nsIAccessibleStates.STATE_EXPANDED),
        !!(state.value & Ci.nsIAccessibleStates.STATE_COLLAPSED)];
"""), lambda row: row[:3] == [str(expanded).lower(), not expanded, "pushbutton"]
                         and row[4:] == [expanded, not expanded]
                         and (row[3] or "").strip() and (not labels or row[3] != labels[-1]),
                         "Tree disclosure and child visibility did not change together")
        labels.append(state[3])
        if len(labels) < 3:
            execute("gBrowser.TreeTabsService.toggleCollapsed(gBrowser.selectedTab);")
    assert labels[0] == labels[2], labels


def check_controls(execute, vertical, label, observe=None):
    for name in SCRIPTS:
        execute(chrome_script(name))
    if vertical:
        execute("""
window.testChild = gBrowser.addTrustedTab("about:blank", {skipAnimation: true});
gBrowser.TreeTabsService.attachTab(window.testChild, gBrowser.selectedTab);
""")
    if observe:
        observe("start")
    execute("Services.focus.setFocus(gBrowser.selectedTab, Ci.nsIFocusManager.FLAG_BYKEY);")
    result = wait_for(lambda: execute(CHECK), lambda rows: all(rows) and rows[0][3],
                      "Missing accessible controls or tab focus")
    assert [row[0] for row in result] == ["pagetab", "editcombobox", "pushbutton"], result
    assert all((row[1] or "").strip() for row in result), result
    assert result[0][2], result
    print("PASS named tab, address field and menu with selection and focus", label)
    wait_for(lambda: execute("""
const tab = gBrowser.selectedTab;
const css = getComputedStyle(tab.querySelector(".tab-background"));
return (arguments[1] || matchMedia("(forced-colors: active)").matches) &&
  gBrowser.tabContainer.verticalMode === arguments[0] && tab.matches(":focus-visible") &&
  css.outlineStyle === "dashed" && parseFloat(css.outlineWidth) >= 2 &&
  css.outlineColor !== "rgba(0, 0, 0, 0)";
""", vertical, observe is not None), bool, label)
    print("PASS visible keyboard outline", label)
    if observe:
        observe("tab")
    execute("gURLBar.focus();")
    result = wait_for(lambda: execute(CHECK), lambda rows: all(rows) and rows[1][3],
                      "Accessible focus did not move to the address field")
    assert result[0][2] and not result[0][3], result
    print("PASS accessible focus moves independently of selection", label)
    if observe:
        observe("address")
    if vertical:
        check_tree(execute)
        print("PASS tree disclosure role, state and action name", label)
    execute("""
Services.focus.moveFocus(window, null, Ci.nsIFocusManager.MOVEFOCUS_FORWARD, Ci.nsIFocusManager.FLAG_BYKEY);
""")
    for _ in range(12):
        if execute('return document.activeElement.id === "PanelUI-menu-button";'):
            break
        execute("""
document.activeElement.dispatchEvent(new KeyboardEvent("keydown",
  {key: "ArrowRight", code: "ArrowRight", keyCode: 39, bubbles: true, cancelable: true}));
""")
    wait_for(lambda: execute(CHECK), lambda rows: all(rows) and rows[0][2]
             and [row[3] for row in rows] == [False, False, True] and (rows[2][1] or "").strip(),
             f"Keyboard navigation did not reach the accessible menu {label}")
    print("PASS keyboard focus reaches named menu", label)
    if observe:
        observe("menu")
    execute("Services.focus.setFocus(gBrowser.selectedTab, Ci.nsIFocusManager.FLAG_BYKEY);")
    wait_for(lambda: execute(CHECK), lambda rows: all(rows) and rows[0][2]
             and [row[3] for row in rows] == [True, False, False] and rows[0][1] == result[0][1],
             f"Accessible focus did not return to the selected tab {label}")
    print("PASS focus returns to the same named tab after menu navigation", label)
    if observe:
        observe("return")
        if vertical:
            for state in ("expanded", "collapsed"):
                execute("""
const button = gBrowser.selectedTab.querySelector(".tab-tree-disclosure");
Services.focus.setFocus(button, Ci.nsIFocusManager.FLAG_BYKEY);
if (document.activeElement !== button) throw Error("Disclosure not focused");
""")
                observe(state)
                execute("""
Services.focus.setFocus(gBrowser.selectedTab, Ci.nsIFocusManager.FLAG_BYKEY);
gBrowser.TreeTabsService.toggleCollapsed(gBrowser.selectedTab);
""")
                observe("back-" + state)


def main():
    browser = browser_argument(__doc__).browser
    for scale in (1, 2):
        for vertical in (False, True):
            orientation = "vertical" if vertical else "horizontal"
            label = f"{orientation} {scale * 100}%"
            prefs = {"ui.useAccessibilityTheme": 1, "browser.display.document_color_use": 2,
                     "sidebar.verticalTabs": vertical, "sidebar.revamp": True,
                     "browser.tabs.verticalTabs.tree.enabled": True, "accessibility.force_disabled": -1,
                     "layout.css.devPixelsPerPx": str(float(scale))}
            # The drag fixture installs its own script and needs an untouched tab strip.
            for drag in (False, True):
                with gecko_profile(browser, preferences=prefs, theme_dir=ROOT) as (_, _, execute):
                    execute('window.browsingContext.forcedColorsOverride = "active";')
                    wait_for(lambda: execute("""
return [devicePixelRatio, gBrowser.tabContainer.verticalMode, matchMedia("(forced-colors: active)").matches];
"""), lambda row: row == [scale, vertical, True], label)
                    if drag:
                        moves.check_tab_drop_position(execute, orientation)
                    else:
                        check_controls(execute, vertical, label)


if __name__ == "__main__":
    main()
