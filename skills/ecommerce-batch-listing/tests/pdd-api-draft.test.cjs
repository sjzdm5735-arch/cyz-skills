const test = require('node:test');
const assert = require('node:assert/strict');
const {
  apiCents,
  apiInvoice,
  apiInstallPair,
  apiSrvTemplates,
  apiRim,
  apiInstallType,
  apiCategory,
  apiProperties,
  parsePddShippingSeconds,
  assertApiMatrix,
  apiSkuMatches,
  parseSpecModule,
  matchSpecModuleProperty,
  pickSpecModuleValue,
  resolveSpecParent,
  apiSpecModuleMatches,
  PddApiDraft,
} = require('../dist-electron/electron/platforms/pdd-api-draft.js');

const product = () => ({
  code: '0001',
  title: '测试商品',
  category: '末级类目',
  brand: '',
  material: '',
  audience: '',
  foldable: '',
  reference: '6.00',
  discount: '',
  shipping: '48小时发货及揽收',
  freight: '运费模板',
  attributes: [],
  images: {},
  main: [],
  detail: [],
  skus: [
    {
      options: [{ name: '颜色', value: '红' }],
      group: '4.01',
      single: '5.02',
      stock: '0',
      code: '0001',
    },
    {
      options: [{ name: '颜色', value: '蓝' }],
      group: '4.03',
      single: '5.04',
      stock: '2000',
      code: '0002',
    },
  ],
});
const savedSkus = () => [
  {
    spec: [{ parent_name: '颜色', spec_name: '蓝' }],
    multi_price: 403,
    price: 504,
    quantity: 0,
    quantity_delta: 2000,
    out_sku_sn: '0002',
  },
  {
    spec: [{ parent_name: '颜色', spec_name: '红' }],
    multi_price: 401,
    price: 502,
    quantity: 0,
    quantity_delta: 0,
    out_sku_sn: '0001',
  },
];

test('API金额按分转换，不接受额外小数或隐式格式', () => {
  assert.equal(apiCents('0.29'), 29);
  assert.equal(apiCents('00119.99'), 11999);
  for (const value of ['-1', '1.001', '1e2', '', ' 1']) assert.throws(() => apiCents(value));
});
test('API类目按可用末级名称匹配，重复编号去重，多路径按完整路径或明确人群消歧', () => {
  const c = {
    optional: true,
    cat_id_1: 1,
    cat_name_1: '一级',
    cat_id_2: 2,
    cat_name_2: '末级类目',
  };
  assert.equal(apiCategory({ cat_info_v2_lists: [c, { ...c }] }, '旧路径 > 末级类目').id, 2);
  assert.throws(() => apiCategory({ cat_info_v2_lists: [c, { ...c, cat_id_1: 3 }] }, '末级类目'));
  assert.throws(
    () => apiCategory({ cat_info_v2_lists: [{ ...c, optional: false }] }, '末级类目'),
    /无权发布类目/,
  );

  const menJacket = {
    optional: true,
    cat_id_1: 10,
    cat_name_1: '服饰箱包',
    cat_id_2: 11,
    cat_name_2: '男装',
    cat_id_3: 101,
    cat_name_3: '夹克',
  };
  const womenJacket = {
    optional: true,
    cat_id_1: 10,
    cat_name_1: '服饰箱包',
    cat_id_2: 12,
    cat_name_2: '女装',
    cat_id_3: 102,
    cat_name_3: '夹克',
  };
  const kidsJacket = {
    optional: true,
    cat_id_1: 20,
    cat_name_1: '母婴',
    cat_id_2: 21,
    cat_name_2: '童装',
    cat_id_3: 103,
    cat_name_3: '夹克',
  };
  const payload = { cat_info_v2_lists: [menJacket, womenJacket, kidsJacket] };
  assert.equal(apiCategory(payload, '服饰箱包 > 男装 > 夹克').id, 101);
  assert.equal(apiCategory(payload, '男装 > 夹克').id, 101);
  assert.equal(apiCategory(payload, '男装 > 夹克 > 夹克').id, 101);
  assert.equal(
    apiCategory(payload, '夹克', {
      title: '男士夹克春季立领拉链外套字母刺绣宽松长袖松紧袖口休闲通勤上衣',
    }).id,
    101,
  );
  assert.equal(apiCategory(payload, '夹克', { title: '女童夹克春秋外套' }).id, 103);
  assert.throws(
    () => apiCategory(payload, '夹克', { title: '情侣男女同款夹克外套' }),
    /服饰箱包 > 男装 > 夹克/,
  );
  assert.throws(() => apiCategory(payload, '夹克'), /填写完整路径/);
});
test('API拒绝不完整或重复的规格矩阵，不会增补可买组合', () => {
  const p = product();
  assert.doesNotThrow(() => assertApiMatrix(p));
  p.skus[0].options.push({ name: '容量', value: '大' });
  p.skus[1].options.push({ name: '容量', value: '小' });
  assert.throws(() => assertApiMatrix(p));
  const duplicate = product();
  duplicate.skus[1].options[0].value = '红';
  assert.throws(() => assertApiMatrix(duplicate));
});
test('API属性由当前模板映射，缺必填项或含歧义选项时停止', () => {
  const p = product();
  p.brand = '品牌A';
  const template = {
    modules: [
      {
        id: 10,
        propertys: [
          {
            id: 20,
            pid: 5,
            ref_pid: 30,
            name_alias: '品牌',
            required: true,
            control_type: 1,
            values: { content: [{ vid: 40, value: '品牌A' }] },
          },
        ],
      },
    ],
  };
  assert.equal(apiProperties(p, template)[0].vid, 40);
  p.brand = '';
  assert.throws(() => apiProperties(p, template));
  p.brand = '品牌A';
  template.modules[0].propertys[0].values.content.push({ vid: 41, value: '品牌A' });
  assert.throws(() => apiProperties(p, template));
});
test('API规格按名称值匹配，保留编码前导零和真实零库存', () => {
  const p = product(),
    actual = savedSkus();
  assert.equal(apiSkuMatches(p, actual, {}), true);
  actual[1].quantity_delta = undefined;
  assert.equal(apiSkuMatches(p, actual, {}), false);
  actual[1].quantity_delta = 0;
  actual[0].quantity = 5;
  assert.equal(apiSkuMatches(p, actual, {}), false);
  actual[0].quantity = 0;
  actual[1].out_sku_sn = '1';
  assert.equal(apiSkuMatches(p, actual, {}), false);
});
test('检测到关联类目属性的规格时保留原编号，重试不重新创建或保存', async () => {
  const task = { productSnapshot: product() };
  const routes = [];
  const bridge = {
    async eval(code) {
      const route = code.match(/"route":"([^"]+)"/)[1];
      routes.push(route);
      if (route.endsWith('/search/categories/v2'))
        return {
          ok: true,
          value: {
            cat_info_v2_lists: [{ optional: true, cat_id_1: 2, cat_name_1: '末级类目' }],
          },
        };
      if (route.endsWith('/commit/create_new'))
        return { ok: true, value: { goods_id: 123, goods_commit_id: 456 } };
      if (route.endsWith('/commit/detail'))
        return { ok: true, value: { goods_id: 123, id: 456, sku: [] } };
      assert.equal(route, '/draco-ms/mms/template/mall');
      return { ok: true, value: { spec_module: { fixture: true } } };
    },
  };
  const adapter = new PddApiDraft(bridge, '/unused', async () => {});
  const shop = { name: '店铺', account: '店铺:子账号' };
  const context = {
    guard() {},
    patch(values) {
      Object.assign(task, values);
    },
    async step(_name, work) {
      return work();
    },
  };
  for (let i = 0; i < 2; i++) {
    await assert.rejects(
      () => adapter.execute(task, shop, context),
      (error) => error.code === 'unsupported_category_spec' && /原商品编号 123/.test(error.message),
    );
  }
  assert.equal(routes.filter((route) => route.endsWith('/commit/create_new')).length, 1);
  assert.equal(task.goodsId, '123');
  assert.equal(task.apiDraft.commitId, '456');
  assert.equal(task.saveAttemptedAt, undefined);
});

