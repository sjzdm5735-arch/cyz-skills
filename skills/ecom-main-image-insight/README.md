# 电商主图竞品洞察 (`ecom-main-image-insight`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/ecom-main-image-insight](https://github.com/dstmg/ecom-main-image-insight)**（原作者：**dstmg (电商腿毛哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`a8934a8663`](https://github.com/dstmg/ecom-main-image-insight/commit/a8934a86634c63bcb7889f995042cbdce3e4888b)），著作权归原作者所有。

将店透视商品列表、主图样本文件夹转化为结构化主图拆解、视觉识别与点击成交改版报告。

- **所属分类**：电商视觉与商品页
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/ecom-main-image-insight ~/.agents/skills/ecom-main-image-insight
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/ecom-main-image-insight" "$HOME/.agents/skills/ecom-main-image-insight"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `agents/openai.yaml`：Agent 界面展示配置

## 开源协议

[MIT](LICENSE)
