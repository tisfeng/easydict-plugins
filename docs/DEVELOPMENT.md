# Easydict Plugin Development Guide (API v1)

English | [简体中文](./DEVELOPMENT_CN.md)

This guide walks you from zero to a published [Easydict](https://github.com/tisfeng/Easydict) plugin. It covers the complete workflow, every `manifest.json` field, every runtime JavaScript API, 4 copy-paste templates, and troubleshooting tips.

- Manifest JSON Schema (Draft 2020-12): [`../schema/manifest.schema.json`](../schema/manifest.schema.json)
- TypeScript SDK definitions (API v1): [`../schema/easydict.d.ts`](../schema/easydict.d.ts)
- Submission & security review baseline: [`agents/plugin-submission-and-security.md`](agents/plugin-submission-and-security.md)
- Validation & CI details: [`agents/validation-and-ci.md`](agents/validation-and-ci.md)

> [!TIP]
> You do **not** need Xcode, Swift, or Node.js to build an Easydict plugin. A plugin is simply a folder containing `manifest.json` and a self-contained UTF-8 `main.js` (plus an optional PNG icon). All CLI tools in `scripts/` use Python 3.12+ standard library only.

---

## 1. Quick Start

### Step 1: Scaffold a plugin with `init`

Clone or download this repository, then run `scripts/easydict-plugin.py init`:

```bash
# Available templates: service | dictionary | action | streaming
python3 scripts/easydict-plugin.py init plugins/com.example.my-translator \
  --template service \
  --id com.example.my-translator \
  --name "My Translator"
```

This creates:

```text
plugins/com.example.my-translator/
├── manifest.json   # Metadata, permissions, services/actions, and settings UI
└── main.js         # Entry script implementing translate() or actions[].handler
```

> [!IMPORTANT]
> Use your own reverse-DNS or kebab-case ID (e.g. `com.<you>.<slug>` or `io.github.<user>.<slug>`), and make sure the directory name matches `manifest.json`'s `id`. **Never** use the `app.easydict.*` prefix — it is reserved for official plugins and automatically marked `verified: true`.

If you want editor autocompletion and type checking inside this repo, add:
- `"$schema": "../../schema/manifest.schema.json"` at the top of `manifest.json`
- `/// <reference path="../../schema/easydict.d.ts" />` at the top of `main.js`

### Step 2: Debug locally with Hot Reload

You can run and iterate on your plugin directly inside Easydict without repacking on every edit:

1. Open Easydict → **Manage Plugins** → **Developer** → **Link Local Development Folder (Hot Reload)…**.
2. Select your plugin folder (e.g. `plugins/com.example.my-translator`).
3. Review the permission prompt and enable the plugin in Easydict's service list (newly installed plugins start disabled by default).
4. After editing `main.js` or `manifest.json`, click **Reload Plugin** on the plugin row to reload changes immediately.
5. Check diagnostic output from `easydict.log` / `console` in `logs/plugins/<plugin-id>.log`.

### Step 3: Validate locally

```bash
# Validate your plugin folder
python3 scripts/easydict-plugin.py validate plugins/com.example.my-translator

# Optional: static type check if TypeScript CLI (`tsc`) is installed
tsc --noEmit --allowJs --checkJs --lib es2022 --target es2022 plugins/com.example.my-translator/main.js
```

### Step 4: Pack into `.edictplugin` (for local sharing)

```bash
python3 scripts/easydict-plugin.py pack plugins/com.example.my-translator \
  -o ./com.example.my-translator-1.0.0.edictplugin

# Validate the packed archive as well
python3 scripts/easydict-plugin.py validate ./com.example.my-translator-1.0.0.edictplugin
```

Anyone can drag or import a `.edictplugin` archive into Easydict.

### Step 5: Submit a PR to the Marketplace

1. Place your source files under `plugins/<plugin-id>/` (one plugin per PR).
2. Run both PR checks locally:
   ```bash
   python3 scripts/easydict-plugin.py validate plugins/<plugin-id>
   python3 scripts/build-registry.py --check
   ```
3. Do **not** commit `packages/*.edictplugin` or `registry/registry.json`. After your PR is merged into `main`, [`.github/workflows/publish-registry.yml`](../.github/workflows/publish-registry.yml) rebuilds packages and updates the index automatically.
4. In your PR description, briefly explain what the plugin does, what permissions it requests and why, and what you tested in Easydict.

See [`agents/plugin-submission-and-security.md`](agents/plugin-submission-and-security.md) for the full review checklist.

---

## 2. `manifest.json` Reference

### 2.1 Top-Level Fields

| Field | Type | Required | Description / Constraints |
| --- | --- | --- | --- |
| `$schema` | `string` | No | Optional JSON Schema path (e.g. `"../../schema/manifest.schema.json"`). |
| `manifestVersion` | `1` | Yes | Fixed to `1`. |
| `apiVersion` | `1` | Yes | Fixed to `1` (public API v1). |
| `id` | `string` | Yes | Unique ID, 3–64 chars, `^[a-z0-9][a-z0-9.-]{1,62}[a-z0-9]$`, no `..` or `#`. Must match directory name. `app.easydict.*` is reserved. |
| `name` | `string` | Yes | Display name shown in Easydict (1–64 chars). |
| `version` | `string` | Yes | SemVer string (e.g. `"1.0.0"`, `"1.2.0-beta.1"`). Must be incremented on updates. |
| `description` | `string` | No | Short summary (max 256 chars). |
| `author` | `string \| { name, url? }` | No | Author name (1–128 chars) or object with optional `http(s)` `url`. |
| `homepage` | `string` | No | Optional documentation or repository `http(s)` URL. |
| `minAppVersion` | `string` | No | Minimum Easydict version (SemVer without build metadata). |
| `main` | `string` | Yes | Relative path to UTF-8 JS entry file (e.g. `"main.js"`). No leading `/`, `\`, or `..`. |
| `icon` | `string` | No | Optional relative PNG path (≤ 512 KB, ≤ 512×512 px). Falls back to SF Symbol if omitted. |
| `permissions` | `object` | No | Explicit permission declarations. Default is deny-all (offline, no extended APIs). |
| `services` | `array` | Conditional | Up to **1** service definition. Required unless `actions` has at least 1 item. |
| `actions` | `array` | Conditional | 1+ action definitions. Required unless `services` has at least 1 item. |
| `options` | `array` | No | Declarative settings form rendered natively by Easydict in SwiftUI. |

### 2.2 `services[]`

Maximum 1 entry per plugin.

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | Yes | Service ID within the plugin (2–64 chars, lowercase alphanumeric, `-`, `_`; no `.` or `#`). |
| `name` | `string` | Yes | Name shown in service lists and result cards (1–64 chars). |
| `capabilities` | `string[]` | Yes | Non-empty unique array of `"translate"` and/or `"dictionary"`. |
| `streaming` | `boolean` | No | Default `false`. Set `true` when `translate(query)` is an `async function*` yielding `{ delta }` chunks. |
| `supportedLanguages` | `string[]` | No | Optional unique BCP-47 language codes (2–16 chars each, e.g. `["en", "zh-Hans"]`). Omit to accept all Easydict languages. |

### 2.3 `actions[]`

Action plugins appear on query result cards (e.g. save to wordbook, export, run post-processing).

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | Yes | Unique action ID within the plugin (2–64 chars, lowercase alphanumeric, `.`, `_`, `-`). |
| `title` | `string` | Yes | Menu/button label shown to users (1–64 chars). |
| `description` | `string` | No | Optional tooltip or settings description (max 200 chars). |
| `handler` | `string` | Yes | Top-level JS function name (`^[A-Za-z_$][A-Za-z0-9_$]*$`) invoked when triggered. |
| `contexts` | `string[]` | No | Default `["query-result"]`. `"query-result"` (and alias `"result"`) are active; `"input-text"` and `"selection"` are reserved for future surfaces. |
| `when` | `object` | No | Host-evaluated visibility condition: `{ hasResult?: boolean, queryType?: QueryType \| QueryType[] }`, where `QueryType` is `"word" \| "sentence" \| "paragraph" \| "text"`. |

### 2.4 `options[]`

Each item renders a native SwiftUI control in Easydict's plugin settings panel.

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `key` | `string` | Yes | Unique key (`^[A-Za-z][A-Za-z0-9_-]*$`, 1–64 chars) used with `easydict.options` or `fetch` `auth.secret` / `{ secretRef }`. |
| `type` | `string` | Yes | `"text" \| "secret" \| "boolean" \| "select" \| "number" \| "textarea"`. **`"secret"` is stored in macOS Keychain.** |
| `title` | `string` | Yes | Field label (1–64 chars). |
| `description` | `string` | No | Helper text below the control (max 256 chars). |
| `required` | `boolean` | No | Default `false`. |
| `placeholder` | `string` | No | Placeholder text (max 128 chars). |
| `default` | `string \| number \| boolean` | No | Default value matching `type`. **Forbidden when `type` is `"secret"`.** |
| `options` | `{ value, label }[]` | For `select` | Non-empty choices with unique `value`. |
| `min` / `max` / `step` | `number` | No | Optional bounds and positive increment step when `type` is `"number"`. |

### 2.5 `permissions`

Everything defaults to **denied / offline**. Declare only what your plugin actually uses:

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `network` | `boolean` | `false` | Enables outbound `http://` and `https://` requests through the host proxy (`fetch` and `easydict.http.stream`). Supports public APIs, user-configured Base URLs / relays, LAN services, and local Ollama. **Easydict's own local HTTP (`VaporServer`) port is always unconditionally blocked** (including across redirects and DNS resolution). |
| `secrets.signing` | `string[]` | `[]` | Enables host-side cryptographic helpers in `easydict.crypto`: `"hmac-sha256"`, `"sha256"`, `"md5"`. |
| `secrets.allowDirectRead` | `boolean` | `false` | High-risk opt-in allowing `easydict.options.getSecret(key)` to read this plugin's own Keychain secrets. Triggers a prominent install warning. |
| `secrets.directReadReason` | `string` | — | **Required** (1–200 chars) when `allowDirectRead` is `true`. Shown to users during installation. |
| `storage` | `boolean` | `false` | Enables isolated per-plugin persistent KV storage (`easydict.storage`). |
| `ui` | `boolean` | `false` | Enables controlled host UI feedback (`easydict.ui.showToast`, `showText`, `query`). |
| `clipboard` | `boolean` | `false` | Enables write-only clipboard access (`easydict.clipboard.writeText`). Reading the clipboard is never exposed. |
| `services` | `boolean` | `false` | Enables calling Easydict built-in services (`easydict.services`), gated by explicit user approval. Plugins cannot call other plugins. |
| `vocabulary` | `boolean` | `false` | Enables adding entries to the user's vocabulary collection (`easydict.vocabulary.add`). |
| `context` | `boolean` | `false` | Reserved for extended query/action context metadata. Basic query fields and `result` snapshots are already provided to result-surface actions without declaring this permission. |

> [!NOTE]
> The boolean `"network": true` model replaces the earlier `origin` / `methods` / `paths` / `scope` rule array. That makes plugins that let users configure a custom `baseUrl` (API relays, self-hosted LLMs, local Ollama, enterprise endpoints) much simpler to write and use.
> In `registry/registry.json`, `scripts/build-registry.py` currently summarizes `"network": true` as `"permissionsSummary": { "network": ["*"] }` (and `[]` when offline) for compatibility with Easydict's `PluginMarketplacePermissionsSummary.network: [String]` decoder.

### 2.6 Package & Resource Limits

| Constraint | Limit |
| --- | --- |
| `.edictplugin` archive size | ≤ 10 MB |
| Total extracted size | ≤ 20 MB |
| Single file size (including `main.js`) | ≤ 5 MB |
| Total files / archive entries | ≤ 256 |
| PNG icon (`icon`) | Valid PNG, ≤ 512 KB, ≤ 512×512 px |
| Paths | Relative only; no symlinks, `/`, `\`, or `..` |
| Ignored during pack | `.DS_Store`, `__MACOSX`, `.git`, `._*` |

---

## 3. Runtime Environment & JS API Reference

Plugins run inside an isolated macOS XPC sandbox (`PluginRunner.xpc`) backed by native **JavaScriptCore (ES2022+)**.

- **Available standard Web APIs**: `fetch`, `console` (`log`, `info`, `warn`, `error`), `URL`, `URLSearchParams`, `TextEncoder`, `TextDecoder`, `atob`, `btoa`, `setTimeout`, `clearTimeout`, `AbortController`, `AbortSignal`.
- **Not available (do NOT use)**:
  - Browser/DOM globals: `window`, `document`, `localStorage`, `XMLHttpRequest`, `WebSocket`.
  - Node.js built-ins: `fs`, `path`, `os`, `child_process`, `http`, `https`, `crypto`, `Buffer`, `process`, `require`.
  - Direct filesystem access, shell execution, raw sockets, or ESM `import`/`export` module loading (bundle to one readable `main.js` if you use TypeScript or pure-JS helpers).

### 3.1 Entry Points

#### Standard Service: `translate(query)`

```js
async function translate(query) {
  return {
    text: "Hello",
    detectedLanguage: "zh-Hans",
    // Optional structured dictionary payload:
    dictionary: {
      word: "hello",
      phonetics: [{ text: "həˈloʊ", accent: "US", audioUrl: "https://..." }],
      definitions: [{ partOfSpeech: "int.", meanings: ["used as a greeting"], examples: ["Hello!"] }],
      forms: [{ name: "plural", value: "hellos" }],
      examples: [{ source: "Hello, world!", target: "你好，世界！" }],
      synonyms: ["hi", "hey"],
      antonyms: ["goodbye"],
    },
  };
}
```

`query` (`PluginQuery`):

| Field | Type | Description |
| --- | --- | --- |
| `text` | `string` | Source text to translate or look up. |
| `from` | `string` | Source language code (e.g. `"en"`, `"zh-Hans"`), or `"auto"`. |
| `to` | `string` | Target language code. |
| `context` | `object?` | `{ isWord?: boolean, queryType?: "word" \| "sentence" \| "paragraph" \| "text", appLocale?: string }`. |
| `signal` | `AbortSignal?` | Triggered when the user cancels or starts a newer query. |

#### Streaming Service: `async function* translate(query)`

Requires `"streaming": true` in `services[0]`. Yield incremental `{ delta }` chunks; you may optionally attach `detectedLanguage` or `dictionary`, or return a final `PluginTranslationResult`.

```js
async function* translate(query) {
  yield { delta: "Hello" };
  yield { delta: ", world!", detectedLanguage: "en" };
}
```

#### Action Handler: `actions[].handler`

Declared in `manifest.json` (`actions[].handler`). Receives `context` (`PluginActionContext`):

| Field | Type | Description |
| --- | --- | --- |
| `actionId` | `string` | Matching `actions[].id`. |
| `surface` | `string` | Trigger surface (`"query-result"` is currently active). |
| `text` | `string` | Source query text. |
| `from` / `to` | `string?` | Source / target language codes. |
| `queryType` | `string?` | `"word" \| "sentence" \| "paragraph" \| "text"`. |
| `result` | `object?` | `{ serviceId?, serviceName?, text, detectedLanguage?, dictionary? }`. |
| `appLocale` | `string?` | Current Easydict UI locale. |
| `signal` | `AbortSignal?` | Triggered if cancelled or timed out. |

### 3.2 `fetch(url, init)` and Host Credential Injection (`auth`)

Requires `"permissions": { "network": true }`.

- Uses an ephemeral host session (no shared Easydict cookies or cache).
- Response body cap: **5 MB** (`PluginXPCConstants.maxHTTPResponseBytes`).
- Default HTTP timeout: **15 000 ms**; clamped by host transport to **1 000–60 000 ms** (1–60 s). However, the overall host execution watchdog is **15 s** for non-streaming services and actions (up to **60 s** only for `streaming: true` services).
- Re-validates every redirect and DNS resolution against Easydict's own `VaporServer` local port block and rejects non-canonical loopback IP encodings (e.g. `127.1`, `0x7f000001`).

`init` (`PluginFetchInit`):

| Field | Type | Description |
| --- | --- | --- |
| `method` | `string?` | `"GET" \| "POST" \| "PUT" \| "PATCH" \| "DELETE" \| "HEAD"` (default `"GET"`). |
| `headers` | `Record<string, string>?` | Plain HTTP request headers. |
| `body` | `string?` | UTF-8 request body string (e.g. `JSON.stringify(...)` or `URLSearchParams.toString()`). |
| `timeoutMs` | `number?` | HTTP timeout in milliseconds (default `15000`, clamped to 1–60 s; non-streaming invocations still cap at 15 s overall). |
| `signal` | `AbortSignal?` | Cancel signal — always pass `query.signal` or `context.signal`. |
| `auth` | `PluginFetchAuth?` | Host-side Keychain secret injection (plaintext secret never enters JS). |

Three `auth` forms:

```js
// 1. Authorization: Bearer <secret>
auth: { type: "bearer", secret: "apiKey" }

// 2. Custom header with optional prefix (e.g. "DeepL-Auth-Key <secret>")
auth: { type: "header", name: "Authorization", secret: "apiKey", prefix: "DeepL-Auth-Key " }

// 3. Query parameter (e.g. ?key=<secret>)
auth: { type: "query", name: "key", secret: "apiKey" }
```

`PluginResponse`: `ok`, `status`, `statusText`, `url`, `headers` (`get`, `has`, `entries`, `forEach`), `await res.text()`, `await res.json()`, `await res.arrayBuffer()`. Note: `Set-Cookie` is stripped.

### 3.3 `easydict.http.stream(url, init)`

Requires `"permissions": { "network": true }`. Streams decoded UTF-8 text chunks as they arrive (for SSE `data:` streams or NDJSON responses). Accepts the same `PluginFetchInit` (including `auth`, `timeoutMs`, and `signal`) and enforces the same network policy and 5 MB total cap.

Works both directly and with `await`:

```js
for await (const chunk of easydict.http.stream(url, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ model, prompt, stream: true }),
  timeoutMs: 60000,
  signal: query.signal,
})) {
  // Note: HTTP chunks may split across line/JSON boundaries — buffer until newline!
}
```

### 3.4 `easydict.options`

Reads user-configured fields declared in `manifest.json` `options[]` (stored in `PluginData/<plugin-id>/options.json` for non-secrets, macOS Keychain for `type: "secret"`).

| Method | Return Type | Notes |
| --- | --- | --- |
| `get(key)` | `T \| undefined` | Generic reader for non-secret options. |
| `getString(key)` | `string \| undefined` | Text, textarea, or select options. |
| `getBoolean(key)` | `boolean \| undefined` | Boolean toggle options. |
| `getNumber(key)` | `number \| undefined` | Numeric options. |
| `getSecret(key)` | `Promise<string \| undefined>` | **Only** works if `permissions.secrets.allowDirectRead: true` and `directReadReason` are declared and approved. Prefer `fetch` `auth` or `easydict.crypto` `{ secretRef }` instead. |

### 3.5 `easydict.crypto`

Host-side cryptographic signing so Keychain secrets never enter JS. Declare needed algorithms in `permissions.secrets.signing`.

| Method | Parameters | Returns |
| --- | --- | --- |
| `hmacSha256` | `(key: string \| { secretRef }, message: HashInput, encoding?: "hex" \| "base64")` | `Promise<string>` |
| `sha256` | `(input: HashInput, encoding?: "hex" \| "base64")` | `Promise<string>` |
| `md5` | `(input: HashInput, encoding?: "hex" \| "base64")` | `Promise<string>` |

`HashInput` accepts a string, `{ secretRef: "optionKey" }`, or an array mixing both (concatenated in order on the host). Default encoding is `"hex"`. See [`../plugins/app.easydict.example.signed-translator`](../plugins/app.easydict.example.signed-translator).

### 3.6 `easydict.storage`

Requires `"permissions": { "storage": true }`. Isolated per-plugin JSON key-value store at `PluginData/<plugin-id>/storage.json` with a **5 MB** per-plugin quota.

| Method | Returns | Description |
| --- | --- | --- |
| `get<T>(key)` | `Promise<T \| undefined>` | Read stored JSON value. |
| `set(key, value)` | `Promise<void>` | Persist a JSON-serializable value (throws if quota exceeded). |
| `remove(key)` | `Promise<void>` | Delete one key. |
| `keys()` | `Promise<string[]>` | List all keys for this plugin. |
| `clear()` | `Promise<void>` | Remove all keys for this plugin. |

### 3.7 `easydict.ui`

Requires `"permissions": { "ui": true }`.

| Method | Description |
| --- | --- |
| `showToast(message, style?)` | Show a non-blocking toast. The `style` parameter (`"info" \| "success" \| "warning" \| "error"`) is accepted by the SDK signature, but current Easydict builds ignore it and display a plain toast. |
| `showText(title, text)` | Present read-only formatted text in a host panel. |
| `query(text, options?)` | Open/trigger a new Easydict query with optional `{ from?, to? }`. |

### 3.8 `easydict.clipboard` & `easydict.vocabulary`

- **`easydict.clipboard.writeText(text)`** (requires `permissions.clipboard: true`): write-only plain text pasteboard access.
- **`easydict.vocabulary.add(entry)`** (requires `permissions.vocabulary: true`): saves `{ word, translation?, phonetics?, notes?, sourceLanguage?, targetLanguage? }` to the user's vocabulary collection.

### 3.9 `easydict.services`

Requires `"permissions": { "services": true }` and explicit user approval. Calls Easydict **built-in** services only (anti-recursion blocks calling plugins), capped at **5** `services.translate` calls per invocation. Built-in service IDs are matched case-insensitively (e.g. `"google"`, `"apple"`, `"bing"`, `"deepl"`).

| Method | Description |
| --- | --- |
| `translate(text, { serviceId, from?, to? })` | Translates using the specified built-in service (`serviceId` is required). Returns `Promise<PluginTranslationResult>`. |
| `detectLanguage(text)` | Returns `Promise<string>` language code using Easydict's built-in detector. |
| `speak(text, language?)` | Speaks text aloud using Easydict's built-in TTS engine. |

### 3.10 `easydict.log` & `easydict.env`

Available by default (no permission flag needed):

- **`easydict.log`**: `debug(msg, details?)`, `info(msg, details?)`, `warn(msg, details?)`, `error(msg, details?)`. Writes redacted entries to `logs/plugins/<plugin-id>.log`. Never log API keys, raw auth headers, or unnecessary user text.
- **`easydict.env`** (read-only): `appVersion`, `pluginId`, `pluginVersion`, `apiVersion` (`1`), `locale`, `platform` (`"macos"`).

### 3.11 `AbortSignal` & Cancellation

Always forward `query.signal` (in services) or `context.signal` (in actions) to `fetch` and `easydict.http.stream`. For multi-step loops, check `query.signal?.aborted` before starting extra work:

```js
if (query.signal?.aborted) {
  throw new Error("Query cancelled");
}
```

You can also create your own timeout controller with `AbortController` + `setTimeout` / `clearTimeout` if needed.

---

## 4. 4 Copy-Paste Minimal Templates

Each template below is self-contained and ready to adapt. Full working examples live under [`../plugins/`](../plugins).

### 4.1 Translation Service (Custom Base URL + Bearer Auth)

Reference: [`../plugins/app.easydict.example.custom-translator`](../plugins/app.easydict.example.custom-translator)

`manifest.json`:

```json
{
  "manifestVersion": 1,
  "apiVersion": 1,
  "id": "com.example.my-translator",
  "name": "My Translator",
  "version": "1.0.0",
  "description": "Translate text via a configurable HTTP/HTTPS API endpoint.",
  "main": "main.js",
  "permissions": {
    "network": true
  },
  "services": [
    {
      "id": "my-translator",
      "name": "My Translator",
      "capabilities": ["translate"]
    }
  ],
  "options": [
    {
      "key": "baseUrl",
      "type": "text",
      "title": "API Base URL",
      "default": "https://api.example.com",
      "placeholder": "https://api.example.com"
    },
    {
      "key": "apiKey",
      "type": "secret",
      "title": "API Key",
      "required": true,
      "placeholder": "sk-..."
    }
  ]
}
```

`main.js`:

```js
function resolveBaseUrl(raw, fallback) {
  const value = (raw?.trim() || fallback).replace(/\/+$/, "");
  const parsed = new URL(value);
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    throw new Error("Base URL must use http:// or https://.");
  }
  return value;
}

