import fs from 'node:fs/promises';
import { ExecutionError } from './execution';

export type AxNode = {
  role?: string;
  name?: string;
  value?: string;
  ref?: string;
  checked?: boolean | string;
  children?: AxNode[];
};

type RawAxNode = {
  nodeId: string;
  ignored?: boolean;
  role?: { value?: string };
  name?: { value?: string };
  value?: { value?: string };
  backendDOMNodeId?: number;
  properties?: { name?: string; value?: { value?: unknown } }[];
  childIds?: string[];
};

type SocketLike = {
  readyState?: number;
  addEventListener(event: string, listener: (ev?: any) => void): void;
  send(data: string): void;
  close(): void;
};

type NetworkEntry = {
  requestId: string;
  url: string;
  method: string;
  requestBody?: string;
  status?: number;
  completed: boolean;
};

const ROLE_MAP: Record<string, string> = {
  rootwebarea: 'document',
  statictext: 'text',
  genericcontainer: 'generic',
  textfield: 'textbox',
  textfieldwithcombobox: 'combobox',
  comboboxgrouping: 'combobox',
  comboboxmenubutton: 'combobox',
  listboxoption: 'option',
  menuitemcheckbox: 'menuitem',
  menuitemradio: 'menuitem',
  popupbutton: 'button',
  togglebutton: 'button',
  pushbutton: 'button',
  radiobutton: 'radio',
  checkbox: 'checkbox',
  tableheadercontainer: 'rowgroup',
  columnheader: 'columnheader',
  rowheader: 'rowheader',
};

function normalizeAxRole(raw?: string): string {
  const key = String(raw || '')
    .trim()
    .toLowerCase();
  return ROLE_MAP[key] || key;
}

/** 将 CDP Accessibility.getFullAXTree 的扁平节点数组组装为 BrowserBridge 兼容树。 */
export function buildAxTree(nodes: RawAxNode[]): AxNode[] {
  const byId = new Map<string, RawAxNode>();
  const referenced = new Set<string>();
  for (const n of nodes || []) {
    if (!n?.nodeId) continue;
    byId.set(n.nodeId, n);
    for (const cid of n.childIds || []) referenced.add(cid);
  }
  const visited = new Set<string>();
  const convert = (nodeId: string): AxNode[] => {
    if (visited.has(nodeId)) return [];
    visited.add(nodeId);
    const raw = byId.get(nodeId);
    if (!raw) return [];
    const children = (raw.childIds || []).flatMap((cid) => convert(cid));
    if (raw.ignored) return children;
    const role = normalizeAxRole(raw.role?.value);
    const name = typeof raw.name?.value === 'string' ? raw.name.value : undefined;
    const value = typeof raw.value?.value === 'string' ? raw.value.value : undefined;
    const checkedProp = raw.properties?.find((p) => p.name === 'checked')?.value?.value;
    const checked =
      typeof checkedProp === 'boolean' || typeof checkedProp === 'string' ? checkedProp : undefined;
    const node: AxNode = {
      ...(role ? { role } : {}),
      ...(name !== undefined ? { name } : {}),
      ...(value !== undefined ? { value } : {}),
      ...(typeof raw.backendDOMNodeId === 'number' ? { ref: `ax:${raw.backendDOMNodeId}` } : {}),
      ...(checked !== undefined ? { checked } : {}),
      ...(children.length ? { children } : {}),
    };
    return [node];
  };
  const roots = [...byId.keys()].filter((id) => !referenced.has(id));
  const start = roots.length ? roots : nodes?.[0]?.nodeId ? [nodes[0].nodeId] : [];
  return start.flatMap((id) => convert(id));
}

function stableTabId(targetId: string): number {
  let hash = 0;
  for (let i = 0; i < targetId.length; i++) {
    hash = (hash * 31 + targetId.charCodeAt(i)) | 0;
  }
  return Math.abs(hash) || 1;
}

const delay = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/**
 * 纯 Node 原生 WebSocket CDP 传输层。
 *
 * 完整实现 BrowserBridge 所需的全部 12 个动作，供比特浏览器（BitBrowser）等
 * 暴露标准 CDP WebSocket 的隔离浏览器直连使用，零第三方依赖。
 */
