"""Verify immutable versioned web release identity and rerun protection."""

import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

specification = importlib.util.spec_from_file_location("release_images", Path(__file__).resolve().parents[2] / "scripts/release_images.py")
release = importlib.util.module_from_spec(specification)
specification.loader.exec_module(release)


class ImageReleaseTests(unittest.TestCase):
    """Protect tag versions and completed releases from accidental replacement."""

    def test_version_is_taken_from_a_stable_tag(self):
        """Use the release tag and reject mutable or malformed version identities."""
        self.assertEqual(release.version_from_tag("v0.1.0"), "0.1.0")
        for tag in ["main", "latest", "v0.01.0", "v0.1.0-rc1"]:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                release.version_from_tag(tag)

    def test_rerun_requires_the_same_source_and_lockfile(self):
        """Accept an existing exact release and reject rewritten source under the same tag."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "backend").mkdir()
            (root / "backend/uv.lock").write_text("locked dependency fixture")
            metadata = {"version": "0.1.0", "revision": "a" * 40, "lockfile_sha256": hashlib.sha256((root / "backend/uv.lock").read_bytes()).hexdigest()}
            existing = {"draft": False, "assets": [{"name": "release.json", "browser_download_url": "https://example.test/release.json"}]}
            previous = Path.cwd()
            try:
                os.chdir(root)
                with patch.object(release, "github", return_value=existing), patch.object(release.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps(metadata).encode())):
                    self.assertTrue(release.existing_release("v0.1.0", "a" * 40))
                with patch.object(release, "github", return_value=existing), patch.object(release.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps(metadata).encode())), self.assertRaises(ValueError):
                    release.existing_release("v0.1.0", "b" * 40)
            finally:
                os.chdir(previous)


if __name__ == "__main__":
    unittest.main()
