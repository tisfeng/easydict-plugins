# Easydict 插件开发指南（API v1）

[English](./DEVELOPMENT.md) | 简体中文

本指南帮助新开发者零门槛完成一个 [Easydict](https://github.com/tisfeng/Easydict) 插件，从脚手架初始化、本地热重载调试、静态校验打包，到提交 PR 上架插件市场。文内附完整 `manifest.json` 字段速查、运行时 JS API 手册、4 类可直接复制改写的极简模板与常见问题排查。

- Manifest JSON Schema（Draft 2020-12）：[`../schema/manifest.schema.json`](../schema/manifest.schema.json)
- TypeScript SDK 类型定义（API v1）：[`../schema/easydict.d.ts`](../schema/easydict.d.ts)
- 社区插件提交流程与安全审核基线：[`agents/plugin-submission-and-security.md`](agents/plugin-submission-and-security.md)
- 校验与 CI 说明：[`agents/validation-and-ci.md`](agents/validation-and-ci.md)

> [!TIP]
> 开发 Easydict 插件**不需要** Xcode、Swift 或 Node.js。一个插件只需包含 `manifest.json` 与单个自包含 UTF-8 `main.js`（以及可选 PNG 图标）。`scripts/` 下的 CLI 工具仅依赖 Python 3.12+ 标准库。

---

## 1. 快速开始

### 第 1 步：用 `init` 创建插件脚手架

克隆或下载本仓库后，运行 `scripts/easydict-plugin.py init`：

```bash
# 可选模板：service | dictionary | action | streaming
python3 scripts/easydict-plugin.py init plugins/com.example.my-translator \
  --template service \
  --id com.example.my-translator \
  --name "My Translator"
```

生成的目录结构：

```text
plugins/com.example.my-translator/
├── manifest.json   # 元数据、权限、服务/动作与设置表单声明
└── main.js         # 入口脚本（实现 translate 或 actions[].handler）
```

> [!IMPORTANT]
> 请使用自己的反域名或 kebab-case ID（例如 `com.<you>.<slug>` 或 `io.github.<user>.<slug>`），并确保目录名与 `manifest.json` 中的 `id` 完全一致。**严禁**使用 `app.easydict.*` 前缀——该前缀保留给官方插件，索引脚本会自动标记 `"verified": true`。

如果在仓库内开发并希望编辑器提供补全和类型检查，可在文件顶部加上：
- `manifest.json`：`"$schema": "../../schema/manifest.schema.json"`
- `main.js`：`/// <reference path="../../schema/easydict.d.ts" />`

### 第 2 步：在 Easydict 中热重载调试

无需每次修改都重新打包，可直接链接源码目录调试：

1. 打开 Easydict → **管理插件** → **开发者** → **链接本地开发目录（热重载）…**。
2. 选择插件目录（例如 `plugins/com.example.my-translator`）。
3. 确认权限提示并在服务列表中启用插件（新安装插件默认停用）。
4. 修改 `main.js` 或 `manifest.json` 后，点击该插件行的**重新加载插件**即可生效。
5. `easydict.log` / `console` 输出可在 `logs/plugins/<plugin-id>.log` 查看。

### 第 3 步：本地校验

```bash
# 校验插件目录
python3 scripts/easydict-plugin.py validate plugins/com.example.my-translator

# 可选：若本地安装了 TypeScript CLI（tsc），补充静态类型检查
tsc --noEmit --allowJs --checkJs --lib es2022 --target es2022 plugins/com.example.my-translator/main.js
```

### 第 4 步：打包为 `.edictplugin`（用于本地分享）

```bash
python3 scripts/easydict-plugin.py pack plugins/com.example.my-translator \
  -o ./com.example.my-translator-1.0.0.edictplugin

# 同时校验打出的归档包
python3 scripts/easydict-plugin.py validate ./com.example.my-translator-1.0.0.edictplugin
```

生成的 `.edictplugin` 可直接拖入或导入 Easydict 安装。

### 第 5 步：提交 PR 上架插件市场

1. 将源码放在 `plugins/<plugin-id>/` 下（每个 PR 聚焦一个插件）。
2. 本地跑通 PR 校验：
   ```bash
   python3 scripts/easydict-plugin.py validate plugins/<plugin-id>
   python3 scripts/build-registry.py --check
   ```
3. **不要**提交 `packages/*.edictplugin` 或 `registry/registry.json`。PR 合入 `main` 后，[`.github/workflows/publish-registry.yml`](../.github/workflows/publish-registry.yml) 会自动重新打包并更新索引。
4. 在 PR 描述中简要说明插件用途、申请的权限及理由，以及在 Easydict 中的实测范围。

完整审核标准见 [`agents/plugin-submission-and-security.md`](agents/plugin-submission-and-security.md)。

---

## 2. `manifest.json` 字段速查表

### 2.1 顶层字段

| 字段 | 类型 | 必填 | 说明与约束 |
| --- | --- | --- | --- |
| `$schema` | `string` | 否 | 可选 JSON Schema 引用（如 `"../../schema/manifest.schema.json"`）。 |
| `manifestVersion` | `1` | 是 | 固定为 `1`。 |
| `apiVersion` | `1` | 是 | 固定为 `1`（对应公开 API v1）。 |
| `id` | `string` | 是 | 全局唯一 ID，3–64 位，匹配 `^[a-z0-9][a-z0-9.-]{1,62}[a-z0-9]$`，禁止 `..` 与 `#`，须与目录名一致；`app.easydict.*` 为官方保留前缀。 |
| `name` | `string` | 是 | Easydict 中显示的插件名称（1–64 字符）。 |
| `version` | `string` | 是 | SemVer 版本号（如 `"1.0.0"`、`"1.2.0-beta.1"`）；更新插件时必须递增。 |
| `description` | `string` | 否 | 简短描述（最多 256 字符）。 |
| `author` | `string \| { name, url? }` | 否 | 作者名（1–128 字符），或含可选 `http(s)` `url` 的对象。 |
| `homepage` | `string` | 否 | 可选文档或仓库 `http(s)` URL。 |
| `minAppVersion` | `string` | 否 | 最低兼容 Easydict 版本号（不含构建元数据的 SemVer）。 |
| `main` | `string` | 是 | 包内相对路径 UTF-8 JS 入口文件（如 `"main.js"`）；禁止前导 `/`、`\` 与 `..`。 |
| `icon` | `string` | 否 | 可选包内相对路径 PNG 图标（≤ 512 KB 且 ≤ 512×512 px）；省略时回退至 SF Symbol。 |
| `permissions` | `object` | 否 | 权限声明，默认全拒绝（离线且无扩展能力）。 |
| `services` | `array` | 条件必填 | 最多声明 **1** 个服务实例；与 `actions` 至少声明其一。 |
| `actions` | `array` | 条件必填 | 1 个或多个动作贡献点；与 `services` 至少声明其一。 |
| `options` | `array` | 否 | 声明式 SwiftUI 设置表单字段。 |

### 2.2 `services[]`

每个插件最多声明 1 个服务。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` | `string` | 是 | 插件内服务 ID（2–64 位小写字母/数字/`-`/`_`，禁止 `.` 与 `#`）。 |
| `name` | `string` | 是 | 服务列表与结果卡片显示名称（1–64 字符）。 |
| `capabilities` | `string[]` | 是 | 非空去重数组，取值为 `"translate"` 和/或 `"dictionary"`。 |
| `streaming` | `boolean` | 否 | 默认 `false`；实现流式 `async function* translate(query)` 时须设为 `true`。 |
| `supportedLanguages` | `string[]` | 否 | 可选去重 BCP-47 语言代码数组（每项 2–16 字符，如 `["en", "zh-Hans"]`）；省略则接受全部语言。 |

### 2.3 `actions[]`

用于在查词结果卡片上提供后处理操作（收藏生词、导出、二次加工等）。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` | `string` | 是 | 插件内唯一 Action ID（2–64 位小写字母/数字/`.`/`_`/`-`）。 |
| `title` | `string` | 是 | 菜单或按钮标题（1–64 字符）。 |
| `description` | `string` | 否 | 可选提示或设置页说明（最多 200 字符）。 |
| `handler` | `string` | 是 | 入口脚本中的顶层 JS 函数名（匹配 `^[A-Za-z_$][A-Za-z0-9_$]*$`）。 |
| `contexts` | `string[]` | 否 | 默认 `["query-result"]`；当前生效 `"query-result"`（及别名 `"result"`），`"input-text"` 与 `"selection"` 为预留值。 |
| `when` | `object` | 否 | 宿主侧评估的显隐条件：`{ hasResult?: boolean, queryType?: QueryType \| QueryType[] }`，其中 `QueryType` 为 `"word" \| "sentence" \| "paragraph" \| "text"`。 |

### 2.4 `options[]`

每个字段都会由 Easydict 渲染为原生 SwiftUI 设置控件。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `key` | `string` | 是 | 唯一键名（`^[A-Za-z][A-Za-z0-9_-]*$`，1–64 字符），用于 `easydict.options`、`fetch` `auth.secret` 或 `{ secretRef }`。 |
| `type` | `string` | 是 | `"text" \| "secret" \| "boolean" \| "select" \| "number" \| "textarea"`；**`"secret"` 会存入 macOS Keychain。** |
| `title` | `string` | 是 | 字段标签（1–64 字符）。 |
| `description` | `string` | 否 | 控件下方说明（最多 256 字符）。 |
| `required` | `boolean` | 否 | 默认 `false`。 |
| `placeholder` | `string` | 否 | 输入占位符（最多 128 字符）。 |
| `default` | `string \| number \| boolean` | 否 | 默认值（须与 `type` 一致）；**`type: "secret"` 禁止设置 `default`。** |
| `options` | `{ value, label }[]` | `select` 时必填 | 非空下拉选项列表，`value` 不可重复。 |
| `min` / `max` / `step` | `number` | 否 | `type: "number"` 的取值边界与正数步长。 |

### 2.5 `permissions`

默认全拒绝 / 离线，按最小权限原则声明实际所需项：

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `network` | `boolean` | `false` | 开启后允许经宿主代理发起 `http://` / `https://` 请求（`fetch` 与 `easydict.http.stream`），支持公网 API、用户自定义 Base URL / 中转站、局域网服务与本地 Ollama。**无论是否开启，宿主始终无条件封锁 Easydict 自身 `VaporServer` 端口**（含重定向与 DNS 解析检查）。 |
| `secrets.signing` | `string[]` | `[]` | 授权 `easydict.crypto` 使用的宿主侧签名算法：`"hmac-sha256"`、`"sha256"`、`"md5"`。 |
| `secrets.allowDirectRead` | `boolean` | `false` | 高风险开关：允许 `easydict.options.getSecret(key)` 直接读取本插件的 Keychain 密钥，安装时会显示醒目警告。 |
| `secrets.directReadReason` | `string` | — | 当 `allowDirectRead` 为 `true` 时**必填**（1–200 字符），向用户说明直接读取原因。 |
| `storage` | `boolean` | `false` | 开启按插件隔离的持久化键值存储（`easydict.storage`）。 |
| `ui` | `boolean` | `false` | 开启受控宿主 UI 反馈能力（`easydict.ui.showToast`、`showText`、`query`）。 |
| `clipboard` | `boolean` | `false` | 开启只写剪贴板能力（`easydict.clipboard.writeText`）；不开放读取剪贴板。 |
| `services` | `boolean` | `false` | 允许调用 Easydict 内置服务（`easydict.services`），需用户显式授权；禁止插件间递归调用。 |
| `vocabulary` | `boolean` | `false` | 允许向用户生词本添加词条（`easydict.vocabulary.add`）。 |
| `context` | `boolean` | `false` | 预留给扩展上下文元信息；结果区 Action 已自动获得基础查询字段与 `result` 快照，无需声明此项。 |

> [!NOTE]
> 布尔值 `"network": true` 取代了早期的 `origin` / `methods` / `paths` / `scope` 规则数组，让支持用户自定义 `baseUrl`（API 中转站、自托管大模型、本地 Ollama、内网网关）的插件更简单易用。
> 在 `registry/registry.json` 中，`scripts/build-registry.py` 目前会将 `"network": true` 映射为 `"permissionsSummary": { "network": ["*"] }`（离线为 `[]`），以保持与 Easydict `PluginMarketplacePermissionsSummary.network: [String]` 解码契约兼容。

### 2.6 打包与体积限制

| 项目 | 限制 |
| --- | --- |
| `.edictplugin` 归档体积 | ≤ 10 MB |
| 解压后总体积 | ≤ 20 MB |
| 单文件体积（含 `main.js`） | ≤ 5 MB |
| 文件 / 归档条目总数 | ≤ 256 |
| PNG 图标（`icon`） | 合法 PNG，≤ 512 KB 且 ≤ 512×512 px |
| 路径安全 | 仅允许相对路径；禁止符号链接、`/`、`\` 与 `..` |
| 打包时自动忽略 | `.DS_Store`、`__MACOSX`、`.git`、`._*` |

---

## 3. 运行时环境与 JS API 手册

插件运行在独立沙盒进程 `PluginRunner.xpc` 的 macOS 原生 **JavaScriptCore（ES2022+）** 中。

- **可用标准 Web API**：`fetch`、`console`（`log`、`info`、`warn`、`error`）、`URL`、`URLSearchParams`、`TextEncoder`、`TextDecoder`、`atob`、`btoa`、`setTimeout`、`clearTimeout`、`AbortController`、`AbortSignal`。
- **明确不支持（请勿使用）**：
  - 浏览器 / DOM 对象：`window`、`document`、`localStorage`、`XMLHttpRequest`、`WebSocket`。
  - Node.js 内置模块：`fs`、`path`、`os`、`child_process`、`http`、`https`、`crypto`、`Buffer`、`process`、`require`。
  - 直接文件系统读写、Shell 执行、直连 Socket 或 ESM `import`/`export` 模块加载（若使用 TypeScript 或纯 JS 库，请先打包为单个可读 `main.js`）。

### 3.1 入口函数契约

#### 普通服务：`translate(query)`

```js
async function translate(query) {
  return {
    text: "你好",
    detectedLanguage: "en",
    // 可选结构化词典结果：
    dictionary: {
      word: "hello",
      phonetics: [{ text: "həˈloʊ", accent: "US", audioUrl: "https://..." }],
      definitions: [{ partOfSpeech: "int.", meanings: ["用作问候"], examples: ["Hello!"] }],
      forms: [{ name: "plural", value: "hellos" }],
      examples: [{ source: "Hello, world!", target: "你好，世界！" }],
      synonyms: ["hi", "hey"],
      antonyms: ["goodbye"],
    },
  };
}
```

`query`（`PluginQuery`）：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `text` | `string` | 待翻译或查询的源文本。 |
| `from` | `string` | 源语言代码（如 `"en"`、`"zh-Hans"`）或 `"auto"`。 |
| `to` | `string` | 目标语言代码。 |
| `context` | `object?` | `{ isWord?: boolean, queryType?: "word" \| "sentence" \| "paragraph" \| "text", appLocale?: string }`。 |
| `signal` | `AbortSignal?` | 用户取消或发起新查询时触发。 |

#### 流式服务：`async function* translate(query)`

需在 `services[0]` 中声明 `"streaming": true`。通过 `yield { delta }` 增量输出文本，也可附带 `detectedLanguage` / `dictionary` 或在末尾 `return` 最终 `PluginTranslationResult`。

```js
async function* translate(query) {
  yield { delta: "你好" };
  yield { delta: "，世界！", detectedLanguage: "en" };
}
```

#### Action 处理器：`actions[].handler`

在 `manifest.json` 的 `actions[].handler` 指定顶层函数名，入参为 `context`（`PluginActionContext`）：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `actionId` | `string` | 对应 `actions[].id`。 |
| `surface` | `string` | 触发界面（当前生效 `"query-result"`）。 |
| `text` | `string` | 查询源文本。 |
| `from` / `to` | `string?` | 源语言 / 目标语言代码。 |
| `queryType` | `string?` | `"word" \| "sentence" \| "paragraph" \| "text"`。 |
| `result` | `object?` | `{ serviceId?, serviceName?, text, detectedLanguage?, dictionary? }`。 |
| `appLocale` | `string?` | 当前 Easydict 界面语言。 |
| `signal` | `AbortSignal?` | 取消或超时信号。 |

### 3.2 `fetch(url, init)` 与 `auth` 凭据注入

需声明 `"permissions": { "network": true }`。

- 使用宿主临时会话（ephemeral），不共享 Easydict 的 Cookie 或缓存。
- 响应体上限：**5 MB**（`PluginXPCConstants.maxHTTPResponseBytes`）。
- HTTP 默认超时：**15 000 ms**，宿主传输层钳制在 **1 000–60 000 ms**（1–60 秒）；但非流式服务与 Action 的整次执行看门狗上限仍为 **15 秒**（仅 `streaming: true` 的流式服务可达 **60 秒**）。
- 每次重定向与 DNS 解析都会重新校验 Easydict `VaporServer` 端口封锁规则，并拒绝非规范环回 IP 编码（如 `127.1`、`0x7f000001`）。

`init`（`PluginFetchInit`）：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `method` | `string?` | `"GET" \| "POST" \| "PUT" \| "PATCH" \| "DELETE" \| "HEAD"`（默认 `"GET"`）。 |
| `headers` | `Record<string, string>?` | 普通 HTTP 请求头。 |
| `body` | `string?` | UTF-8 请求体字符串（如 `JSON.stringify(...)` 或 `URLSearchParams.toString()`）。 |
| `timeoutMs` | `number?` | HTTP 超时毫秒数（默认 `15000`，钳制在 1–60 秒；非流式调用整次上限仍为 15 秒）。 |
| `signal` | `AbortSignal?` | 取消信号，请始终透传 `query.signal` 或 `context.signal`。 |
| `auth` | `PluginFetchAuth?` | 宿主侧 Keychain 凭据注入（明文密钥全程不进入 JS）。 |

三种 `auth` 用法：

```js
// 1. Authorization: Bearer <secret>
auth: { type: "bearer", secret: "apiKey" }

// 2. 自定义请求头与可选前缀（如 "DeepL-Auth-Key <secret>"）
auth: { type: "header", name: "Authorization", secret: "apiKey", prefix: "DeepL-Auth-Key " }

// 3. Query 参数（如 ?key=<secret>）
auth: { type: "query", name: "key", secret: "apiKey" }
```

`PluginResponse` 提供：`ok`、`status`、`statusText`、`url`、`headers`（`get`、`has`、`entries`、`forEach`）、`await res.text()`、`await res.json()`、`await res.arrayBuffer()`（响应头中的 `Set-Cookie` 会被剥离）。

### 3.3 `easydict.http.stream(url, init)`

需声明 `"permissions": { "network": true }`。按到达顺序异步产出 UTF-8 文本分片（适合 SSE `data:` 或 NDJSON 流）。接受相同的 `PluginFetchInit`（含 `auth`、`timeoutMs`、`signal`），并遵守同样的网络策略与 5 MB 总量上限。

同时支持直接 `for await` 和先 `await` 再遍历：

```js
for await (const chunk of easydict.http.stream(url, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ model, prompt, stream: true }),
  timeoutMs: 60000,
  signal: query.signal,
})) {
  // 注意：HTTP 分片可能跨行断开，请自行按换行符缓冲拼接后再 JSON.parse
}
```

### 3.4 `easydict.options`

读取 `manifest.json` 中 `options[]` 的用户配置（普通字段存于 `PluginData/<plugin-id>/options.json`，`type: "secret"` 存于 macOS Keychain）。

| 方法 | 返回类型 | 说明 |
| --- | --- | --- |
| `get(key)` | `T \| undefined` | 通用读取（非密钥字段）。 |
| `getString(key)` | `string \| undefined` | 读取 `text`、`textarea` 或 `select`。 |
| `getBoolean(key)` | `boolean \| undefined` | 读取 `boolean`。 |
| `getNumber(key)` | `number \| undefined` | 读取 `number`。 |
| `getSecret(key)` | `Promise<string \| undefined>` | **仅**在声明 `permissions.secrets.allowDirectRead: true` 与 `directReadReason` 并经用户确认后可用；优先改用 `fetch` `auth` 或 `easydict.crypto` `{ secretRef }`。 |

### 3.5 `easydict.crypto`

宿主侧加密签名工具，让 Keychain 密钥不进入 JS 上下文。需在 `permissions.secrets.signing` 中声明对应算法。

| 方法 | 参数 | 返回值 |
| --- | --- | --- |
| `hmacSha256` | `(key: string \| { secretRef }, message: HashInput, encoding?: "hex" \| "base64")` | `Promise<string>` |
| `sha256` | `(input: HashInput, encoding?: "hex" \| "base64")` | `Promise<string>` |
| `md5` | `(input: HashInput, encoding?: "hex" \| "base64")` | `Promise<string>` |

`HashInput` 可传入字符串、`{ secretRef: "optionKey" }` 或二者混合数组（宿主侧按顺序拼接），默认编码为 `"hex"`。参考 [`../plugins/app.easydict.example.signed-translator`](../plugins/app.easydict.example.signed-translator)。

### 3.6 `easydict.storage`

需声明 `"permissions": { "storage": true }`。按插件隔离持久化存储于 `PluginData/<plugin-id>/storage.json`，每插件配额 **5 MB**。

| 方法 | 返回值 | 说明 |
| --- | --- | --- |
| `get<T>(key)` | `Promise<T \| undefined>` | 读取 JSON 值。 |
| `set(key, value)` | `Promise<void>` | 写入可序列化 JSON 值（超配额会抛错）。 |
| `remove(key)` | `Promise<void>` | 删除单个键。 |
| `keys()` | `Promise<string[]>` | 列出当前插件全部键名。 |
| `clear()` | `Promise<void>` | 清空当前插件全部数据。 |

### 3.7 `easydict.ui`

需声明 `"permissions": { "ui": true }`。

| 方法 | 说明 |
| --- | --- |
| `showToast(message, style?)` | 显示非阻塞轻提示。SDK 签名接受 `style`（`info` / `success` / `warning` / `error`），但当前 Easydict 运行时会忽略该参数并展示统一样式。 |
| `showText(title, text)` | 在宿主面板中展示只读格式化文本。 |
| `query(text, options?)` | 触发新查询，可选 `{ from?, to? }`。 |

### 3.8 `easydict.clipboard` 与 `easydict.vocabulary`

- **`easydict.clipboard.writeText(text)`**（需 `permissions.clipboard: true`）：只写剪贴板，不开放读取。
- **`easydict.vocabulary.add(entry)`**（需 `permissions.vocabulary: true`）：添加生词条目 `{ word, translation?, phonetics?, notes?, sourceLanguage?, targetLanguage? }`。

### 3.9 `easydict.services`

需声明 `"permissions": { "services": true }` 并经用户显式授权。仅限调用 Easydict **内置**服务（宿主强制防递归，不能调用其他插件），单次调用最多发起 **5** 次 `services.translate`。`serviceId` 按大小写不敏感匹配（如 `"google"`、`"apple"`、`"bing"`、`"deepl"`）。

| 方法 | 说明 |
| --- | --- |
| `translate(text, { serviceId, from?, to? })` | 调用指定内置服务翻译（`serviceId` 必填），返回 `Promise<PluginTranslationResult>`。 |
| `detectLanguage(text)` | 调用内置语言检测，返回 `Promise<string>`。 |
| `speak(text, language?)` | 调用内置 TTS 朗读文本。 |

### 3.10 `easydict.log` 与 `easydict.env`

默认可用，无需额外权限：

- **`easydict.log`**：`debug(msg, details?)`、`info(msg, details?)`、`warn(msg, details?)`、`error(msg, details?)`。写入经脱敏处理的 `logs/plugins/<plugin-id>.log`。切勿打印密钥、鉴权请求头或多余用户隐私文本。
- **`easydict.env`**（只读）：`appVersion`、`pluginId`、`pluginVersion`、`apiVersion`（`1`）、`locale`、`platform`（`"macos"`）。

### 3.11 `AbortSignal` 取消处理

发起 `fetch` 或 `easydict.http.stream` 时始终传入 `signal: query.signal`（Action 中传 `context.signal`）。在多步骤逻辑中可主动检查：

```js
if (query.signal?.aborted) {
  throw new Error("Query cancelled");
}
```

也可按需使用 `AbortController` 配合 `setTimeout` / `clearTimeout` 实现子请求超时控制。

---

## 4. 4 类可直接复制改写的极简模板

以下模板均独立可运行，完整官方示例见 [`../plugins/`](../plugins)。

### 4.1 翻译服务（自定义 Base URL + Bearer 鉴权）

参考示例：[`../plugins/app.easydict.example.custom-translator`](../plugins/app.easydict.example.custom-translator)

`manifest.json`：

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

`main.js`：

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

### 4.2 词典服务（结构化音标与释义）

参考示例：[`../plugins/app.easydict.example.dictionary`](../plugins/app.easydict.example.dictionary)

`manifest.json`：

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

`main.js`：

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

### 4.3 支持自定义 Base URL 的流式 LLM 服务

借助 `"permissions": { "network": true }`，用户可在插件设置中自由填入本地 Ollama、局域网地址或公网 HTTPS 中转站，无需写死域名。

参考示例：[`../plugins/app.easydict.example.local-llm`](../plugins/app.easydict.example.local-llm)

`manifest.json`：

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

`main.js`（下方以 Ollama NDJSON 为例；若对接 OpenAI 风格 SSE，按 `\n` 切分后解析 `data:` 前缀、遇到 `[DONE]` 结束并 `yield { delta: json.choices?.[0]?.delta?.content }`）：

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

### 4.4 Action 后处理插件

参考示例：[`../plugins/app.easydict.example.vocabulary-action`](../plugins/app.easydict.example.vocabulary-action)

`manifest.json`：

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

`main.js`：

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

## 5. 常见问题排查（FAQ）

| 现象 | 原因与解决方法 |
| --- | --- |
| `validate` 报错 `'permissions.network' must be a boolean.` | 旧版 `origin`/`methods`/`paths`/`scope` 数组已移除，请改为 `"permissions": { "network": true }`。 |
| 网络请求被拦截 | 确认 `manifest.json` 已开启 `"network": true` 并点击**重新加载插件**。指向 Easydict 自身 `VaporServer` 本地端口及非规范环回 IP（如 `127.1`、`0x7f000001`）的请求始终被宿主无条件封锁。 |
| 报错 `require is not defined`（或 `window` / `Buffer` / `fs`） | 沙盒为 JavaScriptCore，不含 Node.js 与 DOM API。请将依赖打包为单个可读 `main.js`，仅使用 `fetch` 与 `easydict.*`。 |
| 流式翻译不逐字更新或校验失败 | 确认 `services[0].streaming` 为 `true`、入口为 `async function* translate(query)`、调用 `easydict.http.stream(...)`，按换行符缓冲分片并在循环结束后处理残留 `buffer`。 |
| 请求超时或插件进程被重启 | 同步死循环会触发宿主 watchdog 强杀进程；请始终透传 `signal: query.signal`。`timeoutMs` 默认 `15000` 并钳制在 `1000–60000` ms，但非流式服务与 Action 整次执行上限为 15 秒（仅 `streaming: true` 可达 60 秒）。 |
| 密钥校验失败或 `getSecret()` 抛错 | `type: "secret"` 禁止设置 `default`。优先使用 `fetch` `auth` 或 `easydict.crypto` 的 `{ secretRef }`；仅在协议确实无法表达时才声明 `allowDirectRead: true` 与 `directReadReason`。 |
| 报响应体或存储超出配额 | HTTP 响应体与单插件 `easydict.storage` 上限均为 **5 MB**，请精简请求字段并定期清理旧数据。 |
| `tsc` 报错 `TS6053: File 'easydict.d.ts' not found` | 请将 `main.js` 顶部引用改为 `/// <reference path="../../schema/easydict.d.ts" />`，或在命令行显式传入 `schema/easydict.d.ts`。 |
| `build-registry.py --check` 报 ID 不匹配 | `plugins/` 下的目录名必须与 `manifest.json` 的 `id` 完全一致，且所有插件 ID 全局唯一。 |
| 在哪里看运行日志？ | 查看 `logs/plugins/<plugin-id>.log`，不要在日志中打印密钥或不必要的用户文本。 |
