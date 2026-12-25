# 买家真实问询快照洞察 (`doubao-buyer-insight`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/doubao-buyer-insight](https://github.com/dstmg/doubao-buyer-insight)**（原作者：**dstmg (电商腿毛哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`2fe6fc5940`](https://github.com/dstmg/doubao-buyer-insight/commit/2fe6fc5940a060aad3ff95b6b0c847a5952cb77a)），著作权归原作者所有。

从本地买家问询快照库匹配商品类目，梳理买家原始问法、顾虑维度分布与商品页属性核对建议并生成 HTML 报告。

- **所属分类**：搜索关键词与买家需求洞察
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/doubao-buyer-insight ~/.agents/skills/doubao-buyer-insight
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/doubao-buyer-insight" "$HOME/.agents/skills/doubao-buyer-insight"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `scripts/`：配套确定性处理、解析与报告生成脚本
- `examples/`：脱敏输入输出示例
- `data/`：离线基准快照或分类映射数据

## 开源协议

[MIT](LICENSE)
