# v0.8 执行前绑定（原生 WorkBuddy 也适用）
目的：已审剧情不应在分镜、实际卡、付费执行中被静默换成另一条内容。代码只校验记录与文件一致性，**绝不能识别真实用户身份或判断许可真假**；不允许凭空填 approved 或消息 ID。每次从用户的实际对话确认本次剧本、素材和预算。用户尚未同意即停在策划。WorkBuddy 原生工具是外部能力，本脚本无法从平台内部强制拦截；调用者须先执行检查且不绕过。官方万相适配器 submit 已在网络请求前直接调用本检查。

## 1. 剧本
先完成真实场次 B01… 的完整剧本，以独立二次审查/用户审稿填写 story_review.json。检查引用必须属于所标 B 场次。用户实际确认该稿后记录消息引用和 SHA，运行：
`python -B scripts/narrative_gate.py check --project 项目目录 --mode script`
只有这一关通过并获得实际费用/素材权限后，才可制作付费角色/场景资产。资产做完并真实确认后填写 assets_status；商业用途额外需要真实商品资料/证据；再运行 --mode production。

## 2. 可变场次、新版计划
新项目 01_plan/plan.json 设置 schema_version:2、story_gate_required:true，ratio 为 9:16 或 16:9（缺省时为 9:16）、story_script_sha256 为当前剧本 SHA256。beats 必须列出所有实际剧本 B 场次（不是固定S1-S8），每项 id、quote（本场原句）。shots 中每项：
- id（G01…）、start/end 连续秒数、beat_ids（一个或多个相邻 B）、editorial_shot（M01…逻辑影视镜头）、transition（cut/continuation；后者仅同一逻辑镜头）。
- scene、action（锁定的关键动作原文）、dialogue（精确台词或“无对白”）、end_state、evidence、truth。
- segment_limits 依据真实引擎；不能为了覆盖模型固定时长填无意义场景。不同机位/微观/返回现实用不同 M 和 cut；同 M 连续生成才尾帧衔接。
运行 media_flow.py validate。旧版 S 模板只用于既有离线兼容，不作为新项目模板，不能提交 v0.6 实际生成。

## 3. 正式生成卡
逐段在 03_shots/approved/Gxx-vNNN.json 保存当时已确认的**独立不修改快照**；actual、QC、任务号、费用另存 jobs/或05_qc，不往批准快照里写。卡片 prompt 包含对应 plan 中精确 action 和 dialogue，包括无对白。准备实际连续尾帧/素材、用户预算内导演检查和可用性通过后，在 01_plan/execution_lock.json 记录：
```json
{
 "script_sha256":"<actual hash>",
 "plan_sha256":"<actual hash>",
 "review_status":"approved",
 "approval_ref":"<用户真实批准消息；分段由明确授权的操作员在同预算内审核>",
 "cards":[{"id":"G01","version":1,"path":"03_shots/approved/G01-v001.json","sha256":"<actual hash>","reviewer":"实际审查人","media_bindings":[]}]
}
```
调用 `python -B scripts/binding_gate.py --project 项目目录 --card 03_shots/approved/G01-v001.json`。只有成功且确认本次原生模型费用、素材和预算已被用户授权，才提交同一份已核卡。动态下一段换真实尾帧时生成新版本并更新该卡记录；已批准旧卡原件不改，不能改变正式剧本/分镜。如果要改剧情/镜头动作或台词，重新评阅剧本和计划、更新全部依赖。现有预算或用户委托不代表允许新花费或换模型。
检查失败回到对应步骤。不得为了让代码放行编造审批。实际 native media 参数、提示词必须与卡完全一致，提交前再次观察确认。

## 4. 成片
v0.8 manifest 需要 plan_sha256，每个 clip 保留 approved_card 和 card_sha256，须与原冻结卡版本一致；通过目视、真实主观试听及技术 QC 才能标 visual_audio_review=pass。未试听只记录机器音轨/ASR结果，给用户审阅内部预览，不冒充最终发布验收。视频实际尺寸不一时本地等比fit/pad统一画布、匹配实际音轨时长，不拉伸。全片标识、剪辑节奏、真实商品及动作仍需看人判断。

## 5 实际素材绑定（v0.7新增）
每个执行锁 cards 记录必须含 media_bindings 数组，与该冻结卡 media 顺序一一匹配，空媒体使用 []。例（示意值不可用于生产）：
```json
{"type":"reference_image","asset_id":"P01-front","role":"product","view":"正面","path":"02_refs/product-front.jpg","sha256":"<真实64位SHA256>","source":"user","approval_ref":"<本轮实际使用与外发授权记录>"}
```
role 可为 alien/human/product/scene/tail/voice/other；source 可为 user/original/derived/real_tail，派生引用需 parent_path 与 parent_sha256 指向实际原图或尾帧。reference_audio 的用户已授权外链使用 url_sha256（不把临时URL写到锁或日志）；内容完整性仍须依据实际音频材料核验。素材本地真实路径、文件字节哈希和卡片顺序受检，product 引用要求该镜头 product_visible:true。首尾帧与其他参考不得混合。binding_gate 自动调用 asset_gate，WAN submit 前调用同一检查；原生 WorkBuddy 仍需实际映射及执行后检查。只记录真正批准的外发范围，程序无法验证授权真实性、图片内容或原生平台实际输入。已出片的旧版不用重做；继续旧项目生产需以实际素材补齐绑定。
