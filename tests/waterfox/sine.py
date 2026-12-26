"""Waterfox sine checks."""

from . import SCRIPTS, chrome_script, wait_for


def check_missing_tree_methods(execute):
    # Simulate a Waterfox update in the disposable window. Keep the real DOM
    # and native commands, hiding only capabilities required for tree moves.
    scripts = [chrome_script(name) for name in ("tab-drop-position", "tab-move-menu")]
    for enabled, missing in ((False, None), (True, None), (True, "_getLogicalTab"), (True, "_isEnabled")):
        result = execute("""
const messages = [];
const Services = {
  prefs: {getBoolPref: (key, fallback) => key === "textfox.diagnostics" ? arguments[0] : fallback},
  console: {logStringMessage: message => messages.push(message)},
  locale: window.Services.locale,
};
const drag = window.TreeTabsDnD;
const missing = arguments[1] ? [arguments[1]] : ["_previewDropPlacement", "_syncSubtreeStripPosition"];
const saved = missing.map(key => [key, Object.getOwnPropertyDescriptor(drag, key)]);
const attach = drag.getAttachTarget;
const placement = drag._placementBetween;
const native = gBrowser.moveTabBackward;
const cleanup = [];
try {
  window.addUnloadListener = callback => cleanup.push(callback);
  for (const key of missing) drag[key] = undefined;
  gBrowser.moveTabBackward = function(arg) { return this === gBrowser && arg === 42; };
""" + "\n".join(scripts) + """
  return [
    drag.getAttachTarget === attach && drag._placementBetween === placement,
    gBrowser.moveTabBackward(42),
    Boolean(document.getElementById("textfox-move-tab-back")),
    Boolean(document.getElementById("textfox-tab-drop-position")),
    messages,
  ];
} finally {
  for (const unload of cleanup) unload();
  delete window.addUnloadListener;
  gBrowser.moveTabBackward = native;
  for (const [key, descriptor] of saved) {
    if (descriptor) Object.defineProperty(drag, key, descriptor);
    else delete drag[key];
  }
}
""", enabled, missing)
        expected = [
            f"[Textfox] Tree drop missing {missing or '_previewDropPlacement'}. Using native drag handlers.",
            f"[Textfox] Tree move missing {missing or '_syncSubtreeStripPosition'}. Using native shortcuts.",
        ] if enabled else []
        assert result == [True] * 4 + [expected], result
    print("PASS missing tree APIs preserve native drops, shortcuts and independent controls")


def check_sine_script_lifecycle(execute):
    execute("""
const tabs = gBrowser.tabContainer;
window.textfoxLifecycle = {
  callbacks: new Map(),
  backward: gBrowser.moveTabBackward,
  forward: gBrowser.moveTabForward,
  attach: TreeTabsDnD.getAttachTarget,
  pinnedListeners: 0,
  addEventListener: tabs.addEventListener,
};
const state = window.textfoxLifecycle;
window.addUnloadListener = callback => state.callbacks.set(state.script, callback);
tabs.addEventListener = function (type, ...args) {
  if (type === "TabPinned") state.pinnedListeners++;
  return state.addEventListener.call(this, type, ...args);
};
""")
    for script in (*SCRIPTS, "pinned-favicons"):
        execute("window.textfoxLifecycle.script = arguments[0];", script)
        execute(chrome_script(script))
    state = execute("""
const state = window.textfoxLifecycle;
const tabs = gBrowser.tabContainer;
tabs.addEventListener = state.addEventListener;
delete window.addUnloadListener;
const before = [state.callbacks.size, state.pinnedListeners];
for (const callback of state.callbacks.values()) callback();
return {
  before,
  shortcuts: gBrowser.moveTabBackward === state.backward && gBrowser.moveTabForward === state.forward,
  tree: TreeTabsDnD.getAttachTarget === state.attach && !tabs.hasAttribute("textfox-tree-disclosure"),
  menus: ["textfox-move-tab-back", "textfox-move-tab-forward", "textfox-attach-tab",
    "textfox-detach-tab", "textfox-promote-tab", "textfox-tree-color-menu",
    "textfox-tab-drop-position"].every(id => !document.getElementById(id)),
};
""")
    assert state == {"before": [3, 1], "shortcuts": True, "tree": True, "menus": True}, state
    execute("window.addUnloadListener = callback => { window.textfoxLifecycle.reload = callback; };")
    execute(chrome_script("tab-move-menu"))
    assert execute("""
const state = window.textfoxLifecycle;
const reloaded = document.getElementById("textfox-move-tab-back") &&
  gBrowser.moveTabBackward !== state.backward && gBrowser.moveTabForward !== state.forward;
state.reload?.();
delete window.textfoxLifecycle;
delete window.addUnloadListener;
return Boolean(reloaded && !document.getElementById("textfox-move-tab-back"));
"""), "Sine could not reload Move Tab after unload"
    print("PASS Sine unload restores handlers and removes UI, and reload registers once")


