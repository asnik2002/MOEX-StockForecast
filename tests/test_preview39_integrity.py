import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from verify import verify

class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "app.html").write_bytes(b"example")
        self.digest = hashlib.sha256(b"example").hexdigest()
        self.manifest({"app.html": self.digest})

    def manifest(self, entries):
        (self.root / "MANIFEST_SHA256.json").write_text(json.dumps(entries), encoding="utf-8")

    def test_clean(self):
        self.assertEqual(verify(self.root, True), ([], 1))

    def test_extra(self):
        (self.root / "extra.txt").write_text("extra")
        self.assertFalse(verify(self.root)[0])
        self.assertTrue(verify(self.root, True)[0])

    def test_modified(self):
        (self.root / "app.html").write_bytes(b"changed")
        self.assertTrue(verify(self.root, True)[0])

    def test_missing(self):
        (self.root / "app.html").unlink()
        self.assertTrue(verify(self.root, True)[0])

    def test_unsafe_names(self):
        for name in ("../outside", "/absolute", "C:/absolute", "a/../b", "a//b", "a\\b", "a."):
            with self.subTest(name=name):
                self.manifest({name: self.digest})
                self.assertTrue(verify(self.root, True)[0])

    def test_duplicate_keys(self):
        (self.root / "MANIFEST_SHA256.json").write_text(
            '{"app.html":"' + self.digest + '","app.html":"' + self.digest + '"}')
        with self.assertRaises(ValueError):
            verify(self.root, True)

    def test_case_collision(self):
        self.manifest({"app.html": self.digest, "APP.HTML": self.digest})
        self.assertTrue(verify(self.root, True)[0])

    def test_windows_reserved_names(self):
        for name in ("CON", "aux.txt", "dir/NUL.json", "COM1.log", "LPT9", "COM¹.txt", "CONIN$", "a\u0001b"):
            with self.subTest(name=name):
                self.manifest({name: self.digest})
                self.assertTrue(any("Invalid manifest entry" in e for e in verify(self.root, True)[0]))

    def test_streamed_large_file(self):
        path = self.root / "large.bin"
        payload = b"0123456789abcdef" * 131072
        path.write_bytes(payload)
        self.manifest({"app.html": self.digest, "large.bin": hashlib.sha256(payload).hexdigest()})
        self.assertEqual(verify(self.root, True), ([], 2))

    def test_bad_digest(self):
        self.manifest({"app.html": "bad"})
        self.assertTrue(verify(self.root, True)[0])

if __name__ == "__main__":
    unittest.main()
