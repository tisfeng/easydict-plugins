# 校验与 CI

本仓库是纯数据、文档与零依赖 Python 工具仓库，不需要 Xcode、Swift 或 Node.js 构建链。

## 本地环境

- **必需**：Python 3.12+（与 GitHub Actions CI 的 `python-version: "3.12"` 一致），`scripts/` 仅使用标准库，无第三方依赖。
- **可选**：TypeScript CLI（`tsc`），用于在提交或审查插件时做 JSDoc / `easydict.d.ts` 静态类型检查。

## 常用命令

```bash
# 1. 创建新插件脚手架（模板：service | dictionary | action | streaming）
python3 scripts/easydict-plugin.py init plugins/<plugin-id> --template service --id <plugin-id> --name "<Display Name>"

# 2. 校验单个插件目录或 .edictplugin 归档包
python3 scripts/easydict-plugin.py validate plugins/<plugin-id>
python3 scripts/easydict-plugin.py validate packages/<plugin-id>-<version>.edictplugin

# 3. 校验并打包单个插件到指定路径
python3 scripts/easydict-plugin.py pack plugins/<plugin-id> -o /path/to/<plugin-id>-<version>.edictplugin

# 4. 校验全部插件并试打包到临时目录（不修改 packages/ 与 registry/registry.json）
python3 scripts/build-registry.py --check

# 5. 构建新版本包，复用内容一致的旧包并更新 packages/*.edictplugin 与 registry/registry.json（维护者发布或本地核对时使用）
python3 scripts/build-registry.py
```

### TypeScript / JS 可选静态检查

检查单个插件脚本时，可结合 [`schema/easydict.d.ts`](../../schema/easydict.d.ts) 运行 `tsc`：

```bash
# 插件顶部已声明 /// <reference path="../../schema/easydict.d.ts" /> 时：
tsc --noEmit --allowJs --checkJs --lib es2022 --target es2022 plugins/<plugin-id>/main.js

# 插件未声明 triple-slash reference 时，显式传入类型定义文件：
tsc --noEmit --allowJs --checkJs --lib es2022 --target es2022 schema/easydict.d.ts plugins/<plugin-id>/main.js
```

> 插件开发上手与 API 手册见 [`../DEVELOPMENT_CN.md`](../DEVELOPMENT_CN.md) / [`../DEVELOPMENT.md`](../DEVELOPMENT.md)。仓库内示例插件的 `main.js` 均使用 `/// <reference path="../../schema/easydict.d.ts" />`，且 `manifest.json` 使用 `"$schema": "../../schema/manifest.schema.json"`。

## 变更对应验证矩阵

| 变更范围 | 必跑验证 | 补充说明 |
| --- | --- | --- |
| 仅文档（`AGENTS.md`、`docs/`、`README*.md`） | 核对 Markdown 相对链接与目标文件存在、JSON/命令样例准确、无机器本地绝对路径 | `pr-check.yml` **不会**在纯文档改动时触发；可按需补跑 `python3 scripts/build-registry.py --check` 核对仓库基线 |
| 新增或修改插件（`plugins/<plugin-id>/`） | `python3 scripts/easydict-plugin.py validate plugins/<plugin-id>` + `python3 scripts/build-registry.py --check` | 人工逐项完成[安全审核基线](plugin-submission-and-security.md#安全审核基线)；本地有 `tsc` 时补充静态类型检查；确认 `main.js` 无依赖且与 `manifest.json` 一致 |
| 修改脚本（`scripts/*.py`） | `python3 -m py_compile scripts/easydict-plugin.py scripts/build-registry.py` + `python3 scripts/build-registry.py --check` + 验证受影响 CLI 子命令与正反样例 | 运行 `python3 -m unittest discover -s tests` |
| 修改 Schema 或类型定义（`schema/`） | 校验 `schema/manifest.schema.json` 为合法 JSON + `python3 scripts/build-registry.py --check` | 核对与 `scripts/easydict-plugin.py` 校验逻辑及上游 `Easydict` API v1 契约一致 |
| 修改 CI 工作流（`.github/workflows/`） | 解析 YAML 语法 + 本地复现工作流中的全部校验命令 | 核对触发路径、权限（最小 `contents` 权限）与分支条件 |
| 涉及生成产物（`packages/`、`registry/registry.json`） | `python3 scripts/easydict-plugin.py validate <archive>` + 校验 `registry/registry.json` JSON 合法性、SHA-256 及版本对应关系 | 默认由 `publish-registry.yml` 在 `main` 自动生成；手工提交时须与 `plugins/` 严格同步 |

## GitHub Actions CI 工作流

### 1. PR 校验（[`.github/workflows/pr-check.yml`](../../.github/workflows/pr-check.yml)）

- **触发条件**：`pull_request` 且变更涉及 `plugins/**`、`scripts/**`、`schema/**`、`tests/**` 或 `.github/workflows/pr-check.yml`。
- **执行步骤**（Python 3.12）：
  1. 运行 `python3 -m unittest discover -s tests`。
  2. 遍历 `plugins/*/` 逐一执行 `python3 scripts/easydict-plugin.py validate "${dir}"`。
  3. 执行 `python3 scripts/build-registry.py --check`（在临时目录打包并复验，同时检查目录名与 `manifest.id` 一致性及 ID 唯一性）。
- **覆盖边界**：不触发纯文档/索引 PR，不运行 `tsc`，也不检查社区插件的业务逻辑、混淆情况或恶意意图。

### 2. 索引发布（[`.github/workflows/publish-registry.yml`](../../.github/workflows/publish-registry.yml)）

- **触发条件**：`push` 到 `main` 且变更涉及 `plugins/**`、`scripts/build-registry.py` 或 `scripts/easydict-plugin.py`；或手动 `workflow_dispatch`。
- **执行步骤**（Python 3.12，`contents: write`）：
  1. 执行 `python3 scripts/build-registry.py`，校验并复用同版本同内容的包，生成新包并重写 `registry/registry.json`（含 UTC `updatedAt`）。
  2. 若 `packages/` 或 `registry/registry.json` 有变更，由 `github-actions[bot]` 自动提交 `chore(registry): rebuild packages and registry.json` 并推送回 `main`。

同版本文件内容变化时，检查和构建都会失败。请递增版本，不要覆盖旧包，以免客户端缓存的索引校验失败。旧版清单可能不符合新 CLI 要求，历史归档不参与当前索引校验。

### 已知 CI 限制与运维提示

- **不会自动清理旧包**：`publish-registry.yml` 只生成当前 `plugins/` 对应版本的 `.edictplugin`，不会自动删除旧版本或已移除插件在 `packages/` 中遗留的归档文件；版本删除或插件下线时须由维护者手工清理对应旧包。
- **`schema/**` 变动不触发自动发布**：修改 `schema/manifest.schema.json` 或 `schema/easydict.d.ts` 会触发 `pr-check.yml`，但不会自动触发 `publish-registry.yml`。
- **`updatedAt` 时间戳抖动**：每次运行 `python3 scripts/build-registry.py` 都会按当前 UTC 时间重写 `registry/registry.json` 的 `updatedAt`，即使包体字节未变化也会产生 diff，因此验证时统一优先使用 `--check`。
- **本地验证与真实宿主运行**：本仓库脚本只做离线静态校验和打包，不能替代在 Easydict 客户端的沙盒 XPC 环境（`PluginRunner.xpc`）中实测翻译、流式输出、凭据注入、取消与错误处理。
