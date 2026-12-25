# Output Contract

Formal output directory:

```text
搜索结果页竞品洞察Skill-正式输出/
```

Formal deliverables:

1. `搜索结果页竞品洞察报告.html`
2. `搜索结果页竞品洞察报告.md`

Evidence and reuse files:

1. `商品样本清单.csv`
2. `词根与卖点矩阵.csv`
3. `市场结构扫描.csv`
4. `活动标签矩阵.csv`
5. `头部爆款TOP10.csv`
6. `价格带与店铺格局.csv`
7. `market_insight.json`

## Required Report Modules

1. 关键数据速览
2. 样本覆盖与数据质量
3. 市场结构扫描
4. 头腰尾销量分层
5. 价格-销量分布
6. 店铺集中度与所在地
7. 标题高频词与卖点打法
8. 营销话术与活动标签
9. 头部爆款 TOP10
10. 选中竞品快拆
11. 机会点与风险提示
12. 第一轮经营动作
13. 下一步补数清单
14. 数据边界

## Depth Boundary

With only search-result product list exports, the report can produce market structure and search-card diagnosis.

Do not pretend to produce a full single-competitor page teardown unless the user also provides:

- detail-page images
- SKU images
- main-image video or screenshots
- reviews
- 问大家/Q&A

When those inputs are missing, include the missing-data boundary and next-step collection list.

## Required Evidence Split

Each report must distinguish:

- facts: from exported files
- inference: based on title, tag, price, sales text, shop, location, and activity info
- action: first-round operating recommendations

## Chart and Diagnosis Contract

HTML reports should use different visual forms for different data relationships:

- product-type share: donut chart
- head/waist/tail sales share: stacked bar
- price-sales relationship: scatter plot
- price-band sales efficiency: line chart
- shop concentration: horizontal ranking bar
- location distribution: column chart
- title-root coverage: bubble chart
- activity-tag coverage: heat tags

Chart-heavy modules should include a diagnosis card with three parts:

- 数据发现
- 经营解释
- 可执行动作

Category-specific logic must be loaded through `*.json` or `--lexicon-file`. Do not hard-code one category into the script.

## File Naming Rules

Do not include temporary words such as `最终替换地址`, `公众号截图`, or `测试占位` in formal deliverables.
