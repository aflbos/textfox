"""Offline contract tests. No browser, NVDA process or desktop settings."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import accessibility_evidence as evidence


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.archive = self.root / "accessibility.zip"
        self.sha = "a" * 40
        release = self.root / "textfox.zip"
        with ZipFile(release, "w") as package:
            package.comment = self.sha.encode()
            package.writestr("textfox/theme.json", '{"version":"1.0"}')
        self.meta = dict(commit=self.sha, file=release.name, version="1.0",
                         sha256=evidence.digest(release.read_bytes()))
        (self.root / "release.json").write_text(json.dumps(self.meta))
        self.raw = {}
        for label, (orientation, scale) in evidence.LABELS.items():
            row = dict(orientation=orientation, scale=scale, os="Windows", scheme="Black", nvda="2026.3",
                       browser=["Waterfox", "153.9.0", "20261205165715"], revision=self.sha, run="23", attempt="1",
                       speech=dict(tab=["New Tab selected"], address=["combo box"], menu=["application menu"],
                                   expanded=["collapse tree expanded"], collapsed=["expand tree collapsed"],
                                   **{"return": ["New Tab selected"]}),
                       contrast=dict(preferred=True, forced=False), focus=True, drag=True,
                       address=dict(viewport=512, scale=scale, available=150, hint=260),
                       ratios=dict(navigation=3, focus=3, address=4.5, selected=4.5))
            self.raw[label + ".json"] = json.dumps(row).encode()
            for step in ("tab", "address", "menu", "collapsed"):
                # Only the signature and viewport width are read from the capture header.
                self.raw[f"{label}-{step}.png"] = b"\x89PNG\r\n\x1a\n" + bytes(8) + (512 * scale).to_bytes(4, "big")

    def build(self):
        return evidence.evidence(self.raw.__getitem__, self.meta, "23", "1")

    def test_bind_release(self):
        self.assertEqual(evidence.release_identity(self.root, self.sha), self.meta)
        with self.assertRaisesRegex(ValueError, "commit"):
            evidence.release_identity(self.root, "b" * 40)
        (self.root / "textfox.zip").write_bytes(b"replacement")
        with self.assertRaisesRegex(ValueError, "digest"):
            evidence.release_identity(self.root, self.sha)

    def test_matrix_and_archive(self):
        files = self.build()
        self.assertEqual(len(files), 20)
        self.assertEqual(files["report.md"].count(b"may clip"), 4)
        for changed in (None, "vertical-200-menu.png", "report.md", "manifest.json", "horizontal-100.json"):
            with self.subTest(changed=changed):
                with ZipFile(self.archive, "w") as package:
                    for name, data in files.items():
                        package.writestr(name, data + (b" " if changed == name else b""))
                if changed:
                    with self.assertRaises(ValueError):
                        evidence.verify(self.archive, self.meta, "23", "1")
                else:
                    evidence.verify(self.archive, self.meta, "23", "1")

    def test_missing_capture_or_case(self):
        for name in ("horizontal-100.json", "vertical-200-collapsed.png"):
            data = self.raw.pop(name)
            with self.assertRaises(KeyError):
                self.build()
            self.raw[name] = data

    def test_incomplete_or_mixed_results(self):
        name = "vertical-200.json"
        original = self.raw[name]
        for path, value in (("revision", "b" * 40), ("run", "42"), ("attempt", "2"), ("nvda", "other"),
                            ("scale", 1), ("orientation", "horizontal"), ("address.viewport", 1024),
                            ("address.available", 0), ("focus", False), ("drag", False),
                            ("speech.collapsed", ["expanded"]), ("speech.return", []),
                            ("ratios.address", 4.49), ("contrast.preferred", False)):
            row = json.loads(original)
            target = row
            *parts, key = path.split(".")
            for part in parts:
                target = target[part]
            target[key] = value
            self.raw[name] = json.dumps(row).encode()
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.build()


if __name__ == "__main__":
    unittest.main()
