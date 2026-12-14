import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";

const read = path => readFileSync(new URL("../" + path, import.meta.url), "utf8");
const manifest = JSON.parse(read("theme.json"));
const controls = JSON.parse(read(manifest.preferences)).filter(entry => entry.property);
const css = new Map();

function imports(path, stack = []) {
  assert.ok(!stack.includes(path), "circular CSS import: " + [...stack, path].join(" -> "));
  const source = read(path);
  css.set(path, source);
  const files = [...source.matchAll(/@import\s+url\("([^"]+)"\);/g)].map(match => match[1]);
  for (const file of files) imports(path.slice(0, path.lastIndexOf("/") + 1) + file, [...stack, path]);
  return files;
}

const chrome = imports(manifest.style.chrome);
const content = imports(manifest.style.content);
const styles = [...css.values()].join("\n");
const matches = (source, pattern) => new Set([...source.matchAll(pattern)].map(match => match[1]));

test("installer inventory covers CSS imports, local icons and Sine scripts", () => {
  const [count, ...files] = read("chrome/required-files.txt").trimEnd().split(/\r?\n/);
  const required = new Set(files);
  assert.equal(count, String(required.size));
  assert.equal(required.size, files.length);
  for (const file of files) {
    assert.match(file, /^(?:(?:icons|content)\/)?[A-Za-z0-9_-][A-Za-z0-9_.-]*$/);
    assert.ok(read("chrome/" + file).length, file);
  }
  for (const path of css.keys()) assert.ok(required.has(path.slice("chrome/".length)), path);
  for (const path of matches(styles, /url\("\.\/(icons\/[^"]+)"\)/g)) assert.ok(required.has(path), path);
  for (const path of Object.keys(manifest.scripts.chrome)) assert.ok(required.has(path), path);
});

test("entry points preserve override order and optional preset isolation", () => {
  assert.deepEqual(chrome.slice(-3), ["defaults.css", "sine.css", "config.css"]);
  assert.deepEqual(content.slice(-2), ["defaults.css", "content-config.css"]);
  assert.ok(!content.includes("config.css"));
  assert.doesNotMatch(css.get("chrome/content-config.css"), /@import/);
  assert.match(css.get("chrome/content-config.css"), /@-moz-document url-prefix\("about:"\)/);
  assert.ok(!chrome.includes("preset.css") && !content.includes("preset.css"));
  assert.match(css.get("chrome/preset.css"), /@-moz-document url-prefix\("chrome:"\)/);
  assert.doesNotMatch(css.get("chrome/config.css"), /!important/);
});

test("Sine exposes exactly the shipped chrome scripts in the browser window", () => {
  const scripts = readdirSync(new URL("../chrome/", import.meta.url)).filter(file => file.endsWith(".uc.js"));
  assert.deepEqual(Object.keys(manifest.scripts.chrome).sort(), scripts.sort());
  for (const file of scripts) {
    assert.deepEqual(manifest.scripts.chrome[file].include, ["chrome://browser/content/browser.xhtml"]);
  }
});

test("Sine properties, types, defaults and choices match the CSS queries", () => {
  const queries = new Map();
  for (const [, name, value] of styles.matchAll(/-moz-pref\("(textfox\.sine\.[^"]+)"(?:,\s*"([^"]+)")?\)/g)) {
    if (!queries.has(name)) queries.set(name, new Set());
    queries.get(name).add(value);
  }
  assert.equal(controls.length, queries.size);
  assert.deepEqual(new Set(controls.map(item => item.property)), new Set(queries.keys()));
  for (const { property, type, defaultValue, options } of controls) {
    if (type === "checkbox") {
      assert.equal(defaultValue, false, property);
      assert.deepEqual(queries.get(property), new Set([undefined]), property);
    } else {
      assert.equal(type, "dropdown", property);
      const values = new Set(options.map(option => option.value));
      assert.equal(values.size, options.length, property);
      assert.ok(values.delete(defaultValue), property);
      assert.deepEqual(queries.get(property), values, property);
    }
  }
});

test("every public CSS variable has a default, a consumer and a Nix binding", () => {
  const vars = /(--tf-[\w-]+)\s*:/g;
  const defaults = matches(css.get("chrome/defaults.css"), vars);
  assert.deepEqual(matches(styles, vars), defaults);
  assert.deepEqual(matches(styles, /var\((--tf-[\w-]+)/g), defaults);
  const nix = read("nix/modules/options.nix");
  const areas = matches(nix.match(/colorAreas\s*=\s*\[([^\]]+)\]/)[1], /"([\w-]+)"/g);
  const generated = nix.slice(nix.indexOf("configCss = mkOption"));
  const names = matches(generated, vars);
  for (const area of areas) {
    for (const name of matches(generated.replaceAll("${area}", area), vars)) names.add(name);
  }
  assert.deepEqual(names, defaults);
  assert.deepEqual(matches(styles, /-moz-pref\("(shyfox\.[^"]+)"/g),
    matches(nix, /"(shyfox\.[^"]+)"\s*=/g));
});

test("automation pins external actions and checks version tags", () => {
  const directory = new URL("../.github/workflows/", import.meta.url);
  for (const file of readdirSync(directory).filter(name => /\.ya?ml$/.test(name))) {
    const workflow = read(".github/workflows/" + file);
    for (const [, action] of workflow.matchAll(/\buses:\s+([^\s#]+)/g)) {
      if (!action.startsWith("./")) assert.match(action, /@[a-f0-9]{40}$/, file);
    }
    assert.match(workflow, /tags: \['v\*'\]/, file);
  }
  assert.match(manifest.version, /^\d+\.\d+\.\d+(?:-[\w.-]+)?$/);
});
