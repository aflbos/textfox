"""Regression tests for the offline benchmark reader and release publisher."""

from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def module(path):
    spec = spec_from_file_location(Path(path).stem, ROOT / path)
    result = module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


summary = module("tests/benchmark-summary.py")
release = module("tools/release.py")


def invalid_packages(read):
    """Same broken release inputs for the builder and the consuming installers."""
    yield "bash", "user.js", b"// no active preferences"
    yield "sine", "preferences.json", b"[]"
    theme = json.loads(read("theme.json"))
    yield "sine", "theme.json", json.dumps({**theme, "id": ""}).encode()


class InventoryTests(unittest.TestCase):
    def test_semantic_contract(self):
        def read(name):
            return (ROOT / name).read_bytes()

        files = release.checkout_files()
        files[release.INVENTORY] = read("chrome/required-files.txt")
        for _, name, invalid in invalid_packages(read):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                release.distribution_contract(files, lambda key: invalid if key == name else read(key))

        for field, value in (("name", " "), ("version", None), ("scripts", {"chrome": []})):
            theme = {**json.loads(read("theme.json")), field: value}
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "theme.json"):
                release.distribution_contract(files, lambda key: json.dumps(theme).encode()
                                              if key == "theme.json" else read(key))

    def test_control_contract(self):
        files = release.checkout_files()
        items = json.loads((ROOT / "preferences.json").read_bytes())
        dropdown = next(item for item in items if item["type"] == "dropdown")
        checkbox = next(item for item in items if item["type"] == "checkbox")
        for item, changes in (
            (dropdown, {"label": " "}), (dropdown, {"defaultValue": "missing"}),
            (dropdown, {"options": dropdown["options"] * 2}), (dropdown, {"options": [None, None]}),
            (checkbox, {"defaultValue": 0}), (checkbox, {"type": "text"}),
            (checkbox, {"property": dropdown["property"]}), (checkbox, {"property": "textfox.sine.unknown"}),
        ):
            altered = [{**x, **changes} if x is item else x for x in items]
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "preferences.json"):
                release.validate_preferences(altered, files)

    def test_active_defaults(self):
        payload = (ROOT / "user.js").read_bytes()
        release.validate_user_js(payload.replace(b"\n", b"\r\n"))
        for bad in (b"/*\n" + payload + b"\n*/", payload.replace(b"true", b"false", 1),
                    payload + b'\nuser_pref("layout.css.has-selector.enabled", false);'):
            with self.assertRaisesRegex(ValueError, "user.js"):
                release.validate_user_js(bad)

    def test_checkout(self):
        files = release.checkout_files()
        listing = ROOT / "chrome" / release.INVENTORY
        self.assertFalse(listing.is_symlink())
        files[release.INVENTORY] = listing.read_bytes()
        release.distribution_contract(files, lambda name: (ROOT / name).read_bytes())

    def test_generated_contract(self):
        def read(name):
            return (ROOT / name).read_bytes()

        files = release.checkout_files()
        files["icons/added.svg"] = b"<svg/>"
        updates = release.generated_contract(files, read)
        listing = updates["chrome/required-files.txt"]
        self.assertIn(b"\nicons/added.svg\n", listing)
        self.assertEqual(set(updates), {"chrome/required-files.txt", *release.INSTALLERS})
        for path in release.INSTALLERS:
            self.assertNotEqual(read(path), updates[path])
            changed = {**updates, path: updates[path].replace(b"content|icons", b"content|other")}
            with self.assertRaisesRegex(ValueError, "path rule"):
                release.check_installers(listing, changed.__getitem__)
        self.assertEqual(updates, release.generated_contract(files, lambda n: updates.get(n, read(n))))
        for invalid in ("icons/ADDED.svg", "Required-files.txt", "../invalid", "nested/file"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                release.inventory([*files, invalid])
        with self.assertRaisesRegex(ValueError, "theme.json"):
            release.generated_contract({**files, "new.uc.js": b"test"}, read)

    def test_installers_pin_names_even_when_count_is_unchanged(self):
        listing = b"1\ntabs.css\n"
        scripts = release.pinned_installers(listing, lambda name: (ROOT / name).read_bytes())
        release.check_installers(listing.replace(b"\n", b"\r\n"), scripts.__getitem__)
        changed = b"1\nother.css\n"
        for name in scripts:
            mixed = release.pinned_installers(changed, scripts.__getitem__)
            mixed[name] = scripts[name]
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Stale digest"):
                release.check_installers(changed, mixed.__getitem__)

    def test_dependencies(self):
        files = dict.fromkeys(["content/test.css", "icons/test.svg", "script.uc.js"], b"test")
        files[release.INVENTORY] = release.inventory(files).encode()
        script = {"include": ["chrome://browser/content/browser.xhtml"]}
        theme = {"scripts": {"chrome": {"script.uc.js": script}},
                 "style": dict.fromkeys(["chrome", "content"], "chrome/content/test.css")}
        files["content/test.css"] = b"/* url(skip) */ url('../icons/test.svg#id') url(#mask) url(data:x)"
        release.validate_chrome(files, theme)
        for source in [b"@import 'new.css';", b'@import url("new.css");',
                       b"url( ../icons/new.svg )", b"URL('../icons/new.svg?v=2')"]:
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, "missing local dependency"):
                release.validate_chrome({**files, "content/test.css": source}, theme)
        with self.assertRaisesRegex(ValueError, "required-files"):
            release.validate_chrome({**files, "new.css": b"test"}, theme)
        with self.assertRaisesRegex(ValueError, "theme.json"):
            release.validate_chrome(files, {"scripts": {"chrome": {}}})
        script["include"] = ["other"]
        with self.assertRaisesRegex(ValueError, "theme.json"):
            release.validate_chrome(files, theme)


