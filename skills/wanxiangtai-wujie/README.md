# 万相台无界版投放操作指南 (`wanxiangtai-wujie`)

面向淘宝和天猫运营查询万相台无界版操作逻辑，覆盖货品全站推、关键词与人群推广、活动助手及账户排障。

- **所属分类**：电商数据、推广与店铺运营
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/wanxiangtai-wujie ~/.agents/skills/wanxiangtai-wujie
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/wanxiangtai-wujie" "$HOME/.agents/skills/wanxiangtai-wujie"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `references/`：领域规则、字段映射与参考手册

## 开源协议

[MIT](LICENSE)