def check_sine_preferences(execute):
    execute("""
Services.prefs.setIntPref("browser.uidensity", 2);
Services.prefs.setStringPref("textfox.sine.density", "compact");
Services.prefs.setStringPref("textfox.sine.border", "thick");
Services.prefs.setBoolPref("textfox.sine.hideTitles", true);
Services.prefs.setStringPref("textfox.sine.fontSize", "large");
Services.prefs.setStringPref("textfox.sine.rounding", "rounded");
Services.prefs.setBoolPref("textfox.sine.disableMotion", true);
Services.prefs.setBoolPref("textfox.sine.hideSidebarTools", true);
""")

    def read_styles():
        return execute("""
const navbar = document.querySelector("#nav-bar");
const toolbar = getComputedStyle(navbar);
const tabTitle = gBrowser.selectedTab.querySelector(".tab-label");
const sidebarTools = window.SidebarController.sidebarMain?.shadowRoot?.querySelector(".buttons-wrapper");
if (!sidebarTools) return null;
return [
  toolbar.paddingTop,
  toolbar.borderTopWidth,
  getComputedStyle(navbar, "::before").display,
  getComputedStyle(document.getElementById("urlbar-input")).fontSize,
  getComputedStyle(tabTitle).fontSize,
  toolbar.borderRadius,
  toolbar.transitionDuration,
  getComputedStyle(sidebarTools).display,
];
""")

    enabled = ["3px", "3px", "none", "16px", "14px", "8px", "0s", "none"]
    wait_for(read_styles, lambda styles: styles == enabled, "Sine preferences")
    execute("""
Services.prefs.setStringPref("textfox.sine.density", "browser");
Services.prefs.setStringPref("textfox.sine.border", "theme");
Services.prefs.setBoolPref("textfox.sine.hideTitles", false);
Services.prefs.setStringPref("textfox.sine.fontSize", "theme");
Services.prefs.setStringPref("textfox.sine.rounding", "theme");
Services.prefs.setBoolPref("textfox.sine.disableMotion", false);
Services.prefs.setBoolPref("textfox.sine.hideSidebarTools", false);
""")
    defaults = ["5px", "2px", "flex", "14px", "15.75px", "0px", "0.2s", "flex"]
    wait_for(read_styles, lambda styles: styles == defaults, "Sine defaults")
    print("PASS Sine appearance preferences override and restore theme defaults")


def check_sine_urlbar_and_status(execute):
    styles = """
const style = (id) => getComputedStyle(document.getElementById(id));
return {
  shield: style("tracking-protection-icon-container").display,
  container: style("userContext-icons").display,
  bookmark: style("star-button-box").display,
  translation: style("translations-button").display,
  identity: style("identity-box").display,
  status: style("status-bar").display,
  statusText: style("statuspanel-label").display,
  link: document.getElementById("statuspanel-label").value,
  statusBorder: style("status-bar").borderTopWidth,
  statusTitle: getComputedStyle(document.getElementById("status-bar"), "::before").display,
};
"""
    execute("""
gBrowser.selectedBrowser.loadURI(Services.io.newURI("data:text/html,<title>Address controls</title>"), {
  triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal(),
});
""")
    wait_for(
        lambda: execute('return gURLBar.getAttribute("pageproxystate");'),
        lambda state: state == "valid",
        "address bar did not reach a valid page",
    )
    execute("""
// Model an available container indicator. Translation stays unavailable.
document.getElementById("userContext-icons").hidden = false;
XULBrowserWindow.setOverLink("https://example.invalid/status");
""")
    before = wait_for(
        lambda: execute(styles),
        lambda css: css["link"] == "https://example.invalid/status",
        "status bar did not show the hovered link",
    )
    assert before["container"] != "none" and before["bookmark"] == "none", before
    assert before["translation"] == "none" and before["statusBorder"] == "2px", before
    execute("""
Services.prefs.setBoolPref("textfox.sine.showUrlbarActions", true);
Services.prefs.setBoolPref("textfox.sine.hideUrlbarIndicators", true);
Services.prefs.setBoolPref("textfox.sine.discreetStatusBar", true);
""")
    after = wait_for(
        lambda: execute(styles),
        lambda css: css["bookmark"] != "none" and css["container"] == "none"
        and css["shield"] == "none" and css["statusBorder"] == "0px",
        "address bar and status preferences",
    )
    assert after["translation"] == "none" and after["identity"] == before["identity"], after
    assert after["statusTitle"] == "none", after
    assert after["status"] == before["status"] and after["statusText"] == before["statusText"], after
    assert after["link"] == before["link"], after
    execute("""
Services.prefs.clearUserPref("textfox.sine.showUrlbarActions");
Services.prefs.clearUserPref("textfox.sine.hideUrlbarIndicators");
Services.prefs.clearUserPref("textfox.sine.discreetStatusBar");
""")
    wait_for(lambda: execute(styles), lambda css: css == before, "address bar and status defaults")
    print("PASS separate address bar indicators and actions, and borderless status bar")


