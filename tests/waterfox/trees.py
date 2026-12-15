"""Waterfox trees checks."""

from time import monotonic

from . import DRAG_EVENTS, chrome_script, wait_for


def check_tree_colors(execute):
    state = execute("""
return (async () => {
  const { SessionStore } = ChromeUtils.importESModule("resource:///modules/sessionstore/SessionStore.sys.mjs");
  const tree = gBrowser.TreeTabsService;
  const context = window.TabContextMenu;
  const menu = document.getElementById("textfox-tree-color-menu");
  const popup = menu.querySelector("menupopup");
  const controller = window.SidebarController;
  const wasExpanded = controller.sidebarMain.expanded;
  const oldContextTab = context.contextTab;
  const oldMultiselected = context.multiselected;
  const key = "textfox-tree-color";
  const [root, first, migrating, secondRoot, secondChild, restored, restoredChild] =
    [true, false, false, true, false, false, false].map(createLazyBrowser =>
      gBrowser.addTrustedTab("about:blank", { skipAnimation: true, createLazyBrowser })
    );
  for (const tab of [root, first, secondRoot]) tab.style.setProperty("--tf-border-transition", "0s");
  const frame = () => new Promise(resolve => requestAnimationFrame(resolve));
  const settle = async () => { await frame(); await frame(); };
  const colorOf = tab => tab.getAttribute("textfox-tree-color");
  const guide = tab => getComputedStyle(tab, "::before").color;
  const border = tab => getComputedStyle(tab.querySelector(".tab-background")).borderTopColor;
  const marker = tab => getComputedStyle(tab.querySelector(".tab-stack"), "::after").backgroundColor;
  const option = value => [...popup.children].find(item => item.getAttribute("value") === value);
  const showColors = tab => {
    context.contextTab = tab;
    context.multiselected = false;
    popup.dispatchEvent(new Event("popupshowing", { bubbles: true }));
  };
  const choose = (tab, value) => {
    showColors(tab);
    option(value).dispatchEvent(new Event("command", { bubbles: true }));
  };
  try {
    tree.attachTab(first, root);
    tree.attachTab(migrating, root);
    tree.attachTab(secondChild, secondRoot);
    await settle();
    const automatic = root.hasAttribute("textfox-tree-color-auto") &&
      secondRoot.hasAttribute("textfox-tree-color-auto") && colorOf(root) !== colorOf(secondRoot) &&
      border(root) === border(first) && border(first) === guide(first) &&
      border(secondRoot) !== border(root);
    choose(first, "blue");
    choose(secondRoot, "orange");
    await settle();
    showColors(first);
    const initial = [colorOf(root), colorOf(first), colorOf(secondRoot), colorOf(secondChild)];
    const applied = guide(root) === guide(first) && guide(root) !== guide(secondRoot)
      && marker(root) === guide(root) && !first.hasAttribute("textfox-tree-color-root");
    const menuState = menu.parentNode.id === "tabContextMenu" && option("blue").checked
      && !option("orange").checked;
    const saved = SessionStore.getCustomTabValue(root, key) === "blue"
      && !SessionStore.getCustomTabValue(first, key);

    tree.collapseSubtree(root);
    await settle();
    const collapsed = root.hasAttribute("textfox-tree-color-root")
      && !root.hasAttribute("textfox-tree-line") && first.hasAttribute("data-tree-hidden");
    tree.expandSubtree(root);
    tree.attachTab(migrating, secondRoot);
    window.TreeTabsDnD._syncSubtreeStripPosition(migrating);
    await settle();
    const inherited = colorOf(migrating) === "orange" && guide(migrating) === guide(secondRoot);

    const savedState = JSON.parse(SessionStore.getTabState(root));
    SessionStore.setTabState(restored, JSON.stringify({ entries: savedState.entries, index: savedState.index,
      extData: { [key]: savedState.extData[key] } }));
    await settle();
    tree.attachTab(restoredChild, restored);
    await settle();
    const reloaded = colorOf(restored) === "blue" && colorOf(restoredChild) === "blue";

    if (!controller.sidebarMain.expanded) controller.handleToolbarButtonClick();
    await settle();
    const selected = gBrowser.selectedTab;
    gBrowser.selectedTab = first;
    const expanded = gBrowser.tabContainer.hasAttribute("expanded") &&
      guide(root) === guide(first) && marker(root) === guide(root) && border(first) === guide(first);
    gBrowser.selectedTab = selected;
    choose(root, "");
    await settle();
    const reset = root.hasAttribute("textfox-tree-color-auto") && colorOf(root) === colorOf(first) &&
      colorOf(root) !== colorOf(restored) && !SessionStore.getCustomTabValue(root, key);
    return { automatic, initial, applied, menuState, saved, collapsed, inherited, reloaded, expanded, reset };
  } finally {
    context.contextTab = oldContextTab;
    context.multiselected = oldMultiselected;
    for (const tab of [first, migrating, secondChild, restoredChild, root, secondRoot, restored]) {
      gBrowser.removeTab(tab, { animate: false });
    }
    if (controller.sidebarMain.expanded !== wasExpanded) controller.handleToolbarButtonClick();
  }
})();
""")
    assert state.pop("initial") == ["blue", "blue", "orange", "orange"], state
    assert all(state.values()), state
    print("PASS independent tree colors persist in the session and follow the root in both sidebar modes")


