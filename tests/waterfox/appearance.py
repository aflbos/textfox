"""Waterfox appearance checks."""

from . import wait_for


DARK_THEME = {
    "id": "textfox-chrome-test@local",
    "accentcolor": "#151923",
    "textcolor": "#dee3ed",
}


THEME_COLORS = """
const root = document.documentElement;
Services.obs.notifyObservers(
  { wrappedJSObject: { theme: arguments[0] } },
  "lightweight-theme-styling-update"
);
const sample = document.createElementNS("http://www.w3.org/1999/xhtml", "span");
root.append(sample);
const color = (value) => {
  sample.style.setProperty("color", value, "important");
  return getComputedStyle(sample).color;
};
const navbar = document.getElementById("nav-bar");
const colors = {
  border: getComputedStyle(navbar).borderTopColor,
  accent: color("var(--tf-accent)"),
  iconColor: color("var(--toolbarbutton-icon-fill)"),
};
// Resolve currentColor in the same context as the toolbar's border.
navbar.append(sample);
colors.fallbackBorder = color(
  "color-mix(in srgb, var(--tf-bg) 70%, var(--toolbarbutton-icon-fill, currentColor) 30%)"
);
sample.remove();
return colors;
"""


SIDEBAR = """
const controller = window.SidebarController;
const host = controller?.sidebarMain;
const wrapper = host?.shadowRoot?.querySelector(".buttons-wrapper");
const actions = wrapper?.querySelector(".tools-and-extensions:not(.overflow-button)");
const container = document.getElementById("sidebar-container");
if (!actions || !container) return null;
if (arguments[0]) {
  // Capture the animated frame even if it falls between two driver requests.
  container.removeAttribute("data-textfox-observed-shrink");
  const observer = new MutationObserver(() => {
    if (!container.hasAttribute("sidebar-ongoing-animations")) return;
    container.setAttribute("data-textfox-observed-shrink", getComputedStyle(container).flexShrink);
    observer.disconnect();
  });
  observer.observe(container, { attributes: true, attributeFilter: ["sidebar-ongoing-animations"] });
  controller.handleToolbarButtonClick();
}
const treeButton = document.querySelector(
  "#vertical-tabs[tree-tabs-enabled] #waterfox-tree-newtab-action-button"
);
const title = getComputedStyle(wrapper, "::before");
return {
  expanded: host.expanded,
  background: getComputedStyle(host).backgroundColor,
  orientation: actions.getAttribute("orientation"),
  arrangement: getComputedStyle(actions).justifyContent,
  title: title.content,
  titleTop: title.marginTop,
  ongoing: container.hasAttribute("sidebar-ongoing-animations"),
  observedShrink: container.getAttribute("data-textfox-observed-shrink"),
  treeButton: treeButton && {
    display: getComputedStyle(treeButton).display,
    rounding: getComputedStyle(treeButton).borderRadius,
  },
};
"""


STATUS = """
const root = document.documentElement;
const bar = document.getElementById("status-bar");
const label = document.querySelector("#status-text > #statuspanel-label");
const tab = document.querySelector(".tabbrowser-tab[fadein]:not([pinned]) > .tab-stack");
if (!bar || !label || !tab) return null;
return {
  fullscreen: root.getAttribute("inFullscreen") === "true",
  barTitleDisplay: getComputedStyle(bar, "::before").display,
  barBorder: getComputedStyle(bar).borderTopWidth,
  barMargin: getComputedStyle(bar).marginTop,
  labelTransition: getComputedStyle(label).transitionDuration,
  tabAnimation: getComputedStyle(tab).animationName,
  reduced: matchMedia("(prefers-reduced-motion: reduce)").matches,
};
"""


