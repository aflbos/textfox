"""Waterfox moves checks."""

from . import DRAG_EVENTS, chrome_script, wait_for
from .appearance import DARK_THEME, THEME_COLORS


GROUP_COLORS = ("blue", "purple", "cyan", "orange", "yellow", "pink", "green", "gray", "red")


def check_tab_drop_position(execute, orientation):
    execute(chrome_script("tab-drop-position"))
    started = execute("""
const first = gBrowser.selectedTab;
const second = gBrowser.addTrustedTab("about:blank", { skipAnimation: true });
const third = gBrowser.addTrustedTab("about:blank", { skipAnimation: true });
""" + DRAG_EVENTS + """
const eventAt = (type, tab, offset, shiftKey = false) => {
  const r = tab.getBoundingClientRect();
  const x = Math.round(r.left + r.width * offset);
  const y = Math.round(r.top + r.height * offset);
  return dragEvent(type, x, y, shiftKey);
};
first.dispatchEvent(eventAt("dragstart", first, 0.9));
transfer.dropEffect = "move";
const centeredOver = eventAt("dragover", second, 0.55);
second.dispatchEvent(centeredOver);
window.textfoxTestDrag = { first, second, third, eventAt, centeredOver };
return gBrowser.tabContainer.hasAttribute("movingtab");
""")
    assert started, orientation
    wait_for(lambda: execute("""
const { first, centeredOver } = window.textfoxTestDrag;
const box = first.getBoundingClientRect();
return arguments[0] === "vertical"
  ? centeredOver.clientY - (box.top + box.height / 2)
  : centeredOver.clientX - (box.left + box.width / 2);
""", orientation), lambda offset: abs(offset) < 1, f"centered {orientation} drag")
    execute("""
const { third, eventAt } = window.textfoxTestDrag;
third.dispatchEvent(eventAt("dragover", third, 0.9));
""")
    result = wait_for(
        lambda: execute("""
const indicator = document.getElementById("textfox-tab-drop-position");
if (indicator.hidden) return null;
const drag = window.textfoxTestDrag.first._dragData;
const target = drag.dropElement.getBoundingClientRect();
const line = indicator.getBoundingClientRect();
const vertical = indicator.dataset.axis === "vertical";
return {
  axis: indicator.dataset.axis,
  thickness: vertical ? line.height : line.width,
  edge: vertical ? line.top + line.height / 2 : line.left + line.width / 2,
  expected: vertical
    ? (drag.dropBefore ? target.top : target.bottom)
    : (drag.dropBefore ? target.left : target.right),
};
"""),
        lambda marker: abs(marker["edge"] - marker["expected"]) < 1,
        f"native {orientation} drag indicator",
    )
    assert result["axis"] == orientation and result["thickness"] == 3, result
    assert abs(result["edge"] - result["expected"]) < 1, result
    wait_for(lambda: execute("""
const indicator = document.getElementById("textfox-tab-drop-position");
if (indicator.style.maskImage.includes("transparent")) return true;
const frame = window.textfoxTestDrag.first.querySelector(".tab-background");
frame.style.removeProperty("translate");
const line = indicator.getBoundingClientRect();
const box = frame.getBoundingClientRect();
const vertical = indicator.dataset.axis === "vertical";
const delta = vertical ? line.top + line.height / 2 - box.top - box.height / 2
  : line.left + line.width / 2 - box.left - box.width / 2;
frame.style.translate = vertical ? `0 ${delta}px` : `${delta}px 0`;
return false;
"""), bool, f"{orientation} drop indicator behind the dragged tab")
    execute('window.textfoxTestDrag.first.querySelector(".tab-background").style.removeProperty("translate");')
    if orientation == "vertical":
        assert execute("""
const { first, third, eventAt } = window.textfoxTestDrag;
const transfer = eventAt("dragover", third, 0.5).dataTransfer;
const tree = window.TreeTabsDnD;
const row = tree._getRowBounds(third);
const x = Math.round(third.getBoundingClientRect().left + 10);
return [[0.2, true], [0.28, true], [0.5, false], [0.5, true], [0.72, true], [0.8, true]]
  .map(([fraction, shiftKey]) => {
  const y = row.top + row.height * fraction;
  const event = new DragEvent("dragover", {
    bubbles: true, cancelable: true, dataTransfer: transfer, clientX: x, clientY: y, shiftKey,
    screenX: window.mozInnerScreenX + x, screenY: window.mozInnerScreenY + y,
  });
  return tree.getAttachTarget(gBrowser.tabContainer, event, first) === third;
});
""") == [False, True, False, True, True, False], "Shift enables the full native center zone"
        execute("""
const drag = window.textfoxTestDrag;
const hover = drag.eventAt("dragover", drag.third, 0.5);
const row = window.TreeTabsDnD._getRowBounds(drag.third);
const y = Math.round(row.top + row.height / 2);
const eventData = {
  bubbles: true, cancelable: true, dataTransfer: hover.dataTransfer,
  clientX: hover.clientX, clientY: y, screenX: hover.screenX, screenY: window.mozInnerScreenY + y,
};
drag.third.dispatchEvent(new DragEvent("dragover", eventData));
drag.third.dispatchEvent(new DragEvent("dragover", { ...eventData, shiftKey: true }));
drag.childTarget = gBrowser.tabContainer.querySelector('[data-tree-drop-target="child"]');
drag.childDrop = new DragEvent("drop", { ...eventData, shiftKey: true });
""")
        child = wait_for(
            lambda: execute("""
const target = window.textfoxTestDrag.childTarget;
return target?.dataset.treeDropTarget === "child" &&
  document.getElementById("textfox-tab-drop-position").hidden
  && getComputedStyle(target).outlineStyle;
"""),
            bool,
            "child drop outline",
        )
        assert child == "dashed", child
    execute("""
const { third, eventAt, childDrop } = window.textfoxTestDrag;
third.dispatchEvent(childDrop ?? eventAt("drop", third, 0.9));
""", orientation)
    wait_for(
        lambda: execute("""
const { first, third, childTarget } = window.textfoxTestDrag;
return arguments[0] === "vertical"
  ? first.dataset.treeParent === childTarget.linkedPanel
  : first._tPos > third._tPos;
""", orientation),
        bool,
        f"native {orientation} drop placement",
    )
    execute("""
const { second, third } = window.textfoxTestDrag;
gBrowser.tabContainer.tabDragAndDrop.finishAnimateTabMove();
gBrowser.removeTab(second, { animate: false });
gBrowser.removeTab(third, { animate: false });
delete window.textfoxTestDrag;
""")
    assert execute('return document.getElementById("textfox-tab-drop-position").hidden;')
    print(f"PASS {orientation} drag stays centered, highlights the native drop edge and clears on drop")


