# 淘系推广报表诊断看板 (`taobao-promotion-diagnosis-dashboard`)

基于本地淘宝/天猫推广导出报表生成支持筛选、排序、多维穿透与确定性问题诊断的本地交互式 HTML 看板。

- **所属分类**：电商数据、推广与店铺运营
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/taobao-promotion-diagnosis-dashboard ~/.agents/skills/taobao-promotion-diagnosis-dashboard
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/taobao-promotion-diagnosis-dashboard" "$HOME/.agents/skills/taobao-promotion-diagnosis-dashboard"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `examples/`：脱敏输入输出示例

## 开源协议

[MIT](LICENSE)
