# Easydict Plugins Registry

English | [简体中文](./README_CN.md)

Official and community plugin registry for [Easydict](https://github.com/tisfeng/Easydict).

> **New to plugin development?** Start with the [Plugin Development Guide (`docs/DEVELOPMENT.md`)](./docs/DEVELOPMENT.md) — covers quick start, `manifest.json` reference, runtime JS APIs, 4 copy-paste templates, and troubleshooting.

See [permission migration](./docs/DEVELOPMENT.md#25-permissions) before upgrading. Storage and signing need no flags. Only user-triggered Actions can use interactive APIs.

## Developer Documentation

- **[Plugin Development Guide](./docs/DEVELOPMENT.md)** ([简体中文](./docs/DEVELOPMENT_CN.md)) — complete beginner-to-PR walkthrough, full API reference, templates, and FAQ
- [Manifest JSON Schema](./schema/manifest.schema.json) & [TypeScript Definitions (`easydict.d.ts`)](./schema/easydict.d.ts)
- [Plugin Submission & Security Baseline](./docs/agents/plugin-submission-and-security.md)

## Repository Structure

```text
easydict-plugins/
├── docs/
│   ├── DEVELOPMENT.md        # Plugin development guide & API reference (EN)
│   ├── DEVELOPMENT_CN.md     # Plugin development guide & API reference (ZH)
│   └── agents/               # Contributor guidelines, security baseline, and CI docs
├── plugins/                  # Plugin source directories (plugins/<plugin-id>/)
├── packages/                 # Packed .edictplugin archives (<id>-<version>.edictplugin)
├── registry/
│   └── registry.json         # Marketplace index consumed by Easydict
├── schema/
│   ├── manifest.schema.json  # JSON Schema for manifest.json
│   └── easydict.d.ts         # TypeScript definitions for the Easydict Plugin SDK
├── scripts/
│   ├── easydict-plugin.py    # Zero-dependency plugin validator & packer CLI
│   └── build-registry.py     # Validates plugins, builds packages, and updates registry.json
└── .github/workflows/
    ├── pr-check.yml          # Validates PR plugin submissions
    └── publish-registry.yml  # Rebuilds packages and registry.json on push to main
```

## Included Example Plugins

| Plugin ID | Category | Description |
| --- | --- | --- |
| `app.easydict.example.custom-translator` | `translation` | HTTP/HTTPS translation service with customizable Base URL, host-injected Bearer auth, and options |
| `app.easydict.example.dictionary` | `dictionary` | Structured dictionary service returning phonetics and definitions |
| `app.easydict.example.local-llm` | `translation` | Streaming translation service for a customizable Ollama endpoint (local, LAN, or HTTPS) |
| `app.easydict.example.signed-translator` | `translation` | Signature-based translation service using host-side HMAC-SHA256 signing |
| `app.easydict.example.uppercase` | `translation` | Minimal offline example plugin that converts text to uppercase |
| `app.easydict.example.vocabulary-action` | `action` | Action plugin that saves words to isolated plugin storage |

## Local Development & Verification

Scaffold a new plugin (`service`, `dictionary`, `action`, or `streaming`):

```bash
python3 scripts/easydict-plugin.py init plugins/<plugin-id> --template service --id <plugin-id> --name "<Display Name>"
```

Validate a single plugin:

```bash
python3 scripts/easydict-plugin.py validate plugins/<plugin-id>
```

Validate all plugins without modifying generated artifacts:

```bash
python3 scripts/build-registry.py --check
```

Build new archives and update the index. Unchanged packages retain their original bytes. Bump the version when contents change.

```bash
python3 scripts/build-registry.py
```
