import http, { type IncomingMessage, type Server, type ServerResponse } from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { randomBytes, timingSafeEqual } from 'node:crypto';
import type {
  AiImageCommitRequest,
  AiImageGenerateSlotRequest,
  AiImagePlanRequest,
  AiImagePlanResponse,
  AiImageSlotPlan,
  Asset,
  BrowserConnectionStatus,
  CollectionState,
  ImageProviderSettings,
  McpConfig,
  McpStatus,
  Product,
  Shop,
  Task,
} from '../src/types';
import { normalizePlatform, platformMeta, type PlatformId } from '../src/platforms';
import {
  fields,
  isDouyinProduct,
  isTaobaoProduct,
  missingSkuImages,
  problems,
} from '../src/domain';

const DEFAULT_PORT = 19527;
const PROTOCOL_VERSION = '2025-03-26';
const MAX_BODY_BYTES = 2 * 1024 * 1024;

type StoredMcpConfig = {
  enabled: boolean;
  port: number;
  token: string;
};

export interface McpRuntime {
  version: string;
  templatesDir: string;
  loadConfig: () => StoredMcpConfig | undefined;
  saveConfig: (config: StoredMcpConfig) => void;
  browserConnection: () => Promise<BrowserConnectionStatus>;
  isRunnerActive: () => boolean;
  listShops: () => Shop[];
  listProducts: () => Product[];
  listTasks: () => Task[];
  importPaths: (
    paths: string[],
    autoSave: boolean,
  ) => Promise<{ products: Product[]; warnings: string[]; saved: boolean }>;
  upsertProduct: (input: Record<string, unknown>) => Promise<Product>;
  prepareAndRunDrafts: (input: {
    shopId: string;
    productIds: string[];
  }) => Promise<{ taskIds: string[]; tasks: Task[] }>;
  readShopListings: (input: { shopId: string; refresh: boolean }) => Promise<CollectionState>;
  readShopListingDetail: (input: {
    shopId: string;
    goodsId: string;
    saveToLibrary: boolean;
  }) => Promise<{ product: Product; warnings: string[]; savedToLibrary: boolean }>;
  importShopListingsToLibrary: (input: {
    shopId: string;
    goodsIds: string[];
  }) => Promise<CollectionState>;
  stopTasks: () => Promise<void>;
  aiImage?: {
    getConfig: () => Promise<ImageProviderSettings>;
    importRefPaths: (paths: string[]) => Promise<Asset[]>;
    generateTitles: (input: {
      platforms: PlatformId[];
      productDescription: string;
      currentTitle?: string;
    }) => Promise<{
      titles: Partial<Record<PlatformId, { title: string; shortTitle?: string }>>;
      usedAi: boolean;
    }>;
    planSlots: (input: AiImagePlanRequest) => Promise<AiImagePlanResponse>;
    generateSlot: (
      input: AiImageGenerateSlotRequest,
    ) => Promise<{ asset: Asset; durationMs: number }>;
    generateBatch: (input: {
      providerId?: string;
      platform: PlatformId;
      slots: AiImageSlotPlan[];
      referenceAssetIds?: string[];
      renderText?: boolean;
    }) => Promise<{
      total: number;
      succeeded: number;
      failed: number;
      results: {
        slotId: string;
        group: AiImageSlotPlan['group'];
        role: string;
        ok: boolean;
        durationMs?: number;
        asset?: Asset & { filePath: string };
        error?: string;
      }[];
      commitSlots: { group: AiImageSlotPlan['group']; assetId: string }[];
    }>;
    previewAsset: (assetId: string) => Promise<{
      asset: Asset & { filePath: string };
      mimeType: 'image/jpeg' | 'image/png';
      base64: string;
    }>;
    assetFilePath: (assetId: string) => string;
    commitProduct: (input: AiImageCommitRequest) => { product: Product; issues: string[] };
  };
}

type JsonRpcRequest = {
  jsonrpc?: string;
  id?: string | number | null;
  method?: string;
  params?: Record<string, unknown>;
};

const maskAccount = (account: string) =>
  /^\d{11}$/.test(account) ? `${account.slice(0, 3)}****${account.slice(-4)}` : account;

function productPlatform(product: Product) {
  if (product.templateFormat === 'douyin-v1' || isDouyinProduct(product)) return 'douyin' as const;
  if (product.templateFormat === 'taobao-v1' || isTaobaoProduct(product)) return 'taobao' as const;
  return 'pdd' as const;
}

function summarizeProduct(product: Product) {
  const platform = productPlatform(product);
  const fieldProblems = problems(product, platform);
  const missingSku = missingSkuImages(product, platform);
  return {
    id: product.id,
    code: product.code,
    title: product.title,
    platform,
    platformLabel: platformMeta(platform).label,
    category: product.category,
    brand: product.brand,
    expectedShop: product.expectedShop || '',
    skuCount: Array.isArray(product.skus) ? product.skus.length : 0,
    mainImageCount: Array.isArray(product.main) ? product.main.length : 0,
    detailImageCount: Array.isArray(product.detail) ? product.detail.length : 0,
    complete: fieldProblems.length === 0 && missingSku.length === 0,
    problems: fieldProblems,
    missingSkuImages: missingSku,
    savedAt: product.savedAt || '',
  };
}

function summarizeShop(shop: Shop) {
  const platform = normalizePlatform(shop.platform);
  const meta = platformMeta(platform);
  return {
    id: shop.id,
    name: shop.name,
    platform,
    platformLabel: meta.label,
    account: maskAccount(shop.account),
    boundId: shop.douyinShopId || (shop.mallId ? String(shop.mallId) : ''),
    loginMode: shop.loginMode || 'password',
    enabled: meta.enabled,
    draftPublishing: meta.draftPublishing,
  };
}

function summarizeTask(task: Task) {
  return {
    id: task.id,
    shopId: task.shopId,
    shopName: task.shopName,
    platform: normalizePlatform(task.platform),
    code: task.code,
    title: task.title,
    status: task.status,
    phase: task.phase || '',
    time: task.time,
    startedAt: task.startedAt || '',
    goodsId: task.result?.goodsId || task.goodsId || '',
    resultStatus: task.result?.status || '',
    error: task.error
      ? {
          code: task.error.code,
          message: task.error.message,
          recovery: task.error.recovery || '',
        }
      : null,
  };
}

const TEMPLATE_FILES: Record<
  PlatformId,
  { blank: string; example: string; format: 'v2' | 'taobao-v1' | 'douyin-v1' }
> = {
  pdd: { blank: '商品资料模板.xlsx', example: '商品资料示例.xlsx', format: 'v2' },
  douyin: { blank: '抖店商品资料模板.xlsx', example: '抖店商品资料示例.xlsx', format: 'douyin-v1' },
  taobao: { blank: '淘宝商品资料模板.xlsx', example: '淘宝商品资料示例.xlsx', format: 'taobao-v1' },
};

