# 剧情检查记录 JSON（v0.5）
位于项目 01_plan/story_review.json。脚本的通过不代表剧情质量；实际审查仍需角色、场次和证据。
```json
{
 "version": 1, "kind": "alien", "scope": "fiction_demo",
 "script": "01_plan/完整剧本.md", "script_sha256": "<actual sha256>",
 "source_reading": "01_plan/source-reading.md",
 "author": "实际撰稿者", "reviewer": "实际评阅者",
 "review_mode": "self_second_pass",
 "checks": {
   "hook": {"status": "pass", "quote": "必须是剧本中实际存在的原文片段", "beats": ["B01"], "reason": "指出这个动作如何造成悬念，不写泛泛通过"}
 },
 "assets_status": "pending",
 "product_evidence_status": "pending",
 "disclosure": "AI剧情演示·非真实商品实测",
 "approval": {"status":"pending"}
}
```
checks 包含 hook、causality、alien_role（普通剧情换 conflict_role）、turn、product_fit、visual_proof、callback、truth_boundary 八项。每项必须有真实剧本原句（不少于8字符）、场次ID及具体理由（不少于12字符）。未通过或待确认标 fail/pending，不生成；至少六条不同引用。只有实际用户确认本版剧本后，填写 approval.status=approved、approval.script_sha256=实际同一SHA、approval.user_message_ref=实际消息引用；不得编造。仅文本回归时不填通过的实际批准。商业素材和产品证据必须 confirmed，模拟内部测试也只在用户实际确认允许后生产；写清 AI 示意标识。
