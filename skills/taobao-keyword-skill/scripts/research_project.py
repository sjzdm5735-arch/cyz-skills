"""Append validated Taobao capture batches to one research project."""
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import tempfile
import re
import copy
from build_workbook import load_capture
from analyze_research import analyze
from capture_scope import planned_queries,source_paths

def atomic(path, text):
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix='.stage-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(text)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def validate(data, source):
    assert isinstance(data.get('roots'), list) and data['roots'], 'roots required'
    assert all(isinstance(r, str) and r.strip() for r in data['roots']), 'invalid root'
    assert len(set(data['roots'])) == len(data['roots']), 'duplicate roots'
    seen = set()
    for q in data['queries']:
        assert q['query'] not in seen, 'duplicate query'
        seen.add(q['query'])
        assert q['depth'] in (0, 1, 2), 'invalid depth'
        assert q['status'] in ('ok', 'empty', 'blocked', 'error', 'pending'), 'invalid status'
        assert q.get('captured_at') or q['status'] == 'pending', 'timestamp required'
        terms = q.get('suggestions', [])
        assert bool(terms) == (q['status'] == 'ok'), 'status/suggestions mismatch'
        assert [s['rank'] for s in terms] == list(range(1, len(terms)+1)), 'invalid ranks'
        assert all(isinstance(s['term'], str) and s['term'].strip() for s in terms), 'invalid term'
        if q['status'] in ('ok', 'empty'):
            assert q.get('screenshots'), 'evidence required'
        for name in q.get('screenshots', []):
            p = (source / name).resolve()
            assert p.is_relative_to(source.resolve()) and p.is_file(), 'missing or unsafe evidence'

def root_queries(data, root):
    base = next((q for q in data['queries'] if q['query'] == root and q['depth'] == 0), None)
    if base is None:
        return [], False
    plan=planned_queries(data,root)
    children=set(plan)-{root}
    qs = [copy.deepcopy(base)]
    qs[0]['depth'] = 0
    by_term = {q['query']: q for q in data['queries']}
    for term in sorted(children):
        q = copy.deepcopy(by_term.get(term, {'query':term,'status':'pending','suggestions':[],'screenshots':[]}))
        q['depth'] = max(1,plan[term])
        qs.append(q)
    done = {q['query'] for q in qs if q['status'] in ('ok', 'empty')}
    return qs, base['status'] in ('ok', 'empty') and children.issubset(done) and not any(q.get('list_truncated') for q in qs)

def render(store):
    roots = {}
    batches = []
    for batch in store['batches']:
        mapping = {}
        for root in batch['capture']['roots']:
            qs, complete = root_queries(batch['capture'], root)
            item = dict(queries=qs, complete=complete, batch=batch['id'], analysis=analyze(root, qs, store.get('agent_analysis', {}).get(batch['id'], {}).get(root)))
            item['expansion_depth']=batch['capture'].get('expansion_depth',1)
            item['paths']=source_paths(batch['capture'],root)
            item['third_level_queries']=[q['query'] for q in qs if q['depth']==2]
            mapping[root] = item
            if complete or root not in roots or not roots[root]['complete']:
                roots[root] = item
        dates = sorted({q.get('captured_at','')[:10] for q in batch['capture']['queries']} - {''})
        batches.append(dict(id=batch['id'], roots=mapping, date=' / '.join(dates)))
    assets = Path(__file__).resolve().parent.parent / 'assets'
    payload = json.dumps(dict(roots=roots, batches=batches), ensure_ascii=False).replace('<', '\\u003c')
    template = (assets / 'research.html').read_text(encoding='utf-8')
    kind = '模拟数据 · 不代表平台真实结果' if store['batches'][0]['capture']['data_kind']=='synthetic' else '真实浏览器采集 · 历史样本'
    template = template.replace('本地研究 · 非实时监控', kind)
    template = re.sub(r'<section id="actions".*?</section>', '<section id="actions" class="pane"><div class="section-head"><h2>运营建议</h2><span class="badge" id="analysisStatus"></span></div><p class="hint" id="analysisSummary"></p><div class="action-grid" id="analysisCards"></div><div class="table-wrap" id="analysisTable"></div></section>', template, flags=re.S)
    template = template.replace('<p>待解读：采集词条与运营判断分开保存，不自动套用其他品类结论。</p>', '<p id="analysisNote"></p>')
    js = (assets / 'analysis.js').read_text(encoding='utf-8') + '\n' + (assets / 'research.js').read_text(encoding='utf-8')
    js = js.replace('renderRows();requestAnimationFrame(draw)', 'renderRows();renderAnalysis(entries);requestAnimationFrame(draw)').replace('当前计划已完成 · 待解读', '当前计划已完成 · 已生成初步分析').replace('当前计划有未采集项 · 待解读', '当前计划未完成 · 已分析现有词')
    return template.replace('__CSS__', (assets / 'research.css').read_text(encoding='utf-8')).replace('__JS__', js).replace('__DATA__', payload)

def append(project, capture):
    project = Path(project)
    source = Path(capture).resolve()
    data, _, _ = load_capture(source)
    validate(data, source.parent)
    project.mkdir(parents=True, exist_ok=True)
    state = project / 'research-project.json'
    report = project / '淘宝关键词研究.html'
    if report.exists() and not state.exists():
        raise FileExistsError('目标目录已有独立报告，不能覆盖；请选择研究项目目录')
    store = json.loads(state.read_text(encoding='utf-8')) if state.exists() else {'version': 1, 'batches': []}
    if any(b['capture'].get('platform') != 'taobao' for b in store['batches']):
        raise ValueError('目标项目含其他平台数据；请选择独立淘宝项目')
    if any(b['capture'].get('data_kind') != data['data_kind'] for b in store['batches']):
        raise ValueError('真实采集与模拟数据必须使用不同研究项目')
    agent_file = project / 'agent-analysis.json'
    if agent_file.exists():
        store['agent_analysis'] = json.loads(agent_file.read_text(encoding='utf-8-sig'))
    digest = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:20]
    if any(b['id'] == digest for b in store['batches']):
        page = render(store)
        atomic(state, json.dumps(store, ensure_ascii=False, indent=2))
        atomic(project / '淘宝关键词研究.html', page)
        return 'duplicate: no change'
    # Copy evidence under immutable content-addressed names before rendering.
    for q in data['queries']:
        names = []
        mapped = {}
        for name in q.get('screenshots', []):
            raw = (source.parent / name).read_bytes()
            key = hashlib.sha256(raw).hexdigest()
            suffix = Path(name).suffix.lower()
            assert suffix in ('.png', '.jpg', '.jpeg', '.webp'), 'unsupported image'
            dest = project / 'evidence' / (key + suffix)
            dest.parent.mkdir(exist_ok=True)
            if not dest.exists():
                dest.write_bytes(raw)
            names.append(dest.relative_to(project).as_posix())
            mapped[name] = names[-1]
        q['screenshots'] = names
        for suggestion in q.get('suggestions', []):
            if suggestion.get('screenshot'):
                suggestion['screenshot'] = mapped[suggestion['screenshot']]
    store['batches'].append({'id': digest, 'capture': data})
    page = render(store)  # All validation/rendering happens before replacing current state.
    # One authoritative atomic file; report is a regenerable view of that file.
    atomic(state, json.dumps(store, ensure_ascii=False, indent=2))
    atomic(project / '淘宝关键词研究.html', page)
    return str(project / '淘宝关键词研究.html')

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', required=True, help='Existing project by default; choose another directory only for a new project')
    p.add_argument('--input', required=True)
    args = p.parse_args()
    print(append(args.project, args.input))
