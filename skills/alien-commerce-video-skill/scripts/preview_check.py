"""Validate TEXT-ONLY draft timeline, not a production plan or permission."""
import argparse,json,math
from pathlib import Path
def check(d):
    def need(ok,msg):
        if not ok: raise ValueError(msg)
    def number(v): return type(v) in (int,float) and math.isfinite(v)
    need(isinstance(d,dict) and d.get("schema")=="preview/1","preview schema")
    need(set(d)=={"schema","status","duration","ratio","model","fictional","assets","shots"},"unexpected field (not a production card)")
    need(d["status"]=="draft_only" and d["model"]=="unselected" and type(d["fictional"]) is bool,"draft only; no approval or selected engine")
    need(number(d["duration"]) and d["duration"]>0 and d["ratio"] in ("9:16","16:9"),"invalid duration/ratio")
    need(isinstance(d["assets"],list) and isinstance(d["shots"],list) and d["shots"],"assets/shots list")
    ids=set()
    for a in d["assets"]:
        need(isinstance(a,dict) and set(a)=={"id","status"} and isinstance(a["id"],str) and a["id"] and a["id"] not in ids and a["status"]=="planned","duplicate or nonplanned asset")
        ids.add(a["id"])
    shotids=set();end=0;prev=None
    for s in d["shots"]:
        need(isinstance(s,dict) and set(s)=={"id","start","end","refs","action","prompt","in","out","dialogue"},"shot fields")
        for k in ("id","action","prompt","in","out"): need(isinstance(s[k],str) and s[k].strip(),"blank "+k)
        need(s["id"] not in shotids,"duplicate shot")
        shotids.add(s["id"])
        need(number(s["start"]) and number(s["end"]) and abs(s["start"]-end)<1e-6 and s["end"]>s["start"],"timeline gap/overlap")
        need(prev is None or s["in"]==prev,"transition anchor mismatch")
        need(isinstance(s["refs"],list) and all(isinstance(x,str) and x in ids for x in s["refs"]) and len(s["refs"])==len(set(s["refs"])),"unknown/duplicate reference")
        need(isinstance(s["dialogue"],list),"dialogue list")
        dt=0
        for line in s["dialogue"]:
            need(isinstance(line,dict) and set(line)=={"from","to","speaker","text"},"dialogue fields")
            need(number(line["from"]) and number(line["to"]) and dt<=line["from"]<line["to"]<=s["end"]-s["start"],"dialogue time exceeds shot or overlaps")
            need(isinstance(line["speaker"],str) and line["speaker"] in s["refs"] and isinstance(line["text"],str) and line["text"].strip(),"dialogue speaker/text")
            dt=line["to"]
        end=s["end"];prev=s["out"]
    need(abs(end-d["duration"])<1e-6,"total mismatch")
    return {"status":"draft_structure_valid","shots":len(d["shots"]),"duration":d["duration"],"production_authorized":False}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("draft",type=Path);a=p.parse_args()
    try: print(json.dumps(check(json.loads(a.draft.read_text(encoding="utf-8-sig"))),ensure_ascii=False))
    except (ValueError,KeyError,TypeError,OSError) as e: p.exit(1,"INVALID PREVIEW: "+str(e)+"\n")
