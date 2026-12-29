#!/usr/bin/env python3
"""Zero-dependency developer CLI for Easydict plugins (init, validate, pack)."""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import stat
import struct
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

MAX_ARCHIVE_BYTES = 10 * 1024 * 1024
MAX_EXTRACTED_TOTAL_BYTES = 20 * 1024 * 1024
MAX_SINGLE_FILE_BYTES = 5 * 1024 * 1024
MAX_ENTRY_COUNT = 256
MAX_ICON_BYTES = 512 * 1024
MAX_ICON_PIXEL_DIMENSION = 512

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

PLUGIN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{1,62}[a-z0-9]$")
SERVICE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}[a-z0-9]$")
ACTION_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,62}[a-z0-9]$")
HANDLER_RE = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")
OPTION_KEY_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$"
)
MIN_APP_VERSION_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?$"
)
ORIGIN_RE = re.compile(r"^https?://(?:\[[0-9A-Fa-f:.]+\]|[A-Za-z0-9.-]+)(?::[1-9][0-9]{0,4})?$")
RELATIVE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")

ALLOWED_HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"}
ALLOWED_NETWORK_SCOPES = {"public-https", "loopback", "intranet"}
ALLOWED_SIGNING_ALGORITHMS = {"hmac-sha256", "sha256", "md5"}
ALLOWED_SERVICE_CAPABILITIES = {"translate", "dictionary"}
ALLOWED_ACTION_CONTEXTS = {"query-result", "result", "input-text", "selection"}
ALLOWED_QUERY_TYPES = {"word", "sentence", "paragraph", "text"}
ALLOWED_OPTION_TYPES = {"text", "secret", "boolean", "select", "number", "textarea"}

ROOT_ALLOWED_KEYS = {
    "$schema",
    "manifestVersion",
    "apiVersion",
    "id",
    "name",
    "version",
    "description",
    "author",
    "homepage",
    "minAppVersion",
    "main",
    "icon",
    "permissions",
    "services",
    "actions",
    "options",
}
AUTHOR_ALLOWED_KEYS = {"name", "url"}
PERMISSIONS_ALLOWED_KEYS = {
    "network",
    "secrets",
    "storage",
    "clipboard",
    "context",
    "ui",
    "services",
    "vocabulary",
}
BOOL_PERMISSION_KEYS = ("storage", "clipboard", "context", "ui", "services", "vocabulary")
NETWORK_RULE_ALLOWED_KEYS = {"scope", "origin", "methods", "paths", "reason"}
SECRETS_ALLOWED_KEYS = {"signing", "allowDirectRead", "directReadReason"}
SERVICE_ALLOWED_KEYS = {"id", "name", "capabilities", "streaming", "supportedLanguages"}
ACTION_ALLOWED_KEYS = {"id", "title", "description", "handler", "contexts", "when"}
ACTION_WHEN_ALLOWED_KEYS = {"hasResult", "queryType"}
OPTION_ALLOWED_KEYS = {
    "key",
    "type",
    "title",
    "description",
    "required",
    "placeholder",
    "default",
    "options",
    "min",
    "max",
    "step",
}
SELECT_CHOICE_ALLOWED_KEYS = {"value", "label"}

IGNORED_PACK_NAMES = {".DS_Store", "__MACOSX", ".git"}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_non_blank_str(value: Any, min_len: int, max_len: int) -> bool:
    return (
        isinstance(value, str)
        and len(value.strip()) >= min_len
        and len(value) <= max_len
    )


