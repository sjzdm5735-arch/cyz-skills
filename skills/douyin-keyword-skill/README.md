# 抖音搜索下拉词两层采集 (`douyin-keyword-skill`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/douyin-keyword-skill](https://github.com/dstmg/douyin-keyword-skill)**（原作者：**dstmg (电商腿毛哥) / Yao** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`021317d4a2`](https://github.com/dstmg/douyin-keyword-skill/commit/021317d4a2abf824d184bc7133ba4561a4c7c23c)），著作权归原作者所有。

通过浏览器采集抖音搜索框两层联想词，逐次截图留证、记录下拉位置与路径，评估商业转化价值并导出 Excel。

- **所属分类**：搜索关键词与买家需求洞察
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/douyin-keyword-skill ~/.agents/skills/douyin-keyword-skill
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/douyin-keyword-skill" "$HOME/.agents/skills/douyin-keyword-skill"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `examples/`：脱敏输入输出示例
- `templates/`：报告或导出模板

## 开源协议

[MIT](LICENSE)
