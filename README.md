# CYZ Skills · 开源电商与 AI 实战技能精选收录仓

面向电商经营、多平台上下架、推广诊断、数据分析、买家洞察与自动化工作流的 **开源 Agent Skills 精选收录与自动同步合集（Curated Open-Source Collection）**。

每个收录项均整理为统一的跨智能体目录规范（`SKILL.md`、`README.md`、`LICENSE`、`agents/openai.yaml` 及配套源码/脚本/模板），可直接加载至 **Claude Code、Codex、Antigravity、Hermes、WorkBuddy** 等环境使用。

> [!IMPORTANT]
> **开源收录与著作权归属声明（非原创声明）**
> 1. 本仓库定位为**社区优秀开源 Skill 与工具的精选收录与同步索引库（Curated by CYZ）**。除本仓自身的收录与上游同步工具链（`cyz-skill-collector`、`scripts/`）外，**仓库内所收录的全部第三方 Skill、插件与源码著作权均归各原作者所有，本仓库绝不将其声明为自有原创**。
> 2. 每一个收录项目均在下方目录表、[`skills.json`](skills.json)、[`UPSTREAM_SOURCES.json`](UPSTREAM_SOURCES.json) 及子目录首页显著标注**原作者、上游官方仓库链接与同步基准 Commit**，并完整保留原项目 `LICENSE` 与 `NOTICE` 声明。强烈建议点击上游链接前往原作者仓库点 **Star ⭐** 支持！
> 3. CYZ 团队自主研发、含内部经营模型的专有资产独立存放于私有仓 `cyz-skills-vault`，与本公开开源收录库严格物理隔离。

---

## 上游原作者更新自动追踪与同步机制

本仓库已为全部 **22 个上游原作者仓库** 建立自动化版本追踪与同步流水线：

- **上游注册表**：[`UPSTREAM_SOURCES.json`](UPSTREAM_SOURCES.json) 记录每个收录项对应的原作者仓库、分支、子路径与当前已同步 Commit SHA。
- **云端每日自动巡检同步**：GitHub Actions 工作流 [`.github/workflows/upstream-sync.yml`](.github/workflows/upstream-sync.yml) 每天北京时间 `09:00` 自动比对全部上游原作者最新提交；一旦原作者发布更新且通过契约单测，自动拉取同步并刷新巡检报告 [`docs/upstream-status.md`](docs/upstream-status.md)。
- **本地命令行随时检测与同步**：

```bash
# 只读检查全部原作者仓库是否有新提交
python3 scripts/sync_upstream.py --check --write-report docs/upstream-status.md

# 一键拉取并同步所有原作者最新更新（自动跑通契约单测后推送）
python3 scripts/sync_upstream.py --sync --write-report docs/upstream-status.md --push
```

---

## 技能与工具收录目录

<!-- CATALOG:START -->

**当前已收录：55 个标准 Skill / 工具包**（分属 7 大实战场景）。

### 电商视觉与商品页（8）

