# 闲鱼搜索下拉词采集与研究 (`xianyu-keyword-skill`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/xianyu-keyword-skill](https://github.com/dstmg/xianyu-keyword-skill)**（原作者：**dstmg (电商腿毛哥) / Yao** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`5b1fab229e`](https://github.com/dstmg/xianyu-keyword-skill/commit/5b1fab229ea935d03765168fa2b62b13db47c044)），著作权归原作者所有。

采集闲鱼搜索框两层下拉联想词，支持截图留证、来源去重、Excel 词库导出及可追加 HTML 研究报告。

- **所属分类**：搜索关键词与买家需求洞察
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/xianyu-keyword-skill ~/.agents/skills/xianyu-keyword-skill
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/xianyu-keyword-skill" "$HOME/.agents/skills/xianyu-keyword-skill"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `agents/openai.yaml`：Agent 界面展示配置

## 开源协议

[MIT](LICENSE)
