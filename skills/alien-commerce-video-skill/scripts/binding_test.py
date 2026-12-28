"""Adversarial v0.6 tests. All approvals, cards and provider operations are fixtures."""
from pathlib import Path
import tempfile,hashlib,json,copy
from narrative_test import review,save,make_fixture
from narrative_gate import check,GateError,scene_blocks
from binding_gate import plan_check,check_card,digest
def reject(fn):
    try:fn()
    except (GateError,ValueError,KeyError,TypeError,OSError):return
    raise AssertionError("expected rejection")
def make_bound_fixture(root, card_rel):
    root=Path(root);d=json.loads((root/"01_plan/story_review.json").read_text("utf8"))
    blocks=scene_blocks((root/d["script"]).read_text("utf8"));cp=root/card_rel;c=json.loads(cp.read_text("utf8"))
    beats=[{"id":k,"quote":max(v.strip().splitlines(),key=len)} for k,v in blocks.items()]
    action="Synthetic test prompt";dialogue="not a real product."
    shot={"id":"G01","beat_ids":list(blocks),"editorial_shot":"M01","transition":"cut","scene":"fixture","action":action,"dialogue":dialogue,"end_state":"fixture","evidence":[],"truth":"fiction","start":0,"end":c["duration"]}
    plan={"schema_version":2,"story_gate_required":True,"story_script_sha256":d["script_sha256"],"duration":c["duration"],"beats":beats,"shots":[shot]}
    save(root/"01_plan/plan.json",plan); lock_card(root,card_rel)
    return plan
def lock_card(root,card_rel):
    root=Path(root);p=root/"01_plan/plan.json";c=root/card_rel;d=json.loads((root/"01_plan/story_review.json").read_text("utf8"));card=json.loads(c.read_text("utf8"))
    save(root/"01_plan/execution_lock.json",{"script_sha256":d["script_sha256"],"plan_sha256":digest(p),"review_status":"approved","approval_ref":"SYNTHETIC-FIXTURE-ONLY","cards":[{"id":card["id"],"version":card["version"],"path":c.relative_to(root).as_posix(),"sha256":digest(c),"reviewer":"synthetic reviewer","media_bindings":[]}]})
def main():
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        # Only three screenplay scenes. Eight quality checks are independent of scene count.
        quotes=[("B01",f"synthetic scene evidence number {i}") for i in range(3)]+[("B02",f"synthetic scene evidence number {i}") for i in range(3,6)]+[("B03",f"synthetic scene evidence number {i}") for i in range(6,8)]
        text="\n".join(k+"\n"+"\n".join(q for b,q in quotes if b==k) for k in ["B01","B02","B03"])
        d=review(root,text,quotes,True)
        # Strengthen scene-scoped quote check against actual known failure.
        bad=copy.deepcopy(d);bad["checks"]["hook"]["beats"]=["B02"];save(root/"01_plan/story_review.json",bad);reject(lambda:check(root))
        save(root/"01_plan/story_review.json",d)
        c={"id":"G01","version":1,"duration":5,"resolution":"720P","ratio":"9:16","audio":True,"prompt_extend":False,"prompt":"Synthetic test prompt, not a real product.","media":[]}
        card="03_shots/G01-v001.json";save(root/card,c)
        plan=make_bound_fixture(root,card);assert len(plan["beats"])==3
        assert plan_check(root,plan)["duration"]==5
        assert check_card(root,card)["record_pass"]
        # Correctly re-lock a changed file but still reject content that drifted away.
        badc=copy.deepcopy(c);badc["prompt"]="Unrelated montage";save(root/card,badc);lock_card(root,card);reject(lambda:check_card(root,card))
        save(root/card,c);lock_card(root,card)
        badc=copy.deepcopy(c);badc["prompt"]+=" unreviewed scene";save(root/card,badc);reject(lambda:check_card(root,card))
        save(root/card,c);lock_card(root,card)
        old=copy.deepcopy(plan);old["shots"][0]["action"]="Different action";save(root/"01_plan/plan.json",old);reject(lambda:check_card(root,card))
        bad=copy.deepcopy(plan);bad["beats"][0]["quote"]=plan["beats"][1]["quote"];reject(lambda:plan_check(root,bad))
        bad=copy.deepcopy(plan);bad["shots"][0]["beat_ids"]=["B01","B03"];reject(lambda:plan_check(root,bad))
        bad=copy.deepcopy(plan);bad["shots"][0]["transition"]="continuation";reject(lambda:plan_check(root,bad))
        save(root/"01_plan/plan.json",plan);lock_card(root,card)
        # Verify the real combined gate, and that a recomputed provider digest cannot authorize a replaced file.
        import wan
        ref=root/"02_refs"/"fixture.jpg";ref.parent.mkdir();ref.write_bytes(b"\xff\xd8\xffsynthetic-bytes-only")
        c["media"]=[{"type":"reference_image","path":"02_refs/fixture.jpg"}];save(root/card,c)
        plan["shots"][0]["product_visible"]=True;save(root/"01_plan/plan.json",plan);lock_card(root,card)
        lp=root/"01_plan/execution_lock.json";lk=json.loads(lp.read_text("utf8"))
        lk["cards"][0]["media_bindings"]=[{"type":"reference_image","path":"02_refs/fixture.jpg","sha256":digest(ref),"asset_id":"P01-front","role":"product","view":"front","source":"user","approval_ref":"SYNTHETIC-FIXTURE-ONLY"}];save(lp,lk)
        assert check_card(root,card)["asset_result"]["bound_media_count"]==1
        ref.write_bytes(b"\xff\xd8\xffchanged-fixture")
        reject(lambda:check_card(root,card))
        # Even a fresh provider-cost digest of the changed input cannot pass the approved card's old asset hash.
        _,summary=wan.prepare(root,card);calls=[]
        wan.endpoint=lambda:("https://mock.invalid/api/v1","fixture-key")
        wan.api_request=lambda *a,**k: calls.append(a)
        reject(lambda:wan.submit(root,card,summary["approval_sha256"],"3"));assert not calls
        ref.write_bytes(b"\xff\xd8\xffsynthetic-bytes-only")
        # Real artistic quality and authenticity of human approval require a human, not this fixture.
        assert check_card(root,card)["does_not_authenticate_human_approval"]
    print("PASS: scoped quote, three real beat IDs (no rigid 8-stage mapping), bound card, unrelated prompt, modified card, changed plan, mismatched beat quote, skipped beat, incorrect transition; explicit approval-authenticity limitation.")
if __name__=="__main__":main()