test('已经尝试API保存的任务只读原编号，读回失败不提交或分配新编号', async () => {
  const t = {
    productSnapshot: product(),
    goodsId: '123',
    saveAttemptedAt: '2026-10-08',
    apiDraft: {
      commitId: '456',
      categoryId: 2,
      freightId: 3,
      services: { refund: 1, invoice: 0, authenticity: 0 },
      uploads: {},
    },
  };
  const bridge = {
    async eval(code) {
      assert.ok(code.includes('/glide/v2/mms/query/commit/detail'));
      assert.ok(code.includes('123') && code.includes('456'));
      return { ok: false };
    },
  };
  const adapter = new PddApiDraft(bridge, '/unused', async () => {});
  await assert.rejects(() =>
    adapter.execute(
      t,
      { name: '店铺', account: '店铺:子账号' },
      {
        guard() {},
        patch() {},
        async step(_n, work) {
          return work();
        },
      },
    ),
  );
});

test('草稿列表索引延迟时只重复查询，不重建或保存，唯一记录确认后才成功', async () => {
  const p = product(),
    routes = [];
  const t = {
    productSnapshot: p,
    goodsId: '123',
    saveAttemptedAt: '2026-10-08',
    backendChecks: [],
    apiDraft: {
      commitId: '456',
      categoryId: 2,
      freightId: 3,
      services: { refund: 1, invoice: 0, authenticity: 0 },
      uploads: {},
    },
  };
  let lists = 0;
  const bridge = {
    async eval(code) {
      const route = code.match(/"route":"([^"]+)"/)[1];
      routes.push(route);
      if (route.endsWith('/commit/detail'))
        return {
          ok: true,
          value: {
            goods_id: 123,
            id: 456,
            check_status: 0,
            goods_name: p.title,
            out_goods_sn: p.code,
            cat_id: 2,
            sku: savedSkus(),
            galleries: [],
            shipment_limit_second: 172800,
            cost_template_id: 3,
            market_price: 600,
            is_refundable: 1,
            invoice_status: 0,
            is_folt: 0,
          },
        };
      if (route.endsWith('/template/mall')) return { ok: true, value: { modules: [] } };
      if (route.endsWith('/query/V2')) return { ok: true, value: { floor_list: [] } };
      assert.equal(route, '/glide/v2/mms/query/commit/list');
      return {
        ok: true,
        value:
          ++lists === 1
            ? { total: 0, list: [] }
            : {
                total: 1,
                list: [
                  {
                    goods_id: 123,
                    id: 456,
                    check_status: 0,
                    goods_name: p.title,
                    out_goods_sn: p.code,
                  },
                ],
              },
      };
    },
    async wait(check) {
      while (!(await check())) {
        assert.notEqual(t.status, 'succeeded');
      }
    },
  };
  const fs = require('node:fs'),
    os = require('node:os'),
    path = require('node:path');
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'api-draft-readback-'));
  try {
    t.id = 'readonly';
    await new PddApiDraft(bridge, directory, async () => {}).execute(
      t,
      { name: '店铺', account: '店铺:子账号' },
      {
        guard() {},
        patch(values) {
          Object.assign(t, values);
        },
        async step(_n, work) {
          return work();
        },
      },
    );
    assert.equal(lists, 2);
    assert.equal(t.status, 'succeeded');
    assert.equal(
      routes.some((r) => /action\/edit|commit\/(save|create_new)$/.test(r)),
      false,
    );
  } finally {
    fs.rmSync(directory, { recursive: true, force: true });
  }
});

const vm = require('node:vm');
const { pageApiScript } = require('../dist-electron/electron/platforms/pdd-api-draft.js');