def _is_valid_http_uri(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme.lower() in {"http", "https"} and bool(parsed.netloc)


def _normalize_host(host: str) -> str:
    return host.strip().lower().rstrip(".")


def _is_loopback_host(host: str) -> bool:
    h = _normalize_host(host)
    if h == "localhost" or h.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_loopback
    except ValueError:
        return False


def _is_private_or_intranet_host(host: str) -> bool:
    h = _normalize_host(host)
    if _is_loopback_host(h):
        return True
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_private or ip.is_link_local or ip.is_loopback or ip.is_reserved
    except ValueError:
        pass
    return h.endswith(".local") or "." not in h


def _check_allowed_keys(
    obj: dict[str, Any], allowed: set[str], path: str, errors: list[str]
) -> None:
    unknown = sorted(set(obj.keys()) - allowed)
    if unknown:
        errors.append(
            f"Unsupported properties at '{path}': {', '.join(unknown)}"
        )


def _validate_relative_path(
    value: Any,
    field: str,
    required_ext: str,
    min_len: int,
    max_len: int,
    errors: list[str],
) -> bool:
    if not isinstance(value, str):
        errors.append(f"'{field}' must be a string.")
        return False
    if len(value) < min_len or len(value) > max_len:
        errors.append(f"'{field}' length must be between {min_len} and {max_len}.")
        return False
    if value.startswith("/") or "\\" in value or ".." in value:
        errors.append(
            f"'{field}' must be a relative path inside the package without '..' or leading '/'."
        )
        return False
    segments = value.split("/")
    if not segments or any(
        not seg or seg in {".", ".."} or not RELATIVE_SEGMENT_RE.fullmatch(seg)
        for seg in segments
    ):
        errors.append(f"'{field}' contains invalid or empty path segments.")
        return False
    if not value.lower().endswith(f".{required_ext}"):
        errors.append(f"'{field}' must end with '.{required_ext}'.")
        return False
    return True


def _validate_network_rule(rule: Any, index: int, errors: list[str]) -> None:
    prefix = f"permissions.network[{index}]"
    if not isinstance(rule, dict):
        errors.append(f"'{prefix}' must be an object.")
        return
    _check_allowed_keys(rule, NETWORK_RULE_ALLOWED_KEYS, f"$.{prefix}", errors)

    scope = rule.get("scope", "public-https")
    if not isinstance(scope, str) or scope not in ALLOWED_NETWORK_SCOPES:
        errors.append(f"'{prefix}.scope' must be one of {sorted(ALLOWED_NETWORK_SCOPES)}.")
        scope = "public-https"

    origin = rule.get("origin")
    if not isinstance(origin, str) or not (8 <= len(origin) <= 256) or not ORIGIN_RE.fullmatch(origin):
        errors.append(
            f"'{prefix}.origin' must be an exact scheme://host[:port] origin without path or trailing slash."
        )
    else:
        parsed = urlparse(origin)
        scheme = parsed.scheme.lower()
        host = parsed.hostname or ""
        try:
            port = parsed.port
        except ValueError:
            errors.append(f"'{prefix}.origin' has an invalid port.")
            port = None
        if port is not None and not (1 <= port <= 65535):
            errors.append(f"'{prefix}.origin' port {port} is out of range (1-65535).")

        if scope == "public-https":
            if scheme != "https":
                errors.append(f"'{prefix}.origin' with scope 'public-https' must use https://.")
            elif _is_private_or_intranet_host(host):
                errors.append(
                    f"'{prefix}.origin' host '{host}' is loopback/intranet; use scope 'loopback' or 'intranet'."
                )
        elif scope == "loopback":
            if not _is_loopback_host(host):
                errors.append(f"'{prefix}.origin' with scope 'loopback' requires localhost or 127.x.x.x.")
            if scheme == "http" and port is None:
                errors.append(f"'{prefix}.origin' plain http loopback rules must specify an explicit port.")
            if not _is_non_blank_str(rule.get("reason"), 1, 200):
                errors.append(f"'{prefix}.reason' is required (1-200 chars) for loopback rules.")
        elif scope == "intranet":
            if not _is_private_or_intranet_host(host) or _is_loopback_host(host):
                errors.append(
                    f"'{prefix}.origin' with scope 'intranet' requires a private LAN / .local / single-label host."
                )
            if scheme == "http" and port is None:
                errors.append(f"'{prefix}.origin' plain http intranet rules must specify an explicit port.")
            if not _is_non_blank_str(rule.get("reason"), 1, 200):
                errors.append(f"'{prefix}.reason' is required (1-200 chars) for intranet rules.")

    if "reason" in rule and rule["reason"] is not None:
        if not _is_non_blank_str(rule["reason"], 1, 200):
            errors.append(f"'{prefix}.reason' must be a non-empty string (max 200 chars).")

    methods = rule.get("methods")
    if not isinstance(methods, list) or not methods:
        errors.append(f"'{prefix}.methods' must be a non-empty array of HTTP methods.")
    else:
        if len(set(methods)) != len(methods):
            errors.append(f"'{prefix}.methods' must contain unique HTTP methods.")
        for m in methods:
            if not isinstance(m, str) or m not in ALLOWED_HTTP_METHODS:
                errors.append(f"'{prefix}.methods' contains unsupported method '{m}'.")

    if "paths" in rule:
        paths = rule["paths"]
        if not isinstance(paths, list) or not paths:
            errors.append(f"'{prefix}.paths' must be a non-empty array when provided.")
        else:
            for p in paths:
                if not isinstance(p, str) or not p.startswith("/"):
                    errors.append(f"'{prefix}.paths' entries must be strings starting with '/'.")


def _validate_permissions(permissions: Any, errors: list[str]) -> None:
    if not isinstance(permissions, dict):
        errors.append("'permissions' must be an object.")
        return
    _check_allowed_keys(permissions, PERMISSIONS_ALLOWED_KEYS, "$.permissions", errors)

    if "network" in permissions:
        network = permissions["network"]
        if not isinstance(network, list):
            errors.append("'permissions.network' must be an array.")
        else:
            for i, rule in enumerate(network):
                _validate_network_rule(rule, i, errors)

    if "secrets" in permissions:
        secrets = permissions["secrets"]
        if not isinstance(secrets, dict):
            errors.append("'permissions.secrets' must be an object.")
        else:
            _check_allowed_keys(secrets, SECRETS_ALLOWED_KEYS, "$.permissions.secrets", errors)
            if "signing" in secrets:
                signing = secrets["signing"]
                if not isinstance(signing, list):
                    errors.append("'permissions.secrets.signing' must be an array.")
                else:
                    if len(set(signing)) != len(signing):
                        errors.append("'permissions.secrets.signing' must contain unique algorithms.")
                    for algo in signing:
                        if not isinstance(algo, str) or algo not in ALLOWED_SIGNING_ALGORITHMS:
                            errors.append(
                                f"'permissions.secrets.signing' contains unsupported algorithm '{algo}'."
                            )
            allow_direct = secrets.get("allowDirectRead", False)
            if not isinstance(allow_direct, bool):
                errors.append("'permissions.secrets.allowDirectRead' must be a boolean.")
            elif allow_direct:
                if not _is_non_blank_str(secrets.get("directReadReason"), 1, 200):
                    errors.append(
                        "'permissions.secrets.directReadReason' is required (1-200 chars) when allowDirectRead is true."
                    )
            elif "directReadReason" in secrets and secrets["directReadReason"] is not None:
                if not isinstance(secrets["directReadReason"], str) or len(secrets["directReadReason"]) > 200:
                    errors.append("'permissions.secrets.directReadReason' must be at most 200 chars.")

    for key in BOOL_PERMISSION_KEYS:
        if key in permissions and not isinstance(permissions[key], bool):
            errors.append(f"'permissions.{key}' must be a boolean.")


def _validate_services(services: Any, errors: list[str]) -> list[dict[str, Any]]:
    if not isinstance(services, list):
        errors.append("'services' must be an array.")
        return []
    if len(services) > 1:
        errors.append("'services' supports at most 1 service instance per plugin.")
    valid_services: list[dict[str, Any]] = []
    for i, svc in enumerate(services):
        prefix = f"services[{i}]"
        if not isinstance(svc, dict):
            errors.append(f"'{prefix}' must be an object.")
            continue
        _check_allowed_keys(svc, SERVICE_ALLOWED_KEYS, f"$.{prefix}", errors)
        svc_id = svc.get("id")
        if (
            not isinstance(svc_id, str)
            or not (2 <= len(svc_id) <= 64)
            or "." in svc_id
            or "#" in svc_id
            or not SERVICE_ID_RE.fullmatch(svc_id)
        ):
            errors.append(
                f"'{prefix}.id' must be 2-64 lowercase alphanumeric/hyphen/underscore chars without '.' or '#'."
            )
        if not _is_non_blank_str(svc.get("name"), 1, 64):
            errors.append(f"'{prefix}.name' must be a non-empty string (1-64 chars).")
        caps = svc.get("capabilities")
        if not isinstance(caps, list) or not caps:
            errors.append(f"'{prefix}.capabilities' must be a non-empty array.")
        else:
            if len(set(caps)) != len(caps):
                errors.append(f"'{prefix}.capabilities' must contain unique values.")
            for cap in caps:
                if not isinstance(cap, str) or cap not in ALLOWED_SERVICE_CAPABILITIES:
                    errors.append(f"'{prefix}.capabilities' contains unsupported capability '{cap}'.")
        if "streaming" in svc and not isinstance(svc["streaming"], bool):
            errors.append(f"'{prefix}.streaming' must be a boolean.")
        if "supportedLanguages" in svc:
            langs = svc["supportedLanguages"]
            if not isinstance(langs, list):
                errors.append(f"'{prefix}.supportedLanguages' must be an array.")
            else:
                if len(set(langs)) != len(langs):
                    errors.append(f"'{prefix}.supportedLanguages' must contain unique codes.")
                for code in langs:
                    if not isinstance(code, str) or not (2 <= len(code) <= 16):
                        errors.append(
                            f"'{prefix}.supportedLanguages' code '{code}' must be 2-16 chars."
                        )
        valid_services.append(svc)
    return valid_services


def _validate_actions(actions: Any, errors: list[str]) -> list[dict[str, Any]]:
    if not isinstance(actions, list):
        errors.append("'actions' must be an array.")
        return []
    seen_ids: set[str] = set()
    valid_actions: list[dict[str, Any]] = []
    for i, action in enumerate(actions):
        prefix = f"actions[{i}]"
        if not isinstance(action, dict):
            errors.append(f"'{prefix}' must be an object.")
            continue
        _check_allowed_keys(action, ACTION_ALLOWED_KEYS, f"$.{prefix}", errors)
        action_id = action.get("id")
        if (
            not isinstance(action_id, str)
            or not (2 <= len(action_id) <= 64)
            or not ACTION_ID_RE.fullmatch(action_id)
        ):
            errors.append(f"'{prefix}.id' is invalid.")
        elif action_id in seen_ids:
            errors.append(f"Duplicate action id '{action_id}'.")
        else:
            seen_ids.add(action_id)

        if not _is_non_blank_str(action.get("title"), 1, 64):
            errors.append(f"'{prefix}.title' must be a non-empty string (1-64 chars).")

        if "description" in action and action["description"] is not None:
            if not isinstance(action["description"], str) or len(action["description"]) > 200:
                errors.append(f"'{prefix}.description' must be a string (max 200 chars).")

        handler = action.get("handler")
        if (
            not isinstance(handler, str)
            or not (1 <= len(handler) <= 64)
            or not HANDLER_RE.fullmatch(handler)
        ):
            errors.append(f"'{prefix}.handler' must be a valid JS identifier (1-64 chars).")

        if "contexts" in action:
            contexts = action["contexts"]
            if not isinstance(contexts, list) or not contexts:
                errors.append(f"'{prefix}.contexts' must be a non-empty array.")
            else:
                if len(set(contexts)) != len(contexts):
                    errors.append(f"'{prefix}.contexts' must contain unique values.")
                for ctx in contexts:
                    if not isinstance(ctx, str) or ctx not in ALLOWED_ACTION_CONTEXTS:
                        errors.append(f"'{prefix}.contexts' contains unsupported value '{ctx}'.")

        if "when" in action:
            when = action["when"]
            if not isinstance(when, dict):
                errors.append(f"'{prefix}.when' must be an object.")
            else:
                _check_allowed_keys(when, ACTION_WHEN_ALLOWED_KEYS, f"$.{prefix}.when", errors)
                if "hasResult" in when and not isinstance(when["hasResult"], bool):
                    errors.append(f"'{prefix}.when.hasResult' must be a boolean.")
                if "queryType" in when:
                    qt = when["queryType"]
                    if isinstance(qt, str):
                        if qt not in ALLOWED_QUERY_TYPES:
                            errors.append(f"'{prefix}.when.queryType' unsupported value '{qt}'.")
                    elif isinstance(qt, list) and qt:
                        if len(set(qt)) != len(qt):
                            errors.append(f"'{prefix}.when.queryType' must contain unique values.")
                        for item in qt:
                            if not isinstance(item, str) or item not in ALLOWED_QUERY_TYPES:
                                errors.append(
                                    f"'{prefix}.when.queryType' unsupported value '{item}'."
                                )
                    else:
                        errors.append(
                            f"'{prefix}.when.queryType' must be a query type string or non-empty array."
                        )
        valid_actions.append(action)
    return valid_actions


def _validate_options(options: Any, errors: list[str]) -> None:
    if not isinstance(options, list):
        errors.append("'options' must be an array.")
        return
    seen_keys: set[str] = set()
    for i, opt in enumerate(options):
        prefix = f"options[{i}]"
        if not isinstance(opt, dict):
            errors.append(f"'{prefix}' must be an object.")
            continue
        _check_allowed_keys(opt, OPTION_ALLOWED_KEYS, f"$.{prefix}", errors)
        key = opt.get("key")
        if not isinstance(key, str) or not (1 <= len(key) <= 64) or not OPTION_KEY_RE.fullmatch(key):
            errors.append(f"'{prefix}.key' must start with a letter and contain [A-Za-z0-9_-].")
        elif key in seen_keys:
            errors.append(f"Duplicate option key '{key}'.")
        else:
            seen_keys.add(key)

        opt_type = opt.get("type")
        if not isinstance(opt_type, str) or opt_type not in ALLOWED_OPTION_TYPES:
            errors.append(f"'{prefix}.type' must be one of {sorted(ALLOWED_OPTION_TYPES)}.")
            continue

        if not _is_non_blank_str(opt.get("title"), 1, 64):
            errors.append(f"'{prefix}.title' must be a non-empty string (1-64 chars).")
        if "description" in opt and (
            not isinstance(opt["description"], str) or len(opt["description"]) > 256
        ):
            errors.append(f"'{prefix}.description' must be a string (max 256 chars).")
        if "placeholder" in opt and (
            not isinstance(opt["placeholder"], str) or len(opt["placeholder"]) > 128
        ):
            errors.append(f"'{prefix}.placeholder' must be a string (max 128 chars).")
        if "required" in opt and not isinstance(opt["required"], bool):
            errors.append(f"'{prefix}.required' must be a boolean.")

        has_default = "default" in opt and opt["default"] is not None
        default_val = opt.get("default")

        if opt_type == "secret":
            if has_default:
                errors.append(f"'{prefix}.default' is forbidden for secret options.")
        elif opt_type == "select":
            choices = opt.get("options")
            if not isinstance(choices, list) or not choices:
                errors.append(f"'{prefix}.options' must be a non-empty array for select options.")
            else:
                seen_vals: set[str] = set()
                for ci, choice in enumerate(choices):
                    if not isinstance(choice, dict):
                        errors.append(f"'{prefix}.options[{ci}]' must be an object.")
                        continue
                    _check_allowed_keys(
                        choice, SELECT_CHOICE_ALLOWED_KEYS, f"$.{prefix}.options[{ci}]", errors
                    )
                    val = choice.get("value")
                    lbl = choice.get("label")
                    if not isinstance(val, str) or not val or not isinstance(lbl, str) or not lbl:
                        errors.append(
                            f"'{prefix}.options[{ci}]' value and label must be non-empty strings."
                        )
                    elif val in seen_vals:
                        errors.append(f"'{prefix}.options[{ci}]' duplicate value '{val}'.")
                    else:
                        seen_vals.add(val)
                if has_default and (not isinstance(default_val, str) or default_val not in seen_vals):
                    errors.append(
                        f"'{prefix}.default' must match one of the declared select option values."
                    )
        elif opt_type == "boolean":
            if has_default and not isinstance(default_val, bool):
                errors.append(f"'{prefix}.default' must be a boolean.")
        elif opt_type == "number":
            min_v = opt.get("min")
            max_v = opt.get("max")
            step_v = opt.get("step")
            if min_v is not None and not _is_number(min_v):
                errors.append(f"'{prefix}.min' must be a number.")
            if max_v is not None and not _is_number(max_v):
                errors.append(f"'{prefix}.max' must be a number.")
            if step_v is not None and (not _is_number(step_v) or step_v <= 0):
                errors.append(f"'{prefix}.step' must be a number > 0.")
            if _is_number(min_v) and _is_number(max_v) and min_v > max_v:
                errors.append(f"'{prefix}.min' must be <= max.")
            if has_default:
                if not _is_number(default_val):
                    errors.append(f"'{prefix}.default' must be a number.")
                else:
                    if _is_number(min_v) and default_val < min_v:
                        errors.append(f"'{prefix}.default' must be >= min.")
                    if _is_number(max_v) and default_val > max_v:
                        errors.append(f"'{prefix}.default' must be <= max.")
        elif opt_type in {"text", "textarea"}:
            if has_default and not isinstance(default_val, str):
                errors.append(f"'{prefix}.default' must be a string.")


def validate_manifest_dict(data: Any) -> tuple[list[str], dict[str, Any] | None]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["manifest.json root must be a JSON object."], None

    _check_allowed_keys(data, ROOT_ALLOWED_KEYS, "$", errors)

    if data.get("manifestVersion") != 1 or isinstance(data.get("manifestVersion"), bool):
        errors.append("'manifestVersion' must be 1.")
    if data.get("apiVersion") != 1 or isinstance(data.get("apiVersion"), bool):
        errors.append("'apiVersion' must be 1.")

    plugin_id = data.get("id")
    if (
        not isinstance(plugin_id, str)
        or not (3 <= len(plugin_id) <= 64)
        or ".." in plugin_id
        or "#" in plugin_id
        or not PLUGIN_ID_RE.fullmatch(plugin_id)
    ):
        errors.append(
            "'id' must be 3-64 lowercase alphanumeric reverse-DNS or kebab-case characters."
        )

    if not _is_non_blank_str(data.get("name"), 1, 64):
        errors.append("'name' must be a non-empty string (1-64 chars).")

    version = data.get("version")
    if not isinstance(version, str) or not SEMVER_RE.fullmatch(version):
        errors.append("'version' must be a valid semantic version (e.g. 1.0.0).")

    if "description" in data and (
        not isinstance(data["description"], str) or len(data["description"]) > 256
    ):
        errors.append("'description' must be a string (max 256 chars).")

    if "author" in data:
        author = data["author"]
        if isinstance(author, str):
            if not _is_non_blank_str(author, 1, 128):
                errors.append("'author' string must be 1-128 non-blank chars.")
        elif isinstance(author, dict):
            _check_allowed_keys(author, AUTHOR_ALLOWED_KEYS, "$.author", errors)
            if not _is_non_blank_str(author.get("name"), 1, 128):
                errors.append("'author.name' must be 1-128 non-blank chars.")
            if "url" in author and not _is_valid_http_uri(author["url"]):
                errors.append("'author.url' must be a valid http(s) URI.")
        else:
            errors.append("'author' must be a string or an object with 'name'.")

    if "homepage" in data and not _is_valid_http_uri(data["homepage"]):
        errors.append("'homepage' must be a valid http(s) URI.")

    if "minAppVersion" in data:
        min_app = data["minAppVersion"]
        if not isinstance(min_app, str) or not MIN_APP_VERSION_RE.fullmatch(min_app):
            errors.append("'minAppVersion' must be a valid semantic version.")

    _validate_relative_path(data.get("main"), "main", "js", 4, 128, errors)

    if "icon" in data and data["icon"] is not None:
        _validate_relative_path(data["icon"], "icon", "png", 5, 128, errors)

    services = _validate_services(data.get("services", []), errors) if "services" in data else []
    actions = _validate_actions(data.get("actions", []), errors) if "actions" in data else []

    if not services and not actions:
        errors.append("Manifest must declare at least one service or at least one action.")

    if "permissions" in data and data["permissions"] is not None:
        _validate_permissions(data["permissions"], errors)

    if "options" in data and data["options"] is not None:
        _validate_options(data["options"], errors)

    return errors, data


def _validate_png_bytes(icon_bytes: bytes, icon_path: str, errors: list[str]) -> None:
    if not icon_bytes:
        errors.append(f"Icon '{icon_path}' is empty.")
        return
    if len(icon_bytes) > MAX_ICON_BYTES:
        errors.append(
            f"Icon '{icon_path}' ({len(icon_bytes)} bytes) exceeds the {MAX_ICON_BYTES}-byte limit."
        )
    if len(icon_bytes) < 24 or not icon_bytes.startswith(PNG_SIGNATURE) or icon_bytes[12:16] != b"IHDR":
        errors.append(f"Icon '{icon_path}' is not a valid PNG image.")
        return
    width, height = struct.unpack(">II", icon_bytes[16:24])
    if width < 1 or height < 1 or width > MAX_ICON_PIXEL_DIMENSION or height > MAX_ICON_PIXEL_DIMENSION:
        errors.append(
            f"Icon '{icon_path}' dimensions ({width}x{height}) exceed {MAX_ICON_PIXEL_DIMENSION}x{MAX_ICON_PIXEL_DIMENSION} px."
        )


def _validate_entry_script_bytes(
    script_bytes: bytes,
    script_path: str,
    manifest: dict[str, Any],
    errors: list[str],
) -> None:
    if not script_bytes:
        errors.append(f"Entry script '{script_path}' is empty.")
        return
    if len(script_bytes) > MAX_SINGLE_FILE_BYTES:
        errors.append(
            f"Entry script '{script_path}' ({len(script_bytes)} bytes) exceeds {MAX_SINGLE_FILE_BYTES} bytes."
        )
    try:
        source = script_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"Entry script '{script_path}' is not valid UTF-8: {exc}")
        return

    services = manifest.get("services") or []
    if services:
        is_streaming = bool(isinstance(services[0], dict) and services[0].get("streaming"))
        if is_streaming:
            if not re.search(r"\basync\s+function\s*\*\s*translate\b", source):
                errors.append(
                    f"Entry script '{script_path}' must declare 'async function* translate(query)' when streaming is true."
                )
        else:
            if not re.search(
                r"\bfunction\s*\*?\s+translate\b|\b(?:const|let|var)\s+translate\s*=", source
            ):
                errors.append(
                    f"Entry script '{script_path}' must declare a 'translate' function for declared services."
                )

    actions = manifest.get("actions") or []
    for action in actions:
        if not isinstance(action, dict):
            continue
        handler = action.get("handler")
        if isinstance(handler, str) and HANDLER_RE.fullmatch(handler):
            escaped = re.escape(handler)
            pattern = rf"\bfunction\s+{escaped}\b|\b(?:const|let|var)\s+{escaped}\s*="
            if not re.search(pattern, source):
                errors.append(
                    f"Entry script '{script_path}' is missing declared action handler '{handler}'."
                )


