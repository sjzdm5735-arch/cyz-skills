import type {
  AiImagePlanRequest,
  AiImagePlanResponse,
  AiImagePlatformPlan,
  AiImageResolvedTemplateId,
  AiImageSlotPlan,
  AiImageStyleId,
} from '../src/types';
import { detectAiImageTemplate } from '../src/ai-image-template';
import type { PlatformId } from '../src/platforms';
import type { ModelMessage, ModelReply } from './model-client';

export const PLATFORM_IMAGE_SPECS: Record<
  PlatformId,
  {
    label: string;
    note: string;
    visualDna: string;
    mainWidth: number;
    mainHeight: number;
    detailWidth: number;
    detailHeight: number;
  }
> = {
  pdd: {
    label: '拼多多',
    note: '主图 1:1（800×800）或 3:4（900×1200），>480px 且 <3MB；详情图宽 750px。',
    visualDna:
      '拼多多高点击爆款风格：主体占比约 65%~70%，手机小屏一眼看清；顺光明亮、色彩饱满、视觉冲击强、直白突出性价比与核心利益点',
    mainWidth: 800,
    mainHeight: 800,
    detailWidth: 750,
    detailHeight: 1000,
  },
  taobao: {
    label: '淘宝/天猫',
    note: '主图严格 1:1（800×800，<3MB）；可选 3:4 竖图与纯白底图；详情图宽 790px。',
    visualDna:
      '淘宝天猫旗舰商业棚拍风格：左侧 45° 柔光箱主光 + 右侧补光，材质边缘锐利、背景高级干净无牛皮癣，上方预留约 25% 留白便于突出卖点',
    mainWidth: 800,
    mainHeight: 800,
    detailWidth: 790,
    detailHeight: 1054,
  },
  douyin: {
    label: '抖店',
    note: '主图 1:1（800×800）或 3:4（900×1200），>480px 且 <3MB；详情图宽 750px。',
    visualDna:
      '抖音信息流种草 Lifestyle 风格：50mm 大光圈自然光实景氛围，弱化硬广棚拍感、强调真实使用代入感与防划走视觉焦点',
    mainWidth: 800,
    mainHeight: 800,
    detailWidth: 750,
    detailHeight: 1000,
  },
};

const STYLE_LABELS: Record<AiImageStyleId, string> = {
  ecommerce: '商业爆款棚拍光影，通透干净、主体清晰锐利',
  minimal: '极简留白商业棚拍，高级浅灰/奶白无缝背景、柔和漫反射光',
  premium: '高端暗调科技棚拍，深色渐变背景 + 边缘轮廓光（Rim Light）突出质感',
  warm: '暖调生活方式实景，自然窗光斜射 + 原木/亚麻温馨氛围',
  whitebg: '纯白底电商标准图（#FFFFFF 无缝纯白底，无多余杂物）',
};

type TemplatePreset = {
  id: AiImageResolvedTemplateId;
  label: string;
  sceneEnv: string;
  props: string;
  lighting: string;
  macroFocus: string;
  detailAngle: string;
};