export class CdpTransport {
  private ws?: SocketLike;
  private seq = 0;
  private pending = new Map<
    number,
    { resolve: (value: any) => void; reject: (error: Error) => void; timer: NodeJS.Timeout }
  >();
  private currentTargetId = '';
  private currentSessionId = '';
  private recordingNetwork = false;
  private networkLog = new Map<string, NetworkEntry>();
  private closed = false;

  constructor(
    readonly wsUrl: string,
    private readonly createSocket: (url: string) => SocketLike = (url) =>
      new WebSocket(url) as unknown as SocketLike,
  ) {}

  get connected(): boolean {
    return Boolean(this.ws && !this.closed && this.ws.readyState === 1);
  }

  async connect(timeoutMs = 10000): Promise<void> {
    if (this.connected) return;
    this.closed = false;
    await new Promise<void>((resolve, reject) => {
      const ws = this.createSocket(this.wsUrl);
      this.ws = ws;
      let settled = false;
      const timer = setTimeout(() => {
        if (settled) return;
        settled = true;
        reject(new ExecutionError('browser_unavailable', '连接浏览器 CDP 调试端口超时'));
      }, timeoutMs);

      ws.addEventListener('open', () => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        resolve();
      });

      ws.addEventListener('message', (ev: { data?: unknown }) => {
        let msg: Record<string, any>;
        try {
          msg = JSON.parse(String(ev?.data ?? ''));
        } catch {
          return;
        }
        if (typeof msg.id === 'number' && this.pending.has(msg.id)) {
          const entry = this.pending.get(msg.id)!;
          this.pending.delete(msg.id);
          clearTimeout(entry.timer);
          if (msg.error) {
            entry.reject(new Error(msg.error.message || `CDP error ${msg.error.code}`));
          } else {
            entry.resolve(msg.result);
          }
          return;
        }
        if (typeof msg.method === 'string') {
          this.handleEvent(msg.method, msg.params || {}, msg.sessionId);
        }
      });

      ws.addEventListener('close', () => {
        this.closed = true;
        this.currentSessionId = '';
        this.currentTargetId = '';
        for (const [, entry] of this.pending) {
          clearTimeout(entry.timer);
          entry.reject(
            new ExecutionError(
              'browser_unavailable',
              '浏览器 CDP 连接已断开，请确认浏览器窗口未关闭',
            ),
          );
        }
        this.pending.clear();
      });

      ws.addEventListener('error', () => {
        if (!settled) {
          settled = true;
          clearTimeout(timer);
          reject(
            new ExecutionError(
              'browser_unavailable',
              '无法连接到浏览器 CDP 调试端口，请确认窗口已启动',
            ),
          );
        }
      });
    });
  }

  close() {
    this.closed = true;
    this.currentSessionId = '';
    this.currentTargetId = '';
    this.networkLog.clear();
    try {
      this.ws?.close();
    } catch {
      /* ignore */
    }
    this.ws = undefined;
  }

  private handleEvent(method: string, params: Record<string, any>, sessionId?: string) {
    if (
      method === 'Target.detachedFromTarget' &&
      params.sessionId &&
      params.sessionId === this.currentSessionId
    ) {
      this.currentSessionId = '';
      this.currentTargetId = '';
      return;
    }
    if (
      method === 'Target.targetDestroyed' &&
      params.targetId &&
      params.targetId === this.currentTargetId
    ) {
      this.currentSessionId = '';
      this.currentTargetId = '';
      return;
    }
    if (!this.recordingNetwork) return;
    if (sessionId && this.currentSessionId && sessionId !== this.currentSessionId) return;

    if (method === 'Network.requestWillBeSent' && params.requestId) {
      const requestId = String(params.requestId);
      const req = params.request || {};
      if (this.networkLog.size >= 400) {
        const oldest = this.networkLog.keys().next().value;
        if (oldest) this.networkLog.delete(oldest);
      }
      this.networkLog.set(requestId, {
        requestId,
        url: String(req.url || ''),
        method: String(req.method || 'GET'),
        requestBody: typeof req.postData === 'string' ? req.postData : undefined,
        completed: false,
      });
    } else if (method === 'Network.responseReceived' && params.requestId) {
      const existing = this.networkLog.get(String(params.requestId));
      if (existing) {
        existing.status =
          typeof params.response?.status === 'number' ? params.response.status : undefined;
        if (params.response?.url) existing.url = String(params.response.url);
      }
    } else if (method === 'Network.loadingFinished' && params.requestId) {
      const existing = this.networkLog.get(String(params.requestId));
      if (existing) existing.completed = true;
    }
  }

  private send<T = any>(
    method: string,
    params: Record<string, unknown> = {},
    sessionId?: string,
    timeoutMs = 30000,
  ): Promise<T> {
    if (!this.ws || this.closed) {
      return Promise.reject(
        new ExecutionError('browser_unavailable', '浏览器 CDP 连接已断开，请重试'),
      );
    }
    return new Promise<T>((resolve, reject) => {
      const id = ++this.seq;
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(`CDP 命令超时：${method}`));
      }, timeoutMs);
      this.pending.set(id, { resolve, reject, timer });
      const payload: Record<string, unknown> = { id, method, params };
      if (sessionId) payload.sessionId = sessionId;
      try {
        this.ws!.send(JSON.stringify(payload));
      } catch (error) {
        this.pending.delete(id);
        clearTimeout(timer);
        reject(error instanceof Error ? error : new Error(String(error)));
      }
    });
  }

  private requireSession(): string {
    if (!this.currentSessionId) {
      throw new Error(`No tab with given id ${stableTabId(this.currentTargetId || '0')}`);
    }
    return this.currentSessionId;
  }

  private async attachTarget(targetId: string, timeoutMs: number): Promise<string> {
    if (this.currentTargetId === targetId && this.currentSessionId) {
      return this.currentSessionId;
    }
    const { sessionId } = await this.send<{ sessionId: string }>(
      'Target.attachToTarget',
      { targetId, flatten: true },
      undefined,
      timeoutMs,
    );
    this.currentTargetId = targetId;
    this.currentSessionId = sessionId;
    if (this.recordingNetwork) {
      await this.send('Network.enable', {}, sessionId, timeoutMs).catch(() => {});
    }
    return sessionId;
  }

  private async getPageTargets(timeoutMs: number) {
    const { targetInfos } = await this.send<{
      targetInfos?: { targetId: string; type: string; title: string; url: string }[];
    }>('Target.getTargets', {}, undefined, timeoutMs);
    return (targetInfos || []).filter((t) => t.type === 'page');
  }

  private async evalOnSession<T = unknown>(
    sessionId: string,
    expression: string,
    timeoutMs: number,
  ): Promise<T> {
    const res = await this.send<{
      result?: { value?: unknown };
      exceptionDetails?: { text?: string; exception?: { description?: string } };
    }>(
      'Runtime.evaluate',
      { expression, returnByValue: true, awaitPromise: true },
      sessionId,
      timeoutMs,
    );
    if (res.exceptionDetails) {
      throw new Error(
        res.exceptionDetails.exception?.description ||
          res.exceptionDetails.text ||
          '页面脚本执行异常',
      );
    }
    return res.result?.value as T;
  }

  private async clickSelector(sessionId: string, selector: string, timeoutMs: number) {
    if (selector.startsWith('ax:')) {
      const backendNodeId = Number(selector.slice(3));
      if (!Number.isInteger(backendNodeId) || backendNodeId <= 0) {
        throw new Error(`无效控件引用：${selector}`);
      }
      const { object } = await this.send<{ object?: { objectId?: string } }>(
        'DOM.resolveNode',
        { backendNodeId },
        sessionId,
        timeoutMs,
      );
      if (!object?.objectId) throw new Error(`页面控件已失效：${selector}`);
      const res = await this.send<{
        exceptionDetails?: { text?: string; exception?: { description?: string } };
      }>(
        'Runtime.callFunctionOn',
        {
          objectId: object.objectId,
          functionDeclaration: `function() {
            if (typeof this.scrollIntoView === 'function') this.scrollIntoView({ block: 'center', inline: 'center' });
            if (typeof this.click === 'function') { this.click(); return true; }
            this.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }));
            return true;
          }`,
          returnByValue: true,
        },
        sessionId,
        timeoutMs,
      );
      if (res.exceptionDetails) {
        throw new Error(
          res.exceptionDetails.exception?.description ||
            res.exceptionDetails.text ||
            '点击控件失败',
        );
      }
      return;
    }

    const clicked = await this.evalOnSession<boolean>(
      sessionId,
      `(() => {
        const el = document.querySelector(${JSON.stringify(selector)});
        if (!el) return false;
        if (typeof el.scrollIntoView === 'function') el.scrollIntoView({ block: 'center', inline: 'center' });
        if (typeof el.click === 'function') el.click();
        else el.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }));
        return true;
      })()`,
      timeoutMs,
    );
    if (!clicked) throw new Error(`未找到可点击元素：${selector}`);
  }

  private async fillSelector(
    sessionId: string,
    selector: string,
    value: string,
    timeoutMs: number,
  ) {
    const filled = await this.evalOnSession<boolean>(
      sessionId,
      `(() => {
        const el = document.querySelector(${JSON.stringify(selector)});
        if (!el) return false;
        el.focus();
        const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
        const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
        if (setter) setter.call(el, ${JSON.stringify(value)});
        else el.value = ${JSON.stringify(value)};
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
        return true;
      })()`,
      timeoutMs,
    );
    if (!filled) throw new Error(`未找到可填写元素：${selector}`);
  }

  /** 执行与 BrowserBridge.call 完全同构的动作分发。 */
  async call<T = unknown>(
    action: string,
    args: Record<string, unknown> = {},
    timeoutMs = 45000,
  ): Promise<T> {
    await this.connect(Math.min(timeoutMs, 10000));

    switch (action) {
      case 'list_tabs': {
        const pages = await this.getPageTargets(timeoutMs);
        return {
          tabs: pages.map((p) => ({
            tabId: stableTabId(p.targetId),
            targetId: p.targetId,
            title: p.title,
            url: p.url,
          })),
        } as T;
      }

      case 'find_tab': {
        const query = String(args.url || '').trim();
        const pages = await this.getPageTargets(timeoutMs);
        const match = pages.find((p) => (query ? p.url.includes(query) : true));
        if (!match) {
          throw new Error(
            args.active
              ? `find_tab(active:true): no foreground tab matching ${query}`
              : `find_tab: no tab matching ${query}`,
          );
        }
        await this.attachTarget(match.targetId, timeoutMs);
        return {
          success: true,
          url: match.url,
          tabId: stableTabId(match.targetId),
        } as T;
      }

      case 'navigate': {
        const url = String(args.url || '').trim();
        if (!url) throw new Error('导航地址不能为空');
        let sessionId: string;
        let targetId: string;
        if (args.newTab || !this.currentSessionId) {
          const created = await this.send<{ targetId: string }>(
            'Target.createTarget',
            { url },
            undefined,
            timeoutMs,
          );
          targetId = created.targetId;
          sessionId = await this.attachTarget(targetId, timeoutMs);
        } else {
          targetId = this.currentTargetId;
          sessionId = this.currentSessionId;
          await this.send('Page.navigate', { url }, sessionId, timeoutMs);
        }
        // 等待目标页脱离 about:blank 并完成基础文档载入（最多 8 秒，避免刚跳转立即 eval 读旧页）。
        const settleDeadline = Date.now() + Math.min(timeoutMs, 8000);
        let finalUrl = url;
        while (Date.now() < settleDeadline) {
          try {
            const state = await this.evalOnSession<{ ready: string; href: string }>(
              sessionId,
              `({ ready: document.readyState, href: location.href })`,
              3000,
            );
            if (state?.href && state.href !== 'about:blank') {
              finalUrl = state.href;
              if (state.ready !== 'loading') break;
            }
          } catch {
            /* navigating */
          }
          await delay(150);
        }
        return {
          success: true,
          url: finalUrl,
          tabId: stableTabId(targetId),
        } as T;
      }

      case 'close_tab': {
        const targetId = this.currentTargetId;
        this.currentSessionId = '';
        this.currentTargetId = '';
        if (targetId) {
          await this.send(
            'Target.closeTarget',
            { targetId },
            undefined,
            Math.min(timeoutMs, 10000),
          ).catch(() => {});
        }
        return { success: true } as T;
      }

      case 'evaluate': {
        const sessionId = this.requireSession();
        const code = String(args.code || '');
        const value = await this.evalOnSession(sessionId, code, timeoutMs);
        return { value } as T;
      }

      case 'snapshot': {
        const sessionId = this.requireSession();
        await this.send('Accessibility.enable', {}, sessionId, timeoutMs).catch(() => {});
        const [ax, url] = await Promise.all([
          this.send<{ nodes?: RawAxNode[] }>(
            'Accessibility.getFullAXTree',
            {},
            sessionId,
            timeoutMs,
          ),
          this.evalOnSession<string>(sessionId, 'location.href', timeoutMs).catch(() => ''),
        ]);
        return {
          url: url || '',
          tree: buildAxTree(ax?.nodes || []),
        } as T;
      }

      case 'click': {
        const sessionId = this.requireSession();
        const selector = String(args.selector || '');
        if (!selector) throw new Error('缺少点击选择器');
        await this.clickSelector(sessionId, selector, timeoutMs);
        return { success: true } as T;
      }

      case 'fill': {
        const sessionId = this.requireSession();
        const selector = String(args.selector || '');
        const value = String(args.value ?? '');
        if (!selector) throw new Error('缺少填写选择器');
        await this.fillSelector(sessionId, selector, value, timeoutMs);
        return { success: true } as T;
      }

      case 'upload': {
        const sessionId = this.requireSession();
        const selector = String(args.selector || '');
        const files = Array.isArray(args.files)
          ? args.files.filter((f): f is string => typeof f === 'string' && f.trim() !== '')
          : [];
        if (!selector || !files.length) throw new Error('缺少文件上传选择器或文件路径');
        const doc = await this.send<{ root?: { nodeId?: number } }>(
          'DOM.getDocument',
          { depth: 0 },
          sessionId,
          timeoutMs,
        );
        const rootId = doc?.root?.nodeId;
        if (!rootId) throw new Error('未能读取页面文档根节点');
        const found = await this.send<{ nodeId?: number }>(
          'DOM.querySelector',
          { nodeId: rootId, selector },
          sessionId,
          timeoutMs,
        );
        if (!found?.nodeId) throw new Error(`找不到图片上传控件：${selector}`);
        await this.send(
          'DOM.setFileInputFiles',
          { nodeId: found.nodeId, files },
          sessionId,
          timeoutMs,
        );
        return { success: true } as T;
      }

      case 'network': {
        const sessionId = this.requireSession();
        const cmd = String(args.cmd || '');
        if (cmd === 'start') {
          this.networkLog.clear();
          this.recordingNetwork = true;
          await this.send('Network.enable', {}, sessionId, timeoutMs);
          return { success: true } as T;
        }
        if (cmd === 'stop') {
          this.recordingNetwork = false;
          return { success: true } as T;
        }
        if (cmd === 'list') {
          const filter = typeof args.filter === 'string' ? args.filter : '';
          const requests = [...this.networkLog.values()].filter((r) =>
            filter ? r.url.includes(filter) : true,
          );
          return { requests } as T;
        }
        if (cmd === 'detail') {
          const requestId = String(args.requestId || '');
          const meta = this.networkLog.get(requestId);
          const res = await this.send<{ body?: string; base64Encoded?: boolean }>(
            'Network.getResponseBody',
            { requestId },
            sessionId,
            timeoutMs,
          );
          const body =
            res?.base64Encoded && typeof res.body === 'string'
              ? Buffer.from(res.body, 'base64').toString('utf8')
              : String(res?.body ?? '');
          return {
            requestId,
            url: meta?.url || '',
            status: meta?.status,
            requestBody: meta?.requestBody,
            body,
            responseBody: body,
          } as T;
        }
        throw new Error(`不支持的 network 命令：${cmd}`);
      }

      case 'screenshot': {
        const sessionId = this.requireSession();
        const format = args.format === 'jpeg' ? 'jpeg' : 'png';
        const res = await this.send<{ data?: string }>(
          'Page.captureScreenshot',
          { format },
          sessionId,
          timeoutMs,
        );
        const bytes = Buffer.from(String(res?.data || ''), 'base64');
        if (typeof args.path === 'string' && args.path) {
          await fs.writeFile(args.path, bytes);
        }
        return { success: true, bytes: bytes.length } as T;
      }

      case 'cdp': {
        const method = String(args.method || '');
        const params =
          args.params && typeof args.params === 'object'
            ? (args.params as Record<string, unknown>)
            : {};
        if (!method) throw new Error('缺少 CDP 方法名');
        const sessionId = this.currentSessionId || undefined;
        return await this.send<T>(method, params, sessionId, timeoutMs);
      }

      default:
        throw new Error(`CDP 驱动不支持动作：${action}`);
    }
  }
}