async function translate(query) {
  const baseUrl = resolveBaseUrl(
    easydict.options.getString("baseUrl"),
    "https://api.example.com"
  );

  const response = await fetch(`${baseUrl}/v1/translate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      text: query.text,
      from: query.from,
      to: query.to,
    }),
    auth: { type: "bearer", secret: "apiKey" },
    timeoutMs: 15000,
    signal: query.signal,
  });

  if (!response.ok) {
    throw new Error(`Translation failed (HTTP ${response.status})`);
  }

  /** @type {{ translatedText?: string; detectedLanguage?: string }} */
  const data = await response.json();
  return {
    text: String(data.translatedText || ""),
    detectedLanguage: data.detectedLanguage,
  };
}
```

### 4.2 Dictionary Service (Structured Phonetics & Definitions)

Reference: [`../plugins/app.easydict.example.dictionary`](../plugins/app.easydict.example.dictionary)

`manifest.json`:

```json
{
  "manifestVersion": 1,
  "apiVersion": 1,
  "id": "com.example.my-dictionary",
  "name": "My Dictionary",
  "version": "1.0.0",
  "description": "English dictionary returning phonetics and grouped definitions.",
  "main": "main.js",
  "permissions": {
    "network": true
  },
  "services": [
    {
      "id": "my-dictionary",
      "name": "My Dictionary",
      "capabilities": ["dictionary"],
      "supportedLanguages": ["en"]
    }
  ]
}
```

`main.js`:

```js
async function translate(query) {
  const word = query.text.trim();
  if (!word) {
    return { text: "" };
  }

  const response = await fetch(
    `https://api.dictionaryapi.dev/api/v2/entries/en/${encodeURIComponent(word)}`,
    { method: "GET", timeoutMs: 10000, signal: query.signal }
  );

  if (response.status === 404) {
    return { text: `No entry found for "${word}".` };
  }
  if (!response.ok) {
    throw new Error(`Dictionary request failed (HTTP ${response.status})`);
  }

  const entries = await response.json();
  const entry = Array.isArray(entries) ? entries[0] : undefined;
  const phonetics = (entry?.phonetics || [])
    .map((p) => ({
      text: typeof p.text === "string" ? p.text.trim().replace(/^\/+|\/+$/g, "") : "",
    }))
    .filter((p) => p.text.length > 0);

  const definitions = (entry?.meanings || []).map((m) => ({
    partOfSpeech: m.partOfSpeech,
    meanings: (m.definitions || []).map((d) => d.definition).filter(Boolean),
  }));

  return {
    text: definitions[0]?.meanings[0] || word,
    detectedLanguage: "en",
    dictionary: { word: entry?.word || word, phonetics, definitions },
  };
}
```

### 4.3 Streaming LLM Service (Customizable Base URL)

Works with local Ollama, a LAN server, or a remote HTTPS relay — no hardcoded host needed thanks to `"permissions": { "network": true }`.

Reference: [`../plugins/app.easydict.example.local-llm`](../plugins/app.easydict.example.local-llm)

`manifest.json`:

```json
{
  "manifestVersion": 1,
  "apiVersion": 1,
  "id": "com.example.streaming-llm",
  "name": "Streaming LLM",
  "version": "1.0.0",
  "description": "Stream translations from Ollama or any configurable endpoint.",
  "main": "main.js",
  "permissions": {
    "network": true
  },
  "services": [
    {
      "id": "streaming-llm",
      "name": "Streaming LLM",
      "capabilities": ["translate"],
      "streaming": true
    }
  ],
  "options": [
    {
      "key": "baseUrl",
      "type": "text",
      "title": "Server Base URL",
      "default": "http://127.0.0.1:11434",
      "placeholder": "http://127.0.0.1:11434"
    },
    {
      "key": "model",
      "type": "text",
      "title": "Model",
      "default": "qwen2.5:7b",
      "required": true
    }
  ]
}
```

`main.js` (NDJSON example for Ollama; for OpenAI-style SSE, split by `\n`, skip non-`data:` lines, stop at `[DONE]`, and yield `json.choices?.[0]?.delta?.content`):

```js
function resolveBaseUrl(raw, fallback) {
  const value = (raw?.trim() || fallback).replace(/\/+$/, "");
  const parsed = new URL(value);
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    throw new Error("Base URL must use http:// or https://.");
  }
  return value;
}

