# Report Quality Rules

The HTML report should feel like a restrained ecommerce operating diagnosis, not a marketing page or dense Excel viewer.

## Visual Direction

- local standalone HTML
- no external CDN or online assets
- first-screen dashboard should follow the current Skill report family: left side explains the real task and decision chain, right side shows dashboard cards and 1-2 key charts
- first-screen dashboard must include keyword, sample count, dedupe count, shop count, and at least one direct market-structure visual
- compact white report cards on a light neutral background
- blue-green accents are allowed, but avoid decorative gradients and noisy dashboards
- tables are used only where comparison is useful
- use chart types according to the data relationship:
  - product-type share: donut chart
  - head/waist/tail sales share: stacked bar
  - price-sales relationship: scatter plot
  - price-band sales efficiency: line chart
  - shop concentration: horizontal ranking bar
  - location distribution: column chart
  - title-root coverage: bubble chart
  - activity-tag coverage: heat tags
- do not depend on ECharts, Chart.js, external CDN, or online images in formal reports
- every chart-heavy section should include a diagnosis block that explains what the operator should infer from the visual, not only display numbers
- diagnosis blocks should follow `数据发现 -> 经营解释 -> 可执行动作`, so the report reads as analysis instead of a chart summary
- category terms should come from a generic lexicon by default, and switch to a category lexicon only when that category has stable repeated samples

## Copy Rules

- Use concrete ecommerce language: 搜索结果页, 价格带, 标题词根, 主图, 活动信息, SKU, 店铺格局.
- Avoid inflated promises: no guaranteed click, conversion, ROI, revenue, or ranking claims.
- Prefer `第一轮测试`, `优先验证`, `当前样本显示`.
- Keep report sections short enough for an operator to scan.

## Quality Checks

Before delivery:

- HTML should open without network access.
- No external script or CSS URLs.
- Report should show missing field boundaries.
- If duplicate rows exist, report must mention dedupe.
- If no Tmall shops are present, do not frame it as a platform-wide fact; describe the current sample only.
