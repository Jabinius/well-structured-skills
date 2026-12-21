import json
import tempfile
import unittest
from pathlib import Path

import project_manifest as pm


class ManifestTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "docs"
        for rel in pm.DEFAULTS.values():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# Index")
        self.data = pm.register(self.root, name="example", displayName="示例", description="说明")

    def test_register_once(self):
        with self.assertRaises(FileExistsError):
            pm.register(self.root, name="new", displayName="New", description="New")
        self.assertEqual(self.data, pm.read(self.root))

    def test_fields(self):
        for change in [{"kind": "unknown"}, {"schemaVersion": 2}, {"schemaVersion": True},
                       {"description":" "}, {"extra":"unsupported"}, {"id":"a"},
                       {"links":[{"name":"link", "url":"file:///etc/"}]}, {"tags":["a","a"]}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                pm.validate(self.root, {**self.data, **change})

    def test_outside_and_missing(self):
        outside = self.root.parent / "outside.md"
        outside.touch()
        for path in ("unknown.md", "../outside.md", str(outside)):
            with self.assertRaises(ValueError):
                pm.validate(self.root, {**self.data, "documentation":{"index":path}})
        index = self.root / pm.DEFAULTS["index"]
        index.unlink()
        index.symlink_to(outside)
        with self.assertRaises(ValueError):
            pm.read(self.root)
