#!/usr/bin/env python3
"""Validate plugins, pack .edictplugin archives, and generate registry/registry.json."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_OWNER = "tisfeng"
REPO_NAME = "easydict-plugins"
DEFAULT_BRANCH = "main"
SCHEMA_VERSION = 1

VALID_CATEGORIES = {"translation", "dictionary", "action", "other"}


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest().lower()


def normalize_author(raw_author: Any) -> str:
    if isinstance(raw_author, str) and raw_author.strip():
        return raw_author.strip()
    if isinstance(raw_author, dict):
        name = raw_author.get("name")
        if isinstance(name, str) and name.strip():
            return name.strip()
    return "Unknown"


def derive_capabilities(manifest: dict[str, Any]) -> list[str]:
    caps: list[str] = []
    for svc in manifest.get("services") or []:
        if not isinstance(svc, dict):
            continue
        for cap in svc.get("capabilities") or []:
            if isinstance(cap, str) and cap not in caps:
                caps.append(cap)
        if svc.get("streaming") is True and "streaming" not in caps:
            caps.append("streaming")
    if manifest.get("actions") and "action" not in caps:
        caps.append("action")
    return caps


def derive_category(manifest: dict[str, Any]) -> str:
    services = manifest.get("services") or []
    service_caps: set[str] = set()
    for svc in services:
        if isinstance(svc, dict):
            for cap in svc.get("capabilities") or []:
                if isinstance(cap, str):
                    service_caps.add(cap)

    if "dictionary" in service_caps and "translate" not in service_caps:
        return "dictionary"
    if "translate" in service_caps:
        return "translation"
    if "dictionary" in service_caps:
        return "dictionary"
    if manifest.get("actions"):
        return "action"
    return "other"


def derive_tags(manifest: dict[str, Any], capabilities: list[str], network_origins: list[str]) -> list[str]:
    tags: list[str] = []
    plugin_id = str(manifest.get("id", ""))
    if ".example." in plugin_id:
        tags.append("example")
    for cap in capabilities:
        if cap not in tags:
            tags.append(cap)
    if not network_origins and "offline" not in tags:
        tags.append("offline")
    return tags


def extract_permissions_summary(manifest: dict[str, Any]) -> dict[str, Any]:
    permissions = manifest.get("permissions") or {}
    allows_network = permissions.get("network") is True
    # Keep network as [String] (`["*"]` vs `[]`) for compatibility with Easydict's
    # PluginMarketplacePermissionsSummary.network: [String] decoder.
    network_summary = ["*"] if allows_network else []

    options = manifest.get("options") or []
    requires_api_key = any(
        isinstance(opt, dict) and opt.get("type") == "secret"
        for opt in options
    )

    return {
        "network": network_summary,
        "requiresApiKey": requires_api_key,
    }


def run_cli(cli_path: Path, *cli_args: str) -> None:
    result = subprocess.run(
        [sys.executable, str(cli_path), *cli_args],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        if result.stdout:
            print(result.stdout, file=sys.stderr, end="")
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="")
        raise RuntimeError(f"easydict-plugin.py {' '.join(cli_args)} failed (exit {result.returncode})")


def build_registry(repo_root: Path, check_only: bool = False) -> dict[str, Any]:
    plugins_dir = repo_root / "plugins"
    cli_path = repo_root / "scripts" / "easydict-plugin.py"

    if not plugins_dir.is_dir():
        raise RuntimeError(f"Missing plugins directory: {plugins_dir}")
    if not cli_path.is_file():
        raise RuntimeError(f"Missing CLI script: {cli_path}")

    plugin_dirs = sorted(
        p for p in plugins_dir.iterdir()
        if p.is_dir() and not p.name.startswith(".")
    )
    if not plugin_dirs:
        raise RuntimeError("No plugin directories found under plugins/.")

    packages_dir = repo_root / "packages"
    if packages_dir.is_symlink():
        raise RuntimeError("Refusing symlinked packages directory.")
    with tempfile.TemporaryDirectory() as temp_dir:

        entries: list[dict[str, Any]] = []
        seen_ids: set[str] = set()

        for plugin_dir in plugin_dirs:
            run_cli(cli_path, "validate", str(plugin_dir))

            manifest_path = plugin_dir / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            plugin_id = manifest["id"]
            if plugin_id != plugin_dir.name:
                raise RuntimeError(
                    f"Plugin directory name '{plugin_dir.name}' does not match manifest id '{plugin_id}'."
                )
            if plugin_id in seen_ids:
                raise RuntimeError(f"Duplicate plugin id: {plugin_id}")
            seen_ids.add(plugin_id)

            version = manifest["version"]
            package_filename = f"{plugin_id}-{version}.edictplugin"
            package_path = packages_dir / package_filename

            if package_path.is_symlink():
                raise RuntimeError(f"Refusing symlinked package: {package_filename}")
            existing = package_path.exists()
            candidate = Path(temp_dir) / package_filename if check_only or existing else package_path
            run_cli(cli_path, "pack", str(plugin_dir), "-o", str(candidate))
            run_cli(cli_path, "validate", str(candidate))

            # ZIP timestamps vary by checkout. Preserve the bytes used by cached registries.
            if existing:
                run_cli(cli_path, "validate", str(package_path))
                with zipfile.ZipFile(package_path) as old, zipfile.ZipFile(candidate) as new:
                    if sorted(old.namelist()) != sorted(new.namelist()) or any(
                        old.read(name) != new.read(name) for name in new.namelist()
                    ):
                        raise RuntimeError(f"Contents differ from {package_filename}. Bump the plugin version.")
            digest = sha256_file(package_path if existing else candidate)
            capabilities = derive_capabilities(manifest)
            category = derive_category(manifest)
            if category not in VALID_CATEGORIES:
                raise RuntimeError(f"Invalid category '{category}' for {plugin_id}")

            permissions_summary = extract_permissions_summary(manifest)
            tags = derive_tags(manifest, capabilities, permissions_summary["network"])

            homepage = manifest.get("homepage") or (
                f"https://github.com/{REPO_OWNER}/{REPO_NAME}/tree/{DEFAULT_BRANCH}/plugins/{plugin_id}"
            )
            download_url = (
                f"https://raw.githubusercontent.com/{REPO_OWNER}/{REPO_NAME}/{DEFAULT_BRANCH}/packages/{package_filename}"
            )

            entry: dict[str, Any] = {
                "id": plugin_id,
                "name": manifest["name"],
                "description": manifest.get("description", ""),
                "author": normalize_author(manifest.get("author")),
                "version": version,
                "apiVersion": manifest["apiVersion"],
                "category": category,
                "tags": tags,
                "capabilities": capabilities,
                "downloadURL": download_url,
                "sha256": digest,
                "homepage": homepage,
                "permissionsSummary": permissions_summary,
                "verified": plugin_id.startswith("app.easydict."),
            }

            icon_rel = manifest.get("icon")
            if isinstance(icon_rel, str) and icon_rel.strip():
                entry["iconURL"] = (
                    f"https://raw.githubusercontent.com/{REPO_OWNER}/{REPO_NAME}/{DEFAULT_BRANCH}/plugins/{plugin_id}/{icon_rel}"
                )

            entries.append(entry)

        entries.sort(key=lambda item: item["id"])
        updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        registry: dict[str, Any] = {
            "schemaVersion": SCHEMA_VERSION,
            "updatedAt": updated_at,
            "plugins": entries,
        }

        if not check_only:
            registry_dir = repo_root / "registry"
            registry_dir.mkdir(parents=True, exist_ok=True)
            registry_path = registry_dir / "registry.json"
            registry_path.write_text(
                json.dumps(registry, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            print(f"Built registry with {len(entries)} plugin(s) -> {registry_path}")
        else:
            print(f"Check passed for {len(entries)} plugin(s).")

        return registry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate plugins, build .edictplugin packages, and generate registry/registry.json."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate and test-pack all plugins in a temporary directory without modifying packages/ or registry/.",
    )
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    try:
        build_registry(repo_root, check_only=args.check)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
