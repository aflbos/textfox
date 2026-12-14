"""Waterfox pinned checks."""

from . import ROOT, wait_for


# Size the clipping ancestor as well as the grid. A narrow native sidebar
# otherwise cuts off the third column even when the icon box is 32px wide.
THREE_COLUMN_GRID = """
document.getElementById("sidebar-container").style.minInlineSize = "320px";
document.getElementById("vertical-tabs").style.inlineSize = "280px";
const controller = window.SidebarController;
if (!controller.sidebarMain.expanded) controller.handleToolbarButtonClick();
"""


RESET_GRID = """
document.getElementById("vertical-tabs").style.removeProperty("inline-size");
document.getElementById("sidebar-container").style.removeProperty("min-inline-size");
"""


def check_expanded_pinned_grid(execute):
    execute(THREE_COLUMN_GRID + """
for (let i = 0; i < 6; i++) {
  const tab = gBrowser.addTrustedTab("about:blank", { skipAnimation: true });
  tab.setAttribute("textfox-test-pin", "");
  gBrowser.pinTab(tab);
}
""")
    read = """
const tabs = gBrowser.tabContainer;
const pins = [...tabs.querySelectorAll("[textfox-test-pin]")];
return pins.map(tab => {
  const frame = tab.querySelector(".tab-background").getBoundingClientRect();
  const icon = tab.querySelector(".tab-icon-image").getBoundingClientRect();
  return {
    nativeGrid: tabs.isContainerVerticalPinnedGrid(tab),
    row: Math.round(tab.getBoundingClientRect().top),
    width: frame.width,
    height: frame.height,
    icon: [icon.width, icon.height],
    center: [
      frame.left + frame.width / 2 - icon.left - icon.width / 2,
      frame.top + frame.height / 2 - icon.top - icon.height / 2,
    ],
  };
});
"""
    try:
        wait_for(
            lambda: execute("""
const sidebar = document.getElementById("sidebar-container");
if (sidebar.hasAttribute("sidebar-ongoing-animations")) return null;
const bounds = sidebar.getBoundingClientRect();
const icons = [...gBrowser.tabContainer.querySelectorAll("[textfox-test-pin] .tab-icon-image")];
return icons.length === 6 && icons.every(icon => {
  const rect = icon.getBoundingClientRect();
  return rect.width === 32 && rect.left >= bounds.left && rect.right <= bounds.right &&
    gBrowser.tabContainer.isContainerVerticalPinnedGrid(icon.closest(".tabbrowser-tab"));
});
"""), bool, "expanded pinned grid fully visible at rest",
        )
        painted_widths = execute("""
return (async () => {
  const icons = [...gBrowser.tabContainer.querySelectorAll("[textfox-test-pin] .tab-icon-image")];
  const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
  const ctx = canvas.getContext("2d");
  const color = "rgb(247, 3, 223)";
  const widths = [];
  for (const [index, size] of [16, 64, 16].entries()) {
    const icon = icons[index];
    canvas.width = canvas.height = size;
    ctx.fillStyle = color;
    ctx.fillRect(0, 0, size, size);
    const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16">'
      + '<rect width="16" height="16" fill="' + color + '"/></svg>';
    icon.src = index === 2 ? "data:image/svg+xml," + encodeURIComponent(svg) : canvas.toDataURL();
    await icon.decode();
    // Decoding does not guarantee the new image has reached a painted frame.
    await new Promise(resolve => window.requestAnimationFrame(() => window.requestAnimationFrame(resolve)));
    const box = icon.getBoundingClientRect();
    canvas.width = Math.ceil(box.width) + 2;
    canvas.height = 1;
    ctx.drawWindow(window, Math.floor(box.left), Math.floor(box.top + box.height / 2),
                   canvas.width, 1, "transparent", 1);
    const pixels = ctx.getImageData(0, 0, canvas.width, 1).data;
    let painted = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      if (pixels[i] === 247 && pixels[i + 1] === 3 && pixels[i + 2] === 223) painted++;
    }
    widths.push(painted);
  }
  return widths;
})();
""")
        assert all(abs(width - 32) <= 1 for width in painted_widths), painted_widths
        tile_widths = []
        for density, icon_size in ((1, 28), (0, 32), (2, 36)):
            execute('Services.prefs.setIntPref("browser.uidensity", arguments[0]);', density)
            pins = execute(read)
            assert len(pins) == 6, (density, pins)
            tile_widths.append(pins[0]["width"])
            if density == 0:
                rows = [pin["row"] for pin in pins]
                assert rows[0] == rows[2] < rows[3] == rows[5], rows
            assert all(
                pin["nativeGrid"] and pin["width"] > icon_size
                and abs(pin["width"] - pin["height"]) < 0.1
                and pin["icon"] == [icon_size, icon_size]
                and all(abs(offset) < 1 for offset in pin["center"])
                for pin in pins
            ), (density, pins)
        assert tile_widths[0] < tile_widths[1] < tile_widths[2], tile_widths
        execute('Services.prefs.setIntPref("browser.uidensity", 0);')
        execute('document.getElementById("vertical-tabs").style.inlineSize = "142px";')
        rows = [pin["row"] for pin in execute(read)]
        assert rows[0] == rows[1] < rows[2] == rows[3] < rows[4] == rows[5], rows
    finally:
        execute(RESET_GRID + """
Services.prefs.setIntPref("browser.uidensity", 0);
for (const tab of gBrowser.tabContainer.querySelectorAll("[textfox-test-pin]")) {
  gBrowser.removeTab(tab, { animate: false });
}
const controller = window.SidebarController;
if (controller.sidebarMain.expanded) controller.handleToolbarButtonClick();
""")
    wait_for(
        lambda: execute('return gBrowser.tabContainer.hasAttribute("expanded");'),
        lambda expanded: not expanded,
        "collapsed sidebar after pinned grid checks",
    )
    print("PASS expanded pinned tiles and icons scale together and columns reflow")


