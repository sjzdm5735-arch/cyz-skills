# 电商搜索结果页竞品洞察 (`ecom-search-competitor-insight`)

把搜索结果页商品列表 Excel 转成市场集中度、价格销量带、高频词根打法与经营动作报告。

- **所属分类**：电商数据、推广与店铺运营
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/ecom-search-competitor-insight ~/.agents/skills/ecom-search-competitor-insight
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/ecom-search-competitor-insight" "$HOME/.agents/skills/ecom-search-competitor-insight"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `examples/`：脱敏输入输出示例

## 开源协议

[MIT](LICENSE)
