# 中文社媒热点与评论舆情深挖 (`research-social-insights`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/personal-ai-workbench](https://github.com/dstmg/personal-ai-workbench/tree/main/skills/research-social-insights)**（原作者：**dstmg (电商腿毛哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`dd949fbd38`](https://github.com/dstmg/personal-ai-workbench/commit/dd949fbd3866d33b1115e1ad7cd3957a16d5af99)），著作权归原作者所有。

围绕指定主题深挖国内社媒平台讨论、一二级评论、观点阵营、真实痛点与需求信号，输出证据化洞察报告。

- **所属分类**：社媒账号与资料采集整理
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/research-social-insights ~/.agents/skills/research-social-insights
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/research-social-insights" "$HOME/.agents/skills/research-social-insights"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `agents/openai.yaml`：Agent 界面展示配置

## 开源协议

[MIT](LICENSE)