def check_pinned_favicon_cache(execute):
    execute((ROOT / "chrome/pinned-favicons.uc.js").read_text(encoding="utf-8"))
    execute("""
const controller = window.SidebarController;
if (!controller.sidebarMain.expanded) controller.handleToolbarButtonClick();
const tab = gBrowser.addTrustedTab("https://textfox.example/favicons", { skipAnimation: true });
tab.setAttribute("textfox-test-cache", "");
gBrowser.pinTab(tab);
""")
    tab = 'const tab = gBrowser.tabContainer.querySelector("[textfox-test-cache]");\n'
    try:
        wait_for(
            lambda: execute(tab + """
return tab.linkedBrowser.currentURI.spec === "https://textfox.example/favicons"
  && tab.linkedBrowser.documentURI?.spec.startsWith("about:neterror")
  && !tab.hasAttribute("busy")
  && !tab.linkedBrowser.webProgress.isLoadingDocument;
"""),
            bool, "offline tab ready for favicon fixtures",
        )
        execute(tab + """
const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
canvas.width = canvas.height = 16;
canvas.getContext("2d").fillRect(0, 0, 16, 16);
gBrowser.setIcon(tab, canvas.toDataURL());
""")
        wait_for(
            lambda: execute(tab + 'return tab.querySelector(".tab-icon-image").naturalWidth;'),
            lambda width: width == 16, "native favicon decoded before populating Places",
        )
        assert not execute(tab + 'return tab.hasAttribute("textfox-hd-favicon");')
        cached = execute(tab + """
return (async () => {
  const { PlacesUtils } = ChromeUtils.importESModule("resource://gre/modules/PlacesUtils.sys.mjs");
  const uri = tab.linkedBrowser.currentURI;
  await PlacesUtils.history.insert({ url: uri.spec, visits: [{ date: new Date() }] });
  const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
  canvas.width = canvas.height = 64;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fa05c8";
  ctx.fillRect(0, 0, 64, 64);
  await PlacesUtils.favicons.setFaviconForPage(
    uri, Services.io.newURI("https://textfox.example/icon.png"),
    Services.io.newURI(canvas.toDataURL()), 0, true
  );
  const icon = await PlacesUtils.favicons.getFaviconForPage(uri, 32);
  return [icon.width, icon.dataURI.spec];
})();
""")
        assert cached[0] >= 32, cached[0]
        wait_for(
            lambda: execute(tab + """
const icon = tab.querySelector(".tab-icon-image");
const content = getComputedStyle(icon).content;
const url = content.startsWith('url("moz-remote-image:') ? new URL(content.slice(5, -2)) : null;
return [tab.hasAttribute("textfox-hd-favicon"), url?.searchParams.get("url") === arguments[0],
        icon.getAttribute("src") !== arguments[0]];
""", cached[1]),
            lambda state: state == [True, True, True], "higher resolution favicon displayed",
        )
        wait_for(lambda: execute(tab + """
const box = tab.querySelector(".tab-icon-image").getBoundingClientRect();
const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
canvas.width = canvas.height = 1;
const ctx = canvas.getContext("2d");
ctx.drawWindow(window, Math.floor(box.x + box.width / 2), Math.floor(box.y + box.height / 2),
               1, 1, "transparent", 1);
return Array.from(ctx.getImageData(0, 0, 1, 1).data);
"""), lambda pixel: pixel == [250, 5, 200, 255], "cached favicon painted over the native icon")
        assert execute(tab + """
gBrowser.unpinTab(tab);
return !tab.hasAttribute("textfox-hd-favicon")
  && !tab.style.getPropertyValue("--textfox-pinned-favicon");
""")
    finally:
        execute(tab + """
gBrowser.removeTab(tab, { animate: false });
const controller = window.SidebarController;
if (controller.sidebarMain.expanded) controller.handleToolbarButtonClick();
""")
    print("PASS pinned tabs use higher-resolution cached favicons and restore the native icon on unpin")


