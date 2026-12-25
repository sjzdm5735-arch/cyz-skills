# 淘宝搜索下拉词采集与研究 (`taobao-keyword-skill`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/taobao-keyword-skill](https://github.com/dstmg/taobao-keyword-skill)**（原作者：**dstmg (电商腿毛哥) / Yao** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`ee7bcf356d`](https://github.com/dstmg/taobao-keyword-skill/commit/ee7bcf356dc1bedd2fb83c7d2fd02b29aa55d36e)），著作权归原作者所有。

以低风险最小验证与人工协同方式研究淘宝搜索下拉词，支持截图留证、离线两层扩词及 Excel/HTML 报告导出。

- **所属分类**：搜索关键词与买家需求洞察
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/taobao-keyword-skill ~/.agents/skills/taobao-keyword-skill
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/taobao-keyword-skill" "$HOME/.agents/skills/taobao-keyword-skill"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `agents/openai.yaml`：Agent 界面展示配置

## 开源协议

[MIT](LICENSE)
