"""Mixed-dimension 24fps fixtures reproduce native WorkBuddy's actual shape, not real media."""
from pathlib import Path
import tempfile,json,subprocess
import media_flow as mf
def main():
    with tempfile.TemporaryDirectory() as t:
        root=Path(t);(root/'04_clips').mkdir();shots=[];clips=[]
        dims=[(482,846),(482,848),(480,854),(478,854),(478,854),(478,854)]
        stages=[['S1','S2'],['S3'],['S4'],['S5'],['S6','S7'],['S8']]
        for i,(w,h) in enumerate(dims,1):
            gid=f'G{i:02}';file=f'04_clips/{gid}-v001.mp4';f=root/file
            subprocess.run([mf.tool('ffmpeg'),'-v','error','-f','lavfi','-i',f'color=c=blue:s={w}x{h}:r=24:d=6','-f','lavfi','-i',f'sine=frequency={200+i*50}:sample_rate=48000:d=6','-frames:v','121','-t','5.041667','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-n',str(f)],check=True)
            q=f'05_qc/{gid}';r=mf.qc(root,file,q,5);assert r['technical_pass']
            shots.append({'id':gid,'stages':stages[i-1],'start':(i-1)*5,'end':i*5,'scene':'synthetic test','action':'fixture','dialogue':'none','end_state':'fixture','evidence':[],'truth':'fiction'})
            clips.append({'id':gid,'version':1,'file':file,'sha256':r['sha256'],'qc':q+'/report.json','approved':True,'visual_audio_review':'pass'})
        (root/'plan.json').write_text(json.dumps({'duration':30,'shots':shots}),encoding='utf8')
        (root/'manifest.json').write_text(json.dumps({'clips':clips}),encoding='utf8')
        r=mf.assemble(root,'plan.json','manifest.json','out/test.mp4')
        assert r['width']==486 and r['height']==864 and r['fps']=='24/1' and r['frames']==726 and abs(r['duration']-30.25)<0.03 and abs(r['audio_duration']-30.25)<0.03,r
        print(json.dumps({'mixed_dim_fixture_pass':True,'input_dims':dims,'expected_frames':726,'result':r},ensure_ascii=True))
if __name__=='__main__':main()
