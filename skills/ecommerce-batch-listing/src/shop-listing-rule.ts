import type { PlatformId } from './platforms';
import type {
  Product,
  Shop,
  ShopListingPriceEnding,
  ShopListingPriceMode,
  ShopListingRule,
  ShopMainImageOrder,
} from './types';

const PRICE_MODES = new Set<ShopListingPriceMode>(['none', 'percent', 'fixed']);
const PRICE_ENDINGS = new Set<ShopListingPriceEnding>(['none', 'int', '.9', '.8', '.99']);
const IMAGE_ORDERS = new Set<ShopMainImageOrder>(['keep', 'rotate', 'shuffle_rest', 'shuffle_all']);

function displayWeight(text: string): number {
  let n = 0;
  for (const ch of text) n += ch.charCodeAt(0) > 127 ? 2 : 1;
  return n;
}

function truncateToWeight(text: string, maxUnits: number): string {
  if (maxUnits <= 0) return '';
  let used = 0;
  let out = '';
  for (const ch of text) {
    const w = ch.charCodeAt(0) > 127 ? 2 : 1;
    if (used + w > maxUnits) break;
    out += ch;
    used += w;
  }
  return out;
}

function formatMoney(value: number): string {
  const rounded = Math.round(value * 100) / 100;
  return Number(rounded.toFixed(2)).toString();
}

