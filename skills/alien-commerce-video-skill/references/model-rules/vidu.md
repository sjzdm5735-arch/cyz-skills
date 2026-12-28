# Vidu Q3 系列
[Vidu Q3 官方能力](https://www.vidu.com/vidu-q3) · [型号速查](https://platform.vidu.com/docs/model-map) · [参考生视频](https://platform.vidu.com/docs/reference-to-video) · [图生视频](https://platform.vidu.com/docs/api-reference/video-models/vidu-q3/image-to-video)（2026-12-28）。
- 官方 Q3 有原生音画与多角色对白，适合短剧情；用具体主体、动作、情绪、相机路径和节奏描述，明确哪个角色发声以及最终状态。短段用一个关键事件，产品和人物动作连贯。不要把 Q3 Turbo、Mix、Pro、Drama、Ad 当同一参数组合。
- 官方 API 的参考主体模式可以按主体名引用，例如 [@subject_1]。此处生成的逻辑名称必须在实际服务的主体对象中绑定；不把编号写入包装，不虚构实际上传。首尾图独立；参考图主体按用户批准的真实图，保守只开图片主体稿，音视频参考等需逐模式另核对。
- 本项目只做提示词草案与手工导入，不连接 Vidu；官方文档按 endpoint 和型号列不同分辨率、时长、参考素材条件，以所选实际接口为准。Q3 最大 16 秒不是每个型号及模式均有 16 秒。若有更长/复杂素材策略，先审协议。