def check_native_group_colors(execute, orientation):
    state = execute("""
const selected = gBrowser.selectedTab;
const [first, second, ungrouped] = Array.from({ length: 3 }, () =>
  gBrowser.addTrustedTab("about:blank", { skipAnimation: true })
);
for (const tab of [first, second, ungrouped]) tab.style.setProperty("--tf-border-transition", "0s");
const firstGroup = gBrowser.addTabGroup([first], { color: "blue", insertBefore: first });
gBrowser.addTabGroup([second], { color: "orange", insertBefore: second });
const border = tab => getComputedStyle(tab.querySelector(".tab-background")).borderTopColor;
const guide = tab => getComputedStyle(tab.querySelector(".tab-group-line")).backgroundColor;
try {
  gBrowser.selectedTab = first;
  const original = border(first);
  const distinct = original !== border(second) && border(second) !== border(ungrouped);
  const guidesMatch = border(first) === guide(first) && border(second) === guide(second);
  firstGroup.color = "purple";
  return { distinct, guidesMatch, original, border: border(first), guide: guide(first) };
} finally {
  gBrowser.selectedTab = selected;
  for (const tab of [first, second, ungrouped]) gBrowser.removeTab(tab, { animate: false });
}
""")
    assert state["distinct"] and state["guidesMatch"], state
    assert state["original"] != state["border"] == state["guide"], state
    print(f"PASS native group colors apply to tab frames and guides ({orientation})")


