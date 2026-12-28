"""Run only local synthetic tests. Never call a provider."""
import sys, subprocess, pathlib, shutil, os
ROOT = pathlib.Path(__file__).resolve().parent
SCRIPTS = ['narrative_test.py','binding_test.py','asset_test.py','story_test.py','self_test.py','mixed_dim_test.py','landscape_test.py','provider_test.py','custom_provider_test.py','preview_test.py','h3_prompt_test.py','model_prompt_test.py']
def main():
    for name in ('ffmpeg','ffprobe'):
        if not (os.environ.get('ALIEN_'+name.upper()) or shutil.which(name)):
            raise SystemExit(name+' missing; set ALIEN_'+name.upper()+' or PATH')
    for name in SCRIPTS:
        print('RUN',name,flush=True)
        subprocess.run([sys.executable,'-B',str(ROOT/name)],check=True,cwd=ROOT.parent)
    print('PASS: 12 offline suites (synthetic fixtures)',flush=True)
if __name__=='__main__':
    main()