def check_sine_trust_indicator(execute):
    if not execute("""
return !!document.getElementById("trust-icon-container") &&
  Services.prefs.getBoolPref("browser.urlbar.trustPanel.featureGate", false);
"""):
        print("SKIP trust indicator is not available in this version")
        return
    execute("""
gBrowser.selectedBrowser.loadURI(Services.io.newURI("data:text/html,<title>Trust</title>"), {
  triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal(),
});
""")
    wait_for(lambda: execute('return gURLBar.getAttribute("pageproxystate");'),
             lambda state: state == "valid", "address bar did not reach a valid page")
    # Model each connection state on the real element without network access.
    read = """
const icon = document.getElementById("trust-icon-container");
const saved = icon.className;
const shown = Object.fromEntries(["secure", "secure inactive", "insecure", "secure breached", "secure warning",
                                  "secure chickletShown"].map(state => {
  icon.className = state;
  return [state, getComputedStyle(icon).display !== "none"];
}));
icon.className = saved;
return shown;
"""
    before = execute(read)
    assert before.pop("secure chickletShown") is False and all(before.values()), before
    execute('Services.prefs.setBoolPref("textfox.sine.hideUrlbarIndicators", true);')
    hidden = {"secure": False, "secure inactive": False, "insecure": True, "secure breached": True,
              "secure warning": True, "secure chickletShown": False}
    wait_for(lambda: execute(read), lambda shown: shown == hidden, "trust indicator states")
    execute('Services.prefs.clearUserPref("textfox.sine.hideUrlbarIndicators");')
    wait_for(lambda: execute(read), lambda shown: shown == {**before, "secure chickletShown": False},
             "trust indicator defaults")
    print("PASS hiding indicators removes the trust icon and keeps connection warnings")


def check_sine_area_titles(execute, *, vertical=False):
    def read():
        return execute("""
const tabs = document.getElementById(arguments[0] ? "vertical-tabs" : "TabsToolbar");
const tools = window.SidebarController.sidebarMain?.shadowRoot?.querySelector(".buttons-wrapper");
const main = document.getElementById("tabbrowser-tabbox");
const status = document.getElementById("status-bar");
return [tabs, tools, main, status].map(element => element && getComputedStyle(element, "::before").display);
""", vertical)

    before = wait_for(read, lambda titles: titles[0:3] == ["flex"] * 3, "area titles before changes")
    for index, pref in enumerate(("hideTabsTitle", "hideSidebarTitles", "hideMainTitle", "hideStatusTitle")):
        if before[index] is None:
            continue
        expected = before.copy()
        expected[index] = "none"
        name = f"textfox.sine.{pref}"
        execute("Services.prefs.setBoolPref(arguments[0], true);", name)
        wait_for(read, lambda titles: titles == expected, pref)
        execute("Services.prefs.clearUserPref(arguments[0]);", name)
        wait_for(read, lambda titles: titles == before, f"restore {pref}")
    print(f"PASS independent Sine titles ({'vertical' if vertical else 'horizontal'})")