// 页面守卫跑在真实页面里：header 上的子账号带真实姓名后缀，
// 只比整行文字就会把「已登录」判成「换了账号」，这曾经让类目接口报 shop_changed。
function livePage(options = {}) {
  const lines = options.names || [
    '规则中心',
    '演示主号示例专卖店',
    '演示主号:子号甲(示例姓名)',
    '退出当前账号',
  ];
  const calls = [];
  const header = { innerText: lines.join('\n'), textContent: lines.join(' ') };
  const userinfo =
    options.userinfo === null
      ? null
      : {
          id: options.userId ?? 200000011,
          mall_id: 100000011,
          username: '演示主号:子号甲',
          nickname: '示例姓名',
          mall: { mall_id: 100000011, mall_name: '演示主号示例专卖店' },
        };
  const sandbox = {
    location: { origin: 'https://mms.pinduoduo.com' },
    document: { querySelector: (selector) => (selector === 'header' ? header : null) },
    localStorage: {
      getItem: (key) => (key === 'new_userinfo' && userinfo ? JSON.stringify(userinfo) : null),
    },
    window: {
      __mms: {
        fetch: {
          get: async (route, body) => {
            calls.push([route, body]);
            return {
              cat_info_v2_lists: [{ optional: true, cat_name_1: '末级类目', cat_id_1: 101 }],
            };
          },
          post: async () => ({}),
        },
      },
    },
  };
  sandbox.window.__user = userinfo ? { id: userinfo.id, mallId: userinfo.mall_id } : undefined;
  return { sandbox, calls };
}

const runApi = async (shop, options) => {
  const { sandbox, calls } = livePage(options);
  const result = await vm.runInNewContext(
    pageApiScript(
      {
        route: '/vodka/v2/mms/search/categories/v2',
        method: 'get',
        body: { keyword: '乘用车轮胎' },
      },
      shop,
    ),
    sandbox,
  );
  return { result, calls };
};

test('类目接口在带真实姓名后缀的已登录页面里照常请求', async () => {
  const shop = { name: '演示主号示例专卖店', account: '演示主号:子号甲' };
  const { result, calls } = await runApi(shop);
  assert.equal(result.ok, true);
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], '/vodka/v2/mms/search/categories/v2');
  // 页面沙箱里的对象来自另一个 realm，只能按序列化值比较。
  assert.equal(JSON.stringify(calls[0][1]), JSON.stringify({ keyword: '乘用车轮胎' }));
});

test('类目接口不会为别的子账号放行，绑定编号不符时同样拦下', async () => {
  const other = await runApi({ name: '演示主号示例专卖店', account: '演示主号:子号乙' });
  assert.equal(other.result.ok, false);
  assert.equal(other.result.identity, true);
  assert.equal(other.calls.length, 0);

  const bound = {
    name: '演示主号示例专卖店',
    account: '演示主号:子号甲',
    mallId: 100000011,
    userId: 200000011,
  };
  assert.equal((await runApi(bound)).result.ok, true);
  const stranger = await runApi(bound, { userId: 200000012 });
  assert.equal(stranger.result.ok, false);
  assert.equal(stranger.result.identity, true);
  assert.equal(stranger.calls.length, 0);
});

test('类目不提供正品发票时资料填“是”按不勾选执行，不阻断任务', () => {
  const tire = {
    authentic_invoice: false,
    is_electronic_invoice: false,
    is_paper_invoice: false,
    allow_invoice_sub_type: false,
    must_set_invoice: false,
  };
  assert.equal(
    JSON.stringify(apiInvoice(true, tire)),
    JSON.stringify({ invoice: 0, offers: false }),
  );
  assert.equal(
    JSON.stringify(apiInvoice(false, tire)),
    JSON.stringify({ invoice: 0, offers: false }),
  );
});

test('类目提供发票服务时资料填“是”仍拒绝静默设置发票类型', () => {
  assert.equal(
    JSON.stringify(apiInvoice(true, { authentic_invoice: true })),
    JSON.stringify({ invoice: 1, offers: true }),
  );
  assert.equal(
    JSON.stringify(apiInvoice(true, { is_electronic_invoice: true })),
    JSON.stringify({ invoice: 1, offers: true }),
  );
  assert.equal(
    JSON.stringify(apiInvoice(false, { authentic_invoice: true })),
    JSON.stringify({ invoice: 0, offers: true }),
  );
});

test('发票规则的数组写法与缺省键不会被当成已提供', () => {
  assert.equal(apiInvoice(true, { allow_invoice_sub_type: [1, 2] }).offers, true);
  assert.equal(apiInvoice(true, { allow_invoice_sub_type: [] }).offers, false);
  assert.equal(apiInvoice(true, { authentic_invoice: 'true' }).offers, false);
  assert.equal(apiInvoice(true, {}).offers, false);
});

test('到店安装：模板 ID 写进 srv_template_id_map，键按安装类型走', () => {
  assert.equal(apiInstallType('store'), '2');
  assert.equal(apiInstallType('home'), '3');
  assert.equal(
    JSON.stringify(apiInstallPair('store', 'SIST_111111111111111117')),
    JSON.stringify({ 2: 'SIST_111111111111111117' }),
  );
  assert.equal(
    JSON.stringify(apiInstallPair('home', ' SIST_abc-1 ')),
    JSON.stringify({ 3: 'SIST_abc-1' }),
  );
});

test('到店安装：还没换成模板 ID 时明确拒绝', () => {
  assert.throws(() => apiInstallPair('store', '到店模版1'), /到店安装模板还没换成后台模板 ID/);
  assert.throws(() => apiInstallPair('store', 'SIST_'), /到店安装模板/);
  assert.throws(() => apiInstallPair('store', ''), /到店安装模板/);
});