def _validate_directory(plugin_dir: Path) -> list[str]:
    errors: list[str] = []
    if plugin_dir.is_symlink():
        return [f"Plugin directory itself must not be a symlink: {plugin_dir}"]

    resolved_root = plugin_dir.resolve()
    entry_count = 0
    total_bytes = 0

    for root, dirs, files in os.walk(plugin_dir, followlinks=False):
        root_path = Path(root)
        # Skip .git metadata if user validates inside a repo checkout, but still reject symlinks.
        for d in list(dirs):
            d_path = root_path / d
            if d_path.is_symlink():
                errors.append(f"Symbolic link is not allowed: {d_path.relative_to(plugin_dir)}")
                dirs.remove(d)
                continue
            if d in IGNORED_PACK_NAMES:
                dirs.remove(d)
                continue
        for f in files:
            if f in IGNORED_PACK_NAMES or f.startswith("._"):
                continue
            f_path = root_path / f
            rel = f_path.relative_to(plugin_dir)
            if f_path.is_symlink():
                errors.append(f"Symbolic link is not allowed: {rel}")
                continue
            entry_count += 1
            size = f_path.stat().st_size
            total_bytes += size
            if size > MAX_SINGLE_FILE_BYTES:
                errors.append(f"File '{rel}' ({size} bytes) exceeds {MAX_SINGLE_FILE_BYTES}-byte limit.")

    if entry_count > MAX_ENTRY_COUNT:
        errors.append(f"Plugin contains {entry_count} files, exceeding limit of {MAX_ENTRY_COUNT}.")
    if total_bytes > MAX_EXTRACTED_TOTAL_BYTES:
        errors.append(
            f"Plugin total size ({total_bytes} bytes) exceeds {MAX_EXTRACTED_TOTAL_BYTES}-byte limit."
        )

    manifest_path = plugin_dir / "manifest.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        errors.append("Missing manifest.json at plugin root.")
        return errors

    try:
        manifest_raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"Invalid manifest.json: {exc}")
        return errors

    manifest_errors, manifest = validate_manifest_dict(manifest_raw)
    errors.extend(manifest_errors)
    if manifest is None:
        return errors

    main_rel = manifest.get("main")
    if isinstance(main_rel, str):
        main_path = (plugin_dir / main_rel).resolve()
        if not main_path.is_relative_to(resolved_root):
            errors.append(f"Entry script path escapes plugin root: {main_rel}")
        elif not main_path.is_file() or (plugin_dir / main_rel).is_symlink():
            errors.append(f"Entry script not found: {main_rel}")
        else:
            _validate_entry_script_bytes(main_path.read_bytes(), main_rel, manifest, errors)

    icon_rel = manifest.get("icon")
    if isinstance(icon_rel, str):
        icon_path = (plugin_dir / icon_rel).resolve()
        if not icon_path.is_relative_to(resolved_root):
            errors.append(f"Icon path escapes plugin root: {icon_rel}")
        elif not icon_path.is_file() or (plugin_dir / icon_rel).is_symlink():
            errors.append(f"Icon file not found: {icon_rel}")
        else:
            _validate_png_bytes(icon_path.read_bytes(), icon_rel, errors)

    return errors


