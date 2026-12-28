# 可灵 4.0 / 4.5 Preview / 3.0
[4.0 官方提示词指南](https://kling.ai/document-api/api/usage-guide/kling-4-0-prompt-guide) · [4.0 用户手册](https://kling.ai/document-api/api/usage-guide/kling-4-0) · [4.0 Omni API](https://kling.ai/document-api/api/video/4-0) · [4.5 Preview 官方介绍](https://kling.ai/blog/kling-4-5-preview-ai-anime-video-generation) · [3.0 用户手册](https://kling.ai/quickstart/klingai-video-3-model-user-guide)（2026-12-28）。
- 4.0：把素材保留范围讲清楚，角色表演、接触和物件位置随镜头发展；具体画面构图、光源方向、动作力度、接触声和人物反应。尤其给产品演示明确接触之前、进行中与结束状态；多镜用动作和叙事推进，不是无意义推拉。使用官方 Omni API 时，实际上传对象 id 和提示词 @id 必须一一对应；样例用 @image_1 等只是计划的 ID，实际请求须真的绑定；网页 UI/WorkBuddy 可能采用不同语法。
- 4.5 Preview：是有不同创作侧重的新版本，不默认等于 4.0。官方介绍强调长叙事和动作连续，以角色和事件为主。保持一个角色稳定表演，动作过多则按剧情切段；如果使用动画图作参考，明确要保留哪些外观特征。此版保守到 30 秒（原制作链上限），不自动调用 45 秒能力。没有明确参考媒体上限的中转入口需要核对。
- 3.0：按明确的说话人、分镜节拍和镜头角度组织，照顾已绑定元素；这里仅文本/首帧/首尾帧草案，其他模式需对应官方实际协议。不能把 4.0 的 @id 契约套给 3.0。
- 官方入口与 WorkBuddy 命名分开；WorkBuddy 4/Flash/4.5 的历史真实目录只是当时的观察，实际引用语法、分辨率及参考数量需当前工具验证。规则仅给导演建议，不新增可灵 API 或绕过成本门。