function hashSeed(seed: string): number {
  let h = 2166136261;
  for (let i = 0; i < seed.length; i++) {
    h ^= seed.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

function nextRand(state: { s: number }): number {
  state.s = (Math.imul(state.s, 1664525) + 1013904223) >>> 0;
  return state.s / 0x100000000;
}

/** 校验并清洗店铺铺货规则；若全为默认/空值则返回 undefined，避免存入噪声。 */
export function normalizeShopListingRule(
  raw?: ShopListingRule | null,
): ShopListingRule | undefined {
  if (!raw || typeof raw !== 'object') return undefined;
  const priceMode: ShopListingPriceMode = PRICE_MODES.has(raw.priceMode as ShopListingPriceMode)
    ? (raw.priceMode as ShopListingPriceMode)
    : 'none';
  const rawPriceValue =
    typeof raw.priceValue === 'number'
      ? raw.priceValue
      : raw.priceValue !== undefined
        ? Number(raw.priceValue)
        : 0;
  if (priceMode !== 'none' && !Number.isFinite(rawPriceValue)) {
    throw new Error('店铺调价数值不正确');
  }
  if (priceMode === 'percent' && (rawPriceValue <= -100 || rawPriceValue > 1000)) {
    throw new Error('按比例调价范围需在 -99% 至 +1000% 之间');
  }
  if (priceMode === 'fixed' && Math.abs(rawPriceValue) > 100000) {
    throw new Error('固定加减金额范围需在 -100000 至 +100000 元之间');
  }
  const priceValue = priceMode === 'none' ? undefined : Math.round(rawPriceValue * 100) / 100;
  const effectivePriceMode: ShopListingPriceMode =
    priceMode !== 'none' && priceValue ? priceMode : 'none';

  const priceEnding: ShopListingPriceEnding = PRICE_ENDINGS.has(
    raw.priceEnding as ShopListingPriceEnding,
  )
    ? (raw.priceEnding as ShopListingPriceEnding)
    : 'none';

  const mainImageOrder: ShopMainImageOrder = IMAGE_ORDERS.has(
    raw.mainImageOrder as ShopMainImageOrder,
  )
    ? (raw.mainImageOrder as ShopMainImageOrder)
    : 'keep';

  const skuCodePrefix = String(raw.skuCodePrefix || '')
    .trim()
    .slice(0, 20);
  const titlePrefix = String(raw.titlePrefix || '')
    .trim()
    .slice(0, 16);
  const titleSuffix = String(raw.titleSuffix || '')
    .trim()
    .slice(0, 16);

  if (
    effectivePriceMode === 'none' &&
    priceEnding === 'none' &&
    mainImageOrder === 'keep' &&
    !skuCodePrefix &&
    !titlePrefix &&
    !titleSuffix
  ) {
    return undefined;
  }

  return {
    ...(effectivePriceMode !== 'none' ? { priceMode: effectivePriceMode, priceValue } : {}),
    ...(priceEnding !== 'none' ? { priceEnding } : {}),
    ...(mainImageOrder !== 'keep' ? { mainImageOrder } : {}),
    ...(skuCodePrefix ? { skuCodePrefix } : {}),
    ...(titlePrefix ? { titlePrefix } : {}),
    ...(titleSuffix ? { titleSuffix } : {}),
  };
}

/** 生成用于界面标签与执行日志的简明规则摘要。 */
export function describeShopListingRule(rule?: ShopListingRule): string {
  if (!rule) return '';
  const parts: string[] = [];
  if (rule.priceMode === 'percent' && rule.priceValue) {
    parts.push(`调价 ${rule.priceValue > 0 ? `+${rule.priceValue}` : rule.priceValue}%`);
  } else if (rule.priceMode === 'fixed' && rule.priceValue) {
    parts.push(`调价 ${rule.priceValue > 0 ? `+${rule.priceValue}` : rule.priceValue}元`);
  }
  if (rule.priceEnding && rule.priceEnding !== 'none') {
    parts.push(rule.priceEnding === 'int' ? '整元尾数' : `尾数 ${rule.priceEnding}`);
  }
  const imgLabel: Record<ShopMainImageOrder, string> = {
    keep: '',
    rotate: '轮换首图',
    shuffle_rest: '副图重排',
    shuffle_all: '主图全重排',
  };
  if (rule.mainImageOrder && imgLabel[rule.mainImageOrder]) {
    parts.push(imgLabel[rule.mainImageOrder]);
  }
  if (rule.skuCodePrefix) parts.push(`编码前缀 ${rule.skuCodePrefix}`);
  if (rule.titlePrefix || rule.titleSuffix) parts.push('标题差异化');
  return parts.join(' · ');
}

/** 按规则调整单个金额字符串，保持 2 位小数精度并在结果 <= 0 时显式报错。 */
export function adjustPriceByRule(
  rawPrice: string,
  rule?: Pick<ShopListingRule, 'priceMode' | 'priceValue' | 'priceEnding'>,
  label = '商品',
): string {
  const text = String(rawPrice || '').trim();
  if (!text || !/^\d+(\.\d{1,2})?$/.test(text)) return text;
  if (!rule) return text;
  const base = Number(text);
  if (!Number.isFinite(base) || base <= 0) return text;

  let next = base;
  if (rule.priceMode === 'percent' && typeof rule.priceValue === 'number' && rule.priceValue) {
    next = base * (1 + rule.priceValue / 100);
  } else if (rule.priceMode === 'fixed' && typeof rule.priceValue === 'number' && rule.priceValue) {
    next = base + rule.priceValue;
  }
  next = Math.round(next * 100) / 100;
  if (next <= 0) {
    throw new Error(`店铺调价规则导致${label}价格小于等于 0（原价 ${text}），请调整该店铺调价规则`);
  }

  const ending = rule.priceEnding || 'none';
  if (ending === 'int') {
    next = Math.max(1, Math.round(next));
  } else if (ending === '.9' || ending === '.8' || ending === '.99') {
    const frac = Number(`0${ending}`);
    const whole = Math.floor(next);
    next = whole + frac;
  }
  if (next <= 0) {
    throw new Error(`店铺调价规则导致${label}价格小于等于 0（原价 ${text}），请调整该店铺调价规则`);
  }
  return formatMoney(next);
}

/** 为标题添加店铺前后缀，避免重复拼接，并严格控制在 60 字符权重（汉字=2，ASCII=1）以内。 */
export function applyTitleRule(
  rawTitle: string,
  prefix?: string,
  suffix?: string,
  maxUnits = 60,
): string {
  const base = String(rawTitle || '').trim();
  const pre = String(prefix || '').trim();
  const suf = String(suffix || '').trim();
  if (!pre && !suf) return base;
  const effectivePre = pre && !base.startsWith(pre) ? pre : '';
  const effectiveSuf = suf && !base.endsWith(suf) ? suf : '';
  const full = `${effectivePre}${base}${effectiveSuf}`;
  if (displayWeight(full) <= maxUnits) return full;

  const reserved = displayWeight(effectivePre) + displayWeight(effectiveSuf);
  if (reserved >= maxUnits) {
    return truncateToWeight(full, maxUnits);
  }
  const middleBudget = maxUnits - reserved;
  return `${effectivePre}${truncateToWeight(base, middleBudget)}${effectiveSuf}`;
}

/** 按店铺 + 商品种子确定性重排主图顺序（保证不同店铺差异化且结果可复现）。 */
export function applyMainImageOrder(
  main: string[],
  mode: ShopMainImageOrder = 'keep',
  seedKey = '',
): string[] {
  const list = [...(main || [])];
  if (mode === 'keep' || list.length < 2) return list;

  if (mode === 'rotate') {
    const shift = 1 + (hashSeed(seedKey) % (list.length - 1));
    return [...list.slice(shift), ...list.slice(0, shift)];
  }

  const state = { s: hashSeed(seedKey) || 1 };
  const shuffle = (arr: string[]) => {
    const out = [...arr];
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(nextRand(state) * (i + 1));
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  };

  if (mode === 'shuffle_rest') {
    if (list.length < 3) return list;
    const rest = shuffle(list.slice(1));
    if (rest.every((v, i) => v === list[i + 1])) {
      [rest[0], rest[1]] = [rest[1], rest[0]];
    }
    return [list[0], ...rest];
  }

  const all = shuffle(list);
  if (all.every((v, i) => v === list[i])) {
    [all[0], all[1]] = [all[1], all[0]];
  }
  return all;
}

function prependPrefix(value: string | undefined, prefix: string): string | undefined {
  if (typeof value !== 'string') return value;
  const trimmed = value.trim();
  if (!trimmed || !prefix || trimmed.startsWith(prefix)) return value;
  return `${prefix}${trimmed}`;
}

/**
 * 将店铺的差异化调价与防同质化规则应用到商品快照（深拷贝返回，绝不修改原资料库商品）。
 */
export function applyShopListingRule(
  product: Product,
  shop: Pick<Shop, 'id' | 'name' | 'listingRule'>,
  platform?: PlatformId,
): { product: Product; summary: string } {
  const rule = normalizeShopListingRule(shop.listingRule);
  const cloned = structuredClone(product);
  if (!rule) return { product: cloned, summary: '' };

  if (rule.titlePrefix || rule.titleSuffix) {
    cloned.title = applyTitleRule(cloned.title, rule.titlePrefix, rule.titleSuffix, 60);
  }

  if (rule.mainImageOrder && rule.mainImageOrder !== 'keep' && Array.isArray(cloned.main)) {
    cloned.main = applyMainImageOrder(
      cloned.main,
      rule.mainImageOrder,
      `${shop.id}:${cloned.code}`,
    );
  }

  const hasPriceRule =
    (rule.priceMode && rule.priceMode !== 'none' && !!rule.priceValue) ||
    (rule.priceEnding && rule.priceEnding !== 'none');

  let maxSkuPrice = 0;
  if (Array.isArray(cloned.skus)) {
    cloned.skus = cloned.skus.map((sku, idx) => {
      const next = { ...sku };
      const rowLabel = sku.spec ? `规格「${sku.spec}」` : `第 ${idx + 1} 行规格`;
      if (hasPriceRule) {
        if (next.single && /^\d+(\.\d{1,2})?$/.test(next.single.trim())) {
          next.single = adjustPriceByRule(next.single, rule, `${rowLabel}单买价`);
        }
        if (next.group && /^\d+(\.\d{1,2})?$/.test(next.group.trim())) {
          next.group = adjustPriceByRule(next.group, rule, `${rowLabel}拼单价`);
        }
        // 非淘宝平台（拼多多/抖店）保证拼单价 <= 单买价，避免尾数取整后触发校验冲突。
        if (
          platform !== 'taobao' &&
          next.group &&
          next.single &&
          Number(next.group) > Number(next.single)
        ) {
          next.group = next.single;
        }
      }
      const singleNum = Number(next.single || 0);
      const groupNum = Number(next.group || 0);
      maxSkuPrice = Math.max(maxSkuPrice, singleNum, groupNum);

      if (rule.skuCodePrefix && next.code) {
        next.code = prependPrefix(next.code, rule.skuCodePrefix);
      }
      return next;
    });
  }

  if (hasPriceRule && cloned.reference && /^\d+(\.\d{1,2})?$/.test(cloned.reference.trim())) {
    const oldRef = Number(cloned.reference);
    const oldMax = Math.max(
      0,
      ...(product.skus || []).flatMap((s) => [Number(s.single || 0), Number(s.group || 0)]),
    );
    let nextRef = adjustPriceByRule(cloned.reference, rule, '参考价');
    if (oldRef >= oldMax && Number(nextRef) < maxSkuPrice) {
      nextRef = formatMoney(maxSkuPrice);
    }
    cloned.reference = nextRef;
  }

  if (rule.skuCodePrefix) {
    if (cloned.skuCode) cloned.skuCode = prependPrefix(cloned.skuCode, rule.skuCodePrefix) || '';
    if (cloned.outerId) cloned.outerId = prependPrefix(cloned.outerId, rule.skuCodePrefix);
  }

  return {
    product: cloned,
    summary: describeShopListingRule(rule),
  };
}
