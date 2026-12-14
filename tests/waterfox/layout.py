"""Waterfox layout checks."""

from . import wait_for


def check_tab_states(execute, orientation):
    result = execute("""
const selected = gBrowser.selectedTab;
const other = gBrowser.addTrustedTab("about:blank", { skipAnimation: true });
const style = (tab) => {
  const css = getComputedStyle(tab.querySelector(".tab-background"));
  return [css.borderBlockEndWidth, css.borderInlineStartWidth, css.outlineStyle];
};
const before = [style(selected), style(other)];
const otherBackground = other.querySelector(".tab-background");
otherBackground.style.setProperty("transition", "none", "important");
const background = () => getComputedStyle(otherBackground).backgroundColor;
const idleBackground = background();
InspectorUtils.addPseudoClassLock(other, ":hover");
const hovered = { selected: style(selected), other: style(other), background: background() };
InspectorUtils.removePseudoClassLock(other, ":hover");
gBrowser.selectedTab = other;
Services.focus.setFocus(other, Ci.nsIFocusManager.FLAG_BYKEY);
const after = [style(selected), style(other)];
const focus = [other.matches(":focus-visible"), document.activeElement === other];
gBrowser.selectedTab = selected;
gBrowser.removeTab(other, { animate: false });
return { before, after, focus, hovered, idleBackground };
""")
    marker = ["3px", "1px"] if orientation == "horizontal" else ["1px", "3px"]
    assert result["before"][0][:2] == marker, result
    assert result["before"][1][:2] == ["1px", "1px"], result
    assert result["hovered"]["selected"][:2] == marker, result
    assert result["hovered"]["other"][:2] == ["1px", "1px"], result
    assert result["hovered"]["background"] != result["idleBackground"], result
    assert result["focus"] == [True, True] and result["after"][1][2] == "dashed", result
    assert result["after"][0][:2] == ["1px", "1px"] and result["after"][1][:2] == marker, result
    print(f"PASS {orientation} selection marker differs from hover and keyboard focus")


def check_density(execute, *, vertical=False):
    execute("""
gBrowser.setIcon(gBrowser.selectedTab, "chrome://global/skin/icons/settings.svg");
""")
    read_sizes = """
const css = (selector) => getComputedStyle(document.querySelector(selector));
const height = (element) => element.getBoundingClientRect().height;
const tab = gBrowser.selectedTab;
return {
  address: height(document.querySelector("#urlbar")),
  navbarPadding: parseFloat(css("#nav-bar").paddingTop),
  tab: height(tab),
  tabTitle: parseFloat(getComputedStyle(tab.querySelector(".tab-label")).fontSize),
  tabIcon: height(tab.querySelector(".tab-icon-image")),
  tabClose: height(tab.querySelector(".tab-close-button")),
  font: css("#urlbar-input").fontSize,
  ...(arguments[0] && {
    sidebarMargin: parseFloat(css("#vertical-tabs").marginTop),
    statusPadding: parseFloat(css("#status-bar").paddingTop),
  }),
};
"""
    sizes = []
    for density in (0.75, 1, 1.25):
        execute("document.documentElement.style.setProperty('--tf-density', arguments[0]);", density)
        sizes.append(wait_for(
            lambda: execute(read_sizes, vertical),
            lambda size: not sizes or size["address"] > sizes[-1]["address"],
            f"address field did not resize at density {density}",
        ))
    execute("document.documentElement.style.removeProperty('--tf-density');")
    assert len({size["font"] for size in sizes}) == 1, sizes
    for key in sizes[0].keys() - {"font"}:
        assert sizes[0][key] < sizes[1][key] < sizes[2][key], (key, sizes)
    print(f"PASS density scales spacing, tab titles and icons ({'vertical' if vertical else 'horizontal'})")