export const LISTING_SOP_TEXT = [
  '【电商批量上架助手 · 通用 Agent 自动整理与上架操作指南】',
  '本软件通过 MCP 暴露本机资料库与已登录浏览器通道，支持任意外部 Agent 自主完成「读老品摸模板 → 整理零散素材与图片 → 本机自检补漏 → 自动写入店铺草稿箱」全流程。所有操作仅保存至后台草稿箱，绝不直接发布上架，且内置串店 ID 校验。',
  '',
  '【核心铁律：先读店铺已有商品摸清真实模板，再生成资料，严禁盲猜字段！】',
  '面对客户只给「散图文件夹 / 型号清单 / 报价单」而没有标准 Excel 的场景，不同店铺的类目路径、必填/级联属性、运费模板名称、SKU 维度习惯差异极大。Agent 必须按以下顺序执行：',
  '',
  '标准 5 步工作流：',
  '1. 检查通道与店铺：调用 get_workspace_status 确认 browserConnected=true，再调用 list_shops 获取目标店铺的 shopId、platform 和 boundId。',
  '2. 优先读店铺已有商品摸清真实字段模板（最重要）：',
  '   - 先调用 read_shop_listings(shopId) 查看该店铺现有在售商品，挑选 1~2 件与待上新商品「同品类」的在售老品；',
  '   - 调用 read_shop_listing_detail(shopId, goodsId) 读取该老品的完整真实结构（独立隔离通道，不影响桌面采集页），重点提取：',
  '     ① 精确完整类目路径（category，如「汽车/用品/配件/改装 > 汽车零配件 > 照明系统 > 大灯总成」）；',
  '     ② 店铺真实在用的 brand、freight（运费模板名）、shipping（发货承诺）、discount（满件折扣）、services（7天无理由等）；',
  '     ③ 该类目实际使用的 attributes 名称与精确选项值（含父子级联属性如「使用对象=专用 → 适用汽车品牌=现代 → 适用车型=途胜」、文本属性如「3C认证证书编号或自我声明编号」）；',
  '     ④ SKU 维度命名习惯（skus[].options，如 2 维「型号×颜色」或 1 维「型号」）以及是否要求每条 SKU 都配规格图。',
  '   - 仅当目标店铺为全新空白店（无任何在售品）时，再回退调用 list_templates / get_template_spec(platform) 参考平台通用模板。',
  '3. 整理散图/素材并直接入库（无需手拼 Excel）：',
  '   - 扫描用户提供的本地图片目录，按文件名与画面用途自动区分：主图/轮播图（mainImagePaths）、详情图（detailImagePaths）、以及对应各 SKU 的规格图（skus[].imagePath）；',
  '   - 结合第 2 步从老品学到的字段模板，直接调用 upsert_product 一步入库：传入 code、title、category、brand、freight、shipping、reference、discount、services、attributes、skus（含 options 与 imagePath）、mainImagePaths、detailImagePaths。软件会自动校验图片尺寸/格式并写入本机素材库；',
  '   - 若用户本身已有标准 .xlsx 商品表，也可直接调用 import_paths(paths, autoSave=true) 批量导入。',
  '   - 若价格/库存/3C 编号等业务参数用户尚未提供，请向用户确认后再提交，或明确标注为草稿测试价并提醒用户核对。',
  '4. 本机自检补漏：检查 upsert_product / import_paths / list_products 返回的 complete、problems 和 missingSkuImages；若存在缺失项，用 upsert_product 补齐直到 complete=true。',
  '5. 借用通道保存草稿并追踪：调用 save_to_draft(shopId, productIds) 启动自动填写与保存草稿；随后轮询 get_tasks(taskIds) 查看进度。若任务报错（如某类目属性选项名略有差异），按 error.message 用 upsert_product 修正后重新调用 save_to_draft；成功后向用户汇报后台草稿编号 goodsId，由人工最终核对发布。',
  '',
  'AI 生成平台主图与详情图闭环：',
  '- 先调用 ai_image_list_providers 确认已配置的生图渠道（绝不泄露密钥）；如有本地实拍参考图，先调用 ai_image_import_references(paths) 获取 referenceAssetIds。',
  '- 调用 ai_image_plan_slots(platforms, productDescription, mainCount?, detailCount?) 自动识别品类模板并生成各平台合规标题与分镜（也可单独调用 ai_image_generate_titles 生成标题）。',
  '- 优先调用 ai_image_generate_batch(platform, slots, referenceAssetIds?) 一次并发生成整套平台合规图（自动限流并裁切 <3MB，返回 commitSlots 与 filePath）；如需多模态视觉自检，可调用 ai_image_preview_asset(assetId) 查看缩略图，不满意的图位再单独调 ai_image_generate_slot 重绘。',
  '- 调用 ai_image_commit_product(platform, productInfo, slots) 将生成的图片（或外部生成的本地图片经 ai_image_import_references 导入后的 assetId）直接写入商品资料库，再用 upsert_product 补全缺失项后调用 save_to_draft(shopId, [productId]) 完成一键上新。',
].join('\n');

function buildTemplateSpec(platform: PlatformId, templatesDir: string) {
  const meta = platformMeta(platform);
  const files = TEMPLATE_FILES[platform];
  const blankPath = path.join(templatesDir, files.blank);
  const examplePath = path.join(templatesDir, files.example);
  const requiredKeys = new Set(['code', 'title', 'category']);
  const platformFields = fields.map(([key, label]) => ({
    key,
    label,
    required: requiredKeys.has(key),
  }));
  return {
    platform,
    platformLabel: meta.label,
    templateFormat: files.format,
    enabled: meta.enabled,
    draftPublishing: meta.draftPublishing,
    templates: {
      blankWorkbookPath: fs.existsSync(blankPath) ? blankPath : '',
      exampleWorkbookPath: fs.existsSync(examplePath) ? examplePath : '',
    },
    fields: platformFields,
    skuSchema: {
      spec: '规格值（必填，如 205/55R16 91V 或 黑色-XL）',
      group: platform === 'pdd' ? '拼单价/团购价（数字字符串，如 458）' : '销售价（数字字符串）',
      single: platform === 'pdd' ? '单买价（须大于等于拼单价，如 498）' : '可选参考单价',
      stock: '库存数量（正整数字符串，如 100）',
      code: '可选 SKU 商家编码',
    },
    imageRules: {
      main: '主图至少 1 张（建议 3~5 张，800x800 以上方图）',
      detail: '详情图至少 1 张（介绍材质、参数、实拍等）',
      skuImage:
        '多规格建议每个 SKU 关联规格图；可直接通过 upsert_product 的 skus[].imagePath 传入本机图片绝对路径，或随 import_paths 导入',
      folderTip:
        '散图文件夹场景推荐直接用 upsert_product 传入 mainImagePaths / detailImagePaths / skus[].imagePath 免 Excel 一步入库；若已有 Excel 也可通过 import_paths 导入。',
    },
    upsertExample: {
      code: 'DEMO-001',
      title: '示例商品标题 静音耐磨舒适款 现货速发',
      ...(platform === 'douyin' ? { shortTitle: '示例短标题' } : {}),
      category: '乘用车轮胎',
      brand: '无品牌/无注册商标',
      freight: '全国包邮',
      shipping: '48小时发货及揽收',
      reference: '598',
      discount: '9.9',
      services: { sevenDay: '按平台规则', invoice: '否', authenticity: '否' },
      attributes: [{ name: '使用对象', value: '专用' }],
      mainImagePaths: ['C:/path/to/main-1.png'],
      detailImagePaths: ['C:/path/to/detail-1.png'],
      templateFormat: files.format,
      skus: [
        {
          options: [
            { name: '型号', value: '普通' },
            { name: '颜色', value: '左-主驾' },
          ],
          group: '399',
          single: '459',
          stock: '100',
          code: 'DEMO-001-A',
          imagePath: 'C:/path/to/sku-1.png',
        },
      ],
    },
  };
}

