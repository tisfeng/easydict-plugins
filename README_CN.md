# Easydict 插件中心

[English](./README.md) | 简体中文

[Easydict](https://github.com/tisfeng/Easydict) 的官方与社区插件中心仓库。

## 仓库结构

```text
easydict-plugins/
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
| `app.easydict.example.custom-translator` | `translation` | 使用宿主注入 Bearer 鉴权与配置项的 HTTPS 翻译服务 |
| `app.easydict.example.dictionary` | `dictionary` | 返回音标与释义的结构化词典服务 |
| `app.easydict.example.local-llm` | `translation` | 连接本地 Ollama 服务的环回（loopback）流式翻译服务 |
| `app.easydict.example.signed-translator` | `translation` | 使用宿主侧 HMAC-SHA256 签名的鉴权翻译服务 |
| `app.easydict.example.uppercase` | `translation` | 将输入文本转为大写的最小离线示例插件 |
| `app.easydict.example.vocabulary-action` | `action` | 将查词结果保存到隔离插件存储的 Action 插件 |

## 本地开发与校验

校验单个插件：

```bash
python3 scripts/easydict-plugin.py validate plugins/<plugin-id>
```

在不修改生成产物的前提下校验全部插件：

```bash
python3 scripts/build-registry.py --check
```

重建所有 `.edictplugin` 归档包与 `registry/registry.json`：

```bash
python3 scripts/build-registry.py
```
