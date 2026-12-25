# Input Contract

## Supported Files

Default inputs are product list exports from search result pages, especially:

- 店透视淘宝/天猫商品列表 `.xlsx`
- other plugin product list `.xlsx` or `.csv`
- multiple pages or repeated exports from the same keyword

Do not scrape platforms inside this skill. Analyze only user-provided files.

## Recommended Fields

| Logical field | Common headers | Use |
|---|---|---|
| image_url | 主图, 主图链接, 主图URL, image_url | visual evidence and later main-image work |
| title | 标题, 商品标题, 商品名称, title | title roots, selling points, product type |
| item_id | 商品ID, 商品id, item_id | primary dedupe key |
| category | 类目, 类目路径, category | category coverage |
| price | 价格, 现价, price | price-band diagnosis |
| sales_text | 销量, 付款人数, 收货人数, sales | visible sales comparison |
| tags | 标签, SKU标签, 商品标签 | product claims and spec clues |
| activity | 活动信息, 活动标识, 优惠信息 | promotion and search-card pressure |
| shop | 所属店铺, 店铺名称, shop | shop concentration |
| is_tmall | 是否天猫, 天猫, tmall | shop type |
| seller | 卖家旺旺, 掌柜, seller | fallback shop clue |
| location | 所在地, 发货地, location | origin and supply-chain clue |
| item_url | 商品链接, 链接, url | evidence and fallback dedupe key |

## Dedupe Rules

Use this order:

1. `item_id`
2. normalized `item_url`
3. `title + shop + price`

Keep duplicate count and source file count in the report.

## Missing-Field Rules

- Missing title: stop and ask for a better export.
- Missing price: skip price-band diagnosis.
- Missing sales text: show structure only; do not rank opportunity by sales.
- Missing shop: skip shop concentration.
- Missing image URL: skip visual follow-up claims.
- Missing activity info: do not claim promotion intensity.

## Data Boundary

Search-result exports are snapshots. They can support sample-level operating judgment, not platform-level certainty.