const TOOL_DEFINITIONS = [
  {
    name: 'get_listing_guide',
    description:
      '获取通用 Agent 自动上架完整操作指南（SOP）：包含如何发现并分析模板、收集整理商品资料、校验缺漏项、以及调用 MCP 通道自动保存到店铺草稿箱的标准流程。首次接入强烈建议先调用。',
    inputSchema: {
      type: 'object',
      properties: {},
      additionalProperties: false,
    },
  },
  {
    name: 'list_templates',
    description:
      '列出软件内置的所有平台商品上架模板与示例 Excel 文件的本机绝对路径（拼多多/抖店/淘宝），方便 Agent 直接读取分析模板结构或基于模板生成导入表格。',
    inputSchema: {
      type: 'object',
      properties: {},
      additionalProperties: false,
    },
  },
  {
    name: 'get_template_spec',
    description:
      '获取指定平台（pdd/douyin/taobao）的完整商品资料字段规范、必填项、SKU 结构、图片与文件夹整理规则、内置模板路径及 upsert_product JSON 示例。',
    inputSchema: {
      type: 'object',
      properties: {
        platform: {
          type: 'string',
          enum: ['pdd', 'taobao', 'douyin'],
          description: '目标电商平台，默认 pdd',
        },
      },
      additionalProperties: false,
    },
  },
  {
    name: 'get_workspace_status',
    description:
      '获取商品运营台当前状态，包括浏览器插件连接状态、是否正在执行任务、本地商品/店铺/任务数量。执行自动上架前建议先调用此工具确认浏览器已连接。',
    inputSchema: {
      type: 'object',
      properties: {},
      additionalProperties: false,
    },
  },
  {
    name: 'list_shops',
    description:
      '列出已配置的电商店铺（拼多多/抖店/淘宝），包含店铺 ID、平台、后台绑定 ID 与是否支持草稿发布。绝不返回密码或 Cookie。',
    inputSchema: {
      type: 'object',
      properties: {
        platform: {
          type: 'string',
          enum: ['pdd', 'taobao', 'douyin'],
          description: '可选，按平台筛选店铺',
        },
      },
      additionalProperties: false,
    },
  },
  {
    name: 'list_products',
    description:
      '列出本机商品资料库中的商品及校验状态（是否齐全、缺失字段、SKU 数、主图/详情图数）。',
    inputSchema: {
      type: 'object',
      properties: {
        platform: {
          type: 'string',
          enum: ['pdd', 'taobao', 'douyin'],
          description: '可选，按目标平台模板筛选',
        },
        query: {
          type: 'string',
          description: '可选，按商品标题或商品编码模糊搜索',
        },
        onlyReady: {
          type: 'boolean',
          description: '可选，仅返回本机校验已通过的商品',
        },
      },
      additionalProperties: false,
    },
  },
  {
    name: 'get_product',
    description: '获取单个商品的完整资料、SKU 列表与精确校验问题，支持按 productId 或 code 查询。',
    inputSchema: {
      type: 'object',
      properties: {
        productId: { type: 'string', description: '商品 ID' },
        code: { type: 'string', description: '商品编码（与 productId 二选一）' },
      },
      additionalProperties: false,
    },
  },
  {
    name: 'import_paths',
    description:
      '从本机磁盘直接导入一个或多个 .xlsx 商品表，或导入单个包含 Excel 与图片的商品文件夹；默认解析后直接存入资料库。',
    inputSchema: {
      type: 'object',
      properties: {
        paths: {
          type: 'array',
          items: { type: 'string' },
          minItems: 1,
          description: '本地文件或单个文件夹的绝对路径数组',
        },
        autoSave: {
          type: 'boolean',
          description: '是否自动保存到本机商品资料库，默认 true',
        },
      },
      required: ['paths'],
      additionalProperties: false,
    },
  },
  {
    name: 'upsert_product',
    description:
      '新建或更新一条商品资料并保存到本机资料库（按 id 或 code 匹配已有商品并合并字段）。支持直接传入本机图片绝对路径（mainImagePaths / detailImagePaths / skus[].imagePath）、自定义类目属性（attributes）和多维规格（skus[].options），无需手拼 Excel 即可完成散图素材入库；返回更新后的商品摘要与剩余缺失项。',
    inputSchema: {
      type: 'object',
      properties: {
        id: { type: 'string', description: '已有商品 ID（更新时可选）' },
        code: { type: 'string', description: '商品编码（必填，同一资料库内唯一）' },
        title: { type: 'string', description: '商品标题' },
        shortTitle: { type: 'string', description: '抖店短标题（可选）' },
        category: {
          type: 'string',
          description: '商品类目名称或完整类目路径（优先参考同店在售老品）',
        },
        brand: { type: 'string', description: '品牌名称（如 无品牌/无注册商标）' },
        material: { type: 'string', description: '材质（可选）' },
        audience: { type: 'string', description: '适用人群（可选）' },
        foldable: { type: 'string', description: '是否可折叠（可选）' },
        freight: { type: 'string', description: '运费模板名称（优先参考同店在售老品）' },
        shipping: { type: 'string', description: '发货承诺（如 48小时发货及揽收）' },
        reference: { type: 'string', description: '参考价 / 市场价（须高于最高单买价）' },
        discount: { type: 'string', description: '满2件折扣（如 9.9，可选）' },
        expectedShop: { type: 'string', description: '目标店铺名称提示（可选）' },
        services: {
          type: 'object',
          description: '服务承诺（可选）',
          properties: {
            sevenDay: { type: 'string', description: '7天无理由退货：是 / 否 / 按平台规则' },
            invoice: { type: 'string', description: '正品发票：是 / 否' },
            authenticity: { type: 'string', description: '假一赔十：是 / 否' },
          },
        },
        attributes: {
          type: 'array',
          description:
            '自定义类目属性数组（含父子级联属性如 使用对象/适用汽车品牌/适用车型、文本属性如 3C认证证书编号等）',
          items: {
            type: 'object',
            properties: {
              name: { type: 'string', description: '后台精确属性名称' },
              value: { type: 'string', description: '后台精确选项值或文本值（多选可用逗号分隔）' },
            },
            required: ['name', 'value'],
          },
        },
        mainImagePaths: {
          type: 'array',
          items: { type: 'string' },
          description: '本机主图/轮播图绝对路径数组（PNG/JPEG，自动校验并拷入素材库）',
        },
        detailImagePaths: {
          type: 'array',
          items: { type: 'string' },
          description: '本机详情图绝对路径数组（PNG/JPEG，自动校验并拷入素材库）',
        },
        templateFormat: {
          type: 'string',
          enum: ['v2', 'taobao-v1', 'douyin-v1'],
          description: '模板平台标识：pdd 用 v2，淘宝用 taobao-v1，抖店用 douyin-v1',
        },
        skus: {
          type: 'array',
          description: '规格 SKU 数组（支持 1~2 维 options 与本机规格图路径 imagePath）',
          items: {
            type: 'object',
            properties: {
              spec: { type: 'string', description: '规格描述（若传了 options 可留空自动拼接）' },
              options: {
                type: 'array',
                description:
                  '多维规格数组，如 [{name:"型号",value:"普通"},{name:"颜色",value:"左-主驾"}]',
                items: {
                  type: 'object',
                  properties: {
                    name: { type: 'string' },
                    value: { type: 'string' },
                  },
                  required: ['name', 'value'],
                },
              },
              group: { type: 'string', description: '拼单价 / 销售价' },
              single: { type: 'string', description: '单买价（拼多多须 >= 拼单价）' },
              stock: { type: 'string', description: '库存数量' },
              code: { type: 'string', description: 'SKU 编码（可选）' },
              imagePath: {
                type: 'string',
                description: '本机规格图绝对路径（可选，自动校验入库）',
              },
            },
          },
        },
      },
      required: ['code'],
      additionalProperties: true,
    },
  },
  {
    name: 'save_to_draft',
    description:
      '将指定商品通过已连接的浏览器通道自动填写并保存到目标店铺后台「草稿箱」（绝不直接发布上架，内置串店 ID 核对）。返回创建的任务 ID，可配合 get_tasks 轮询进度与草稿商品编号。',
    inputSchema: {
      type: 'object',
      properties: {
        shopId: { type: 'string', description: '目标店铺 ID（从 list_shops 获取）' },
        productIds: {
          type: 'array',
          items: { type: 'string' },
          minItems: 1,
          description: '要保存到草稿箱的商品 ID 列表',
        },
      },
      required: ['shopId', 'productIds'],
      additionalProperties: false,
    },
  },
  {
    name: 'get_tasks',
    description: '查询草稿执行任务列表或指定 taskIds 的实时状态、当前步骤、草稿编号与失败原因。',
    inputSchema: {
      type: 'object',
      properties: {
        taskIds: {
          type: 'array',
          items: { type: 'string' },
          description: '可选，只查询指定的任务 ID',
        },
        limit: {
          type: 'number',
          description: '可选，返回最近多少条记录，默认 20',
        },
      },
      additionalProperties: false,
    },
  },
  {
    name: 'read_shop_listings',
    description:
      '读取指定店铺当前后台的上架/在售商品信息（标题、商品 ID、价格、缩略图、状态）及本机对该店铺的草稿执行记录；支持拼多多、抖店、淘宝。可用于分析竞品/老店上架结构、核对是否已上架或挑选商品入库改款。',
    inputSchema: {
      type: 'object',
      properties: {
        shopId: { type: 'string', description: '目标店铺 ID（从 list_shops 获取）' },
        query: { type: 'string', description: '可选，按商品标题或商品 ID 模糊筛选' },
        limit: {
          type: 'number',
          description: '可选，最多返回多少件在售商品，默认 50，最大 200',
        },
        refresh: {
          type: 'boolean',
          description:
            '是否强制重新从已连接浏览器拉取最新在售列表，默认 true（传 false 可复用刚读取的缓存）',
        },
      },
      required: ['shopId'],
      additionalProperties: false,
    },
  },
  {
    name: 'read_shop_listing_detail',
    description:
      '通过独立隔离的 MCP 通道读取指定店铺单件在售商品的完整详情（完整标题、类目、品牌、全部 SKU 价格与库存、类目属性、主图/详情图数量及缺失项 warnings），支持拼多多、淘宝天猫、抖店；不影响软件桌面采集页。传 saveToLibrary=true 可直接存入本机商品资料库。',
    inputSchema: {
      type: 'object',
      properties: {
        shopId: { type: 'string', description: '目标店铺 ID（从 list_shops 获取）' },
        goodsId: { type: 'string', description: '在售商品 ID（从 read_shop_listings 获取）' },
        saveToLibrary: {
          type: 'boolean',
          description: '是否同时将完整商品资料与图片存入本机商品资料库，默认 false',
        },
      },
      required: ['shopId', 'goodsId'],
      additionalProperties: false,
    },
  },
  {
    name: 'import_shop_listings_to_library',
    description:
      '将指定店铺在售列表中的部分商品（需先调用 read_shop_listings 读取列表）完整拉取并存入本机商品资料库（含标题、SKU、主图、详情图），方便后续修改或跨店存草稿。目前支持拼多多店铺。',
    inputSchema: {
      type: 'object',
      properties: {
        shopId: { type: 'string', description: '来源店铺 ID' },
        goodsIds: {
          type: 'array',
          items: { type: 'string' },
          minItems: 1,
          description: '要拉入资料库的商品 goodsId 列表（一次最多 50 件）',
        },
      },
      required: ['shopId', 'goodsIds'],
      additionalProperties: false,
    },
  },
  {
    name: 'stop_tasks',
    description: '安全暂停/停止当前正在运行的自动保存草稿任务。',
    inputSchema: {
      type: 'object',
      properties: {},
      additionalProperties: false,
    },
  },
  {
    name: 'ai_image_list_providers',
    description:
      '列出本机已配置的 AI 生图平台渠道预设（OpenAI 兼容、Gemini / Nano Banana、火山即梦、阿里云通义万相）、当前激活渠道及是否已保存密钥（绝不返回明文 API Key）。',
    inputSchema: {
      type: 'object',
      properties: {},
      additionalProperties: false,
    },
  },
  {
    name: 'ai_image_import_references',
    description:
      '从本机磁盘导入 1~5 张本地 PNG/JPG 图片到工作台资产库并返回 assetId 列表。既可用作 AI 生图的产品实拍参考图（referenceAssetIds），也可将外部工具生成的成品图导入后直接通过 ai_image_commit_product 绑定到商品主图/详情图。',
    inputSchema: {
      type: 'object',
      properties: {
        paths: {
          type: 'array',
          items: { type: 'string' },
          minItems: 1,
          maxItems: 10,
          description: '本地 PNG/JPEG 图片文件绝对路径数组',
        },
      },
      required: ['paths'],
      additionalProperties: false,
    },
  },
  {
    name: 'ai_image_generate_titles',
    description:
      '根据产品说明为指定的一个或多个电商平台（pdd/taobao/douyin）生成符合平台字数红线（≤60 字节）的商品标题（抖店同步生成 30 字内导购短标题）。',
    inputSchema: {
      type: 'object',
      properties: {
        platforms: {
          type: 'array',
          items: { type: 'string', enum: ['pdd', 'taobao', 'douyin'] },
          minItems: 1,
          description: '目标平台列表，支持一次多选',
        },
        productDescription: {
          type: 'string',
          description: '产品说明、核心卖点、规格或价格等任意文字描述',
        },
        currentTitle: {
          type: 'string',
          description: '可选，参考原标题',
        },
      },
      required: ['platforms', 'productDescription'],
      additionalProperties: false,
    },
  },
  {
    name: 'ai_image_plan_slots',
    description:
      '根据产品说明自动识别电商品类套图模板（通用/家居/3C数码/美妆医药/服饰/食品），一次性为一个或多个平台生成商品标题与结构化主图/详情图分镜方案（支持自定义主图 1~10 张、详情图 0~20 张）。',
    inputSchema: {
      type: 'object',
      properties: {
        platforms: {
          type: 'array',
          items: { type: 'string', enum: ['pdd', 'taobao', 'douyin'] },
          minItems: 1,
          description: '目标平台列表，默认 ["pdd"]',
        },
        productDescription: {
          type: 'string',
          description: '产品说明文字（自动识别品类模板与卖点）',
        },
        templateId: {
          type: 'string',
          enum: ['auto', 'general', 'home', 'electronics', 'beauty_health', 'apparel', 'food'],
          description: '可选，默认 auto 自动识别品类模板',
        },
        style: {
          type: 'string',
          enum: ['ecommerce', 'minimal', 'premium', 'warm', 'whitebg'],
          description: '可选，光影风格，默认 ecommerce',
        },
        renderText: {
          type: 'boolean',
          description: '是否允许画面带中文卖点文字，默认 true',
        },
        mainCount: {
          type: 'number',
          description: '主图张数（1~10），默认 5',
        },
        detailCount: {
          type: 'number',
          description: '详情图张数（0~20），默认 4',
        },
        taobaoExtras: {
          type: 'object',
          properties: {
            threeToFour: { type: 'boolean' },
            whiteBg: { type: 'boolean' },
            usp: { type: 'boolean' },
          },
          description: '淘宝专属图位开关（3:4 竖图 / 纯白底图 / 卖点图）',
        },
        useAiPlanner: {
          type: 'boolean',
          description: '已配置 Agent 文本模型时是否调用其深度润色分镜，默认 true',
        },
      },
      required: ['productDescription'],
      additionalProperties: false,
    },
  },
  {
    name: 'ai_image_generate_slot',
    description:
      '调用本机已配置的 AI 生图渠道生成单张图片，并自动按目标平台规格（1:1 / 3:4、>480px、<3MB）裁切压缩后写入本机资产库，返回 assetId 与尺寸元数据。',
    inputSchema: {
      type: 'object',
      properties: {
        providerId: {
          type: 'string',
          description: '可选，指定生图渠道 ID（默认使用当前激活渠道）',
        },
        platform: {
          type: 'string',
          enum: ['pdd', 'taobao', 'douyin'],
          description: '目标平台',
        },
        slot: {
          type: 'object',
          description:
            '来自 ai_image_plan_slots 的单个图位对象（含 id/group/role/aspectRatio/targetWidth/targetHeight/copyText/prompt）',
          properties: {
            id: { type: 'string' },
            group: { type: 'string', enum: ['main', 'detail', 'threeToFour', 'whiteBg', 'usp'] },
            role: { type: 'string' },
            aspectRatio: { type: 'string', enum: ['1:1', '3:4'] },
            targetWidth: { type: 'number' },
            targetHeight: { type: 'number' },
            copyText: { type: 'string' },
            prompt: { type: 'string' },
            enabled: { type: 'boolean' },
          },
          required: ['id', 'group', 'aspectRatio', 'targetWidth', 'targetHeight', 'prompt'],
        },
        referenceAssetIds: {
          type: 'array',
          items: { type: 'string' },
          description: '可选，产品实拍参考图 assetId 列表（来自 ai_image_import_references）',
        },
        renderText: {
          type: 'boolean',
          description: '是否允许画面带中文卖点文字，默认 true',
        },
      },
      required: ['platform', 'slot'],
      additionalProperties: false,
    },
  },
  {
    name: 'ai_image_generate_batch',
    description:
      '批量并发生成一整套平台合规图片（自动遵循生图渠道并发上限 1~3，单张失败不影响同批其它图位），返回每张图的 assetId、filePath 以及可直接传给 ai_image_commit_product 的 commitSlots 数组。比逐张调用 ai_image_generate_slot 快 2~3 倍且省 token。',
    inputSchema: {
      type: 'object',
      properties: {
        providerId: {
          type: 'string',
          description: '可选，指定生图渠道 ID（默认使用当前激活渠道）',
        },
        platform: {
          type: 'string',
          enum: ['pdd', 'taobao', 'douyin'],
          description: '目标平台',
        },
        slots: {
          type: 'array',
          minItems: 1,
          maxItems: 30,
          description: '来自 ai_image_plan_slots 的图位数组',
          items: {
            type: 'object',
            properties: {
              id: { type: 'string' },
              group: { type: 'string', enum: ['main', 'detail', 'threeToFour', 'whiteBg', 'usp'] },
              role: { type: 'string' },
              aspectRatio: { type: 'string', enum: ['1:1', '3:4'] },
              targetWidth: { type: 'number' },
              targetHeight: { type: 'number' },
              copyText: { type: 'string' },
              prompt: { type: 'string' },
              enabled: { type: 'boolean' },
            },
            required: ['id', 'group', 'aspectRatio', 'targetWidth', 'targetHeight', 'prompt'],
          },
        },
        referenceAssetIds: {
          type: 'array',
          items: { type: 'string' },
          description: '可选，产品实拍参考图 assetId 列表',
        },
        renderText: {
          type: 'boolean',
          description: '是否允许画面带中文卖点文字，默认 true',
        },
      },
      required: ['platform', 'slots'],
      additionalProperties: false,
    },
  },
  {
    name: 'ai_image_preview_asset',
    description:
      '以 MCP 原生图片块（image）返回指定 assetId 的缩略图预览与尺寸信息，方便多模态 Agent 视觉自检生成效果（检查有无文字乱码、产品变形或比例异常），发现瑕疵可直接用 ai_image_generate_slot 重绘该张。',
    inputSchema: {
      type: 'object',
      properties: {
        assetId: {
          type: 'string',
          description:
            '图片资产 ID（来自 ai_image_generate_batch / ai_image_generate_slot / ai_image_import_references）',
        },
      },
      required: ['assetId'],
      additionalProperties: false,
    },
  },
  {
    name: 'ai_image_commit_product',
    description:
      '将生成或导入的平台合规图片（slots: [{group, assetId}]）与商品基础资料一键写入本机商品资料库（新建或更新已有商品），返回标准商品摘要与剩余校验项，可直接衔接 upsert_product 与 save_to_draft 保存草稿。',
    inputSchema: {
      type: 'object',
      properties: {
        platform: {
          type: 'string',
          enum: ['pdd', 'taobao', 'douyin'],
          description: '目标平台',
        },
        existingProductId: {
          type: 'string',
          description: '可选，若要替换/更新已有商品图片则传入该商品 ID',
        },
        replaceExistingImages: {
          type: 'boolean',
          description: '更新已有商品时是否替换原有主图/详情图，默认 true',
        },
        productInfo: {
          type: 'object',
          properties: {
            code: { type: 'string' },
            title: { type: 'string' },
            shortTitle: { type: 'string' },
            category: { type: 'string' },
            brand: { type: 'string' },
            spec: { type: 'string' },
            groupPrice: { type: 'string' },
            singlePrice: { type: 'string' },
            stock: { type: 'string' },
          },
          required: ['title'],
        },
        slots: {
          type: 'array',
          minItems: 1,
          items: {
            type: 'object',
            properties: {
              group: { type: 'string', enum: ['main', 'detail', 'threeToFour', 'whiteBg', 'usp'] },
              assetId: { type: 'string' },
            },
            required: ['group', 'assetId'],
          },
          description: '要写入该商品的图片槽位与 assetId 列表',
        },
      },
      required: ['platform', 'productInfo', 'slots'],
      additionalProperties: false,
    },
  },
];

