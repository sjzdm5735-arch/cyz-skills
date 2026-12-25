---
name: ecommerce-batch-listing
description: 对接「电商批量上架助手（商品运营台 · Goods Workspace）」本机 23 个 MCP 工具与多平台 Excel 商品模板，支持拼多多、淘宝/天猫、抖店商品资料整理、AI 生图规划审图、在售商品采集与多店防重草稿保存。
---

# 电商批量上架助手 · MCP 与多店草稿协同 Skill (`ecommerce-batch-listing`)

> **上游原项目归属（Apache-2.0）**：本技能包基于开源项目 **[XXm222/ecommerce-batch-listing](https://github.com/XXm222/ecommerce-batch-listing)**（电商批量上架助手 / 商品运营台 · Goods Workspace）封装收录，完整保留原项目 `LICENSE` 与 `NOTICE`。桌面安装包与预编译浏览器桥接运行时请前往原项目官方 Releases 获取。

## 核心能力与适用场景

1. **全链路本机 MCP 协同（23 个工具）**：
   - 当本机启动「电商批量上架助手」并在「设置 → 连接与环境 → MCP 通道」开启 Streamable HTTP MCP 服务（默认 `http://127.0.0.1:19527/mcp`，独立 Bearer 密钥鉴权）后，Agent 可直接编排完整上架链路：
     - **环境与店铺检查**：`get_workspace_status`、`list_shops`、`list_templates`、`get_template_spec`、`get_listing_guide`
     - **在售采集与商品库维护**：`read_shop_listings`、`read_shop_listing_detail`、`import_shop_listings_to_library`、`import_paths`、`list_products`、`get_product`、`upsert_product`
     - **原生 BYOK AI 生图与审图入库**：`ai_image_list_providers`、`ai_image_import_references`、`ai_image_generate_titles`、`ai_image_plan_slots`、`ai_image_generate_slot`、`ai_image_generate_batch`、`ai_image_preview_asset`、`ai_image_commit_product`
     - **多店防重保存草稿与任务监控**：`save_to_draft`、`get_tasks`、`stop_tasks`
2. **离线 Excel 商品资料模板整理**：
   - 即使未启动桌面端 MCP，也可依据 `resources/templates/` 下的拼多多、淘宝/天猫、抖店官方验证模板规范，将零散商品参数与图片清单整理成可直接导入的商品表。

## 执行边界与安全规范

- **只存草稿、真店已验类目优先**：遵循原项目安全设计，仅将商品保存至各平台商家后台草稿箱，由运营人工最终核对发布；遇到未验证的复杂叶子类目应调用 `get_template_spec` 核实必填项并明确提示，禁止盲填。
- **不接触明文密码与平台密钥**：店铺登录态与生图模型 API Key 均由本地桌面端 `safeStorage` 托管，Agent 仅通过本机受权 MCP 接口交互。
- **源码与工具定义参考**：
  - MCP 工具完整入参与返回结构见 `electron/mcp-server.ts`
  - 平台适配器实现见 `electron/platforms/`（拼多多 `pdd-adapter.ts`、淘宝 `taobao-adapter.ts`、抖店 `douyin-adapter.ts`）
  - 标准 Excel 模板见 `resources/templates/`
