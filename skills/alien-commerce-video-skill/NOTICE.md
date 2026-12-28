# 版权和第三方来源

本项目由电商腿毛哥（dstmg）组织、整理、集成及扩展电商视频制作工作流；独立新增导演到生成的桥接、剧情/素材绑定检查、视频供应商接入、预算约束、持久化状态和本地质检合成。**不是全部从零创作。** 本项目新增内容按根目录 MIT LICENSE 发布。

## 上游原件（完整保留）
- [alien-story-skill](https://github.com/37800556-boop/alien-story-skill)，MIT，Copyright (c) 2026 alien-story contributors；固定 tree 4408f4e3d4c0baa02b34c8bb9db9be15db4a24df。
- [product-story-skill](https://github.com/37800556-boop/product-story-skill)，MIT，Copyright (c) 2026 product-story contributors；固定 tree 51fcb87785c73305a0d07ece16c557ce9a19fa6f。

references/upstream/ 下两个目录包含上游完整 MIT LICENSE 和原始文档。上游 SKILL.md 仅改名为 ORIGINAL_SKILL.md，以免用户安装时被识别为另一个独立技能。原文保持字节一致，SOURCES.json 记录出处与 Git blob。该项目不代表上游作者背书或认证。

导演审查思路参考 SHIFT-R/director-agent 与 wuwangzhang1216/DirectorSKILL；未分发其完整系统和原代码。另参考曾公开展示的 WorkBuddy 制作教程和 [X 公开介绍](https://x.com/fu1234567890qq/status/2136724214044647683)，总结可见流程；未复制未公开生成包、提示词、账号凭据或原视频素材。没有将未经许可的视频/音乐/角色图或用户私有素材纳入仓库。
 
多模型规则库依据厂商公开指南自行编写，具体链接与核对日期见 references/model-rules/catalog.json 和对应指南。未复制厂商完整 Skill、私有素材或未验证再分发许可的资料；官方名称只用于识别。提示词参考与接口实现、真实生成是不同验证层级。

接口根据 [WorkBuddy](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Design-Idea)、[阿里云万相官方API](https://help.aliyun.com/zh/model-studio/wan3-video-generation-api-reference)、[千里马开发文档](https://www.qlmai.com/developers) 等公开规范设计。其他品牌、模型、商标及第三方服务的权利归各自权利人，代码许可不授予第三方服务、媒体、商标或模型的使用权。相关 API 与生成端到端新版本仍待实机验收；使用者应独立确认服务条款、费用和素材权利。 