def check_shift_preserves_native_drops(execute):
    state = execute("""
const [source, target] = Array.from({ length: 2 }, () =>
  gBrowser.addTrustedTab("about:blank", { skipAnimation: true })
);
""" + DRAG_EVENTS + """
const eventAt = (type, node, offset = 0.5, shiftKey = true) => {
  const box = node.getBoundingClientRect();
  const x = Math.round(box.left + box.width / 2);
  const y = Math.round(box.top + box.height * offset);
  return dragEvent(type, x, y, shiftKey);
};
try {
  const reachesBrowser = (destination, effect) => {
    let reached = false;
    const observe = event => {
      reached = true;
      event.stopPropagation();
    };
    window.addEventListener("drop", observe, { capture: true, once: true });
    transfer.dropEffect = effect;
    destination.dispatchEvent(eventAt("drop", destination));
    window.removeEventListener("drop", observe, true);
    return reached && transfer.dropEffect === effect;
  };
  source.dispatchEvent(eventAt("dragstart", source, 0.5, false));
  const copy = reachesBrowser(target, "copy");
  const outside = reachesBrowser(document.getElementById("nav-bar"), "move");
  source.toggleAttribute("multiselected", true);
  const multiselect = reachesBrowser(target, "move");
  source.removeAttribute("multiselected");
  source.dispatchEvent(eventAt("dragend", source));
  gBrowser.pinTab(source);
  gBrowser.pinTab(target);
  source.dispatchEvent(eventAt("dragstart", source, 0.5, false));
  const pinned = reachesBrowser(target, "move");
  source.dispatchEvent(eventAt("dragend", source));
  return [copy, outside, multiselect, pinned];
} finally {
  for (const item of [source, target]) gBrowser.removeTab(item, { animate: false });
}
""")
    assert state == [True, True, True, True], state
    print("PASS Shift leaves copy, multiselection, pinned and non-tab-strip drops to Waterfox")


def check_shift_drop_requires_parent(execute):
    state = execute("""
return (async () => {
const source = gBrowser.addTrustedTab("about:blank", { skipAnimation: true });
const target = gBrowser.addTrustedTab("about:blank", { skipAnimation: true });
""" + DRAG_EVENTS + """
const eventAt = (type, tab, fraction, shiftKey = true) => {
  const row = window.TreeTabsDnD._getRowBounds(tab);
  const x = Math.round(tab.getBoundingClientRect().left + 10);
  const y = Math.round(row.top + row.height * fraction);
  return dragEvent(type, x, y, shiftKey);
};
try {
  const original = source._tPos;
  source.dispatchEvent(eventAt("dragstart", source, 0.5, false));
  transfer.dropEffect = "move";
  target.dispatchEvent(eventAt("dragover", target, 0.9));
  await new Promise(resolve => requestAnimationFrame(resolve));
  const lineHidden = document.getElementById("textfox-tab-drop-position").hidden;
  const drop = eventAt("drop", target, 0.9);
  target.dispatchEvent(drop);
  const canceled = drop.defaultPrevented && source._tPos === original
    && !gBrowser.TreeTabsService.getParent(source);
  transfer.dropEffect = "none";
  source.dispatchEvent(eventAt("dragend", source, 0.5));
  return [lineHidden, canceled, !source._dragData, source.isConnected];
} finally {
  gBrowser.removeTab(source, { animate: false });
  gBrowser.removeTab(target, { animate: false });
}
})();
""")
    assert state == [True, True, True, True], state
    print("PASS Shift drop outside the attachment zone cancels without moving the tab")


