import { randomUUID } from 'node:crypto';
import type { Store } from './store';
import type {
  ImageProviderPreset,
  ImageProviderPresetInput,
  ImageProviderProtocol,
  ImageProviderSettings,
} from '../src/types';

export const AI_IMAGE_SETTINGS_ID = 'ai_image_providers';
const VALID_PROTOCOLS: readonly ImageProviderProtocol[] = [
  'openai',
  'gemini',
  'volcengine',
  'dashscope',
];

export type ResolvedImageProviderCredentials = {
  id: string;
  name: string;
  protocol: ImageProviderProtocol;
  baseUrl: string;
  model: string;
  concurrency: number;
  apiKey: string;
};

type StoredPreset = Omit<ImageProviderPreset, 'keySaved'>;
type StoredSettings = {
  activeId: string;
  presets: StoredPreset[];
};

const DEFAULT_PRESETS: StoredPreset[] = [
  {
    id: 'preset_gemini_default',
    name: 'Nano Banana（Gemini 原生）',
    protocol: 'gemini',
    baseUrl: 'https://generativelanguage.googleapis.com/v1beta',
    model: 'gemini-2.5-flash-image-preview',
    concurrency: 2,
    updatedAt: '2026-01-01T00:00:00.000Z',
  },
  {
    id: 'preset_openai_default',
    name: 'OpenAI 兼容中转站',
    protocol: 'openai',
    baseUrl: 'https://api.openai.com/v1',
    model: 'gpt-image-1',
    concurrency: 2,
    updatedAt: '2026-01-01T00:00:00.000Z',
  },
  {
    id: 'preset_volcengine_default',
    name: '火山引擎 · 即梦 Seedream',
    protocol: 'volcengine',
    baseUrl: 'https://ark.cn-beijing.volces.com/api/v3',
    model: 'doubao-seedream-3-0-t2i-250415',
    concurrency: 2,
    updatedAt: '2026-01-01T00:00:00.000Z',
  },
  {
    id: 'preset_dashscope_default',
    name: '阿里云百炼 · 通义万相 Wanx',
    protocol: 'dashscope',
    baseUrl: 'https://dashscope.aliyuncs.com/api/v1',
    model: 'wanx2.1-t2i-plus',
    concurrency: 2,
    updatedAt: '2026-01-01T00:00:00.000Z',
  },
];

export function isImageProviderProtocol(value: unknown): value is ImageProviderProtocol {
  return typeof value === 'string' && (VALID_PROTOCOLS as readonly string[]).includes(value);
}

export function clampProviderConcurrency(value: unknown): number {
  const n = Number(value);
  if (!Number.isFinite(n)) return 2;
  return Math.max(1, Math.min(3, Math.round(n)));
}

export function validateImageProviderUrl(raw: unknown): string {
  if (typeof raw !== 'string' || !raw.trim()) {
    throw new Error('请填写有效的生图平台接口地址');
  }
  let u: URL;
  try {
    u = new URL(raw.trim());
  } catch {
    throw new Error('生图平台接口地址格式不正确');
  }
  const local = ['127.0.0.1', 'localhost', '[::1]'].includes(u.hostname);
  if (u.username || u.password) {
    throw new Error('接口地址不能包含用户名或密码凭据');
  }
  if (u.search || u.hash) {
    throw new Error('接口地址不应包含查询参数或锚点');
  }
  if (u.protocol !== 'https:' && !(u.protocol === 'http:' && local)) {
    throw new Error('云端生图接口需要 HTTPS；本机代理可使用 http://127.0.0.1');
  }
  return u.toString().replace(/\/+$/, '');
}

export function validateModelName(raw: unknown): string {
  if (typeof raw !== 'string') throw new Error('请填写有效的模型名称');
  const model = raw.trim();
  if (!model || model.length > 160 || /[\r\n\x00]/.test(model)) {
    throw new Error('请填写有效的模型名称');
  }
  return model;
}

export function validateApiKey(raw: unknown): string {
  if (raw === undefined || raw === null) return '';
  if (typeof raw !== 'string') throw new Error('API Key 格式不正确');
  const key = raw.trim();
  if (key.length > 4096 || /[\r\n\x00]/.test(key)) {
    throw new Error('API Key 格式不正确');
  }
  return key;
}

export class AiImageConfigService {
  constructor(
    private store: Store,
    private encrypt: (plain: string) => Promise<string>,
    private decrypt: (cipher: string) => Promise<string> | string,
  ) {}