export const AI_IMAGE_TEMPLATES: Record<AiImageResolvedTemplateId, TemplatePreset> = {
  general: {
    id: 'general',
    label: '通用爆款套图（默认）',
    sceneEnv: '干净现代商业摄影台面与柔和渐变背景',
    props: '极简几何展台与贴合品类的轻量辅助道具',
    lighting: '专业影棚 45° 柔光箱主光 + 轮廓补光，8K 商业广告摄影质感',
    macroFocus: '表面材质纹理、边缘工艺与结构细节微距特写',
    detailAngle: '痛点对比 → 核心卖点拆解 → 真实使用场景 → 材质工艺 → 参数规格与保障',
  },
  home: {
    id: 'home',
    label: '家居日用 / 百货厨具',
    sceneEnv: '阳光洒入的现代北欧/原木风居家桌面、厨房或客厅台面',
    props: '柔和绿植阴影、浅色石纹/实木台面与干净日常器皿',
    lighting: '柔和自然窗光 + 浅景深背景虚化，温馨洁净且有生活气息',
    macroFocus: '环保厚实材质、顺滑边角倒角、防滑/密封结构微距特写',
    detailAngle:
      '居家收纳/清洁痛点 → 核心功能演示 → 客厅/厨房多场景 → 厚实材质特写 → 尺寸与安心售后',
  },
  electronics: {
    id: 'electronics',
    label: '3C 数码 / 智能家电',
    sceneEnv: '深邃高级灰/曜石黑工业设计展台或极简极客桌面',
    props: '细腻金属拉丝底座、克制的微光光束与科技感空间层次',
    lighting: '硬朗轮廓光（Rim Light）+ 精准高光反射，凸显工业精工与科技质感',
    macroFocus: '机身金属/磨砂涂层、按键旋钮、接口与指示灯微距特写',
    detailAngle:
      '性能升级首屏 → 硬核参数指标拆解 → 办公/居家实景 → 内部电机/工艺特写 → 续航与配件清单',
  },
  beauty_health: {
    id: 'beauty_health',
    label: '美妆护肤 / 医药保健',
    sceneEnv: '洁净通透的浅色实验室/纯白大理石台面与清爽水感空间',
    props: '清澈水滴、植物草本/核心成分元素与透明亚克力展台，严谨洁净',
    lighting: '高透亮洁净柔光，无杂色干扰，传递专业、安全、安心信赖感',
    macroFocus: '外包装印刷清晰度、瓶口/独立小袋密封工艺、质地/颗粒细节特写',
    detailAngle:
      '核心成分与功效主张 → 科学配比/温和特点 → 早晚/居家便携场景 → 独立包装与密封工艺 → 规格用法与正品保障',
  },
  apparel: {
    id: 'apparel',
    label: '服饰鞋包 / 时尚配饰',
    sceneEnv: '高级杂志感纯色摄影棚或自然街拍/咖啡馆外景',
    props: '极简石膏几何块、柔和光影百叶窗投影，突出高级穿搭氛围',
    lighting: '柔和漫射自然光，精准还原真实面料色彩与垂坠立体感',
    macroFocus: '面料织纹、精密车缝走线、五金拉链与内里做工微距特写',
    detailAngle:
      '上身/整体版型首图 → 显瘦/舒适版型卖点 → 通勤休闲多场景 → 面料与走线微距 → 尺码细节与洗护说明',
  },
  food: {
    id: 'food',
    label: '食品零食 / 冲饮生鲜',
    sceneEnv: '温暖食欲感原木餐桌或干净日式料理台面',
    props: '新鲜原生态食材配料环绕、开袋/倾倒/冲泡的诱人动态瞬间',
    lighting: '温暖侧逆光打亮食物光泽与纹理，高饱和自然诱人、激发食欲',
    macroFocus: '食材颗粒饱满度、酥脆/拉丝/汤色质感与独立保鲜包装微距',
    detailAngle:
      '食欲暴击首屏 → 甄选原料与工艺 → 追剧/办公/早餐分享场景 → 口感与分量实拍 → 配料表与新鲜日期保障',
  },
};

const CONSISTENCY_LOCK =
  '【主体一致性锁定】严格保持参考图中商品的外形轮廓、配色比例、包装印刷文字与 Logo 不变形不篡改，仅优化布光、场景环境与商业构图';

export interface OptionalTextPlanner {
  complete(messages: ModelMessage[], tools?: unknown[], signal?: AbortSignal): Promise<ModelReply>;
}

/** 截断到指定电商显示长度（中文/全角=2，ASCII=1），确保不超过平台 60 字节红线。 */
export function truncateDisplayLength(text: string, maxUnits: number): string {
  const clean = text.replace(/\s+/g, ' ').trim();
  let units = 0;
  let out = '';
  for (const ch of clean) {
    const u = ch.charCodeAt(0) > 0x7f ? 2 : 1;
    if (units + u > maxUnits) break;
    units += u;
    out += ch;
  }
  return out.trim();
}

function extractPointsFromDescription(description: string, explicitPoints?: string[]): string[] {
  const fromExplicit = (explicitPoints || []).map((s) => s.trim()).filter(Boolean);
  if (fromExplicit.length) return fromExplicit;
  const raw = (description || '').trim();
  if (!raw) return [];
  return raw
    .split(/[\n。；;！!，,、]+/)
    .map((s) => s.trim())
    .filter((s) => s.length >= 2)
    .slice(0, 6);
}

