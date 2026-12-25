# CYZ 双仓 Skill 与脚本一键收录器 (`cyz-skill-collector`)

将外部发现的开源 Skill、本地目录或独立脚本经脱敏扫描与标准化后，一键收录并推送至 CYZ 公开仓或私有仓。

- **所属分类**：设计、RPA 自动化与 Skill 工程
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/cyz-skill-collector ~/.agents/skills/cyz-skill-collector
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/cyz-skill-collector" "$HOME/.agents/skills/cyz-skill-collector"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界

## 开源协议

[MIT](LICENSE)
