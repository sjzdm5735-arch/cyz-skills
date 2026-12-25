# 电商批量上架助手 · 商品运营台 (`ecommerce-batch-listing`)

> **原作者与上游出处声明（Apache-2.0 第 4 条）**
> - **原项目名称**：电商批量上架助手（商品运营台 · Goods Workspace）
> - **原作者 / 官方仓库**：[XXm222/ecommerce-batch-listing](https://github.com/XXm222/ecommerce-batch-listing)
> - **开源协议**：[Apache-2.0](LICENSE)（随附完整原始 [NOTICE](NOTICE) 声明）
> - **当前同步上游提交**：[`749ed0e012`](https://github.com/XXm222/ecommerce-batch-listing/commit/749ed0e012b584adb4ffe197bbd4a4d59b5646c6)

支持**拼多多、淘宝/天猫、抖店**的多店批量草稿上架、一键防重差异化调价、原生 BYOK AI 生图工作台与 **23 个全链路本机 MCP 工具**（`127.0.0.1:19527/mcp`）。

## 本收录包变更说明（Apache-2.0 Modification Notice）

为适配 `cyz-skills` 智能体技能目录并保持 Git 仓库轻量，本目录在原项目源码基础上做了以下明确变更（未修改核心业务源码与版权声明）：

1. **新增 Agent 技能定义**：新增 [`SKILL.md`](SKILL.md) 与 [`agents/openai.yaml`](agents/openai.yaml)，便于 Claude Code、Codex、Antigravity 等 Agent 直接识别并编排本机 23 个 MCP 工具及 `resources/templates/` 商品表格模板。
2. **精简大体积预编译二进制与静态附件**：移除了 `resources/bridge-runtime/` 下的跨平台预编译可执行文件（`.exe` / Mach-O 二进制）、`resources/browser-extension/*.zip` 压缩包、`项目文档/` 下的大型 PDF/Docx 演示附件及赞赏/联系方式图片。
3. **获取完整桌面端安装包**：如需开箱即用的 macOS / Windows 桌面客户端与内置浏览器桥接运行时，请直接前往原作者官方仓库下载：[XXm222/ecommerce-batch-listing Releases](https://github.com/XXm222/ecommerce-batch-listing/releases)。

## 安装 Skill 到本地 Agent

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/ecommerce-batch-listing ~/.agents/skills/ecommerce-batch-listing
```

## 目录结构

- `SKILL.md`：Agent 编排 23 个本机 MCP 工具与多平台模板的技能说明
- `LICENSE` & `NOTICE`：原项目 Apache-2.0 许可证与出处声明（完整保留）
- `electron/mcp-server.ts`：23 个全链路 MCP 工具服务端源码定义
- `electron/platforms/`：拼多多、淘宝/天猫、抖店平台草稿与采集适配器源码
- `resources/templates/`：拼多多、淘宝、抖店标准商品导入 Excel 模板与示例
