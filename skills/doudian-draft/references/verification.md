# 草稿核对与中断恢复 · 1.1.0

所有命令由助手在独立本地工作目录执行，脚本用本技能的绝对路径。每次用新文件名，禁止把用户输入拼进可执行代码。不要向用户索要 JSON。下列内容只演示结构，实际字段来自本次页面和商家授权。没有 EGO 时只能离线检查资料。

## 环境与规则

先执行 `python -X utf8 -B scripts/settings.py status`。保留本轮返回的 revision。由 EGO 实际选择的环境及两张网页分别取得 `profile_id、profile_name、taobao_shop、doudian_shop`，写入 identity.json。首次上传前和保存前各重新核店并执行 `settings.py verify --input identity.json --revision <原版本>`。网页已换店、用户接手或配置版本变化时暂停，不能从配置复制出一份“实读”。脚本不会自己读取网页。

默认沿用当前规则。商家指定“本次用冷链”时，加 `--preset 冷链` 调用已配置方案。仅这一次改动用 `--override once.json`，示例 `{"stock":5,"sku_stock":{"示例红豆3kg":2},"freight":"示例模板"}`。只放明确要求修改的项。具名方案覆盖默认值，本次设置再覆盖方案，sku_stock 精确指定某款。临时文件不能改环境、店铺或发布权限。不要回写为长期配置。应用前核实模板、配送能力、现货及指定价格口径。

## 盘点与采价分开

1. 先查商品管理、草稿箱和本地任务。展开淘宝所有规格维度，逐组记录可购的完整末级组合与总数。无直接总数时按分组分别计数、相加。单规格只有一项也要记录。不要用采价数组长度代填，也不按各维度相乘补出组合。
2. 再独立逐款选择，核对选中项、件数以及刷新后的单件基准价。剔除新人价、会员专享、个人红包、支付权益和多件优惠。price_kind 仅在核实后填“普通单件”，商家逐款指定基准价才填“指定基准”。仅见单件价且适用时 basis 填“单件价”并给 only_price 为 true。若最高价达到最低价 4 倍，重新选中有关款，排查小数、件数、包装和优惠，重新实读同价才写 price_recheck，沿用相同小数格式。价变重做计划，不擅自调价。
3. 查看规格图，image_evidence 记录图上真实可见的型号、口味、净含量或外观特征。文件名全名匹配仍需看图。图片有冲突先核实，不能改掉证据强行匹配。手工给 image 时使用真实文件名。多款确实共用首维图时，后续行加 shared_verified 为 true，仍要逐行核对图示能否代表对应组合。核实是对比图等多余图片后把文件名列入 verified_unused，不得据此增加可售规格。
4. 由淘宝与实物提取简短且准确的核心品名 core_name，用于核对短标题。按类目表单补齐 sku_image_required、category_kind、attributes、required_attributes。只有页面证实规格图选填且确实没有图时用 false，回读时 image 为 null。根据页面给 main_min、main_max、detail_min、detail_max。填写单件 weight、正整数 count 和单字销售单位 unit，不能判断就不虚构。多重量不填 common_weight。短标题删场景词，保留核心品名，禁用不属于全部 SKU 的重量和件数。标题超出限制经用户确认缩短才加 confirmed_title。

taobao.json 示例，数字与名称均为模拟数据。以下重复出现的身份字段都须从本次操作取得。

```json
{
  "profile_id":"demo-id","profile_name":"示例环境","taobao_shop":"示例来源店","doudian_shop":"示例目标店",
  "item_id":"12345","core_name":"红豆","taobao_title":"示例红豆3kg","common_weight":"3kg",
  "available_sku_count":1,"available_skus":["示例红豆3kg"],
  "category_kind":"食品","sku_image_required":true,"main_min":3,"main_max":5,
  "required_attributes":["产地类型","配料表"],
  "attributes":{"产地类型":"进口","配料表":"红小豆、水","保质期":"12个月"},
  "rows":[{"name":"示例红豆3kg","weight":"3kg","unit":"袋","count":1,"basis":"店铺优惠后","price":"20.00","price_kind":"普通单件","image_evidence":"示例红豆3kg"}]
}
```

非食品填“非食品”。两类都按页面完整列出需核对的属性与必填字段，先统一为表单单位和字段名，缺证据用 null。食品按实际包装核对“产地类型”“产品标准代号”“生产许可证编号”“配料表”“保质期”“营养成分”等。国产预包装资料缺项列待补，进口成品允许留空时不补造。多口味共用资料时填写“多口味共用”为 true 和“对应规格”为在售完整名称，在表单勾选并重读。展开后新增的字段一起核对，不能把未标示的值写成零。

## 实际表单与复查

从编辑页逐项读回 form.json。主图、详情用素材原编号，规格图用可确认的源文件名，不能把计划复制成结果。滚动查看所有行，包含虚拟滚动和折叠项。enabled 表示这行可售开关，确实没有开关写“无开关”。structured 只用于平台强制追加原始规格之外的单件后缀。已含包装数量时不重复添加。售后沿用页面须核实未修改后给 after_sale_unchanged 为 true，指定售后则给 after_sale 原文。

