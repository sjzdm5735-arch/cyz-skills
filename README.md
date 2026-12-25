# CYZ Skills

面向真实电商经营、数据分析、内容洞察与自动化工作流的 **Agent Skills 实战合集**。

每个 Skill 均采用统一的标准目录结构（`SKILL.md`、`README.md`、`LICENSE`、`agents/openai.yaml` 及配套脚本/参考手册），可直接安装到 **Claude Code、Codex、Antigravity、Hermes、WorkBuddy** 等支持 `SKILL.md` 的智能体环境中使用。

> **双仓分流架构**：
> - **`cyz-skills`（本仓库 · Public）**：统一收录并维护已完成许可证核验、隐私脱敏与结构标准化的通用开源 Agent Skills。
> - **`cyz-skills-vault`（Private）**：承载 CYZ 自主沉淀的核心业务模型、内部运营 SOP 与专有脚本，暂不对外公开。

---

## 技能目录

<!-- CATALOG:START -->

**当前已收录：53 个标准 Skill 包**（分属 7 大实战场景）。

### 电商视觉与商品页（8）

| Skill | 用途说明 |
|---|---|
| [ecom-detail-page-brief-planner](skills/ecom-detail-page-brief-planner) | 基于买家评价、问大家、产品资料与竞品详情页素材，按买家顾虑消除顺序生成逐屏详情页改版 Brief。 |
| [ecom-image-reverse-sop-share](skills/ecom-image-reverse-sop-share) | 把产品图和竞品图拆成图位任务、购买疑问、画面结构及自家商品提示词。 |
| [ecom-main-image-diagnosis](skills/ecom-main-image-diagnosis) | 诊断电商主图、搜索结果卡和广告素材中的视觉与点击问题。 |
| [ecom-main-image-insight](skills/ecom-main-image-insight) | 将店透视商品列表、主图样本文件夹转化为结构化主图拆解、视觉识别与点击成交改版报告。 |
| [ecom-one-photo-page](skills/ecom-one-photo-page) | 从一张产品照片建立 SKU 与数量约束，交付六张主图和详情页方案、独立提示词及产品一致性检查。 |
| [ecom-page-planner](skills/ecom-page-planner) | 从商品事实、竞品表达、关键词和反馈策划定位、卖点、1+5 主图序列及详情页。 |
| [gpt-image-2-style-library](skills/gpt-image-2-style-library) | 基于结构化风格分类、场景标签与避坑约束，选择或改写电商与商业视觉图像生成提示词模板。 |
| [taobao-search-image-guide](skills/taobao-search-image-guide) | 淘宝、天猫实物商品搜索主图设计与规范自查，辅助检查构图、营销字号、遮挡、留白与安全边框。 |

### 电商数据、推广与店铺运营（10）

| Skill | 用途说明 |
|---|---|
| [customer-chat-review](skills/customer-chat-review) | 从电商客服聊天记录识别买家犹豫点、话术断点与售后高频问题，输出带原句证据的页面与话术改进清单。 |
| [doudian-draft](skills/doudian-draft) | 将商品资料与本地图片整理为抖店商品草稿结构，逐款核对规格、图片与定价边界（仅整理草稿，不自动发布）。 |
| [ecom-market-insight-table](skills/ecom-market-insight-table) | 把商品列表表格转成价格带、竞争结构、词根和市场机会洞察。 |
| [ecom-search-competitor-insight](skills/ecom-search-competitor-insight) | 把搜索结果页商品列表 Excel 转成市场集中度、价格销量带、高频词根打法与经营动作报告。 |
| [ecommerce-competitor-analyzer](skills/ecommerce-competitor-analyzer) | 基于商品链接、表格、截图和评论证据完成竞品分析。 |
| [ecommerce-data-analysis-workflow](skills/ecommerce-data-analysis-workflow) | 从电商导出表和维护表重建明细、重算业务公式、对账并输出报告。 |
| [kolsprite-tiktok-ops](skills/kolsprite-tiktok-ops) | 用已授权的达人精灵 MCP 做视频、商品、店铺与达人研究，输出可追溯运营方案。 |
| [sellersprite-amazon-ops](skills/sellersprite-amazon-ops) | 用卖家精灵 MCP 做机会词扫描、竞品拆解、词库搭建和 Listing 方案。 |
| [taobao-promotion-diagnosis-dashboard](skills/taobao-promotion-diagnosis-dashboard) | 基于本地淘宝/天猫推广导出报表生成支持筛选、排序、多维穿透与确定性问题诊断的本地交互式 HTML 看板。 |
| [wanxiangtai-wujie](skills/wanxiangtai-wujie) | 面向淘宝和天猫运营查询万相台无界版操作逻辑，覆盖货品全站推、关键词与人群推广、活动助手及账户排障。 |

