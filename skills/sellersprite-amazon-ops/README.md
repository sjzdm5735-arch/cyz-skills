# 卖家精灵亚马逊运营

> **开源收录归属声明**：本技能收录自开源项目 **[wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/sellersprite-amazon-ops)**（原作者：**wangge-ai (旺哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`333ef96848`](https://github.com/wangge-ai/wangge-skills/commit/333ef968482a14aaaad6f422193650005a05b145)），著作权归原作者所有。

用卖家精灵 MCP 做机会词扫描、竞品拆解、词库搭建和 Listing 方案。

## 快速使用

从仓库复制 `skills/sellersprite-amazon-ops` 整个目录到目标 Agent 的 Skills 目录，再给出实际输入和所需交付物。支持标准 SKILL.md 的环境可阅读此包；各平台的安装位置及工具能力以其官方说明为准。

```text
请用 $sellersprite-amazon-ops，根据我提供的资料完成卖家精灵亚马逊运营。
先说明输入范围和缺失信息，结论保留原始证据。
```

## 内容与依赖

- [SKILL.md](SKILL.md)：实际执行方法。
- [references/](references/)：配套方法与模板。

需用户的卖家精灵账号和可用 MCP 权限；本仓库只提供工作方法，不包含第三方客户端。

## 来源与验证范围

2026-10-08 完成安装结构、引用文件、常见凭证和本机路径检查；包含脚本的包还执行帮助命令及最小样例。结构检查不证明模型分析质量；ChatLab、飞书及商业 MCP 集成需用户自己的环境，本次未在其真实业务账户上重跑。

本包原创内容采用 [MIT](LICENSE)。外部工具、服务与平台的许可和账户权限由其提供方管理，本包不授予第三方服务使用权。