def check_pinned_row_drop(execute):
    execute(THREE_COLUMN_GRID + """
const pins = [];
for (let i = 0; i < 6; i++) {
  const tab = gBrowser.addTrustedTab("about:blank", { skipAnimation: true });
  gBrowser.pinTab(tab);
  pins.push(tab);
}
window.textfoxTestPins = { pins };
""")
    try:
        wait_for(
            lambda: execute("""
const { pins } = window.textfoxTestPins;
const rows = pins.map(tab => tab.getBoundingClientRect().top);
return gBrowser.tabContainer.isContainerVerticalPinnedGrid(pins[0])
  && rows[0] === rows[2] && rows[2] < rows[3] && rows[3] === rows[5];
"""),
            bool, "two pinned rows ready for drag",
        )
        execute("""
const drag = window.textfoxTestPins;
const [first] = drag.pins;
const transfer = new DataTransfer();
drag.boxes = drag.pins.map(tab => tab.getBoundingClientRect());
drag.eventAt = (type, index) => {
  const box = drag.boxes[index];
  const x = Math.round(box.left + box.width / 2);
  const y = Math.round(box.top + box.height / 2);
  return new DragEvent(type, {
    bubbles: true, cancelable: true, dataTransfer: transfer, clientX: x, clientY: y,
    shiftKey: type !== "dragstart",
    screenX: window.mozInnerScreenX + x, screenY: window.mozInnerScreenY + y,
  });
};
first.dispatchEvent(drag.eventAt("dragstart", 0));
transfer.dropEffect = "move";
drag.pins[1].dispatchEvent(drag.eventAt("dragover", 1));
""")
        for index in (2, 3):
            execute("""
const { pins, eventAt } = window.textfoxTestPins;
const index = arguments[0];
pins[index].dispatchEvent(eventAt("dragover", index));
""", index)
            wait_for(
                lambda: execute("""
const indicator = document.getElementById("textfox-tab-drop-position");
if (indicator.hidden) return null;
const index = arguments[0];
const { boxes, pins } = window.textfoxTestPins;
const line = indicator.getBoundingClientRect();
const aligned = index === 3
  ? line.height === 3 && Math.abs(line.top + 1.5 - boxes[index].top) < 1
  : line.width === 3 && Math.abs(line.left + 1.5 - boxes[index].left) < 1
    && Math.abs(line.top - boxes[index].top) <= 2;
return { aligned, nativeIndex: pins[0]._dragData?.animDropElementIndex,
         line: [line.left, line.top, line.width, line.height],
         expected: [boxes[index].left, boxes[index].top] };
""", index),
                lambda marker: marker["aligned"], f"pinned grid marker at slot {index}",
            )
        execute("""
const { pins, eventAt } = window.textfoxTestPins;
pins[3].dispatchEvent(eventAt("drop", 3));
""")
        wait_for(
            lambda: execute("""
return window.textfoxTestPins.pins[0]._tPos === 3
  && document.getElementById("textfox-tab-drop-position").hidden;
"""),
            bool, "pinned tab moved to the start of the next row",
        )
    finally:
        execute(RESET_GRID + """
gBrowser.tabContainer.tabDragAndDrop.finishAnimateTabMove();
for (const tab of window.textfoxTestPins.pins) gBrowser.removeTab(tab, { animate: false });
delete window.textfoxTestPins;
const controller = window.SidebarController;
if (controller.sidebarMain.expanded) controller.handleToolbarButtonClick();
""")
    print("PASS Shift-drag reorders pinned tabs across rows with the correct drop marker")
