"""Validate isolated receiver credentials without touching external stores."""

import hashlib
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import connector_g1_tls as tls

HOST = "daedalus-connector-g1.daedalus.svc"


class ReceiverTLS(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "private"
        self.pin = tls.create(self.root, HOST)
        self.directory = self.root / self.pin

    def load(self):
        return tls.load(self.root, HOST, self.pin)

    def test_private_files_and_independent_rotation(self):
        original = self.load()
        self.assertEqual(hashlib.sha256(original[0]).hexdigest(), self.pin)
        self.assertEqual(self.directory.stat().st_mode & 0o777, 0o700)
        self.assertEqual(
            {file.name for file in self.directory.iterdir()},
            {"ca.crt", "tls.crt", "tls.key"},
        )
        for file in self.directory.iterdir():
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
        new = tls.create(self.root, HOST)
        self.assertNotEqual(new, self.pin)
        self.assertEqual(self.load(), original)

    def test_changed_ca_leaf_or_key(self):
        new = self.root / tls.create(self.root, HOST)
        for name in ("ca.crt", "tls.crt", "tls.key"):
            with self.subTest(name=name):
                path = self.directory / name
                original = path.read_bytes()
                path.write_bytes((new / name).read_bytes())
                with self.assertRaises(ValueError):
                    self.load()
                path.write_bytes(original + b"\n")
                with self.assertRaises(ValueError):
                    self.load()
                path.write_bytes(original)

    def test_unsafe_paths_or_permissions(self):
        with self.assertRaises(ValueError):
            tls.load(self.root, HOST, "../" + self.pin)
        path = self.directory / "tls.key"
        path.chmod(0o644)
        with self.assertRaises(ValueError):
            self.load()
        path.chmod(0o600)
        other = path.rename(self.root / "other")
        path.symlink_to(other)
        with self.assertRaises((ValueError, OSError)):
            self.load()

    def test_expired_and_wrong_name_rejected(self):
        for name in ("other.example.test", "*.daedalus.svc", "127.0.0.1"):
            with self.assertRaises(ValueError):
                tls.load(self.root, name, self.pin)
        with patch.object(tls, "datetime") as clock:
            clock.now.return_value = datetime.now(UTC) + timedelta(days=366)
            with self.assertRaises(ValueError):
                self.load()
