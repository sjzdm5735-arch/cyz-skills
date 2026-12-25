# 采集 JSON 格式

JSON 文件与 `evidence/` 文件夹同级；截图路径相对于 JSON 文件。每个不同检索词只出现一次。`depth` 为 0（词根）或 1（第一层词）。第二层建议词只记录在第一层词的 `suggestions` 内，无须再查询。建议词 `rank` 从 1 开始，按页面垂直顺序排列。查询记录必须及时落盘，以便中断后恢复。

```json
{
  "platform": "douyin",
  "capture_mode": "input_only",
  "industry": "study_abroad",
  "conversion_goal": "咨询或委托留学服务机构进行申请规划与办理",
  "roots": ["留学公司"],
  "queries": [
    {
      "query": "留学公司",
      "observed_input": "留学公司",
      "page_url_before": "https://www.douyin.com/",
      "depth": 0,
      "status": "ok",
      "captured_at": "2026-09-29T10:00:00+08:00",
      "page_url": "https://www.douyin.com/",
      "screenshots": ["evidence/001-root.png"],
      "suggestions": [
        {"term": "留学公司布置", "rank": 1},
        {"term": "留学公司咨询", "rank": 2}
      ]
    },
    {
      "query": "留学公司咨询",
      "observed_input": "留学公司咨询",
      "page_url_before": "https://www.douyin.com/",
      "depth": 1,
      "status": "ok",
      "captured_at": "2026-09-29T10:01:00+08:00",
      "page_url": "https://www.douyin.com/",
      "screenshots": ["evidence/002-child.png"],
      "suggestions": [
        {"term": "留学公司咨询顾问", "rank": 1}
      ]
    }
  ]
}
```

上例是合成格式说明，不代表抖音真实结果。industry 和 conversion_goal 必须与评分画像一致。capture_mode 为 input_only，ok/empty 核对 observed_input、记录一致的输入前后 URL；empty 附截图及 empty_confirmation。blocked/error 在 note 说明原因。非 pending 项记录带时区 ISO 8601 时间。多张截图须在每条建议中用 screenshot 指定所属图。受阻、报错、未查询项列入待采集；截断填 list_truncated:true，不能宣称完整。
