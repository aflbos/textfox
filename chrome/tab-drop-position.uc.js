(() => {
  "use strict";

  const treeDragMethods = [
    "getAttachTarget", "_placementBetween", "_isEnabled", "_getLogicalTab",
    "_isDropIntoPinnedArea", "_previewDropPlacement", "_dropElementContainsAnyTab",
  ];
  const treeMethods = [
    "getParent", "getChildren", "getAncestors", "getDescendants",
    "_getStateForTab", "_wouldExceedMaxDepth",
  ];
  function missingDropMethods(drag, tree) {
    return treeDragMethods.filter(key => typeof drag?.[key] !== "function")
      .concat(treeMethods.filter(key => typeof tree?.[key] !== "function"));
  }

  function blockPlacement(sourceIndex, first, last, group) {
    const before = sourceIndex > last.elementIndex;
    const edge = before ? first : last;
    return { before, edge, target: group ?? edge };
  }

  function gridOffset(index, reference, columns, movingTabs) {
    if (!Number.isInteger(index) || !Number.isInteger(reference) ||
        !Number.isInteger(columns) || columns < 1 || !Array.isArray(movingTabs)) return null;
    // Native indices include the moving tabs. The destination grid does not.
    const slot = index - movingTabs.filter(tab => tab.elementIndex < index).length;
    if (slot < 0) return null;
    return {
      column: slot % columns - reference % columns,
      row: Math.floor(slot / columns) - Math.floor(reference / columns),
      rowBreak: slot > 0 && slot % columns === 0,
    };
  }

  // Geometry uses viewport coordinates. No browser services or DOM reads here.
  function lineMask(bounds, vertical, edge, start, end) {
    const nearEdge = vertical ? bounds.top : bounds.left;
    const farEdge = vertical ? bounds.bottom : bounds.right;
    const coverStart = Math.max(start, vertical ? bounds.left : bounds.top);
    const coverEnd = Math.min(end, vertical ? bounds.right : bounds.bottom);
    if (edge + 1.5 <= nearEdge || edge - 1.5 >= farEdge || coverEnd <= coverStart) {
      return "none";
    }

    // The native tab may be in a different stacking context. Cut the line
    // out behind its painted frame so it remains visible in the gutters.
    const from = `${coverStart - start}px`;
    const to = `${coverEnd - start}px`;
    const direction = vertical ? "to right" : "to bottom";
    return `linear-gradient(${direction}, currentColor ${from}, transparent ${from} ${to}, currentColor ${to})`;
  }

  function slotBounds(item, transform, offset, rtl) {
    const left = item.left - transform.m41 + offset.column * item.width * (rtl ? -1 : 1);
    const top = item.top - transform.m42 + offset.row * item.height;
    return { left, top, right: left + item.width, bottom: top + item.height };
  }

  function indicatorLine(destination, viewport, vertical, rtl, before, rowBreak) {
    const drawBefore = vertical ? before : before !== rtl;
    const targetEdge = vertical
      ? (drawBefore ? destination.top : destination.bottom)
      : (drawBefore ? destination.left : destination.right);
    const span = rowBreak ? viewport : destination;
    const start = vertical ? Math.max(span.left, viewport.left) : Math.max(span.top, viewport.top);
    const end = vertical ? Math.min(span.right, viewport.right) : Math.min(span.bottom, viewport.bottom);
    const axisStart = vertical ? viewport.top : viewport.left;
    const axisEnd = vertical ? viewport.bottom : viewport.right;
    if (end <= start || axisEnd <= axisStart) return null;

    const edge = Math.max(axisStart, Math.min(targetEdge, axisEnd));
    return { start, end, edge };
  }

  if (typeof window === "undefined") {
    module.exports = { missingDropMethods, blockPlacement, gridOffset, indicatorLine, lineMask, slotBounds };
    return;
  }

  const tabs = window.gBrowser?.tabContainer;
  if (!tabs || document.getElementById("textfox-tab-drop-position")) {
    return;
  }

  const indicator = document.createElementNS("http://www.w3.org/1999/xhtml", "div");
  indicator.id = "textfox-tab-drop-position";
  indicator.setAttribute("aria-hidden", "true");
  indicator.hidden = true;
  document.body.append(indicator);

  const controller = new AbortController();
  const { signal } = controller;
  const tabType = "application/x-moz-tabbrowser-tab";
  let update = 0;

  function hide() {
    window.cancelAnimationFrame(update);
    indicator.hidden = true;
    tabs.removeAttribute("textfox-drop-between");
  }

  const dragAndDrop = tabs.tabDragAndDrop;
  const updateTabStyles = dragAndDrop?._updateTabStylesOnDrag;
  const animateTabMove = dragAndDrop?._animateTabMove;
  let treeDnD, nativeAttachTarget, nativePlacementBetween;
  const centeredDrags = new WeakSet();
  const rootPlacements = new WeakSet();
  const rejectedDrops = new WeakSet();
  const blockDrops = new WeakMap();
  const branchOrigins = new WeakMap();
  let movingBranch;

  function isLocalMove(container, event, dragged) {
    return container === tabs && dragged?.container === tabs && !dragged.multiselected &&
      !dragged._dragData?.fromTabList && typeof dragAndDrop?.getDropEffectForTabDrag === "function" &&
      dragAndDrop.getDropEffectForTabDrag(event) === "move";
  }

  function isTreeAttachmentMove(container, event, dragged) {
    return typeof nativeAttachTarget === "function" && treeDnD._isEnabled?.(tabs) &&
      dragged?.matches(".tabbrowser-tab") && !dragged.pinned && !dragged.closing &&
      dragged._dragData && isLocalMove(container, event, dragged);
  }

  function getShiftDraggedTab(event) {
    const transfer = event.dataTransfer;
    if (!event.shiftKey || !transfer?.mozItemCount || transfer.mozTypesAt(0)[0] !== tabType) {
      return null;
    }
    const dragged = transfer.mozGetDataAt(tabType, 0);
    if (!isTreeAttachmentMove(tabs, event, dragged)) return null;
    return treeDnD._isDropIntoPinnedArea?.(tabs, event) ? null : dragged;
  }

  function getAttachTarget(container, event, dragged, ...args) {
    const target = nativeAttachTarget.call(this, container, event, dragged, ...args);
    if (!target || !isTreeAttachmentMove(container, event, dragged)) return target;
    if (!event.shiftKey) return null;

    const child = this._getLogicalTab(dragged);
    if (!child) return target;
    const service = window.gBrowser.TreeTabsService;
    const state = service._getStateForTab?.(child)?.state;
    return child.group === target.group && service.getParent(child) !== target &&
      !(state && service._wouldExceedMaxDepth?.(state, target, child)) ? target : null;
  }

  function isAltDetach(event, dragged) {
    return event.altKey && !event.shiftKey && !event.ctrlKey && !event.metaKey &&
      isTreeAttachmentMove(tabs, event, dragged) &&
      typeof treeDnD._applyPlacement === "function" &&
      typeof treeDnD._syncSubtreeStripPosition === "function" &&
      typeof dragAndDrop.finishAnimateTabMove === "function" &&
      Boolean(window.gBrowser.TreeTabsService.getParent(treeDnD._getLogicalTab(dragged)));
  }

  function placementBetween(service, previous, next, dragged, event, movingSet) {
    const local = event && isLocalMove(tabs, event, dragged);
    if (event?.shiftKey && isTreeAttachmentMove(tabs, event, dragged)) return null;
    const placement = nativePlacementBetween.call(this, service, previous, next, dragged, event, movingSet);
    if (!local || !placement?.parent ||
        (service.getParent(this._getLogicalTab(dragged)) && !isAltDetach(event, dragged))) {
      return placement;
    }

    // An insertion line inside another subtree must not change the parent.
    const root = service.getAncestors(previous).at(-1) ?? previous;
    const replacement = { parent: null, insertAfter: root };
    rootPlacements.add(replacement);
    return replacement;
  }

  function restoreTreeHandlers() {
    if (treeDnD?.getAttachTarget === getAttachTarget) treeDnD.getAttachTarget = nativeAttachTarget;
    if (treeDnD?._placementBetween === placementBetween) treeDnD._placementBetween = nativePlacementBetween;
    treeDnD = nativeAttachTarget = nativePlacementBetween = undefined;
  }

  let warned = false;
  function installTreeHandlers() {
    const current = window.TreeTabsDnD;
    if (signal.aborted) return;
    if (treeDnD && treeDnD !== current) restoreTreeHandlers();
    const missing = missingDropMethods(current, window.gBrowser.TreeTabsService);
    if (typeof dragAndDrop?.getDropEffectForTabDrag !== "function") missing.push("getDropEffectForTabDrag");
    if (missing.length) {
      restoreTreeHandlers();
      if (!warned && current && Services.prefs.getBoolPref("textfox.diagnostics", false)) {
        Services.console.logStringMessage("[Textfox] Tree drop missing " + missing.join(", ") +
          ". Using native drag handlers.");
        warned = true;
      }
      return;
    }
    treeDnD = current;
    if (current.getAttachTarget !== getAttachTarget) {
      nativeAttachTarget = current.getAttachTarget;
      current.getAttachTarget = getAttachTarget;
    }
    if (current._placementBetween !== placementBetween) {
      nativePlacementBetween = current._placementBetween;
      current._placementBetween = placementBetween;
    }
  }
  installTreeHandlers();
  window.delayedStartupPromise?.then(installTreeHandlers);
  tabs.addEventListener("dragstart", installTreeHandlers, { capture: true, signal });

  function centerDraggedTab(dragged, dropEffect) {
    const data = dragged._dragData;
    const firstMove = dropEffect === "move" && data && !centeredDrags.has(data) &&
      dragged.classList.contains("tabbrowser-tab");
    if (firstMove && !dragged.multiselected && dragged.hasAttribute("data-tree-has-children") &&
        treeDnD?._isEnabled?.(tabs)) {
      const rows = treeBranchItems(treeDnD._getLogicalTab(dragged)).filter(row => row !== dragged);
      if (rows.length) {
        const parent = dragged.getBoundingClientRect();
        const offsets = new Map(rows.map(row => [row, row.getBoundingClientRect().top - parent.top]));
        const height = rows.at(-1).getBoundingClientRect().bottom - parent.bottom;
        branchOrigins.set(data, { rows, offsets, height, dragged });
      }
    }
    const result = updateTabStyles.call(this, dragged, dropEffect);
    if (firstMove && dragged.hasAttribute("dragtarget")) {
      // Gecko positions the dragged tab absolutely before translating it.
      // Read its center after that layout change and keep detachment offsets.
      const rect = dragged.getBoundingClientRect();
      data.screenX = dragged.screenX + rect.width / 2;
      data.screenY = dragged.screenY + rect.height / 2;
      centeredDrags.add(data);
    }
    return result;
  }

  if (typeof updateTabStyles === "function") {
    dragAndDrop._updateTabStylesOnDrag = centerDraggedTab;
  }

  function treeBranchItems(root) {
    const service = window.gBrowser.TreeTabsService;
    const branch = new Set([root, ...service.getDescendants(root)].map(tab => tab.splitview || tab));
    return tabs.dragAndDropElements?.filter(item => branch.has(item)) ?? [];
  }

  function restoreBranchTranslations(branch) {
    for (const [row, translate] of branch.translations) row.style.translate = translate;
    branch.translations.clear();
  }

  function clearMovingBranch() {
    if (!movingBranch) return;
    restoreBranchTranslations(movingBranch);
    for (const row of movingBranch.rows) row.removeAttribute("textfox-dragged-branch");
    delete movingBranch.data.animLastScreenPos;
    movingBranch = null;
  }

  function prepareMovingBranch(event, dragged, data) {
    const origin = branchOrigins.get(data);
    const eligible = origin && typeof data.movingTabsSet?.[Symbol.iterator] === "function" &&
      !event.shiftKey && !event.ctrlKey && (!event.altKey || isAltDetach(event, dragged)) &&
      isTreeAttachmentMove(tabs, event, dragged) &&
      !treeDnD._isDropIntoPinnedArea?.(tabs, event);
    if (!eligible || movingBranch?.data !== data) clearMovingBranch();
    if (!eligible || movingBranch) return movingBranch;

    for (const row of origin.rows) {
      row.style.transform = "";
      row.setAttribute("textfox-dragged-branch", "");
    }
    delete data.animLastScreenPos;
    movingBranch = { ...origin, data, translations: new Map(),
      excluded: new Set([...data.movingTabsSet, ...origin.rows]) };
    return movingBranch;
  }

  function paintMovingBranch(branch) {
    const translateRow = (row, offset) => {
      branch.translations.set(row, row.style.translate);
      row.style.translate = `0 ${offset}px`;
    };
    const parentTop = branch.dragged.getBoundingClientRect().top;
    const offsets = branch.rows.map(row => parentTop + branch.offsets.get(row) - row.getBoundingClientRect().top);
    branch.rows.forEach((row, index) => translateRow(row, offsets[index]));

    // Native animation opens a one-tab gap. Shift the same rows by the remaining branch height.
    for (const item of tabs.dragAndDropElements) {
      if (branch.excluded.has(item) || item.pinned) continue;
      const row = item.closest(".tab-group-label-container") ?? item;
      const transform = row.style.transform;
      if (transform.startsWith("translateY(")) {
        translateRow(row, transform.startsWith("translateY(-") ? -branch.height : branch.height);
      }
    }
  }

  function getDropBlock(dragged, target) {
    const browser = window.gBrowser;
    if (typeof browser.isTabGroup !== "function" || typeof browser.isTabGroupLabel !== "function" ||
        !tabs.dragAndDropElements) return null;
    const group = browser.isTabGroup(target) ? target : target.group;
    const elements = tabs.dragAndDropElements;
    if (group && group !== dragged.group) {
      return { group, items: elements.filter(item => item.group === group) };
    }
    if (!treeDnD?._isEnabled?.(tabs) || browser.isTabGroupLabel(target)) return null;
    const service = browser.TreeTabsService;
    const tab = treeDnD._getLogicalTab(target);
    if (!tab?.matches(".tabbrowser-tab")) return null;
    const root = service.getAncestors(tab).at(-1) ?? tab;
    const source = treeDnD._getLogicalTab(dragged);
    if (!root.hasAttribute("data-tree-has-children") ||
        source === root || service.getAncestors(source).includes(root)) return null;
    const items = treeBranchItems(root);
    return items.length > 1 ? { items } : null;
  }

  function keepDropBlocksTogether(event) {
    const dragged = event.dataTransfer.mozGetDataAt(tabType, 0);
    const data = dragged?._dragData;
    const previous = blockDrops.get(data);
    if (previous) {
      // Gecko uses the original index and target to compute its next animation frame.
      Object.assign(data, previous.nativeDrop);
      for (const [row, transform] of previous.transforms) row.style.transform = transform;
      blockDrops.delete(data);
      if (event.shiftKey) delete data.animLastScreenPos;
    }

    const branch = prepareMovingBranch(event, dragged, data);
    let result;
    if (branch) {
      restoreBranchTranslations(branch);
      const nativeMovingSet = data.movingTabsSet;
      // Keep descendants at their original layout positions while excluding them as drop targets.
      data.movingTabsSet = branch.excluded;
      try {
        result = animateTabMove.call(this, event);
      } finally {
        data.movingTabsSet = nativeMovingSet;
      }
    } else {
      result = animateTabMove.call(this, event);
    }

    snapDropBlock.call(this, event, dragged, data);
    if (branch) paintMovingBranch(branch);
    return result;
  }

  function snapDropBlock(event, dragged, data) {
    if (event.shiftKey || !data?.dropElement || !dragged.matches(".tabbrowser-tab") ||
        dragged.pinned || tabs.pinnedTabsContainer?.contains(event.target) ||
        !isLocalMove(tabs, event, dragged)) return;

    const block = getDropBlock(dragged, data.dropElement);
    if (!block?.items.length) return;
    const first = block.items[0];
    const last = block.items.at(-1);
    const { before, edge, target } = blockPlacement(dragged.elementIndex, first, last, block.group);
    const vertical = tabs.verticalMode;
    const size = vertical ? data.tabHeight : data.tabWidth;
    const direction = this._rtlMode ? -1 : 1;
    const shift = `${vertical ? "translateY" : "translateX"}(${size * direction * (before ? 1 : -1)}px)`;
    const transforms = new Map();
    for (const item of block.items) {
      const row = item.closest(".tab-group-label-container") ?? item;
      transforms.set(row, row.style.transform);
      row.style.transform = shift;
    }

    const nativeDrop = { dropElement: data.dropElement, dropBefore: data.dropBefore };
    data.dropElement = target;
    data.dropBefore = before;
    blockDrops.set(data, {
      nativeDrop,
      transforms,
      position: { target: edge.closest(".tab-group-label-container") ?? edge, before },
    });
    this._clearDragOverGroupingTimer?.();
    delete data.shouldDropIntoCollapsedTabGroup;
    tabs.removeAttribute("movingtab-addToGroup");
  }

  if (typeof animateTabMove === "function") dragAndDrop._animateTabMove = keepDropBlocksTogether;

  function getPinnedSlot(data, target, item, rtl) {
    const index = data.animDropElementIndex;
    const columns = dragAndDrop?._maxTabsPerRow;
    const reference = target.currentIndex ?? target.elementIndex;
    const offset = gridOffset(index, reference, columns, data.movingTabs);
    if (!offset) return null;
    const transform = new DOMMatrixReadOnly(getComputedStyle(target).transform);
    return { rect: slotBounds(item, transform, offset, rtl), rowBreak: offset.rowBreak };
  }

  function showPosition(dragged, position) {
    const data = dragged._dragData;
    const target = position?.target ?? data?.dropElement;
    if (!target?.isConnected || (!position && typeof data.dropBefore !== "boolean")) {
      return false;
    }

    const item = target.getBoundingClientRect();
    if (!item.width || !item.height) {
      return false;
    }

    const grid = tabs.isContainerVerticalPinnedGrid?.(dragged);
    const rtl = getComputedStyle(tabs).direction === "rtl";
    const slot = grid ? getPinnedSlot(data, target, item, rtl) : null;
    const vertical = tabs.verticalMode && (!grid || slot?.rowBreak);
    const viewport = (dragged.pinned
      ? tabs.pinnedTabsContainer?.getBoundingClientRect()
      : tabs.arrowScrollbox?.scrollClientRect) ?? tabs.getBoundingClientRect();
    const destination = slot?.rect ?? item;
    const before = position?.before ?? (Boolean(slot) || data.dropBefore);
    const line = indicatorLine(destination, viewport, vertical, rtl, before, slot?.rowBreak);
    if (!line) return false;
    const { start, end, edge } = line;
    const frame = dragged.querySelector(":scope > .tab-stack > .tab-background") ?? dragged;
    const mask = lineMask(frame.getBoundingClientRect(), vertical, edge, start, end);
    indicator.dataset.axis = vertical ? "vertical" : "horizontal";
    indicator.style.left = `${vertical ? start : edge}px`;
    indicator.style.top = `${vertical ? edge : start}px`;
    indicator.style.setProperty("--textfox-drop-span", `${end - start}px`);
    indicator.style.maskImage = mask;
    return true;
  }

  function followPosition(dragged, position) {
    if (!tabs.hasAttribute("movingtab")) {
      hide();
      return;
    }
    const visible = showPosition(dragged, position);
    indicator.hidden = !visible;
    tabs.toggleAttribute("textfox-drop-between", visible);
    update = window.requestAnimationFrame(() => followPosition(dragged, position));
  }

  tabs.addEventListener("dragover", event => {
    // Use the index computed by the browser after its own dragover handler,
    // and keep the native indicator for copies, links and cross-window drops.
    hide();
    if (event.ctrlKey) clearMovingBranch();
    if (getShiftDraggedTab(event)) return;
    const transfer = event.dataTransfer;
    const dragged = transfer?.mozItemCount ? transfer.mozGetDataAt(tabType, 0) : null;
    if (!event.defaultPrevented || dragged?.ownerDocument !== document ||
        !tabs.tabDragAndDrop?._tabDropIndicator?.hidden || dragged._dragData?.fromTabList) {
      return;
    }
    let position = blockDrops.get(dragged._dragData)?.position;
    if (!position && treeDnD?._isEnabled?.(tabs) && !dragged.pinned && isLocalMove(tabs, event, dragged)) {
      const placement = treeDnD._previewDropPlacement?.(event, dragged);
      if (rootPlacements.has(placement) && typeof treeDnD._getMovingSet === "function" &&
          typeof treeDnD._isPlacementCandidate === "function") {
        const service = window.gBrowser.TreeTabsService;
        const moving = treeDnD._getMovingSet(treeDnD._getLogicalTab(dragged));
        const target = service.getDescendants(placement.insertAfter).findLast(
          tab => treeDnD._isPlacementCandidate(tab, moving)
        ) ?? placement.insertAfter;
        position = { target, before: false };
      }
    }
    update = window.requestAnimationFrame(() => followPosition(dragged, position));
  }, { signal });

  tabs.addEventListener("dragleave", event => {
    if (!tabs.contains(event.relatedTarget)) {
      hide();
      clearMovingBranch();
    }
  }, { signal });
  window.addEventListener("dragend", event => {
    hide();
    clearMovingBranch();
    const transfer = event.dataTransfer;
    const dragged = transfer?.mozItemCount ? transfer.mozGetDataAt(tabType, 0) : null;
    // Suppress detachment only for a local drop this handler actually rejected.
    if (rejectedDrops.delete(dragged?._dragData) && transfer.dropEffect === "none") {
      transfer.dropEffect = "move";
    }
  }, { capture: true, signal });
  function wouldChangeParent(event, dragged) {
    if (!treeDnD?._isEnabled?.(tabs) || dragged?.container !== tabs || dragged.pinned ||
        !dragged._dragData || dragAndDrop.getDropEffectForTabDrag(event) !== "move") return false;
    const node = treeDnD._getLogicalTab(dragged);
    if (!node?.matches(".tabbrowser-tab")) return false;
    const service = window.gBrowser.TreeTabsService;
    const hasFamily = tab => service.getParent(tab) || service.getChildren(tab).length;
    if (dragged.multiselected) {
      // Waterfox rebuilds multiselected relationships from the final flat order.
      return window.gBrowser.selectedTabs.some(hasFamily) ||
        Boolean(treeDnD._previewDropPlacement(event, dragged)?.parent);
    }
    if (treeDnD._isDropIntoPinnedArea(tabs, event)) return Boolean(hasFamily(node));
    if ((event.altKey || event.ctrlKey) && hasFamily(node)) return true;

    // Waterfox detaches children during prepareDrop if its target is inside the moving branch.
    const target = dragged._dragData.dropElement;
    if (target && treeDnD._dropElementContainsAnyTab(target, [node, ...service.getDescendants(node)])) {
      return true;
    }
    return treeDnD._previewDropPlacement(event, dragged)?.parent !== service.getParent(node);
  }

  function detachAtGap(event, dragged) {
    // Waterfox's native Alt prepareDrop leaves children behind. Apply the
    // root gap directly, then move the entire subtree in the physical strip.
    if (treeDnD._isDropIntoPinnedArea(tabs, event)) return;
    const node = treeDnD._getLogicalTab(dragged);
    const tree = window.gBrowser.TreeTabsService;
    const target = dragged._dragData.dropElement;
    if (target && treeDnD._dropElementContainsAnyTab(target, [node, ...tree.getDescendants(node)])) return;
    const gap = treeDnD._previewDropPlacement(event, dragged);
    if (!gap || gap.parent || (gap.insertAfter?.group ?? null) !== (node.group ?? null)) return;
    dragAndDrop.finishAnimateTabMove();
    if (treeDnD._applyPlacement(node, gap)) treeDnD._syncSubtreeStripPosition(node);
  }

  window.addEventListener("drop", event => {
    hide();
    clearMovingBranch();
    if (!tabs.contains(event.target)) return;
    const transfer = event.dataTransfer;
    if (!transfer?.mozItemCount || transfer.mozTypesAt(0)[0] !== tabType) return;
    const dragged = transfer.mozGetDataAt(tabType, 0);
    const detach = isAltDetach(event, dragged);
    if (event.shiftKey) {
      if (!getShiftDraggedTab(event) || (!event.altKey && treeDnD.getAttachTarget(tabs, event, dragged))) return;
    } else if (!detach && !wouldChangeParent(event, dragged)) return;

    rejectedDrops.add(dragged._dragData);
    event.preventDefault();
    event.stopImmediatePropagation();
    event.dataTransfer.dropEffect = "move";
    if (detach) detachAtGap(event, dragged);
  }, { capture: true, signal });
  window.addEventListener("blur", () => {
    hide();
    clearMovingBranch();
  }, { signal });
  function cleanup() {
    if (signal.aborted) return;
    hide();
    clearMovingBranch();
    controller.abort();
    indicator.remove();
    if (dragAndDrop?._updateTabStylesOnDrag === centerDraggedTab) {
      dragAndDrop._updateTabStylesOnDrag = updateTabStyles;
    }
    if (dragAndDrop?._animateTabMove === keepDropBlocksTogether) {
      dragAndDrop._animateTabMove = animateTabMove;
    }
    restoreTreeHandlers();
  }
  window.addUnloadListener?.(cleanup);
  window.addEventListener("unload", cleanup, { once: true, signal });
})();
