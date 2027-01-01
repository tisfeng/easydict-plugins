# AGENTS.md

`easydict-plugins` 是 [Easydict](https://github.com/tisfeng/Easydict) 的官方与社区插件中心仓库，托管插件源码、打包产物（`.edictplugin`）、市场索引（`registry/registry.json`）、公开 Schema/类型定义及零依赖校验与打包脚本。`AGENTS.md` 是 Agent 的唯一任务入口；专题规则只在 `docs/agents/` 维护。

## 外部贡献

提交或协助编写社区插件 PR 前，先阅读[社区插件提交与安全审核基线](docs/agents/plugin-submission-and-security.md)。如果你不熟悉插件权限模型或尚未完整理解、审查并验证改动（包括 AI 生成的代码），请先在仓库提 Issue 讨论，不要直接提交未验证的 PR。

## 任务模式

### 计划模式

- 用户要求方案、分析、解释或评估时，只读取和检查现状并给出答复，不修改文件、Git 或外部服务。

### 执行模式

用户要求修改、修复、更新、实现或执行时，按以下顺序完成任务：

1. **执行前**：按[任务路由](#任务路由)读取对应专题规则；涉及仓库结构、脚本契约或安全边界改动时，同步核对 `schema/`、`scripts/` 与 `.github/workflows/`。
2. **实现与验证**：完成范围内修改，并按[校验与 CI](docs/agents/validation-and-ci.md)执行对应检查（插件校验、`build-registry.py --check`、JSON/Markdown 链接检查及受影响脚本测试）。
3. **Review**：涉及 `scripts/`、`schema/`、CI 工作流或社区插件安全边界的改动，验证通过后逐项对照安全基线与编码规范复核；纯文档排版及明确的低风险文案改动可免除。修复有效问题后重新验证。
4. **交付**：必要验证通过后创建本地提交（用户明确要求不提交或无差异时除外）。汇报真实改动、验证结果与未覆盖缺口。

### 通用规则

- 发现用户指令有明显错误、违反安全基线或与现有契约冲突时明确指出原因；无法确认修改授权时保持只读。
- 用户的禁止、范围和顺序要求优先。`push`、创建或合并 Pull Request、发布及其他外部写入仅在用户明确要求时执行。
- 回复使用用户当前请求的语言；已有文档保持原语言；代码标识、API 名称、命令、路径、插件 ID、品牌名称和固定输出契约保留原文。
- 文档统一使用相对仓库路径，不写入机器本地绝对路径。公开外部引用使用可访问的 HTTPS URL。
- `packages/` 与 `registry/registry.json` 是生成产物，默认不要手工编辑，也不随社区插件 PR 重复提交；由 `publish-registry.yml` 在合入 `main` 后自动重建（维护者明确要求本地重建时除外）。

## Review guidelines

- 审查插件时，优先核对**命名空间隔离**（`app.easydict.*` 仅限官方插件，因为 `build-registry.py` 会自动标记 `verified: true`）、**最小权限**（`network`、`services` 与 `secrets.allowDirectRead`）和**代码透明度**（可读源码、无混淆、无越权或隐藏请求）。
- 审查 `scripts/` 与 `.github/workflows/` 时，优先保持零第三方依赖、与 `schema/manifest.schema.json` 一致、原子写入以及 CI 检查与本地校验入口一致。
- 自动化校验只覆盖结构、边界与打包完整性，**不替代**针对业务逻辑与恶意行为的人工安全审查。

## 任务路由

- 本地校验、CI 工作流与生成产物边界：[`validation-and-ci.md`](docs/agents/validation-and-ci.md)
- 仓库编码规范（Python 脚本、插件 JS/Manifest、Schema 同步与文档）：[`coding-guidelines.md`](docs/agents/coding-guidelines.md)
- 社区插件提交流程与安全审核基线：[`plugin-submission-and-security.md`](docs/agents/plugin-submission-and-security.md)
- Manifest JSON Schema（Draft 2020-12）：[`manifest.schema.json`](schema/manifest.schema.json)
- 插件 SDK 类型定义（API v1）：[`easydict.d.ts`](schema/easydict.d.ts)
- 插件开发指南与主应用架构文档（上游公开仓）：[Easydict Plugin Developer Guide](https://github.com/tisfeng/Easydict/blob/main/docs/plugins/README.md)