def check_painted_group_colors(execute, orientation):
    """Compare pixels, because an outline can cover a border with the right computed color."""
    execute("""
return (async () => {
  window.textfoxGroupTabs = {};
  for (const color of arguments[0]) {
    const tab = gBrowser.addTrustedTab("about:blank", { skipAnimation: true });
    tab.style.setProperty("--tf-border-transition", "0s");
    gBrowser.addTabGroup([tab], { color, label: color, insertBefore: tab });
    window.textfoxGroupTabs[color] = tab;
  }
  await new Promise(resolve => window.setTimeout(resolve, 400));
  return true;
})();
""", GROUP_COLORS)
    light = {**DARK_THEME, "accentcolor": "#eff4fb", "textcolor": "#374260"}
    try:
        for case, theme in (("no theme", None), ("dark", DARK_THEME), ("light", light)):
            execute(THEME_COLORS, theme)
            frames = execute("""
return (async () => {
  await new Promise(resolve => window.setTimeout(resolve, 300));
  const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const rgb = color => {
    canvas.width = canvas.height = 1;
    ctx.fillStyle = color;
    ctx.fillRect(0, 0, 1, 1);
    return [...ctx.getImageData(0, 0, 1, 1).data.slice(0, 3)].join();
  };
  const result = {};
  for (const [name, tab] of Object.entries(window.textfoxGroupTabs)) {
    // Stay clear of the fade at the edges of an overflowing tab strip.
    tab.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
    await new Promise(resolve => window.setTimeout(resolve, 50));
    const background = tab.querySelector(".tab-background");
    const css = getComputedStyle(background);
    const expected = rgb(css.borderTopColor);
    const text = rgb(css.color);
    // Cross the top edge away from the icon, label and rounded corners.
    const box = background.getBoundingClientRect();
    canvas.width = 1;
    canvas.height = 7;
    ctx.drawWindow(window, Math.round(box.x + box.width / 2), Math.round(box.y) - 3, 1, 7, "white", 1);
    const data = ctx.getImageData(0, 0, 1, 7).data;
    const painted = Array.from({ length: 7 }, (_, i) => [...data.slice(i * 4, i * 4 + 3)].join());
    result[name] = { expected, text, painted };
  }
  return result;
})();
""")
            for name, frame in frames.items():
                assert frame["expected"] in frame["painted"], (orientation, case, name, frame)
                assert frame["text"] not in frame["painted"], (orientation, case, name, frame)
            colors = {frame["expected"] for frame in frames.values()}
            assert len(colors) == len(GROUP_COLORS), (orientation, case, colors)
    finally:
        execute("""
for (const tab of Object.values(window.textfoxGroupTabs)) gBrowser.removeTab(tab, { animate: false });
delete window.textfoxGroupTabs;
""")
        execute(THEME_COLORS, None)
    print(f"PASS all nine group colors are painted on tab frames with and without a theme ({orientation})")


def check_native_moves_across_groups(execute):
    state = execute("""
const selected = gBrowser.selectedTab;
const [tab, member] = Array.from({ length: 2 }, () =>
  gBrowser.addTrustedTab("about:blank", { skipAnimation: true })
);
const group = gBrowser.addTabGroup([member], { insertBefore: member });
try {
  gBrowser.selectedTab = tab;
  gBrowser.moveTabForward();
  const entered = tab.group === group && tab._tPos < member._tPos;
  gBrowser.moveTabBackward();
  const left = !tab.group && tab._tPos < member._tPos;
  group.collapsed = true;
  gBrowser.moveTabForward();
  const skippedForward = !tab.group && tab._tPos > member._tPos;
  gBrowser.moveTabBackward();
  const skippedBackward = !tab.group && tab._tPos < member._tPos;
  return [entered, left, skippedForward, skippedBackward, gBrowser.selectedTab === tab];
} finally {
  gBrowser.selectedTab = selected;
  for (const item of [tab, member]) gBrowser.removeTab(item, { animate: false });
}
""")
    assert state == [True, True, True, True, True], state
    print("PASS native tab movement enters, leaves, and skips groups with Textfox loaded")


