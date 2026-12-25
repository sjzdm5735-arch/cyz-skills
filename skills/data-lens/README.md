# Data Lens 证据型混合资料深度分析 (`data-lens`)

> **开源收录归属声明**：本技能收录自开源项目 **[wangge-ai/data-lens](https://github.com/wangge-ai/data-lens)**（原作者：**wangge-ai (旺哥)** · 协议：**[Apache-2.0](LICENSE)** · 同步基准提交：[`c362272a50`](https://github.com/wangge-ai/data-lens/commit/c362272a50e818ce2275fdcb5eb1a303d8d3d7f5)），著作权归原作者所有。

面向智能体的证据型深度分析包，从表格、文本、PDF、图片及混合资料中建立跨来源证据链、统计检验与决策报告。

- **所属分类**：深度分析、研究与开源雷达
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/data-lens ~/.agents/skills/data-lens
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/data-lens" "$HOME/.agents/skills/data-lens"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `agents/openai.yaml`：Agent 界面展示配置

## 开源协议

[Apache-2.0](LICENSE)
