"""Offline checkpoint tools. No browser, network, input automation or retries."""
import argparse
import copy
import json
import os
import tempfile
from pathlib import Path
from build_workbook import load_capture
from score_keywords import GOAL
from capture_scope import planned_queries

def write_checked(data,output):
    output=Path(output)
    if output.exists():raise FileExistsError('输出已存在；保留检查点，请使用新文件名')
    output.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=output.parent,suffix='.json',prefix='.validate-')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
        load_capture(Path(name))
        # Exclusive final creation avoids replacing concurrent/user changes.
        with output.open('x',encoding='utf-8') as f:f.write(Path(name).read_text(encoding='utf-8'))
    finally:Path(name).unlink(missing_ok=True)

def initialize(root,mode='manual_observation'):
    roots=root if isinstance(root,list) else [root]
    return dict(schema_version=1,platform='taobao',capture_mode=mode,data_kind='real',expansion_depth=1,industry='general',conversion_goal=GOAL,roots=roots[:],queries=[dict(query=r,depth=0,status='pending',suggestions=[]) for r in roots],risk_events=[])

def record(data,observation):
    result=copy.deepcopy(data)
    if result.get('risk_events') or any(q['status'] in {'blocked','error'} for q in result['queries']):
        raise ValueError('本批已因风险停止；不得续写正常结果，需用户明确恢复后建立新批次')
    matches=[i for i,q in enumerate(result['queries']) if q['query']==observation.get('query')]
    if len(matches)!=1:raise ValueError('观察词不在本批离线计划中')
    index=matches[0];old=result['queries'][index]
    if old['status']!='pending':raise ValueError('已尝试查询保留原记录，不覆盖或自动重试')
    if observation.get('depth')!=old['depth']:raise ValueError('层级不符')
    if observation.get('status')=='pending':raise ValueError('record须提供实际观察或失败原因')
    result['queries'][index]=copy.deepcopy(observation)
    if observation['status'] in {'blocked','error'}:
        result.setdefault('risk_events',[]).append(dict(query=observation['query'],captured_at=observation.get('captured_at'),reason=observation.get('note','')))
    return result

def plan(data):
    result=copy.deepcopy(data)
    if result['capture_mode']=='single_query':raise ValueError('单词模式不生成两层计划')
    result['expansion_depth']=2
    names={q['query'] for q in result['queries']}
    for q in list(result['queries']):
        if q['depth']==0 and q['status']=='ok':
            for s in q['suggestions']:
                if s['term'] not in names:
                    result['queries'].append(dict(query=s['term'],depth=1,status='pending',suggestions=[],note='离线候选；不授权或触发浏览器操作'))
                    names.add(s['term'])
    for term,depth in planned_queries(result).items():
        if term not in names:
            result['queries'].append(dict(query=term,depth=depth,status='pending',suggestions=[],note='明确范围内的离线待办，不触发浏览器操作'))
            names.add(term)
    return result

def authorize(data,request,max_queries,third=None):
    result=copy.deepcopy(data)
    if not request.strip():raise ValueError('需要用户明确请求，不能凭计划推断授权')
    if result.get('risk_events') or any(q['status'] in {'blocked','error'} for q in result['queries']):raise ValueError('停止的批次不得重新授权继续，需用户处理后建立新批次')
    result['capture_mode']='scoped_stepwise';result['expansion_depth']=2
    result['scope']=dict(user_request=request,roots=result['roots'][:],max_queries=max_queries,third_level_queries=[third] if third else [])
    return plan(result)

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    init=sub.add_parser('init');init.add_argument('--root',required=True,action='append');init.add_argument('--mode',choices=['manual_observation','single_query'],default='manual_observation');init.add_argument('--output',type=Path,required=True)
    for command in ['record','plan','authorize']:
        c=sub.add_parser(command);c.add_argument('--input',type=Path,required=True);c.add_argument('--output',type=Path,required=True)
        if command=='record':c.add_argument('--observation',type=Path,required=True)
        if command=='authorize':
            c.add_argument('--request',required=True);c.add_argument('--max-queries',type=int,required=True);c.add_argument('--third-query')
    args=p.parse_args()
    if args.command=='init':data=initialize(args.root,args.mode)
    else:
        if args.input.resolve().parent!=args.output.resolve().parent:raise ValueError('检查点保持同目录，避免截图相对路径失效')
        data,_,_=load_capture(args.input)
        if args.command=='plan':data=plan(data)
        elif args.command=='authorize':data=authorize(data,args.request,args.max_queries,args.third_query)
        else:data=record(data,json.loads(args.observation.read_text(encoding='utf-8-sig')))
    write_checked(data,args.output);print(args.output)

if __name__=='__main__':main()
