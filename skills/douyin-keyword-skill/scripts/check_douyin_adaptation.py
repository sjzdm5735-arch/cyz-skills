"""Offline synthetic fixtures only; no browser, private data or network."""
import base64
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from openpyxl import load_workbook
from build_workbook import build, load_capture
from build_ecommerce_workbook import classify
from build_baking_workbook import enhance
from research_project import append, render

with TemporaryDirectory() as folder:
    base = Path(folder)
    (base / 'evidence').mkdir()
    png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jA7sAAAAASUVORK5CYII=')
    (base / 'evidence' / 'root.png').write_bytes(png)
    url = 'https://www.douyin.com/jingxuan'
    def query(term, depth, suggestions):
        return dict(query=term, depth=depth, status='ok' if suggestions else 'empty',
                    observed_input=term, page_url_before=url, page_url=url,
                    captured_at='2026-10-16T10:00:00+08:00',
                    screenshots=['evidence/root.png'], suggestions=suggestions,
                    empty_confirmation='synthetic fixture, not a platform observation')
    data = dict(platform='douyin', capture_mode='input_only', industry='ecommerce',
                conversion_goal='购买商品或进入官方销售渠道下单', roots=['测试商品'],
                queries=[query('测试商品', 0, [dict(term='测试商品怎么买', rank=1)]),
                         query('测试商品怎么买', 1, [])])
    capture = base / 'capture.json'
    def write(value):
        capture.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    write(data)
    assert build(capture, base / 'base.xlsx') == (1, 1, 0)
    enhance(capture, base / 'enhanced.xlsx', classify, '电商需求分类', 'douyin-local')
    workbook = load_workbook(base / 'enhanced.xlsx')
    assert len(workbook.sheetnames) == 9
    assert workbook['关键词表']['F2'].data_type == 'n'
    project = base / 'project'
    append(project, capture)
    assert append(project, capture) == 'duplicate: no change'
    report = project / '抖音关键词研究.html'
    before = report.read_bytes()
    def rejected(value):
        write(value)
        try:
            append(project, capture)
        except (ValueError, AssertionError):
            assert report.read_bytes() == before
            return
        raise AssertionError('invalid capture accepted')
    for field, value in [('observed_input', 'wrong'), ('page_url_before', url + '/changed'), ('page_url', 'https://www.xiaohongshu.com/')]:
        bad = deepcopy(data)
        bad['queries'][0][field] = value
        rejected(bad)
    bad = deepcopy(data)
    bad['platform'] = 'xiaohongshu'
    rejected(bad)
    bad = deepcopy(data)
    bad['queries'][1]['empty_confirmation'] = ''
    rejected(bad)
    bad = deepcopy(data)
    bad['queries'].append(query('unrelated', 1, []))
    rejected(bad)
    truncated = deepcopy(data)
    truncated['queries'][0]['list_truncated'] = True
    truncated['queries'][0]['captured_at'] = '2026-10-17T10:00:00+08:00'
    write(truncated)
    append(project, capture)
    state = json.loads((project / 'research-project.json').read_text(encoding='utf-8'))
    assert len(state['batches']) == 2
    page = render(state)
    payload = json.loads(page.split('<script id="projectData" type="application/json">')[1].split('</script>')[0])
    assert payload['roots']['测试商品']['complete']
    assert not payload['batches'][-1]['roots']['测试商品']['complete']
    foreign_project = base / 'foreign'
    foreign_project.mkdir()
    (foreign_project / 'research-project.json').write_text(json.dumps({'version':1,'batches':[{'capture':{'platform':'xiaohongshu'}}]}), encoding='utf-8')
    write(data)
    try:
        append(foreign_project, capture)
    except ValueError:
        pass
    else:
        raise AssertionError('mixed platform project accepted')
print('PASS: Douyin contract, cross-platform rejection, nine-sheet export, idempotence, truncation fallback, failure protection (synthetic offline tests)')
