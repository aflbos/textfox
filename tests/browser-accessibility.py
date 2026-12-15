"""Exercise stock Firefox or Waterfox at two UI scales without Sine."""

from gecko_session import browser_argument, gecko_profile
from waterfox import ROOT, appearance, layout


def main():
    browser = browser_argument(__doc__).browser
    for scale in (1, 2):
        prefs = {"layout.css.devPixelsPerPx": str(float(scale)), "sidebar.verticalTabs": False}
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


if __name__ == "__main__":
    main()