def check_native_group_drag(execute, orientation):
    for forward in (True, False):
        execute("""
const forward = arguments[0];
const [start, first, second, end] = Array.from({ length: 4 }, () =>
  gBrowser.addTrustedTab("about:blank", { skipAnimation: true })
);
const group = gBrowser.addTabGroup([first, second], { insertBefore: first });
const source = forward ? start : end;
""" + DRAG_EVENTS + """
const boxes = new Map([source, first, second].map(tab => [tab, tab.getBoundingClientRect()]));
const eventAt = (type, tab, fraction) => {
  const rect = boxes.get(tab);
  const vertical = gBrowser.tabContainer.verticalMode;
  const x = Math.round(rect.left + rect.width * (vertical ? 0.5 : fraction));
  const y = Math.round(rect.top + rect.height * (vertical ? fraction : 0.5));
  return dragEvent(type, x, y);
};
window.textfoxTestGroupDrag = { source, first, second, group, tabs: [start, first, second, end], eventAt };
source.dispatchEvent(eventAt("dragstart", source, 0.5));
transfer.dropEffect = "move";
for (const tab of forward ? [first, second] : [second, first]) {
  tab.dispatchEvent(eventAt("dragover", tab, forward ? 0.25 : 0.75));
}
""", forward)
        try:
            assert execute("""
const { source, first, second, group } = window.textfoxTestGroupDrag;
const label = group.querySelector(".tab-group-label-container");
return label.style.transform && label.style.transform === first.style.transform &&
  label.style.transform === second.style.transform && source._dragData.dropElement === group;
"""), (orientation, forward)
            execute("""
const { first, second, eventAt } = window.textfoxTestGroupDrag;
const target = arguments[0] ? second : first;
target.dispatchEvent(eventAt("drop", target, arguments[0] ? 0.25 : 0.75));
""", forward)
            wait_for(
                lambda: execute("""
const { source, first, second, group } = window.textfoxTestGroupDrag;
return !source.group && first.group === group && second.group === group &&
  (arguments[0] ? source._tPos === second._tPos + 1 : source._tPos === first._tPos - 1);
""", forward), bool, "tab lands outside the intact native group",
            )
        finally:
            execute("""
gBrowser.tabContainer.tabDragAndDrop.finishAnimateTabMove();
for (const tab of window.textfoxTestGroupDrag.tabs) gBrowser.removeTab(tab, { animate: false });
delete window.textfoxTestGroupDrag;
""")
    print(f"PASS unmodified drag keeps native groups together in both directions ({orientation})")


def check_multiselect_moves(execute, orientation):
    # Track both native commands while exercising real multi-selected tabs.
    script = chrome_script("tab-move-menu")
    result = execute("""
const selected = gBrowser.selectedTab;
const original = new Map();
const calls = [];
let unload;
try {
  for (const name of ["moveTabForward", "moveTabBackward"]) {
    const native = gBrowser[name];
    original.set(name, native);
    gBrowser[name] = function (...args) {
      if (this === gBrowser && this.selectedTab.multiselected) calls.push(name);
      return native.apply(this, args);
    };
  }
  window.addUnloadListener = callback => { unload = callback; };
""" + script + """
  for (const kind of ["plain", "pinned", "group", "tree"]) {
    if (kind === "tree" && !gBrowser.tabContainer.verticalMode) continue;
    const tabs = Array.from({length: 4}, () =>
      gBrowser.addTrustedTab("about:blank", {skipAnimation: true}));
    const [root, first, second] = tabs;
    try {
      if (kind === "pinned") for (const tab of tabs) gBrowser.pinTab(tab);
      if (kind === "group") gBrowser.addTabGroup(tabs, {insertBefore: root});
      if (kind === "tree") {
        for (const tab of tabs.slice(1)) gBrowser.TreeTabsService.attachTab(tab, root);
      }
      for (const name of original.keys()) {
        gBrowser.selectedTab = first;
        gBrowser.addToMultiSelectedTabs(first);
        gBrowser.addToMultiSelectedTabs(second);
        gBrowser[name]();
        gBrowser.clearMultiSelectedTabs();
      }
    } finally {
      gBrowser.clearMultiSelectedTabs();
      gBrowser.selectedTab = selected;
      for (const tab of tabs) gBrowser.removeTab(tab, {animate: false});
    }
  }
  return calls;
} finally {
  unload?.();
  delete window.addUnloadListener;
  for (const [name, native] of original) gBrowser[name] = native;
}
""")
    cases = 4 if orientation == "vertical" else 3
    assert result == ["moveTabForward", "moveTabBackward"] * cases, result
    print(f"PASS multi-selection delegates both move commands to Waterfox ({orientation})")