### 搜索关键词与买家需求洞察（7）

| Skill | 用途说明 |
|---|---|
| [doubao-buyer-insight](skills/doubao-buyer-insight) | 从本地买家问询快照库匹配商品类目，梳理买家原始问法、顾虑维度分布与商品页属性核对建议并生成 HTML 报告。 |
| [douyin-keyword-skill](skills/douyin-keyword-skill) | 通过浏览器采集抖音搜索框两层联想词，逐次截图留证、记录下拉位置与路径，评估商业转化价值并导出 Excel。 |
| [ecom-voc-insight](skills/ecom-voc-insight) | 把买家评价与问大家导出表转化为可执行的痛点归因、主图卖点、详情页改版、客服 FAQ 与产品改进动作。 |
| [ecommerce-review-analysis](skills/ecommerce-review-analysis) | 按数据质量、清洗、分类、人群、归因、参照物与报告七步分析评论。 |
| [taobao-keyword-skill](skills/taobao-keyword-skill) | 以低风险最小验证与人工协同方式研究淘宝搜索下拉词，支持截图留证、离线两层扩词及 Excel/HTML 报告导出。 |
| [xianyu-keyword-skill](skills/xianyu-keyword-skill) | 采集闲鱼搜索框两层下拉联想词，支持截图留证、来源去重、Excel 词库导出及可追加 HTML 研究报告。 |
| [xiaohongshu-keyword-skill](skills/xiaohongshu-keyword-skill) | 采集小红书搜索下拉两层联想词，保留截图证据与来源路径，结合需求分类与商业价值评分导出 Excel 词表。 |

### 社媒账号与资料采集整理（10）

| Skill | 用途说明 |
|---|---|
| [document-to-markdown](skills/document-to-markdown) | 调用 MarkItDown 转换文档、表格及网页，支持批量输出、保留原稿与 PDF 中文断行清理。 |
| [douyin-account-data](skills/douyin-account-data) | 在用户已登录授权前提下采集自有抖音创作者中心作品与账号分析数据，完成口径校验与本地结构化归档。 |
| [ecom-product-assets-collector](skills/ecom-product-assets-collector) | 从商品链接或保存的 HTML 采集主图、详情图和证明素材，保留来源与失败状态。 |
| [ecom-ranking-main-image-collector](skills/ecom-ranking-main-image-collector) | 从公开榜单、保存页面或导出的商品卡片整理主图样本、位置、来源、联系表和报告。 |
| [research-social-insights](skills/research-social-insights) | 围绕指定主题深挖国内社媒平台讨论、一二级评论、观点阵营、真实痛点与需求信号，输出证据化洞察报告。 |
| [web-collection-orchestrator](skills/web-collection-orchestrator) | 发现并去重链接，组织可恢复采集、来源与资产记录，交付离线可读的资料合集。 |
| [webbridge-archive-publisher](skills/webbridge-archive-publisher) | 通过授权浏览器保存原始证据、Markdown、截图和阅读入口，记录失败及资源对应关系。 |
| [wechat-article-knowledge-pack](skills/wechat-article-knowledge-pack) | 把公众号文章链接或本地导出文件整理为原文档案、元数据和可追溯知识卡。 |
| [wechat-channels-account-data](skills/wechat-channels-account-data) | 在用户已授权前提下采集并校验自有微信视频号助手作品播放、完播、互动及观众画像数据。 |
| [xiaohongshu-account-data](skills/xiaohongshu-account-data) | 在用户已授权会话中采集并校验自有小红书创作者中心笔记曝光、点击、互动与粉丝增长数据。 |

### 深度分析、研究与开源雷达（8）

| Skill | 用途说明 |
|---|---|
| [analysis-report-orchestrator](skills/analysis-report-orchestrator) | 按决策任务选择监测、诊断、比较、预测等报告类型，审计资料、选择模型并检查结论边界。 |
| [chatlab-analyzer](skills/chatlab-analyzer) | 使用 ChatLab 分析用户已有聊天导出，组织统计、搜索、SQL 和证据报告。 |
| [data-lens](skills/data-lens) | 面向智能体的证据型深度分析包，从表格、文本、PDF、图片及混合资料中建立跨来源证据链、统计检验与决策报告。 |
| [full-spectrum-distiller](skills/full-spectrum-distiller) | 按行业、品牌、网站或话题组织来源、竞品、知识地图与机会研究。 |
| [github-radar](skills/github-radar) | 零依赖本地 GitHub 开源仓库发现与选品雷达，支持行业预设检索、多维透明打分、周报卡片与可复用 Skill 候选筛选。 |
| [github-repo-dissector](skills/github-repo-dissector) | 拆解 GitHub 仓库的定位、架构、维护状态、使用成本与落地方式。 |
| [wechat-account-data-review](skills/wechat-account-data-review) | 合并公众号趋势与用户增长导出、文章档案，区分文章指标、每日信号和版式线索。 |
| [wechat-group-insight-reports](skills/wechat-group-insight-reports) | 从群聊导出生成匿名洞察工作台、内部需求报告及高频问答，支持原文定位和增量更新。 |

