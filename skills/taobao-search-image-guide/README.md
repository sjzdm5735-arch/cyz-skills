# 淘宝搜索主图规范自查 (`taobao-search-image-guide`)

淘宝、天猫实物商品搜索主图设计与规范自查，辅助检查构图、营销字号、遮挡、留白与安全边框。

- **所属分类**：电商视觉与商品页
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/taobao-search-image-guide ~/.agents/skills/taobao-search-image-guide
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/taobao-search-image-guide" "$HOME/.agents/skills/taobao-search-image-guide"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `agents/openai.yaml`：Agent 界面展示配置

## 开源协议

[MIT](LICENSE)
