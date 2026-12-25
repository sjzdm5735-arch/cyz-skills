# 电商客服聊天与询单流失复盘 (`customer-chat-review`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/customer-service-insights](https://github.com/dstmg/customer-service-insights/tree/main/客服聊天分析Skill)**（原作者：**dstmg (电商腿毛哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`d3bb8bc39e`](https://github.com/dstmg/customer-service-insights/commit/d3bb8bc39e3f87619d722c1993f758d852d1566d)），著作权归原作者所有。

从电商客服聊天记录识别买家犹豫点、话术断点与售后高频问题，输出带原句证据的页面与话术改进清单。

- **所属分类**：电商数据、推广与店铺运营
- **适用环境**：Claude Code / Codex / Antigravity / Hermes / WorkBuddy 等支持 `SKILL.md` 的 Agent

## 安装方式

克隆总仓库后，将该技能目录复制到本地 Agent Skills 目录：

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/customer-chat-review ~/.agents/skills/customer-chat-review
```

Windows PowerShell：

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/customer-chat-review" "$HOME/.agents/skills/customer-chat-review"
```

## 目录结构

- `SKILL.md`：核心触发条件、执行流程与输出边界
- `references/`：领域规则、字段映射与参考手册

## 开源协议

[MIT](LICENSE)
