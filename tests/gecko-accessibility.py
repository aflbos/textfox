"""Check Gecko's accessibility tree and forced colors in disposable profiles."""

from gecko_session import browser_argument, gecko_profile
from waterfox import ROOT, SCRIPTS, chrome_script, wait_for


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


def main():
    browser = browser_argument(__doc__).browser
    for vertical in (False, True):
        prefs = {"ui.useAccessibilityTheme": 1, "browser.display.document_color_use": 2, "sidebar.verticalTabs": vertical,
                 "sidebar.revamp": True, "accessibility.force_disabled": -1}
        with gecko_profile(browser, preferences=prefs, theme_dir=ROOT) as (_, _, execute):
            for name in SCRIPTS:
                execute(chrome_script(name))
            execute("""
window.browsingContext.forcedColorsOverride = "active";
Services.focus.setFocus(gBrowser.selectedTab, Ci.nsIFocusManager.FLAG_BYKEY);
""")
            orientation = "vertical" if vertical else "horizontal"
            result = wait_for(lambda: execute(CHECK), lambda rows: all(rows) and rows[0][3],
                              "Missing accessible controls or tab focus")
            assert [row[0] for row in result] == ["pagetab", "editcombobox", "pushbutton"], result
            assert all((row[1] or "").strip() for row in result), result
            assert result[0][2], result
            print("PASS named tab, address field and menu with selection and focus", orientation)
            assert execute("""
const tab = gBrowser.selectedTab;
const css = getComputedStyle(tab.querySelector(".tab-background"));
return matchMedia("(forced-colors: active)").matches &&
  gBrowser.tabContainer.verticalMode === arguments[0] && tab.matches(":focus-visible") &&
  css.outlineStyle !== "none" && parseFloat(css.outlineWidth) >= 2 &&
  css.outlineColor !== "rgba(0, 0, 0, 0)";
""", vertical), orientation
            print("PASS forced colors and visible keyboard outline", orientation)
            execute("gURLBar.focus();")
            result = wait_for(lambda: execute(CHECK), lambda rows: all(rows) and rows[1][3],
                              "Accessible focus did not move to the address field")
            assert result[0][2] and not result[0][3], result
            print("PASS accessible focus moves independently of selection", orientation)


if __name__ == "__main__":
    main()
