"""Offline tests. Synthetic color clips are fixtures, never real generation."""
import os, tempfile, json, sys, subprocess, hashlib
from pathlib import Path
from decimal import Decimal
import wan, media_flow as mf
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False),encoding="utf8")
def expect_fail(fn):
    try:fn()
    except (wan.Guard,FileExistsError,ValueError):return
    raise AssertionError("expected rejection")
def main():
    # mock data only; no provider requests are sent.
    with tempfile.TemporaryDirectory() as t:
        root=Path(t).resolve();card="03_shots/G01-v001.json"
        c={"id":"G01","version":1,"duration":5,"resolution":"720P","ratio":"9:16","audio":True,"prompt_extend":False,"prompt":"Synthetic test prompt, not a real product.", "media":[]}
        save(root/card,c)
        from narrative_test import make_fixture
        body,summary=wan.prepare(root,card)
        expect_fail(lambda:wan.submit(root,card,summary["approval_sha256"],"3"))
        make_fixture(root,approved=True)
        from binding_test import make_bound_fixture,lock_card
        make_bound_fixture(root,card)
        assert body["parameters"]["watermark"] and summary["cost_cny_estimate"]=="3.00" and "media" not in body["input"]
        expect_fail(lambda:wan.submit(root,card,"wrong","3"))
        expect_fail(lambda:wan.submit(root,card,summary["approval_sha256"],"1.50"))
        # Fully replace network calls with in-process mock, no secret access.
        wan.endpoint=lambda:("https://mock.invalid/api/v1","synthetic-key")
        calls=[]
        def fake(base,key,path,body=None):
            calls.append((path,body is not None))
            return {"output":{"task_id":"synthetic-test-1","task_status":"PENDING"}}
        wan.api_request=fake
        s=wan.submit(root,card,summary["approval_sha256"],"3")
        assert len(calls)==1 and s["status"]=="SUBMITTED"
        expect_fail(lambda:wan.submit(root,card,summary["approval_sha256"],"3"));assert len(calls)==1
        assert wan.fetch(root,"G01-v001")["status"]=="PENDING"
        c["version"]=2;card="03_shots/G01-v002.json";save(root/card,c);lock_card(root,card);_,s2=wan.prepare(root,card)
        def broken(*a,**kw):raise TimeoutError
        wan.api_request=broken
        expect_fail(lambda:wan.submit(root,card,s2["approval_sha256"],"3"))
        assert wan.read_json(root/"jobs/G01-v002.json")["status"]=="SUBMISSION_UNCERTAIN"
        expect_fail(lambda:wan.submit(root,card,s2["approval_sha256"],"3"))
        c["media"]=[{"type":"reference_video","path":"test.mp4"}];save(root/card,c);expect_fail(lambda:wan.prepare(root,card))
        c["media"]=[{"type":"reference_image","path":"../outside.jpg"}];save(root/card,c);expect_fail(lambda:wan.prepare(root,card))
        print("PASS: request shape, cost, digest, insufficient budget, duplicate submit, uncertain task, unsupported video, outside path (mock; no network)")
        # Actual media test, all clips artificial and clearly isolated. No external media.
        ff=mf.tool("ffmpeg");(root/"04_clips").mkdir()
        src=root/"04_clips/G01-v001.mp4"
        mf.run([ff,"-v","error","-f","lavfi","-i","color=c=blue:s=270x480:r=30:d=2","-f","lavfi","-i","anullsrc=r=48000:cl=stereo","-t","2","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-n",str(src)])
        rep=mf.qc(root,"04_clips/G01-v001.mp4","05_qc/test",2)
        assert rep["technical_pass"] and (root/"05_qc/test/tail.png").stat().st_size>0
        # Validate strict first-frame + reference_image conflict with real synthetic PNG.
        c["version"]=3;c["media"]=[{"type":"first_frame","path":"05_qc/test/tail.png"},{"type":"reference_image","path":"05_qc/test/tail.png"}];save(root/card,c);expect_fail(lambda:wan.prepare(root,card))
        c["media"]=c["media"][:1];save(root/card,c);assert wan.prepare(root,card)[0]["input"]["media"][0]["type"]=="first_frame"
        shots=[];clips=[]
        for i in range(1,9):
            gid=f"G{i:02}"
            shots.append({"id":gid,"stage":f"S{i}","start":(i-1)*2,"end":i*2,"scene":"synthetic","action":"fixture","dialogue":"none","end_state":"fixture","evidence":[],"truth":"fiction"})
            clip=f"04_clips/{gid}-v001.mp4"
            if i>1: (root/clip).write_bytes(src.read_bytes())
            # Identical synthetic bytes; a fixture record for each clip, not actual human review.
            q=f"05_qc/{gid}/report.json";save(root/q,dict(rep,clip=clip))
            clips.append({"id":gid,"version":1,"file":clip,"sha256":rep["sha256"],"qc":q,"approved":True,"visual_audio_review":"pass"})
        plan={"duration":16,"shots":shots};save(root/"plan.json",plan);save(root/"manifest.json",{"clips":clips})
        assert mf.validate(root,"plan.json")["duration"]==16
        clips[0]["approved"]=False;save(root/"manifest.json",{"clips":clips});expect_fail(lambda:mf.assemble(root,"plan.json","manifest.json","out/reject.mp4"))
        clips[0]["approved"]=True;clips[0]["sha256"]="wrong";save(root/"manifest.json",{"clips":clips});expect_fail(lambda:mf.assemble(root,"plan.json","manifest.json","out/reject.mp4"))
        clips[0]["sha256"]=rep["sha256"];save(root/"manifest.json",{"clips":clips})
        result=mf.assemble(root,"plan.json","manifest.json","out/fixture.mp4");assert abs(result["duration"]-16)<.75 and result["audio"]
        print("PASS: real FFmpeg synthetic decoding, 5 frame extracts incl actual tail, strict frame mode, plan checks, unapproved/hash rejection, 16s assembly")
if __name__=="__main__":main()
