---
name: ecom-search-competitor-insight
description: Generate ecommerce search-result competitor insight reports from 店透视/电霸/商品列表 Excel or CSV exports. Use when the user provides Taobao/Tmall/Pinduoduo/JD search-result product list exports and wants a report that turns competitor titles, prices, sales text, shop structure, image links, tags, activity info, and item links into search-page competition diagnosis, price-band judgment, selling-point gaps, and first-round title/main-image/SKU actions. Do not use for review/Q&A VOC analysis, full platform scraping, guaranteed traffic predictions, or direct image generation.
---

# 搜索结果页竞品洞察 Skill

Use this skill to turn ecommerce search-result product list exports into one operating diagnosis report.

The core job is not to produce many tables. The report must answer:

- this keyword's search result page is crowded in what way
- which price bands and product types dominate the visible sample
- which title roots, tags, activity messages, shops, and locations are repeatedly used
- where a new or existing link may still find a first-round operating angle
- what to change first in title, main image, SKU, price, and detail-page proof

## Workflow

1. Confirm the user has provided one or more search-result product list exports.
2. Read `references/input_contract.md` if field support, missing columns, or multi-file merge rules are unclear.
3. Run the bundled script:

```powershell
python scripts/run_search_competitor_insight.py --input-files "<file1.xlsx>" "<file2.xlsx>" --keyword "<搜索关键词>" --output-dir "<输出目录>"
```

Or use a folder:

```powershell
python scripts/run_search_competitor_insight.py --input-dir "<店透视导出目录>" --keyword "<搜索关键词>" --category generic --output-dir "<输出目录>"
```

Use `--category <name>` when a category lexicon exists under `references/category_lexicons/`, or `--lexicon-file "<path.json>"` for a custom lexicon.

The script creates:

```text
<output-dir>/
├── 搜索结果页竞品洞察Skill-正式输出/
│   ├── 搜索结果页竞品洞察报告.html
│   ├── 搜索结果页竞品洞察报告.md
│   ├── 商品样本清单.csv
│   ├── 市场结构扫描.csv
│   ├── 词根与卖点矩阵.csv
│   ├── 价格带与店铺格局.csv
│   ├── 活动标签矩阵.csv
│   ├── 头部爆款TOP10.csv
│   └── market_insight.json
```

The HTML and Markdown report are the formal deliverables. CSV and JSON files are evidence and reuse assets.

## Output Rules

- Always merge multiple exports before analysis and deduplicate by item id first, then item URL or title-shop fallback.
- Do not hard-code one category. Use the generic lexicon by default and category lexicons only when the user provides repeated category samples or a stable vocabulary.
- Keep raw row count, deduplicated product count, duplicate count, source files, and missing-field boundaries visible in the report.
- Never call sample correlation a platform rule. Use phrases such as `基于当前搜索样本` and `建议第一轮测试`.
- Do not invent click rate, conversion rate, ROI, category rank, platform traffic, profit, or brand authorization.
- Treat `销量/付款人数` as exported text, not audited platform sales. Parse it for comparison only and explain the boundary when needed.
- Do not make Excel the primary deliverable. Tables are backstage evidence; the report should translate them into operating decisions.
- Read `references/output_contract.md` before changing file names or report modules.
- Read `references/report_quality.md` before visually revising the HTML report.

## Scripts

- `scripts/run_search_competitor_insight.py`: one-command workflow for xlsx/csv merge, dedupe, analysis, HTML/MD/CSV/JSON output.

## Validation

Before calling the skill ready for reuse, run at least one multi-file sample and check:

- the wrapper exits successfully
- formal output directory contains the HTML, MD, six CSV files, and JSON
- HTML contains `样本覆盖与数据质量`, `市场结构扫描`, `头腰尾销量分层`, `价格-销量分布`, `标题高频词与卖点打法`, and `第一轮经营动作`
- report shows raw row count and deduplicated product count
- duplicate rows are reported when multi-file exports overlap
- no unsupported phrase like `预计点击率提升`, `真实转化率`, `确定增长`, or `平台热力图` appears in the report