| Skill | 用途说明 | 原作者 / 上游仓库 | 协议 |
|---|---|---|---|
| [ecom-detail-page-brief-planner](skills/ecom-detail-page-brief-planner) | 基于买家评价、问大家、产品资料与竞品详情页素材，按买家顾虑消除顺序生成逐屏详情页改版 Brief。 | [dstmg/ecom-detail-page-brief-planner](https://github.com/dstmg/ecom-detail-page-brief-planner) | `MIT` |
| [ecom-image-reverse-sop-share](skills/ecom-image-reverse-sop-share) | 把产品图和竞品图拆成图位任务、购买疑问、画面结构及自家商品提示词。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecom-image-reverse-sop-share) | `MIT` |
| [ecom-main-image-diagnosis](skills/ecom-main-image-diagnosis) | 诊断电商主图、搜索结果卡和广告素材中的视觉与点击问题。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecom-main-image-diagnosis) | `MIT` |
| [ecom-main-image-insight](skills/ecom-main-image-insight) | 将店透视商品列表、主图样本文件夹转化为结构化主图拆解、视觉识别与点击成交改版报告。 | [dstmg/ecom-main-image-insight](https://github.com/dstmg/ecom-main-image-insight) | `MIT` |
| [ecom-one-photo-page](skills/ecom-one-photo-page) | 从一张产品照片建立 SKU 与数量约束，交付六张主图和详情页方案、独立提示词及产品一致性检查。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecom-one-photo-page) | `MIT` |
| [ecom-page-planner](skills/ecom-page-planner) | 从商品事实、竞品表达、关键词和反馈策划定位、卖点、1+5 主图序列及详情页。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecom-page-planner) | `MIT` |
| [gpt-image-2-style-library](skills/gpt-image-2-style-library) | 基于结构化风格分类、场景标签与避坑约束，选择或改写电商与商业视觉图像生成提示词模板。 | [wangge-dev/awesome-gpt-image-2](https://github.com/wangge-dev/awesome-gpt-image-2/tree/main/agents/skills/gpt-image-2-style-library) | `MIT` |
| [taobao-search-image-guide](skills/taobao-search-image-guide) | 淘宝、天猫实物商品搜索主图设计与规范自查，辅助检查构图、营销字号、遮挡、留白与安全边框。 | [dstmg/taobao-search-image-guide](https://github.com/dstmg/taobao-search-image-guide) | `MIT` |

### 电商数据、推广与店铺运营（11）

| Skill | 用途说明 | 原作者 / 上游仓库 | 协议 |
|---|---|---|---|
| [customer-chat-review](skills/customer-chat-review) | 从电商客服聊天记录识别买家犹豫点、话术断点与售后高频问题，输出带原句证据的页面与话术改进清单。 | [dstmg/customer-service-insights](https://github.com/dstmg/customer-service-insights/tree/main/客服聊天分析Skill) | `MIT` |
| [doudian-draft](skills/doudian-draft) | 将商品资料与本地图片整理为抖店商品草稿结构，逐款核对规格、图片与定价边界（仅整理草稿，不自动发布）。 | [dstmg/doudian-listing-skill](https://github.com/dstmg/doudian-listing-skill/tree/main/skills/doudian-draft) | `MIT` |
| [ecom-market-insight-table](skills/ecom-market-insight-table) | 把商品列表表格转成价格带、竞争结构、词根和市场机会洞察。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecom-market-insight-table) | `MIT` |
| [ecom-search-competitor-insight](skills/ecom-search-competitor-insight) | 把搜索结果页商品列表 Excel 转成市场集中度、价格销量带、高频词根打法与经营动作报告。 | [dstmg/ecom-search-competitor-insight](https://github.com/dstmg/ecom-search-competitor-insight) | `MIT` |
| [ecommerce-batch-listing](skills/ecommerce-batch-listing) | 多平台电商批量上架助手（拼多多/淘宝/抖店）：支持多店防重调价、原生 AI 生图与 23 个全链路本机 MCP 工具。 | [XXm222/ecommerce-batch-listing](https://github.com/XXm222/ecommerce-batch-listing) | `Apache-2.0` |
| [ecommerce-competitor-analyzer](skills/ecommerce-competitor-analyzer) | 基于商品链接、表格、截图和评论证据完成竞品分析。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecommerce-competitor-analyzer) | `MIT` |
| [ecommerce-data-analysis-workflow](skills/ecommerce-data-analysis-workflow) | 从电商导出表和维护表重建明细、重算业务公式、对账并输出报告。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecommerce-data-analysis-workflow) | `MIT` |
| [kolsprite-tiktok-ops](skills/kolsprite-tiktok-ops) | 用已授权的达人精灵 MCP 做视频、商品、店铺与达人研究，输出可追溯运营方案。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/kolsprite-tiktok-ops) | `MIT` |
| [sellersprite-amazon-ops](skills/sellersprite-amazon-ops) | 用卖家精灵 MCP 做机会词扫描、竞品拆解、词库搭建和 Listing 方案。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/sellersprite-amazon-ops) | `MIT` |
| [taobao-promotion-diagnosis-dashboard](skills/taobao-promotion-diagnosis-dashboard) | 基于本地淘宝/天猫推广导出报表生成支持筛选、排序、多维穿透与确定性问题诊断的本地交互式 HTML 看板。 | [dstmg/taobao-promotion-diagnosis-dashboard](https://github.com/dstmg/taobao-promotion-diagnosis-dashboard) | `MIT` |
| [wanxiangtai-wujie](skills/wanxiangtai-wujie) | 面向淘宝和天猫运营查询万相台无界版操作逻辑，覆盖货品全站推、关键词与人群推广、活动助手及账户排障。 | [dstmg/wanxiangtai-wujie-skill](https://github.com/dstmg/wanxiangtai-wujie-skill) | `MIT` |

### 搜索关键词与买家需求洞察（7）

| Skill | 用途说明 | 原作者 / 上游仓库 | 协议 |
|---|---|---|---|
| [doubao-buyer-insight](skills/doubao-buyer-insight) | 从本地买家问询快照库匹配商品类目，梳理买家原始问法、顾虑维度分布与商品页属性核对建议并生成 HTML 报告。 | [dstmg/doubao-buyer-insight](https://github.com/dstmg/doubao-buyer-insight) | `MIT` |
| [douyin-keyword-skill](skills/douyin-keyword-skill) | 通过浏览器采集抖音搜索框两层联想词，逐次截图留证、记录下拉位置与路径，评估商业转化价值并导出 Excel。 | [dstmg/douyin-keyword-skill](https://github.com/dstmg/douyin-keyword-skill) | `MIT` |
| [ecom-voc-insight](skills/ecom-voc-insight) | 把买家评价与问大家导出表转化为可执行的痛点归因、主图卖点、详情页改版、客服 FAQ 与产品改进动作。 | [dstmg/ecom-voc-insight](https://github.com/dstmg/ecom-voc-insight) | `MIT` |
| [ecommerce-review-analysis](skills/ecommerce-review-analysis) | 按数据质量、清洗、分类、人群、归因、参照物与报告七步分析评论。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecommerce-review-analysis) | `MIT` |
| [taobao-keyword-skill](skills/taobao-keyword-skill) | 以低风险最小验证与人工协同方式研究淘宝搜索下拉词，支持截图留证、离线两层扩词及 Excel/HTML 报告导出。 | [dstmg/taobao-keyword-skill](https://github.com/dstmg/taobao-keyword-skill) | `MIT` |
| [xianyu-keyword-skill](skills/xianyu-keyword-skill) | 采集闲鱼搜索框两层下拉联想词，支持截图留证、来源去重、Excel 词库导出及可追加 HTML 研究报告。 | [dstmg/xianyu-keyword-skill](https://github.com/dstmg/xianyu-keyword-skill) | `MIT` |
| [xiaohongshu-keyword-skill](skills/xiaohongshu-keyword-skill) | 采集小红书搜索下拉两层联想词，保留截图证据与来源路径，结合需求分类与商业价值评分导出 Excel 词表。 | [dstmg/xiaohongshu-keyword-skill](https://github.com/dstmg/xiaohongshu-keyword-skill) | `MIT` |

### 社媒账号与资料采集整理（10）

| Skill | 用途说明 | 原作者 / 上游仓库 | 协议 |
|---|---|---|---|
| [document-to-markdown](skills/document-to-markdown) | 调用 MarkItDown 转换文档、表格及网页，支持批量输出、保留原稿与 PDF 中文断行清理。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/document-to-markdown) | `MIT` |
| [douyin-account-data](skills/douyin-account-data) | 在用户已登录授权前提下采集自有抖音创作者中心作品与账号分析数据，完成口径校验与本地结构化归档。 | [dstmg/personal-ai-workbench](https://github.com/dstmg/personal-ai-workbench/tree/main/skills/douyin-account-data) | `MIT` |
| [ecom-product-assets-collector](skills/ecom-product-assets-collector) | 从商品链接或保存的 HTML 采集主图、详情图和证明素材，保留来源与失败状态。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecom-product-assets-collector) | `MIT` |
| [ecom-ranking-main-image-collector](skills/ecom-ranking-main-image-collector) | 从公开榜单、保存页面或导出的商品卡片整理主图样本、位置、来源、联系表和报告。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecom-ranking-main-image-collector) | `MIT` |
| [research-social-insights](skills/research-social-insights) | 围绕指定主题深挖国内社媒平台讨论、一二级评论、观点阵营、真实痛点与需求信号，输出证据化洞察报告。 | [dstmg/personal-ai-workbench](https://github.com/dstmg/personal-ai-workbench/tree/main/skills/research-social-insights) | `MIT` |
| [web-collection-orchestrator](skills/web-collection-orchestrator) | 发现并去重链接，组织可恢复采集、来源与资产记录，交付离线可读的资料合集。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/web-collection-orchestrator) | `MIT` |
| [webbridge-archive-publisher](skills/webbridge-archive-publisher) | 通过授权浏览器保存原始证据、Markdown、截图和阅读入口，记录失败及资源对应关系。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/webbridge-archive-publisher) | `MIT` |
| [wechat-article-knowledge-pack](skills/wechat-article-knowledge-pack) | 把公众号文章链接或本地导出文件整理为原文档案、元数据和可追溯知识卡。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/wechat-article-knowledge-pack) | `MIT` |
| [wechat-channels-account-data](skills/wechat-channels-account-data) | 在用户已授权前提下采集并校验自有微信视频号助手作品播放、完播、互动及观众画像数据。 | [dstmg/personal-ai-workbench](https://github.com/dstmg/personal-ai-workbench/tree/main/skills/wechat-channels-account-data) | `MIT` |
| [xiaohongshu-account-data](skills/xiaohongshu-account-data) | 在用户已授权会话中采集并校验自有小红书创作者中心笔记曝光、点击、互动与粉丝增长数据。 | [dstmg/personal-ai-workbench](https://github.com/dstmg/personal-ai-workbench/tree/main/skills/xiaohongshu-account-data) | `MIT` |

### 深度分析、研究与开源雷达（8）

| Skill | 用途说明 | 原作者 / 上游仓库 | 协议 |
|---|---|---|---|
| [analysis-report-orchestrator](skills/analysis-report-orchestrator) | 按决策任务选择监测、诊断、比较、预测等报告类型，审计资料、选择模型并检查结论边界。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/analysis-report-orchestrator) | `MIT` |
| [chatlab-analyzer](skills/chatlab-analyzer) | 使用 ChatLab 分析用户已有聊天导出，组织统计、搜索、SQL 和证据报告。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/chatlab-analyzer) | `MIT` |
| [data-lens](skills/data-lens) | 面向智能体的证据型深度分析包，从表格、文本、PDF、图片及混合资料中建立跨来源证据链、统计检验与决策报告。 | [wangge-ai/data-lens](https://github.com/wangge-ai/data-lens) | `Apache-2.0` |
| [full-spectrum-distiller](skills/full-spectrum-distiller) | 按行业、品牌、网站或话题组织来源、竞品、知识地图与机会研究。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/full-spectrum-distiller) | `MIT` |
| [github-radar](skills/github-radar) | 零依赖本地 GitHub 开源仓库发现与选品雷达，支持行业预设检索、多维透明打分、周报卡片与可复用 Skill 候选筛选。 | [wangge-dev/github-radar](https://github.com/wangge-dev/github-radar) | `MIT` |
| [github-repo-dissector](skills/github-repo-dissector) | 拆解 GitHub 仓库的定位、架构、维护状态、使用成本与落地方式。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/github-repo-dissector) | `MIT` |
| [wechat-account-data-review](skills/wechat-account-data-review) | 合并公众号趋势与用户增长导出、文章档案，区分文章指标、每日信号和版式线索。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/wechat-account-data-review) | `MIT` |
| [wechat-group-insight-reports](skills/wechat-group-insight-reports) | 从群聊导出生成匿名洞察工作台、内部需求报告及高频问答，支持原文定位和增量更新。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/wechat-group-insight-reports) | `MIT` |

### 设计、RPA 自动化与 Skill 工程（5）

| Skill | 用途说明 | 原作者 / 上游仓库 | 协议 |
|---|---|---|---|
| [cyz-skill-collector](skills/cyz-skill-collector) | 将外部发现的开源 Skill、本地目录或独立脚本经脱敏扫描与标准化后，一键收录并推送至 CYZ 公开仓或私有仓。 | [sjzdm5735-arch/cyz-skills](https://github.com/sjzdm5735-arch/cyz-skills/tree/main/skills/cyz-skill-collector) | `MIT` |
| [external-skill-adapter](skills/external-skill-adapter) | 把外部 Skill 或提示词包适配到目标 Agent，核对来源、工具、输出和验证边界。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/external-skill-adapter) | `MIT` |
| [feishu-project-weekly-report](skills/feishu-project-weekly-report) | 从群聊、文档和多维表格收集证据，生成周报、跟进表及催办消息草稿。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/feishu-project-weekly-report) | `MIT` |
| [frontend-design-system](skills/frontend-design-system) | 为网页、报告、工作台和多页面产品提供主题优先的设计与视觉验收方法。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/frontend-design-system) | `MIT` |
| [rpa-flow-architect](skills/rpa-flow-architect) | 设计、诊断、改造和验收影刀等 GUI RPA 流程。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/rpa-flow-architect) | `MIT` |

