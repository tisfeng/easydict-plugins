# 编码规范

校验与 CI 流程见 [`validation-and-ci.md`](validation-and-ci.md)，提交流程与安全边界见 [`plugin-submission-and-security.md`](plugin-submission-and-security.md)。

## 通用原则

- **自动化优先**：能可靠判定的格式、字段、大小与安全约束优先写入 [`schema/manifest.schema.json`](../../schema/manifest.schema.json) 和 [`scripts/easydict-plugin.py`](../../scripts/easydict-plugin.py)，新增或调整校验规则时用合法与违规样例各验证一次。
- **简洁优先**：保持目录、脚本与插件代码精简自包含，避免过度抽象、无用配置项和重复实现。
- **职责清晰**：插件源码（`plugins/`）、公开契约（`schema/`）、工具脚本（`scripts/`）、生成产物（`packages/`、`registry/`）与规范文档（`docs/agents/`）各司其职。
- **不叠历史补丁**：脚本或插件结构明显臃肿时，在先盘点既有对外契约、字段限制与不可丢失边界的前提下直接重写简化。
- **注释与路径**：仅为重要约束、非直观设计或边界理由添加简洁注释。仓库文档统一使用相对路径，不写入机器本地绝对路径。

## Python 工具脚本（`scripts/`）

- **零第三方依赖**：[`easydict-plugin.py`](../../scripts/easydict-plugin.py) 与 [`build-registry.py`](../../scripts/build-registry.py) 仅允许使用 Python 标准库，确保 CI 与用户开箱即用。
- **兼容目标**：兼容 Python 3.12+，保留 `from __future__ import annotations` 与清晰的类型标注。
- **单一事实来源与同步**：`easydict-plugin.py` 的校验逻辑（字段白名单、正则、枚举、体积与像素限制）必须与 [`schema/manifest.schema.json`](../../schema/manifest.schema.json) 保持一致。
- **安全与原子写入**：
  - 解压、扫描与打包必须拒绝符号链接、路径穿越（`..`）、绝对路径与反斜杠路径，并忽略 `.DS_Store`、`__MACOSX`、`.git` 及 `._*`。
  - 生成 `.edictplugin` 归档时沿用临时文件 + 校验 + `os.replace` 的原子替换模式。
- **CLI 契约稳定**：保留 `init`、`validate`、`pack` 与 `--check` 等现有子命令和退出码语义；调整输出或参数时同步更新 `README.md`、`README_CN.md`、CI 工作流和相关文档。

## 插件源码（`plugins/<plugin-id>/`）

- **目录与 ID 一致**：目录名必须与 `manifest.json` 的 `id` 完全相同（`build-registry.py` 会强制校验），ID 全局唯一。
- **单文件自包含运行时**：
  - 插件运行在 macOS 原生 `JavaScriptCore`（ES2022+，`PluginRunner.xpc` 沙盒）中，没有 Node.js 内置模块（`fs`、`path`、`http`、`crypto`、`Buffer`、`process`、`require` 等）和浏览器 DOM API（`window`、`document`、`localStorage`、`XMLHttpRequest`、`WebSocket` 等）。
  - 入口文件 `main.js` 必须是合法 UTF-8 的单文件脚本；如使用 TypeScript 或纯 JS 工具库开发，须先打包为单文件并保留可读代码（见[安全审核基线](plugin-submission-and-security.md#2-代码透明度与运行时安全)）。
  - 顶层声明入口函数：普通 Service 实现 `translate(query)`，流式 Service（`services[0].streaming: true`）实现 `async function* translate(query)`，Action 实现 `manifest.json` 中 `actions[].handler` 指定的全局函数。
- **类型提示与 Schema 引用**：
  - `manifest.json` 建议包含 `"$schema": "../../schema/manifest.schema.json"`。
  - 新增插件的 `main.js` 顶部建议添加 `/// <reference path="../../schema/easydict.d.ts" />`。
- **异步取消与错误处理**：
  - 发起 `fetch` 或 `easydict.http.stream` 时始终透传 `signal: query.signal`（或 `context.signal`）。
  - 显式处理非 2xx HTTP 状态码与缺失可选字段，返回清晰错误，避免静默吞错或无限循环。
- **Manifest 约束要点**：
  - `manifestVersion` 与 `apiVersion` 固定为 `1`。
  - `services` 最多声明 1 个实例；`services` 与 `actions` 至少声明其一。
  - `icon` 仅支持包内相对路径 PNG（≤ 512 KB 且 ≤ 512×512 px），省略时由宿主回退到 SF Symbol。
  - `type: "secret"` 的配置项禁止设置 `default`。
  - `actions[].contexts` 中 `query-result`（及别名 `result`）为当前生效入口，`input-text` 与 `selection` 为预留值。

## Schema 与公开契约（`schema/`）

- [`schema/manifest.schema.json`](../../schema/manifest.schema.json) 与 [`schema/easydict.d.ts`](../../schema/easydict.d.ts) 对应 Easydict 主应用的公开插件契约（API v1）。
- 不要在本仓库单方面新增、删除或变更公开协议字段；契约变更应先在 [tisfeng/Easydict](https://github.com/tisfeng/Easydict) 确认并同步两仓文件，再视需要更新 `scripts/easydict-plugin.py` 与 `scripts/build-registry.py`。

## 生成产物（`packages/`、`registry/registry.json`）

- 禁止手工编辑 `packages/*.edictplugin` 或 `registry/registry.json`（包括手动改版本号、SHA-256、`verified`、`downloadURL` 等字段）。
- `verified` 由 `build-registry.py` 按 `plugin_id.startswith("app.easydict.")` 自动派生，`tags` 与 `permissionsSummary` 同样由 Manifest 自动派生。

## 文档规范

- `README.md` 保持英文，`README_CN.md` 保持简体中文；结构、示例插件清单与命令有变更时同步更新两份文件，并保持顶部中英文互跳链接有效。
- `AGENTS.md` 与 `docs/agents/*.md` 使用简体中文，保留代码标识、命令、路径、插件 ID 与契约字段原文。
- 新增或重命名文档时同步检查仓库内所有相对 Markdown 链接。
