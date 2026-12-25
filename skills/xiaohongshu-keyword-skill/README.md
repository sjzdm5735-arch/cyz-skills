# 小红书搜索下拉词两层采集 (`xiaohongshu-keyword-skill`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/xiaohongshu-keyword-skill](https://github.com/dstmg/xiaohongshu-keyword-skill)**（原作者：**dstmg (电商腿毛哥) / Yao** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`7354a54b8e`](https://github.com/dstmg/xiaohongshu-keyword-skill/commit/7354a54b8e70a4e3a25e42ead91f1f46c5da51d6)），著作权归原作者所有。

采集小红书搜索下拉两层联想词，保留截图证据与来源路径，结合需求分类与商业价值评分导出 Excel 词表。

- **所属分类**：搜索关键词与买家需求洞察
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/xiaohongshu-keyword-skill ~/.agents/skills/xiaohongshu-keyword-skill
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/xiaohongshu-keyword-skill" "$HOME/.agents/skills/xiaohongshu-keyword-skill"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `templates/`：报告或导出模板

## 开源协议

[MIT](LICENSE)
