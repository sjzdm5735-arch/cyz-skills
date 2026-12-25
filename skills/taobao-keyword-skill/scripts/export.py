"""Export an evidence-checked capture and append it to a research project."""
import argparse
import json
import shutil
from pathlib import Path
from build_workbook import build, load_capture
from research_project import append

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path,help='New private batch directory')
    p.add_argument('--project',type=Path,help='Existing research project to append to')
    args=p.parse_args()
    data,_,_=load_capture(args.source)
    if args.output.exists():raise FileExistsError('批次输出目录已存在，请使用新目录')
    args.output.mkdir(parents=True)
    for q in data['queries']:
        for name in q.get('screenshots',[]):
            dest=args.output/name;dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():shutil.copyfile(args.source.parent/name,dest)
    capture=args.output/'capture.json'
    capture.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print('路径、唯一词、未完成查询:',*build(capture,args.output/'淘宝下拉词.xlsx'))
    print(append(args.project or args.output/'research',capture))

if __name__=='__main__':main()
