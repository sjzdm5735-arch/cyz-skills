"""Resolve explicitly bounded query plans and provenance paths, offline only."""
from datetime import datetime

def planned_queries(data,root=None):
    mapping={q['query']:q for q in data['queries']}
    result={}
    roots=[root] if root else data['roots']
    for term in roots:result[term]=0
    if data.get('expansion_depth',1)==2:
        for term in roots:
            for s in mapping.get(term,{}).get('suggestions',[]):
                result.setdefault(s['term'],0 if s['term'] in data['roots'] else 1)
        selected=data.get('scope',{}).get('third_level_queries',[])
        second={s['term'] for term in list(result) if term not in roots for s in mapping.get(term,{}).get('suggestions',[])}
        for term in selected:
            if term in second:result.setdefault(term,2)
    return result

def source_paths(data,root):
    mapping={q['query']:q for q in data['queries']}
    selected=set(data.get('scope',{}).get('third_level_queries',[]))
    rows=[]
    def emit(query,s,ancestors,positions):
        rows.append(dict(root=root,query=query,term=s['term'],rank=s['rank'],depth=len(ancestors),path=ancestors+[s['term']],positions=positions+[s['rank']],screenshot=s.get('screenshot') or mapping[query]['screenshots'][0]))
    base=mapping.get(root,{})
    if base.get('status')!='ok':return rows
    for first in base['suggestions']:
        emit(root,first,[root],[])
        term=first['term'];child=mapping.get(term,{})
        if data.get('expansion_depth',1)!=2 or term==root or child.get('status')!='ok':continue
        for second in child['suggestions']:
            emit(term,second,[root,term],[first['rank']])
            word=second['term'];third=mapping.get(word,{})
            if word not in selected or word in (root,term) or third.get('status')!='ok':continue
            for last in third['suggestions']:
                emit(word,last,[root,term,word],[first['rank'],second['rank']])
    return rows

def validate_scope(data,mapping):
    scope=data.get('scope')
    if not isinstance(scope,dict) or not isinstance(scope.get('user_request'),str) or not scope['user_request'].strip():
        raise ValueError('scoped_stepwise需要明确用户请求记录')
    if scope.get('roots')!=data['roots'] or data.get('expansion_depth')!=2:
        raise ValueError('授权词根或两层范围不一致')
    limit=scope.get('max_queries')
    if type(limit) is not int or not 1<=limit<=50:raise ValueError('需设定1至50的明确查询上限，不是安全频率保证')
    if sum(q['status']!='pending' for q in mapping.values())>limit:raise ValueError('已尝试查询超过授权上限')
    third=scope.get('third_level_queries',[])
    if not isinstance(third,list) or len(third)>1 or any(not isinstance(t,str) or not t for t in third):raise ValueError('只允许明确选择一个二级词继续查询')
    if any(t not in planned_queries(data) for t in third):raise ValueError('继续查询的词不属于已采到的二级词')
    first={s['term'] for root in data['roots'] for s in mapping.get(root,{}).get('suggestions',[])}
    if any(t in first or t in data['roots'] for t in third):raise ValueError('指定二级词应是新的非词根、非一级查询，避免循环扩大')
    plan=planned_queries(data)
    for term,q in mapping.items():
        if term not in plan or q['depth']!=plan[term]:raise ValueError('查询不在明确层级计划内: '+term)
    stopped=[q for q in mapping.values() if q['status'] in {'blocked','error'}]
    if stopped:
        stamp=lambda q:datetime.fromisoformat(q['captured_at'].replace('Z','+00:00'))
        first=min(stamp(q) for q in stopped)
        if any(q['status'] in {'ok','empty'} and stamp(q)>first for q in mapping.values()):raise ValueError('同批停止事件后不得继续采集')
