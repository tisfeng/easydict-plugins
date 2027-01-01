from __future__ import annotations

import os
import runpy
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
build = runpy.run_path(str(ROOT / "scripts/build-registry.py"))["build_registry"]


class RegistryTests(unittest.TestCase):
    def test_existing_version_is_immutable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plugin = Path("plugins/app.easydict.example.uppercase")
            shutil.copytree(ROOT / plugin, root / plugin)
            (root / "scripts").mkdir()
            cli = "scripts/easydict-plugin.py"
            shutil.copyfile(ROOT / cli, root / cli)
            original = build(root)["plugins"]
            archive = next((root / "packages").glob("*.edictplugin"))
            contents = archive.read_bytes()
            script = root / plugin / "main.js"
            os.utime(script, (946684800, 946684800))
            self.assertEqual(build(root)["plugins"], original)
            script.write_text(script.read_text() + "\n")
            for check_only in (True, False):
                with self.assertRaisesRegex(RuntimeError, "Bump the plugin version"):
                    build(root, check_only=check_only)
            self.assertEqual(archive.read_bytes(), contents)
