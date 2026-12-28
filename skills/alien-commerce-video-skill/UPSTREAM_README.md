# 电商腿毛哥 · 外星人科普带货导演 Skill

> v0.12 Beta 公开测试版 · WorkBuddy 优先 · 先有故事，再做视频

把一件商品变成有冲突、有转折、有真实使用动作的外星人科普短剧。从选题和编剧，到人物与商品锁定、分镜、生成参数、质量检查、剪辑合成，一步一步引导，而不是一句提示词直接出片。

**这不是免费的视频生成模型。** 文本策划无需本项目的 API 密钥，但 AI 客户端套餐可能计费；图像和视频生成由用户自己的服务、积分或 API 计费。默认不生成收费素材、不发送商品图片，先确认故事、素材和预算。

## 能做什么

| 阶段 | 交付 |
|---|---|
| 选题与编剧 | 适合商品的故事方向、情节、科学与商品证据、真实边界 |
| 角色与商品 | 地球人/外星人参考图规范、多角度商品素材、服装及声音一致性 |
| 导演与分镜 | 情节节拍、影视镜头、实际生成段、逐段台词、参数卡 |
| 生成 | WorkBuddy 原生 VideoGen（需实际可用）；可选官方百炼万相 3.0、千里马 AI（均为离线验证接口实验）；也能手动导入授权 MP4 |
| 成片检查 | 剧本/素材哈希核验、实帧检查、接续、字幕/对白人工复核、横竖屏合成 |

## 安装与第一次使用

