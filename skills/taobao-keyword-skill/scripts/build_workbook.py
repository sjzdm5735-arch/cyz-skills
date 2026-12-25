"""Validate Taobao autocomplete captures and export a two-level keyword workbook."""
from __future__ import annotations
import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlparse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter
from score_keywords import ALIASES, load_profile, score_keyword
from capture_scope import planned_queries,source_paths,validate_scope

STATUSES = {'ok', 'empty', 'blocked', 'error', 'pending'}

SCORE_BANDS = ((1, 3, 'FFC7CE'), (4, 6, 'FFEB9C'), (7, 10, 'C6EFCE'))

def apply_score_colors(ws, columns):
    """Color heuristic scores without changing values; rules follow later edits."""
    if ws.max_row < 2:
        return
    for column in columns:
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row, column)
            if type(cell.value) not in (int, float):
                continue
            for low, high, color in SCORE_BANDS:
                if low <= cell.value <= high:
                    cell.fill = PatternFill('solid', fgColor=color)
                    break
        letter = get_column_letter(column)
        for low, high, color in SCORE_BANDS:
            ws.conditional_formatting.add(
                f'{letter}2:{letter}{ws.max_row}',
                CellIsRule(operator='between', formula=[str(low), str(high)],
                           fill=PatternFill('solid', fgColor=color)))

