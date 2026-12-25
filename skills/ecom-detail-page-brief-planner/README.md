# 电商详情页改版 Brief 规划 (`ecom-detail-page-brief-planner`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/ecom-detail-page-brief-planner](https://github.com/dstmg/ecom-detail-page-brief-planner)**（原作者：**dstmg (电商腿毛哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`a3b2ffc346`](https://github.com/dstmg/ecom-detail-page-brief-planner/commit/a3b2ffc34655db98f45a9a3499304eac2779cc9a)），著作权归原作者所有。

基于买家评价、问大家、产品资料与竞品详情页素材，按买家顾虑消除顺序生成逐屏详情页改版 Brief。

- **所属分类**：电商视觉与商品页
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/ecom-detail-page-brief-planner ~/.agents/skills/ecom-detail-page-brief-planner
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/ecom-detail-page-brief-planner" "$HOME/.agents/skills/ecom-detail-page-brief-planner"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `agents/openai.yaml`：Agent 界面展示配置

## 开源协议

[MIT](LICENSE)