def check_frame_spacing(execute):
    for style in ("nova", "proton", "photon"):
        execute("""
const { WaterfoxBrowserStyle } = ChromeUtils.importESModule("resource:///modules/WaterfoxBrowserStyle.sys.mjs");
WaterfoxBrowserStyle.setStyle(arguments[0]);
""", style)
        for density in (0.75, 1, 1.25):
            top, side, splitter_space, title_top, title_center, sidebar_top, border_center = execute("""
document.documentElement.style.setProperty("--tf-density", arguments[0]);
const rect = id => document.getElementById(id).getBoundingClientRect();
const navbar = rect("nav-bar");
const main = rect("tabbrowser-tabbox");
const tabs = rect("vertical-tabs");
const tabFrame = document.getElementById("vertical-tabs");
const title = getComputedStyle(tabFrame, "::before");
const border = parseFloat(getComputedStyle(tabFrame).borderTopWidth);
const anchor = tabFrame.offsetParent;
const titleTop = anchor.getBoundingClientRect().top + anchor.clientTop
  + parseFloat(title.top) + parseFloat(title.marginTop);
const sidebarTop = rect("sidebar-container").top;
const splitter = document.getElementById("sidebar-launcher-splitter");
const splitterStyle = getComputedStyle(splitter);
const splitterSpace = Math.max(0, splitter.getBoundingClientRect().width
  + parseFloat(splitterStyle.marginInlineStart) + parseFloat(splitterStyle.marginInlineEnd));
return [
  main.top - navbar.bottom,
  Math.max(main.left - tabs.right, tabs.left - main.right),
  splitterSpace,
  titleTop,
  titleTop + parseFloat(title.height) / 2,
  sidebarTop,
  tabs.top + border / 2,
];
""", density)
            # The native resize handle adds inline space when it does not overlap the sidebar.
            assert side > splitter_space and abs(top + splitter_space - side) < 0.1, (
                style, density, top, side, splitter_space
            )
            assert sidebar_top - 0.1 <= title_top, (style, density, sidebar_top, title_top)
            assert abs(title_center - border_center) < 0.1, (style, density, title_center, border_center)
    execute("document.documentElement.style.removeProperty('--tf-density');")
    print("PASS equal frame gaps and unclipped vertical tab titles in all styles and densities")


def check_collapsed_tab_frames(execute):
    pinned = execute("""
const tab = gBrowser.addTrustedTab("about:blank", { skipAnimation: true });
gBrowser.pinTab(tab);
return tab.linkedPanel;
""")
    heights = []
    for density, icon_size in ((0.75, 14), (1, 16), (1.25, 18)):
        frames = execute("""
document.documentElement.style.setProperty("--tf-density", arguments[0]);
const tabs = document.getElementById("tabbrowser-tabs");
if (tabs.hasAttribute("expanded")) return null;
const selected = gBrowser.selectedTab;
const pinned = Array.from(gBrowser.tabs).find(tab => tab.linkedPanel === arguments[1]);
return [selected, pinned].map(tab => {
  const frame = tab.querySelector(".tab-background").getBoundingClientRect();
  const icon = tab.querySelector(".tab-icon-image").getBoundingClientRect();
  return {
    square: Math.abs(frame.width - frame.height) < 0.1 && frame.width > 0,
    icon: [icon.width, icon.height],
    x: frame.left + frame.width / 2 - icon.left - icon.width / 2,
    y: frame.top + frame.height / 2 - icon.top - icon.height / 2,
    row: tab.getBoundingClientRect().height,
  };
});
""", density, pinned)
        assert frames and all(
            frame["square"] and frame["icon"] == [icon_size, icon_size]
            and abs(frame["x"]) < 1 and abs(frame["y"]) < 1
            for frame in frames
        ), (density, frames)
        heights.append(frames[0]["row"])
    assert heights[0] < heights[1] < heights[2], heights
    execute("""
document.documentElement.style.removeProperty("--tf-density");
const pinned = Array.from(gBrowser.tabs).find(tab => tab.linkedPanel === arguments[0]);
gBrowser.removeTab(pinned, { animate: false });
""", pinned)
    print("PASS collapsed tab frames stay square and preserve density-dependent row spacing")