def check_collapsed_tree_cues(execute):
    execute(chrome_script("tab-move-menu"))
    state = execute("""
return (async () => {
const controller = window.SidebarController;
const tabs = gBrowser.tabContainer;
const wasExpanded = controller.sidebarMain.expanded;
if (wasExpanded) controller.handleToolbarButtonClick();
const [root, child, grandchild, sibling, plain] = [true, true, false, false, false].map(createLazyBrowser =>
  gBrowser.addTrustedTab("about:blank", { skipAnimation: true, createLazyBrowser })
);
const service = gBrowser.TreeTabsService;
const chromeStyle = document.documentElement.style;
const originalAccent = chromeStyle.getPropertyValue("--tf-accent");
const originalPriority = chromeStyle.getPropertyPriority("--tf-accent");
try {
  service.attachTab(child, root);
  service.attachTab(grandchild, child);
  service.attachTab(sibling, root);
  const nextFrame = () => new Promise(resolve => requestAnimationFrame(resolve));
  await nextFrame();
  await nextFrame();
  const arrow = root.querySelector(".tab-tree-disclosure");
  const guide = tab => getComputedStyle(tab.querySelector(".tab-stack"), "::before");
  const counter = root.querySelector(".tab-content");
  const showTree = [getComputedStyle(arrow).display, arrow.getAttribute("aria-expanded"),
    guide(root).insetInlineStart, guide(child).insetInlineStart,
    guide(grandchild).insetInlineStart, guide(plain).content];
  const lines = [root, child, grandchild, sibling, plain].map(tab => {
    const style = getComputedStyle(tab, "::before");
    return [style.backgroundPosition, style.backgroundSize];
  });
  chromeStyle.setProperty("--tf-accent", "var(--tf-bg)", "important");
  const rect = root.getBoundingClientRect();
  const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
  canvas.width = 7;
  canvas.height = 1;
  const ctx = canvas.getContext("2d");
  ctx.drawWindow(window, Math.floor(rect.left), Math.floor(rect.bottom) - 5,
                 canvas.width, 1, "transparent", 1);
  const pixels = ctx.getImageData(0, 0, canvas.width, 1).data;
  const background = pixels.slice(24, 27);
  const contrast = Math.max(...[1, 2, 3, 4].map(x =>
    Math.max(...background.map((value, channel) => Math.abs(value - pixels[x * 4 + channel])))
  ));
  const matchingGuideColors = getComputedStyle(root, "::before").color === guide(child).borderBlockEndColor;

  arrow.click();
  await nextFrame();
  await nextFrame();
  const collapsed = [arrow.getAttribute("aria-expanded"), child.hasAttribute("data-tree-hidden"),
    counter.getAttribute("data-tree-counter"), getComputedStyle(counter, "::before").content,
    root.hasAttribute("textfox-tree-line")];
  arrow.click();
  await nextFrame();
  await nextFrame();
  return {
    showTree, lines, contrast, matchingGuideColors, collapsed,
    parentsUnloaded: !root.linkedPanel && !child.linkedPanel,
    worksInRail: !tabs.hasAttribute("expanded") &&
      arrow.getAttribute("aria-expanded") === "true" && !child.hasAttribute("data-tree-hidden") &&
      root.hasAttribute("textfox-tree-line"),
  };
} finally {
  chromeStyle.setProperty("--tf-accent", originalAccent, originalPriority);
  for (const tab of [grandchild, child, sibling, root, plain]) gBrowser.removeTab(tab, { animate: false });
  if (wasExpanded) controller.handleToolbarButtonClick();
}
})();
""")
    assert state["showTree"] == ["block", "true", "2px", "2px", "4px", "none"], state
    assert state["lines"] == [
        ["2px 100%", "1px 50%"],
        ["2px 0px, 4px 100%", "1px 100%, 1px 50%"],
        ["2px 0px, 4px 0px", "1px 100%, 1px 50%"],
        ["2px 0px", "1px 50%"],
        ["0% 0%", "auto"],
    ], state
    assert state["collapsed"] == ["false", True, "3", "attr(data-tree-counter)", False], state
    assert state["contrast"] >= 60 and state["matchingGuideColors"], state
    assert state["worksInRail"] and state["parentsUnloaded"], state
    print("PASS collapsed sidebar draws continuous guides from each parent to its last visible child")


