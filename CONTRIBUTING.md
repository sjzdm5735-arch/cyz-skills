# 贡献与收录规范

欢迎通过 Issue、Pull Request 或内置的 `scripts/collect_skill.py` 向 `cyz-skills` 补充或改进 Skill 与脚本。

## 收录标准

- 每个 Skill 必须解决清晰、可复用的实际任务，`SKILL.md` 的 `name` 字段必须与目录名完全一致。
- 公开仓（`cyz-skills`）仅收录原创内容或具备明确兼容开源许可证（如 MIT、Apache-2.0、BSD）的内容，并在子目录保留 `LICENSE`。
- 严禁提交压缩包、可执行安装程序、浏览器用户配置目录、真实账号数据、Cookie、API Key 或未脱敏的店铺业务资料。
- 不收录任何外部微信群、飞书群二维码、付费课程导流或商业营销引流信息。

## 提交前本地检查

```bash
python3 scripts/rebuild_catalog.py
python3 -m unittest discover -s tests -v
```