def reports():
    common = dict(schema=1, revision="a" * 40, build="20261205165715", version="153.9.0",
                  browser="Waterfox", system="Windows", arch="AMD64", run=None,
                  utc="2026-12-14T12:00:00+00:00")
    perf = dict(common, kind="performance", faviconScenarioMs=20, trees=[],
                drag=dict(dragMedianMs=2, dragP95Ms=3, dropVerifiedMs=15))
    for depth in (1, 11):
        for tabs in (100, 300, 500):
            for mode in ("native", "css", "scripts"):
                row = dict(depth=depth, tabs=tabs, mode=mode, mutationsPerPaint=0,
                           painted=tabs if mode == "scripts" else 0)
                metrics = ["toggle", "flush", "total"]
                if mode == "scripts":
                    metrics.extend(["guides", "stablePaint"])
                for metric in metrics:
                    row[metric] = dict(medianMs=1, p95Ms=2)
                perf["trees"].append(row)
    result = {"performance": perf}
    for name, windows in (("memory", 1), ("extended", 2)):
        result[name] = dict(common, kind="memory", windows=windows, tabsPerWindow=20 if windows == 1 else 100,
                            cycles=10, warmup=5, samples=[
                                dict(cycles=i * 10, resident=(100 - i) * 2**20, heap=20, children=30,
                                     seconds=i, childProcesses=1, live=dict(nodes=0, callbacks=0))
                                for i in (0, 1)],
                            deltaMiB=dict(resident=-1, heap=0, children=0),
                            slopeMiBPer100Cycles=dict(resident=-10, heap=0, children=0))
    return result


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def run_summary(self, data):
        for name, payload in data.items():
            (self.directory / (name + ".json")).write_text(json.dumps(payload), encoding="utf-8")
        summary.main(self.directory)

    def test_build_timestamp_boundary(self):
        for name in reports():
            data = reports()
            data[name]["utc"] = "2026-12-05T16:57:15+00:00"
            with redirect_stdout(io.StringIO()):
                self.run_summary(data)
            for stamp in ("2001-01-01T00:00:00+00:00", "2026-12-05T16:57:14+00:00"):
                data[name]["utc"] = stamp
                with self.subTest(name=name, stamp=stamp), redirect_stdout(io.StringIO()) as output, \
                        self.assertRaisesRegex(ValueError, name + ".utc"):
                    self.run_summary(data)
                self.assertFalse(output.getvalue())

    def test_total_encloses_each_timed_phase(self):
        for metric in ("toggle", "flush", "guides"):
            for field in ("medianMs", "p95Ms"):
                data = reports()
                row = data["performance"]["trees"][-1]
                row[metric][field] += 0.01
                with self.subTest(metric=metric, field=field), redirect_stdout(io.StringIO()) as output, \
                        self.assertRaisesRegex(ValueError, f"total.{field} .*{metric}"):
                    self.run_summary(data)
                self.assertFalse(output.getvalue())

        # Quantiles are not additive and stablePaint is a separate measurement.
        row[metric][field] = 2.0001
        row["stablePaint"] = dict(medianMs=50, p95Ms=100)
        with redirect_stdout(io.StringIO()):
            self.run_summary(data)

    def test_signed_changes_are_valid(self):
        with redirect_stdout(io.StringIO()) as output:
            self.run_summary(reports())
        self.assertIn("|2|10|-1|", output.getvalue())

    def test_provenance_and_current_schema(self):
        data = reports()
        for report in data.values():
            report.update(schema=2, methodology="waterfox-v1", origin="github-actions", run="123", attempt="2")
        perf = data["performance"]
        perf["warmup"] = dict(pairs=3, stablePaints=5)
        for row in perf["trees"]:
            row["setupSeconds"] = 0.5
        with redirect_stdout(io.StringIO()):
            self.run_summary(data)
            summary.main(self.directory, expected={"revision": "a" * 40, "run": "123", "attempt": "2"})
        for key, value in (("revision", "b" * 40), ("run", "456"), ("attempt", "3"),
                           ("schema", 1), ("build", "20261205165716")):
            with self.subTest(key=key), redirect_stdout(io.StringIO()) as output, self.assertRaisesRegex(
                    ValueError, "expected " + key):
                summary.main(self.directory, expected={key: value})
            self.assertFalse(output.getvalue())
        for key, value in (("methodology", "unknown"), ("origin", "local"), ("attempt", "0"),
                           ("warmup", None), ("schema", 1)):
            changed = {**data, "performance": {**perf, key: value}}
            with self.subTest(key=key), redirect_stdout(io.StringIO()) as output, self.assertRaisesRegex(
                    ValueError, key):
                self.run_summary(changed)
            self.assertFalse(output.getvalue())
        for report in data.values():
            report.update(origin="local", run=None, attempt=None)
        with redirect_stdout(io.StringIO()):
            self.run_summary(data)

    def test_legacy_compatibility(self):
        data = reports()
        with redirect_stdout(io.StringIO()):
            self.run_summary(data)
            data["performance"]["warmup"] = dict(pairs=3, stablePaints=5)
            for row in data["performance"]["trees"]:
                row["setupSeconds"] = 1
            self.run_summary(data)
        for schema in (0, 3, True, "2"):
            data["performance"]["schema"] = schema
            with self.subTest(schema=schema), self.assertRaisesRegex(ValueError, "schema"):
                self.run_summary(data)

    def test_consistent_but_invalid_metadata(self):
        for key, value in (("revision", "?"), ("build", "unknown"), ("build", "20261301000000"),
                           ("run", "same"), ("run", "0"), ("warmup", 0), ("warmup", 6)):
            data = reports()
            for report in data.values():
                if key != "warmup" or report["kind"] == "memory":
                    report[key] = value
            with self.subTest(key=key, value=value), redirect_stdout(io.StringIO()) as output, self.assertRaisesRegex(
                    ValueError, key):
                self.run_summary(data)
            self.assertFalse(output.getvalue())

    def paired_paths(self):
        paths = ([], [])
        for index, side in enumerate((0, 1, 1, 0, 0, 1, 1, 0)):
            directory = self.directory / str(index)
            directory.mkdir()
            paths[side].append(directory)
            for stage, (name, report) in enumerate(reports().items()):
                report.update(schema=2, methodology="waterfox-v1", origin="github-actions",
                              revision="ab"[side] * 40, run="123", attempt="1",
                              utc=f"2026-12-14T12:0{index}:0{stage}+00:00")
                if name == "performance":
                    report["warmup"] = dict(pairs=3, stablePaints=5)
                    for row in report["trees"]:
                        row["setupSeconds"] = 0.1
                else:
                    count = 5 if name == "memory" else 200
                    report["cycles"] = count * 10
                    report["samples"] = [dict(report["samples"][0], cycles=n * 10, seconds=n,
                                              resident=(100 + side * max(n - 100, 0)) * 2**20)
                                         for n in range(count + 1)]
                    report["deltaMiB"]["resident"] = side * max(count - 100, 0)
                    report["slopeMiBPer100Cycles"]["resident"] = 5 * side if count == 200 else 0
                (directory / (name + ".json")).write_text(json.dumps(report), encoding="utf-8")
        return paths

    def test_balanced_comparison(self):
        a, b = self.paired_paths()
        with redirect_stdout(io.StringIO()) as output:
            summary.main(*b, paired_base=a, base_revision="a" * 40, expected={"revision": "b" * 40})
        self.assertIn("|resident late slope|0.000, 0.000, 0.000, 0.000|10.000, 10.000", output.getvalue())
        self.assertIn("|2|BA|B|201|0|0|1 to 1|", output.getvalue())

    def test_reject_mixed_pairs(self):
        a, b = self.paired_paths()
        for problem in ("order", "missing", "odd", "revision", "attempt", "run", "build", "cycles"):
            base, candidate = ([summary.read_run(p) for p in paths] for paths in (a, b))
            if problem == "order":
                candidate.reverse()
            elif problem in ("missing", "odd"):
                candidate.pop()
                if problem == "odd":
                    base.pop()
            elif problem == "cycles":
                for run in base + candidate:
                    run[2][1]["cycles"] = 200
            else:
                for perf, _, memory in candidate:
                    for report in (perf, *memory):
                        report[problem] = "a" * 40 if problem == "revision" else "42"
            with self.subTest(problem=problem), redirect_stdout(io.StringIO()) as output, self.assertRaises(ValueError):
                summary.paired(base, candidate, ("a" * 40, "b" * 40))
            self.assertFalse(output.getvalue())

    def test_repeated_runs(self):
        paths = []
        for index, value in enumerate((1, 2, 9)):
            directory = self.directory / str(index)
            directory.mkdir()
            paths.append(directory)
            data = reports()
            data["performance"]["drag"].update(dragMedianMs=value, dragP95Ms=value + 1)
            for name, report in data.items():
                report["utc"] = f"2026-12-14T12:0{index}:00+00:00"
                if name != "performance":
                    report["cycles"] = 20
                    report["samples"].append(dict(report["samples"][-1], cycles=20,
                                                  seconds=2, resident=98 * 2**20))
                    report["deltaMiB"]["resident"] = -2
                (directory / f"{name}.json").write_text(json.dumps(report))
        with redirect_stdout(io.StringIO()) as output:
            summary.main(*paths)
        self.assertIn("|drag|2.00 | 1.00 | 1.00 to 9.00|3.00|10.00|", output.getvalue())
        self.assertIn("resident second-half slope|-10.00", output.getvalue())
        for invalid in (paths[:2], [paths[0], paths[1], paths[0]]):
            with redirect_stdout(io.StringIO()) as output, self.assertRaises(ValueError):
                summary.main(*invalid)
            self.assertFalse(output.getvalue())
        for key, value in (("revision", "b" * 40), ("version", "1"), ("schema", 2),
                           ("warmup", dict(pairs=3, stablePaints=5))):
            runs = [summary.read_run(path) for path in paths]
            runs[-1][0][key] = value
            with self.assertRaisesRegex(ValueError, "series." + key):
                summary.series(runs)
        runs = [summary.read_run(path) for path in paths]
        runs[-1][2][1]["cycles"] = 200
        with self.assertRaisesRegex(ValueError, "series.cycles"):
            summary.series(runs)

        # A contradiction in the last round must suppress the entire summary.
        perf = paths[-1] / "performance.json"
        payload = json.loads(perf.read_bytes())
        payload["trees"][-1]["total"] = dict(medianMs=0, p95Ms=0)
        perf.write_text(json.dumps(payload))
        with redirect_stdout(io.StringIO()) as output, self.assertRaisesRegex(ValueError, "total.medianMs"):
            summary.main(*paths)
        self.assertFalse(output.getvalue())

    def test_late_slope_excludes_initial_growth(self):
        data = dict(cycles=40, samples=[dict(cycles=10 * i, heap=x * 2**20)
                                       for i, x in enumerate((0, 100, 200, 199, 198))])
        self.assertEqual(summary.late_slope(data, "heap"), -10)

    def test_invalid_fields_fail_before_output(self):
        for path, value, diagnostic in [
            ("performance.trees.0.total.medianMs", -1, "total.medianMs"),
            ("performance.trees.0.total.p95Ms", None, "total.p95Ms"),
            ("performance.trees.0.total.medianMs", float("nan"), "total.medianMs"),
            ("performance.trees.1.flush.p95Ms", 0, "flush.p95Ms"),
            ("performance.trees.2.guides", None, "guides"),
            ("performance.trees.2.stablePaint.p95Ms", float("inf"), "stablePaint.p95Ms"),
            ("performance.trees.0.toggle.medianMs", True, "toggle.medianMs"),
            ("performance.drag.dragMedianMs", None, "dragMedianMs"),
            ("performance.drag.dragP95Ms", 1, "dragP95Ms"),
            ("performance.drag.dropVerifiedMs", 0, "dropVerifiedMs"),
            ("performance.faviconScenarioMs", -1, "faviconScenarioMs"),
            ("performance.trees.1.mode", "native", "duplicate"),
            ("performance.trees.2.painted", 0, "painted"),
            ("memory.run", "different", "memory.run"),
            ("memory.samples.0.cycles", 1, "cycles"),
            ("memory.samples.0.heap", -1, "heap"),
            ("memory.samples.1.live.callbacks", 1, "callbacks"),
            ("memory.samples.0.seconds", 2, "seconds"),
            ("extended.samples.1.live.nodes", False, "nodes"),
            ("extended.samples.1.childProcesses", 1.5, "childProcesses"),
            ("extended.deltaMiB.heap", 1, "deltaMiB.heap"),
            ("extended.slopeMiBPer100Cycles.children", float("-inf"), "children"),
            ("extended.cycles", 20, "samples"),
            ("extended.tabsPerWindow", 20, "tabsPerWindow"),
        ]:
            with self.subTest(path=path):
                data = reports()
                target = data
                *parts, key = path.split(".")
                for part in parts:
                    target = target[int(part) if part.isdigit() else part]
                if value is None:
                    del target[key]
                else:
                    target[key] = value
                with redirect_stdout(io.StringIO()) as output, self.assertRaises(ValueError) as error:
                    self.run_summary(data)
                self.assertIn(diagnostic, str(error.exception))
                self.assertEqual(output.getvalue(), "")