  private async readRaw(): Promise<{ data: StoredSettings; secrets: Record<string, string> }> {
    const row = this.store.setting<StoredSettings>(AI_IMAGE_SETTINGS_ID);
    const presets: StoredPreset[] =
      row?.value?.presets && Array.isArray(row.value.presets) && row.value.presets.length
        ? row.value.presets.map((p) => ({
            id: String(p.id),
            name: String(p.name),
            protocol: isImageProviderProtocol(p.protocol) ? p.protocol : 'openai',
            baseUrl: String(p.baseUrl),
            model: String(p.model),
            concurrency: clampProviderConcurrency(p.concurrency),
            updatedAt: String(p.updatedAt || new Date().toISOString()),
          }))
        : DEFAULT_PRESETS.map((p) => ({ ...p }));
    const activeId =
      row?.value?.activeId && presets.some((p) => p.id === row.value.activeId)
        ? row.value.activeId
        : presets[0].id;

    let secrets: Record<string, string> = {};
    if (row?.secret) {
      try {
        const plain = await this.decrypt(row.secret);
        const parsed = JSON.parse(plain);
        if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
          for (const [k, v] of Object.entries(parsed)) {
            if (typeof v === 'string' && v) secrets[k] = v;
          }
        }
      } catch {
        secrets = {};
      }
    }
    return { data: { activeId, presets }, secrets };
  }

  private async persist(data: StoredSettings, secrets: Record<string, string>): Promise<void> {
    const cleanSecrets: Record<string, string> = {};
    const validIds = new Set(data.presets.map((p) => p.id));
    for (const [id, key] of Object.entries(secrets)) {
      if (validIds.has(id) && key) cleanSecrets[id] = key;
    }
    const encrypted = Object.keys(cleanSecrets).length
      ? await this.encrypt(JSON.stringify(cleanSecrets))
      : '';
    this.store.saveSetting(AI_IMAGE_SETTINGS_ID, data, encrypted);
  }

  private toPublic(data: StoredSettings, secrets: Record<string, string>): ImageProviderSettings {
    return {
      activeId: data.activeId,
      presets: data.presets.map((p) => ({
        ...p,
        keySaved: Boolean(secrets[p.id]),
      })),
    };
  }

  async getSettings(): Promise<ImageProviderSettings> {
    const { data, secrets } = await this.readRaw();
    return this.toPublic(data, secrets);
  }

  async savePreset(input: ImageProviderPresetInput): Promise<ImageProviderSettings> {
    if (!input || typeof input !== 'object') throw new Error('生图平台配置不正确');
    if (!isImageProviderProtocol(input.protocol)) {
      throw new Error('不支持的生图接口协议');
    }
    const name = String(input.name || '')
      .trim()
      .slice(0, 60);
    if (!name) throw new Error('请填写渠道名称');
    const baseUrl = validateImageProviderUrl(input.baseUrl);
    const model = validateModelName(input.model);
    const apiKey = validateApiKey(input.apiKey);
    const concurrency = clampProviderConcurrency(input.concurrency);

    const { data, secrets } = await this.readRaw();
    const id =
      typeof input.id === 'string' && input.id.trim()
        ? input.id.trim()
        : `preset_${randomUUID().slice(0, 8)}`;
    const nextPreset: StoredPreset = {
      id,
      name,
      protocol: input.protocol,
      baseUrl,
      model,
      concurrency,
      updatedAt: new Date().toISOString(),
    };

    const idx = data.presets.findIndex((p) => p.id === id);
    const presets = [...data.presets];
    if (idx >= 0) presets[idx] = nextPreset;
    else {
      if (presets.length >= 20) throw new Error('最多保存 20 套生图渠道预设');
      presets.push(nextPreset);
    }
    if (apiKey) secrets[id] = apiKey;

    const activeId = input.setActive ? id : data.activeId;
    const nextData: StoredSettings = {
      activeId: presets.some((p) => p.id === activeId) ? activeId : presets[0].id,
      presets,
    };
    await this.persist(nextData, secrets);
    return this.toPublic(nextData, secrets);
  }

  async setActive(id: string): Promise<ImageProviderSettings> {
    const { data, secrets } = await this.readRaw();
    if (!data.presets.some((p) => p.id === id)) {
      throw new Error('所选生图渠道不存在');
    }
    const nextData: StoredSettings = { ...data, activeId: id };
    await this.persist(nextData, secrets);
    return this.toPublic(nextData, secrets);
  }

  async deletePreset(id: string): Promise<ImageProviderSettings> {
    const { data, secrets } = await this.readRaw();
    if (data.presets.length <= 1) {
      throw new Error('至少需要保留 1 套生图渠道预设');
    }
    const presets = data.presets.filter((p) => p.id !== id);
    delete secrets[id];
    const nextData: StoredSettings = {
      activeId: presets.some((p) => p.id === data.activeId) ? data.activeId : presets[0].id,
      presets,
    };
    await this.persist(nextData, secrets);
    return this.toPublic(nextData, secrets);
  }

  async resolveCredentials(
    id?: string,
    override?: Partial<ImageProviderPresetInput>,
  ): Promise<ResolvedImageProviderCredentials> {
    const { data, secrets } = await this.readRaw();
    const targetId = id || override?.id || data.activeId;
    const found = data.presets.find((p) => p.id === targetId);

    const protocol = override?.protocol ?? found?.protocol;
    if (!isImageProviderProtocol(protocol)) throw new Error('请先配置生图渠道协议');
    const baseUrl = validateImageProviderUrl(override?.baseUrl ?? found?.baseUrl);
    const model = validateModelName(override?.model ?? found?.model);
    const name = String(override?.name ?? found?.name ?? model).trim() || model;
    const concurrency = clampProviderConcurrency(override?.concurrency ?? found?.concurrency);
    const providedKey = validateApiKey(override?.apiKey);
    const apiKey = providedKey || (found ? secrets[found.id] || '' : '');
    if (!apiKey) {
      throw new Error(`渠道「${name}」尚未填写 API Key，请先在「配置生图平台」中填写并保存`);
    }
    return {
      id: found?.id || targetId || 'adhoc',
      name,
      protocol,
      baseUrl,
      model,
      concurrency,
      apiKey,
    };
  }
}