def check_tree_reorder_keeps_root(execute):
    execute("""
const [source, root, child, last, next] = Array.from({ length: 5 }, () =>
  gBrowser.addTrustedTab("about:blank", { skipAnimation: true })
);
gBrowser.TreeTabsService.attachTab(child, root);
gBrowser.TreeTabsService.attachTab(last, root);
""" + DRAG_EVENTS + """
const boxes = [source, root, child].map(tab => tab.getBoundingClientRect());
const eventAt = (type, index, yOffset, xOffset) => {
  const box = boxes[index];
  const x = Math.round(box.left + box.width * xOffset);
  const y = Math.round(box.top + box.height * yOffset);
  return dragEvent(type, x, y);
};
window.textfoxTestTree = { source, root, child, last, next, eventAt };
source.dispatchEvent(eventAt("dragstart", 0, 0.5, 0.3));
transfer.dropEffect = "move";
root.dispatchEvent(eventAt("dragover", 1, 0.5, 0.75));
child.dispatchEvent(eventAt("dragover", 2, 0.54, 0.75));
""")
    try:
        transforms = execute("""
const { root, child, last, next } = window.textfoxTestTree;
return [root, child, last, next].map(tab => tab.style.transform);
""")
        assert transforms[0] and transforms[:3] == [transforms[0]] * 3 and not transforms[3], transforms
        wait_for(
            lambda: execute("""
const { last } = window.textfoxTestTree;
const line = document.getElementById("textfox-tab-drop-position");
return !line.hidden &&
  Math.abs(line.getBoundingClientRect().top + 1.5 - last.getBoundingClientRect().bottom) < 1;
"""),
            bool, "root insertion marker after the entire branch",
        )
        execute("""
const { child, eventAt } = window.textfoxTestTree;
child.dispatchEvent(eventAt("drop", 2, 0.54, 0.75));
""")
        wait_for(
            lambda: execute("""
const { source, root, child, last, next } = window.textfoxTestTree;
const service = gBrowser.TreeTabsService;
return !service.getParent(source) && service.getParent(child) === root
  && service.getParent(last) === root && source._tPos === last._tPos + 1
  && next._tPos === source._tPos + 1;
"""),
            bool, "regular drag stays at root and lands at the indicated gap",
        )
    finally:
        execute("""
gBrowser.tabContainer.tabDragAndDrop.finishAnimateTabMove();
const { source, root, child, last, next } = window.textfoxTestTree;
for (const tab of [source, child, last, root, next]) gBrowser.removeTab(tab, { animate: false });
delete window.textfoxTestTree;
""")
    print("PASS unmodified tree drag keeps a foreign subtree together and reorders at its edge")


