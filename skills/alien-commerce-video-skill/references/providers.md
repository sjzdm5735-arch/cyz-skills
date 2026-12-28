# 多视频生成渠道（v0.9 Beta）

同一套 Skill 负责剧本、角色商品锁、分镜、生成校验和合成。用户自己选择适配渠道，不需要作者账号/密钥。不承诺任意 API 即插即用。

| 渠道 | 方式 | 验证边界 |
|---|---|---|
| WorkBuddy 原生 VideoGen | Agent 按真实工具 schema 操作 | 旧 HappyWan 已生成，v0.9 未实机 |
| 阿里云官方万相3.0 | scripts/wan.py | 原有离线请求与本地验证，联网未测 |
| 千里马 AI | scripts/qlmai.py + provider_gateway.py | 实验适配，离线 mock |
| 其他服务/手工导入 | 导入合法已生成 MP4 | 本地 QC；自动化需新适配器 |

运行：

```text
python -B scripts/provider_gateway.py list
python -B scripts/provider_gateway.py prepare --provider qlmai --project <用户制作项目> --card 03_shots/G01-v001.json
```

prepare 默认离线、无费用、不读密钥，输出模型、素材范围、参数和公开参考价。provider 可取 workbuddy、wan、qlmai、manual。--project 是用户制作项目，不是 Skill 安装目录。

## 千里马初次配置

[开发文档](https://www.qlmai.com/developers) · [公开价格](https://www.qlmai.com/pricing)。这是第三方服务，不是官方 MiniMax API。每位用户自行注册开通，通过 API access 创建**专用且设有累计积分上限**的 Key，仅设置自己的本地环境变量 QLMAI_API_KEY，不放入项目、对话、日志或 GitHub。云端 Agent 或视频服务会处理实际传输的素材，须查看供应商商用许可和隐私条款；本项目未独立验证这些条款。 
```text
python -B scripts/provider_gateway.py inspect --provider qlmai --allow-read
```
只在用户同意查询该账户时执行。只读 GET /models + /wallet，核对当前模型、参数与实际价格，保存目录摘要 catalog_sha256 与 account_binding（本地密钥指纹，不是 Key，仍不公开）。公开文档未给出 /models 完整响应结构，**本版不猜测自动报价字段**；必须人工核实真实返回的本次报价，并把对应积分带入 prepare。无法核实即不提交。

## 价格与预算

官网 2026-12-28 公开价：1积分=0.01元；480p 每秒5积分，720p/768p 每秒8，960p 每秒12，1080p 每秒16，最低20积分/段。5秒分别约0.25、0.4、0.6、0.8元。生图、返工、提示词优化等另计; 本接口关闭自动提示词优化，不改变审核过的剧情。该表不能替代账户实时价格。

在真实剧本、审片与素材锁通过后，按刚读到的实际型号、目录哈希和核实报价执行：
```text
python -B scripts/provider_gateway.py prepare --provider qlmai --model h3-video-prism --project <项目> --card 03_shots/G01-v001.json --catalog-sha256 <实际值> --quote-credits <实际核实积分> --max-credits <单段上限> --project-cap <项目千里马上限> --account-binding <inspect返回的指纹>
```
向用户展示实际服务、模型、素材范围、单段最高费用、本项目总预算与 approval_sha256。仅得到明确授权后才执行：
```text
python -B scripts/provider_gateway.py submit --provider qlmai --model h3-video-prism --project <项目> --card 03_shots/G01-v001.json --catalog-sha256 <实际值> --quote-credits <实际值> --approve <本次prepare摘要> --max-credits <本段上限> --project-cap <本项目千里马上限> --enable-paid --confirm-key-limit
```
若有明确授权上传的素材，再加 --allow-media-upload。--confirm-key-limit 表示人工已核实用户网站内专用 Key 设置了硬上限，并非程序自动验证。不可用占位符提交。本次摘要绑定单段上限、项目上限、账号指纹、素材和报价，修改任何一项需重新确认。每次提交检查当前目录与已核实摘要相同、模型存在、钱包余额充足、卡片和素材哈希未改变。局部 SQLite 预留限制同一项目千里马累计预算，未知任务保留预留、服务商实际超额后停止新提交；不同服务账本币种不同，跨渠道仍需人工统一总账。不能把项目局部预留冒充服务商硬上限。

素材通过供应商签发 HTTPS 存储链接上传，默认允许 qlmai.com / www.qlmai.com；如服务商返回其他存储域，核实来源和用户授权后，由用户将精确域名（逗号分隔）配置到 QLMAI_STORAGE_HOSTS。不允许任意 URL、IP、HTTP 或把 API Key 转发到存储主机。本版未取得真实上传存储域名和完成响应，默认安全停止；完成响应必须明确 READY 才可提交。首次真实运行可能需要针对实际接口调整，不能假装已验证。

## 查询、保存、质检

```text
python -B scripts/provider_gateway.py fetch --provider qlmai --project <项目> --job G01-v001 --allow-read
```
根据文档按约10–15秒查询，终态停止。成功下载到 04_clips，核对 MP4 格式、长度和 SHA256，交由已有 FFmpeg、逐帧内容检查和人工审听；下载完成不是质量通过。公开说明媒体临时保留7天，及时保存。未知任务、上传未 READY、429、失败等保留状态不自动重试，不改渠道重复扣费。控制台对账后由人决定新卡/预算；本版没有自动解除不确定预留、自动取消或跨服务累计硬上限。

## 模型约束

- h3-video-prism / h3-video：多参考，4–30秒；>15秒只允许480p/720p/768p。最多9张本地PNG/JPEG图、3段本地 WAV（合计15秒）。仅9:16/16:9，不支持远程音频或参考视频。
- h3-video-flex：当前文档长段约束存在差异，保守限制4–15秒。
- h3-video-frames：4–15秒，首帧必需、末帧可选；禁止混入多参考图及音频。真实尾帧使用已有素材锁。
- H3 原生有声，卡片 audio 必须为 true，prompt_extend=false；检查对白、角色/包装、必要AI标识；不擅加配乐。每张参考限制20MiB，图片维度64像素至1200万像素，实际模型以实时 /models 为准。
- 生图、其他视频服务可暂手工导入合法素材，不冒称有全自动接口。

## 模型提示词与渠道独立
模型提示词规则见 model-rules/README.md；新规则只输出专用草稿，不自动登记 provider_gateway，也不声称所有网站实际可用。定制 API 先核验对应服务和精确 model ID，未知路由仅通用草稿。

## 扩展

scripts/provider_gateway.py REGISTRY 明确登记渠道。开发者新增受审 Python 模块，接入同一已批准片段卡，提供离线 prepare、只读 inspect、真实成本/素材授权 submit、单一任务 fetch、本地 MP4 哈希及费用回填。保留 narrative_gate、binding_gate、asset_gate；不得自动执行任意 base URL 或把同一个密钥试给多个服务商。先模拟测试，再真实鉴权和低成本样片，才标记联网已验收。 
