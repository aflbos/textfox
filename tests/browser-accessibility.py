"""Exercise stock Firefox or Waterfox at two UI scales without Sine."""

from gecko_session import browser_argument, gecko_profile
from waterfox import ROOT, appearance, layout, pinned


def main():
    browser = browser_argument(__doc__).browser
    for scale in (1, 2):
        # A dark system accent must not hide the focus outline on dark themes.
        prefs = {"layout.css.devPixelsPerPx": str(float(scale)), "sidebar.verticalTabs": False,
                 "ui.accentcolor": "#202020"}
        with gecko_profile(browser, theme_dir=ROOT, preferences=prefs) as (_, _, execute):
            print(execute("return [Services.appinfo.name, Services.appinfo.version, innerWidth]"), scale)
            assert execute("return devicePixelRatio") == scale
            assert execute("""
const tab = gBrowser.selectedTab;
Services.focus.setFocus(tab, Ci.nsIFocusManager.FLAG_BYKEY);
const label = tab.querySelector(".tab-label");
const input = document.getElementById("urlbar-input");
return tab.matches(":focus-visible") && [label, input].every(node => {
  const box = node.getBoundingClientRect();
  return box.left >= 0 && box.right <= innerWidth && box.top >= 0 && box.bottom <= innerHeight &&
    box.height >= parseFloat(getComputedStyle(node).fontSize);
});
"""), "Keyboard focus or control geometry failed"
            appearance.check_toolbar_contrast(execute, focused=True)
            layout.check_tab_states(execute, "horizontal")
            appearance.check_content_isolation(execute)
    vertical = {"browser.uidensity": 0, "sidebar.revamp": True, "sidebar.verticalTabs": True,
                "sidebar.visibility": "always-show"}
    with gecko_profile(browser, theme_dir=ROOT, preferences=vertical) as (_, _, execute):
        execute("return SidebarController.promiseInitialized.then(() => true);")
        pinned.check_expanded_pinned_grid(execute)


if __name__ == "__main__":
    main()