def _validate_archive(archive_path: Path) -> list[str]:
    errors: list[str] = []
    if archive_path.is_symlink():
        return [f"Archive must not be a symlink: {archive_path}"]
    archive_size = archive_path.stat().st_size
    if archive_size > MAX_ARCHIVE_BYTES:
        errors.append(
            f"Archive ({archive_size} bytes) exceeds {MAX_ARCHIVE_BYTES}-byte limit."
        )

    try:
        zf = zipfile.ZipFile(archive_path, "r")
    except (OSError, zipfile.BadZipFile) as exc:
        return [f"Invalid .edictplugin ZIP archive: {exc}"]

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ENTRY_COUNT:
            errors.append(f"Archive contains {len(infos)} entries, exceeding limit of {MAX_ENTRY_COUNT}.")

        total_uncompressed = 0
        entries_by_name: dict[str, zipfile.ZipInfo] = {}

        for info in infos:
            name = info.filename
            if name.startswith("/") or "\\" in name:
                errors.append(f"Rejected unsafe archive entry (absolute/backslash): {name}")
                continue
            parts = [p for p in name.split("/") if p]
            if any(p in {".", ".."} for p in parts):
                errors.append(f"Rejected unsafe archive entry (path traversal): {name}")
                continue
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                errors.append(f"Symbolic link is not allowed in archive: {name}")
                continue
            if info.file_size > MAX_SINGLE_FILE_BYTES:
                errors.append(
                    f"Archive entry '{name}' ({info.file_size} bytes) exceeds {MAX_SINGLE_FILE_BYTES}-byte limit."
                )
            total_uncompressed += info.file_size
            entries_by_name[name] = info

        if total_uncompressed > MAX_EXTRACTED_TOTAL_BYTES:
            errors.append(
                f"Archive extracted size ({total_uncompressed} bytes) exceeds {MAX_EXTRACTED_TOTAL_BYTES}-byte limit."
            )

        if "manifest.json" not in entries_by_name:
            errors.append("Missing manifest.json at archive root.")
            return errors

        try:
            manifest_raw = json.loads(zf.read("manifest.json").decode("utf-8"))
        except (KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            errors.append(f"Invalid manifest.json in archive: {exc}")
            return errors

        manifest_errors, manifest = validate_manifest_dict(manifest_raw)
        errors.extend(manifest_errors)
        if manifest is None:
            return errors

        main_rel = manifest.get("main")
        if isinstance(main_rel, str):
            if main_rel not in entries_by_name:
                errors.append(f"Entry script not found in archive: {main_rel}")
            else:
                _validate_entry_script_bytes(zf.read(main_rel), main_rel, manifest, errors)

        icon_rel = manifest.get("icon")
        if isinstance(icon_rel, str):
            if icon_rel not in entries_by_name:
                errors.append(f"Icon file not found in archive: {icon_rel}")
            else:
                _validate_png_bytes(zf.read(icon_rel), icon_rel, errors)

    return errors


def validate_plugin(target: Path) -> list[str]:
    if not target.exists():
        return [f"Path does not exist: {target}"]
    if target.is_dir():
        return _validate_directory(target)
    if target.is_file():
        return _validate_archive(target)
    return [f"Unsupported path type: {target}"]


def _slugify(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", raw.strip().lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    if len(slug) < 2:
        return "my-plugin"
    return slug[:40].rstrip("-") or "my-plugin"


def _build_template(template: str, plugin_id: str, display_name: str, slug: str) -> tuple[dict[str, Any], str]:
    base_manifest: dict[str, Any] = {
        "manifestVersion": 1,
        "apiVersion": 1,
        "id": plugin_id,
        "name": display_name,
        "version": "1.0.0",
        "main": "main.js",
    }

    if template == "service":
        manifest = {
            **base_manifest,
            "description": f"{display_name} translation service plugin.",
            "permissions": {
                "network": [
                    {
                        "scope": "public-https",
                        "origin": "https://api.example.com",
                        "methods": ["POST"],
                        "paths": ["/v1/translate"],
                        "reason": "Send translation requests to the configured API.",
                    }
                ]
            },
            "services": [
                {
                    "id": slug,
                    "name": display_name,
                    "capabilities": ["translate"],
                }
            ],
            "actions": [],
            "options": [
                {
                    "key": "apiKey",
                    "type": "secret",
                    "title": "API Key",
                    "required": True,
                    "placeholder": "sk-...",
                }
            ],
        }
        main_js = (
            "async function translate(query) {\n"
            "  const response = await fetch(\"https://api.example.com/v1/translate\", {\n"
            "    method: \"POST\",\n"
            "    headers: { \"Content-Type\": \"application/json\" },\n"
            "    body: JSON.stringify({ text: query.text, from: query.from, to: query.to }),\n"
            "    auth: { type: \"bearer\", secret: \"apiKey\" },\n"
            "    signal: query.signal,\n"
            "  });\n"
            "  if (!response.ok) {\n"
            "    throw new Error(`Request failed (HTTP ${response.status})`);\n"
            "  }\n"
            "  const data = await response.json();\n"
            "  return { text: String(data.translatedText || \"\"), detectedLanguage: data.detectedLanguage };\n"
            "}\n"
        )
        return manifest, main_js

    if template == "dictionary":
        manifest = {
            **base_manifest,
            "description": f"{display_name} structured dictionary plugin.",
            "permissions": {
                "network": [
                    {
                        "scope": "public-https",
                        "origin": "https://api.dictionaryapi.dev",
                        "methods": ["GET"],
                        "paths": ["/api/v2/entries/"],
                        "reason": "Fetch dictionary definitions and phonetics.",
                    }
                ]
            },
            "services": [
                {
                    "id": slug,
                    "name": display_name,
                    "capabilities": ["dictionary"],
                    "supportedLanguages": ["en"],
                }
            ],
            "actions": [],
        }
        main_js = (
            "async function translate(query) {\n"
            "  const word = query.text.trim();\n"
            "  if (!word) return { text: \"\" };\n"
            "  const res = await fetch(`https://api.dictionaryapi.dev/api/v2/entries/en/${encodeURIComponent(word)}`, {\n"
            "    method: \"GET\",\n"
            "    signal: query.signal,\n"
            "  });\n"
            "  if (res.status === 404) return { text: `No entry found for \"${word}\".` };\n"
            "  if (!res.ok) throw new Error(`Dictionary request failed (HTTP ${res.status})`);\n"
            "  const entries = await res.json();\n"
            "  const entry = Array.isArray(entries) ? entries[0] : undefined;\n"
            "  const phonetics = (entry?.phonetics || [])\n"
            "    .map((p) => ({ text: typeof p.text === \"string\" ? p.text.trim().replace(/^\\/+|\\/+$/g, \"\") : \"\" }))\n"
            "    .filter((p) => p.text.length > 0);\n"
            "  const definitions = (entry?.meanings || []).map((m) => ({\n"
            "    partOfSpeech: m.partOfSpeech,\n"
            "    meanings: (m.definitions || []).map((d) => d.definition).filter(Boolean),\n"
            "  }));\n"
            "  return {\n"
            "    text: definitions[0]?.meanings[0] || word,\n"
            "    detectedLanguage: \"en\",\n"
            "    dictionary: { word: entry?.word || word, phonetics, definitions },\n"
            "  };\n"
            "}\n"
        )
        return manifest, main_js

    if template == "action":
        manifest = {
            **base_manifest,
            "description": f"{display_name} action plugin.",
            "permissions": {
                "storage": True,
                "ui": True,
            },
            "actions": [
                {
                    "id": f"{slug}-action",
                    "title": display_name,
                    "handler": "runAction",
                    "contexts": ["query-result"],
                    "when": {
                        "hasResult": True,
                        "queryType": "word",
                    },
                }
            ],
        }
        main_js = (
            "async function runAction(context) {\n"
            "  const word = context.text.trim();\n"
            "  const items = (await easydict.storage.get(\"items\")) || [];\n"
            "  items.unshift({ word, translation: context.result?.text || \"\", savedAt: new Date().toISOString() });\n"
            "  await easydict.storage.set(\"items\", items);\n"
            "  await easydict.ui.showToast(`Saved \"${word}\"`, \"success\");\n"
            "}\n"
        )
        return manifest, main_js

    if template == "streaming":
        manifest = {
            **base_manifest,
            "description": f"{display_name} streaming translation plugin.",
            "permissions": {
                "network": [
                    {
                        "scope": "loopback",
                        "origin": "http://127.0.0.1:11434",
                        "methods": ["POST"],
                        "paths": ["/api/generate"],
                        "reason": "Stream translations from a local Ollama server.",
                    }
                ]
            },
            "services": [
                {
                    "id": slug,
                    "name": display_name,
                    "capabilities": ["translate"],
                    "streaming": True,
                }
            ],
            "actions": [],
            "options": [
                {
                    "key": "model",
                    "type": "text",
                    "title": "Model",
                    "default": "qwen2.5:7b",
                    "required": True,
                }
            ],
        }
        main_js = (
            "async function* translate(query) {\n"
            "  const model = easydict.options.getString(\"model\") || \"qwen2.5:7b\";\n"
            "  const stream = easydict.http.stream(\"http://127.0.0.1:11434/api/generate\", {\n"
            "    method: \"POST\",\n"
            "    headers: { \"Content-Type\": \"application/json\" },\n"
            "    body: JSON.stringify({\n"
            "      model,\n"
            "      prompt: `Translate to ${query.to}:\\n${query.text}`,\n"
            "      stream: true,\n"
            "    }),\n"
            "    signal: query.signal,\n"
            "  });\n"
            "  let buffer = \"\";\n"
            "  for await (const chunk of stream) {\n"
            "    buffer += chunk;\n"
            "    const lines = buffer.split(\"\\n\");\n"
            "    buffer = lines.pop() ?? \"\";\n"
            "    for (const line of lines) {\n"
            "      if (!line.trim()) continue;\n"
            "      const data = JSON.parse(line);\n"
            "      if (data.response) yield { delta: data.response };\n"
            "    }\n"
            "  }\n"
            "}\n"
        )
        return manifest, main_js

    raise ValueError(f"Unknown template: {template}")


def cmd_init(args: argparse.Namespace) -> int:
    target_dir = Path(args.dir)
    if target_dir.exists() and any(target_dir.iterdir()) and not args.force:
        print(f"Error: target directory '{target_dir}' already exists and is not empty (use --force to overwrite).", file=sys.stderr)
        return 1

    slug = _slugify(target_dir.name)
    plugin_id = args.id or f"com.example.{slug}"
    display_name = args.name or " ".join(part.capitalize() for part in slug.split("-"))

    manifest, main_js = _build_template(args.template, plugin_id, display_name, slug)
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (target_dir / "main.js").write_text(main_js, encoding="utf-8")

    errors = validate_plugin(target_dir)
    if errors:
        for err in errors:
            print(f"Error: {err}", file=sys.stderr)
        return 1

    print(f"Initialized {args.template} plugin at {target_dir} ({plugin_id})")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    target = Path(args.path)
    errors = validate_plugin(target)
    if errors:
        print(f"FAIL: {target} ({len(errors)} issue(s))", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print(f"PASS: {target}")
    return 0


def cmd_pack(args: argparse.Namespace) -> int:
    source_dir = Path(args.dir)
    if not source_dir.is_dir():
        print(f"Error: '{source_dir}' is not a directory.", file=sys.stderr)
        return 1

    errors = validate_plugin(source_dir)
    if errors:
        print(f"Cannot pack invalid plugin '{source_dir}':", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    resolved_source = source_dir.resolve()
    output_path = (
        Path(args.output)
        if args.output
        else resolved_source.parent / f"{resolved_source.name}.edictplugin"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    files_to_pack: list[tuple[Path, str]] = []
    for root, dirs, files in os.walk(source_dir, followlinks=False):
        root_path = Path(root)
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_PACK_NAMES)
        for f in sorted(files):
            if f in IGNORED_PACK_NAMES or f.startswith("._"):
                continue
            f_path = root_path / f
            if f_path.is_symlink():
                print(f"Error: refusing to pack symlink '{f_path.relative_to(source_dir)}'.", file=sys.stderr)
                return 1
            arcname = f_path.relative_to(source_dir).as_posix()
            files_to_pack.append((f_path, arcname))

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{output_path.name}.",
        suffix=".tmp",
        dir=output_path.parent,
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for f_path, arcname in files_to_pack:
                zf.write(f_path, arcname=arcname)

        archive_errors = validate_plugin(tmp_path)
        if archive_errors:
            print("Error: packed archive failed validation:", file=sys.stderr)
            for err in archive_errors:
                print(f"  - {err}", file=sys.stderr)
            return 1

        os.replace(tmp_path, output_path)
    finally:
        tmp_path.unlink(missing_ok=True)

    print(f"Packed {len(files_to_pack)} file(s) -> {output_path} ({output_path.stat().st_size} bytes)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="easydict-plugin",
        description="Scaffold, validate, and pack Easydict plugins (.edictplugin).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_init = subparsers.add_parser("init", help="Scaffold a new Easydict plugin folder.")
    p_init.add_argument("dir", help="Target directory for the new plugin.")
    p_init.add_argument(
        "--template",
        choices=("service", "dictionary", "action", "streaming"),
        default="service",
        help="Plugin template to scaffold (default: service).",
    )
    p_init.add_argument("--id", help="Explicit plugin ID (e.g. com.example.my-plugin).")
    p_init.add_argument("--name", help="Explicit display name.")
    p_init.add_argument("--force", action="store_true", help="Overwrite an existing non-empty directory.")
    p_init.set_defaults(func=cmd_init)

    p_validate = subparsers.add_parser(
        "validate", help="Validate a plugin folder or .edictplugin archive."
    )
    p_validate.add_argument("path", help="Path to a plugin directory or .edictplugin archive.")
    p_validate.set_defaults(func=cmd_validate)

    p_pack = subparsers.add_parser(
        "pack", help="Validate and pack a plugin folder into a .edictplugin archive."
    )
    p_pack.add_argument("dir", help="Plugin directory to pack.")
    p_pack.add_argument("-o", "--output", help="Output .edictplugin path.")
    p_pack.set_defaults(func=cmd_pack)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
