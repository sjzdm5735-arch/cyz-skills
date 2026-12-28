"""Synthetic local-only media, no provider request."""
from pathlib import Path
import tempfile,json,copy
from narrative_test import make_fixture,save
from binding_test import make_bound_fixture,lock_card,reject
from binding_gate import check_card,digest
import media_flow as mf
import wan
def main():
    with tempfile.TemporaryDirectory() as t:
        r=Path(t);make_fixture(r,True)
        card="03_shots/G01-v001.json"
        c={"id":"G01","version":1,"duration":2,"ratio":"16:9","resolution":"480P","audio":True,"prompt_extend":False,"prompt":"Synthetic test prompt, not a real product.","media":[]}
        save(r/card,c);p=make_bound_fixture(r,card)
        reject(lambda:check_card(r,card))
        p["ratio"]="16:9";save(r/"01_plan/plan.json",p);lock_card(r,card)
        assert check_card(r,card)["record_pass"]
        req,_=wan.prepare(r,card);assert req["parameters"]["ratio"]=="16:9"
        clip="04_clips/G01-v001.mp4";f=r/clip;f.parent.mkdir()
        mf.run([mf.tool("ffmpeg"),"-v","error","-f","lavfi","-i","color=c=blue:s=640x360:r=24:d=2","-f","lavfi","-i","sine=frequency=300:sample_rate=48000:d=2","-t","2","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-n",str(f)])
        reject(lambda:mf.qc(r,clip,"05_qc/reject",2,"16:9",[2.01]))
        assert not (r/"05_qc/reject").exists()
        vert=mf.qc(r,clip,"05_qc/wrong",2,"9:16");assert not vert["technical_pass"]
        q="05_qc/ok";rep=mf.qc(r,clip,q,2,"16:9",[.4,1.3]);assert rep["technical_pass"] and len(rep["action_frames"])==2 and all((r/q/x["file"]).is_file() for x in rep["action_frames"])
        m={"plan_sha256":digest(r/"01_plan/plan.json"),"clips":[{"id":"G01","version":1,"file":clip,"sha256":rep["sha256"],"qc":q+"/report.json","approved":True,"visual_audio_review":"pass","approved_card":card,"card_sha256":digest(r/card)}]}
        save(r/"manifest.json",m)
        z=mf.assemble(r,"01_plan/plan.json","manifest.json","out/fixture.mp4")
        assert z["ratio"]=="16:9" and z["width"]==640 and z["height"]==360 and abs(z["duration"]-2)<.06
        print(json.dumps({"landscape_mock_request":True,"mismatched_ratio_rejected":True,"action_frames":rep["action_frames"],"invalid_time_rejected":True,"actual_local_assembly":z}))
if __name__=="__main__":main()
