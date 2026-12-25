# Output Quality Scorecard

Sample: `自动帐篷露营`

Input files: 4 店透视 Excel exports.

Generated output:

```text
examples/自动帐篷露营-sample/搜索结果页竞品洞察Skill-正式输出/
```

## Checks

| Check | Result | Evidence |
|---|---|---|
| Multi-file merge | Pass | 4 files, 188 raw rows |
| Dedupe visible | Pass | 133 unique products, 55 duplicate rows |
| Formal deliverables | Pass | HTML and MD generated |
| Evidence files | Pass | sample CSV, term CSV, market structure CSV, activity CSV, TOP10 CSV, price/shop CSV, JSON generated |
| Required modules | Pass | 14-module v0.2 report generated |
| Built-in charts | Pass | donut, stacked bar, scatter plot, line chart, ranking bar, column chart, bubble chart, and heat tags generated in HTML |
| Diagnosis depth | Pass | chart sections include `数据发现 -> 经营解释 -> 可执行动作` diagnosis cards, not only summary tables |
| Category lexicon switch | Pass | `--category tent_outdoor` and `--category generic` both run on the same sample without hard-coding one category |
| Cross-category smoke | Pass | `保洁员工工作服` sample runs with `--category workwear_uniform` and `--category generic`: 94 raw rows, 93 unique products, 1 duplicate row |
| Dashboard layout | Pass | first screen uses a wider Skill-family dashboard shell with scoped compact chart styles for donut and stacked sales layer |
| No external HTML dependency | Pass | no CDN or external script |
| No unsupported growth claim | Pass | no click-rate lift, true conversion rate, guaranteed growth, or platform heatmap claim |

## Reviewer Notes

- This is a draft package, not a public release package yet.
- v0.2 upgrades the report from a simple sample overview into a fuller search-result market diagnosis: key metrics, market structure, head/waist/tail sales layers, price-sales bands, shop/location concentration, title roots, activity tags, TOP10 products, selected competitor quick teardown, opportunities, risks, actions, and data boundaries.
- v0.3 chart update maps different data relationships to different chart types: product share uses donut, sales layer uses stacked bar, price efficiency uses line chart, shop ranking uses horizontal bar, location uses column chart, title roots use bubbles, and activity tags use heat tags.
- v0.3 also adds diagnosis blocks under visual sections to reduce the "summary report" feeling and move toward an operating analysis report.
- v0.4 adds a price-sales scatter plot before the price-band line chart, so price and volume can be read as a relationship rather than only as grouped averages.
- v0.4 adds category lexicon support. `generic.json` is the conservative fallback, and `tent_outdoor.json` is the first category lexicon for the automatic camping tent sample.
- v0.5 adjusts the first-screen dashboard shell to match the current Skill report family more closely, gives the dashboard more width, and scopes compact chart styles inside `.dashboard-board` to avoid legend overflow when the page is zoomed.
- v0.5 adds `workwear_uniform.json` and validates the report on a second category sample: 保洁员工工作服.
- The current term extraction and product-type classification are still rule-based and conservative. They are useful for first-pass title/selling-point diagnosis, and should be expanded with more category lexicons after repeated samples.
- Excel has been downgraded from primary deliverable to optional/evidence layer. HTML/MD report is now the main user-facing output.
- Full single-competitor page teardown still requires additional inputs: detail-page images, SKU images, main-image video/screenshots, reviews, and 问大家.
