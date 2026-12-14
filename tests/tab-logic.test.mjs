import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";

const require = createRequire(import.meta.url);
const { buildTreeTracks, planMove, canMoveTree, canAttach } = require("../chrome/tab-move-menu.uc.js");
const { blockPlacement, gridOffset, supportsTreeDrop } = require("../chrome/tab-drop-position.uc.js");

test("tree guides join direct children and skip unrelated rows", () => {
  const rows = [
    { level: 0, ancestors: [] },
    { level: 1, parent: 0, ancestors: [0] },
    { level: 2, parent: 1, ancestors: [1, 0] },
    { level: 0, ancestors: [] },
    { level: 1, parent: 0, ancestors: [0] },
  ];
  const layout = buildTreeTracks(rows);
  assert.deepEqual(layout.map(row => row.tracks), [[2], [3, 2], [3, 1], [], [1]]);
  assert.deepEqual(layout.map(row => row.anchor), [0, 0, 1, null, 0]);
});

test("collapsed levels share a track and absent ancestors do not create phantom lines", () => {
  const layout = buildTreeTracks([
    { level: 2, ancestors: [undefined] },
    { level: 2, parent: 0, ancestors: [0] },
    { level: 2, parent: 1, ancestors: [1, 0] },
  ]);
  assert.deepEqual(layout.map(row => row.tracks[2]), [2, 3, 1]);
  assert.deepEqual(buildTreeTracks([]), []);
});

test("subtree movement stays within visible siblings in the same group", () => {
  const tab = { visible: true, group: "A" };
  const sibling = { ...tab };
  const peers = [tab, sibling];
  assert.deepEqual(planMove(peers, tab, 1, true), { kind: "subtree", element: tab, target: 1 });
  assert.equal(planMove(peers, tab, -1, true), null);
  for (const change of [{ pinned: true }, { closing: true }, { visible: false }, { group: "B" }]) {
    assert.equal(planMove([tab, { ...sibling, ...change }], tab, 1, true), null);
  }
});

test("flat moves reject foreign parents and preserve the chosen neighbor", () => {
  const tab = { parentNode: 1 };
  const other = { parentNode: 1 };
  assert.deepEqual(planMove([other, tab], tab, -1, false), { kind: "before", element: tab, neighbor: other });
  assert.equal(planMove([tab, { parentNode: 2 }], tab, 1, false), null);
  assert.equal(planMove([other], tab, 1, false), null);
});

test("dragging across a block keeps the native group target and the correct edge", () => {
  const first = { elementIndex: 2 }, last = { elementIndex: 4 }, group = {};
  assert.deepEqual(blockPlacement(5, first, last, group), { before: true, edge: first, target: group });
  assert.deepEqual(blockPlacement(1, first, last), { before: false, edge: last, target: last });
});

test("pinned grid offsets exclude moved tabs before computing the row break", () => {
  assert.deepEqual(gridOffset(4, 2, 3, [{ elementIndex: 0 }]), { column: -2, row: 1, rowBreak: true });
  assert.deepEqual(gridOffset(0, 3, 3, []), { column: 0, row: -1, rowBreak: false });
  assert.equal(gridOffset(1, 1, 0, []), null);
  assert.equal(gridOffset(1, 1, 3, undefined), null);
});

test("a missing Waterfox capability only disables dependent operations", () => {
  const methods = names => Object.fromEntries(names.split(" ").map(name => [name, () => {}]));
  const drag = methods("_isEnabled _getLogicalTab _syncSubtreeStripPosition getAttachTarget " +
    "_placementBetween _isDropIntoPinnedArea _previewDropPlacement _dropElementContainsAnyTab");
  const tree = methods("getParent getChildren getAncestors getRootTabs getDescendants moveTabSubtree " +
    "_getStateForTab _wouldExceedMaxDepth attachTab");
  for (const check of [canMoveTree, canAttach, supportsTreeDrop]) {
    assert.equal(check(drag, tree), true);
    assert.equal(check(null, tree), false);
    assert.equal(check(drag, null), false);
  }
  const move = "_isEnabled _getLogicalTab _syncSubtreeStripPosition ";
  const dependencies = new Map([
    [canMoveTree, move + "getParent getChildren getRootTabs moveTabSubtree"],
    [canAttach, move + "getParent getDescendants _getStateForTab _wouldExceedMaxDepth attachTab"],
    [supportsTreeDrop, "getAttachTarget _placementBetween _isEnabled _getLogicalTab _isDropIntoPinnedArea " +
      "_previewDropPlacement _dropElementContainsAnyTab getParent getChildren getAncestors getDescendants " +
      "_getStateForTab _wouldExceedMaxDepth"],
  ]);
  for (const object of [drag, tree]) {
    for (const name of Object.keys(object)) {
      const original = object[name];
      for (const value of [undefined, true]) {
        object[name] = value;
        for (const [check, names] of dependencies) {
          assert.equal(check(drag, tree), !names.split(" ").includes(name), check.name + " " + name);
        }
      }
      object[name] = original;
    }
  }
});
