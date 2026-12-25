import fs from 'node:fs/promises';
import path from 'node:path';
import {
  DOUYIN_TEMPLATE_FORMAT,
  TAOBAO_TEMPLATE_FORMAT,
  newProduct,
  problems,
} from '../src/domain';
import type {
  AiImageCommitRequest,
  AiImageGenerateSlotRequest,
  AiImagePlanRequest,
  AiImagePlanResponse,
  AiImageSlotPlan,
  Asset,
  Product,
} from '../src/types';
import type { PlatformId } from '../src/platforms';
import type { Store } from './store';
import type { AiImageConfigService } from './ai-image-config';
import {
  generateWithProvider,
  type ProviderDeps,
  type ProviderReferenceImage,
} from './ai-image-providers';
import { fitGeneratedImageToAsset, type ImageProcessor } from './ai-image-fit';
import {
  generatePlatformTitles,
  planAiImageSlots,
  type OptionalTextPlanner,
} from './ai-image-planner';
import { saveImage } from './importer';
import { sanitizeProducts } from './product-service';

function uniqueImageKey(existing: Record<string, Asset>, baseName: string): string {
  const clean = baseName.replace(/[\\/:*?"<>|]/g, '_');
  if (!Object.hasOwn(existing, clean)) return clean;
  const ext = path.extname(clean) || '.jpg';
  const stem = clean.slice(0, clean.length - ext.length);
  for (let i = 2; i <= 99; i++) {
    const candidate = `${stem}_${i}${ext}`;
    if (!Object.hasOwn(existing, candidate)) return candidate;
  }
  return `${stem}_${Date.now()}${ext}`;
}

export class AiImageService {
  constructor(
    private store: Store,
    private config: AiImageConfigService,
    private getAssetsDir: () => string,
    private deps: {
      providerDeps?: ProviderDeps;
      imageProcessor?: ImageProcessor;
      getTextPlanner?: () => OptionalTextPlanner | undefined;
    } = {},
  ) {}

  async importImageFiles(filePaths: string[]): Promise<Asset[]> {
    const assetsDir = this.getAssetsDir();
    const assets: Asset[] = [];
    for (const file of filePaths.slice(0, 10)) {
      assets.push(await saveImage(file, assetsDir));
    }
    if (assets.length) this.store.saveAssets(assets);
    return assets;
  }

  async generateTitles(input: {
    platforms: PlatformId[];
    productDescription: string;
    currentTitle?: string;
  }) {
    const planner = this.deps.getTextPlanner?.();
    return generatePlatformTitles(input, planner);
  }

  async planSlots(input: AiImagePlanRequest): Promise<AiImagePlanResponse> {
    const planner = input.useAiPlanner !== false ? this.deps.getTextPlanner?.() : undefined;
    return planAiImageSlots(input, planner);
  }

  async generateSlot(
    input: AiImageGenerateSlotRequest,
  ): Promise<{ asset: Asset; durationMs: number }> {
    const creds = await this.config.resolveCredentials(input.providerId);
    const assetsDir = this.getAssetsDir();
    const allAssets = new Map(this.store.all<Asset>('assets').map((a) => [a.id, a]));

    const referenceImages: ProviderReferenceImage[] = [];
    for (const refId of (input.referenceAssetIds || []).slice(0, 3)) {
      const meta = allAssets.get(refId);
      if (!meta) continue;
      try {
        const bytes = await fs.readFile(path.join(assetsDir, meta.id));
        referenceImages.push({
          bytes,
          mimeType: meta.format === 'png' ? 'image/png' : 'image/jpeg',
          name: meta.name || `${meta.id}.png`,
        });
      } catch {
        // 忽略已缺失的本地参考图文件
      }
    }

    const promptParts = [input.slot.prompt.trim()];
    if (
      input.slot.copyText.trim() &&
      input.slot.group !== 'whiteBg' &&
      input.renderText !== false
    ) {
      promptParts.push(`画面需清晰排版中文文案：「${input.slot.copyText.trim()}」`);
    }
    const finalPrompt = promptParts.filter(Boolean).join('\n');

    const start = Date.now();
    const generated = await generateWithProvider(
      {
        provider: {
          protocol: creds.protocol,
          baseUrl: creds.baseUrl,
          model: creds.model,
          apiKey: creds.apiKey,
        },
        prompt: finalPrompt,
        aspectRatio: input.slot.aspectRatio,
        referenceImages,
      },
      this.deps.providerDeps,
    );

    const fileName = `ai-${input.platform}-${input.slot.id}.jpg`;
    const asset = await fitGeneratedImageToAsset(
      {
        rawBytes: generated.bytes,
        fileName,
        slotGroup: input.slot.group,
        platform: input.platform,
        targetWidth: input.slot.targetWidth,
        targetHeight: input.slot.targetHeight,
        assetsDir,
      },
      { processor: this.deps.imageProcessor },
    );

    this.store.saveAssets([asset]);
    return { asset, durationMs: Date.now() - start };
  }

  assetFilePath(assetId: string): string {
    return path.join(this.getAssetsDir(), assetId);
  }

  async generateBatch(input: {
    providerId?: string;
    platform: PlatformId;
    slots: AiImageSlotPlan[];
    referenceAssetIds?: string[];
    renderText?: boolean;
  }): Promise<{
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
  }> {
    const enabledSlots = (input.slots || []).filter((s) => s.enabled !== false).slice(0, 30);
    if (!enabledSlots.length) {
      throw new Error('请至少提供 1 个启用的图位进行批量生成');
    }
    const creds = await this.config.resolveCredentials(input.providerId);
    const concurrency = Math.max(1, Math.min(3, creds.concurrency || 2));

    const results: {
      slotId: string;
      group: AiImageSlotPlan['group'];
      role: string;
      ok: boolean;
      durationMs?: number;
      asset?: Asset & { filePath: string };
      error?: string;
    }[] = new Array(enabledSlots.length);

    let cursor = 0;
    const worker = async () => {
      while (cursor < enabledSlots.length) {
        const index = cursor++;
        const slot = enabledSlots[index];
        try {
          const res = await this.generateSlot({
            providerId: creds.id,
            platform: input.platform,
            slot,
            referenceAssetIds: input.referenceAssetIds || [],
            renderText: input.renderText,
          });
          results[index] = {
            slotId: slot.id,
            group: slot.group,
            role: slot.role,
            ok: true,
            durationMs: res.durationMs,
            asset: { ...res.asset, filePath: this.assetFilePath(res.asset.id) },
          };
        } catch (error) {
          results[index] = {
            slotId: slot.id,
            group: slot.group,
            role: slot.role,
            ok: false,
            error: error instanceof Error ? error.message : String(error),
          };
        }
      }
    };

    await Promise.all(Array.from({ length: Math.min(concurrency, enabledSlots.length) }, worker));

    const commitSlots = results
      .filter((r) => r.ok && r.asset)
      .map((r) => ({ group: r.group, assetId: r.asset!.id }));
    const succeeded = commitSlots.length;
    return {
      total: enabledSlots.length,
      succeeded,
      failed: enabledSlots.length - succeeded,
      results,
      commitSlots,
    };
  }

  async previewAsset(assetId: string): Promise<{
    asset: Asset & { filePath: string };
    mimeType: 'image/jpeg' | 'image/png';
    base64: string;
  }> {
    const id = String(assetId || '').trim();
    if (!id) throw new Error('请提供要预览的 assetId');
    const asset = this.store.all<Asset>('assets').find((a) => a.id === id);
    if (!asset) throw new Error('找不到对应的图片资产，请确认 assetId');
    const filePath = this.assetFilePath(asset.id);
    const raw = await fs.readFile(filePath);

    // 在 Electron 环境下自动压成 ≤512px JPEG 预览图，节省外部多模态 Agent 上下文 token
    try {
      // eslint-disable-next-line @typescript-eslint/no-require-imports
      const electron = require('electron') as {
        nativeImage?: { createFromBuffer: (b: Buffer) => any };
      };
      const nativeImage = electron?.nativeImage;
      if (nativeImage?.createFromBuffer) {
        let img = nativeImage.createFromBuffer(raw);
        if (img && !img.isEmpty()) {
          const size = img.getSize();
          const maxDim = Math.max(size.width, size.height);
          if (maxDim > 512) {
            const ratio = 512 / maxDim;
            img = img.resize({
              width: Math.max(1, Math.round(size.width * ratio)),
              height: Math.max(1, Math.round(size.height * ratio)),
              quality: 'good',
            });
          }
          const thumb = Buffer.from(img.toJPEG(82));
          return {
            asset: { ...asset, filePath },
            mimeType: 'image/jpeg',
            base64: thumb.toString('base64'),
          };
        }
      }
    } catch {
      // 非 Electron 测试环境直接返回原图
    }

    return {
      asset: { ...asset, filePath },
      mimeType: asset.format === 'png' ? 'image/png' : 'image/jpeg',
      base64: raw.toString('base64'),
    };
  }

  commitProduct(input: AiImageCommitRequest): { product: Product; issues: string[] } {
    if (!input.slots?.length) {
      throw new Error('请至少采用 1 张生成的图片后再确认落库');
    }
    const allAssets = new Map(this.store.all<Asset>('assets').map((a) => [a.id, a]));
    const resolvedSlots = input.slots.map((s) => {
      const asset = allAssets.get(s.assetId);
      if (!asset) throw new Error('部分已选图片不存在或已被清理，请重新生成');
      return { group: s.group, asset };
    });

    const existing = input.existingProductId
      ? this.store.all<Product>('products').find((p) => p.id === input.existingProductId)
      : undefined;

    let draft: Product;
    if (existing) {
      draft = structuredClone(existing);
      if (input.productInfo.title?.trim()) {
        draft.title = input.productInfo.title.trim();
      }
      if (input.replaceExistingImages !== false) {
        draft.main = [];
        draft.detail = [];
        draft.threeToFour = [];
        draft.whiteBg = [];
        draft.usp = [];
        // 保留已有 SKU 规格图映射
        const keptSkuImages = new Set(draft.skus.map((s) => s.image).filter(Boolean));
        const nextImages: Record<string, Asset> = {};
        for (const [k, v] of Object.entries(draft.images)) {
          if (keptSkuImages.has(k)) nextImages[k] = v;
        }
        draft.images = nextImages;
      }
    } else {
      draft = newProduct();
      draft.source = 'AI生图工作台';
      draft.templateFormat =
        input.platform === 'taobao'
          ? TAOBAO_TEMPLATE_FORMAT
          : input.platform === 'douyin'
            ? DOUYIN_TEMPLATE_FORMAT
            : '运营模板 v3';
      const fallbackCode = `AI-${Date.now().toString(36).toUpperCase().slice(-6)}`;
      draft.code = (input.productInfo.code || '').trim() || fallbackCode;
      // 防止编码撞车
      const existingCodes = new Set(this.store.all<Product>('products').map((p) => p.code));
      if (existingCodes.has(draft.code)) {
        draft.code = `${draft.code}-${Date.now().toString(36).slice(-3).toUpperCase()}`;
      }
      draft.title = (input.productInfo.title || '').trim() || 'AI 生图新建商品';
      draft.category = (input.productInfo.category || '').trim();
      draft.brand = (input.productInfo.brand || '').trim() || '无品牌';
      const groupPrice = (input.productInfo.groupPrice || '').trim();
      const singlePrice = (input.productInfo.singlePrice || '').trim() || groupPrice;
      const stock = (input.productInfo.stock || '').trim() || '100';
      if (input.platform === 'pdd') {
        draft.shipping = draft.shipping || '48小时内发货';
        if (!draft.reference && singlePrice && /^\d+(\.\d{1,2})?$/.test(singlePrice)) {
          const refNum = Math.max(
            Math.ceil(Number(singlePrice) * 1.5),
            Math.ceil(Number(singlePrice)) + 1,
          );
          draft.reference = String(refNum);
        }
      }
      draft.skus = [
        {
          spec: (input.productInfo.spec || '').trim() || '默认规格',
          group: groupPrice,
          single: singlePrice,
          stock,
        },
      ];
      if (input.platform === 'douyin' && input.productInfo.shortTitle?.trim()) {
        draft.shortTitle = input.productInfo.shortTitle.trim().slice(0, 30);
      }
      if (input.platform === 'taobao') {
        draft.threeToFour = [];
        draft.whiteBg = [];
        draft.usp = [];
      }
    }

    for (const item of resolvedSlots) {
      const key = uniqueImageKey(draft.images, item.asset.name || `${item.group}.jpg`);
      draft.images[key] = item.asset;
      if (item.group === 'main') draft.main.push(key);
      else if (item.group === 'detail') draft.detail.push(key);
      else if (item.group === 'threeToFour') {
        draft.threeToFour = [...(draft.threeToFour || []), key];
      } else if (item.group === 'whiteBg') {
        draft.whiteBg = [...(draft.whiteBg || []), key];
      } else if (item.group === 'usp') {
        draft.usp = [...(draft.usp || []), key];
      }
    }

    const [sanitized] = sanitizeProducts(
      this.store,
      [draft],
      resolvedSlots.map((r) => r.asset),
    );
    this.store.saveProducts(
      [sanitized],
      resolvedSlots.map((r) => r.asset),
    );
    const issues = problems(sanitized, input.platform);
    return { product: sanitized, issues };
  }
}