test('到店安装：填中文模板名时从下拉项里把模板 ID 挖出来', async () => {
  const vm = require('node:vm');
  const { PDD_TEMPLATE_LOOKUP } = require('../dist-electron/electron/platforms/pdd-api-draft.js');
  const option = (label, value) => ({
    textContent: label,
    click() {},
    ['__reactInternalInstance$abc']: { memoizedProps: { option: { label, value } }, return: null },
  });
  const run = async (name, labels) => {
    const items = labels.map(([label, value]) => option(label, value));
    const headers = [
      { click() {}, parentElement: { parentElement: { innerText: '配送到店模板' } } },
    ];
    const sandbox = {
      document: {
        getElementById: () => null,
        querySelector: () => null,
        querySelectorAll: (selector) => {
          if (selector.includes('option')) return items;
          if (selector.includes('label')) return [];
          if (selector.includes('header')) return headers;
          return [];
        },
      },
      setTimeout: (fn) => {
        fn();
        return 0;
      },
      Promise,
    };
    const lookup = vm.runInNewContext(`(${PDD_TEMPLATE_LOOKUP.toString()})`, sandbox);
    return lookup(name);
  };

  const matched = await run('到店模版1', [['到店模版1', 'SIST_111111111111111117']]);
  assert.equal(matched.ok, true);
  assert.equal(matched.id, 'SIST_111111111111111117');

  // 「模板」和「模版」两种写法都认，空格与全角括号忽略
  const loose = await run(' 到店模板 1 ', [['到店模版1', 'SIST_111111111111111117']]);
  assert.equal(loose.ok, true);
  assert.equal(loose.id, 'SIST_111111111111111117');

  const missing = await run('到店模版9', [['到店模版1', 'SIST_111111111111111117']]);
  assert.equal(missing.ok, false);
  assert.equal(missing.options[0].label, '到店模版1');
  assert.match(missing.reason, /没有这个模板/);
});

test('到店安装：老资料没算轮辋直径时按规格选项与标题自动推', () => {
  const product = {
    title: '演示主号 汽车轮胎 215/55R18 95V FM800',
    install: { delivery: 'store', template: 'SIST_111111111111111117' },
    skus: [{ options: [{ name: '型号', value: '205/45R17 88W XL DEMO MODEL SC' }] }],
  };
  assert.equal(apiRim(product, product.skus[0]), '17英寸', '规格里没写直径时也要能推出来');
  assert.equal(
    apiRim({ ...product, install: undefined }, product.skus[0]),
    '',
    '没开到店安装就不写这一项',
  );
  assert.equal(
    apiRim(product, { options: [{ name: '型号', value: '245/40R19 防爆胎' }] }),
    '防爆胎19英寸',
  );
  assert.equal(apiRim(product, { rim: '20英寸', options: [] }), '20英寸', '导入时算好的直接用');
});
test('到店安装：面板没展开、复选框没勾时自动展开勾选再取模板', async () => {
  const vm = require('node:vm');
  const { PDD_TEMPLATE_LOOKUP } = require('../dist-electron/electron/platforms/pdd-api-draft.js');
  const clicked = [];
  const header = { click() {}, parentElement: { parentElement: { innerText: '配送到店模板' } } };
  const box = { querySelector: (selector) => (selector.includes('header') ? header : null) };
  const items = [
    {
      textContent: '到店模版1',
      click() {},
      ['__reactInternalInstance$auto']: {
        memoizedProps: { option: { label: '到店模版1', value: 'SIST_auto_1' } },
        return: null,
      },
    },
  ];
  let checked = false;
  let ready = false;
  const input = {
    type: 'checkbox',
    get checked() {
      return checked;
    },
    click() {
      checked = true;
      ready = true;
    },
    closest: () => labelWrap,
  };
  const labelWrap = {
    textContent: '到店安装',
    querySelector: () => input,
    click() {
      input.click();
    },
  };
  const expand = { textContent: '展开修改', click: () => clicked.push('expand') };
  const sandbox = {
    document: {
      getElementById: () => (ready ? box : null),
      querySelector: () => null,
      querySelectorAll: (selector) => {
        if (selector.includes('option')) return items;
        if (selector.includes('label')) return [labelWrap];
        if (selector.includes('header')) return [header];
        if (selector === 'button,a,span,div') return [expand];
        return [];
      },
    },
    setTimeout: (fn) => {
      fn();
      return 0;
    },
    Promise,
  };
  const lookup = vm.runInNewContext(`(${PDD_TEMPLATE_LOOKUP.toString()})`, sandbox);
  const result = await lookup('到店模版1');
  assert.equal(clicked.length, 1, '页面收起时先点「展开修改」');
  assert.equal(checked, true, '「到店安装」没勾时自动勾上');
  assert.equal(result.ok, true);
  assert.equal(result.id, 'SIST_auto_1');
});

test('到店安装：类目没有「到店安装」入口时给出可核对的原因', async () => {
  const vm = require('node:vm');
  const { PDD_TEMPLATE_LOOKUP } = require('../dist-electron/electron/platforms/pdd-api-draft.js');
  const sandbox = {
    document: {
      getElementById: () => null,
      querySelector: () => null,
      querySelectorAll: () => [],
    },
    setTimeout: (fn) => {
      fn();
      return 0;
    },
    Promise,
  };
  const lookup = vm.runInNewContext(`(${PDD_TEMPLATE_LOOKUP.toString()})`, sandbox);
  const result = await lookup('到店模版1');
  assert.equal(result.ok, false);
  assert.match(result.reason, /找不到「到店安装」勾选项/);
});
test('到店安装：按真实页面结构（更多服务分组 + bottom-switch）展开后读到模板清单', async () => {
  const vm = require('node:vm');
  const { PDD_TEMPLATE_OPTIONS } = require('../dist-electron/electron/platforms/pdd-api-draft.js');
  const clicked = [];
  const header = { click() {}, parentElement: { parentElement: { innerText: '配送到店模板' } } };
  const box = { querySelector: (selector) => (selector.includes('header') ? header : null) };
  const items = [
    {
      textContent: '到店模版1',
      click() {},
      ['__reactInternalInstance$real']: {
        memoizedProps: { option: { label: '到店模版1', value: 'SIST_real_1' } },
        return: null,
      },
    },
  ];
  let expanded = false;
  const toggle = {
    click: () => {
      clicked.push('bottom-switch');
      expanded = true;
    },
  };
  const groupLabel = {
    textContent: '更多服务',
    parentElement: { querySelector: (selector) => (selector === '.bottom-switch' ? toggle : null) },
  };
  let checked = false;
  const input = {
    type: 'checkbox',
    get checked() {
      return checked;
    },
    click: () => {
      checked = true;
    },
    closest: () => labelWrap,
  };
  const labelWrap = {
    textContent: '到店安装（勾选即表示同意《到店安装服务条款》）',
    querySelector: () => input,
    click: () => input.click(),
  };
  const sandbox = {
    document: {
      getElementById: () => (checked ? box : null),
      querySelector: () => null,
      querySelectorAll: (selector) => {
        if (selector === '.mui-form-group-label') return [groupLabel];
        if (selector.includes('option')) return items;
        if (selector.includes('label')) return [labelWrap];
        if (selector.includes('header')) return [header];
        void expanded;
        return [];
      },
    },
    setTimeout: (fn) => {
      fn();
      return 0;
    },
    Promise,
  };
  const read = vm.runInNewContext(`(${PDD_TEMPLATE_OPTIONS.toString()})`, sandbox);
  const unchecked = await read();
  assert.equal(clicked.length, 1, '先点分组里的 bottom-switch 展开「更多服务」');
  assert.equal(checked, false, '只读：不会替运营勾「到店安装」');
  assert.equal(unchecked.ok, false);
  assert.match(unchecked.reason, /只读/);
  checked = true;
  const result = await read();
  assert.equal(checked, true);
  assert.equal(result.ok, true);
  assert.deepEqual(JSON.parse(JSON.stringify(result.options)), [
    { label: '到店模版1', value: 'SIST_real_1' },
  ]);
});

