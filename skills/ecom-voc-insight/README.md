# 电商评价与问大家洞察 (`ecom-voc-insight`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/ecom-voc-insight](https://github.com/dstmg/ecom-voc-insight)**（原作者：**dstmg (电商腿毛哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`0fafdbcfa4`](https://github.com/dstmg/ecom-voc-insight/commit/0fafdbcfa41baa6d43dedaa62603fc526e4e382a)），著作权归原作者所有。

把买家评价与问大家导出表转化为可执行的痛点归因、主图卖点、详情页改版、客服 FAQ 与产品改进动作。

- **所属分类**：搜索关键词与买家需求洞察
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/ecom-voc-insight ~/.agents/skills/ecom-voc-insight
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/ecom-voc-insight" "$HOME/.agents/skills/ecom-voc-insight"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `references/`：领域规则、字段映射与参考手册
- `examples/`：脱敏输入输出示例
- `agents/openai.yaml`：Agent 界面展示配置

## 开源协议

[MIT](LICENSE)