function generateToken() {
  return `gw_${randomBytes(24).toString('hex')}`;
}

function safeTokenEqual(actual: string, expected: string): boolean {
  const a = Buffer.from(actual, 'utf8');
  const b = Buffer.from(expected, 'utf8');
  if (a.length !== b.length) return false;
  return timingSafeEqual(a, b);
}

function readJsonBody(req: IncomingMessage): Promise<unknown> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    let size = 0;
    req.on('data', (chunk: Buffer) => {
      size += chunk.length;
      if (size > MAX_BODY_BYTES) {
        reject(new Error('请求体超过大小限制'));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => {
      try {
        const text = Buffer.concat(chunks).toString('utf8').trim();
        resolve(text ? JSON.parse(text) : {});
      } catch {
        reject(new Error('无效的 JSON 请求体'));
      }
    });
    req.on('error', reject);
  });
}

function writeJson(res: ServerResponse, status: number, payload: unknown) {
  const body = JSON.stringify(payload);
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(body),
    'Cache-Control': 'no-store',
  });
  res.end(body);
}

export class LocalMcpServer {
  private server: Server | null = null;
  private config: StoredMcpConfig;
  private running = false;
  private lastError = '';

  constructor(private runtime: McpRuntime) {
    const saved = runtime.loadConfig();
    if (
      saved &&
      saved.token &&
      Number.isInteger(saved.port) &&
      saved.port >= 1024 &&
      saved.port <= 65535
    ) {
      this.config = saved;
    } else {
      this.config = {
        enabled: false,
        port: DEFAULT_PORT,
        token: generateToken(),
      };
      runtime.saveConfig(this.config);
    }
  }

