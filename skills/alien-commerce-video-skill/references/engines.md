# 生成引擎与成本（2026-12-27核验）
提示词选择和实际引擎执行是两个独立步骤：见 model-rules/README.md。仅写提示词不新增接口、权限或付费能力。
A. 优先 WorkBuddy 的现有「生图生视频」入口/可调用工具，确认其确实可在任务中接收所需参考图、文本、时长、音频和导出 MP4；核查当前账户积分价格。官方说明 https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Design-Idea 。公开文档没有承诺当前对话技能可程序化调用全部生成选项，本包不伪造工具名。若只能单独进界面，输出参数卡让用户在界面生成，随后导入本地视频走同一质检与合成链。不能暗中切换供应商或多次扣费。
B. 可选官方百炼万相3.0标准版适配器 scripts/wan.py（Python3 标准库，不需要 SDK）。根据 https://help.aliyun.com/zh/model-studio/wan3-video-generation-api-reference 设计；当前版本只支持北京业务空间、模型 wan3.0-video；其他地区走A或先开发适配。凭证由每个使用者自行正规开通，环境变量 DASHSCOPE_API_KEY 和 DASHSCOPE_WORKSPACE_ID，不能把Key放进对话、参数卡、共享包或日志。DASHSCOPE_REGION 必须明确 cn-beijing。无变量时只策划，无外部请求。单段2–30整数秒，可选480P/720P/1080P，默认720P 9:16 + audio true，允许用户选择16:9（官方文档列出该画幅；本地构造与合成已验证，实际付费生成未测），prompt_extend false，watermark true。不提交输入参考视频，计费仅输出秒数。本地图片通过官方 data URL 传入，禁止未经同意的上传。音频可选已授权 HTTPS/OSS，首帧与多参考不可混用。以当期计费页 https://help.aliyun.com/zh/model-studio/model-pricing 为准：北京标准每秒0.30/0.60/1.20元，5秒1.5/3/6元，均无免费额度。实际输出时长、账单和其他服务费用仍须核实。
## 运行
在目标项目执行（所有目录真实存在，使用脚本实际路径）：
python <SKILL>/scripts/wan.py preflight
python <SKILL>/scripts/wan.py prepare --project . --card 03_shots/G01-v001.json
只在用户再次明确同意摘要对应引擎、素材范围、段号及费用后：
python <SKILL>/scripts/wan.py submit --project . --card 03_shots/G01-v001.json --approve <prepare返回的approval_sha256> --budget 3.00
然后每15秒至多一次查询（不中断旧任务，不重复提交）：
python <SKILL>/scripts/wan.py fetch --project . --job G01-v001
fetch 查询成功后自动下载该真实任务返回的官方结果地址至04_clips，不写签名链接。任务ID有效期24小时（以官方文档为准）。出现网络错误、未知状态、缺前置、超预算时停止并展示问题；已发出但未收到task_id的提交记为不确定，绝对不可自动再发。所有生成任务默认一次候选，跨段/返工各自单次预算审批。累计预算另外由使用者确认，不能把每段预算当整片批准。
C. 手工导入自己的已授权实拍视频/已生成片段，走同一QC链；未完成生成的脚本依然可用。不得把合成/模拟文件标为真实AI生成。
## 不确定性
官方接口的请求构造、费用门、重复提交保护及本地合成可离线检验。未使用真实API账户执行时必须写“真实生成待实测”；未在WorkBuddy新会话完成真实入口验证时同样标注。
## 逐段接续模式补充
严格首/末帧与任意 reference_*（含 reference_audio）不得在万相同一请求中混用。多角色参考模式与真实尾帧接力分开；G01和G02分别验证单镜头及衔接，不以单段成功证明全片流程。只批准本次真实素材及费用后提交；参考视频也可能计费，本版拒绝参考视频。正式生成前复核官方报价、模型、区域与支持参数。

## v0.3 路由补充
WorkBuddy 内置 VideoGen 的真实 list_models 查询流程、当前核实的九种候选和原生积分确认方式见 references/workbuddy-videogen.md。明确指定官方万相3.0 时直接走本文件 B 路线；当时 WorkBuddy 原生列表不含 wan3.0-video。所有实际费用、模型可用性、授权和出片结果均以当期真实返回为准。未联网、未付费验证的官方路线不可声称已连接成功。
