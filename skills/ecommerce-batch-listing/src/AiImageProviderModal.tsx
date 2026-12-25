import { useEffect, useState } from 'react';
import { Eye, EyeOff, LoaderCircle, Plus, Trash2 } from 'lucide-react';
import { Modal } from './components';
import type {
  ImageProviderPreset,
  ImageProviderPresetInput,
  ImageProviderProtocol,
  ImageProviderSettings,
} from './types';

const PROTOCOL_OPTIONS: {
  id: ImageProviderProtocol;
  label: string;
  defaultUrl: string;
  defaultModel: string;
  hint: string;
}[] = [
  {
    id: 'gemini',
    label: 'Google Gemini / Nano Banana 原生',
    defaultUrl: 'https://generativelanguage.googleapis.com/v1beta',
    defaultModel: 'gemini-2.5-flash-image-preview',
    hint: '调用 /models/{model}:generateContent，原生支持上传实拍图垫图及中文海报排版。',
  },
  {
    id: 'openai',
    label: 'OpenAI 兼容（中转站 / GPT-Image / Flux）',
    defaultUrl: 'https://api.openai.com/v1',
    defaultModel: 'gpt-image-1',
    hint: '无参考图走 /images/generations，有参考图自动走 /images/edits；兼容主流聚合中转站。',
  },
  {
    id: 'volcengine',
    label: '火山引擎方舟 · 即梦 Seedream',
    defaultUrl: 'https://ark.cn-beijing.volces.com/api/v3',
    defaultModel: 'doubao-seedream-3-0-t2i-250415',
    hint: '调用方舟 /images/generations，支持实拍参考图输入，国内直连稳定。',
  },
  {
    id: 'dashscope',
    label: '阿里云百炼 · 通义万相 Wanx（异步）',
    defaultUrl: 'https://dashscope.aliyuncs.com/api/v1',
    defaultModel: 'wanx2.1-t2i-plus',
    hint: '主进程自动处理 DashScope 异步提交、轮询结果与本地下载落盘。',
  },
];

function presetToInput(preset: ImageProviderPreset): ImageProviderPresetInput {
  return {
    id: preset.id,
    name: preset.name,
    protocol: preset.protocol,
    baseUrl: preset.baseUrl,
    model: preset.model,
    concurrency: preset.concurrency,
    apiKey: '',
    setActive: true,
  };
}