### 设计、RPA 自动化与 Skill 工程（5）

| Skill | 用途说明 |
|---|---|
| [cyz-skill-collector](skills/cyz-skill-collector) | 将外部发现的开源 Skill、本地目录或独立脚本经脱敏扫描与标准化后，一键收录并推送至 CYZ 公开仓或私有仓。 |
| [external-skill-adapter](skills/external-skill-adapter) | 把外部 Skill 或提示词包适配到目标 Agent，核对来源、工具、输出和验证边界。 |
| [feishu-project-weekly-report](skills/feishu-project-weekly-report) | 从群聊、文档和多维表格收集证据，生成周报、跟进表及催办消息草稿。 |
| [frontend-design-system](skills/frontend-design-system) | 为网页、报告、工作台和多页面产品提供主题优先的设计与视觉验收方法。 |
| [rpa-flow-architect](skills/rpa-flow-architect) | 设计、诊断、改造和验收影刀等 GUI RPA 流程。 |

### 视频蒸馏与制作（5）

| Skill | 用途说明 |
|---|---|
| [ecom-video-workflow](skills/ecom-video-workflow) | 从本地视频提取时长与证据索引，形成单条脚本、分镜及营销视频矩阵。 |
| [local-video-distill](skills/local-video-distill) | 将本地视频课程或录屏蒸馏为带时间戳的逐字原稿、结构化学习指南与关键证据索引。 |
| [manim-hyperframes-video](skills/manim-hyperframes-video) | 用 Manim 处理公式和系统逻辑，用 HyperFrames 组织时间线、字幕及混合素材。 |
| [top10stats-data-video](skills/top10stats-data-video) | 把热点映射到可核验的数据来源与视频形态，清洗数据并制作排行、分镜、封面及 MP4。 |
| [video-producer-core](skills/video-producer-core) | 组织选题、脚本、分镜、素材、音频与渲染验证，连接不同视频工具。 |

<!-- CATALOG:END -->

机器可读完整索引见 [skills.json](skills.json)。第三方开源归属与许可声明见 [NOTICE.md](NOTICE.md)。

---

## 快速安装单个或全部 Skill

克隆仓库后，按需把对应技能目录复制到 Agent 的 Skills 目录（以下以 `~/.agents/skills` 为例）：

**macOS / Linux：**

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/<skill-name> ~/.agents/skills/<skill-name>
```

**Windows PowerShell：**

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/<skill-name>" "$HOME/.agents/skills/<skill-name>"
```

---

## 持续收集新 Skill 与脚本（一键入库）

仓库内置了自动化收录与脱敏校验工具 [`scripts/collect_skill.py`](scripts/collect_skill.py) 及配套技能 [`cyz-skill-collector`](skills/cyz-skill-collector)，支持将外部 GitHub 仓库、本地 Skill 目录或独立脚本一键标准化并推送入库：

```bash
# 1. 收录外部开源 Skill 到公开仓 cyz-skills 并自动更新目录与推送
python3 scripts/collect_skill.py \
  --from-github owner/repo \
  --category "电商数据、推广与店铺运营" \
  --target public \
  --push

# 2. 收录自研 Skill 或独立脚本到私有仓 cyz-skills-vault
python3 scripts/collect_skill.py \
  --from-script /path/to/tool.py \
  --name cyz-custom-tool \
  --summary "自研自动化处理脚本。" \
  --target vault \
  --push
```

每次收录会自动执行：**标准文件补齐 → Token/Cookie/本地路径扫描 → `skills.json` 与 `README.md` 目录刷新 → 仓库契约单元测试**。

---

## 本地校验与质量门禁

```bash
python3 scripts/rebuild_catalog.py
python3 -m unittest discover -s tests -v
```

贡献规范见 [CONTRIBUTING.md](CONTRIBUTING.md)，安全边界与报告方式见 [SECURITY.md](SECURITY.md)，发布前自查见 [轻量发布检查表](docs/release-checklist.md)。

## 开源协议

仓库整体索引、收录工具链与新增内容采用 [MIT License](LICENSE)；各独立 Skill 子目录遵循其目录内 `LICENSE`（MIT 或 Apache-2.0），详见 [NOTICE.md](NOTICE.md)。