  status(): McpStatus {
    return {
      enabled: this.config.enabled,
      running: this.running,
      port: this.config.port,
      url: `http://127.0.0.1:${this.config.port}/mcp`,
      token: this.config.token,
      toolCount: TOOL_DEFINITIONS.length,
      error: this.lastError || undefined,
    };
  }

  async init(): Promise<McpStatus> {
    if (this.config.enabled) {
      await this.start();
    }
    return this.status();
  }

  async update(patch: Partial<McpConfig> & { rotateToken?: boolean }): Promise<McpStatus> {
    const nextPort =
      typeof patch.port === 'number' &&
      Number.isInteger(patch.port) &&
      patch.port >= 1024 &&
      patch.port <= 65535
        ? patch.port
        : this.config.port;
    const nextEnabled = typeof patch.enabled === 'boolean' ? patch.enabled : this.config.enabled;
    const nextToken = patch.rotateToken ? generateToken() : this.config.token;
    const portChanged = nextPort !== this.config.port;
    this.config = { enabled: nextEnabled, port: nextPort, token: nextToken };
    this.runtime.saveConfig(this.config);

    if (!nextEnabled) {
      await this.stop();
    } else if (!this.running || portChanged) {
      await this.stop();
      await this.start();
    }
    return this.status();
  }

  async start(): Promise<void> {
    if (this.running && this.server) return;
    this.lastError = '';
    const srv = http.createServer((req, res) => {
      void this.handleRequest(req, res);
    });
    try {
      await new Promise<void>((resolve, reject) => {
        srv.once('error', reject);
        srv.listen(this.config.port, '127.0.0.1', () => {
          srv.removeListener('error', reject);
          resolve();
        });
      });
      this.server = srv;
      this.running = true;
    } catch (error) {
      this.running = false;
      this.server = null;
      const code = (error as NodeJS.ErrnoException)?.code;
      this.lastError =
        code === 'EADDRINUSE'
          ? `端口 ${this.config.port} 已被占用，请更换其他端口`
          : error instanceof Error
            ? error.message
            : '本地 MCP 服务启动失败';
    }
  }

  async stop(): Promise<void> {
    if (!this.server) {
      this.running = false;
      return;
    }
    const srv = this.server;
    this.server = null;
    this.running = false;
    await new Promise<void>((resolve) => srv.close(() => resolve()));
  }

  private isAllowedHost(req: IncomingMessage): boolean {
    const host = String(req.headers.host || '')
      .trim()
      .toLowerCase();
    if (!host) return false;
    return (
      host === `127.0.0.1:${this.config.port}` ||
      host === `localhost:${this.config.port}` ||
      host === `[::1]:${this.config.port}`
    );
  }

  private isAuthorized(req: IncomingMessage): boolean {
    const auth = String(req.headers.authorization || '').trim();
    if (!auth.startsWith('Bearer ')) return false;
    return safeTokenEqual(auth.slice(7).trim(), this.config.token);
  }

