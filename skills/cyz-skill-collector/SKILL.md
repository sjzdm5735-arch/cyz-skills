---
name: cyz-skill-collector
description: 将外部发现的开源 Skill、本地目录或独立脚本标准化、脱敏扫描后一键收录至 CYZ GitHub 双仓（外部收集入公开仓 sjzdm5735-arch/cyz-skills，自主沉淀入私有仓 sjzdm5735-arch/cyz-skills-vault）。当用户说“把这个 Skill/脚本收到我的 GitHub”、“入库到 cyz-skills”或“同步到私有技能库”时调用。
---

# CYZ Skill & 脚本双仓收录器 (`cyz-skill-collector`)

## 双仓分流规则

| 来源属性 | 目标仓库 | 可见性 | `--target` 参数 |
|---|---|---|---|
| 外部开源收集、已完成许可证确认与通用脱敏的 Skill / 脚本 | `sjzdm5735-arch/cyz-skills` | **Public（公开）** | `--target public` |
| CYZ 团队自主沉淀、含内部经营 SOP 或暂不公开的 Skill / 脚本 | `sjzdm5735-arch/cyz-skills-vault` | **Private（私有）** | `--target vault` |

## 标准收录流程

1. **判定目标仓库**：
   - 外部 GitHub / 社区开源项目 → 默认 `--target public`（必须确认具备 MIT / Apache-2.0 / BSD 等允许再分发的开源许可证；无许可证项目不得推入公开仓）。
   - 自研 Skill、业务模型（如 `cyz-*`）或内部自动化脚本 → 默认 `--target vault`。
2. **定位本地工作副本**：
   - 默认工作目录为 `/Users/chenguagua/.gemini/antigravity/scratch/cyz-github-hub/cyz-skills`（若不存在，脚本会自动通过 `gh repo clone` 拉取）。
3. **执行一键收录、脱敏检查、目录索引刷新与契约测试**：

### 场景 A：从外部 GitHub 仓库收录

```bash
python3 scripts/collect_skill.py \
  --from-github owner/repo \
  --category "电商数据、推广与店铺运营" \
  --summary "一句话中文用途说明。" \
  --target public \
  --push
```

> 若目标 Skill 位于仓库子目录，追加 `--subpath path/to/skill --name target-skill-name`。

### 场景 B：从本地已有 Skill 目录（如 `~/.agents/skills/<name>`）收录

```bash
python3 scripts/collect_skill.py \
  --from-dir ~/.agents/skills/<skill-name> \
  --category "电商视觉与商品页" \
  --target vault \
  --push
```

### 场景 C：将单个独立脚本（`.py` / `.sh` / `.js`）封装为标准 Skill 并收录

```bash
python3 scripts/collect_skill.py \
  --from-script /path/to/my_tool.py \
  --name cyz-my-tool \
  --category "设计、RPA 自动化与 Skill 工程" \
  --summary "执行指定电商数据处理脚本任务。" \
  --target vault \
  --push
```

## 安全与质量红线

- **严禁携带凭证与隐私**：`collect_skill.py` 内置 Token、API Key、Cookie 与本机个人路径扫描，命中即阻断提交。
- **严禁携带第三方商业引流**：外部收集入公开仓前，必须剔除原仓库中的微信群、飞书群二维码、VIP 社群及付费引流链接，同时在 `LICENSE` / `NOTICE.md` 中依法保留原作者版权声明。
- **契约测试必过**：每次收录自动更新 `skills.json` 与 `README.md` 目录表，并运行 `unittest` 校验包完整性与相对链接。

## 追踪与同步上游原作者更新

当需要检查或同步公开库中已收录第三方开源 Skill 的原作者更新时，在 `cyz-skills` 目录运行：

```bash
# 检查全部上游仓库是否有新提交并生成 docs/upstream-status.md
python3 scripts/sync_upstream.py --check --write-report docs/upstream-status.md

# 自动拉取同步有更新的上游仓库、跑通契约单测并推送到 GitHub
python3 scripts/sync_upstream.py --sync --write-report docs/upstream-status.md --push
```
