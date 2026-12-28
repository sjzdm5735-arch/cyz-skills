# 模型提示词路由（v0.12，2026-12-28）
本库为独立撰写的规则、来源索引和离线草稿转换器；不转载官方 Skill 包或社区私有资料，不新增任何付费引擎。用户只装本 Skill。
1. 剧情批准之后，按原工作流确定 B/M/G，不因模型写法修改剧情或商品证据。
2. 选中服务入口、准确型号、生成模式、时长、画幅、分辨率及素材 → 查 catalog.json。只读选中的 guide；H3 原规则保持不变。未指定型号保持普通策划，不代选模型。未知入口只能通用草案；不能按名字猜接口。
3. 先写中文中性镜头说明，再按对应指南改写，或使用 scripts/model_prompt.py 把结构化的同一镜头草案转换为制作提示词。H3 由导演按原专用结构生成 h3_prompt，本工具复用原检查器。
4. 在冻结生成卡前记录 prompt_review.json（每段的 provider、model、mode、素材用途、源链接、日期、草案 SHA、prompt SHA）。把实际最终提示词写回草卡，再对照已审稿件逐字核对台词、包装、动作及结尾。如果人工修改生成提示词，重新审稿与绑定并更新草卡版本；勿沿用旧报告。改模型、媒体、模式或分镜都须重新检查。报告不是审批。
5. 真实接口仍按 providers.md、engines.md、workbuddy-videogen.md 和原有剧情、素材、费用门。提示词适配 ≠ 该模型已经可调用。报告区分官方专用/官方原则/通用草案和现有适配器离线/需实时 schema/无适配器/未知路由，一律不宣称真实生成。新入口不自动发送、不自动安装、不自动下载，用户在自己的合法界面使用提示词，再手工导入；若要全自动接入需另验 API。
6. 模型文档和包装商随时变更：实际发送前核对准确模型、当前 tool schema、费用、媒体授权及分辨率/时长/帧角色。规则中的保守子集不是厂商完整能力；特殊超限请求走当前官方说明及原独立适配器审查，不静默截短、换模型或移除素材。

CLI（本地无网络、无密钥、不产视频）：
`python -B scripts/model_prompt.py --list`
`python -B scripts/model_prompt.py examples/model-rules/same-shot-wan.json`
保存 stdout 审查 JSON 后可核验实际草卡：`python -B scripts/model_prompt.py <brief.json> --card <card.json> --report <prompt_review.json>`。核对报告来自当前路由、提示词和参数，且 media 角色与顺序一致；实际文件身份与哈希仍由原绑定门核对。以 examples/model-rules/ 的同一虚构短镜头为例。输入可放用户项目 03_shots/ 草案，stdout 是 JSON（ASCII 转义只是传输表示；读取 JSON 后显示中文）。assets 仅逻辑 ID、role、use、声/视频 seconds；它不会读取媒体，实际路径/哈希仍按原 binding_gate 核验。可选专门模式不被助手擅自承诺。脚本验证时序、区域分流、参考用途标识与边界；不会自动判断剧情、物理合理性、素材真实、语音准确、商用权限、真实画质和费用。