export function buildFallbackTitle(
  platform: PlatformId,
  description: string,
  currentTitle?: string,
): { title: string; shortTitle?: string } {
  const seed = (currentTitle || '').trim();
  const segments = extractPointsFromDescription(description);
  const core = seed || segments.slice(0, 3).join(' ') || '品质精选好物';

  if (platform === 'pdd') {
    const title = truncateDisplayLength(seed ? core : `${core} 品质优选实惠装`, 60);
    return { title };
  }
  if (platform === 'taobao') {
    const title = truncateDisplayLength(seed ? core : `${core} 官方正品升级款`, 60);
    return { title };
  }
  const title = truncateDisplayLength(seed ? core : `${core} 居家常备好物推荐`, 60);
  const shortTitle = truncateDisplayLength(segments[0] || core, 28);
  return { title, shortTitle };
}

export async function generatePlatformTitles(
  input: {
    platforms: PlatformId[];
    productDescription: string;
    currentTitle?: string;
  },
  aiClient?: OptionalTextPlanner,
): Promise<{
  titles: Partial<Record<PlatformId, { title: string; shortTitle?: string }>>;
  usedAi: boolean;
}> {
  const platforms: PlatformId[] = input.platforms.length ? input.platforms : ['pdd'];
  const fallback: Partial<Record<PlatformId, { title: string; shortTitle?: string }>> = {};
  for (const pf of platforms) {
    fallback[pf] = buildFallbackTitle(pf, input.productDescription, input.currentTitle);
  }
  if (!aiClient || !input.productDescription.trim()) {
    return { titles: fallback, usedAi: false };
  }

  try {
    const reply = await aiClient.complete([
      {
        role: 'system',
        content:
          '你是资深中国电商运营文案专家。根据产品说明，为指定电商平台各生成 1 条高点击、符合搜索习惯的商品标题（严格不超过 30 个汉字 / 60 字节，不含违禁极限词如“第一/最/绝对”）。如果包含 douyin，额外给出 15 字以内的导购短标题 shortTitle。严格输出纯 JSON 对象，键为平台 ID（pdd/taobao/douyin），值为 {"title":"...","shortTitle":"..."}，不要输出 markdown 代码块。',
      },
      {
        role: 'user',
        content: JSON.stringify({
          platforms,
          productDescription: input.productDescription.trim(),
          hintTitle: input.currentTitle?.trim() || '',
        }),
      },
    ]);
    const raw = String(reply.message?.content || '')
      .trim()
      .replace(/^```(?:json)?\s*/i, '')
      .replace(/\s*```$/, '');
    const parsed = JSON.parse(raw) as Record<string, { title?: string; shortTitle?: string }>;
    if (!parsed || typeof parsed !== 'object') return { titles: fallback, usedAi: false };

    const merged: Partial<Record<PlatformId, { title: string; shortTitle?: string }>> = {};
    let hit = false;
    for (const pf of platforms) {
      const aiItem = parsed[pf];
      if (aiItem && typeof aiItem.title === 'string' && aiItem.title.trim()) {
        hit = true;
        merged[pf] = {
          title: truncateDisplayLength(aiItem.title, 60),
          ...(pf === 'douyin' && typeof aiItem.shortTitle === 'string' && aiItem.shortTitle.trim()
            ? { shortTitle: truncateDisplayLength(aiItem.shortTitle, 30) }
            : pf === 'douyin'
              ? { shortTitle: fallback[pf]?.shortTitle }
              : {}),
        };
      } else {
        merged[pf] = fallback[pf];
      }
    }
    return { titles: merged, usedAi: hit };
  } catch {
    return { titles: fallback, usedAi: false };
  }
}

function resolveTemplateId(input: AiImagePlanRequest): AiImageResolvedTemplateId {
  if (input.templateId && input.templateId !== 'auto' && input.templateId in AI_IMAGE_TEMPLATES) {
    return input.templateId;
  }
  const combined = [
    input.productDescription || '',
    input.title || '',
    input.category || '',
    ...(input.sellingPoints || []),
  ].join(' ');
  return detectAiImageTemplate(combined);
}