def check_sine_tree_guides(execute):
    toggle = "window.SidebarController.handleToolbarButtonClick();"
    expanded = 'return document.getElementById("tabbrowser-tabs").hasAttribute("expanded");'
    if not execute(expanded):
        execute(toggle)
    wait_for(
        lambda: execute(expanded) and execute(
            'return !document.getElementById("sidebar-container").hasAttribute("sidebar-ongoing-animations");'
        ),
        bool, "expanded vertical tabs at rest",
    )
    assert execute("""
const { TreeTabsService } = ChromeUtils.importESModule("resource:///modules/TreeTabsService.sys.mjs");
const [parent, child, grandchild, sibling] = [true, true, false, false].map(createLazyBrowser =>
  gBrowser.addTrustedTab("about:blank", { skipAnimation: true, createLazyBrowser })
);
window.textfoxExpandedGuides = { parent, child, grandchild, sibling };
return !parent.linkedPanel && !child.linkedPanel &&
  TreeTabsService.attachTab(child, parent) && TreeTabsService.attachTab(grandchild, child)
  && TreeTabsService.attachTab(sibling, parent);
""")
    read = """
const { parent, child, grandchild } = window.textfoxExpandedGuides;
if (!grandchild.hasAttribute("textfox-tree-line")) return null;
const rootLine = getComputedStyle(parent, "::before");
const nestedLine = getComputedStyle(grandchild, "::before");
const root = parent.getBoundingClientRect();
const nested = grandchild.getBoundingClientRect();
const track = Math.floor(root.left + parseFloat(rootLine.backgroundPositionX));
const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
canvas.width = 7;
const ctx = canvas.getContext("2d");
const measure = (start, height) => {
  canvas.height = height;
  ctx.drawWindow(window, track - 2, start, 7, height, "transparent", 1);
  const pixels = ctx.getImageData(0, 0, 7, height).data;
  return Math.min(...Array.from({ length: height }, (_, row) => {
    const offset = row * 28;
    return Math.max(...[1, 2, 3, 4].map(x => Math.abs(pixels[offset + x * 4] - pixels[offset])));
  }));
};
const frame = parent.querySelector(".tab-background").getBoundingClientRect();
const nestedFrame = grandchild.querySelector(".tab-background").getBoundingClientRect();
const innerTrack = nested.left + parseFloat(nestedLine.insetInlineStart)
  + parseFloat(nestedLine.backgroundPositionX.split(",")[1]);
const frameEdge = Math.round(frame.bottom) - 1;
const nextRow = Math.floor(child.getBoundingClientRect().top);
return {
  color: rootLine.color, content: rootLine.content,
  indent: getComputedStyle(child).marginInlineStart,
  nestedTracks: nestedLine.backgroundImage.split("linear-gradient").length - 1,
  paintedTrack: measure(Math.floor(nested.top) + 5, 1),
  paintedJoin: measure(frameEdge, Math.max(1, nextRow - frameEdge + 3)),
  frameClearance: [frame.left - track, nestedFrame.left - innerTrack],
  parentsUnloaded: !parent.linkedPanel && !child.linkedPanel,
};
"""
    try:
        neutral = wait_for(
            lambda: execute(read),
            lambda style: style["indent"] != "0px" and style["paintedTrack"] >= 35,
            "expanded guide paints through the gutter of a nested tab",
        )
        assert neutral["nestedTracks"] == 3 and neutral["paintedJoin"] >= 25, neutral
        assert all(distance is not None and distance > 1 for distance in neutral["frameClearance"]), neutral
        assert neutral["parentsUnloaded"], neutral
        execute('Services.prefs.setStringPref("textfox.sine.treeGuides", "accent");')
        accent = wait_for(
            lambda: execute(read), lambda style: style["color"] != neutral["color"],
            "accented continuous guide",
        )
        assert accent["indent"] == neutral["indent"] and accent["paintedTrack"] >= 35, accent
        execute('Services.prefs.setIntPref("browser.tabs.verticalTabs.tree.indentPx", 24);')
        wider = wait_for(
            lambda: execute(read),
            lambda style: style["indent"] == "24px" and style["paintedTrack"] >= 35,
            "guides follow a changed native indent",
        )
        assert wider["nestedTracks"] == neutral["nestedTracks"], wider
        execute('Services.prefs.setStringPref("textfox.sine.treeGuides", "hidden");')
        hidden = wait_for(
            lambda: execute(read), lambda style: style["content"] == "none",
            "hidden expanded guide",
        )
        assert hidden["indent"] == wider["indent"], hidden
        execute(toggle)
        wait_for(lambda: execute(expanded), lambda value: not value, "collapsed vertical tabs")
        wait_for(
            lambda: execute(read), lambda style: style["content"] != "none",
            "expanded-only preference leaves the collapsed guides visible",
        )
    finally:
        execute("""
Services.prefs.clearUserPref("textfox.sine.treeGuides");
Services.prefs.clearUserPref("browser.tabs.verticalTabs.tree.indentPx");
const { parent, child, grandchild, sibling } = window.textfoxExpandedGuides;
for (const tab of [grandchild, child, sibling, parent]) gBrowser.removeTab(tab, { animate: false });
delete window.textfoxExpandedGuides;
""")
    print("PASS expanded continuous guides follow native indentation and Sine appearance options")
