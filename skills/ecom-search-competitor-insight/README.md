# 电商搜索结果页竞品洞察 (`ecom-search-competitor-insight`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/ecom-search-competitor-insight](https://github.com/dstmg/ecom-search-competitor-insight)**（原作者：**dstmg (电商腿毛哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`6a8d3edf0d`](https://github.com/dstmg/ecom-search-competitor-insight/commit/6a8d3edf0d337218f54827a5a3cb6c53a77b35a9)），著作权归原作者所有。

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
