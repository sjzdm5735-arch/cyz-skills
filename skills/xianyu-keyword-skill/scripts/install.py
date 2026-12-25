"""Install the reviewed skill bundle into a new target folder (no overwrite)."""
import argparse
import shutil
from pathlib import Path

FILES=['SKILL.md','README.md','LICENSE','NOTICE.md','requirements.txt','manifest.json']
DIRS=['scripts','references','assets','agents','reports']

def bundle_files(source):
    for name in FILES:
        path=source/name
        if not path.is_file():raise FileNotFoundError(name)
        yield path
    for name in DIRS:
        for path in sorted((source/name).rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix.lower() in {'.py','.md','.html','.css','.js','.yaml','.json'}:
                yield path

def install(source,target):
    if target.exists():raise FileExistsError('安装目录已存在，不覆盖；先选择新的目录或由用户处理已有版本')
    files=list(bundle_files(source))
    target.mkdir(parents=True)
    for path in files:
        dest=target/path.relative_to(source);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest)
    return len(files)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--target',type=Path,required=True);args=p.parse_args()
    print('Installed files:',install(Path(__file__).resolve().parents[1],args.target.resolve()))
