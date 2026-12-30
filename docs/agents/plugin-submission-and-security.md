# 社区插件提交流程与安全审核基线

所有社区插件均通过 Pull Request 合入 `plugins/<plugin-id>/`，经自动化校验与维护者人工安全审查通过后上线市场索引。

## 社区插件提交流程

### 1. 命名空间与目录规范

- **官方保留前缀**：`app.easydict.*` 仅限 Easydict 官方与示例插件使用。[`scripts/build-registry.py`](../../scripts/build-registry.py) 会自动对 `app.easydict.` 前缀的插件设置 `"verified": true`，社区 PR **严禁**使用该前缀。
- **社区插件 ID**：使用 3–64 位小写字母、数字、点或连字符（推荐反域名格式，如 `com.<author>.<plugin-slug>` 或 `io.github.<user>.<plugin-slug>`），不得包含 `..` 或 `#`，也不得与已有插件重名。
- **目录与 ID 一致**：源码放在 `plugins/<plugin-id>/`，目录名必须与 `manifest.json` 的 `id` 完全一致。
- **元信息完整**：填写清晰的 `name`、`version`（SemVer）、`description`、`author`（名称或 `{ name, url }`）；建议提供 `homepage` 指向插件说明或源码仓库。`id` 含 `.example.` 的插件会被自动加上 `example` 标签，正式社区插件勿使用 `.example.`。

### 2. PR 范围与提交要求

- **每个 PR 聚焦一个插件**：新增或更新单个插件时，仅修改对应的 `plugins/<plugin-id>/` 目录，不要夹带无关插件、脚本或文档改动。
- **不要提交生成产物**：社区 PR **不要**提交 `packages/*.edictplugin` 或 `registry/registry.json`，避免二进制审查困难与 `updatedAt` 冲突。PR 合并至 `main` 后，[`.github/workflows/publish-registry.yml`](../../.github/workflows/publish-registry.yml) 会自动打包并更新索引。
- **版本升级**：更新已有插件时须递增 `manifest.json` 的 SemVer `version`。由于 `publish-registry.yml` 不会自动删除旧版本包，涉及旧版本清理或插件下线时请在 PR 中注明，由维护者合并后处理 `packages/`。
- **本地自检与说明**：提交前先跑通 [`validation-and-ci.md`](validation-and-ci.md) 中的 `easydict-plugin.py validate` 与 `build-registry.py --check`。在 PR 描述中说明：
  - 插件用途、目标服务及数据流向；
  - 声明的每项权限与用途（尤其 `loopback`、`intranet`、`allowDirectRead` 及扩展权限）；
  - 在 Easydict 客户端的实测范围与未覆盖项（如缺少目标服务账号或付费 API 时的限制）。

### 3. 上游关系说明

- 本仓库索引中的 `downloadURL` 指向 `main` 分支的 `packages/<id>-<version>.edictplugin`，`iconURL` 指向 `plugins/<id>/<icon>`。
- 若插件已由外部仓库独立维护并仅在本仓库提交同步副本，须确保源码完全一致、许可证允许分发，并在 `homepage` 注明上游地址。

## 安全审核基线

> [!IMPORTANT]
> `scripts/easydict-plugin.py` 与 `pr-check.yml` 只校验结构、格式、路径安全和包体限制，**无法识别恶意逻辑、数据外传或越权设计**。维护者合入任何社区插件前，必须完成以下人工审查。

### 1. 包结构与体积限制

须同时满足 [`scripts/easydict-plugin.py`](../../scripts/easydict-plugin.py) 强制校验：

| 项目 | 上限 / 约束 |
| --- | --- |
| 归档包（`.edictplugin`）体积 | ≤ 10 MB |
| 解压后总体积 | ≤ 20 MB |
| 单文件体积（含 `main.js`） | ≤ 5 MB |
| 包内文件 / 条目总数 | ≤ 256 |
| 可选 PNG 图标（`icon`） | 合法 PNG，≤ 512 KB 且 ≤ 512×512 px |
| 路径安全 | 仅允许包内相对路径；禁止绝对路径、`..`、反斜杠与符号链接 |
| 无关文件 | 不包含 `.DS_Store`、`__MACOSX`、`._*`、`.git`、私钥或临时调试文件 |