def check_lift_branch(execute):
    for action in ("promote", "promote-to-root", "detach", "alt", "alt-collapsed", "cancel"):
        result = execute("""
const action = arguments[0];
const tree = gBrowser.TreeTabsService;
const ctx = window.TabContextMenu;
const saved = [ctx.contextTab, ctx.multiselected, ctx.updateContextMenu];
const menu = document.getElementById("tabContextMenu");
const detach = document.getElementById("textfox-detach-tab");
const promote = document.getElementById("textfox-promote-tab");
const rows = Array.from({length: 8}, () => gBrowser.addTrustedTab("about:blank", {skipAnimation: true}));
const [root, parent, child, leaf, tail, sibling, peer, outside] = rows;
const open = (tab, multi = false) => {
  ctx.contextTab = tab;
  ctx.multiselected = multi;
  menu.dispatchEvent(new Event("popupshowing", {bubbles: true}));
};
""" + DRAG_EVENTS + """
try {
  ctx.updateContextMenu = () => {};
  for (const [tab, owner] of [[parent, root], [child, parent], [leaf, child], [tail, leaf],
      [sibling, parent], [peer, root]]) tree.attachTab(tab, owner);
  open(root);
  if (!detach.hidden || !promote.hidden) return "root";
  open(child, true);
  if (!detach.hidden || !promote.hidden) return "multi";
  open(child);
  if (detach.hidden || promote.hidden) return "child";
  if (action.startsWith("alt") || action === "cancel") {
    if (action === "alt-collapsed") tree.collapseSubtree(child);
    const boxes = rows.map(tab => tab.getBoundingClientRect());
    const send = (type, tab, fraction) => {
      const box = boxes[rows.indexOf(tab)];
      tab.dispatchEvent(dragEvent(type, Math.round(box.left + box.width / 2),
        Math.round(box.top + box.height * fraction), false, true));
    };
    send("dragstart", child, 0.5);
    transfer.dropEffect = "move";
    send("dragover", child, 0.7);
    send("dragover", outside, 0.95);
    if (action.startsWith("alt")) send("drop", outside, 0.95);
    else transfer.dropEffect = "none";
    send("dragend", child, 0.5);
  } else {
    tree.collapseSubtree(child);
    const command = item => item.dispatchEvent(new Event("command", {bubbles: true}));
    command(action === "detach" ? detach : promote);
    if (action === "promote-to-root") {
      open(child);
      command(promote);
    }
  }
  const anchor = action.startsWith("alt") ? outside : ({promote: sibling, cancel: parent}[action] ?? peer);
  const expectedParent = {promote: root, cancel: parent}[action] ?? null;
  return [tree.getParent(child) === expectedParent,
    tree.getParent(leaf) === child, tree.getParent(tail) === leaf,
    tree.getParent(sibling) === parent, tree.getParent(peer) === root,
    child._tPos === anchor._tPos + 1, leaf._tPos === child._tPos + 1, tail._tPos === leaf._tPos + 1,
    ...rows.map(tab => tab._tPos)];
} finally {
  [ctx.contextTab, ctx.multiselected, ctx.updateContextMenu] = saved;
  gBrowser.tabContainer.tabDragAndDrop.finishAnimateTabMove();
  for (const tab of rows.toReversed()) gBrowser.removeTab(tab, {animate: false});
}
""", action)
        assert isinstance(result, list) and all(result[:8]), (action, result)
        print("PASS", action, "preserves the entire branch and sibling order")


def check_plain_drag_preserves_parent(execute):
    assert execute("""
const [parent, child, outside] = Array.from({ length: 3 }, () =>
  gBrowser.addTrustedTab("about:blank", { skipAnimation: true })
);
const tree = gBrowser.TreeTabsService;
tree.attachTab(child, parent);
""" + DRAG_EVENTS + """
const send = (type, tab, fraction) => {
  const box = tab.getBoundingClientRect();
  const x = Math.round(box.left + box.width / 2);
  const y = Math.round(box.top + box.height * fraction);
  tab.dispatchEvent(dragEvent(type, x, y));
};
try {
  send("dragstart", child, 0.5);
  transfer.dropEffect = "move";
  send("dragover", outside, 0.95);
  let reachedNativeDrop = false;
  const listener = () => { reachedNativeDrop = true; };
  outside.addEventListener("drop", listener, { once: true });
  send("drop", outside, 0.95);
  return !reachedNativeDrop && tree.getParent(child) === parent;
} finally {
  gBrowser.tabContainer.tabDragAndDrop.finishAnimateTabMove();
  for (const tab of [child, parent, outside]) gBrowser.removeTab(tab, { animate: false });
}
"""), "A plain drop outside the parent must be rejected before Waterfox changes the tree"
    print("PASS a plain drag cannot detach a child")


