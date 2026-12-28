# GitHub 开源项目每日选品雷达 (`github-radar`)

> **开源收录归属声明**：本技能收录自开源项目 **[wangge-dev/github-radar](https://github.com/wangge-dev/github-radar)**（原作者：**wangge-dev (旺哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`639ff0a5a3`](https://github.com/wangge-dev/github-radar/commit/639ff0a5a3560978524702a06acc1f804986f9cb)），著作权归原作者所有。

零依赖本地 GitHub 开源仓库发现与选品雷达，支持行业预设检索、多维透明打分、周报卡片与可复用 Skill 候选筛选。

- **所属分类**：深度分析、研究与开源雷达
- **完整独立运行仓库（含本地 Web 雷达服务、预览图与每日自动同步）**：[sjzdm5735-arch/github-radar](https://github.com/sjzdm5735-arch/github-radar)
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/github-radar ~/.agents/skills/github-radar
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/github-radar" "$HOME/.agents/skills/github-radar"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界

## 开源协议

[MIT](LICENSE)