test('草稿读回：安装类型、模板与每个 SKU 的轮辋直径缺一项都判不一致', () => {
  const { apiInstallMatches } = require('../dist-electron/electron/platforms/pdd-api-draft.js');
  const product = {
    code: 'READBACK',
    title: '演示主号轮胎 205/45R17',
    install: { delivery: 'store', template: 'SIST_real_1' },
    skus: [
      {
        spec: '205/45R17',
        options: [{ name: '型号', value: '205/45R17' }],
        group: '30',
        single: '40',
        stock: '1',
        rim: '17英寸',
      },
      {
        spec: '225/50R18',
        options: [{ name: '型号', value: '225/50R18' }],
        group: '30',
        single: '40',
        stock: '1',
        rim: '18英寸',
      },
    ],
  };
  const rimOf = (value) => `{"rimDiameter":"${value}"}`;
  const specOf = (value) => [{ parent_name: '型号', spec_name: value }];
  // 真实草稿详情里没有表单那个 srv_template_id_map，模板落在 goods_srv_templates 的 id 上。
  // 详情里的 SKU 自带 spec（型号），读回必须按这个组合对上，而不是按出现顺序。
  const good = {
    goods_srv_templates: [
      { type: 8, id: 'SIST_real_1' },
      { type: 10, id: '' },
    ],
    sku: [
      { spec: specOf('205/45R17'), sku_srv_templates: rimOf('17英寸') },
      { spec: specOf('225/50R18'), sku_srv_templates: rimOf('18英寸') },
    ],
  };
  assert.equal(apiInstallMatches(product, good, 'SIST_real_1'), true);
  // 只比 id 集合的话，模板挂到了对家槽位（配送到店 ↔ 配送到家）也会被放过。
  assert.equal(
    apiInstallMatches(
      product,
      {
        ...good,
        goods_srv_templates: [
          { type: 8, id: '' },
          { type: 10, id: 'SIST_real_1' },
        ],
      },
      'SIST_real_1',
    ),
    false,
    '模板挂到了另一种安装类型的槽位',
  );
  assert.equal(
    apiInstallMatches(
      { ...product, install: { delivery: 'home', template: 'SIST_real_1' } },
      {
        ...good,
        goods_srv_templates: [
          { type: 8, id: 'SIST_real_1' },
          { type: 10, id: '' },
        ],
      },
      'SIST_real_1',
    ),
    false,
    '资料选配送到家，后台却挂在配送到店',
  );
  assert.equal(apiInstallMatches(product, {}, 'SIST_real_1'), false, '缺模板');
  assert.equal(
    apiInstallMatches(
      product,
      {
        ...good,
        goods_srv_templates: [
          { type: 8, id: 'SIST_other' },
          { type: 10, id: '' },
        ],
      },
      'SIST_real_1',
    ),
    false,
    '模板不是商品指定的那个',
  );
  assert.equal(
    apiInstallMatches(
      product,
      {
        ...good,
        goods_srv_templates: [
          { type: 8, id: '' },
          { type: 10, id: '' },
        ],
      },
      'SIST_real_1',
    ),
    false,
    '模板没绑定上（两个 id 都是空的）',
  );
  assert.equal(
    apiInstallMatches(product, { ...good, sku: good.sku.slice(0, 1) }, 'SIST_real_1'),
    false,
    'SKU 数量对不上',
  );
  assert.equal(
    apiInstallMatches(
      product,
      { ...good, sku: [good.sku[0], { spec: specOf('225/50R18'), sku_srv_templates: '{}' }] },
      'SIST_real_1',
    ),
    false,
    '第二个 SKU 没写轮辋直径',
  );
  assert.equal(
    apiInstallMatches(product, { ...good, sku: [good.sku[1], good.sku[0]] }, 'SIST_real_1'),
    true,
    '后台把 SKU 顺序打乱也能对上',
  );
  // 只打乱顺序不算错，但把两行的轮辋值互换了必须判失败 —— 之前按排序后的清单比，
  // 红款 18 / 蓝款 17 这种「张冠李戴」照样过。
  assert.equal(
    apiInstallMatches(
      product,
      {
        ...good,
        sku: [
          { spec: specOf('205/45R17'), sku_srv_templates: rimOf('18英寸') },
          { spec: specOf('225/50R18'), sku_srv_templates: rimOf('17英寸') },
        ],
      },
      'SIST_real_1',
    ),
    false,
    '轮辋直径跨 SKU 互换必须失败',
  );
  assert.equal(
    apiInstallMatches({ ...product, install: undefined }, {}, undefined),
    true,
    '没开到店安装就不比',
  );
});

