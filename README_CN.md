# Easydict 插件中心

[English](./README.md) | 简体中文

[Easydict](https://github.com/tisfeng/Easydict) 的官方与社区插件中心仓库。

> **第一次写插件？** 请直接阅读[插件开发指南（`docs/DEVELOPMENT_CN.md`）](./docs/DEVELOPMENT_CN.md)，包含快速上手、`manifest.json` 速查、运行时 JS API 手册、4 类可直接复制改写的模板及常见问题排查。

升级旧插件时，请先看[权限迁移说明](./docs/DEVELOPMENT_CN.md#25-permissions)。存储和签名无需声明，交互接口仅限用户触发的 Action。

## 开发文档

- **[插件开发指南](./docs/DEVELOPMENT_CN.md)**（[English](./docs/DEVELOPMENT.md)）—— 零门槛上手流程、完整接口手册、代码模板与 FAQ
- [Manifest JSON Schema](./schema/manifest.schema.json) 与 [TypeScript 类型定义（`easydict.d.ts`）](./schema/easydict.d.ts)
- [社区插件提交流程与安全审核基线](./docs/agents/plugin-submission-and-security.md)

## 仓库结构

```text
easydict-plugins/
├── docs/
│   ├── DEVELOPMENT.md        # 插件开发指南与接口手册（英文）
│   ├── DEVELOPMENT_CN.md     # 插件开发指南与接口手册（中文）
│   └── agents/               # 协作规范、安全审核基线与 CI 说明
├── plugins/                  # 插件源码目录（plugins/<plugin-id>/）
├── packages/                 # 打包后的 .edictplugin 归档（<id>-<version>.edictplugin）
├── registry/
│   └── registry.json         # 供 Easydict 读取的市场索引文件
├── schema/
│   ├── manifest.schema.json  # manifest.json 的 JSON Schema
│   └── easydict.d.ts         # Easydict 插件 SDK 的 TypeScript 类型定义
├── scripts/
│   ├── easydict-plugin.py    # 零依赖插件校验与打包 CLI
│   └── build-registry.py     # 校验插件、生成安装包并更新 registry.json
└── .github/workflows/
    ├── pr-check.yml          # 校验 PR 中的插件提交
    └── publish-registry.yml  # 推送到 main 时重建安装包与 registry.json
```

## 内置示例插件

| 插件 ID | 分类 | 说明 |
| --- | --- | --- |
| `app.easydict.example.custom-translator` | `translation` | 支持自定义 Base URL、宿主注入 Bearer 鉴权与配置项的 HTTP/HTTPS 翻译服务 |
| `app.easydict.example.dictionary` | `dictionary` | 返回音标与释义的结构化词典服务 |
| `app.easydict.example.local-llm` | `translation` | 支持自定义 Ollama 地址（本地、局域网或远程 HTTPS）的流式翻译服务 |
| `app.easydict.example.signed-translator` | `translation` | 使用宿主侧 HMAC-SHA256 签名的鉴权翻译服务 |
| `app.easydict.example.uppercase` | `translation` | 将输入文本转为大写的最小离线示例插件 |
| `app.easydict.example.vocabulary-action` | `action` | 将查词结果保存到隔离插件存储的 Action 插件 |

## 本地开发与校验

初始化新插件脚手架（`service`、`dictionary`、`action` 或 `streaming`）：

```bash
python3 scripts/easydict-plugin.py init plugins/<plugin-id> --template service --id <plugin-id> --name "<Display Name>"
```

校验单个插件：

```bash
python3 scripts/easydict-plugin.py validate plugins/<plugin-id>
```

在不修改生成产物的前提下校验全部插件：

```bash
python3 scripts/build-registry.py --check
```

构建新包并更新索引。同版本包内容一致时保留原始字节，内容有变化须先升版。

```bash
python3 scripts/build-registry.py
```
