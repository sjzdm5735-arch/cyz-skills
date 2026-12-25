# 抖店草稿整理与上架核对 (`doudian-draft`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/doudian-listing-skill](https://github.com/dstmg/doudian-listing-skill/tree/main/skills/doudian-draft)**（原作者：**dstmg (电商腿毛哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`6f130b6f04`](https://github.com/dstmg/doudian-listing-skill/commit/6f130b6f0471e2e9973bd4ba6a86796ee218dcae)），著作权归原作者所有。

将商品资料与本地图片整理为抖店商品草稿结构，逐款核对规格、图片与定价边界（仅整理草稿，不自动发布）。

- **所属分类**：电商数据、推广与店铺运营
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/doudian-draft ~/.agents/skills/doudian-draft
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/doudian-draft" "$HOME/.agents/skills/doudian-draft"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `agents/openai.yaml`：Agent 界面展示配置

## 开源协议

[MIT](LICENSE)