test('提交到店安装时必须同时写 goods_srv_templates，只发 srv_template_id_map 后台不会落库', () => {
  assert.deepEqual(apiSrvTemplates('store', 'SIST_111111111111111117'), [
    { type: 8, id: 'SIST_111111111111111117' },
    { type: 10, id: '' },
  ]);
  assert.deepEqual(apiSrvTemplates('home', 'SIST_9'), [
    { type: 8, id: '' },
    { type: 10, id: 'SIST_9' },
  ]);
  assert.throws(() => apiSrvTemplates('store', '到店模版1'), /SIST_/);
  assert.throws(() => apiSrvTemplates('store', ''), /SIST_/);
});

test('拼多多 API 发品支持文本输入类类目属性（control_type=0）并兼容采集发货承诺口径', () => {
  assert.equal(parsePddShippingSeconds('48小时发货及揽收'), 172800);
  assert.equal(parsePddShippingSeconds('48小时'), 172800);
  assert.equal(parsePddShippingSeconds('48 小时发货'), 172800);
  assert.equal(parsePddShippingSeconds('24小时发货及揽收'), 86400);
  assert.equal(parsePddShippingSeconds('24小时'), 86400);
  assert.equal(parsePddShippingSeconds('72小时'), undefined);

  const template = {
    modules: [
      {
        id: 10,
        propertys: [
          {
            id: 1001,
            ref_pid: 1692,
            pid: 505,
            name_alias: '农药登记证号',
            control_type: 0,
            required: true,
            value_unit: '',
          },
        ],
      },
    ],
  };
  const props = apiProperties(
    {
      ...product(),
      attributes: [{ name: '农药登记证号', value: 'PD20260001' }],
    },
    template,
  );
  assert.deepEqual(props, [
    {
      template_pid: 1001,
      template_module_id: 10,
      ref_pid: 1692,
      pid: 505,
      vid: 0,
      value: 'PD20260001',
      value_unit: '',
      content: '',
    },
  ]);
});

test('汽配大灯总成：支持父子级联多选属性（适用汽车品牌 -> 适用车型）与 3C 文本属性', () => {
  const template = {
    modules: [
      {
        id: 95148,
        propertys: [
          {
            id: 706677,
            ref_pid: 310,
            pid: 5,
            name_alias: '品牌',
            control_type: 1,
            required: false,
            values: { content: [{ vid: 4643510, value: '无品牌/无注册商标' }] },
          },
          {
            id: 706678,
            ref_pid: 2335,
            pid: 2335,
            name_alias: '3C认证证书编号或自我声明编号',
            control_type: 0,
            required: false,
          },
          {
            id: 706679,
            ref_pid: 1255,
            pid: 1255,
            name_alias: '使用对象',
            control_type: 1,
            required: true,
            values: { content: [{ vid: 994595, value: '专用' }] },
          },
          {
            id: 706680,
            ref_pid: 2694,
            pid: 2694,
            name_alias: '适用汽车品牌',
            control_type: 1,
            required: true,
            values: {
              content: [
                { vid: 5001, value: '现代' },
                { vid: 44282, value: 'KIA/起亚' },
              ],
            },
          },
          {
            id: 706681,
            ref_pid: 2698,
            pid: 2698,
            name_alias: '适用车型',
            control_type: 2,
            choose_max_num: 20,
            parent_template_pid: 706680,
            required: true,
            values: {
              content: [
                { vid: 6001, value: '领动', parent_vid: 5001 },
                { vid: 6002, value: '朗动', parent_vid: 5001 },
                { vid: 9999, value: '领动', parent_vid: 44282 },
              ],
            },
          },
        ],
      },
    ],
  };
  const props = apiProperties(
    {
      ...product(),
      brand: '无品牌/无注册商标',
      attributes: [
        // 故意把子属性写在父属性之前，验证自动先解析父属性再按 parent_vid 消歧
        { name: '适用车型', value: '领动，朗动' },
        { name: '适用汽车品牌', value: '现代' },
        { name: '使用对象', value: '专用' },
        { name: '3C认证证书编号或自我声明编号', value: '2025001109000917' },
      ],
    },
    template,
  );
  const models = props.filter((x) => x.template_pid === 706681);
  assert.deepEqual(
    models.map((x) => [x.vid, x.content]),
    [
      [6001, '领动'],
      [6002, '朗动'],
    ],
  );
  const ccc = props.find((x) => x.template_pid === 706678);
  assert.equal(ccc.vid, 0);
  assert.equal(ccc.value, '2025001109000917');
});

test('spec_module 解析、标准值消歧与普通规格重名消歧', () => {
  assert.equal(parseSpecModule({ spec_module: {} }), null);
  assert.throws(
    () => parseSpecModule({ spec_module: { fixture: true } }, '999'),
    (err) => err.code === 'unsupported_category_spec' && /999/.test(err.message),
  );

  const tpl = {
    spec_module: {
      id: 72761,
      properties: [
        {
          id: 469133,
          pid: 232,
          ref_pid: 843,
          spec_id: 8640,
          name_alias: '颜色分类',
          upload_pic: true,
          values: [
            { vid: 59502, value: '深灰色', spec_id: 12762278, group: { id: 2, name: '灰色系' } },
          ],
        },
        {
          id: 469134,
          pid: 233,
          ref_pid: 841,
          spec_id: 1226,
          name_alias: '尺码',
          upload_pic: false,
          values: [
            { vid: 59515, value: 'M', spec_id: 1479, group: { id: 2, name: '中国码' } },
            { vid: 60195, value: '30', spec_id: 3097, group: { id: 4, name: '欧码' } },
            { vid: 60200, value: '30', spec_id: 3097, group: { id: 2, name: '中国码' } },
          ],
        },
      ],
    },
  };
  const sm = parseSpecModule(tpl);
  assert.equal(sm.id, 72761);
  assert.equal(matchSpecModuleProperty(sm, '颜色分类', ['颜色分类', '尺码']).spec_id, 8640);
  assert.equal(matchSpecModuleProperty(sm, '颜色', ['颜色', '尺码']).spec_id, 8640);
  assert.equal(pickSpecModuleValue(sm.properties[0], '深灰色').vid, 59502);
  assert.equal(pickSpecModuleValue(sm.properties[0], '深灰色 · 权志龙同款'), null);
  assert.equal(pickSpecModuleValue(sm.properties[1], '30').vid, 60200);

  // 棒球服(26771) 等无 spec_module 类目：颜色/尺寸有重名且均为非推荐项
  const specNames = [
    { id: 1226, value: '尺码', is_recommended: true },
    { id: 27205, value: '颜色', is_recommended: false },
    { id: 3852, value: '颜色', is_recommended: false },
    { id: 1215, value: '颜色', is_recommended: false },
  ];
  assert.deepEqual(resolveSpecParent(specNames, '尺码', ['颜色', '尺码']), {
    parentId: 1226,
    parentName: '尺码',
  });
  assert.deepEqual(resolveSpecParent(specNames, '颜色', ['颜色', '尺码']), {
    parentId: 1215,
    parentName: '颜色',
  });
  assert.deepEqual(resolveSpecParent(specNames, '颜色分类', ['颜色分类', '尺码']), {
    parentId: 1215,
    parentName: '颜色',
  });
});

