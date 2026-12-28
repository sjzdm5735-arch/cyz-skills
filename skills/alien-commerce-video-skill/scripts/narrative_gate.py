"""Offline audit record gate, not a semantic judge. It never requests a provider."""
import argparse, hashlib, json, re
from pathlib import Path
class GateError(ValueError): pass
def require(ok,msg):
    if not ok: raise GateError(msg)
def safe(root, path):
    require(isinstance(path,str) and path and not Path(path).is_absolute(),"invalid article path")
    p=(root/path).resolve()
    require(p.is_relative_to(root) and p.is_file(),"missing/outside project file")
    return p
def scene_blocks(content):
    matches=list(re.finditer(r"(?m)^\s*(?:#{1,6}\s*)?(B[0-9]{2,3})(?![0-9])[^\n]*",content))
    blocks={}
    for i,m in enumerate(matches):
        key=m.group(1); require(key not in blocks,"duplicate scene ID: "+key)
        blocks[key]=content[m.start():matches[i+1].start() if i+1<len(matches) else len(content)]
    require(bool(blocks),"no screenplay scene blocks (B01...)")
    return blocks
def check(root,mode="text",review="01_plan/story_review.json"):
    root=Path(root).resolve(); d=json.loads(safe(root,review).read_text(encoding="utf-8-sig"))
    require(d.get("version")==1 and d.get("kind") in ("alien","product"),"bad review version or mode")
    script=safe(root,d.get("script")); raw=script.read_bytes(); sha=hashlib.sha256(raw).hexdigest()
    require(d.get("script_sha256")==sha,"script changed; repeat story review")
    content=raw.decode("utf-8-sig")
    require(d.get("review_mode") in ("self_second_pass","independent","user"),"review mode missing")
    require(len(str(d.get("reviewer","")).strip())>=2,"reviewer missing")
    if d.get("review_mode")=="independent": require(d.get("reviewer")!=d.get("author"),"independent reviewer equals author")
    source=d.get("source_reading")
    require(isinstance(source,str) and len(safe(root,source).read_text(encoding="utf-8-sig").strip())>=30,"source reading record missing")
    keys={"hook","causality","turn","product_fit","visual_proof","callback","truth_boundary",
          "alien_role" if d["kind"]=="alien" else "conflict_role"}
    checks=d.get("checks")
    require(isinstance(checks,dict) and set(checks)==keys,"missing/extra narrative checks")
    blocks=scene_blocks(content)
    citations=set()
    for key in sorted(keys):
        c=checks[key]
        require(c.get("status")=="pass",f"{key}: rejected or pending. Rewrite before production.")
        quote=c.get("quote",""); reason=c.get("reason","")
        require(isinstance(quote,str) and len(quote.strip())>=8 and quote in content,f"{key}: quote must be exact script evidence")
        require(isinstance(reason,str) and len(reason.strip())>=12,f"{key}: explain the specific reason")
        require(isinstance(c.get("beats"),list) and c["beats"] and all(isinstance(b,str) and re.fullmatch(r"B[0-9]{2,3}",b) and b in blocks for b in c["beats"]),f"{key}: valid scene IDs required")
        require(any(quote in blocks[b] for b in c["beats"]),f"{key}: quote belongs to a different scene")
        citations.add(quote)
    require(len(citations)>=6,"reused generic evidence; review distinct beats")
    require(d.get("scope") in ("fiction_demo","commercial"),"invalid production scope")
    if mode in ("script","production"):
        a=d.get("approval") or {}
        require(a.get("status")=="approved" and a.get("script_sha256")==sha and isinstance(a.get("user_message_ref"),str) and len(a["user_message_ref"].strip())>=8,"exact script user confirmation absent")
    if mode=="production":
        require(d.get("assets_status")=="confirmed","authorized assets not confirmed")
        if d["scope"]=="commercial": require(d.get("product_evidence_status")=="confirmed","real product evidence missing")
        else: require(d.get("disclosure")=="AI剧情演示·非真实商品实测","fictional demonstration disclosure missing")
    return {"record_pass":True,"mode":mode,"script_sha256":sha,"scope":d["scope"],"semantic_quality_not_automatically_verified":True,"human_approval_not_authenticated":True}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["check"]);p.add_argument("--project",required=True);p.add_argument("--mode",choices=["text","script","production"],default="text");p.add_argument("--review",default="01_plan/story_review.json");a=p.parse_args()
    try:print(json.dumps(check(a.project,a.mode,a.review),ensure_ascii=True,indent=2))
    except (GateError, OSError, KeyError, TypeError, ValueError) as e:print("STOP:",str(e));raise SystemExit(2)
if __name__=="__main__":main()