1. 使用[v0.12 Beta 安装 ZIP](https://github.com/dstmg/alien-commerce-video-skill/blob/main/downloads/dstmg-alien-commerce-video-v0.12-beta.zip)（保留 [v0.10 Beta 旧包](https://github.com/dstmg/alien-commerce-video-skill/blob/main/downloads/dstmg-alien-commerce-video-v0.10-beta.zip)，不要混装），保留整个 `dstmg-alien-commerce-video` 文件夹和其中的 `SKILL.md`、`references`、`scripts`，不要只复制一张提示词。
2. 在 WorkBuddy 的「技能 / 专家技能」中选择导入本地技能（当前客户端若要求文件夹，先解压）。安装后确认技能名 `dstmg-alien-commerce-video`。详见 [INSTALL.md](INSTALL.md)。其他支持本地 SKILL.md 的 Agent 可按其官方方式安装，但尚未实机验收。
3. 第一次可用下面的 2 分钟文字预演，无需真实商品、生成模型和额外生成积分（客户端文本额度可能计费）。

```text
使用 dstmg-alien-commerce-video，用虚构的探针温度计写一条30秒外星人短剧。
只做免费预演，输出故事、素材提示词、逐段提示词草稿和剪辑清单。
不生成图片或视频，不联网提交素材。
```

[30 秒虚构示例](examples/quick-preview.md) 仅草稿，不是实测。也可给参考视频要求分析后原创，或说哪一段穿帮并单独修订。[三种使用方式](references/quick-start.md)；[视觉导演手册](references/visual-directing.md)。已明确选择型号时自动选取 [模型提示词规则库](references/model-rules/README.md)，覆盖 H3、万相3.0、Seedance2.0、可灵3.0/4.0/4.5 Preview 及 Vidu Q3（按具体入口和型号）。HappyWan、PixVerse、未知入口用通用草案，检查实际接口。选中模型专用提示词不等于新增 API 已接通；用户不需安装其他提示词 Skill。

正式制作时新建自己的项目，发下方口令并附上合法商品资料。

```text
使用 dstmg-alien-commerce-video 帮我策划一条60秒外星人科普带货短剧。
我会提供商品资料，先确定卖点证据和故事，不要急着制作视频。
请先输出故事、角色和商品素材清单，等我确认后再出分镜和生成卡。
没有我的明确同意，不要花积分、提交生成或上传素材。
```

有条件时提供商品正背侧图、包装和规格、实际演示/说明；可提供自己的原创或获授权人物和外星人图。没有实物依据不写真实售价、功效或虚构实验结果。

## 示例：两块长得一样的巧克力

地球人准备礼物时遇到调温难题，外星人展示晶体的概念示意，然后主角自己使用探针温度计，按真实配方进行小样观察并独立判断。产品帮助主角解决问题，而不是突然出现一段广告。详见 [文字示例](examples/story-cases.md) 和 examples/v06/。这些是虚构策划示例，并非真实商品实测或最终成片。本版本不附作者私有视频、用户照片、配音或商品素材。

## 选择自己的生成 API

不绑定一家供应商。统一入口及适配器扩展方式见 [多渠道接入指南](references/providers.md)。支持 WorkBuddy 原生工具、官方万相、千里马第三方 H3 实验接口及合法手工导入。API Key 只在用户自己的环境配置。自定义的合法渠道先验证公开API规范，不自动尝试。

### 自定义 API

用户可填写真实 API Base URL、模型与协议，使用自己的专用Key；支持 OpenAI Videos 兼容、H3 文本兼容及自定义异步 JSON 字段映射。三份配置示例和安全操作详见 [自定义API指南](references/custom-api.md)。仅离线测试，不保证任意网站均支持。

## 选模型后自动改写提示词（离线）

选择具体供应商与型号后，本 Skill 会在冻结参数前读取对应规则，保留同一剧本与原对白，输出模型适配提示词和独立审核结果。运行 `python -B scripts/model_prompt.py examples/model-rules/same-shot-wan.json` 可查看虚构镜头示例；通过 `--list` 查询精确路由。参考资料分别列出官方出处、核对日期与本项目实际限制。无适配器的入口只做提示词供合法手工生成；未知模型仅通用草案。本版不验证真实模型可用性、画质或扣费。

## 验证状态

- v0.8 上游文档、剧情门、素材路径及哈希门、分段参数和媒体合成已进行离线验证；本版本重新运行离线测试，结果见 RELEASE-STATUS.md。
- 较早原生 HappyWan 480P 生成曾完成 6 个 5 秒片段，角色表现得到认可，但故事未通过作者验收。它不能证明本版完整制作通过。
- v0.12、v0.11 和 v0.10 均未完成真实商品新一轮付费端到端、第二台电脑/另一用户安装验证。官方万相 3.0 是离线验证的可选接口，不是实测成功的联网适配。其他平台及 Agent 视实际能力而定。
- Python 3.10+；本地质检与合成另需 FFmpeg/ffprobe。若仅策划无需本地视频工具。离线自测使用 Python 3.10+ 标准库及 FFmpeg，运行 `python -B scripts/run_offline_tests.py`。详见 [INSTALL.md](INSTALL.md)。

## 成本、版权和隐私

请先核对当前模型功能、收费、额度和素材外发范围；预算不足、未知任务结果、素材不齐时停止，不自动重试或换供应商。官方万相适配的单段费用检查不等于全片累计自动扣费硬上限；跨段仍需人工预算台账及逐段确认。不要上传客户数据、店铺后台、API Key 或无授权人像；保留真实品牌和必要的 AI 标识。参见 [SECURITY.md](SECURITY.md)。

## 致谢与许可

由 **电商腿毛哥（dstmg）** 整理、整合并扩展电商制作工作流和本地质量校验。使用两套公开 MIT 编剧技能的原始资料，保留原作者署名、许可证及版本信息：
- [alien-story-skill](https://github.com/37800556-boop/alien-story-skill)
- [product-story-skill](https://github.com/37800556-boop/product-story-skill)

[NOTICE.md](NOTICE.md) 说明借鉴及独立新增范围。上游完整许可位于 references/upstream/。项目新增内容采用 [MIT 许可](LICENSE)。上游文件及其版权声明仍由各自原许可管理。