test('API 模式原生支持服饰 spec_module（自定义颜色 + 标准尺码 + 规格图 + 读回核对）', async () => {
  const crypto = require('node:crypto');
  const zlib = require('node:zlib');
  const fs = require('node:fs');
  const os = require('node:os');
  const path = require('node:path');
  const makePng = (w, h, shade) => {
    const crcTable = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let c = i;
      for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      crcTable[i] = c >>> 0;
    }
    const crc32 = (buf) => {
      let c = 0xffffffff;
      for (const b of buf) c = crcTable[(c ^ b) & 0xff] ^ (c >>> 8);
      return (c ^ 0xffffffff) >>> 0;
    };
    const chunk = (type, data) => {
      const head = Buffer.alloc(4);
      head.writeUInt32BE(data.length, 0);
      const t = Buffer.from(type, 'ascii');
      const crcBuf = Buffer.alloc(4);
      crcBuf.writeUInt32BE(crc32(Buffer.concat([t, data])), 0);
      return Buffer.concat([head, t, data, crcBuf]);
    };
    const ihdr = Buffer.alloc(13);
    ihdr.writeUInt32BE(w, 0);
    ihdr.writeUInt32BE(h, 4);
    ihdr[8] = 8; // bit depth
    ihdr[9] = 0; // grayscale
    const raw = Buffer.alloc((w + 1) * h, shade);
    for (let y = 0; y < h; y++) raw[y * (w + 1)] = 0;
    return Buffer.concat([
      Buffer.from('89504e470d0a1a0a', 'hex'),
      chunk('IHDR', ihdr),
      chunk('IDAT', zlib.deflateSync(raw)),
      chunk('IEND', Buffer.alloc(0)),
    ]);
  };
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'pdd-spec-module-'));
  try {
    const pngMain = makePng(500, 500, 120);
    const pngSku = makePng(500, 500, 180);
    const mainId = crypto.createHash('sha256').update(pngMain).digest('hex');
    const skuId = crypto.createHash('sha256').update(pngSku).digest('hex');
    fs.mkdirSync(path.join(dir, 'assets'), { recursive: true });
    fs.writeFileSync(path.join(dir, 'assets', mainId), pngMain);
    fs.writeFileSync(path.join(dir, 'assets', skuId), pngSku);

    const p = {
      code: 'QT-WEIYI-01',
      title: '深灰色 400G 重磅连帽卫衣',
      category: '男装 > 卫衣 > 卫衣',
      brand: '',
      material: '',
      audience: '',
      foldable: '',
      reference: '100.00',
      discount: '',
      shipping: '48小时发货及揽收',
      freight: '内地包邮默认模板',
      services: { sevenDay: '按平台规则', invoice: '否', authenticity: '否' },
      attributes: [],
      images: {
        'main-1.png': {
          id: mainId,
          name: 'main-1.png',
          width: 500,
          height: 500,
          bytes: pngMain.length,
          format: 'png',
        },
        'sku-1.png': {
          id: skuId,
          name: 'sku-1.png',
          width: 500,
          height: 500,
          bytes: pngSku.length,
          format: 'png',
        },
      },
      main: ['main-1.png'],
      detail: [],
      skus: [
        {
          options: [
            { name: '颜色分类', value: '深灰色 · 权志龙同款' },
            { name: '尺码', value: 'M' },
          ],
          group: '98.00',
          single: '99.00',
          stock: '100',
          code: 'SKU-M',
          image: 'sku-1.png',
        },
        {
          options: [
            { name: '颜色分类', value: '深灰色 · 权志龙同款' },
            { name: '尺码', value: 'L' },
          ],
          group: '98.00',
          single: '99.00',
          stock: '100',
          code: 'SKU-L',
          image: 'sku-1.png',
        },
      ],
    };

    let savedPayload = null;
    const specByNameCalls = [];
    const buildTemplate = (saved) => ({
      id: 53577,
      max_sku_num: 900,
      modules: [],
      spec_module: {
        id: 72761,
        properties: [
          {
            id: 469133,
            pid: 232,
            ref_pid: 843,
            spec_id: 8640,
            name_alias: '颜色分类',
            upload_pic: true,
            value_unit: '',
            values: [
              { vid: 59502, value: '深灰色', spec_id: 12762278, group: { id: 2, name: '灰色系' } },
            ],
            goods_properties: saved
              ? [
                  {
                    vid: 0,
                    v_value: '深灰色 · 权志龙同款',
                    parent_spec_id: 8640,
                    spec_id: 99001,
                    img_url: 'https://img.pddpic.com/sku-1.png',
                  },
                ]
              : [],
          },
          {
            id: 469134,
            pid: 233,
            ref_pid: 841,
            spec_id: 1226,
            name_alias: '尺码',
            upload_pic: false,
            value_unit: '',
            values: [
              { vid: 59515, value: 'M', spec_id: 1479, group: { id: 2, name: '中国码' } },
              { vid: 59521, value: 'L', spec_id: 1227, group: { id: 2, name: '中国码' } },
            ],
            goods_properties: saved
              ? [
                  { vid: 59515, v_value: 'M', parent_spec_id: 1226, spec_id: 1479 },
                  { vid: 59521, v_value: 'L', parent_spec_id: 1226, spec_id: 1227 },
                ]
              : [],
          },
        ],
      },
    });

    const bridge = {
      async eval(code) {
        if (code.includes('/galerie/business/get_signature')) {
          const name = code.match(/"name":"([^"]+)"/)[1];
          return {
            ok: true,
            value: { url: 'https://img.pddpic.com/' + name, width: 500, height: 500 },
          };
        }
        const route = code.match(/"route":"([^"]+)"/)[1];
        if (route === '/vodka/v2/mms/search/categories/v2') {
          return {
            ok: true,
            value: {
              cat_info_v2_lists: [
                {
                  optional: true,
                  cat_id_1: 239,
                  cat_name_1: '男装',
                  cat_id_2: 7294,
                  cat_name_2: '卫衣',
                  cat_id_3: 7305,
                  cat_name_3: '卫衣',
                },
              ],
            },
          };
        }
        if (route === '/glide/v2/mms/edit/commit/create_new') {
          return { ok: true, value: { goods_id: 777, goods_commit_id: 888 } };
        }
        if (route === '/glide/v2/mms/query/commit/detail') {
          if (!savedPayload) {
            return {
              ok: true,
              value: {
                goods_id: 777,
                id: 888,
                check_status: 0,
                sku: [],
                is_refundable: 1,
                is_folt: 0,
                groups: [],
              },
            };
          }
          return {
            ok: true,
            value: {
              goods_id: 777,
              id: 888,
              check_status: 0,
              goods_name: savedPayload.goods_name,
              out_goods_sn: savedPayload.out_goods_sn,
              cat_id: savedPayload.cat_id,
              sku: savedPayload.skus.map((s) => ({ ...s, quantity: 0 })),
              galleries: savedPayload.gallery,
              shipment_limit_second: savedPayload.shipment_limit_second,
              cost_template_id: savedPayload.cost_template_id,
              market_price: savedPayload.market_price,
              is_refundable: savedPayload.is_refundable,
              invoice_status: savedPayload.invoice_status,
              is_folt: savedPayload.is_folt,
            },
          };
        }
        if (route === '/draco-ms/mms/template/mall') {
          return { ok: true, value: buildTemplate(Boolean(savedPayload)) };
        }
        if (route === '/glide/v2/mms/query/spec/by/name') {
          const bodyMatch = code.match(/"body":(\{[^}]+\})/);
          const body = JSON.parse(bodyMatch[1]);
          specByNameCalls.push(body);
          assert.equal(body.parent_id, 8640);
          assert.equal(body.name, '深灰色 · 权志龙同款');
          return { ok: true, value: 99001 };
        }
        if (route === '/glide/v2/mms/query/rules/limit/new') {
          return {
            ok: true,
            value: {
              shipment_limit_second: [86400, 172800],
              is_refundable: [1],
              must_not_refundable: false,
              is_must_fake_one_lose_ten: false,
              must_set_invoice: false,
              authentic_invoice: false,
            },
          };
        }
        if (route === '/express_inf/cost_template/get_list')
          return { ok: true, value: { list: [] } };
        if (route === '/express_inf/cost_template/get_platform_template') {
          return {
            ok: true,
            value: {
              list: [
                { costTemplateId: 303351, costTemplateName: '内地包邮默认模板', enable: true },
              ],
            },
          };
        }
        if (route === '/glide/forward/gorse/mms/goods/decoration/commit/save')
          return { ok: true, value: true };
        if (route === '/glide/forward/gorse/mms/goods/decoration/commit/query/V2')
          return { ok: true, value: { floor_list: [] } };
        if (route === '/glide/mms/goodsCommit/action/edit') {
          const idx = code.indexOf('"body":');
          const end = code.indexOf(',"shop":');
          savedPayload = JSON.parse(code.slice(idx + 7, end));
          return { ok: true, value: true };
        }
        if (route === '/glide/v2/mms/query/commit/list') {
          return {
            ok: true,
            value: {
              total: 1,
              list: [
                {
                  goods_id: 777,
                  id: 888,
                  check_status: 0,
                  goods_name: p.title,
                  out_goods_sn: p.code,
                },
              ],
            },
          };
        }
        throw new Error('Unexpected route: ' + route);
      },
      async wait(fn) {
        assert.equal(await fn(), true);
      },
    };

    const task = { id: 'task-weiyi', productSnapshot: p, backendChecks: [] };
    await new PddApiDraft(bridge, dir, async () => {}).execute(
      task,
      { name: '客户店', account: '客户店:主账号' },
      {
        guard() {},
        patch(v) {
          Object.assign(task, v);
        },
        async step(_n, work) {
          return work();
        },
      },
    );

    assert.equal(task.status, 'succeeded');
    // 标准尺码 M/L 直接命中 spec_module，不额外请求 spec/by/name；仅自定义颜色请求一次
    assert.equal(specByNameCalls.length, 1);
    assert.equal(savedPayload.goods_properties.length, 3);
    const colorProp = savedPayload.goods_properties.find((x) => x.parent_spec_id === 8640);
    assert.equal(colorProp.vid, 0);
    assert.equal(colorProp.value, '深灰色 · 权志龙同款');
    assert.equal(colorProp.spec_id, 99001);
    assert.equal(colorProp.template_module_id, 72761);
    assert.equal(colorProp.img_url, 'https://img.pddpic.com/sku-1.png');
    const sizeM = savedPayload.goods_properties.find((x) => x.value === 'M');
    assert.equal(sizeM.vid, 59515);
    assert.equal(sizeM.spec_id, 1479);
    assert.equal(sizeM.group_id, 2);
    assert.equal(apiSpecModuleMatches(p, buildTemplate(true)), true);
    assert.equal(apiSpecModuleMatches(p, buildTemplate(false)), false);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});
