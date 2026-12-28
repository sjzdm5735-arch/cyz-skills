"""Offline regression: no paid API, no network; approvals in tests are synthetic."""
import tempfile,json,hashlib,copy
from pathlib import Path
from narrative_gate import check,GateError
KEYS=["hook","causality","alien_role","turn","product_fit","visual_proof","callback","truth_boundary"]
def save(p,data):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
def review(root,script,quotes,approved=False):
 root=Path(root); p=root/"01_plan";p.mkdir(parents=True,exist_ok=True)
 f=p/"script.md";f.write_text(script,encoding="utf8")
 (p/"source-reading.md").write_text("Synthetic test, original sources referenced for fixture only, not evidence of real product performance.",encoding="utf8")
 sha=hashlib.sha256(f.read_bytes()).hexdigest()
 d={"version":1,"kind":"alien","scope":"fiction_demo","script":"01_plan/script.md","script_sha256":sha,"source_reading":"01_plan/source-reading.md","author":"fixture author","reviewer":"fixture reviewer","review_mode":"self_second_pass","checks":{k:{"status":"pass","quote":q,"beats":[b],"reason":"Test fixture records a concrete script passage; not real independent review."} for k,(b,q) in zip(KEYS,quotes)},"assets_status":"confirmed" if approved else "pending","product_evidence_status":"pending","disclosure":"AI剧情演示·非真实商品实测","approval":{"status":"approved","script_sha256":sha,"user_message_ref":"SYNTHETIC-APPROVAL-ONLY-FOR-LOCAL-TEST"} if approved else {"status":"pending"}}
 save(p/"story_review.json",d);return d
def make_fixture(root,approved=False):
 quotes=[(f"B{i+1:02d}",f"synthetic action evidence for {k}") for i,k in enumerate(KEYS)]
 return review(root,"\n".join(b+" "+q for b,q in quotes),quotes,approved)
def reject(root,mode="text"):
 try:check(root,mode)
 except (GateError,ValueError,OSError,KeyError,TypeError):return
 raise AssertionError("expected rejected")
def main():
 with tempfile.TemporaryDirectory() as t:
  root=Path(t);d=make_fixture(root);assert check(root)["record_pass"];reject(root,"production")
  path=root/"01_plan/story_review.json"
  a=copy.deepcopy(d);a["checks"]["alien_role"]["status"]="fail";save(path,a);reject(root)
  a=copy.deepcopy(d);a["checks"]["hook"]["quote"]="invented quote outside manuscript";save(path,a);reject(root)
  a=copy.deepcopy(d);a["checks"]["hook"]["beats"]=["B99"];save(path,a);reject(root)
  a=copy.deepcopy(d);a["review_mode"]="independent";a["reviewer"]=a["author"];save(path,a);reject(root)
  a=copy.deepcopy(d);a["checks"].pop("turn");save(path,a);reject(root)
  a=make_fixture(root,True);assert check(root,"production")["record_pass"]
  b=copy.deepcopy(a);b["scope"]="commercial";save(path,b);reject(root,"production")
  b=copy.deepcopy(a);b["assets_status"]="pending";save(path,b);reject(root,"production")
  b=copy.deepcopy(a);b["disclosure"]="missing";save(path,b);reject(root,"production")
  save(path,a);(root/"01_plan/script.md").write_text("changed script",encoding="utf8");reject(root,"production")
  print("PASS: text candidate; no approval/no production; failed narrative check; fake citation; unknown beat; fake independent review; missing check; synthetic approved production; missing product evidence; unapproved assets; missing disclosure; stale script hash.")
if __name__=="__main__":main()
