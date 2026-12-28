# 参数和文件合同

所有已选模型：在冻结前先参照 model-rules/README.md 路由并核对实际型号、模式和绑定；H3 再按 h3-prompt-review.md。提示词检查记录放在独立 JSON 文件，不向 wan.py 等严格卡 schema 塞报告字段。已冻结提示词不能偷偷修改；修改后新版本重跑原门。
旧版兼容测试夹具的 plan.json（不可用于 v0.8 正式项目）：{"duration":90,"shots":[{"id":"G01","stage":"S1","start":0,"end":5,"scene":"厨房","action":"轻拉面团","dialogue":"怎么又裂了？","end_state":"手停住","evidence":["E01"],"truth":"fiction"}]}。旧夹具所有G按序连续、2–30秒每段、S1–S8有意义覆盖；每段可用单个 stage 或有序 stages 数组（相邻故事作用可合并且允许一个作用跨相邻G段，不能跳过/倒序），truth 为 fiction / illustration / real / pending。不得把 pending 作为已可发布素材。
画幅默认9:16；用户明确横屏则全计划使用16:9，不混入竖版。正式新项目用 execution-lock.md 的 schema_version:2 B-M-G 与当前剧本绑定；每段标 product_visible 说明该商品是否实际入画，参数卡先放 03_shots 草案，获授权后冻结至 03_shots/approved/。通用参数卡结构例如：
{"id":"G01","version":1,"duration":5,"resolution":"720P","ratio":"9:16","audio":true,"prompt_extend":false,"prompt":"完整原创视频提示词","media":[]}
media 条目：{"type":"reference_image","path":"02_refs/alien.jpg"}；path 必须在项目内，授权后才提交，jpg/png（PNG须无透明）。严格首帧 type=first_frame；可另加 last_frame，不与参考图/音频混用。reference_audio 仅支持用户已授权且服务可达的 https:// 或 oss:// 地址，不自动上传、不记录网址到任务日志。V0.1适配器故意禁止 reference_video/file/link，避免额外输入秒数和隐私；如确需，请使用合法引擎内置能力并重算价格。 
提示词按需要包含 11 块：角色身份、商品原图锁（适用才写）、连续首帧/上一段状态、空间机位、接触动作、场景道具、景别运镜、时间分段、台词声音/非说话人反应、质量边界、末帧状态。参考图按实际数组索引，产品没入画时不带产品图。原创角色固定脸部、服装与声音，不复制真人。
通过后 manifest.json 示例 {"clips":[{"id":"G01","version":1,"file":"04_clips/G01-v001.mp4","sha256":"实测哈希","qc":"05_qc/G01-v001/report.json","approved":true,"visual_audio_review":"pass"}]}。每一段必须关联真实 QC 文件及同一视频哈希，批准是实际用户确认，不是生成器自报。 
命令（在用户自己的项目目录中；<SKILL> 为实际技能目录）：
python <SKILL>/scripts/media_flow.py validate --project . --plan 01_plan/plan.json
python <SKILL>/scripts/media_flow.py qc --project . --clip 04_clips/G01-v001.mp4 --out 05_qc/G01-v001 --duration 5 --ratio 9:16 --action-time 1.0 --action-time 3.0
python <SKILL>/scripts/media_flow.py assemble --project . --plan 01_plan/plan.json --manifest manifest.json --out 06_delivery/final.mp4
ffmpeg/ffprobe 已安装并位于 PATH，或由用户实际设置 ALIEN_FFMPEG/ALIEN_FFPROBE 为可执行程序路径；不下载、不自动安装。QC 检查可解码、音轨、时长、比例、异常黑场/静帧/静音的候选风险，抽帧不等同人工观看。末帧取最后解码帧，不新生成。合成支持实际不同尺寸等比缩放+补边到统一画布，保留原帧并按实际时长对齐声音；禁止硬裁切/拉伸。
旧兼容夹具也支持 plan.segment_limits={"min":4,"max":15}（实际模型允许范围与通用2–30秒取交集）。例：{"id":"G01","stages":["S1","S2"],"start":0,"end":5,...}，不能同时设置 stage 和 stages；相邻阶段可跨段继续，但每段数组严格升序相邻。正式 assemble 拒绝任何 pending；validate 允许策划草案保留 pending。关键动作及商品验收见 references/action-and-quality.md。