def check_compact_frame_titles(execute, *, vertical=False):
    properties = ("--tf-density", "--tf-font-size", "--tf-border-width")
    original = execute("""
const style = document.documentElement.style;
return [arguments[0].map(name => style.getPropertyValue(name)),
  !document.getElementById("PersonalToolbar").collapsed];
""", properties)
    execute("""
document.documentElement.style.setProperty("--tf-density", "0.75");
setToolbarVisibility(document.getElementById("PersonalToolbar"), true);
""")
    if vertical:
        execute("""
window.SidebarController.show("viewBookmarksSidebar");
gBrowser.getFindBar().then(bar => bar.open());
""")
    read = """
const frames = [
  ...["nav-bar", "PersonalToolbar", arguments[0] ? "vertical-tabs" : "TabsToolbar", "tabbrowser-tabbox"]
    .map(id => document.getElementById(id)),
  ...(arguments[0] ? [
    document.getElementById("sidebar-box"),
    window.SidebarController.sidebarMain?.shadowRoot?.querySelector(".buttons-wrapper"),
    document.querySelector("findbar"),
    document.getElementById("status-bar"),
  ] : []),
];
if (frames.some(frame => !frame?.getBoundingClientRect().height)) return null;
return frames.map(frame => {
  const box = frame.getBoundingClientRect();
  const style = getComputedStyle(frame);
  const title = getComputedStyle(frame, "::before");
  const anchor = style.position === "static" ? frame.offsetParent : frame;
  const origin = anchor.getBoundingClientRect().top + anchor.clientTop;
  const top = origin + parseFloat(title.top) + parseFloat(title.marginTop);
  return [title.content, top, top + parseFloat(title.height) / 2, box.top + parseFloat(style.borderTopWidth) / 2];
});
"""
    for font_size, border_width in (("14px", "2px"), ("16px", "1px")):
        execute("""
document.documentElement.style.setProperty("--tf-font-size", arguments[0]);
document.documentElement.style.setProperty("--tf-border-width", arguments[1]);
""", font_size, border_width)
        frames = wait_for(lambda: execute(read, vertical), bool, "compact frames")
        for title, top, center, border_center in frames:
            assert top >= -0.1 and abs(center - border_center) <= 1, (title, top, center, border_center)

    if vertical:
        execute("""
const primary = gBrowser.selectedTab;
const secondary = gBrowser.addTrustedTab("about:blank");
gBrowser.addTabSplitView([primary, secondary]);
gBrowser.selectedTab = secondary;
""")
        split = wait_for(
            lambda: execute("""
const panel = document.querySelector(".split-view-panel.deck-selected");
if (!panel) return null;
const title = getComputedStyle(panel, "::before");
return [
  title.content,
  Number(title.zIndex),
  Number(getComputedStyle(panel.querySelector(".browserContainer")).zIndex),
  panel.clientTop / 2 + parseFloat(title.top) + parseFloat(title.marginTop) + parseFloat(title.height) / 2,
];
"""),
            bool,
            "active split frame",
        )
        assert split[0] == '"active split"' and split[1] > split[2] and abs(split[3]) <= 1, split
        execute("""
gBrowser.removeTab(gBrowser.selectedTab, { animate: false });
window.SidebarController.hide();
document.querySelector("findbar")?.close();
""")
    execute("""
const style = document.documentElement.style;
arguments[0].forEach((name, index) => style.setProperty(name, arguments[1][index]));
setToolbarVisibility(document.getElementById("PersonalToolbar"), arguments[2]);
""", properties, *original)
    print(f"PASS compact frame titles are centered on the borders ({'vertical' if vertical else 'horizontal'})")


def check_native_density(execute):
    for preference, attribute, scale in ((1, "compact", "0.75"), (2, "touch", "1.25"), (0, None, "1")):
        execute("Services.prefs.setIntPref('browser.uidensity', arguments[0]);", preference)
        wait_for(
            lambda: execute("""
const root = document.documentElement;
return [root.getAttribute("uidensity"), getComputedStyle(root).getPropertyValue("--tf-density").trim()];
"""),
            lambda result: result == [attribute, scale],
            f"browser density {preference}",
        )
    print("PASS native Compact, Touch and Normal density settings")


