# GPT-Image 工业级视觉风格模板库 (`gpt-image-2-style-library`)

> **开源收录归属声明**：本技能收录自开源项目 **[wangge-dev/awesome-gpt-image-2](https://github.com/wangge-dev/awesome-gpt-image-2/tree/main/agents/skills/gpt-image-2-style-library)**（原作者：**wangge-dev (旺哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`b477278bb2`](https://github.com/wangge-dev/awesome-gpt-image-2/commit/b477278bb2a36d4c59655eb0daa4ce48e8dbc4c4)），著作权归原作者所有。

基于结构化风格分类、场景标签与避坑约束，选择或改写电商与商业视觉图像生成提示词模板。

- **所属分类**：电商视觉与商品页
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/gpt-image-2-style-library ~/.agents/skills/gpt-image-2-style-library
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/gpt-image-2-style-library" "$HOME/.agents/skills/gpt-image-2-style-library"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `references/`：领域规则、字段映射与参考手册
- `agents/openai.yaml`：Agent 界面展示配置

## 开源协议

[MIT](LICENSE)