function buildSinglePlatformTemplateSlots(
  platform: PlatformId,
  title: string,
  resolvedTemplateId: AiImageResolvedTemplateId,
  input: AiImagePlanRequest,
): AiImageSlotPlan[] {
  const spec = PLATFORM_IMAGE_SPECS[platform];
  const tpl = AI_IMAGE_TEMPLATES[resolvedTemplateId] || AI_IMAGE_TEMPLATES.general;
  const description = (input.productDescription || '').trim();
  const points = extractPointsFromDescription(description, input.sellingPoints);
  const audience = (input.audience || '').trim() || '目标消费人群真实使用场景';
  const styleDesc = STYLE_LABELS[input.style || 'ecommerce'] || STYLE_LABELS.ecommerce;
  const renderText = input.renderText !== false;
  const heroBadge = (input.heroBadge || '').trim() || points[0]?.slice(0, 14) || '品质优选';
  const promoTag = (input.promoTag || '').trim() || '';
  const textInstruction = renderText
    ? '【商业排版约束】上方或侧边预留清晰留白用于呈现端正锐利的中文卖点大字与角标，禁止文字遮挡产品主体、禁止乱码'
    : '【商业排版约束】纯视觉商业摄影画面，严禁出现任何文字、水印或促销标签';
  const descContext = description ? `产品说明：${description.slice(0, 260)}。` : '';

  const mainCount = Math.max(1, Math.min(10, Math.round(input.mainCount ?? 5)));
  const detailCount = Math.max(0, Math.min(20, Math.round(input.detailCount ?? 4)));

  const mainTemplates = [
    {
      role: '高点击首图',
      copy: renderText ? `${heroBadge}${promoTag ? ` · ${promoTag}` : ''}` : '',
      prompt: `【${spec.label} 1:1 高点击首图】商品：「${title}」。${descContext}${CONSISTENCY_LOCK}。场景与道具：置于${tpl.sceneEnv}，搭配${tpl.props}。光影与风格：${spec.visualDna}；${tpl.lighting}；${styleDesc}。构图：商品居中偏下占画面 65%，视觉焦点强烈。${textInstruction}。`,
    },
    {
      role: '核心卖点拆解',
      copy: renderText ? (points[0] || '核心升级，体验更出色').slice(0, 20) : '',
      prompt: `【${spec.label}卖点拆解主图】商品：「${title}」。${CONSISTENCY_LOCK}。构图：商品 45° 斜侧面特写，通过视觉道具与清爽分层布局重点表达核心卖点「${points[0] || title}」。环境与布光：${tpl.sceneEnv}，${tpl.lighting}，${styleDesc}。${textInstruction}。`,
    },
    {
      role: '真实使用场景',
      copy: renderText ? (points[1] || '真实场景轻松适用').slice(0, 20) : '',
      prompt: `【生活方式场景主图】商品：「${title}」。${CONSISTENCY_LOCK}。场景：将商品自然融入${tpl.sceneEnv}与「${audience}」真实生活画面，50mm 大光圈自然景深虚化，真实可信无合成感。${textInstruction}。`,
    },
    {
      role: '工艺细节特写',
      copy: renderText ? (points[2] || '细节品质，经得起放大').slice(0, 20) : '',
      prompt: `【85mm 微距细节主图】商品：「${title}」。${CONSISTENCY_LOCK}。焦点：聚焦${tpl.macroFocus}，高锐度商业微距摄影，浅景深凸显品质与做工信任感，${tpl.lighting}。${textInstruction}。`,
    },
    {
      role: '卖点汇总 / 配置',
      copy: renderText ? (points[3] || '核心亮点一目了然').slice(0, 20) : '',
      prompt: `【卖点汇总与配件主图】商品：「${title}」。${CONSISTENCY_LOCK}。构图：产品主体与核心卖点/配件整齐陈列，背景洁净留白充足，信息层级清晰易读，${styleDesc}。${textInstruction}。`,
    },
    {
      role: '升级对比展示',
      copy: renderText ? (points[4] || '全面升级，一眼可见').slice(0, 20) : '',
      prompt: `【升级优势对比主图】商品：「${title}」。${CONSISTENCY_LOCK}。构图：左右或上下对比视觉结构，突出产品升级亮点与品质差距，${tpl.lighting}，${styleDesc}。${textInstruction}。`,
    },
    {
      role: '尺寸规格一览',
      copy: renderText ? '标准规格 · 清晰直观' : '',
      prompt: `【规格尺寸主图】商品：「${title}」。${CONSISTENCY_LOCK}。场景：干净纯浅色无缝棚拍背景，平视正面构图，四周留出清晰尺寸/规格标注留白空间。${textInstruction}。`,
    },
    {
      role: '多角度实拍展示',
      copy: renderText ? (points[5] || '多角度细节呈现').slice(0, 20) : '',
      prompt: `【多视角陈列主图】商品：「${title}」。${CONSISTENCY_LOCK}。构图：正面与侧面双角度组合展示，统一棚拍布光与柔和投影，增强真实感。${textInstruction}。`,
    },
    {
      role: '包装与礼赠展示',
      copy: renderText ? '精致包装 · 自用送礼皆宜' : '',
      prompt: `【开箱包装主图】商品：「${title}」。${CONSISTENCY_LOCK}。场景：完整展示产品本体与外包装礼盒陈列于${tpl.sceneEnv}，整洁美观提升价值感。${textInstruction}。`,
    },
    {
      role: '品质保障背书',
      copy: renderText ? '正品保障 · 售后无忧' : '',
      prompt: `【品质信任背书主图】商品：「${title}」。${CONSISTENCY_LOCK}。大气沉稳商业广告构图，${tpl.lighting}，强化正品与安心下单信心。${textInstruction}。`,
    },
  ];

  const detailTemplates = [
    {
      role: '首屏痛点引入',
      copy: renderText ? heroBadge : '',
      prompt: `【${spec.label} 3:4 详情页首屏大片】商品：「${title}」。${descContext}${CONSISTENCY_LOCK}。整体结构遵循「${tpl.detailAngle}」。首屏采用大面积留白 + 强视觉主体构图，${tpl.sceneEnv}，${tpl.lighting}，第一时间抓住买家注意力。${textInstruction}。`,
    },
    {
      role: '核心卖点精讲',
      copy: renderText ? points[0] || '硬核优势一目了然' : '',
      prompt: `【详情页核心卖点拆解】商品：「${title}」。${CONSISTENCY_LOCK}。居中高清商品大图搭配卖点聚焦表现「${points[0] || title}」，画面干净现代，${tpl.lighting}。${textInstruction}。`,
    },
    {
      role: '实景应用体验',
      copy: renderText ? points[1] || '真实场景轻松适配' : '',
      prompt: `【详情页生活实景模块】商品：「${title}」。${CONSISTENCY_LOCK}。真实呈现${tpl.sceneEnv}中高频使用画面，温暖自然光线，解决买家“买回家怎么用”的想象。${textInstruction}。`,
    },
    {
      role: '材质工艺细节',
      copy: renderText ? points[2] || '严选品质 · 匠心细节' : '',
      prompt: `【详情页微距细节模块】商品：「${title}」。${CONSISTENCY_LOCK}。局部微距聚焦${tpl.macroFocus}，画面锐利通透，建立强材质信任感。${textInstruction}。`,
    },
    {
      role: '性能配置对比',
      copy: renderText ? points[3] || '核心配置全面升级' : '',
      prompt: `【详情页优势对比模块】商品：「${title}」。${CONSISTENCY_LOCK}。清爽现代信息卡片式构图，对比突出本品核心亮点与实用价值，${styleDesc}。${textInstruction}。`,
    },
    {
      role: '多场景实测',
      copy: renderText ? points[4] || '多场景灵活适用' : '',
      prompt: `【详情页多场景拼接模块】商品：「${title}」。${CONSISTENCY_LOCK}。同一调性下呈现居家、通勤或外出多种使用场景，画风统一自然。${textInstruction}。`,
    },
    {
      role: '使用方式步骤',
      copy: renderText ? '简单上手 · 一看就会' : '',
      prompt: `【详情页使用步骤演示】商品：「${title}」。${CONSISTENCY_LOCK}。干净浅色背景搭配清晰步骤化视觉展示，降低使用门槛。${textInstruction}。`,
    },
    {
      role: '细节放大特写',
      copy: renderText ? '每一处细节都经得起考验' : '',
      prompt: `【详情页二次细节特写】商品：「${title}」。${CONSISTENCY_LOCK}。换角度呈现${tpl.macroFocus}，专业影棚光影。${textInstruction}。`,
    },
    {
      role: '品质检测与认证',
      copy: renderText ? '严苛质检 · 安心选用' : '',
      prompt: `【详情页品质安全背书】商品：「${title}」。${CONSISTENCY_LOCK}。洁净专业浅色商业视觉，传递安全可靠与高标准质检印象。${textInstruction}。`,
    },
    {
      role: '规格参数与售后',
      copy: renderText ? '正品保障 · 安心售后' : '',
      prompt: `【详情页底部规格参数收口】商品：「${title}」。${CONSISTENCY_LOCK}。干净浅白背景与规整参数排版留白区，呈现产品完整形态与包装，促进下单转化。${textInstruction}。`,
    },
  ];

  const slots: AiImageSlotPlan[] = [];
  for (let i = 0; i < mainCount; i++) {
    const t = mainTemplates[i % mainTemplates.length];
    slots.push({
      id: `${platform}_main_${i + 1}`,
      group: 'main',
      role: `主图 ${i + 1} · ${t.role}`,
      aspectRatio: '1:1',
      targetWidth: spec.mainWidth,
      targetHeight: spec.mainHeight,
      copyText: t.copy,
      prompt: t.prompt,
      enabled: true,
    });
  }

  if (platform === 'taobao') {
    const extras = input.taobaoExtras ?? { threeToFour: true, whiteBg: true, usp: false };
    if (extras.threeToFour) {
      slots.push({
        id: `${platform}_extra_34`,
        group: 'threeToFour',
        role: '淘宝专属 · 3:4 竖版主图',
        aspectRatio: '3:4',
        targetWidth: 900,
        targetHeight: 1200,
        copyText: renderText ? heroBadge : '',
        prompt: `【淘宝信息流 3:4 竖版主图】商品：「${title}」。${CONSISTENCY_LOCK}。上下构图舒展，${tpl.sceneEnv}，${tpl.lighting}，上方预留 25% 留白区。${textInstruction}。`,
        enabled: true,
      });
    }
    if (extras.whiteBg) {
      slots.push({
        id: `${platform}_extra_white`,
        group: 'whiteBg',
        role: '淘宝专属 · 纯白底图',
        aspectRatio: '1:1',
        targetWidth: 800,
        targetHeight: 800,
        copyText: '',
        prompt: `【淘宝合规纯白底主图】商品：「${title}」。${CONSISTENCY_LOCK}。纯白色无缝背景（#FFFFFF），绝对无任何文字、水印、贴纸、底座或杂物，商品正面居中占画面约 75%，边缘干净锐利，柔和自然底部接触影。`,
        enabled: true,
      });
    }
    if (extras.usp) {
      slots.push({
        id: `${platform}_extra_usp`,
        group: 'usp',
        role: '淘宝专属 · 核心卖点图',
        aspectRatio: '1:1',
        targetWidth: 800,
        targetHeight: 800,
        copyText: renderText ? points[0] || heroBadge : '',
        prompt: `【淘宝核心卖点图】商品：「${title}」。${CONSISTENCY_LOCK}。强焦点突出单一核心卖点「${points[0] || title}」，${tpl.lighting}，${styleDesc}。${textInstruction}。`,
        enabled: true,
      });
    }
  }

  for (let i = 0; i < detailCount; i++) {
    const t = detailTemplates[i % detailTemplates.length];
    slots.push({
      id: `${platform}_detail_${i + 1}`,
      group: 'detail',
      role: `详情图 ${i + 1} · ${t.role}`,
      aspectRatio: '3:4',
      targetWidth: spec.detailWidth,
      targetHeight: spec.detailHeight,
      copyText: t.copy,
      prompt: t.prompt,
      enabled: true,
    });
  }

  return slots;
}