export function AiImageProviderModal({
  onClose,
  onSaved,
}: {
  onClose: () => void;
  onSaved?: (settings: ImageProviderSettings) => void;
}) {
  const [settings, setSettings] = useState<ImageProviderSettings | null>(null);
  const [input, setInput] = useState<ImageProviderPresetInput>({
    name: '',
    protocol: 'gemini',
    baseUrl: PROTOCOL_OPTIONS[0].defaultUrl,
    model: PROTOCOL_OPTIONS[0].defaultModel,
    concurrency: 2,
    apiKey: '',
    setActive: true,
  });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<'save' | 'test' | 'delete' | ''>('');
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  useEffect(() => {
    let alive = true;
    void window.desktop
      .aiImageConfigGet()
      .then((res) => {
        if (!alive) return;
        setSettings(res);
        const current = res.presets.find((p) => p.id === res.activeId) || res.presets[0];
        if (current) setInput(presetToInput(current));
      })
      .catch((e) => {
        if (alive) setError((e as Error).message);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const currentPreset = settings?.presets.find((p) => p.id === input.id);
  const protocolMeta = PROTOCOL_OPTIONS.find((o) => o.id === input.protocol) || PROTOCOL_OPTIONS[0];

  const selectPreset = (preset: ImageProviderPreset) => {
    setInput(presetToInput(preset));
    setVisible(false);
    setError('');
    setMessage('');
  };

  const startNewPreset = () => {
    setInput({
      id: undefined,
      name: '自定义生图渠道',
      protocol: 'openai',
      baseUrl: 'https://',
      model: 'gpt-image-1',
      concurrency: 2,
      apiKey: '',
      setActive: true,
    });
    setVisible(false);
    setError('');
    setMessage('');
  };

  const change = (patch: Partial<ImageProviderPresetInput>) => {
    setInput((prev) => ({ ...prev, ...patch }));
    setError('');
    setMessage('');
  };

  const handleProtocolChange = (protocol: ImageProviderProtocol) => {
    const nextMeta = PROTOCOL_OPTIONS.find((o) => o.id === protocol) || PROTOCOL_OPTIONS[0];
    const oldMeta = PROTOCOL_OPTIONS.find((o) => o.id === input.protocol);
    const shouldSwapUrl = !input.baseUrl || input.baseUrl === oldMeta?.defaultUrl;
    const shouldSwapModel = !input.model || input.model === oldMeta?.defaultModel;
    change({
      protocol,
      ...(shouldSwapUrl ? { baseUrl: nextMeta.defaultUrl } : {}),
      ...(shouldSwapModel ? { model: nextMeta.defaultModel } : {}),
    });
  };

  const perform = async (kind: 'save' | 'test' | 'delete') => {
    if (loading || busy) return;
    setBusy(kind);
    setError('');
    setMessage('');
    try {
      if (kind === 'save') {
        const next = await window.desktop.aiImageConfigSave({ ...input, setActive: true });
        setSettings(next);
        const active = next.presets.find((p) => p.id === next.activeId) || next.presets[0];
        if (active) setInput(presetToInput(active));
        setVisible(false);
        setMessage('生图渠道已保存并设为当前默认，API Key 已加密存入本机。');
        onSaved?.(next);
      } else if (kind === 'test') {
        const res = await window.desktop.aiImageConfigTest(input);
        setMessage(`${res.message}。当前填写的参数仍需点击「保存并启用」生效。`);
      } else if (kind === 'delete' && input.id) {
        const next = await window.desktop.aiImageConfigDelete(input.id);
        setSettings(next);
        const active = next.presets.find((p) => p.id === next.activeId) || next.presets[0];
        if (active) setInput(presetToInput(active));
        setMessage('已删除该生图渠道预设。');
        onSaved?.(next);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy('');
    }
  };

  return (
    <Modal
      title="AI 生图平台配置"
      subtitle="支持自行填写中转站或官方生图接口，API Key 仅使用系统密钥链加密保存于本机。"
      onClose={onClose}
      busy={!!busy}
      wide
      footer={
        <>
          <div className="button-group">
            {currentPreset && (settings?.presets.length || 0) > 1 ? (
              <button
                type="button"
                className="button danger"
                disabled={!!busy || loading}
                onClick={() => void perform('delete')}
              >
                <Trash2 size={14} strokeWidth={1.75} />
                删除预设
              </button>
            ) : (
              <span className="footer-note">密钥仅用于你填写的生图接口</span>
            )}
          </div>
          <div className="button-group">
            <button
              type="button"
              className="button"
              disabled={!!busy || loading}
              onClick={() => void perform('test')}
            >
              {busy === 'test' ? <LoaderCircle size={15} className="spin" /> : null}
              {busy === 'test' ? '正在验证…' : '验证连接'}
            </button>
            <button
              type="button"
              className="button primary"
              disabled={!!busy || loading}
              onClick={() => void perform('save')}
            >
              {busy === 'save' ? '正在保存…' : '保存并启用'}
            </button>
          </div>
        </>
      }
    >
      <div className="modal-body agent-settings">
        {loading ? <p role="status">正在读取生图平台配置…</p> : null}

        {settings ? (
          <div className="ai-preset-bar">
            {settings.presets.map((preset) => (
              <button
                key={preset.id}
                type="button"
                className={`ai-preset-chip ${input.id === preset.id ? 'active' : ''}`}
                onClick={() => selectPreset(preset)}
                disabled={!!busy}
              >
                <span>{preset.name}</span>
                {preset.keySaved ? <span className="ai-key-dot" title="已保存密钥" /> : null}
              </button>
            ))}
            <button
              type="button"
              className={`ai-preset-chip add ${!input.id ? 'active' : ''}`}
              onClick={startNewPreset}
              disabled={!!busy}
            >
              <Plus size={13} strokeWidth={2} />
              新增渠道
            </button>
          </div>
        ) : null}

        <fieldset disabled={!!busy || loading}>
          <div className="ai-form-row">
            <label>
              渠道显示名称
              <input
                autoComplete="off"
                placeholder="例如：Nano Banana 中转站"
                value={input.name}
                onChange={(e) => change({ name: e.target.value })}
              />
            </label>
            <label>
              接口协议适配
              <select
                value={input.protocol}
                onChange={(e) => handleProtocolChange(e.target.value as ImageProviderProtocol)}
              >
                {PROTOCOL_OPTIONS.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label>
            接口地址（Base URL）
            <input
              autoComplete="off"
              placeholder={protocolMeta.defaultUrl}
              value={input.baseUrl}
              onChange={(e) => change({ baseUrl: e.target.value })}
            />
            <small>{protocolMeta.hint}</small>
          </label>

          <div className="ai-form-row">
            <label>
              模型名称 / Endpoint ID
              <input
                autoComplete="off"
                placeholder={protocolMeta.defaultModel}
                value={input.model}
                onChange={(e) => change({ model: e.target.value })}
              />
            </label>
            <label>
              单批生图并发上限
              <select
                value={String(input.concurrency ?? 2)}
                onChange={(e) => change({ concurrency: Number(e.target.value) })}
              >
                <option value="1">1 张串行（防限频）</option>
                <option value="2">2 张并发（推荐）</option>
                <option value="3">3 张并发（更快）</option>
              </select>
            </label>
          </div>

          <label>
            API Key
            <div className="agent-key">
              <input
                type={visible ? 'text' : 'password'}
                autoComplete="new-password"
                placeholder={
                  currentPreset?.keySaved
                    ? '已加密保存，留空沿用当前密钥；填写新值将覆盖'
                    : '输入该生图平台的 API Key'
                }
                value={input.apiKey || ''}
                onChange={(e) => change({ apiKey: e.target.value })}
              />
              <button
                type="button"
                className="icon-button"
                aria-label={visible ? '隐藏 API Key' : '显示 API Key'}
                onClick={() => setVisible((v) => !v)}
              >
                {visible ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </label>
        </fieldset>

        {error ? (
          <div className="error-message" role="alert">
            {error}
          </div>
        ) : null}
        {message ? (
          <div className="notice" role="status">
            {message}
          </div>
        ) : null}
      </div>
    </Modal>
  );
}