# Sample the actual backdrop after transitions, including composited layers.
# Use the most frequent pixel in the inner strip to exclude glyphs and edges.
SAMPLE = """
const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
const ctx = canvas.getContext("2d", {willReadFrequently: true});
function sample(node, toolbar = false) {
  const box = node.getBoundingClientRect();
  const width = Math.min(80, Math.floor(box.width) - 4);
  const height = Math.min(10, Math.floor(box.height) - 4);
  if (width <= 0 || height <= 0) throw new Error("Empty contrast sample: " + node.localName);
  canvas.width = width;
  canvas.height = height;
  const left = Math.round(box.x + (box.width - width) / 2);
  const top = Math.round(box.y + (toolbar ? 3 : (box.height - height) / 2));
  ctx.drawWindow(window, left, top, width, height, "transparent", 1);
  const pixels = ctx.getImageData(0, 0, width, height).data;
  const counts = new Map();
  for (let i = 0; i < pixels.length; i += 4) {
    if (pixels[i + 3] !== 255) continue;
    const key = pixels.slice(i, i + 3).join(",");
    counts.set(key, (counts.get(key) || 0) + 1);
  }
  const [rgb] = [...counts].sort((a, b) => b[1] - a[1])[0];
  const color = getComputedStyle(node).color;
  ctx.clearRect(0, 0, 1, 1);
  ctx.fillStyle = color;
  ctx.fillRect(0, 0, 1, 1);
  return [[...ctx.getImageData(0, 0, 1, 1).data], rgb.split(",").map(Number)];
}
"""


PAINTED = SAMPLE + """
return (async () => {
  await new Promise(resolve => window.setTimeout(resolve, 400));
  const menu = document.getElementById("PanelUI-menu-button");
  const status = document.getElementById("status-bar");
  const selected = gBrowser.selectedTab.querySelector(".tab-label");
  const result = {
    navigation: sample(menu, true),
    address: sample(document.getElementById("urlbar-input")),
    selected: sample(selected),
  };
  if (arguments[0]) {
    const tab = gBrowser.selectedTab;
    if (!tab.matches(":focus-visible")) throw Error("Selected tab lacks keyboard focus");
    const outline = (node, backdrop) => {
      const css = getComputedStyle(node.querySelector(".tab-background"));
      if (css.outlineStyle !== "dashed" || parseFloat(css.outlineWidth) < 2)
        throw Error("Missing keyboard outline");
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = css.outlineColor;
      ctx.fillRect(0, 0, 1, 1);
      return [[...ctx.getImageData(0, 0, 1, 1).data], backdrop];
    };
    result.focus = outline(tab, result.selected[1]);
    // Arrow keys mark a background tab without moving DOM focus or selection.
    const other = gBrowser.addTrustedTab("about:blank", {skipAnimation: true});
    gBrowser.tabContainer.setAttribute("tablist-has-focus", "");
    other.classList.add("tablist-keyboard-focus");
    try {
      result["background focus"] = outline(other, sample(other.querySelector(".tab-label"))[1]);
    } finally {
      gBrowser.tabContainer.removeAttribute("tablist-has-focus");
      gBrowser.removeTab(other, {animate: false});
    }
  }
  if (status?.checkVisibility() && status.getBoundingClientRect().top < innerHeight &&
      status.getBoundingClientRect().height > 4) result.status = sample(status, true);
  return result;
})();
"""