### 视频蒸馏与制作（6）

| Skill | 用途说明 | 原作者 / 上游仓库 | 协议 |
|---|---|---|---|
| [alien-commerce-video-skill](skills/alien-commerce-video-skill) | 【外星人科普带货视频】外星人科普短剧与剧情带货视频导演 Skill：先编剧审稿再锁角色与商品资产，支持万相3.0/可灵/Seedance2.0/Vidu Q3/H3 多模型提示词路由与分段质检合成。 | [dstmg/alien-commerce-video-skill](https://github.com/dstmg/alien-commerce-video-skill) | `MIT` |
| [ecom-video-workflow](skills/ecom-video-workflow) | 从本地视频提取时长与证据索引，形成单条脚本、分镜及营销视频矩阵。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/ecom-video-workflow) | `MIT` |
| [local-video-distill](skills/local-video-distill) | 将本地视频课程或录屏蒸馏为带时间戳的逐字原稿、结构化学习指南与关键证据索引。 | [dstmg/local-video-distill](https://github.com/dstmg/local-video-distill) | `MIT` |
| [manim-hyperframes-video](skills/manim-hyperframes-video) | 用 Manim 处理公式和系统逻辑，用 HyperFrames 组织时间线、字幕及混合素材。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/manim-hyperframes-video) | `MIT` |
| [top10stats-data-video](skills/top10stats-data-video) | 把热点映射到可核验的数据来源与视频形态，清洗数据并制作排行、分镜、封面及 MP4。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/top10stats-data-video) | `MIT` |
| [video-producer-core](skills/video-producer-core) | 组织选题、脚本、分镜、素材、音频与渲染验证，连接不同视频工具。 | [wangge-ai/wangge-skills](https://github.com/wangge-ai/wangge-skills/tree/main/skills/video-producer-core) | `MIT` |

<!-- CATALOG:END -->

机器可读完整索引见 [skills.json](skills.json)，第三方开源项目完整致谢与协议说明见 [NOTICE.md](NOTICE.md)。

---

## 快速安装

克隆本仓库后，按需复制目标 Skill 子目录到本地 Agent 的 Skills 目录（如 `~/.agents/skills`）：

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

## 继续收录新发现的开源 Skill

使用内置的 [`scripts/collect_skill.py`](scripts/collect_skill.py) 收录任何新发现的开源 GitHub 仓库时，会自动校验开源协议、保留原作者 `LICENSE`/`NOTICE`、生成来源归属横幅，并**自动写入 `UPSTREAM_SOURCES.json` 纳入每日上游更新追踪**：

```bash
python3 scripts/collect_skill.py \
  --from-github owner/repo \
  --category "电商数据、推广与店铺运营" \
  --summary "一句话中文功能简介。" \
  --target public \
  --push
```

## 开源许可说明

- 本仓库的目录编排脚本、收录与自动同步工具链（`scripts/`、`skills/cyz-skill-collector`）按根目录 [MIT License](LICENSE) 开源。
- `skills/` 下收录的各第三方项目**著作权归各原作者所有**，分别适用其子目录内的 `LICENSE`（`MIT` 或 `Apache-2.0`）及 `NOTICE` 条款，详见 [NOTICE.md](NOTICE.md)。如任何原作者希望调整收录方式或移除条目，请随时提交 Issue，我们将第一时间响应处理。