class PublicationTests(unittest.TestCase):
    artifacts = {"textfox.zip": b"zip", "SHA256SUMS": b"digest", "release.json": b"metadata"}

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.destination = self.root / "release"

    def test_existing_empty_directory_is_not_replaced(self):
        self.destination.mkdir()
        with self.assertRaises(FileExistsError):
            release.publish(self.destination, self.artifacts)
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_conflicts_leave_directory_intact(self):
        for name in self.artifacts:
            with self.subTest(name=name):
                dest = self.root / name
                dest.mkdir()
                (dest / name).write_bytes(b"prior")
                with self.assertRaises(FileExistsError):
                    release.publish(dest, self.artifacts)
                self.assertEqual({p.name: p.read_bytes() for p in dest.iterdir()}, {name: b"prior"})

    def test_interrupted_second_write_and_retry(self):
        write = Path.write_bytes

        def interrupt(path, data):
            if path.name == "SHA256SUMS":
                write(path, data[:1])
                raise KeyboardInterrupt
            return write(path, data)

        with patch.object(Path, "write_bytes", interrupt), self.assertRaises(KeyboardInterrupt):
            release.publish(self.destination, self.artifacts)
        self.assertEqual(list(self.root.iterdir()), [])
        release.publish(self.destination, self.artifacts)
        release.verify(self.destination, self.artifacts)
        (self.destination / "textfox.zip").write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "textfox.zip"):
            release.verify(self.destination, self.artifacts)

    def test_verification_or_rename_failure_never_publishes(self):
        for owner, method in ((release, "verify"), (Path, "rename")):
            with self.subTest(method=method):
                with patch.object(owner, method, side_effect=OSError), self.assertRaises(OSError):
                    release.publish(self.destination, self.artifacts)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_destination_created_during_staging_is_preserved(self):
        verify = release.verify

        def concurrent(staged, artifacts):
            verify(staged, artifacts)
            self.destination.mkdir()
            (self.destination / "other").write_bytes(b"prior")

        with patch.object(release, "verify", concurrent), self.assertRaises(FileExistsError):
            release.publish(self.destination, self.artifacts)
        self.assertEqual([p.name for p in self.destination.iterdir()], ["other"])
        self.assertEqual((self.destination / "other").read_bytes(), b"prior")


if __name__ == "__main__":
    unittest.main()