def luminance(rgb):
    channels = [value / 255 for value in rgb[:3]]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return sum(c * weight for c, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(fg, bg):
    low, high = sorted([luminance(fg), luminance(bg)])
    return round((high + 0.05) / (low + 0.05), 2)


def check_toolbar_contrast(execute, focused=False):
    light = {**DARK_THEME, "accentcolor": "#eff4fb", "textcolor": "#374260"}
    light_tab = {**DARK_THEME, "tab_selected": "#ffffff", "tab_text": "#111111"}
    mixed = {**DARK_THEME, "toolbar": "#ffffff", "toolbar_text": "#111111",
             "toolbar_field": "#ffffff", "toolbar_field_text": "#111111"}
    dark_tab = {**light, "tab_selected": "#151923", "tab_text": "#dee3ed"}
    explicit = {**mixed, "toolbarColor": "#f2f3f4"}
    tab_pair = {**light_tab, "toolbar_text": "#dee3ed"}
    # Without a theme only the outline is ours. Text and toolbars use system colors.
    cases = (("light", light), ("light tab", light_tab), ("toolbar text", mixed),
             ("explicit toolbar", explicit), ("tab and toolbar text", tab_pair),
             ("dark tab", dark_tab), ("dark", DARK_THEME), *([("no theme", None)] if focused else []))
    for case, theme in cases:
        execute(THEME_COLORS, theme)
        samples = execute(PAINTED, focused)
        if theme and "tab_selected" in theme:
            fg, bg = samples["selected"]
            assert fg[:3] == list(bytes.fromhex(theme["tab_text"][1:])), samples
            assert bg == list(bytes.fromhex(theme["tab_selected"][1:])), samples
        ratios = {}
        for name, (fg, bg) in samples.items():
            assert fg[3] == 255, (name, fg)
            ratio = contrast(fg, bg)
            assert ratio >= (3 if name in ("navigation", "focus", "background focus") else 4.5), (name, theme, samples, ratio)
            ratios[name] = ratio
        print("PASS painted contrast", case, ratios)


def check_field_contrast(execute):
    """Themes often omit the address field colors, which Textfox replaces."""
    execute("""
return (async () => {
  const { PlacesUtils } = ChromeUtils.importESModule("resource://gre/modules/PlacesUtils.sys.mjs");
  for (const name of ["one", "two"]) {
    await PlacesUtils.bookmarks.insert({parentGuid: PlacesUtils.bookmarks.unfiledGuid,
      title: "textfoxcontrast " + name, url: "https://example.invalid/" + name});
  }
  gBrowser.selectedTab = gBrowser.addTrustedTab("data:text/html,<title>Fields</title>");
  const findbar = await gFindBarPromise;
  findbar.open();
  findbar._findField.value = "Textfox";
  return true;
})();
""")
    wait_for(lambda: execute('return gURLBar.getAttribute("pageproxystate");'),
             lambda state: state == "valid", "address bar did not reach a valid page")
    minimal_light = {**DARK_THEME, "accentcolor": "#eff4fb", "textcolor": "#374260"}
    fields = {"toolbar_field": "#ffffff", "toolbar_field_text": "#111111"}
    toolbar = {"toolbarColor": "#f2f3f4", "toolbar_text": "#111111"}
    for case, theme in (("dark frame", DARK_THEME), ("light frame", minimal_light),
                        ("dark frame with light field", {**DARK_THEME, **fields}),
                        ("light frame with dark field", {
                            **minimal_light, "toolbar_field": "#151923", "toolbar_field_text": "#dee3ed"}),
                        ("dark frame with light toolbar", {**DARK_THEME, **toolbar})):
        execute(THEME_COLORS, theme)
        samples = execute(SAMPLE + """
return (async () => {
  const pause = ms => new Promise(resolve => window.setTimeout(resolve, ms));
  await pause(400);
  // The automation stripes would hide the field's real backdrop.
  document.documentElement.removeAttribute("remotecontrol");
  const result = {find: sample(gFindBar._findField)};
  const trust = document.getElementById("trust-label");
  if (trust?.getClientRects().length) result.trust = sample(trust);
  gURLBar.focus();
  await gURLBar.search("textfoxcontrast");
  let title;
  for (let i = 0; i < 50 && !title; i++) {
    await pause(100);
    title = [...document.querySelectorAll("#urlbar .urlbarView-row:not([selected]) .urlbarView-title")]
      .find(node => node.textContent.includes("textfoxcontrast") && node.checkVisibility());
  }
  if (!title) throw Error("Missing address bar suggestion");
  await pause(300);
  result.suggestion = sample(title);
  result.address = sample(title.closest(".urlbarView-row").querySelector(".urlbarView-url"));
  // Group headings are generated content with a color of their own.
  const heading = document.querySelector("#urlbar .urlbarView-row[label]");
  if (heading) {
    const [, backdrop] = result.suggestion;
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = getComputedStyle(heading, "::before").color;
    ctx.fillRect(0, 0, 1, 1);
    result.heading = [[...ctx.getImageData(0, 0, 1, 1).data], backdrop];
  }
  gURLBar.view.close();
  gURLBar.handleRevert();
  gBrowser.selectedBrowser.focus();
  return result;
})();
""")
        ratios = {name: contrast(*pair) for name, pair in samples.items()}
        assert min(ratios.values()) >= 4.5, (case, ratios, samples)
        print("PASS address and find field contrast", case, ratios)
    execute("gFindBar.close(); gBrowser.removeTab(gBrowser.selectedTab, {animate: false});")


def check_neutral_status_contrast(execute):
    execute('Services.prefs.setStringPref("textfox.sine.statusbarColor", "neutral");')
    try:
        for case, theme in (("dark", DARK_THEME),
                            ("light", {**DARK_THEME, "accentcolor": "#eff4fb", "textcolor": "#374260"})):
            execute(THEME_COLORS, theme)
            ratio = contrast(*execute(PAINTED)["status"])
            assert ratio >= 4.5, (case, ratio)
            print("PASS neutral status bar contrast", case, ratio)
    finally:
        execute('Services.prefs.clearUserPref("textfox.sine.statusbarColor");')


def check_side_panel_frame(execute):
    execute(THEME_COLORS, DARK_THEME)
    execute("return SidebarController.show('viewHistorySidebar').then(() => true);")
    frame = """
const read = id => {
  const css = getComputedStyle(document.getElementById(id));
  return [css.borderTopWidth, css.borderTopColor];
};
const box = document.getElementById("sidebar-box");
const css = getComputedStyle(box);
return {panel: read("sidebar-box"), page: read("tabbrowser-tabbox"), overflow: css.overflow,
        title: getComputedStyle(box, "::before").display};
"""
    wait_for(lambda: execute(frame),
             lambda item: item["panel"] == item["page"] and item["overflow"] == "visible" and item["title"] == "flex",
             "side panel frame and title")
    execute("SidebarController.hide();")
    print("PASS side panel shows its full title and the same frame as the page")


def check_tree_button_hover(execute):
    execute(THEME_COLORS, DARK_THEME)
    idle, hovered = execute("""
const button = document.getElementById("waterfox-tree-newtab-action-button");
button.style.setProperty("transition", "none", "important");
const alpha = () => {
  const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = getComputedStyle(button).backgroundColor;
  ctx.fillRect(0, 0, 1, 1);
  return ctx.getImageData(0, 0, 1, 1).data[3];
};
const idle = alpha();
InspectorUtils.addPseudoClassLock(button, ":hover");
try {
  return [idle, alpha()];
} finally {
  InspectorUtils.removePseudoClassLock(button, ":hover");
  button.style.removeProperty("transition");
}
""")
    assert idle == 0 and hovered > 0, (idle, hovered)
    print("PASS tree new tab button highlights on hover")


def check_colors(execute):
    execute("document.documentElement.style.setProperty('--tf-border-transition', '0s');")
    cases = [
        ("default", None, None, None),
        ("no custom colors", {}, None, None),
        ("explicit border", {"toolbar_field_border": "#365a87"}, "rgb(54, 90, 135)", None),
        ("explicit accent", {"tab_line": "#ed774a"}, None, "rgb(237, 119, 74)"),
        ("both colors", {"toolbar_field_border": "#365a87", "tab_line": "#ed774a"},
         "rgb(54, 90, 135)", "rgb(237, 119, 74)"),
        ("transparent border", {"toolbar_field_border": "transparent"}, None, None),
        ("light theme fallback", {"accentcolor": "#eff4fb", "textcolor": "#374260"}, None, None),
        ("translucent border", {"toolbar_field_border": "#365a8780"},
         "rgba(54, 90, 135, 0.5)", None),
        ("return to dark fallback", {}, None, None),
    ]
    for name, colors, border, accent in cases:
        theme = None if colors is None else {**DARK_THEME, **colors}
        result = execute(THEME_COLORS, theme)
        assert result["border"] == (border or result["fallbackBorder"]), (name, result)
        assert result["accent"] == (accent or result["iconColor"]), (name, result)
    print(f"PASS {len(cases)} toolbar border and accent combinations")


def check_sidebar(execute):
    execute(THEME_COLORS, DARK_THEME)
    execute("document.documentElement.style.setProperty('--tf-rounding', '7px');")
    before = wait_for(lambda: execute(SIDEBAR), lambda _: True, "sidebar not ready")
    if not before["expanded"]:
        execute(SIDEBAR, True)
    expanded = wait_for(
        lambda: execute(SIDEBAR),
        lambda item: item["expanded"] and item["orientation"] == "horizontal" and not item["ongoing"],
        "sidebar did not expand",
    )
    assert expanded["background"] == "rgb(21, 25, 35)", expanded
    assert expanded["arrangement"] == "space-evenly" and expanded["title"] == '"tools"', expanded
    assert expanded["treeButton"] == {"display": "flex", "rounding": "7px"}, expanded

    execute(SIDEBAR, True)
    collapsed = wait_for(
        lambda: execute(SIDEBAR),
        lambda item: not item["expanded"] and item["orientation"] == "vertical" and not item["ongoing"],
        "sidebar did not collapse",
    )
    assert collapsed["observedShrink"] == "0", collapsed
    assert collapsed["background"] == expanded["background"], collapsed
    assert collapsed["titleTop"] == "-8px", collapsed
    print("PASS sidebar layout and tree-tab control")


def check_status_and_motion(execute):
    start = wait_for(lambda: execute(STATUS), lambda _: True, "status bar or tabs not ready")
    assert start["barBorder"] == "2px" and start["barMargin"] == "6px", start
    assert start["tabAnimation"] == "tf-tab-in" and start["labelTransition"] == "0.15s", start

    execute("Services.prefs.setIntPref('ui.prefersReducedMotion', 1);")
    wait_for(
        lambda: execute(STATUS),
        lambda item: item["reduced"] and item["tabAnimation"] == "none" and item["labelTransition"] == "0s",
        "reduced-motion styles did not take effect",
    )
    print("PASS reduced-motion preference disables the tab and status animations")

    execute("window.fullScreen = true;")
    full = wait_for(lambda: execute(STATUS), lambda item: item["fullscreen"], "fullscreen")
    assert full["barBorder"] == "0px" and full["barMargin"] == "0px", full
    assert full["barTitleDisplay"] == "none", full
    print("PASS fullscreen removes the status bar frame and title")


def check_waterfox_appearance(execute, orientation):
    for style, palette in (("nova", "pine"), ("proton", "sun"), ("photon", "dusk")):
        for mode in ("light", "dark"):
            execute("""
const { WaterfoxBrowserStyle } = ChromeUtils.importESModule("resource:///modules/WaterfoxBrowserStyle.sys.mjs");
const { WaterfoxThemeColors } = ChromeUtils.importESModule("resource:///modules/WaterfoxThemeColors.sys.mjs");
WaterfoxBrowserStyle.setStyle(arguments[0]);
WaterfoxThemeColors.setColor(arguments[1]);
WaterfoxThemeColors.setMode(arguments[2]);
""", style, palette, mode)
            appearance = wait_for(
                lambda: execute("""
const root = document.documentElement;
const css = getComputedStyle(root);
const content = getComputedStyle(document.querySelector(".browserContainer"));
const tab = getComputedStyle(gBrowser.selectedTab.querySelector(".tab-background"));
return {
  nova: Services.prefs.getBoolPref("browser.nova.enabled"),
  background: content.backgroundColor,
  palette: css.getPropertyValue("--lwt-accent-color").trim(),
  marker: arguments[0] === "vertical" ? tab.borderInlineStartWidth : tab.borderBlockEndWidth,
};
""", orientation),
                lambda item: item["palette"] and item["background"] == item["palette"],
                f"{style} with {palette} in {mode} mode",
            )
            assert appearance["nova"] == (style == "nova"), appearance
            assert appearance["marker"] == "3px", appearance
            colors = execute("""
const sample = document.createXULElement("box");
document.body.append(sample);
const colors = ["blue", "cyan", "green", "yellow", "orange", "red", "pink", "purple"].map(name => {
  sample.className = "identity-color-" + name;
  sample.style.color = "var(--identity-tab-color)";
  return getComputedStyle(sample).color;
});
sample.remove();
return colors;
""")
            assert len(set(colors)) == len(colors), (style, mode, colors)
            if mode == "light":
                light = appearance["background"]
            else:
                assert light != appearance["background"], appearance

        execute("""
document.documentElement.style.setProperty("--tf-rounding", "9px");
document.getElementById("contentAreaContextMenu").openPopupAtScreen(120, 120, true);
""")
        popup = wait_for(
            lambda: execute("""
const popup = document.getElementById("contentAreaContextMenu");
const frame = popup.shadowRoot.querySelector('[part~="content"]');
return {
  state: popup.state,
  appearance: getComputedStyle(popup).appearance,
  radius: getComputedStyle(frame).borderRadius,
  itemRadius: getComputedStyle(popup.querySelector("menuitem")).borderRadius,
};
"""),
            lambda item: item["state"] == "open",
            f"{style} context menu did not open",
        )
        assert popup == {"state": "open", "appearance": "none", "radius": "0px", "itemRadius": "0px"}, popup
        execute("""
document.getElementById("contentAreaContextMenu").hidePopup();
document.documentElement.style.removeProperty("--tf-rounding");
""")
    print(f"PASS Nova, Proton and Photon palettes and square context menus ({orientation})")


def check_sine_area_colors(execute):
    popup = "document.getElementById('contentAreaContextMenu')"
    execute(f"{popup}.openPopupAtScreen(120, 120, true);")
    wait_for(lambda: execute(f"return {popup}.state;"), lambda state: state == "open", "context menu")
    read = """
const paint = (background, foreground = background) =>
  [getComputedStyle(background).backgroundColor, getComputedStyle(foreground).color];
const menu = document.getElementById("contentAreaContextMenu").shadowRoot.querySelector('[part~="content"]');
return {
  menu: paint(menu),
  sidebar: paint(window.SidebarController.sidebarMain),
  statusbar: paint(document.getElementById("browser-bottombox"), document.getElementById("status-bar")),
};
"""
    theme = {
        **DARK_THEME,
        "popup": "#443448",
        "popup_text": "#fff8ed",
        "sidebar": "#233c32",
        "sidebar_text": "#d5f7e8",
        "toolbarColor": "#233247",
        "toolbar_text": "#fff3ff",
    }
    execute(THEME_COLORS, theme)
    baseline = execute(read)
    assert all(paint[0] == "rgb(21, 25, 35)" for paint in baseline.values()), baseline
    expected = {
        "menu": ["rgb(68, 52, 72)", "rgb(255, 248, 237)"],
        "sidebar": ["rgb(35, 60, 50)", "rgb(213, 247, 232)"],
        "statusbar": ["rgb(35, 50, 71)", "rgb(255, 243, 255)"],
    }
    current = baseline.copy()
    for area, colors in expected.items():
        execute('Services.prefs.setStringPref("textfox.sine." + arguments[0] + "Color", "active");', area)
        current[area] = colors
        wait_for(lambda: execute(read), lambda colors: colors == current, f"theme colors for {area}")
    execute(THEME_COLORS, {**theme, "sidebar": "#264639"})
    expected["sidebar"][0] = "rgb(38, 70, 57)"
    wait_for(lambda: execute(read), lambda colors: colors == expected, "live color update")

    execute("""
for (const area of ["menu", "sidebar", "statusbar"]) {
  Services.prefs.setStringPref("textfox.sine." + area + "Color", "neutral");
}
""")
    neutral = wait_for(
        lambda: execute(read),
        lambda colors: all(colors[area] != expected[area] for area in expected),
        "neutral area colors",
    )
    execute(THEME_COLORS, {**theme, "sidebar": "#32473d", "popup": "#442a40", "toolbarColor": "#26364b"})
    assert execute(read) == neutral, neutral
    execute(f"""
{popup}.hidePopup();
for (const area of ["menu", "sidebar", "statusbar"]) {{
  Services.prefs.clearUserPref("textfox.sine." + area + "Color");
}}
""")
    print("PASS independent active and neutral colors for menus, sidebar and status bar")


def check_compact_logo(execute):
    execute("window.resizeTo(760, 700);")
    wait_for(lambda: execute("return window.innerWidth;"), lambda w: w < 800, "compact window")
    for url in ("about:newtab", "about:home"):
        visible = execute("""
return new Promise(resolve => {
  const deadline = performance.now() + 5000;
  function check() {
    const logo = document.querySelector(".logo-and-wordmark .wordmark");
    if (logo?.clientWidth && logo.clientHeight &&
        getComputedStyle(logo, "::before").content.startsWith('"')) {
      resolve(true);
    } else if (performance.now() >= deadline) {
      resolve(false);
    } else {
      setTimeout(check, 50);
    }
  }
  check();
});
""", content_url=url)
        assert visible, f"Missing Textfox logo in compact {url}"
    print("PASS compact home and new tab pages show the Textfox logo")


def check_newtab_search(execute):
    for url in ("about:newtab", "about:home"):
        field = execute("""
return new Promise(resolve => {
  const deadline = performance.now() + 5000;
  function check() {
    // Newer versions keep the button in the shadow tree of a custom element.
    const button = document.querySelector(".search-wrapper .search-handoff-button") ??
      document.querySelector("content-search-handoff-ui")?.shadowRoot?.querySelector(".search-handoff-button");
    if (button?.clientWidth || performance.now() >= deadline) {
      const css = button && getComputedStyle(button);
      resolve(css && {background: css.backgroundColor, icon: css.backgroundImage.startsWith("url("),
                      page: getComputedStyle(document.body).backgroundColor,
                      width: css.borderTopWidth, border: css.borderTopColor, radius: css.borderTopLeftRadius});
    } else {
      setTimeout(check, 50);
    }
  }
  check();
});
""", content_url=url)
        assert field, f"Missing search field in {url}"
        assert "rgba(0, 0, 0, 0)" not in (field["background"], field["border"]), (url, field)
        assert field["background"] != field["page"] and field["icon"], (url, field)
        assert field["width"] == "2px" and field["radius"] == "0px", (url, field)
    print("PASS home and new tab search fields keep their fill, icon and Textfox frame")


def check_content_isolation(execute, expected_width="2px"):
    page = execute("""
const button = document.getElementById("back-button");
const style = getComputedStyle(button);
return [style.display, style.opacity, style.visibility,
        getComputedStyle(document.querySelector(".urlbar-background")).borderTopWidth,
        style.getPropertyValue("--tf-density"), style.getPropertyValue("--tf-accent")];
""", content_url='data:text/html,<div id="back-button" disabled style="display:none;visibility:hidden"></div>'
                 '<div class="urlbar-background"></div>')
    assert page == ["none", "1", "hidden", "0px", "", ""], page
    print("PASS page styles and custom properties are isolated from Textfox")
    for url in ("about:home", "about:newtab"):
        widths = execute("""
const sample = document.createElement("div");
sample.className = "card-outer";
sample.style.setProperty("--newtab-border-color", "currentColor");
document.body.append(sample);
const widths = [getComputedStyle(sample).getPropertyValue("--tf-border-width").trim()];
for (const width of ["1px", "2px", "3px"]) {
  sample.style.setProperty("--tf-border-width", width);
  widths.push(getComputedStyle(sample).borderTopWidth);
}
sample.remove();
return widths;
""", content_url=url)
        assert widths == [expected_width, "1px", "2px", "3px"], (url, widths)
    print("PASS home and new tab pages follow Textfox border widths")


def check_navigation_and_icons(execute):
    buttons = execute("""
const root = document.documentElement;
const read = () => ["back-button", "forward-button"].map(id =>
  getComputedStyle(document.getElementById(id)).display);
const states = [read()];
for (const value of ["none", "flex"]) {
  root.style.setProperty("--tf-display-nav-buttons", value);
  states.push(read());
}
root.style.removeProperty("--tf-display-nav-buttons");
return states;
""")
    assert buttons == [["flex", "flex"], ["none", "none"], ["flex", "flex"]], buttons
    print("PASS navigation buttons respect the preset and explicit overrides")

    # Exercise real stylesheet rules without installing third-party extensions.
    execute("""
const host = document.createXULElement("box");
host.id = "textfox-icon-test";
const toolbar = document.createXULElement("box");
toolbar.className = "webextension-browser-action";
toolbar.setAttribute("data-extensionid", "uBlock0@raymondhill.net");
const image = document.createXULElement("image");
image.className = "toolbarbutton-icon";
toolbar.append(image);
const menu = document.createXULElement("box");
menu.id = "contentAreaContextMenu";
for (const id of ["ublock0_raymondhill_net-menuitem-_uBlock0-test", "context-openlinkincontainertab"]) {
  const item = document.createXULElement("menuitem");
  item.id = id;
  menu.append(item);
}
host.append(toolbar, menu);
document.body.append(host);
""")
    prefs = ["shyfox.enable.ext.mono.toolbar.icons", "shyfox.enable.ext.mono.context.icons",
             "shyfox.enable.context.menu.icons"]
    try:
        for active in [*prefs, None]:
            execute("""
for (const pref of arguments[0]) Services.prefs.setBoolPref(pref, pref === arguments[1]);
""", prefs, active)
            wait_for(lambda: execute("""
const host = document.getElementById("textfox-icon-test");
const [ext, native] = host.querySelectorAll("menuitem");
return [getComputedStyle(host.querySelector("image")).listStyleImage.includes("/ublock.svg"),
        getComputedStyle(ext).backgroundImage.includes("/ublock.svg"),
        getComputedStyle(native).backgroundImage.includes("/container-openin-16.svg")];
"""), lambda state: state == [pref == active for pref in prefs], f"icon preference {active}")
    finally:
        execute("""
document.getElementById("textfox-icon-test").remove();
for (const pref of arguments[0]) Services.prefs.clearUserPref(pref);
""", prefs)
    print("PASS toolbar, extension menu and native context icons toggle independently")