  private async handleRequest(req: IncomingMessage, res: ServerResponse) {
    if (!this.isAllowedHost(req)) {
      writeJson(res, 403, { error: 'Forbidden Host' });
      return;
    }

    const urlPath = (req.url || '/').split('?')[0];

    if (req.method === 'GET' && urlPath === '/health') {
      writeJson(res, 200, {
        ok: true,
        service: 'goods-workspace-mcp',
        version: this.runtime.version,
        tools: TOOL_DEFINITIONS.length,
      });
      return;
    }

    if (urlPath !== '/mcp') {
      writeJson(res, 404, { error: 'Not Found' });
      return;
    }

    if (!this.isAuthorized(req)) {
      writeJson(res, 401, {
        jsonrpc: '2.0',
        error: { code: -32001, message: '未授权：请提供正确的 Bearer Token' },
      });
      return;
    }

    if (req.method === 'DELETE') {
      res.writeHead(204);
      res.end();
      return;
    }

    if (req.method === 'GET') {
      writeJson(res, 405, { error: '请使用 POST /mcp 发送 JSON-RPC 请求' });
      return;
    }

    if (req.method !== 'POST') {
      writeJson(res, 405, { error: 'Method Not Allowed' });
      return;
    }

    let body: JsonRpcRequest;
    try {
      body = (await readJsonBody(req)) as JsonRpcRequest;
    } catch (error) {
      writeJson(res, 400, {
        jsonrpc: '2.0',
        id: null,
        error: {
          code: -32700,
          message: error instanceof Error ? error.message : 'JSON 解析失败',
        },
      });
      return;
    }

    const id = body.id ?? null;
    const method = body.method || '';

    if (method === 'notifications/initialized' || method.startsWith('notifications/')) {
      res.writeHead(202);
      res.end();
      return;
    }

    try {
      if (method === 'initialize') {
        const clientVersion =
          typeof body.params?.protocolVersion === 'string'
            ? body.params.protocolVersion
            : PROTOCOL_VERSION;
        writeJson(res, 200, {
          jsonrpc: '2.0',
          id,
          result: {
            protocolVersion: clientVersion,
            capabilities: { tools: {}, prompts: {} },
            serverInfo: {
              name: 'goods-workspace',
              version: this.runtime.version,
            },
            instructions: LISTING_SOP_TEXT,
          },
        });
        return;
      }

      if (method === 'ping') {
        writeJson(res, 200, { jsonrpc: '2.0', id, result: {} });
        return;
      }

      if (method === 'prompts/list') {
        writeJson(res, 200, {
          jsonrpc: '2.0',
          id,
          result: {
            prompts: [
              {
                name: 'auto_listing_workflow',
                description:
                  '通用电商自动上架工作流：分析平台模板、收集整理商品资料、本机校验并借用 MCP 通道自动保存至店铺草稿箱。',
                arguments: [
                  {
                    name: 'platform',
                    description: '目标平台（pdd / douyin / taobao），可选',
                    required: false,
                  },
                ],
              },
            ],
          },
        });
        return;
      }

      if (method === 'prompts/get') {
        const promptName = typeof body.params?.name === 'string' ? body.params.name : '';
        if (promptName !== 'auto_listing_workflow') {
          writeJson(res, 200, {
            jsonrpc: '2.0',
            id,
            error: { code: -32602, message: `未知 Prompt：${promptName}` },
          });
          return;
        }
        const rawPlatform = (body.params?.arguments as Record<string, unknown> | undefined)
          ?.platform;
        const platformHint =
          typeof rawPlatform === 'string' && rawPlatform.trim()
            ? `\n\n本次优先面向平台：${normalizePlatform(rawPlatform)}，请先调用 get_template_spec(platform="${normalizePlatform(rawPlatform)}") 获取该平台规范。`
            : '';
        writeJson(res, 200, {
          jsonrpc: '2.0',
          id,
          result: {
            description: '通用电商自动上架工作流指南',
            messages: [
              {
                role: 'user',
                content: {
                  type: 'text',
                  text: `${LISTING_SOP_TEXT}${platformHint}`,
                },
              },
            ],
          },
        });
        return;
      }

      if (method === 'tools/list') {
        writeJson(res, 200, {
          jsonrpc: '2.0',
          id,
          result: { tools: TOOL_DEFINITIONS },
        });
        return;
      }

      if (method === 'tools/call') {
        const toolName = typeof body.params?.name === 'string' ? body.params.name : '';
        const args =
          body.params?.arguments && typeof body.params.arguments === 'object'
            ? (body.params.arguments as Record<string, unknown>)
            : {};
        try {
          const data = await this.callTool(toolName, args);
          if (
            data &&
            typeof data === 'object' &&
            '__mcpContent' in data &&
            Array.isArray((data as { __mcpContent?: unknown }).__mcpContent)
          ) {
            const multi = data as {
              __mcpContent: unknown[];
              __structured?: Record<string, unknown>;
            };
            writeJson(res, 200, {
              jsonrpc: '2.0',
              id,
              result: {
                content: multi.__mcpContent,
                ...(multi.__structured ? { structuredContent: multi.__structured } : {}),
              },
            });
          } else {
            writeJson(res, 200, {
              jsonrpc: '2.0',
              id,
              result: {
                content: [{ type: 'text', text: JSON.stringify(data, null, 2) }],
                structuredContent: data,
              },
            });
          }
        } catch (error) {
          const message = error instanceof Error ? error.message : String(error);
          writeJson(res, 200, {
            jsonrpc: '2.0',
            id,
            result: {
              isError: true,
              content: [{ type: 'text', text: message }],
            },
          });
        }
        return;
      }

      writeJson(res, 200, {
        jsonrpc: '2.0',
        id,
        error: { code: -32601, message: `不支持的 MCP 方法：${method}` },
      });
    } catch (error) {
      writeJson(res, 500, {
        jsonrpc: '2.0',
        id,
        error: {
          code: -32603,
          message: error instanceof Error ? error.message : '内部错误',
        },
      });
    }
  }