export async function planAiImageSlots(
  input: AiImagePlanRequest,
  aiClient?: OptionalTextPlanner,
): Promise<AiImagePlanResponse> {
  const platforms: PlatformId[] =
    input.platforms && input.platforms.length
      ? [...new Set(input.platforms)]
      : [input.platform || 'pdd'];

  const description = (input.productDescription || '').trim();
  const titleGen = await generatePlatformTitles(
    {
      platforms,
      productDescription: description || (input.sellingPoints || []).join('；'),
      currentTitle: input.title,
    },
    input.useAiPlanner ? aiClient : undefined,
  );

  const resolvedTemplateId = resolveTemplateId(input);
  const plans: AiImagePlatformPlan[] = platforms.map((pf) => {
    const manual = input.platformTitles?.[pf]?.trim();
    const generated = titleGen.titles[pf];
    const resolvedTitle = manual || generated?.title || input.title?.trim() || '精选商品';
    return {
      platform: pf,
      title: truncateDisplayLength(resolvedTitle, 60),
      shortTitle: generated?.shortTitle,
      slots: buildSinglePlatformTemplateSlots(pf, resolvedTitle, resolvedTemplateId, input),
    };
  });

  if (!input.useAiPlanner || !aiClient) {
    return { plans, slots: plans[0]?.slots || [], resolvedTemplateId, usedAi: titleGen.usedAi };
  }

  let usedAiSlots = false;
  const tpl = AI_IMAGE_TEMPLATES[resolvedTemplateId] || AI_IMAGE_TEMPLATES.general;
  for (const plan of plans) {
    try {
      const spec = PLATFORM_IMAGE_SPECS[plan.platform];
      const promptSummary = plan.slots.map((s) => ({
        id: s.id,
        role: s.role,
        group: s.group,
        aspectRatio: s.aspectRatio,
      }));
      const reply = await aiClient.complete([
        {
          role: 'system',
          content:
            '你是资深中国电商视觉策划总监。请遵循「主体外观锁定 + 场景环境 + 商业布光 + 构图留白 + 平台风格」五要素公式，为每个图位输出中文画面短文案(copyText)与可直接用于生图模型的高质量提示词(prompt)。严格返回纯 JSON 数组，每项仅包含 id, copyText, prompt 三个字符串字段，不要输出 markdown 代码块。纯白底图(whiteBg)的 copyText 必须为空字符串且不能有任何文字水印。',
        },
        {
          role: 'user',
          content: JSON.stringify({
            platform: spec.label,
            platformVisualDna: spec.visualDna,
            template: tpl.label,
            title: plan.title,
            productDescription: description,
            style: STYLE_LABELS[input.style || 'ecommerce'] || STYLE_LABELS.ecommerce,
            renderText: input.renderText !== false,
            slots: promptSummary,
          }),
        },
      ]);
      const rawText = String(reply.message?.content || '').trim();
      const cleaned = rawText.replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/, '');
      const parsed = JSON.parse(cleaned);
      if (!Array.isArray(parsed)) continue;
      const byId = new Map<string, { copyText?: string; prompt?: string }>();
      for (const item of parsed) {
        if (item && typeof item === 'object' && typeof item.id === 'string') {
          byId.set(item.id, {
            copyText:
              typeof item.copyText === 'string' ? item.copyText.trim().slice(0, 60) : undefined,
            prompt: typeof item.prompt === 'string' ? item.prompt.trim().slice(0, 1200) : undefined,
          });
        }
      }
      if (byId.size > 0) {
        usedAiSlots = true;
        plan.slots = plan.slots.map((slot) => {
          const ai = byId.get(slot.id);
          if (!ai) return slot;
          return {
            ...slot,
            copyText:
              slot.group === 'whiteBg' || input.renderText === false
                ? ''
                : ai.copyText !== undefined
                  ? ai.copyText
                  : slot.copyText,
            prompt: ai.prompt || slot.prompt,
          };
        });
      }
    } catch {
      // 保留该平台的内置模板分镜
    }
  }

  return {
    plans,
    slots: plans[0]?.slots || [],
    resolvedTemplateId,
    usedAi: titleGen.usedAi || usedAiSlots,
  };
}
