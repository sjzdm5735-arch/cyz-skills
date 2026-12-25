# 首次选择 EGO 环境和个人规则

脚本只请求本地 EGO 的环境列表。网页由助手根据本机 `ego-browser skill` 的指南操作。先读本机 ego-browser 的 SKILL.md（若已安装），运行 `ego-browser skill`，再运行下面的命令。处理本任务即使用用户指定的 EGO 配置，不能读取 Cookie 或登录存储。

## 1. 选环境

在技能根目录执行 `python -X utf8 -B scripts/settings.py status`。若命令不可用，先指出需要 Python 3.10+、可运行的 ego-browser CLI 和已启动的 EGO Lite。不要安装未知软件或创建虚假配置。

- 首次返回 setup 和 profiles。对用户按 1、2、3 列出显示名。同名时附本机 ID 以便区分。问“用哪个 EGO 环境打开淘宝和抖店？”只有一个时预选该项，摘要中仍展示供确认。不要把序号或显示名当作 id。
- 后续返回 ready 和本地设置。切换时用 `settings.py profiles` 再列出环境。查看现有设置用 `settings.py show`，无须访问网站。用户要求改一项时，读回旧设置仅修改该项。保留此次读取的 revision，首次为 new。切店时清除原店的 presets，重新确认，不能带入旧店规则。损坏的配置先告知，并在用户同意重设后重走引导。
- 按指南把用户选中的真实 ID 作为字符串数据传入创建新空间的 `profileId`。任务空间名称使用本次唯一的随机后缀，禁止复用旧店铺的空间。不得从用户输入拼接可执行代码。示意如下，actualChoice 必须来自上一步。

```js
const live = await profiles();
const selected = live.filter(p => p.id === actualChoice.id && p.name === actualChoice.name);
if (selected.length !== 1) throw Error('原环境已变化，请重新选择');
const task = await taskSpace(uniqueTaskName, {profileId: selected[0].id});
console.log(task.spaceId);
```

在此空间读淘宝单品页的卖家店名及抖店后台左上角的当前店名。淘宝买家昵称不代表卖家店名。若仅设置而没有商品链接，可用已登录卖家页面或用户提供的店名预设，第一次发品前仍须从商品页和抖店复核。用户切换目标店时重新核实规则和运费模板。

## 2. 用简短对话收集规则

优先利用本次明确提供的值，分组询问缺失部分，给出容易选择的建议。切勿让用户抄写配置文件。下面的问法可按需选用。

- “按淘宝优惠后、优惠前还是你给的单件基准价计算？填个倍率，有固定加减额也可以说。价格要保留两位、四舍五入到元、向上还是向下取整？”
- “每个规格预填多少库存？用付款减库存还是下单减库存？现货多长时间发，选哪个运费模板？”页面已有可见选项时展示真实名称。拿不到列表可由商家提供，填写前核实名称。
- “主标题用文件夹名还是淘宝标题？短标题优先带重量吗？商家编码留空还是逐款给？售后沿用页面还是选指定的保障？”可将这些偏好放进一次汇总让用户改动。

售价 = 单件基准价 × 倍率 + 固定加减额，最后执行取整。逐款指定的是基准价，若用户给最终售价则倍率取 1、加减额取 0，并确认精度。库存是草稿预设，不承诺可售数量。仅支持现货草稿，不可静默将预售改作现货。模板、发货时效、指定售后用页面名称。只在用户确认后应用，未给出的内容不要从其他店复制。

## 3. 多套规则与临时要求

每个环境当前绑定一对店铺，支持在这对店铺下添加具名方案。保留已确认的默认设置，可选加字段 `"presets":{"冷链":{"freight":"已核实的冷链模板","stock":10},"器具":{"multiplier":"1.20"}}`。方案仅覆盖经营规则，不改店铺和环境。用户未选用时用默认，不凭商品类别自行切换。临时要求按[核对步骤](verification.md)传单次参数即可。

## 4. 确认与保存

从 status 返回的 suggestions 及本轮结果构造配置。倍率与加减额用十进制字符串，库存用整数。下面为虚构示例。不要把示例直接写入用户配置。

```json
{
  "schema": 1, "profile_id": "demo-id", "profile_name": "示例环境",
  "taobao_shop": "示例来源店", "doudian_shop": "示例目标店",
  "basis": "店铺优惠后", "multiplier": "1.25", "adjustment": "2.00",
  "rounding": "保留两位", "stock": 12, "stock_rule": "付款减库存",
  "dispatch": "次日发", "freight": "示例运费模板", "after_sale": "沿用页面",
  "merchant_code": "留空", "title_source": "文件夹名", "weight_first": true
}
```

- basis 可选 店铺优惠后 / 优惠前 / 逐款指定。rounding 可选 四舍五入到元 / 向上取整 / 向下取整 / 保留两位。stock_rule 可选 付款减库存 / 下单减库存。merchant_code 可选 留空 / 逐款指定。title_source 可选 文件夹名 / 淘宝标题。weight_first 用 true 或 false。
- 助手在独立本地临时目录准备 UTF-8 JSON，或用 `--input -` 从标准输入传值。只写允许的字段。先 `python -X utf8 -B scripts/settings.py preview --input <临时配置路径> --revision <原版本>`，用自然语言复述环境、两家店、规则、一个价格示例和仅保存草稿的范围。取得明确确认后执行 `python -X utf8 -B scripts/settings.py save --input <临时配置路径> --confirm --revision <原版本>`。更新已有配置才追加 `--replace`。提示版本变化时重新读取、合并用户指定项并核对，不能直接用新版本号提交旧内容。
- 设置存于用户主目录下的 `.config/doudian-draft/settings.json`。不在技能或仓库目录持久化。安装升级不覆盖它。不要上传或分享此文件。由用户自行清除该文件即可重新开始。
- 首次上传和保存草稿前，将本次所选环境及当前页面**实际读取**的四个字段 profile_id、profile_name、taobao_shop、doudian_shop 组成 JSON。运行 `python -X utf8 -B scripts/settings.py verify --input <本次实读路径> --revision <原版本>`。只在 matched 为 true 且页面店铺仍一致时继续。脚本比对传入的值和 EGO 环境列表，不会自行识别网页。禁止抄写保存值冒充实读。如果用户已接手或结束空间，立即停下。
