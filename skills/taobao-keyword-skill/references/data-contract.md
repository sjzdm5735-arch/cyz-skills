# 数据格式

顶层：schema_version=1、platform=taobao、capture_mode=manual_observation或single_query、data_kind=real或synthetic、expansion_depth=1或2（默认1）、industry=general、conversion_goal=识别关键词意图并规划内容与商品信息核查、roots、queries、risk_events（可选）。

每条query：query、depth（0词根/1第一层词作为查询）、status（ok/empty/blocked/error/pending）、captured_at（含时区ISO8601）、observed_input、page_url_before、page_url、screenshots、suggestions（term、rank从1连续、screenshot）。截图为同目录内相对路径且真实存在，多图逐词指定归属。成功URL必须输入前后不变且为https://www.taobao.com/或https://taobao.com/域。

ok/empty还需input_operator=human或agent，manual_observation只接受human；risk_check=clear表示当次未见提示，不表示免风控。末两次stability_samples含observed_input、terms、captured_at，输入和列表一致、间隔至少1秒。ok需词与图；empty需无词、图及empty_confirmation。无法判断记error并说明。blocked/error需note；pending没有结果。

single_query一批只允许一条非pending查询。manual_observation可累计用户分别手动输入的记录；expansion_depth=2只定义离线待办，不触发访问。风险事件记录query、captured_at、reason，checkpoint.record会拒绝向风险停止批次追加正常结果。用户明确恢复后用新的批次，不删除或重写旧事件。

完整观察示例：

```json
{"query":"示例","depth":0,"status":"pending","suggestions":[]}
```

此例只是待办结构，没有平台实测词或截图。包含真实观察时请按上面字段填全，不使用模拟图片证明真实采集。

## scoped_stepwise（v0.2.0）

仅在用户明确指定层级任务时使用。expansion_depth=2，scope含非空user_request、与roots完全一致的roots、明确max_queries（1至50，上限不是安全频率）、third_level_queries（最多一个，必须是已观察的二级词，不能是根词或一级词）。新增查询depth=2只用于该指定二级词，输出建议层级为3。

加载时拒绝未授权词、未知二级词、超过查询数上限或停止事件后的继续采集。缺少的范围内查询会在报告/Excel标pending，不把未记录分支默认为完成。截图及输入稳定校验保持不变。完整来源路径列以及HTML路径明细保留共享查询的每条根词/分支来源。
