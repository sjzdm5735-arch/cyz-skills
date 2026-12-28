# Seedance 2.0（火山方舟）
[官方提示词指南](https://docs.volcengine.com/docs/ark/seedance-2-0-prompt-guide?lang=zh) · [调用约束](https://docs.volcengine.com/docs/ark/create-video-generation-task-api?lang=zh) · [字节官方优化 Skill](https://github.com/bytedance/agentkit-samples/tree/main/skills/byted-ark-seedance-pe)（2026-12-28）。本库仅独立提炼，不复制外部包。
- 按镜头拆开空间（角色、产品、位置、风格）和时间（动作先后、台词、景别、运动），具体写可观察的身体动作，避免同一时刻堆几种冲突运镜。较复杂多镜可按时间轴排序，主次明确。画面文字与口播分开；对人物面部/服饰、包装和动作末态做核对。
- 方舟 API 按上传顺序和素材类别编号，图片、视频、音频分别说明借用的用途。不要直接复用未获授权的人脸，按供应商肖像规则使用合规素材。首帧、首尾帧与全模态参考在 API 是相斥的模式；参考模式文本中的首尾画面描述不等于严格约束字段。
- 2.0/fast/mini 对应实际官方 ID 见 catalog；生成段 4–15 秒，参考图片9、视频3、音频3，各参考音视频时长与总时长需核对。这里不提供方舟提交适配器，不能把方舟规范误认为即梦或中转商的可调用协议。即梦、其他 API 仍需核实真实版本与能力。