def clean(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{label} 必须是非空文本')
    return value.strip()

def safe_cell(value):
    if isinstance(value, str) and value.startswith(('=', '+', '-', '@')):
        return "'" + value
    return value

def evidence_path(value, base):
    p = Path(clean(value, '截图路径'))
    if p.is_absolute() or '..' in p.parts or p.suffix.lower() not in {'.png', '.jpg', '.jpeg', '.webp'}:
        raise ValueError(f'无效截图路径: {value}')
    resolved = (base / p).resolve()
    if not resolved.is_relative_to(base.resolve()) or not resolved.is_file():
        raise ValueError(f'截图不存在: {value}')
    return p.as_posix()

def load_capture(path):
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    if data.get('platform') != 'taobao':
        raise ValueError('platform 必须是 taobao')
    if data.get('capture_mode') not in {'manual_observation','single_query','scoped_stepwise'}:
        raise ValueError('capture_mode须为manual_observation、single_query或明确授权的scoped_stepwise')
    levels=data.get('expansion_depth',1)
    if type(levels) is not int or levels not in (1,2):
        raise ValueError('expansion_depth 必须为1或2；2仅表示离线两层计划')
    if data.get('data_kind') not in {'real', 'synthetic'}:
        raise ValueError('data_kind 必须区分 real / synthetic')
    roots = data.get('roots')
    if not isinstance(roots, list) or not roots:
        raise ValueError('roots 必须是非空数组')
    cleaned = [clean(x, '根词') for x in roots]
    if len(set(cleaned)) != len(cleaned):
        raise ValueError('根词不能重复')
    roots = cleaned
    clean(data.get('industry'), '行业')
    clean(data.get('conversion_goal'), '转化目标')
    queries = data.get('queries')
    if not isinstance(queries, list):
        raise ValueError('queries 必须是数组')
    by_term = {}
    for i, q in enumerate(queries, 1):
        if not isinstance(q, dict):
            raise ValueError(f'queries[{i}] 必须是对象')
        term = clean(q.get('query'), '检索词')
        if q.get('list_truncated', False) not in (True, False):
            raise ValueError(f'{term}: list_truncated 必须是布尔值')
        if term in by_term:
            raise ValueError(f'检索词重复采集: {term}')
        if q.get('status') not in STATUSES:
            raise ValueError(f'{term}: 无效状态')
        depth = q.get('depth')
        allowed_depths=(0,1,2) if data['capture_mode']=='scoped_stepwise' else (0,1)
        if type(depth) is not int or depth not in allowed_depths:
            raise ValueError(f'{term}: 无效查询层级')
        if term in roots and depth != 0:
            raise ValueError(f'{term}: 词根的 depth 必须为 0')
        if term not in roots and depth not in ((1,2) if data['capture_mode']=='scoped_stepwise' else (1,)):
            raise ValueError(f'{term}: 非词根的 depth 必须为 1')
        if levels == 1 and depth == 1:
            raise ValueError('单层研究不可混入第二层查询')
        if q['status'] != 'pending':
            captured_at = clean(q.get('captured_at'), f'{term}: 采集时间')
            try:
                parsed_at = datetime.fromisoformat(captured_at.replace('Z', '+00:00'))
            except ValueError as exc:
                raise ValueError(f'{term}: 采集时间不是 ISO 8601') from exc
            if 'T' not in captured_at or parsed_at.utcoffset() is None:
                raise ValueError(f'{term}: 采集时间需包含时区')
        url = q.get('page_url', '')
        if q['status'] in {'ok', 'empty'} and not url:
            raise ValueError(f'{term}: 已访问页面需记录 URL')
        if q['status'] in {'ok', 'empty'}:
            operator=q.get('input_operator')
            if operator not in {'human','agent'} or (data['capture_mode']=='manual_observation' and operator!='human'):
                raise ValueError(f'{term}: 输入来源与人工观察模式不符')
            if q.get('risk_check') != 'clear':
                raise ValueError(f'{term}: 正常结果必须记录当次未见风险提示；无法判断时不标ok/empty')
            if q.get('observed_input') != term:
                raise ValueError(f'{term}: 输入核对不一致')
            if q.get('page_url_before') != url:
                raise ValueError(f'{term}: 输入前后 URL 发生变化或缺失')
            if q['status'] == 'empty' and not q.get('empty_confirmation'):
                raise ValueError(f'{term}: 缺少空列表确认依据')
            samples = q.get('stability_samples', [])
            if len(samples) < 2:
                raise ValueError(f'{term}: 缺少连续稳定观察')
            expected = [s['term'] for s in q.get('suggestions', [])]
            for sample in samples[-2:]:
                if sample.get('observed_input') != term or sample.get('terms') != expected:
                    raise ValueError(f'{term}: 稳定观察与输入或结果不符')
            stamps=[datetime.fromisoformat(s['captured_at'].replace('Z','+00:00')) for s in samples[-2:]]
            if any(t.utcoffset() is None for t in stamps) or (stamps[1]-stamps[0]).total_seconds()<1:
                raise ValueError(f'{term}: 稳定观察需带时区且间隔至少1秒')
        if url and (not isinstance(url, str) or urlparse(url).hostname not in {'taobao.com', 'www.taobao.com'} or urlparse(url).scheme != 'https'):
            raise ValueError(f'{term}: 页面 URL 不是淘宝')
        shots = q.get('screenshots', [])
        if not isinstance(shots, list):
            raise ValueError(f'{term}: screenshots 必须是数组')
        q['screenshots'] = [evidence_path(s, path.parent) for s in shots]
        suggestions = q.get('suggestions', [])
        if not isinstance(suggestions, list):
            raise ValueError(f'{term}: suggestions 必须是数组')
        seen_rank, seen_term = set(), set()
        for s in suggestions:
            if not isinstance(s, dict):
                raise ValueError(f'{term}: 无效建议词')
            word = clean(s.get('term'), '相关词')
            rank = s.get('rank')
            if type(rank) is not int or rank < 1 or rank in seen_rank or word in seen_term:
                raise ValueError(f'{term}: 下拉位置或建议词重复')
            seen_rank.add(rank); seen_term.add(word)
            if s.get('screenshot') and s['screenshot'] not in q['screenshots']:
                raise ValueError(f'{term}: 建议行截图不属于本查询')
            if len(q['screenshots']) > 1 and not s.get('screenshot'):
                raise ValueError(f'{term}: 多张截图必须逐条指定来源')
        if q['status'] == 'ok' and (not suggestions or not shots):
            raise ValueError(f'{term}: ok 状态需要建议词和截图')
        if q['status'] == 'empty' and not shots:
            raise ValueError(f'{term}: empty 状态需要空列表截图')
        if q['status'] != 'ok' and suggestions:
            raise ValueError(f'{term}: 非 ok 状态不能含建议词')
        if [s['rank'] for s in suggestions] != list(range(1,len(suggestions)+1)):
            raise ValueError(f'{term}: 下拉位置必须连续')
        if q['status'] in {'blocked', 'error'}:
            clean(q.get('note'), f'{term}: 受阻或报错原因')
        by_term[term] = q
    first_layer = {s['term'] for root in roots for s in by_term.get(root, {}).get('suggestions', [])}
    if data['capture_mode']=='scoped_stepwise':
        validate_scope(data,by_term)
    elif any(term not in roots and term not in first_layer for term in by_term):
        raise ValueError('非根检索不是本批次的第一层建议词')
    if data['capture_mode']=='single_query' and sum(q['status']!='pending' for q in queries)>1:
        raise ValueError('single_query 一批只允许一个已尝试查询，不允许自动扩展')
    return data, roots, by_term

def make_rows(roots, by_term, profile, data=None):
    if data is not None:
        rows=[]
        for root in roots:
            for item in source_paths(data,root):
                q=by_term[item['query']];score,reason=score_keyword(item['term'],profile)
                path=item['path'];positions=item['positions']
                rows.append([root,item['depth'],item['query'],item['term'],item['rank'],score,path[1] if len(path)>2 else '',positions[0] if len(path)>2 else '',q.get('captured_at',''),q.get('page_url',''),item['screenshot'],reason,path[2] if len(path)>3 else '',positions[1] if len(path)>3 else '', ' → '.join(path)])
        return rows
    rows = []
    for root in roots:
        q = by_term.get(root)
        if not q or q['status'] != 'ok':
            continue
        for first in sorted(q['suggestions'], key=lambda s:s['rank']):
            term = first['term'].strip()
            score, reason = score_keyword(term, profile)
            rows.append([root, 1, root, term, first['rank'], score, '', '', q.get('captured_at',''), q.get('page_url',''), first.get('screenshot', q['screenshots'][0]), reason])
            if term == root:
                continue
            child = by_term.get(term)
            if child and child['status'] == 'ok':
                for second in sorted(child['suggestions'], key=lambda s:s['rank']):
                    word = second['term'].strip()
                    score, reason = score_keyword(word, profile)
                    rows.append([root, 2, term, word, second['rank'], score, term, first['rank'], child.get('captured_at',''), child.get('page_url',''), second.get('screenshot', child['screenshots'][0]), reason])
    return rows

def pending_queries(roots, by_term, levels=2):
    required = list(roots)
    for root in roots:
        q = by_term.get(root)
        if levels == 2 and q and q['status'] == 'ok':
            required.extend(s['term'].strip() for s in sorted(q['suggestions'], key=lambda x:x['rank']))
    incomplete = []
    for term in dict.fromkeys(required):
        q = by_term.get(term)
        if not q or q['status'] in {'pending', 'blocked', 'error'}:
            status = q['status'] if q else 'pending'
            incomplete.append((term, status, q.get('note', '') if q else '尚未检索'))
    return incomplete

def add_sheet(wb, title, headers, rows):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for row in rows:
        ws.append([safe_cell(v) for v in row])
    ws.freeze_panes = 'C2'
    ws.auto_filter.ref = ws.dimensions
    ws.row_dimensions[1].height = 27
    for cell in ws[1]:
        cell.fill = PatternFill('solid', fgColor='123B5D')
        cell.font = Font(color='FFFFFF', bold=True)
        cell.alignment = Alignment(vertical='center')
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        length = max(len(str(c.value or '')) for c in col)
        ws.column_dimensions[letter].width = min(max(length * 1.5, 12), 48)
    return ws

def build(input_path, output_path, industry=None, profile_path=None):
    if output_path.exists():
        raise FileExistsError('Excel 已存在，请选择新文件名')
    if input_path.resolve().parent != output_path.resolve().parent:
        raise ValueError('Excel 必须与采集 JSON 放在同一目录，确保截图相对链接可用')
    data, roots, by_term = load_capture(input_path)
    if industry and ALIASES.get(industry, industry) != ALIASES.get(data['industry'], data['industry']):
        raise ValueError('命令行行业与采集 JSON 的行业不一致')
    selected = industry or data.get('industry')
    profile = load_profile(selected, profile_path)
    if data['conversion_goal'].strip() != profile['conversion_goal'].strip():
        raise ValueError('采集 JSON 的转化目标与评分画像不一致')
    rows = make_rows(roots, by_term, profile, data)
    wb = Workbook(); wb.remove(wb.active)
    ws = add_sheet(wb, '关键词表', ['根词','建议层级','检索词','下拉联想词','下拉位置','词面意图评分（10分，规则推断）','一级相关词','一级位置','采集时间','页面URL','截图','评分理由','二级相关词','二级位置','完整来源路径'], rows)
    for i, row in enumerate(rows, 2):
        ws.cell(i, 6).number_format = '0'
        ws.cell(i, 11).hyperlink = row[10]
        ws.cell(i, 11).style = 'Hyperlink'
    apply_score_colors(ws, [6])
    records = []
    for term, q in by_term.items():
        records.append([term, q.get('depth',''), q['status'], len(q['suggestions']), q.get('captured_at',''), q.get('page_url',''), ', '.join(q['screenshots']), q.get('note','')])
    add_sheet(wb, '采集记录', ['检索词','查询层级','状态','建议词数','采集时间','页面URL','截图','备注'], records)
    evidence = [[term, q.get('depth', ''), index, path]
                for term, q in by_term.items()
                for index, path in enumerate(q['screenshots'], 1)]
    evidence_ws = add_sheet(wb, '截图索引', ['检索词','查询层级','截图序号','截图路径'], evidence)
    for row_number, item in enumerate(evidence, 2):
        evidence_ws.cell(row_number, 4).hyperlink = item[3]
        evidence_ws.cell(row_number, 4).style = 'Hyperlink'
    unique = {}
    for row in rows:
        term = row[3]
        if term not in unique:
            unique[term] = [term,row[5],row[11],0,set()]
        unique[term][3] += 1; unique[term][4].add(row[0])
    unique_ws = add_sheet(wb, '去重词库', ['下拉联想词','词面意图评分（10分，规则推断）','评分理由','出现路径数','根词'], [[v[0],v[1],v[2],v[3],'、'.join(sorted(v[4]))] for v in unique.values()])
    apply_score_colors(unique_ws, [2])
    if data['capture_mode']=='scoped_stepwise':
        pending=[(term,by_term.get(term,{}).get('status','pending'),by_term.get(term,{}).get('note','尚未查询')) for term in planned_queries(data) if by_term.get(term,{}).get('status') not in {'ok','empty'}]
    else:
        pending = pending_queries(roots, by_term, data.get('expansion_depth',1))
    add_sheet(wb, '待采集', ['检索词','状态','说明'], pending)
    add_sheet(wb, '口径说明', ['项目','说明'], [['数据类型',data['data_kind']],['评分','词面规则推断，非搜索量、热度、成交量或实际商业价值'],['路径','同一词由不同根词或分支出现时保留来源路径，唯一词另行去重'],['完整性','待采集为0且无列表截断才表示本批既定两层完成；空结果不证明平台永远无词']])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with NamedTemporaryFile(dir=output_path.parent, prefix='.taobao-', suffix='.xlsx', delete=False) as handle:
            temp_path = Path(handle.name)
        wb.save(temp_path)
        os.replace(temp_path, output_path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return len(rows), len(unique), len(pending)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True, type=Path)
    ap.add_argument('--output', required=True, type=Path)
    ap.add_argument('--industry')
    ap.add_argument('--profile', type=Path)
    args = ap.parse_args()
    print('路径行数、去重词数、待采集数:', *build(args.input,args.output,args.industry,args.profile))
if __name__ == '__main__': main()