async function* translate(query) {
  const baseUrl = resolveBaseUrl(
    easydict.options.getString("baseUrl"),
    "http://127.0.0.1:11434"
  );
  const model = easydict.options.getString("model")?.trim() || "qwen2.5:7b";

  const stream = easydict.http.stream(`${baseUrl}/api/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      model,
      prompt: `Translate from ${query.from} to ${query.to}:\n\n${query.text}`,
      stream: true,
    }),
    timeoutMs: 60000,
    signal: query.signal,
  });

  let buffer = "";
  for await (const chunk of stream) {
    buffer += chunk;
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line) continue;
      const event = JSON.parse(line);
      if (event.response) yield { delta: event.response };
    }
  }

  const trailing = buffer.trim();
  if (trailing) {
    const event = JSON.parse(trailing);
    if (event.response) yield { delta: event.response };
  }
}
```

### 4.4 Action Post-Processing Plugin

Reference: [`../plugins/app.easydict.example.vocabulary-action`](../plugins/app.easydict.example.vocabulary-action)

`manifest.json`:

```json
{
  "manifestVersion": 1,
  "apiVersion": 1,
  "id": "com.example.save-word-action",
  "name": "Save Word Action",
  "version": "1.0.0",
  "description": "Save looked-up words into isolated plugin storage.",
  "main": "main.js",
  "permissions": {
    "storage": true,
    "ui": true
  },
  "actions": [
    {
      "id": "save-word",
      "title": "Save Word",
      "handler": "saveWord",
      "contexts": ["query-result"],
      "when": {
        "hasResult": true,
        "queryType": "word"
      }
    }
  ]
}
```

`main.js`:

```js
async function saveWord(context) {
  const word = context.text.trim();
  if (!word) {
    await easydict.ui.showToast("Nothing to save.", "warning");
    return;
  }

  /** @type {Array<{ word: string; translation: string; savedAt: string }>} */
  const saved = (await easydict.storage.get("words")) || [];
  saved.unshift({
    word,
    translation: context.result?.text?.trim() || "",
    savedAt: new Date().toISOString(),
  });
  await easydict.storage.set("words", saved.slice(0, 200));
  await easydict.ui.showToast(`Saved "${word}"`, "success");
}
```

---

## 5. Troubleshooting & FAQ

| Symptom | Likely Cause & Fix |
| --- | --- |
| `validate` says `'permissions.network' must be a boolean.` | Old `origin`/`methods`/`paths`/`scope` array syntax was removed. Replace it with `"permissions": { "network": true }`. |
| HTTP request fails with blocked error | Check that `"network": true` is set in `manifest.json` and click **Reload Plugin**. Requests to Easydict's own local API (`VaporServer`) port and non-canonical IPs (e.g. `127.1`, `0x7f000001`) are always blocked by design. |
| `ReferenceError: require is not defined` (or `window` / `Buffer` / `fs`) | Plugins run in JavaScriptCore without Node.js or DOM globals. Bundle pure JS/TS into a single readable `main.js` and use `fetch` / `easydict.*` APIs only. |
| Streaming shows nothing until the end, or fails validation | Ensure `services[0].streaming` is `true`, declare `async function* translate(query)`, use `easydict.http.stream(...)`, buffer partial lines across chunks, and flush the trailing buffer after the loop. |
| Request times out or plugin runner restarts | Synchronous infinite loops trigger the host watchdog. Always forward `signal: query.signal` to `fetch` / `easydict.http.stream`. `timeoutMs` defaults to `15000` and is clamped to `1000–60000` ms, while non-streaming services and actions have a 15 s overall execution cap (60 s for `streaming: true`). |
| Secret field fails validation or `getSecret()` throws | `type: "secret"` options cannot have a `default`. Prefer `fetch` `auth` or `easydict.crypto` with `{ secretRef }`; only declare `allowDirectRead: true` + `directReadReason` if absolutely required. |
| Response or storage quota exceeded | Both HTTP responses and per-plugin `easydict.storage` are capped at **5 MB**. Request concise fields and prune old stored records. |
| `tsc` reports `TS6053: File 'easydict.d.ts' not found` | Update the triple-slash directive at the top of `main.js` to `/// <reference path="../../schema/easydict.d.ts" />` (or pass `schema/easydict.d.ts` directly to `tsc`). |
| `build-registry.py --check` fails with ID mismatch | Your folder name under `plugins/` must match `manifest.json`'s `id` character-for-character, and all IDs must be unique. |
| Where are runtime logs? | Inspect `logs/plugins/<plugin-id>.log`. Keep log payloads free of API keys and unnecessary user text. |
