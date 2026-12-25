const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const {
  pddCategoryLeaf,
  readPddCategoryLeaf,
  clickPddCategoryResult,
} = require('../dist-electron/electron/platforms/pdd-page-scripts');
const {
  PddAdapter,
  shouldRestorePddApiMode,
} = require('../dist-electron/electron/platforms/pdd-adapter');

const LEAF = '足浴盆/足浴桶';
const PATH = `家庭/个人清洁工具 > 卫浴/置物用具 > ${LEAF}`;
function page(paths = [PATH]) {
  let selected = '';
  const node = (text, hidden = false) => ({
    innerText: text,
    getClientRects: () => (hidden ? [] : [{}]),
    click() {
      selected = text;
    },
  });
  const results = paths.map((path) => node(path));
  const form = [node(PATH)];
  const input = { value: '', focus() {}, click() {}, dispatchEvent() {} };
  const document = {
    body: { innerText: PATH },
    querySelector: () => input,
    querySelectorAll(selector) {
      if (selector === '[data-testid="beast-core-search-panel"] li') return results;
      if (selector === '.category-area .sort-name') return form;
      if (selector === '.bottom-container-v2 .cate-text') return selected ? [node(selected)] : [];
      if (selector.startsWith('input[')) return [node('')];
      return [];
    },
  };
  return {
    results,
    form,
    input,
    selected: () => selected,
    run: (code) =>
      vm.runInNewContext(code, {
        document,
        getComputedStyle: () => ({ visibility: 'visible' }),
        MouseEvent: class {},
      }),
  };
}

test('末级类目保留斜杠，完整路径、单名称及不同层级均取最后一级', () => {
  for (const category of [LEAF, PATH, `家居生活 ＞ ${PATH}`, `其他上级 >> ${LEAF} `])
    assert.equal(pddCategoryLeaf(category), LEAF);
  assert.equal(pddCategoryLeaf(' > > '), '');
});

test('搜索结果仅点击唯一可见的精确末级名称，不使用旧的 selectedCate ID', () => {
  const p = page([PATH, '家电 > 电动足浴盆/足浴桶', '家居 > 沐浴桶/沐浴盆']);
  p.results.push({ innerText: PATH, getClientRects: () => [], click: () => assert.fail('hidden') });
  const result = p.run(`(${clickPddCategoryResult.toString()})(${JSON.stringify(LEAF)})`);
  assert.equal(result.count, 1);
  assert.equal(result.path, PATH);
  assert.equal(p.selected(), PATH);
});

test('多个同名类目或没有精确匹配时不点击猜测结果', () => {
  for (const paths of [[PATH, `其他分类 > ${LEAF}`], ['家具 > 足浴盆']]) {
    const p = page(paths);
    const result = p.run(`(${clickPddCategoryResult.toString()})(${JSON.stringify(LEAF)})`);
    assert.notEqual(result.count, 1);
    assert.equal(p.selected(), '');
  }
});

test('填写页核对只读取实际分类栏，不被正文或隐藏的同名类目误导', () => {
  const p = page();
  assert.equal(p.run(`(${readPddCategoryLeaf.toString()})()`), LEAF);
  p.form[0].innerText = '其他上级 > 沐浴桶/沐浴盆';
  assert.equal(p.run(`(${readPddCategoryLeaf.toString()})()`), '沐浴桶/沐浴盆');
  p.form[0].getClientRects = () => [];
  assert.equal(p.run(`(${readPddCategoryLeaf.toString()})()`), '');
});

test('适配器用末级名称搜索并确认已选分类，同名歧义给出可处理提示', async () => {
  for (const category of [LEAF, PATH]) {
    const adapter = new PddAdapter('/unused', async () => assert.fail('credentials'));
    adapter.context = { guard() {} };
    const p = page();
    adapter.bridge = {
      eval: async (code) => p.run(code),
      fill: async (selector, value, mode) => {
        assert.equal(value, LEAF);
        assert.equal(mode, 'keyboard');
        p.input.value = value;
      },
      wait: async (check) => {
        const value = await check();
        assert.ok(value);
        return value;
      },
    };
    await adapter.selectCategory(category);
    assert.equal(p.selected(), PATH);
    const ambiguous = page([PATH, `另一上级 > ${LEAF}`]);
    adapter.bridge.eval = async (code) => ambiguous.run(code);
    adapter.bridge.fill = async (_selector, value) => {
      ambiguous.input.value = value;
    };
    if (category === PATH) {
      await adapter.selectCategory(category);
      assert.equal(ambiguous.selected(), PATH);
    } else {
      await assert.rejects(
        adapter.selectCategory(category),
        (error) => error.code === 'form_changed' && /多个同名类目/.test(error.message),
      );
      assert.equal(ambiguous.selected(), '');
    }
  }
});

test('旧任务此前因 spec_module 切回页面模式且尚未分配页面 goodsId 时自动恢复走 API 模式', () => {
  // 升级前降级留下的典型任务：executionMode 被清空、有 previousGoodsIds / 日志 / API timings，但尚未进入页面填写页
  assert.equal(
    shouldRestorePddApiMode({
      id: 't1',
      previousGoodsIds: ['1045000000001'],
      logs: [
        {
          time: '2026-12-23',
          message: '当前类目规格关联类目属性，自动切换为页面填写模式继续保存草稿',
        },
      ],
    }),
    true,
  );
  assert.equal(
    shouldRestorePddApiMode({
      id: 't2',
      timings: [{ name: 'API映射基本资料与类目属性', status: 'failed' }],
    }),
    true,
  );
  // 已有页面 goodsId 或 saveAttemptedAt 时绝不改切执行模式
  assert.equal(
    shouldRestorePddApiMode({
      id: 't3',
      goodsId: '1045000000002',
      previousGoodsIds: ['1045000000001'],
    }),
    false,
  );
  assert.equal(
    shouldRestorePddApiMode({
      id: 't4',
      saveAttemptedAt: '2026-12-23T00:00:00Z',
      previousGoodsIds: ['1045000000001'],
    }),
    false,
  );
  // 原本就不是 API 降级来的纯页面旧任务保持不动
  assert.equal(shouldRestorePddApiMode({ id: 't5' }), false);
  // 已经是 pdd_api 无需重复切换
  assert.equal(
    shouldRestorePddApiMode({
      id: 't6',
      executionMode: 'pdd_api',
      previousGoodsIds: ['1045000000001'],
    }),
    false,
  );
});

test('新版 /goods/category 发布引导页（无老搜索框）通过类目接口直达填写页', async () => {
  const adapter = new PddAdapter('/unused', async () => assert.fail('credentials'));
  adapter.context = { guard() {} };
  const navigated = [];
  let evalCalls = 0;
  adapter.bridge = {
    async eval(code) {
      evalCalls++;
      if (code.includes('/vodka/v2/mms/search/categories/v2')) {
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
      if (code.includes('/glide/v2/mms/edit/commit/create_new')) {
        assert.ok(code.includes('NEWCATEGRORY'));
        return { ok: true, goodsId: '1049999', commitId: '2099999' };
      }
      throw new Error('unexpected eval: ' + code);
    },
    async navigate(url) {
      navigated.push(url);
    },
  };
  await adapter.openFormViaCategoryApi({
    category: '男装 > 卫衣 > 卫衣',
    title: '深灰色重磅连帽卫衣',
  });
  assert.equal(evalCalls, 2);
  assert.deepEqual(navigated, [
    'https://mms.pinduoduo.com/goods/goods_add/index?type=add&from=category&id=2099999&goods_id=1049999&cat_id=7305',
  ]);
});
