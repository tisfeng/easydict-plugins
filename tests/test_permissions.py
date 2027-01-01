from __future__ import annotations

import json
import runpy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
validate = runpy.run_path(str(ROOT / "scripts/easydict-plugin.py"))["validate_manifest_dict"]


class PermissionTests(unittest.TestCase):
    def test_permission_contract(self) -> None:
        manifest = json.loads((ROOT / "plugins/app.easydict.example.uppercase/manifest.json").read_text())
        schema = json.loads((ROOT / "schema/manifest.schema.json").read_text())
        permissions = schema["properties"]["permissions"]["properties"]
        self.assertEqual(set(permissions), {"network", "services", "secrets"})
        secrets = permissions["secrets"]
        self.assertEqual(set(secrets["properties"]), {"allowDirectRead", "directReadReason"})
        self.assertNotIn("directReadReason", secrets["then"].get("required", []))

        for value in (
            {"network": True, "services": False},
            {"secrets": {"allowDirectRead": True}},
            {"secrets": {"allowDirectRead": False, "directReadReason": ""}},
            {"secrets": {"allowDirectRead": True, "directReadReason": "签" * 200}},
        ):
            with self.subTest(value=value):
                self.assertEqual(validate(dict(manifest, permissions=value))[0], [])

        invalid = [None, {"network": []}, {"services": ["apple"]}, {"secrets": {"signing": ["md5"]}},
                   {"secrets": {"allowDirectRead": 1}}]
        invalid.extend({key: False} for key in ("storage", "ui", "clipboard", "context", "vocabulary"))
        invalid.extend({"secrets": {"allowDirectRead": True, "directReadReason": text}} for text in ("", " "))
        invalid.extend({"secrets": {"directReadReason": reason}} for reason in (None, 1, "x" * 201))
        for value in invalid:
            with self.subTest(value=value):
                self.assertTrue(validate(dict(manifest, permissions=value))[0])
