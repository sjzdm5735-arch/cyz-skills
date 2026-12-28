"""Validate v0.6 screenplay -> editorial beats -> generated clip card binding.
Offline integrity only. Cannot authenticate human decisions or assess artistic truth.
"""
import argparse,hashlib,json,re
from pathlib import Path
from narrative_gate import check as story_check, safe, require, GateError, scene_blocks

def read(root,relative):
    p=safe(root,relative);return p,json.loads(p.read_text(encoding="utf-8-sig"))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def plan_check(root, plan):
    root=Path(root).resolve()
    require(plan.get("schema_version")==2 and plan.get("story_gate_required") is True,"v0.6 plan schema 2 required")
    require(plan.get("ratio","9:16") in ("9:16","16:9"),"unsupported reviewed aspect ratio")
    review=story_check(root,"text")
    require(plan.get("story_script_sha256")==review["script_sha256"],"plan is not bound to current reviewed script")
    _,r=read(root,"01_plan/story_review.json")
    blocks=scene_blocks(safe(root,r["script"]).read_text(encoding="utf-8-sig"))
    beats=plan.get("beats")
    require(isinstance(beats,list) and beats,"missing editorial beats")
    ids=[x.get("id") for x in beats]
    require(ids==list(blocks),"beat list must cover the actual script scenes in order")
    for b in beats:
        quote=b.get("quote","")
        require(isinstance(quote,str) and len(quote.strip())>=8 and quote in blocks[b["id"]],f'{b["id"]}: scene-specific quote absent')
    sequence=[]; last_editorial=None; t=0
    shots=plan.get("shots")
    require(isinstance(shots,list) and 1<=len(shots)<=99,"missing generation segments")
    limits=plan.get("segment_limits",{"min":2,"max":30})
    require(type(limits.get("min")) is int and type(limits.get("max")) is int and 2<=limits["min"]<=limits["max"]<=30,"invalid segment limits")
    for i,s in enumerate(shots,1):
        require(s.get("id")==f"G{i:02d}" and type(s.get("start")) is int and type(s.get("end")) is int and s["start"]==t and limits["min"]<=s["end"]-t<=limits["max"],"segment timing, id or model limit")
        t=s["end"]; ids_here=s.get("beat_ids")
        require(isinstance(ids_here,list) and ids_here and all(b in blocks for b in ids_here),"unknown or missing beat mapping")
        nums=[ids.index(b) for b in ids_here]
        require(all(b==a+1 for a,b in zip(nums,nums[1:])) and (not sequence or nums[0] in (sequence[-1],sequence[-1]+1)),"beat order/gap invalid")
        sequence.extend(nums)
        editorial=s.get("editorial_shot");transition=s.get("transition")
        require(isinstance(editorial,str) and re.fullmatch(r"M[0-9]{2,3}",editorial),"editorial shot id required")
        require(transition in ("cut","continuation"),"cut/continuation required")
        require((transition=="continuation")== (last_editorial==editorial),"continuation must retain editorial id; new view must cut")
        last_editorial=editorial
        for k in ("scene","action","dialogue","end_state"):
            require(isinstance(s.get(k),str) and bool(s[k].strip()),"nonempty scene/action/dialogue/end_state required")
        require(s.get("truth") in ("fiction","illustration","real","pending") and isinstance(s.get("evidence"),list) and all(isinstance(e,str) and e.strip() for e in s["evidence"]),"invalid evidence/truth")
    require(type(plan.get("duration")) is int and t==plan["duration"] and set(sequence)==set(range(len(ids))),"segment coverage or duration mismatch")
    return plan

def check_card(root,card_rel):
    root=Path(root).resolve(); story=story_check(root,"production")
    pp,plan=read(root,"01_plan/plan.json");plan_check(root,plan)
    _,lock=read(root,"01_plan/execution_lock.json")
    require(lock.get("script_sha256")==story["script_sha256"] and lock.get("plan_sha256")==digest(pp),"execution lock stale")
    require(lock.get("review_status")=="approved" and isinstance(lock.get("approval_ref"),str) and len(lock["approval_ref"].strip())>=8,"specific execution approval must be recorded")
    cp,card=read(root,card_rel)
    require(card.get("id") and type(card.get("version")) is int,"card id/version missing")
    shot=next((s for s in plan["shots"] if s["id"]==card["id"]),None);require(shot is not None,"card not in reviewed plan")
    require(card.get("duration")==shot["end"]-shot["start"],"card duration differs from reviewed plan")
    require(card.get("ratio")==plan.get("ratio","9:16"),"card ratio differs from reviewed plan")
    prompt=card.get("prompt","");require(isinstance(prompt,str) and shot["action"] in prompt and shot["dialogue"] in prompt,"card must contain exact reviewed action and dialogue; unrelated/stale prompt")
    records=lock.get("cards");require(isinstance(records,list),"card approvals missing")
    rel=cp.relative_to(root).as_posix(); row=next((x for x in records if x.get("path")==rel),None)
    require(row is not None and row.get("id")==card["id"] and row.get("version")==card["version"] and row.get("sha256")==digest(cp),"card is unapproved or changed")
    require(cp.name==f'{card["id"]}-v{card["version"]:03d}.json',"card version filename mismatch")
    require(isinstance(row.get("reviewer"),str) and row["reviewer"].strip(),"actual reviewer missing")
    from asset_gate import check_media
    asset_result=check_media(root,card,row,shot)
    return {"record_pass":True,"asset_result":asset_result,"card":rel,"card_sha256":digest(cp),"plan_sha256":digest(pp),"script_sha256":story["script_sha256"],"does_not_authenticate_human_approval":True}

def main():
    p=argparse.ArgumentParser();p.add_argument("--project",required=True);p.add_argument("--card",required=True);a=p.parse_args()
    try: print(json.dumps(check_card(a.project,a.card),ensure_ascii=True,indent=2))
    except (GateError,OSError,ValueError,TypeError,KeyError) as e: print("STOP:",str(e));raise SystemExit(2)
if __name__=="__main__":main()