def check_short_compact_window(execute, *, vertical=False):
    read = """
const frame = id => document.getElementById(id);
const titles = ["nav-bar", "tabbrowser-tabbox", arguments[0] ? "vertical-tabs" : "TabsToolbar"];
if (arguments[0]) titles.push("status-bar");
return {
  height: innerHeight,
  density: getComputedStyle(document.documentElement).getPropertyValue("--tf-density").trim(),
  titles: titles.map(id => getComputedStyle(frame(id), "::before").display),
  pageHeight: gBrowser.selectedBrowser.getBoundingClientRect().height,
  fontSize: getComputedStyle(frame("urlbar-input")).fontSize,
  addressHeight: frame("urlbar-input").getBoundingClientRect().height,
  menuHeight: frame("PanelUI-menu-button").getBoundingClientRect().height,
  tabHeight: gBrowser.selectedTab.getBoundingClientRect().height,
  expanded: gBrowser.tabContainer.hasAttribute("expanded"),
};
"""
    original = execute("""
return [outerWidth, outerHeight, Services.prefs.getIntPref("browser.uidensity"),
        Services.prefs.getStringPref("textfox.sine.density", "")];
""")

    def resize(height):
        execute("window.resizeTo(920, arguments[0]);", height)
        previous = None
        stable_samples = 0

        def settled(state):
            nonlocal previous, stable_samples
            stable_samples = stable_samples + 1 if state == previous else 1
            previous = state
            return state["height"] == height and stable_samples >= 3

        return wait_for(lambda: execute(read, vertical), settled,
                        f"settled browser layout at {height} CSS px")

    def set_density(native, sine):
        execute("""
Services.prefs.setIntPref("browser.uidensity", arguments[0]);
Services.prefs.setStringPref("textfox.sine.density", arguments[1]);
""", native, sine)

    try:
        set_density(0, "compact")
        tall = resize(541)
        assert all(title != "none" for title in tall["titles"]), tall
        short = resize(540)
        assert all(title == "none" for title in short["titles"]), short
        assert short["pageHeight"] >= tall["pageHeight"] + 18, (tall, short)
        for key in ("fontSize", "addressHeight", "menuHeight", "tabHeight", "expanded"):
            assert short[key] == tall[key], (key, tall, short)
        restored = resize(541)
        assert restored == tall, (tall, restored)

        resize(540)
        for native, sine, density, hidden in (
            (1, "browser", "0.75", True),
            (1, "standard", "1", False),
            (1, "comfortable", "1.25", False),
            (0, "browser", "1", False),
        ):
            set_density(native, sine)
            state = wait_for(lambda: execute(read, vertical), lambda state: state["density"] == density,
                             f"{sine} density in a short window")
            assert all((title == "none") == hidden for title in state["titles"]), state
    finally:
        execute("""
window.resizeTo(arguments[0], arguments[1]);
Services.prefs.setIntPref("browser.uidensity", arguments[2]);
if (arguments[3]) Services.prefs.setStringPref("textfox.sine.density", arguments[3]);
else Services.prefs.clearUserPref("textfox.sine.density");
""", *original)
    print(f"PASS short compact windows reclaim page height ({'vertical' if vertical else 'horizontal'})")


def check_tab_hover_preview(execute):
    execute("""
const preview = document.getElementById("tab-preview-panel");
preview.hidden = false;
preview.openPopupAtScreen(140, 120, false);
""")
    wait_for(
        lambda: execute('return document.getElementById("tab-preview-panel").state;'),
        lambda state: state == "open",
        "tab preview panel",
    )
    sizes = execute("""
const { PageWireframes } = ChromeUtils.importESModule("resource:///modules/sessionstore/PageWireframes.sys.mjs");
const container = document.querySelector("#tab-preview-panel .tab-preview-thumbnail-container");
container.classList.remove("hide-thumbnail");
const measure = child => {
  container.replaceChildren(child);
  return {
    container: container.getBoundingClientRect().height,
    image: child.getBoundingClientRect().height,
    width: child.getBoundingClientRect().width,
  };
};
const wireframe = height => PageWireframes.getWireframeElement({
  canvasBackground: 0xff000000,
  rects: [{ x: 0, y: 0, width: 264, height, color: 0xffffffff }],
}, document);
const tall = measure(wireframe(750));
const short = measure(wireframe(110));
const canvas = document.createElement("canvas");
canvas.width = 280;
canvas.height = 140;
const snapshot = measure(canvas);
document.getElementById("tab-preview-panel").hidePopup();
return { tall, short, snapshot };
""")
    assert 0 < sizes["tall"]["container"] <= 148 < sizes["tall"]["image"], sizes
    assert sizes["short"]["image"] == sizes["short"]["container"] == 110, sizes
    assert 120 <= sizes["snapshot"]["container"] <= 148, sizes
    assert all(image["width"] == 264 for image in sizes.values()), sizes
    print("PASS tall tab wireframes are cropped and normal previews retain their size")
