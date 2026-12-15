(() => {
  "use strict";

  // Each track uses one bit for each half of the row. Collapsed levels can
  // share a track, so merge the segments instead of overwriting them.
  function buildTreeTracks(rows) {
    const top = 1, bottom = 2;
    const lastChild = new Map();
    rows.forEach(({ parent }, index) => {
      if (parent >= 0 && parent < index) lastChild.set(parent, index);
    });
    return rows.map(({ parent, ancestors, level }, index) => {
      const tracks = [];
      if (lastChild.has(index)) tracks[level] = bottom;
      for (const ancestor of ancestors) {
        if (ancestor < index && index < lastChild.get(ancestor)) {
          tracks[rows[ancestor].level] |= top | bottom;
        }
      }
      if (lastChild.get(parent) === index) tracks[rows[parent].level] |= top;
      const anchor = rows[parent]?.level ?? (lastChild.has(index) ? level : null);
      return { tracks, anchor };
    });
  }

  function planMove(peers, element, direction, subtree) {
    const index = peers.indexOf(element);
    if (index < 0 || Math.abs(direction) !== 1) return null;
    const target = index + direction;
    const neighbor = peers[target];
    if (!neighbor || neighbor.closing) return null;
    if (subtree) {
      if (!neighbor.visible || neighbor.pinned || neighbor.group !== element.group) return null;
      return { kind: "subtree", element, target };
    }
    if (neighbor.parentNode !== element.parentNode) return null;
    return { kind: direction < 0 ? "before" : "after", element, neighbor };
  }

  function hasMethods(object, ...names) {
    return names.every(name => typeof object?.[name] === "function");
  }

  // Each operation can fall back independently. Resolve against the current
  // services on use, including after delayed browser startup.
  const logicalTab = ["_isEnabled", "_getLogicalTab"];
  const reposition = [...logicalTab, "_syncSubtreeStripPosition"];
  const contracts = {
    move: { drag: reposition, tree: ["getParent", "getChildren", "getRootTabs", "moveTabSubtree"] },
    lift: { drag: reposition, tree: ["getParent", "getChildren", "getRootTabs", "getDescendants", "detachTab", "attachTab"] },
    attach: { drag: reposition, tree: ["getParent", "getDescendants", "_getStateForTab", "_wouldExceedMaxDepth", "attachTab"] },
    toggle: { drag: ["_isEnabled"], tree: ["toggleCollapsed"] },
    guides: { drag: [], tree: ["getParent", "getAncestors"] },
    colors: { drag: logicalTab, tree: ["getAncestors", "getChildren", "getParent"] },
  };
  const colorMethods = ["getCustomTabValue", "setCustomTabValue", "deleteCustomTabValue"];

  function supports(operation, drag, tree) {
    const required = contracts[operation];
    return hasMethods(drag, ...required.drag) && hasMethods(tree, ...required.tree);
  }

  function canMoveTree(drag, tree) {
    return supports("move", drag, tree);
  }

  function canAttach(drag, tree) {
    return supports("attach", drag, tree);
  }

  function canMoveFlat(browser) {
    return hasMethods(browser, "moveTabsBefore", "moveTabsAfter");
  }

  if (typeof window === "undefined") {
    module.exports = { treeRows, buildTreeTracks, planMove, canMoveTree, canAttach, supports, canMoveFlat };
    return;
  }

  const browser = window.gBrowser;
  const contextMenu = document.getElementById("tabContextMenu");
  const moveMenu = document.getElementById("context_moveTabOptions");
  const firstNativeMove = document.getElementById("context_moveToStart");
  if (!browser?.tabContainer || !contextMenu || !moveMenu || !firstNativeMove ||
      document.getElementById("textfox-move-tab-back")) {
    return;
  }

  const tabs = browser.tabContainer;
  const controller = new AbortController();
  const { signal } = controller;
  function optionalModule(path, name) {
    try {
      return ChromeUtils.importESModule(path)[name];
    } catch {
      return null;
    }
  }
  const ShortcutUtils = optionalModule("resource://gre/modules/ShortcutUtils.sys.mjs", "ShortcutUtils");
  const SessionStore = optionalModule("resource:///modules/sessionstore/SessionStore.sys.mjs", "SessionStore");
  const persistColors = hasMethods(SessionStore, ...colorMethods);
  if (Services.prefs.getBoolPref("textfox.diagnostics", false)) {
    if (!persistColors) {
      const missing = colorMethods.filter(key => typeof SessionStore?.[key] !== "function");
      Services.console.logStringMessage("[Textfox] Tree color persistence missing " + missing.join(", ") + ".");
    }
    if (window.TreeTabsDnD && !canMoveTree(window.TreeTabsDnD, browser.TreeTabsService)) {
      const missing = contracts.move.drag.filter(key => typeof window.TreeTabsDnD[key] !== "function")
        .concat(contracts.move.tree.filter(key => typeof browser.TreeTabsService?.[key] !== "function"));
      Services.console.logStringMessage("[Textfox] Tree move missing " + missing.join(", ") +
        ". Using native shortcuts.");
    }
  }
  const portuguese = /^pt(?:-|$)/i.test(Services.locale.appLocaleAsBCP47);
  const treeColorKey = "textfox-tree-color";
  const palette = new Map([
    ["blue", portuguese ? "Azul" : "Blue"],
    ["cyan", portuguese ? "Ciano" : "Cyan"],
    ["green", portuguese ? "Verde" : "Green"],
    ["yellow", portuguese ? "Amarelo" : "Yellow"],
    ["orange", portuguese ? "Laranja" : "Orange"],
    ["pink", portuguese ? "Rosa" : "Pink"],
    ["purple", portuguese ? "Roxo" : "Purple"],
  ]);
  const treeColors = [...palette.keys()];
  const automaticTreeColors = new WeakMap();
  let nextReusedTreeColor = 0;
  const labels = portuguese
    ? {
        vertical: ["Mover uma posição para cima", "Mover uma posição para baixo"],
        ordered: ["Mover uma posição para trás", "Mover uma posição para frente"],
      }
    : {
        vertical: ["Move One Position Up", "Move One Position Down"],
        ordered: ["Move One Position Back", "Move One Position Forward"],
      };

  // Waterfox's disclosure button only handles input with the sidebar expanded.
  function canToggle() {
    return supports("toggle", window.TreeTabsDnD, browser.TreeTabsService);
  }

  function handleCollapsedDisclosure(event) {
    if (event.button !== 0 || tabs.hasAttribute("expanded") ||
        !canToggle() || !window.TreeTabsDnD._isEnabled(tabs)) return;
    const button = event.target?.closest(".tab-tree-disclosure:not([hidden])");
    const tab = button?.closest(".tabbrowser-tab[data-tree-has-children]");
    if (!tab || tab.closing || tab.pinned) return;

    event.preventDefault();
    event.stopPropagation();
    if (event.type === "click") browser.TreeTabsService.toggleCollapsed(tab);
  }

  for (const type of ["mousedown", "click", "dblclick"]) {
    tabs.addEventListener(type, handleCollapsedDisclosure, { capture: true, signal });
  }

  let paintedTreeRows = new Map();
  let treeFrame = 0;
  let treeColorsByRoot;
  let fullPaint = true;
  const changedTabs = new Set();
  let disclosureChanged = false;

  function getSavedTreeColor(root) {
    if (!persistColors) return "";
    const color = SessionStore.getCustomTabValue(root, treeColorKey);
    return palette.has(color) ? color : "";
  }

  function assignTreeColors(roots) {
    const saved = new Map([...roots].map(root => [root, getSavedTreeColor(root)]));
    const available = new Set(treeColors);
    const automatic = [];
    for (const [root, color] of saved) {
      if (color) available.delete(color);
      else automatic.push(root);
    }

    const colors = new Map();
    for (const root of automatic) {
      const color = automaticTreeColors.get(root);
      if (available.delete(color)) colors.set(root, color);
    }
    for (const root of automatic) {
      if (colors.has(root)) continue;
      const color = available.values().next().value ?? automaticTreeColors.get(root)
        ?? treeColors[nextReusedTreeColor++ % treeColors.length];
      available.delete(color);
      automaticTreeColors.set(root, color);
      colors.set(root, color);
    }
    return { saved, automatic: colors };
  }

  function treeRows(tabs, tree, expanded) {
    if (!tabs.verticalMode || !supports("guides", null, tree)) return [];
    const rows = tabs.visibleTabs.filter(tab => tab.hasAttribute("data-tree-level") &&
      !tab.hasAttribute("data-tree-hidden") && !tab.closing && !tab.pinned);
    const indices = new Map(rows.map((tab, index) => [tab, index]));
    const result = [];
    for (const tab of rows) {
      const parentTab = tree.getParent(tab);
      const parent = indices.get(parentTab);
      // Reuse the visible parent's path only within this paint. A hidden or
      // out-of-order parent still needs the browser's complete ancestor list.
      const previous = result[parent];
      const path = parentTab && !previous ? tree.getAncestors(tab) : [];
      result.push({
        tab, parent,
        root: previous?.root ?? path.at(-1) ?? tab,
        ancestors: previous ? [parent, ...previous.ancestors] : path.map(node => indices.get(node)),
        level: expanded ? Number(tab.style.getPropertyValue("--tree-level")) : Math.min(Number(tab.dataset.treeLevel), 2),
      });
    }
    return result;
  }

  function recordChanges(records) {
    for (const { target, attributeName: name, oldValue } of records) {
      // Waterfox also writes the unchanged level and child flag on a toggle.
      if ((name === "data-tree-level" || name === "data-tree-has-children") &&
          target.getAttribute(name) === oldValue) continue;
      if (name !== "data-tree-hidden" && name !== "data-tree-collapsed") {
        fullPaint = true;
        return;
      }
      if (name === "data-tree-collapsed") disclosureChanged = true;
      changedTabs.add(target);
    }
  }

  function changedBranch(tree) {
    if (fullPaint || !disclosureChanged || !tabs.verticalMode || !treeColorsByRoot ||
        !hasMethods(tree, "getAncestors", "getDescendants", "getParent")) return null;
    const first = changedTabs.values().next().value;
    const root = tree.getAncestors(first).at(-1) ?? first;
    // Only a visibility change within one known tree can reuse global colors.
    if (!treeColorsByRoot.saved.has(root) || !root.visible) return null;
    const branch = new Set([root, ...tree.getDescendants(root)]);
    for (const tab of changedTabs) if (!branch.has(tab)) return null;
    return branch;
  }

  function paintTreeLines() {
    treeFrame = 0;
    recordChanges(treeObserver.takeRecords());
    const tree = browser.TreeTabsService;
    const branch = changedBranch(tree);
    changedTabs.clear();
    disclosureChanged = fullPaint = false;
    tabs.toggleAttribute("textfox-tree-disclosure", canToggle());
    const expanded = tabs.hasAttribute("expanded");
    const source = branch ? { verticalMode: true, visibleTabs: [...branch].filter(tab => tab.visible) } : tabs;
    const rows = treeRows(source, tree, expanded);
    if (!branch) {
      const roots = new Set(rows.map(({ root }) => root)
        .filter(root => root.hasAttribute("data-tree-has-children")));
      treeColorsByRoot = assignTreeColors(roots);
    }
    const layout = buildTreeTracks(rows);
    const colors = treeColorsByRoot;
    const offset = level => `calc(var(--textfox-tree-track-start) + ${level} * var(--textfox-tree-track-step))`;
    const ink = "linear-gradient(currentColor 0 0)";
    const nextPainted = new Map();
    for (const [index, { tab, root }] of rows.entries()) {
      const { tracks, anchor } = layout[index];
      const automatic = colors.automatic.get(root);
      const color = colors.saved.get(root) || automatic;
      // Keep all paint inputs, including sparse tracks and root changes.
      // The cleanup pass removes rows that no longer need any decoration.
      if (!tracks.length && !color) continue;
      const state = [expanded, anchor, tracks.join(","), color, Boolean(automatic), tab === root].join("|");
      nextPainted.set(tab, state);
      if (paintedTreeRows.get(tab) === state) continue;
      const lines = tracks.flatMap((track, level) => {
        if (!track) return [];
        const edge = track === 2 ? "bottom" : "top";
        const half = expanded ? "calc(50% + 0.5px)" : "50%";
        const height = track === 3 ? "100%" : half;
        return `${ink} var(--textfox-tree-side) ${offset(level)} ${edge} 0 / 1px ${height} no-repeat`;
      });
      if (expanded && lines.length && anchor !== null) {
        const start = offset(anchor);
        const width = `max(0px, calc(var(--textfox-tree-frame-start) - ${start}))`;
        lines.push(`${ink} var(--textfox-tree-side) ${start} top 50% / ${width} 1px no-repeat`);
      }
      tab.style.setProperty("--textfox-tree-lines", lines.join(", "));
      tab.toggleAttribute("textfox-tree-line", lines.length > 0);
      if (color) tab.setAttribute("textfox-tree-color", color);
      else tab.removeAttribute("textfox-tree-color");
      tab.toggleAttribute("textfox-tree-color-auto", Boolean(automatic));
      tab.toggleAttribute("textfox-tree-color-root", Boolean(color && tab === root));
    }
    for (const tab of branch ?? paintedTreeRows.keys()) {
      if (!nextPainted.has(tab) && paintedTreeRows.has(tab)) {
        clearTreePaint(tab);
        paintedTreeRows.delete(tab);
      }
    }
    if (branch) {
      for (const [tab, state] of nextPainted) paintedTreeRows.set(tab, state);
    } else paintedTreeRows = nextPainted;
  }

  function clearTreePaint(tab) {
    tab.style.removeProperty("--textfox-tree-lines");
    tab.removeAttribute("textfox-tree-line");
    tab.removeAttribute("textfox-tree-color");
    tab.removeAttribute("textfox-tree-color-auto");
    tab.removeAttribute("textfox-tree-color-root");
  }

  function scheduleTreePaint(records) {
    if (Array.isArray(records)) recordChanges(records);
    else fullPaint = true;
    if (!treeFrame) treeFrame = window.requestAnimationFrame(paintTreeLines);
  }

  const treeObserver = new MutationObserver(scheduleTreePaint);
  treeObserver.observe(tabs, {
    subtree: true,
    childList: true,
    attributeOldValue: true,
    attributeFilter: ["expanded", "orient", "data-tree-level", "data-tree-parent", "data-tree-hidden", "data-tree-has-children", "data-tree-collapsed",
      "hidden", "collapsed", "closing"],
  });
  tabs.addEventListener("SSTabRestoring", scheduleTreePaint, { signal });
  tabs.addEventListener("SSTabRestored", scheduleTreePaint, { signal });
  scheduleTreePaint();

  function getMove(tab, direction) {
    if (!tab?.visible || tab.closing || tab.multiselected) return null;

    const tree = browser.TreeTabsService;
    const treeDrag = window.TreeTabsDnD;
    if (!tab.pinned && treeDrag && !hasMethods(treeDrag, "_isEnabled")) return null;
    if (!tab.pinned && treeDrag?._isEnabled(tabs)) {
      if (!canMoveTree(treeDrag, tree)) return null;
      const node = treeDrag._getLogicalTab(tab);
      if (!node) return null;
      const parent = tree.getParent(node);
      const peers = parent ? tree.getChildren(parent) : tree.getRootTabs(window);
      return planMove(peers, node, direction, true);
    }

    if (!canMoveFlat(browser)) return null;
    const element = tab.splitview || tab;
    const peers = [...new Set(tabs.visibleTabs.filter(other => other.pinned === tab.pinned)
      .map(other => other.splitview || other))];
    return planMove(peers, element, direction, false);
  }

  function applyMove(move) {
    if (!move) return;
    const { kind, element, target, neighbor } = move;
    if (kind === "subtree") {
      browser.TreeTabsService.moveTabSubtree(element, target);
      window.TreeTabsDnD._syncSubtreeStripPosition(element);
    } else if (kind === "before") browser.moveTabsBefore([element], neighbor);
    else browser.moveTabsAfter([element], neighbor);
  }

  function getContextMove(direction) {
    const context = window.TabContextMenu;
    return context?.multiselected ? null : getMove(context?.contextTab, direction);
  }

  function getParentChoices() {
    const context = window.TabContextMenu;
    const tab = context?.contextTab;
    const drag = window.TreeTabsDnD;
    if (!tab?.visible || tab.closing || tab.pinned || context.multiselected ||
        !canAttach(drag, browser.TreeTabsService) || !drag._isEnabled(tabs)) {
      return [];
    }

    const tree = browser.TreeTabsService;
    const child = drag._getLogicalTab(tab);
    if (!child) return [];
    const currentParent = tree.getParent(child);
    const descendants = new Set(tree.getDescendants(child));
    const state = tree._getStateForTab?.(child)?.state;
    return tabs.visibleTabs.filter(parent =>
      parent !== child && parent !== currentParent && drag._getLogicalTab(parent) === parent &&
      !parent.closing && !parent.pinned && parent.group === child.group && !descendants.has(parent) &&
      !(state && tree._wouldExceedMaxDepth?.(state, parent, child))
    );
  }

  const items = [-1, 1].map((direction, index) => {
    const backward = direction < 0;
    const item = document.createXULElement("menuitem");
    item.id = backward ? "textfox-move-tab-back" : "textfox-move-tab-forward";
    item.addEventListener("command", () => applyMove(getContextMove(direction)));

    // The browser already dispatches Ctrl+Shift+Page Up/Down to these methods.
    const method = backward ? "moveTabBackward" : "moveTabForward";
    const nativeMove = browser[method];
    let moveSelected;
    if (typeof nativeMove === "function") {
      moveSelected = function (...args) {
        const tab = browser.selectedTab;
        // The custom planner only handles single tabs and their subtrees.
        if (tab?.multiselected) return nativeMove.apply(browser, args);
        const drag = window.TreeTabsDnD;
        const supported = tab?.pinned
          ? canMoveFlat(browser)
          : canMoveTree(drag, browser.TreeTabsService) && drag._isEnabled(tabs);
        if (!supported) {
          return nativeMove.apply(browser, args);
        }
        return applyMove(getMove(tab, direction));
      };
      browser[method] = moveSelected;

      const key = document.createXULElement("key");
      key.setAttribute("modifiers", "control,shift");
      key.setAttribute("keycode", backward ? "VK_PAGE_UP" : "VK_PAGE_DOWN");
      if (hasMethods(ShortcutUtils, "prettifyShortcut")) {
        item.setAttribute("acceltext", ShortcutUtils.prettifyShortcut(key));
      }
    }

    firstNativeMove.before(item);
    return { item, index, direction, method, nativeMove, moveSelected };
  });

  function contextBranch() {
    const context = window.TabContextMenu;
    const tab = context?.contextTab;
    const drag = window.TreeTabsDnD;
    const tree = browser.TreeTabsService;
    if (!tab?.visible || tab.pinned || tab.closing || tab.multiselected || context.multiselected ||
        !supports("lift", drag, tree) || !drag._isEnabled(tabs)) return null;
    const child = drag._getLogicalTab(tab);
    const parent = child && tree.getParent(child);
    if (!parent || parent.closing || parent.group !== child.group) return null;
    return { child, parent, tree, drag };
  }

  function liftItem(id, label, oneLevel) {
    const item = document.createXULElement("menuitem");
    item.id = id;
    item.setAttribute("label", label);
    item.addEventListener("command", () => {
      const branch = contextBranch();
      if (!branch) return;
      const { child, parent, tree, drag } = branch;
      const nextParent = oneLevel && tree.getParent(parent);
      if (nextParent) {
        if (!tree.attachTab(child, nextParent, { insertAfter: parent })) return;
      } else {
        tree.detachTab(child);
      }
      drag._syncSubtreeStripPosition(child);
    });
    return item;
  }
  const detach = liftItem("textfox-detach-tab", portuguese ? "Desvincular da aba pai" : "Detach from Parent Tab", false);
  const promote = liftItem("textfox-promote-tab", portuguese ? "Subir um nível" : "Move Up One Level", true);

  const attachMenu = document.createXULElement("menu");
  attachMenu.id = "textfox-attach-tab";
  attachMenu.hidden = true;
  attachMenu.setAttribute("label", portuguese ? "Tornar filha de" : "Make Child of");
  const attachPopup = document.createXULElement("menupopup");
  attachMenu.append(attachPopup);

  attachPopup.addEventListener("popupshowing", event => {
    if (event.target !== attachPopup) return;
    const parents = getParentChoices();
    const child = parents.length && window.TreeTabsDnD._getLogicalTab(window.TabContextMenu.contextTab);
    attachPopup.replaceChildren(...parents.map(parent => {
      const item = document.createXULElement("menuitem");
      const title = parent.label;
      item.setAttribute("label", title.length > 80 ? title.slice(0, 79) + "…" : title);
      item.setAttribute("tooltiptext", title);
      item.addEventListener("command", () => {
        const drag = window.TreeTabsDnD;
        if (!getParentChoices().includes(parent) ||
            drag._getLogicalTab(window.TabContextMenu.contextTab) !== child) return;
        if (browser.TreeTabsService.attachTab(child, parent)) drag._syncSubtreeStripPosition(child);
      });
      return item;
    }));
  });
  attachPopup.addEventListener("popuphidden", event => {
    if (event.target === attachPopup) attachPopup.replaceChildren();
  });

  function getContextTreeRoot() {
    const context = window.TabContextMenu;
    const tab = context?.contextTab;
    const drag = window.TreeTabsDnD;
    if (!persistColors || !tab?.visible || tab.closing || tab.pinned || context.multiselected ||
        !supports("colors", drag, browser.TreeTabsService) || !drag._isEnabled(tabs)) return null;

    const tree = browser.TreeTabsService;
    const node = drag._getLogicalTab(tab);
    if (!node) return null;
    const root = tree.getAncestors(node).at(-1) ?? node;
    return tree.getChildren(root).length ? root : null;
  }

  const colorMenu = document.createXULElement("menu");
  colorMenu.id = "textfox-tree-color-menu";
  colorMenu.hidden = true;
  colorMenu.setAttribute("label", portuguese ? "Cor da árvore" : "Tree Color");
  const colorPopup = document.createXULElement("menupopup");
  colorMenu.append(colorPopup);

  const colorItems = [...palette, ["", portuguese ? "Automática" : "Automatic"]]
    .map(([color, label]) => {
      const item = document.createXULElement("menuitem");
      item.setAttribute("type", "radio");
      item.setAttribute("name", "textfox-tree-color");
      item.setAttribute("label", label);
      item.setAttribute("value", color);
      if (color) item.setAttribute("textfox-tree-color", color);
      item.addEventListener("command", () => {
        const root = getContextTreeRoot();
        if (!root) return;
        if (color) SessionStore.setCustomTabValue(root, treeColorKey, color);
        else SessionStore.deleteCustomTabValue(root, treeColorKey);
        scheduleTreePaint();
      });
      colorPopup.append(item);
      return item;
    });
  colorPopup.addEventListener("popupshowing", event => {
    if (event.target !== colorPopup) return;
    const root = getContextTreeRoot();
    const color = root ? getSavedTreeColor(root) : "";
    for (const item of colorItems) item.checked = item.getAttribute("value") === color;
  });
  const firstSeparator = document.createXULElement("menuseparator");
  const lastSeparator = document.createXULElement("menuseparator");
  const section = [firstSeparator, attachMenu, detach, promote, colorMenu, lastSeparator];
  for (const entry of section) entry.hidden = true;
  moveMenu.after(...section);

  contextMenu.addEventListener("popupshowing", event => {
    if (event.target !== contextMenu) return;
    const context = window.TabContextMenu;
    const tab = context?.contextTab;
    const available = Boolean(tab?.visible && !tab.closing && !context.multiselected);
    const grid = tab?.pinned && tabs.isContainerVerticalPinnedGrid?.(tab);
    const wording = tabs.verticalMode && !grid ? labels.vertical : labels.ordered;
    for (const { item, index, direction } of items) {
      item.hidden = !available;
      item.setAttribute("label", wording[index]);
      item.disabled = !getContextMove(direction);
    }
    attachMenu.disabled = !available || !getParentChoices().length;
    attachMenu.hidden = attachMenu.disabled;
    detach.hidden = promote.hidden = !contextBranch();
    colorMenu.hidden = !available || !getContextTreeRoot();
    firstSeparator.hidden = lastSeparator.hidden = attachMenu.hidden && detach.hidden && colorMenu.hidden;
  }, { signal });

  // Sine keeps only one unload callback per script and window.
  function cleanup() {
    controller.abort();
    treeObserver.disconnect();
    window.cancelAnimationFrame(treeFrame);
    tabs.removeAttribute("textfox-tree-disclosure");
    for (const tab of paintedTreeRows.keys()) clearTreePaint(tab);
    paintedTreeRows.clear();
    changedTabs.clear();
    treeColorsByRoot = null;
    for (const { item, method, nativeMove, moveSelected } of items) {
      if (moveSelected && browser[method] === moveSelected) browser[method] = nativeMove;
      item.remove();
    }
    for (const entry of section) entry.remove();
  }
  window.addUnloadListener?.(cleanup);
  window.addEventListener("unload", cleanup, { once: true, signal });
})();
