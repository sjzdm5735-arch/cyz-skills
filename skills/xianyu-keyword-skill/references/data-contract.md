# JSON 数据格式

顶层字段：schema_version=1、platform="xianyu"、capture_mode="input_only"、data_kind（real / synthetic）、industry="general"、conversion_goal="识别关键词意图并规划内容与商品信息核查"、roots（非空不重复）、queries。

每个不同 query 只出现一次。depth=0 表示词根，depth=1 表示第一层建议词作为查询；第二层建议只在 suggestions 中记录，不再查询。

查询字段：query、depth、status（ok/empty/blocked/error/pending）、observed_input、page_url_before、page_url、captured_at（ISO8601 含时区）、screenshots（JSON 相邻目录内的相对路径）、suggestions（term、rank 从1连续、screenshot）。多图时每条建议必须有 screenshot，且属于本查询 screenshots。

ok 必须有词和截图，empty 必须无词、有截图及 empty_confirmation。blocked/error 必须有 note。pending 可无时间及证据。每个 ok/empty 还需 stability_samples 至少两次：每次含 observed_input、terms（原序列表）、captured_at；末两次相隔至少1秒，输入与最终列表完全一致。

截图路径不能是绝对路径或跳出目录，导出时必须存在。导出会拒绝缺图、跨平台 URL、输入变化、缺少稳定观察、重复查询、非第一层孤立查询及错误排名。真实数据与 synthetic 模拟数据分开保存；模拟截图只是程序测试材料，不能用于真实采集验收。

list_truncated=true 表示仅采到局部结果；即使待采集为0也不能宣称完整。恢复时保留已完成查询；新增词根放新批次，或将本次未完成检查点补齐后作为新批次追加，历史批次保留。