```json
{
  "profile_id":"demo-id","profile_name":"示例环境","taobao_shop":"示例来源店","doudian_shop":"示例目标店",
  "stage":"before_save","title":"示例红豆3kg","short_title":"示例红豆3kg","mode":"现货",
  "dispatch":"次日发","stock_rule":"付款减库存","freight":"示例运费模板","after_sale_unchanged":true,
  "main":[1,2,3],"detail":[1,2],"attributes":{"产地类型":"进口","配料表":"红小豆、水","保质期":"12个月"},
  "rows":[{"name":"示例红豆3kg*1袋","structured":true,"enabled":true,"price":"27.00","stock":12,"merchant_code":"","image":"SKU图_1_示例红豆3kg.jpg"}]
}
```

## 助手执行顺序

脚本前均加 `python -X utf8 -B` 及实际脚本目录。下表中的 `plan.py` 每次附 `--url <单品链接> --folder <商品目录>`。`task.py` 每次附 `--url <单品链接> --identity identity.json`，从 start 的返回值取得 run，之后每次变更都加 `--run <任务编号>`。路径单独作为参数传入。

| 时机 | 命令与检查 |
|---|---|
| 核对店铺后 | `task.py status`。任何旧记录先看恢复规则，同时在后台查重。 |
| 盘点 | `plan.py --out inventory.json`。同名候选或非标准目录目视确认后，各次 plan 均可带 `--dirs dirs.json`，如 `{"main":"方形大图","detail":"商品详情","sku":"颜色分类"}`。只允许商品目录的直接子目录。白底图另行核实，不混入主图。 |
| 查无同款、核店通过 | `task.py start --plan inventory.json --empty-confirmed` 成功后才上传。 |
| 上传完、智能生成后 | 各独立读回一次主图详情序列，例如 `{"main":[1,2,3],"detail":[1,2]}`。分别执行 `task.py uploaded --photos uploaded.json`、`task.py generated --photos generated.json`。漏图或乱序只在本次新页面修复并再查。 |
| 核对类目和规格 | `plan.py --baseline inventory.json --source taobao.json --out plan.json` 再执行 `task.py prepared --plan plan.json`。从此各次 plan 使用同一份来源、基线及选定方案和临时参数。若改动需重新生成并再次 prepared。 |
| 点击填写检查、处理联动后 | `plan.py --baseline inventory.json --source taobao.json --observed form.json --out checked.json`。确认无差异后重新核店、核查同款和用户是否接手。 |
| 即将点击保存 | `task.py saving --plan checked.json`。只有待补字段已说明且页面允许留未完成草稿，才可附 `--incomplete-allowed`。命令本轮成功后才能在原页面点一次「保存草稿」。 |
| 有成功证据 | `task.py saved --evidence 草稿箱 --draft-ref <草稿标识>`。仅见明确成功提示可先用 `--evidence 成功提示`。无证据保持 saving，不重试。 |
| 保存后 | 除非用户接手、要求停止或无法安全查看，从草稿箱只读重开同款。独立取得 reopened.json，stage 写 reopened，draft_ref 用同一可见草稿编号，无编号用标题、时间、规格等核对后的唯一组合。执行 `plan.py --baseline inventory.json --source taobao.json --observed reopened.json --out rechecked.json`，再用 `task.py reopened --plan rechecked.json` 记录结果。差异也要记录，不写回或重存。 |

退出码 2 先查 error、review、differences。未解决的差异不能当作通过。特殊结构无法表达时按相同项目独立人工比对，说明脚本未覆盖的部分。不能编造字段、复制计划、跳过店铺和任务核对或为通过检查改动真实资料。

目录内缺编号、顺序不清或页面允许特殊图片格式时，先逐个目视核对，明确格式可上传，再按真实文件名列顺序，如 `{"main":{"folder":"主图","order":["第一张.jpg","第二张.jpg","第三张.jpg"],"confirmed_exclusions":[]}}`。这时回读编号从 1 开始按该清单计。仅用户明确同意舍弃的多余文件才可列入 confirmed_exclusions。两份清单合计必须覆盖该目录所有图片。

## 中断及交付

- 若任务已有记录，核实同店、同款、页面状态和原窗口。原工作区仍有效可从已核实的阶段继续。saving 表示可能已点击，只查草稿箱，确认已有草稿后补记 saved。已存草稿仅查阅，禁止重复创建、覆盖商家修改或发布。中断期间用户接手即停。
- 仅在确认原操作已经结束、商品管理和草稿箱均查无同款、排除保存延迟且用户同意重新建时，用原 run 加 `--restart-confirmed --empty-confirmed` 重新 start。记录在独立配置目录 tasks 下，按目标店与淘宝商品区分，勿提交仓库或对外分享。
- 按 receipt 的 summary、pending、differences 和实际页面，用中文报告草稿箱入口、已保存与是否重开、主图和详情实读数/计划数、淘宝和抖店在售数、规格图绑定、逐款价格和库存、短标题、模板、待补及冲突。状态为 discrepancy 时对照保存前的 summary 和重开后的 reopened_values 逐项说明差别，实读价格库存不得套用原计划。未重开不得声称已复核。未保存要明确写到哪一步。最终注明未发布。
