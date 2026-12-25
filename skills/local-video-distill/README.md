# 本地视频课程知识蒸馏 (`local-video-distill`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/local-video-distill](https://github.com/dstmg/local-video-distill)**（原作者：**dstmg (电商腿毛哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`adacb5b8fa`](https://github.com/dstmg/local-video-distill/commit/adacb5b8fa531469e9c7fc9c649acc20a0e35b95)），著作权归原作者所有。

将本地视频课程或录屏蒸馏为带时间戳的逐字原稿、结构化学习指南与关键证据索引。

- **所属分类**：视频蒸馏与制作
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/local-video-distill ~/.agents/skills/local-video-distill
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/local-video-distill" "$HOME/.agents/skills/local-video-distill"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `examples/`：脱敏输入输出示例

## 开源协议

[MIT](LICENSE)