def check_tab_move_menu(execute, orientation):
    execute(chrome_script("tab-move-menu"))
    state = execute("""
const selected = gBrowser.selectedTab;
const context = window.TabContextMenu;
const originalTab = context.contextTab;
const originalMultiselected = context.multiselected;
const originalUpdate = context.updateContextMenu;
const menu = document.getElementById("tabContextMenu");
const back = document.getElementById("textfox-move-tab-back");
const forward = document.getElementById("textfox-move-tab-forward");
const attach = document.getElementById("textfox-attach-tab");
const detach = document.getElementById("textfox-detach-tab");
const promote = document.getElementById("textfox-promote-tab");
const color = document.getElementById("textfox-tree-color-menu");
const attachPopup = attach.querySelector("menupopup");
const openFor = (tab, multiselected = false) => {
  context.contextTab = tab;
  context.multiselected = multiselected;
  menu.dispatchEvent(new Event("popupshowing", { bubbles: true }));
  return [back.disabled, forward.disabled];
};
const move = item => item.dispatchEvent(new Event("command", { bubbles: true }));
const pressMoveKey = direction => {
  const input = Cc["@mozilla.org/text-input-processor;1"].createInstance(Ci.nsITextInputProcessor);
  if (!input.beginInputTransactionForTests(window)) throw new Error("Keyboard unavailable");
  const key = (name, code, keyCode) => new KeyboardEvent("keydown", { key: name, code, keyCode });
  const ctrl = key("Control", "ControlLeft", 17);
  const shift = key("Shift", "ShiftLeft", 16);
  const page = direction < 0 ? key("PageUp", "PageUp", 33) : key("PageDown", "PageDown", 34);
  const flags = Ci.nsITextInputProcessor.KEY_NON_PRINTABLE_KEY;
  input.keydown(ctrl, flags);
  input.keydown(shift, flags);
  try {
    input.keydown(page, flags);
    input.keyup(page, flags);
  } finally {
    input.keyup(shift, flags);
    input.keyup(ctrl, flags);
  }
};
const vertical = arguments[0] === "vertical";
const [root, child, sibling, otherRoot, pin, otherPin] = Array.from({ length: 6 }, () =>
  gBrowser.addTrustedTab("about:blank", { skipAnimation: true })
);
try {
  // The fixture supplies the context tab without opening an onscreen popup.
  context.updateContextMenu = () => {};
  gBrowser.pinTab(pin);
  gBrowser.pinTab(otherPin);
  if (vertical) {
    gBrowser.TreeTabsService.attachTab(child, root);
    gBrowser.TreeTabsService.attachTab(sibling, root);
  }

  const pinnedEdge = openFor(pin);
  const pinnedCannotAttach = attach.disabled && attach.hidden && detach.hidden && promote.hidden &&
    color.hidden && attach.previousElementSibling.hidden && color.nextElementSibling.hidden;
  move(back);
  if (pin._tPos !== 0) throw new Error("A disabled command moved the first pinned tab");
  move(forward);
  const pinsMoved = pin._tPos === 1 && otherPin._tPos === 0 && pin.pinned && otherPin.pinned;
  const multiEdge = openFor(otherRoot, true);
  const multiHidden = [back, forward, attach, detach, promote, color].every(item => item.hidden);
  const ordinaryEdge = openFor(otherRoot);
  const movesVisible = !back.hidden && !forward.hidden;
  const tabLabel = back.getAttribute("label");
  move(back);
  const reordered = vertical ? otherRoot._tPos < root._tPos : otherRoot._tPos + 1 === sibling._tPos;

  let childrenReordered = true;
  if (vertical) {
    const service = gBrowser.TreeTabsService;
    const keptBranch = service.getParent(child) === root && service.getParent(sibling) === root
      && child._tPos === root._tPos + 1 && sibling._tPos === child._tPos + 1;
    const childEdge = openFor(child);
    move(forward);
    childrenReordered = keptBranch && childEdge[0] && !childEdge[1]
      && service.getChildren(root)[1] === child && child._tPos === sibling._tPos + 1;
  }
  const menuKeptSelection = selected === gBrowser.selectedTab;
  // Leave the context menu pointed at another tab to distinguish both entry points.
  const active = vertical ? child : otherRoot;
  openFor(root);
  gBrowser.selectedTab = active;
  gURLBar.focus();
  const start = active._tPos;
  const firstDirection = vertical ? -1 : 1;
  pressMoveKey(firstDirection);
  const moved = active._tPos === start + firstDirection;
  pressMoveKey(firstDirection);
  const stayedAtEdge = active._tPos === start + firstDirection;
  pressMoveKey(-firstDirection);
  const movedBack = active._tPos === start && active === gBrowser.selectedTab;
  let attachment = attach.hidden;
  if (vertical) {
    root.setAttribute("label", "Textfox root fixture");
    child.setAttribute("label", "Textfox child fixture");
    openFor(root);
    attachPopup.dispatchEvent(new Event("popupshowing", { bubbles: true }));
    const excludesDescendants = ![...attachPopup.children].some(
      item => item.getAttribute("label") === child.label
    );
    openFor(otherRoot);
    attachPopup.dispatchEvent(new Event("popupshowing", { bubbles: true }));
    const target = [...attachPopup.children].find(item => item.getAttribute("label") === root.label);
    if (target) move(target);
    attachment = pinnedCannotAttach && !attach.hidden && excludesDescendants && target &&
      gBrowser.TreeTabsService.getParent(otherRoot) === root && otherRoot._tPos > child._tPos
      && gBrowser.selectedTab === active;
  }
  return {
    pinnedEdge, pinsMoved, multiEdge, multiHidden, ordinaryEdge, movesVisible,
    tabLabel, reordered, childrenReordered,
    selected: menuKeptSelection,
    shortcuts: [back.getAttribute("acceltext"), forward.getAttribute("acceltext")],
    keyboard: moved && stayedAtEdge && movedBack
      && (!vertical || gBrowser.TreeTabsService.getParent(active) === root),
    attachment,
    registered: back.parentNode.id === "moveTabOptionsMenu" && back.nextElementSibling === forward
      && forward.nextElementSibling?.id === "context_moveToStart" && attach.parentNode === menu
      && attach.previousElementSibling?.localName === "menuseparator"
      && attach.nextElementSibling === detach && detach.nextElementSibling === promote
      && promote.nextElementSibling === color && color.nextElementSibling?.localName === "menuseparator",
  };
} finally {
  context.contextTab = originalTab;
  context.multiselected = originalMultiselected;
  context.updateContextMenu = originalUpdate;
  gBrowser.selectedTab = selected;
  for (const tab of [child, sibling, root, otherRoot, pin, otherPin]) {
    gBrowser.removeTab(tab, { animate: false });
  }
}
""", orientation)
    assert state["registered"] and state["selected"] and state["tabLabel"], state
    assert state["pinnedEdge"] == [True, False] and state["pinsMoved"], state
    assert state["multiEdge"] == [True, True] and state["ordinaryEdge"] == [False, True], state
    assert state["multiHidden"] and state["movesVisible"], state
    assert state["reordered"] and state["childrenReordered"], state
    assert all(state["shortcuts"]) and state["keyboard"] and state["attachment"], state
    print(f"PASS {orientation} menu and native keyboard shortcuts reorder the intended tab")
