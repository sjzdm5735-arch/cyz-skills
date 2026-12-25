# 开源归属与第三方许可声明 (NOTICE)

`cyz-skills` 由 **CYZ** 整理、标准化与持续维护，遵循开源社区许可证要求保留上游开源项目的版权与许可声明：

1. **MIT License 上游开源组件**
   - 部分电商分析、内容采集、视觉诊断、下拉词研究与自动化 Skill 整理自 GitHub 开源社区按 **MIT License** 发布的项目（包括但不限于 `wangge-ai/wangge-skills`、`wangge-dev/github-radar`、`wangge-dev/awesome-gpt-image-2` 及 `dstmg` 发布的 MIT 许可电商 Skill 项目，含其中引用的 `Yao`、`Manho/Panelize`、`oyorf/person_dashboard` 等上游归属）。
   - 各子目录均完整保留了对应的 `LICENSE` 版权声明文本。

2. **Apache License 2.0 上游开源组件**
   - `skills/data-lens` 源自 `wangge-ai/data-lens`，遵循 **Apache License 2.0**（详见 `skills/data-lens/LICENSE` 与 `skills/data-lens/NOTICE`），本仓库在整合时对安装路径说明与统一包结构进行了适配修改。

3. **CYZ 原创与工程化工具链**
   - 仓库级双仓分流架构、自动化收集与脱敏扫描引擎（`scripts/collect_skill.py`、`scripts/rebuild_catalog.py`）、`skills/cyz-skill-collector` 以及统一重构的目录索引与契约测试由 **CYZ** 编写并按 [MIT License](LICENSE) 授权。