def check_dragged_parent_carries_branch(execute, length=3):
    initial = execute("""
const rows = Array.from({ length: arguments[0] + 2 }, () =>
  gBrowser.addTrustedTab("about:blank", { skipAnimation: true, createLazyBrowser: true })
);
const [target, after] = rows.splice(-2);
const [parent, child] = rows;
const grandchild = rows.at(-1);
const tree = gBrowser.TreeTabsService;
for (let i = 1; i < rows.length; i++) tree.attachTab(rows[i], rows[i - 1]);
const boxes = new Map([...rows, target, after].map(tab => [tab, tab.getBoundingClientRect()]));
""" + DRAG_EVENTS + """
const eventAt = (type, tab, offset, shiftKey = false) => {
  const box = boxes.get(tab);
  const x = Math.round(box.left + box.width * 0.4);
  const y = Math.round(box.top + box.height / 2) + offset;
  return dragEvent(type, x, y, shiftKey);
};
window.textfoxTestParentDrag = { parent, child, grandchild, target, after, rows, eventAt, boxes };
parent.dispatchEvent(eventAt("dragstart", parent, 0));
transfer.dropEffect = "move";
parent.dispatchEvent(eventAt("dragover", parent, 5));
return {
  offsets: rows.map(tab => tab.getBoundingClientRect().top - boxes.get(tab).top),
  following: rows.slice(1).every(tab => tab.hasAttribute("textfox-dragged-branch")),
};
""", length)
    try:
        if length > 3:
            metrics = execute("""
const {parent, eventAt} = window.textfoxTestParentDrag;
const samples = [];
for (let i = 0; i < 40; i++) {
  const event = eventAt("dragover", parent, 5 + i % 2);
  const start = performance.now();
  parent.dispatchEvent(event);
  parent.getBoundingClientRect();
  samples.push(performance.now() - start);
}
samples.sort((a,b) => a - b);
return {dragMedianMs: (samples[19]+samples[20])/2, dragP95Ms: samples[37]};
""")
            print(length - 1, "descendants", metrics)
        offsets = initial["offsets"]
        assert initial["following"] and all(abs(offset - offsets[0]) < 1 for offset in offsets), initial
        assert execute("""
const { parent, child, grandchild, eventAt } = window.textfoxTestParentDrag;
parent.dispatchEvent(eventAt("dragover", parent, 6, true));
const suspended = [child, grandchild].every(tab => !tab.style.translate &&
  !tab.hasAttribute("textfox-dragged-branch"));
parent.dispatchEvent(eventAt("dragover", parent, 6));
return suspended && child.style.translate && child.style.translate === grandchild.style.translate;
""")
        gap = execute("""
const { parent, grandchild, target, after, eventAt, boxes } = window.textfoxTestParentDrag;
target.dispatchEvent(eventAt("dragover", target, 6));
after.dispatchEvent(eventAt("dragover", after, -10));
const shift = new DOMMatrixReadOnly(target.style.transform).m42;
const extra = parseFloat(target.style.translate.split(" ").at(-1)) || 0;
return [Math.abs(shift + extra), boxes.get(grandchild).bottom - boxes.get(parent).top];
""")
        assert abs(gap[0] - gap[1]) < 1, gap
        started = monotonic()
        execute("""
const { after, eventAt } = window.textfoxTestParentDrag;
after.dispatchEvent(eventAt("drop", after, -10));
""")
        wait_for(
            lambda: execute("""
const { parent, child, grandchild, target, after, rows } = window.textfoxTestParentDrag;
const tree = gBrowser.TreeTabsService;
return target._tPos + 1 === parent._tPos && grandchild._tPos + 1 === after._tPos &&
  rows.every((tab, i) => !i || (tree.getParent(tab) === rows[i-1] && tab._tPos === parent._tPos+i)) &&
  [...rows, target, after].every(tab => !tab.style.translate && !tab.hasAttribute("textfox-dragged-branch"));
"""), bool, "the complete branch settles at the new position",
        )
        if length > 3:
            metrics["dropVerifiedMs"] = round((monotonic() - started) * 1000, 2)
            print("Drop through verified placement ms", metrics["dropVerifiedMs"])
    finally:
        execute("""
gBrowser.tabContainer.tabDragAndDrop.finishAnimateTabMove();
const { rows, target, after } = window.textfoxTestParentDrag;
for (const tab of [...rows.toReversed(), target, after]) gBrowser.removeTab(tab, { animate: false });
delete window.textfoxTestParentDrag;
""")
    print("PASS descendants follow the parent from the first drag movement and keep their hierarchy")
    if length > 3:
        return metrics
