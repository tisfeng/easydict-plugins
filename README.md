# Easydict Plugins Registry

English | [简体中文](./README_CN.md)

Official and community plugin registry for [Easydict](https://github.com/tisfeng/Easydict).

## Repository Structure

```text
easydict-plugins/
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
| `app.easydict.example.custom-translator` | `translation` | HTTPS translation service using host-injected Bearer auth and options |
| `app.easydict.example.dictionary` | `dictionary` | Structured dictionary service returning phonetics and definitions |
| `app.easydict.example.local-llm` | `translation` | Loopback streaming translation service for a local Ollama server |
| `app.easydict.example.signed-translator` | `translation` | Signature-based translation service using host-side HMAC-SHA256 signing |
| `app.easydict.example.uppercase` | `translation` | Minimal offline example plugin that converts text to uppercase |
| `app.easydict.example.vocabulary-action` | `action` | Action plugin that saves words to isolated plugin storage |

## Local Development & Verification

Validate a single plugin:

```bash
python3 scripts/easydict-plugin.py validate plugins/<plugin-id>
```

Validate all plugins without modifying generated artifacts:

```bash
python3 scripts/build-registry.py --check
```

Rebuild all `.edictplugin` archives and `registry/registry.json`:

```bash
python3 scripts/build-registry.py
```
