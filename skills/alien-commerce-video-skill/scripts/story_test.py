"""No network, flexible story structure and release guards."""
import json,copy,tempfile
from pathlib import Path
import media_flow as mf
def main():
    src=Path(__file__).resolve().parent.parent/"examples"
    with tempfile.TemporaryDirectory() as d:
        p=Path(d); target=p/"plan.json"
        def check(x):
            target.write_text(json.dumps(x,ensure_ascii=False),encoding="utf8")
            return mf.validate(p,"plan.json")
        def reject(fn):
            try:fn()
            except (mf.Guard,ValueError,TypeError,KeyError):return
            raise AssertionError("expected rejection")
        legacy=json.loads((src/"demo-plan.json").read_text("utf8"))
        mixed=json.loads((src/"demo-plan-merged.json").read_text("utf8"))
        assert len(check(legacy)["shots"])==8
        assert len(check(mixed)["shots"])==6 and mixed["duration"]==30
        # A segment may repeat the previous stage then advance; same schema for general drama.
        a=copy.deepcopy(mixed);a["shots"][1]["stages"]=["S2","S3","S4"];check(a)
        a=copy.deepcopy(mixed);a["shots"][0]["stages"]=["S1","S3"];reject(lambda:check(a))
        a=copy.deepcopy(mixed);a["shots"][1]["stages"]=["S4","S3"];reject(lambda:check(a))
        a=copy.deepcopy(mixed);a["shots"][0]["stage"]="S1";reject(lambda:check(a))
        a=copy.deepcopy(mixed);a["shots"][1]["start"]+=1;reject(lambda:check(a))
        a=copy.deepcopy(mixed);a["segment_limits"]={"min":6,"max":15};reject(lambda:check(a))
        check(mixed);reject(lambda:mf.assemble(p,"plan.json","missing-manifest.json","final.mp4"))
        a=copy.deepcopy(mixed);a["story_gate_required"]=True
        for shot in a["shots"]:shot["truth"]="fiction"
        reject(lambda:check(a)) # v0.6 requires new script-bound schema for new projects
        reject(lambda:mf.release_gate(mixed))
        a=copy.deepcopy(mixed)
        for s in a["shots"]:s["truth"]="fiction"
        mf.release_gate(a)
        a["shots"][0]["truth"]="real";a["shots"][0]["evidence"]=[];reject(lambda:mf.release_gate(a))
        a["shots"][0]["evidence"]=["E01"];mf.release_gate(a)
        assert not (p/"final.mp4").exists()
    print("PASS: legacy 8 shots, merged 6 shots, overlap of adjacent story roles, bad order/skip/duplicate schema/gap/model length, pending and missing-evidence release gates")
if __name__=="__main__":main()