  private async callTool(
    name: string,
    args: Record<string, unknown>,
  ): Promise<Record<string, unknown>> {
    switch (name) {
      case 'get_listing_guide': {
        return {
          guide: LISTING_SOP_TEXT,
          templatesDir: this.runtime.templatesDir,
          safetyRules: [
            '仅保存至店铺后台草稿箱，绝不直接发布上架',
            '必须显式指定 shopId，并由软件执行串店 ID 核对',
            '凭据与 Cookie 由桌面端与浏览器扩展托管，绝不外泄',
          ],
          recommendedSequence: [
            'get_workspace_status',
            'list_shops',
            'list_templates',
            'get_template_spec',
            'import_paths / upsert_product',
            'save_to_draft',
            'get_tasks',
          ],
        };
      }

      case 'list_templates': {
        const platforms: PlatformId[] = ['pdd', 'douyin', 'taobao'];
        const templates = platforms.map((platform) => {
          const meta = platformMeta(platform);
          const files = TEMPLATE_FILES[platform];
          const blankPath = path.join(this.runtime.templatesDir, files.blank);
          const examplePath = path.join(this.runtime.templatesDir, files.example);
          return {
            platform,
            platformLabel: meta.label,
            templateFormat: files.format,
            enabled: meta.enabled,
            draftPublishing: meta.draftPublishing,
            blankWorkbookPath: fs.existsSync(blankPath) ? blankPath : '',
            exampleWorkbookPath: fs.existsSync(examplePath) ? examplePath : '',
          };
        });
        const extraFiles = fs.existsSync(this.runtime.templatesDir)
          ? fs
              .readdirSync(this.runtime.templatesDir)
              .filter((f) => f.toLowerCase().endsWith('.xlsx'))
              .map((f) => path.join(this.runtime.templatesDir, f))
          : [];
        return {
          templatesDir: this.runtime.templatesDir,
          templates,
          allWorkbookPaths: extraFiles,
        };
      }

      case 'get_template_spec': {
        const platform = normalizePlatform(args.platform);
        return buildTemplateSpec(platform, this.runtime.templatesDir);
      }

      case 'get_workspace_status': {
        const browser = await this.runtime.browserConnection();
        const products = this.runtime.listProducts();
        const shops = this.runtime.listShops();
        const tasks = this.runtime.listTasks();
        return {
          version: this.runtime.version,
          browserConnected: browser.state === 'ready',
          browserState: browser.state,
          browserMessage: browser.message,
          runnerActive: this.runtime.isRunnerActive(),
          counts: {
            products: products.length,
            shops: shops.length,
            tasks: tasks.length,
          },
        };
      }

      case 'list_shops': {
        const filterPlatform =
          typeof args.platform === 'string' ? normalizePlatform(args.platform) : null;
        const shops = this.runtime
          .listShops()
          .map(summarizeShop)
          .filter((shop) => (!filterPlatform ? true : shop.platform === filterPlatform));
        return { shops, total: shops.length };
      }

      case 'list_products': {
        const filterPlatform =
          typeof args.platform === 'string' ? normalizePlatform(args.platform) : null;
        const query = typeof args.query === 'string' ? args.query.trim().toLowerCase() : '';
        const onlyReady = args.onlyReady === true;
        const products = this.runtime
          .listProducts()
          .map(summarizeProduct)
          .filter((item) => {
            if (filterPlatform && item.platform !== filterPlatform) return false;
            if (onlyReady && !item.complete) return false;
            if (
              query &&
              !item.title.toLowerCase().includes(query) &&
              !item.code.toLowerCase().includes(query)
            ) {
              return false;
            }
            return true;
          });
        return { products, total: products.length };
      }

      case 'get_product': {
        const id = typeof args.productId === 'string' ? args.productId.trim() : '';
        const code = typeof args.code === 'string' ? args.code.trim() : '';
        if (!id && !code) throw new Error('请提供 productId 或 code');
        const found = this.runtime
          .listProducts()
          .find((item) => (id ? item.id === id : item.code === code));
        if (!found) throw new Error('未找到对应的商品资料');
        return {
          summary: summarizeProduct(found),
          product: found,
        };
      }

      case 'import_paths': {
        const raw = Array.isArray(args.paths)
          ? args.paths.filter((p): p is string => typeof p === 'string' && p.trim() !== '')
          : [];
        if (!raw.length) throw new Error('请至少提供一个本地文件路径或文件夹路径');
        const autoSave = args.autoSave !== false;
        const result = await this.runtime.importPaths(raw, autoSave);
        return {
          saved: result.saved,
          count: result.products.length,
          warnings: result.warnings,
          products: result.products.map(summarizeProduct),
        };
      }

      case 'upsert_product': {
        const saved = await this.runtime.upsertProduct(args);
        return {
          saved: true,
          summary: summarizeProduct(saved),
        };
      }

      case 'save_to_draft': {
        const shopId = typeof args.shopId === 'string' ? args.shopId.trim() : '';
        const productIds = Array.isArray(args.productIds)
          ? args.productIds.filter((id): id is string => typeof id === 'string' && id.trim() !== '')
          : [];
        if (!shopId) throw new Error('请提供目标 shopId');
        if (!productIds.length) throw new Error('请提供至少一个 productIds');
        const result = await this.runtime.prepareAndRunDrafts({ shopId, productIds });
        return {
          started: true,
          taskIds: result.taskIds,
          tasks: result.tasks.map(summarizeTask),
        };
      }

      case 'get_tasks': {
        const filterIds = Array.isArray(args.taskIds)
          ? new Set(args.taskIds.filter((id): id is string => typeof id === 'string'))
          : null;
        const limit =
          typeof args.limit === 'number' && args.limit > 0
            ? Math.min(100, Math.floor(args.limit))
            : 20;
        let tasks = this.runtime.listTasks();
        if (filterIds && filterIds.size > 0) {
          tasks = tasks.filter((t) => filterIds.has(t.id));
        } else {
          tasks = tasks.slice(0, limit);
        }
        return {
          runnerActive: this.runtime.isRunnerActive(),
          tasks: tasks.map(summarizeTask),
        };
      }

      case 'read_shop_listings': {
        const shopId = typeof args.shopId === 'string' ? args.shopId.trim() : '';
        if (!shopId) throw new Error('请提供目标 shopId');
        const shop = this.runtime.listShops().find((s) => s.id === shopId);
        if (!shop) throw new Error(`未找到目标店铺：${shopId}`);
        const refresh = args.refresh !== false;
        const query = typeof args.query === 'string' ? args.query.trim().toLowerCase() : '';
        const limit =
          typeof args.limit === 'number' && args.limit > 0
            ? Math.min(200, Math.floor(args.limit))
            : 50;
        const state = await this.runtime.readShopListings({ shopId, refresh });
        const allGoods = Array.isArray(state.goods) ? state.goods : [];
        const filtered = query
          ? allGoods.filter(
              (g) =>
                String(g.title || '')
                  .toLowerCase()
                  .includes(query) ||
                String(g.goodsId || '')
                  .toLowerCase()
                  .includes(query),
            )
          : allGoods;
        const localDraftHistory = this.runtime
          .listTasks()
          .filter((t) => t.shopId === shopId)
          .slice(0, 20)
          .map(summarizeTask);
        return {
          shop: summarizeShop(shop),
          status: state.status,
          message: state.message || '',
          completeList: state.completeList,
          totalOnline: allGoods.length,
          matchedCount: filtered.length,
          returnedCount: Math.min(filtered.length, limit),
          goods: filtered.slice(0, limit).map((g) => ({
            goodsId: g.goodsId,
            title: g.title,
            price: g.price || '',
            thumbnail: g.thumbnail || '',
            status: g.status || 'listed',
            message: g.message || '',
          })),
          localDraftHistory,
          hint: '列表接口仅包含基础摘要（标题/价格/商品ID）；如需某件商品的完整 SKU、类目、品牌、类目属性与图片，请调用 read_shop_listing_detail(shopId, goodsId)。',
        };
      }

      case 'read_shop_listing_detail': {
        const shopId = typeof args.shopId === 'string' ? args.shopId.trim() : '';
        const goodsId = typeof args.goodsId === 'string' ? args.goodsId.trim() : '';
        if (!shopId) throw new Error('请提供目标 shopId');
        if (!goodsId) throw new Error('请提供目标 goodsId');
        const saveToLibrary = args.saveToLibrary === true;
        const { product, warnings, savedToLibrary } = await this.runtime.readShopListingDetail({
          shopId,
          goodsId,
          saveToLibrary,
        });
        return {
          savedToLibrary,
          warnings,
          summary: summarizeProduct(product),
          product: {
            id: product.id,
            code: product.code,
            outerId: product.outerId || '',
            title: product.title,
            shortTitle: product.shortTitle || '',
            category: product.category,
            brand: product.brand,
            freight: product.freight,
            shipping: product.shipping,
            reference: product.reference,
            templateFormat: product.templateFormat || '',
            attributes: product.attributes || [],
            skus: product.skus || [],
            mainImages: product.main || [],
            detailImages: product.detail || [],
            taobao: product.taobao || null,
          },
        };
      }

      case 'import_shop_listings_to_library': {
        const shopId = typeof args.shopId === 'string' ? args.shopId.trim() : '';
        const goodsIds = Array.isArray(args.goodsIds)
          ? args.goodsIds.filter((id): id is string => typeof id === 'string' && id.trim() !== '')
          : [];
        if (!shopId) throw new Error('请提供来源 shopId');
        if (!goodsIds.length || goodsIds.length > 50) {
          throw new Error('请提供 1 至 50 个有效的 goodsIds');
        }
        const state = await this.runtime.importShopListingsToLibrary({ shopId, goodsIds });
        const idSet = new Set(goodsIds);
        const importedProducts = this.runtime
          .listProducts()
          .filter(
            (p) => p.collectionSource?.shopId === shopId && idSet.has(p.collectionSource.goodsId),
          )
          .map(summarizeProduct);
        return {
          status: state.status,
          message: state.message || '',
          completed: state.completed,
          total: state.total,
          importedCount: importedProducts.length,
          products: importedProducts,
        };
      }

      case 'stop_tasks': {
        await this.runtime.stopTasks();
        return { stopped: true, runnerActive: this.runtime.isRunnerActive() };
      }

      case 'ai_image_list_providers': {
        if (!this.runtime.aiImage) throw new Error('当前版本未启用 AI 生图模块');
        const settings = await this.runtime.aiImage.getConfig();
        return {
          activeId: settings.activeId,
          presets: settings.presets.map((p) => ({
            id: p.id,
            name: p.name,
            protocol: p.protocol,
            baseUrl: p.baseUrl,
            model: p.model,
            concurrency: p.concurrency,
            keySaved: p.keySaved,
            isActive: p.id === settings.activeId,
          })),
        };
      }

      case 'ai_image_import_references': {
        if (!this.runtime.aiImage) throw new Error('当前版本未启用 AI 生图模块');
        const paths = Array.isArray(args.paths)
          ? args.paths.filter((p): p is string => typeof p === 'string' && p.trim() !== '')
          : [];
        if (!paths.length) throw new Error('请至少提供 1 个本地图片文件路径');
        const assets = await this.runtime.aiImage.importRefPaths(paths);
        return {
          count: assets.length,
          assets: assets.map((a) => ({
            id: a.id,
            name: a.name,
            width: a.width,
            height: a.height,
            bytes: a.bytes,
            format: a.format,
            filePath: this.runtime.aiImage!.assetFilePath(a.id),
          })),
        };
      }

      case 'ai_image_generate_titles': {
        if (!this.runtime.aiImage) throw new Error('当前版本未启用 AI 生图模块');
        const platforms = Array.isArray(args.platforms)
          ? args.platforms.map((p) => normalizePlatform(p))
          : (['pdd'] as PlatformId[]);
        const productDescription =
          typeof args.productDescription === 'string' ? args.productDescription.trim() : '';
        if (!productDescription) throw new Error('请提供 productDescription 产品说明');
        return this.runtime.aiImage.generateTitles({
          platforms,
          productDescription,
          currentTitle: typeof args.currentTitle === 'string' ? args.currentTitle : undefined,
        });
      }

      case 'ai_image_plan_slots': {
        if (!this.runtime.aiImage) throw new Error('当前版本未启用 AI 生图模块');
        const platforms = Array.isArray(args.platforms)
          ? args.platforms.map((p) => normalizePlatform(p))
          : (['pdd'] as PlatformId[]);
        const productDescription =
          typeof args.productDescription === 'string' ? args.productDescription.trim() : '';
        if (!productDescription) throw new Error('请提供 productDescription 产品说明');
        return this.runtime.aiImage.planSlots({
          platforms,
          productDescription,
          templateId:
            typeof args.templateId === 'string'
              ? (args.templateId as AiImagePlanRequest['templateId'])
              : 'auto',
          style:
            typeof args.style === 'string'
              ? (args.style as AiImagePlanRequest['style'])
              : 'ecommerce',
          renderText: args.renderText !== false,
          mainCount: typeof args.mainCount === 'number' ? args.mainCount : 5,
          detailCount: typeof args.detailCount === 'number' ? args.detailCount : 4,
          taobaoExtras:
            args.taobaoExtras && typeof args.taobaoExtras === 'object'
              ? (args.taobaoExtras as AiImagePlanRequest['taobaoExtras'])
              : undefined,
          useAiPlanner: args.useAiPlanner !== false,
        });
      }

      case 'ai_image_generate_slot': {
        if (!this.runtime.aiImage) throw new Error('当前版本未启用 AI 生图模块');
        const platform = normalizePlatform(args.platform);
        const rawSlot = args.slot as Partial<AiImageSlotPlan> | undefined;
        if (!rawSlot || typeof rawSlot !== 'object' || !rawSlot.id || !rawSlot.prompt) {
          throw new Error('请提供完整的 slot 分镜参数');
        }
        const slot: AiImageSlotPlan = {
          id: String(rawSlot.id),
          group: (rawSlot.group || 'main') as AiImageSlotPlan['group'],
          role: String(rawSlot.role || rawSlot.id),
          aspectRatio: rawSlot.aspectRatio === '3:4' ? '3:4' : '1:1',
          targetWidth: Number(rawSlot.targetWidth) || 800,
          targetHeight: Number(rawSlot.targetHeight) || 800,
          copyText: typeof rawSlot.copyText === 'string' ? rawSlot.copyText : '',
          prompt: String(rawSlot.prompt),
          enabled: rawSlot.enabled !== false,
        };
        const referenceAssetIds = Array.isArray(args.referenceAssetIds)
          ? args.referenceAssetIds.filter(
              (id): id is string => typeof id === 'string' && !!id.trim(),
            )
          : [];
        const res = await this.runtime.aiImage.generateSlot({
          providerId: typeof args.providerId === 'string' ? args.providerId : undefined,
          platform,
          slot,
          referenceAssetIds,
          renderText: args.renderText !== false,
        });
        return {
          durationMs: res.durationMs,
          asset: {
            id: res.asset.id,
            name: res.asset.name,
            width: res.asset.width,
            height: res.asset.height,
            bytes: res.asset.bytes,
            format: res.asset.format,
            filePath: this.runtime.aiImage.assetFilePath(res.asset.id),
          },
        };
      }

      case 'ai_image_generate_batch': {
        if (!this.runtime.aiImage) throw new Error('当前版本未启用 AI 生图模块');
        const platform = normalizePlatform(args.platform);
        const rawSlots = Array.isArray(args.slots) ? args.slots : [];
        const slots: AiImageSlotPlan[] = rawSlots
          .filter((s): s is Record<string, unknown> => Boolean(s && typeof s === 'object'))
          .map((rawSlot, idx) => ({
            id: String(rawSlot.id || `slot_${idx + 1}`),
            group: (rawSlot.group || 'main') as AiImageSlotPlan['group'],
            role: String(rawSlot.role || rawSlot.id || `图位 ${idx + 1}`),
            aspectRatio: (rawSlot.aspectRatio === '3:4' ? '3:4' : '1:1') as '1:1' | '3:4',
            targetWidth: Number(rawSlot.targetWidth) || 800,
            targetHeight: Number(rawSlot.targetHeight) || 800,
            copyText: typeof rawSlot.copyText === 'string' ? rawSlot.copyText : '',
            prompt: String(rawSlot.prompt || ''),
            enabled: rawSlot.enabled !== false,
          }))
          .filter((s) => s.prompt.trim().length > 0);
        if (!slots.length) throw new Error('请至少提供 1 个包含 prompt 的图位');
        const referenceAssetIds = Array.isArray(args.referenceAssetIds)
          ? args.referenceAssetIds.filter(
              (id): id is string => typeof id === 'string' && !!id.trim(),
            )
          : [];
        return this.runtime.aiImage.generateBatch({
          providerId: typeof args.providerId === 'string' ? args.providerId : undefined,
          platform,
          slots,
          referenceAssetIds,
          renderText: args.renderText !== false,
        });
      }

      case 'ai_image_preview_asset': {
        if (!this.runtime.aiImage) throw new Error('当前版本未启用 AI 生图模块');
        const assetId = typeof args.assetId === 'string' ? args.assetId.trim() : '';
        if (!assetId) throw new Error('请提供 assetId');
        const preview = await this.runtime.aiImage.previewAsset(assetId);
        const meta = {
          id: preview.asset.id,
          name: preview.asset.name,
          width: preview.asset.width,
          height: preview.asset.height,
          bytes: preview.asset.bytes,
          format: preview.asset.format,
          filePath: preview.asset.filePath,
        };
        return {
          __mcpContent: [
            { type: 'text', text: JSON.stringify(meta, null, 2) },
            { type: 'image', data: preview.base64, mimeType: preview.mimeType },
          ],
          __structured: meta,
        };
      }

      case 'ai_image_commit_product': {
        if (!this.runtime.aiImage) throw new Error('当前版本未启用 AI 生图模块');
        const platform = normalizePlatform(args.platform);
        const rawInfo = args.productInfo as Record<string, unknown> | undefined;
        if (!rawInfo || typeof rawInfo !== 'object' || typeof rawInfo.title !== 'string') {
          throw new Error('请提供 productInfo.title');
        }
        const rawSlots = Array.isArray(args.slots) ? args.slots : [];
        const slots = rawSlots
          .filter((s): s is { group: AiImageSlotPlan['group']; assetId: string } =>
            Boolean(
              s &&
              typeof s === 'object' &&
              typeof (s as Record<string, unknown>).group === 'string' &&
              typeof (s as Record<string, unknown>).assetId === 'string',
            ),
          )
          .map((s) => ({ group: s.group, assetId: s.assetId }));
        if (!slots.length) throw new Error('请至少提供 1 个有效的 slots 图片项');
        const res = this.runtime.aiImage.commitProduct({
          platform,
          existingProductId:
            typeof args.existingProductId === 'string' ? args.existingProductId : undefined,
          replaceExistingImages: args.replaceExistingImages !== false,
          productInfo: {
            code: typeof rawInfo.code === 'string' ? rawInfo.code : undefined,
            title: rawInfo.title,
            shortTitle: typeof rawInfo.shortTitle === 'string' ? rawInfo.shortTitle : undefined,
            category: typeof rawInfo.category === 'string' ? rawInfo.category : undefined,
            brand: typeof rawInfo.brand === 'string' ? rawInfo.brand : undefined,
            spec: typeof rawInfo.spec === 'string' ? rawInfo.spec : undefined,
            groupPrice: typeof rawInfo.groupPrice === 'string' ? rawInfo.groupPrice : undefined,
            singlePrice: typeof rawInfo.singlePrice === 'string' ? rawInfo.singlePrice : undefined,
            stock: typeof rawInfo.stock === 'string' ? rawInfo.stock : undefined,
          },
          slots,
        });
        return {
          saved: true,
          summary: summarizeProduct(res.product),
          issues: res.issues,
        };
      }

      default:
        throw new Error(`未知工具：${name}`);
    }
  }
}