### 2. 代码透明度与运行时安全

- **可读可审**：提交的 `main.js` 必须为合法 UTF-8 且可读，拒绝无源码对应的混淆、加壳、加密载荷或不可审查的压缩单行脚本。若由构建工具生成，PR 须说明构建来源并提供可复现核对方式。
- **无动态代码执行**：拒绝 `eval`、`new Function`、远程拉取并执行脚本等绕过静态审查的行为。
- **遵守沙盒边界**：不得尝试调用或 polyfill 不支持的 Node.js 模块与 DOM API（如 `fs`、`child_process`、`require`、`window`、`XMLHttpRequest`、`WebSocket`）。
- **无硬编码凭据与隐蔽外传**：不得在代码、`default`、日志或注释中硬编码 API Key、Token 或私人服务器凭据；不得私自向未声明或与功能无关的统计、上报、短链或代理域名发送用户文本。
- **健壮性与取消支持**：向 `fetch` / `easydict.http.stream` 透传 `signal`，避免同步死循环、无界重试、高频轮询或超大响应体解析。
- **日志脱敏**：调用 `easydict.log` / `console` 时不得打印完整用户隐私数据、密钥或未脱敏的鉴权请求头。

### 3. 最小权限审查

| 权限项 | 审核标准 |
| --- | --- |
| `permissions.network` | 默认拒绝。优先使用 `scope: "public-https"`，精确声明 `origin`、最小 HTTP `methods` 与可选 `paths`，并在 `reason` 中说明用途。拒绝泛用域名、与功能无关的第三方域名或不必要的 `DELETE`/`PUT` 等写方法。 |
| `loopback` / `intranet` | 仅限本地模型（如 Ollama）或明确的自建/内网网关；明文 `http://` 必须显式指定端口且必须填写 `reason`。宿主安装时会展示醒目警告并始终硬封锁 Easydict 自身 `VaporServer` 监听端口；公网 HTTPS 的 DNS rebinding 属已知宿主代理边界，不视为插件可绕过项。 |
| `permissions.secrets` | 敏感凭据必须声明为 `type: "secret"` 且禁止设置 `default`。优先通过 `fetch` 的 `auth`（`bearer` / `header` / `query`）由宿主注入；签名类 API 优先声明 `permissions.secrets.signing`（`hmac-sha256` / `sha256` / `md5`）并使用 `easydict.crypto` 的 `{ secretRef }`。 |
| `allowDirectRead: true` | **高风险权限**。仅在协议确实无法通过 `auth` 或 `easydict.crypto` 表达时允许申请，必须提供清晰的 `directReadReason`，并在审查中确认密钥不会被写入日志、存储、剪贴板或发送至非目标域名。 |
| `storage` | 确认仅保存插件必要的用户数据（按插件隔离），不滥存敏感凭据或无上限数据。 |
| `clipboard` | 仅写剪贴板（宿主不开放读取），确认只在用户主动触发的 Action 或明确交互中调用。 |
| `ui` | 确认 `showToast` / `showText` / `query` 不会造成高频打扰或死循环触发查询。 |
| `services` | 仅能调用 Easydict 内置服务（宿主强制防递归且 `translate` 须显式传 `serviceId`），确认调用符合用户预期与隐私说明。 |
| `vocabulary` | 仅在用户明确触发收藏/生词相关流程时申请。 |
| `context` | 当前预留给扩展上下文元信息；结果区 Action 已自动获得基础查询字段与 `result` 快照，非必要不要申请。 |

### 4. 审核结论清单

审查完成后明确给出以下结论之一，并附对应依据：

- **通过**：自动化校验通过、命名空间合规、源码清晰无风险、权限最小且理由充分。
- **需修改**：存在权限过宽、缺少 `signal` 透传、错误/边界处理不足、说明缺失、误含生成产物或版本未递增等问题，逐项列出修复要求。
- **拒绝**：冒用 `app.easydict.*`、包含混淆/不可审查代码、硬编码凭据、隐蔽外传用户数据、滥用 `allowDirectRead` 或尝试突破沙盒/网络策略边界。
