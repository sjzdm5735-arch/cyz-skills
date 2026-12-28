"""Official Beijing Wan 3.0 adapter; zero network in prepare/preflight."""
import argparse, base64, hashlib, json, os, re, sys, urllib.request, urllib.parse, urllib.error, time
from pathlib import Path
from decimal import Decimal, InvalidOperation
RATES={"480P":Decimal(".30"),"720P":Decimal(".60"),"1080P":Decimal("1.20")}
class Guard(ValueError): pass
def must(ok,msg):
    if not ok: raise Guard(msg)
def read_json(p): return json.loads(p.read_text(encoding="utf-8-sig"))
def write_json(p,x):
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding="utf-8")
    os.replace(tmp,p)
def inside(root,rel,exists=True):
    rel=Path(rel); must(not rel.is_absolute() and not rel.drive,"project-relative path required")
    p=(root/rel).resolve(); must(p.is_relative_to(root),"path outside project")
    if exists: must(p.is_file(),"missing file")
    return p
def digest(x): return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def prepare(root,card):
    c=read_json(inside(root,card))
    must(isinstance(c,dict) and set(c)<=set("id version duration resolution ratio audio prompt_extend prompt media".split()),"unexpected card fields")
    gid=c.get("id"); v=c.get("version")
    must(isinstance(gid,str) and re.fullmatch(r"G[0-9]{2,3}",gid) and type(v)is int and 1<=v<=999,"invalid id/version")
    dur=c.get("duration"); res=c.get("resolution")
    must(type(dur)is int and 2<=dur<=30 and res in RATES and c.get("ratio") in ("9:16","16:9"),"unsupported duration/resolution/ratio")
    must(type(c.get("audio"))is bool and c.get("prompt_extend") is False,"explicit audio and prompt_extend:false required")
    prompt=c.get("prompt")
    must(isinstance(prompt,str) and 1<=len(prompt.strip())<=10000,"missing or oversized prompt")
    media=c.get("media",[]); must(isinstance(media,list) and len(media)<=15,"invalid media list")
    inp={"prompt":prompt}; items=[]; scopes=[]; types=[]
    for m in media:
        must(isinstance(m,dict),"invalid media item")
        kind=m.get("type"); types.append(kind)
        if kind in ("reference_image","first_frame","last_frame"):
            must(set(m)=={"type","path"},"image requires local path")
            p=inside(root,m["path"]); must(p.suffix.lower() in (".jpg",".jpeg",".png") and 0<p.stat().st_size<=20*1024**2,"image format/size unsupported")
            b=p.read_bytes()
            if p.suffix.lower()==".png":
                must(b.startswith(b"\x89PNG\r\n\x1a\n") and len(b)>26 and b[25] in (0,2),"PNG must be opaque grayscale/RGB")
                w=int.from_bytes(b[16:20],"big"); h=int.from_bytes(b[20:24],"big")
                must(240<=w<=8000 and 240<=h<=8000 and max(w,h)<=8*min(w,h),"PNG dimensions invalid")
                mime="image/png"
            else:
                must(b.startswith(b"\xff\xd8\xff"),"invalid JPEG"); mime="image/jpeg"
            url="data:"+mime+";base64,"+base64.b64encode(b).decode()
            scopes.append({"type":kind,"path":m["path"],"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b)})
        elif kind=="reference_audio":
            must(set(m)=={"type","url"},"audio requires explicitly authorized url")
            url=m["url"]; u=urllib.parse.urlparse(url)
            must(u.scheme in ("https","oss") and u.netloc and not u.username and not u.password,"audio must be authorized HTTPS/OSS URL")
            scopes.append({"type":kind,"url_sha256":hashlib.sha256(url.encode()).hexdigest()})
        else: raise Guard("unsupported media: use image or audio; no reference videos/file/link in v0.1")
        items.append({"type":kind,"url":url})
    strict=any(t in ("first_frame","last_frame") for t in types)
    must(not strict or types.count("first_frame")==1 and types.count("last_frame")<=1 and all(t in ("first_frame","last_frame") for t in types),"first/last frame mode conflicts with reference mode")
    must(types.count("reference_image")<=10 and types.count("reference_audio")<=5,"too many media")
    if items: inp["media"]=items
    req={"model":"wan3.0-video","input":inp,"parameters":{"resolution":res,"ratio":c["ratio"],"duration":dur,"audio":c["audio"],"prompt_extend":False,"watermark":True}}
    job=f"{gid}-v{v:03}"
    stamp=digest({"job":job,"request":req,"region":"cn-beijing","workspace":os.environ.get("DASHSCOPE_WORKSPACE_ID","")})
    return req,{"job":job,"provider":"Alibaba Model Studio Beijing","approval_sha256":stamp,"media_scope":scopes,"duration":dur,"resolution":res,"cost_cny_estimate":str(RATES[res]*dur),"no_network":True}
def preflight():
    return {"api_key_configured":bool(os.environ.get("DASHSCOPE_API_KEY")),"workspace_configured":bool(os.environ.get("DASHSCOPE_WORKSPACE_ID")),"beijing_region_confirmed":os.environ.get("DASHSCOPE_REGION")=="cn-beijing","no_network":True}
def endpoint():
    p=preflight(); must(all(p.values()),"configure authorized Beijing region, workspace and key before any network")
    w=os.environ["DASHSCOPE_WORKSPACE_ID"]; must(re.fullmatch(r"[a-zA-Z0-9-]{1,100}",w),"invalid workspace ID")
    return f"https://{w}.cn-beijing.maas.aliyuncs.com/api/v1",os.environ["DASHSCOPE_API_KEY"]
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def api_request(base,key,path,body=None):
    headers={"Authorization":"Bearer "+key}
    if body is not None: headers.update({"Content-Type":"application/json","X-DashScope-Async":"enable"})
    r=urllib.request.Request(base+path,data=None if body is None else json.dumps(body,ensure_ascii=False).encode(),headers=headers,method="GET" if body is None else "POST")
    with urllib.request.build_opener(NoRedirect()).open(r,timeout=60) as response:
        raw=response.read(2*1024**2+1)
        must(len(raw)<=2*1024**2,"response too large")
        return json.loads(raw)
def submit(root,card,approval,budget):
    from binding_gate import check_card, GateError
    try: check_card(root,card)
    except (GateError,OSError,ValueError,TypeError,KeyError) as e: raise Guard("story/card preflight: "+str(e)) from e
    req,s=prepare(root,card)
    must(approval==s["approval_sha256"],"approval digest does not match prepared card")
    try: lim=Decimal(budget)
    except InvalidOperation: raise Guard("invalid approved budget")
    must(lim.is_finite() and lim>=Decimal(s["cost_cny_estimate"]),"approved budget insufficient")
    base,key=endpoint()
    d=root/"jobs"; d.mkdir(exist_ok=True); must(d.resolve().is_relative_to(root),"jobs outside project")
    p=d/(s["job"]+".json")
    state={k:v for k,v in s.items() if k!="media_scope"};state.update(status="SUBMITTING",submitted_at=time.time(),approved_budget=str(lim),workspace_sha256=hashlib.sha256(base.encode()).hexdigest())
    # Exclusive creation before POST. If result is uncertain, leave a durable marker, never resubmit automatically.
    with p.open("x",encoding="utf-8") as fp: json.dump(state,fp,ensure_ascii=False)
    try:
        r=api_request(base,key,"/services/aigc/video-generation/video-synthesis",req)
        out=r.get("output",{}); tid=out.get("task_id")
        must(isinstance(tid,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}",tid),"no valid task id; verify provider console before retry")
        state.update(status="SUBMITTED",task_id=tid)
    except Exception:
        state["status"]="SUBMISSION_UNCERTAIN";write_json(p,state);raise Guard("submission uncertain; do not retry, check provider console")
    write_json(p,state);return state
def download(url,out):
    u=urllib.parse.urlparse(url); host=u.hostname or ""
    must(u.scheme=="https" and not u.username and not u.password and host.endswith(".oss-cn-beijing.aliyuncs.com"),"unverified result host; use provider console")
    temp=out.with_suffix(".part"); must(not out.exists() and not temp.exists(),"result already exists; preserve prior output")
    with urllib.request.build_opener(NoRedirect()).open(url,timeout=90) as r, temp.open("xb") as fp:
        total=0
        while True:
            b=r.read(1024*1024)
            if not b:break
            total+=len(b);must(total<=500*1024**2,"result too large")
            fp.write(b)
    must(total>32,"empty result")
    with temp.open("rb") as fp: must(fp.read(8)[4:8]==b"ftyp","not mp4")
    os.replace(temp,out)
def fetch(root,job):
    must(re.fullmatch(r"G[0-9]{2,3}-v[0-9]{3}",job),"invalid job")
    p=inside(root,"jobs/"+job+".json");s=read_json(p)
    must(s.get("task_id") and s.get("job")==job,"no confirmed task id; do not retry")
    base,key=endpoint(); must(hashlib.sha256(base.encode()).hexdigest()==s.get("workspace_sha256"),"workspace mismatch")
    tid=s["task_id"];must(re.fullmatch(r"[A-Za-z0-9_-]{1,128}",tid),"invalid task id")
    r=api_request(base,key,"/tasks/"+tid);o=r.get("output",{}); status=o.get("task_status")
    must(o.get("task_id")==tid and status in ("PENDING","RUNNING","SUCCEEDED","FAILED","CANCELED","UNKNOWN"),"unexpected task response")
    s["status"]=status
    if status=="SUCCEEDED":
        usage=r.get("usage",{}); s["usage"]={k:usage[k] for k in ("served_model","duration","output_video_duration","input_video_duration","video_count","SR","fps","ratio") if k in usage}
        d=root/"04_clips";d.mkdir(exist_ok=True);must(d.resolve().is_relative_to(root),"output outside project")
        out=d/(job+".mp4")
        if not out.exists(): download(o.get("video_url",""),out)
        else: must(s.get("file_sha256")==hashlib.sha256(out.read_bytes()).hexdigest(),"existing result not verified for this task")
        s.update(file="04_clips/"+out.name,file_sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    write_json(p,s);return s
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="cmd",required=True)
    sp.add_parser("preflight")
    for n in ("prepare","submit","fetch"):
        q=sp.add_parser(n);q.add_argument("--project",required=True)
        if n!="fetch":q.add_argument("--card",required=True)
        else:q.add_argument("--job",required=True)
        if n=="submit":q.add_argument("--approve",required=True);q.add_argument("--budget",required=True)
    a=p.parse_args()
    try:
        if a.cmd=="preflight":r=preflight()
        else:
            root=Path(a.project).resolve();must(root.is_dir(),"project missing")
            if a.cmd=="prepare":r=prepare(root,a.card)[1]
            elif a.cmd=="submit":r=submit(root,a.card,a.approve,a.budget)
            else:r=fetch(root,a.job)
        print(json.dumps(r,ensure_ascii=False,indent=2))
    except (Guard,OSError,ValueError,KeyError,TypeError) as e:
        print("STOP:",str(e) if isinstance(e,Guard) else type(e).__name__,file=sys.stderr);sys.exit(2)
if __name__=="__main__":main()
