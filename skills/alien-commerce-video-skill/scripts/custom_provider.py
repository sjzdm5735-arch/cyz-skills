"""User-configured public video API, no implicit provider discovery or payment.
OpenAI-style /videos, H3-compatible text, or explicit JSON mappings.
All protocols are experimental until verified with the user's actual service.
"""
import argparse,base64,hashlib,ipaddress,json,os,re,socket,sys,urllib.request,urllib.parse,urllib.error,uuid
from pathlib import Path
from decimal import Decimal
from binding_gate import check_card
from asset_gate import sha
from wan import Guard,must,inside,digest,read_json,write_json,NoRedirect
import qlmai

PROTOCOLS={"openai-video","h3-video","custom-json"}
CURRENCIES={"CNY","USD","credits"}
PRIVATE_SUFFIX=(".local",".localhost",".internal",".lan",".home",".test")
PATH_RE=re.compile(r"/[A-Za-z0-9_./-]+")
MODEL_RE=re.compile(r"[A-Za-z0-9_.:/-]{1,128}")
SLOTS={"$model","$prompt","$duration","$seconds","$resolution","$ratio","$size","$audio","$references"}
REF_SLOTS={"$role","$data_url"}
def hostcheck(host):
    must(isinstance(host,str) and "." in host and len(host)<=253 and re.fullmatch(r"[a-z0-9.-]+",host) and not host.endswith(PRIVATE_SUFFIX) and not host.endswith("."),"public HTTPS hostname required")
    try:ipaddress.ip_address(host)
    except ValueError:return
    raise Guard("IP endpoints not allowed")
def public_dns(host):
    hostcheck(host)
    try:ips={x[4][0] for x in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)}
    except OSError:raise Guard("hostname could not resolve") from None
    must(ips and all(ipaddress.ip_address(x).is_global for x in ips),"private/nonpublic DNS address rejected")
def pathcheck(s,template=False):
    must(isinstance(s,str),"path required")
    if template:must(s.count("{id}")==1,"poll/content path requires {id} exactly once");s=s.replace("{id}","task")
    must(PATH_RE.fullmatch(s) and "//" not in s and all(seg not in (".","..") for seg in s.split("/")),"unsafe endpoint path")
def basecheck(s):
    must(isinstance(s,str) and len(s)<=500 and not any(c.isspace() for c in s),"API base URL required")
    u=urllib.parse.urlsplit(s);h=u.hostname or ""
    must(u.scheme=="https" and not u.username and not u.password and u.port in (None,443) and not u.query and not u.fragment,"HTTPS API base only; no embedded credentials/query")
    hostcheck(h)
    if u.path not in ("","/"):pathcheck(u.path.rstrip("/"))
    return "https://"+h+u.path.rstrip("/")
def dotpath(p):
    must(isinstance(p,str) and re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*",p),"invalid JSON response field")
def readfield(obj,path):
    for part in path.split("."):
        if isinstance(obj,dict):obj=obj.get(part)
        elif isinstance(obj,list) and part.isdigit() and int(part)<len(obj):obj=obj[int(part)]
        else:return None
    return obj
def tokens(obj):
    if isinstance(obj,str):return {obj} if obj.startswith("$") else set()
    if isinstance(obj,list):return set().union(*(tokens(x) for x in obj)) if obj else set()
    if isinstance(obj,dict):
        for k in obj:must(isinstance(k,str) and not re.search(r"(?i)(api.?key|authorization|password|cookie|access.?token|secret)",k),"no credentials in request templates")
        return set().union(*(tokens(x) for x in obj.values())) if obj else set()
    must(obj is None or type(obj) in (int,float,bool),"only JSON data allowed")
    return set()
def render(obj,values):
    if isinstance(obj,str) and obj.startswith("$"):
        must(obj in values,"unknown template variable")
        return values[obj]
    if isinstance(obj,list):return [render(x,values) for x in obj]
    if isinstance(obj,dict):return {k:render(v,values) for k,v in obj.items()}
    return obj
def load_profile(root,rel):
    p=inside(root,rel);must(p.stat().st_size<=30000,"profile too large")
    c=read_json(p)
    must(isinstance(c,dict) and set(c)<=set("name base_url protocol model currency durations resolutions audio reference_mode models_path custom".split()),"unknown config field; no key in configuration")
    must(isinstance(c.get("name"),str) and 1<=len(c["name"])<=80 and c.get("protocol") in PROTOCOLS and MODEL_RE.fullmatch(c.get("model","")) and c.get("currency") in CURRENCIES,"invalid provider/profile")
    base=basecheck(c.get("base_url"));c["base_url"]=base
    dur=c.get("durations"); must(isinstance(dur,list) and len(dur)>0 and len(dur)<=60 and all(type(x)is int and 2<=x<=60 for x in dur),"declare exact supported durations")
    res=c.get("resolutions");must(isinstance(res,dict) and res and set(res)<=set(["480P","720P","768P","960P","1080P","2K"]), "declare supported resolution/size mapping")
    for r,ratios in res.items():
        must(isinstance(ratios,dict) and ratios and set(ratios)<=set(["9:16","16:9"]),"ratio map invalid")
        for ratio,size in ratios.items():
            must(isinstance(size,str) and re.fullmatch(r"[1-9][0-9]{1,3}x[1-9][0-9]{1,3}",size),"exact size WxH required")
            w,h=map(int,size.split("x"));must((w>h)==(ratio=="16:9"),"orientation mismatch")
    must(type(c.get("audio"))is bool and c.get("reference_mode") in ("none","single-multipart","inline-json"),"declare audio and reference mode")
    if c.get("models_path") is not None:pathcheck(c["models_path"])
    proto=c["protocol"];mode=c["reference_mode"]
    if proto=="openai-video":must(mode in ("none","single-multipart") and "custom" not in c,"OpenAI template accepts zero/one image")
    if proto=="h3-video":must(mode=="none" and c["audio"] is True and "custom" not in c,"generic H3 template text-only; dedicated adapter for reference uploads")
    if proto=="custom-json":
        must(mode in ("none","inline-json"),"JSON template reference mode")
        m=c.get("custom");must(isinstance(m,dict) and set(m)<=set("create_path poll_path body id_field poll_id_field state_field success_states failure_states pending_states download_url_field content_path reference_item".split()),"invalid custom mapping")
        pathcheck(m.get("create_path"));pathcheck(m.get("poll_path"),True)
        for k in ("id_field","state_field"):dotpath(m.get(k))
        if m.get("poll_id_field"):dotpath(m["poll_id_field"])
        must(isinstance(m.get("body"),dict),"body mapping required")
        slots=tokens(m["body"])
        must(slots<=SLOTS and {"$model","$prompt","$duration"}<=slots,"body must use model, prompt, duration; only approved variables allowed")
        must(bool(m.get("download_url_field"))!=bool(m.get("content_path")),"choose one result retrieval method")
        if m.get("download_url_field"):dotpath(m["download_url_field"])
        else:pathcheck(m["content_path"],True)
        allstates=[]
        for k in ("success_states","failure_states","pending_states"):
            a=m.get(k);must(isinstance(a,list) and a and all(isinstance(x,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,40}",x) for x in a),"declare status values");allstates+=a
        must(len(set(allstates))==len(allstates),"state lists overlap")
        if mode=="inline-json":must("$references" in slots and isinstance(m.get("reference_item"),dict) and tokens(m["reference_item"])<=REF_SLOTS and "$data_url" in tokens(m["reference_item"]),"explicit reference mapping required")
        else:must("$references" not in slots and "reference_item" not in m,"unexpected references")
    return c
def capabilities(c):
    if c["protocol"]=="openai-video":
        return {"create_path":"/videos","poll_path":"/videos/{id}","id_field":"id","state_field":"status","success_states":["completed","succeeded"],"failure_states":["failed","cancelled","canceled"],"pending_states":["queued","in_progress","running","processing","generating"],"content_path":"/videos/{id}/content"}
    if c["protocol"]=="h3-video":
        return {"create_path":"/v2/video_generation","poll_path":"/v2/query/video_generation/{id}","id_field":"task_id","state_field":"task.status","success_states":["succeeded"],"failure_states":["failed","cancelled","canceled"],"pending_states":["queued","pending","processing","running","generating"],"download_url_field":"task.content.url"}
    return c["custom"]
def prepare(root,profile,card,quote=None,limit=None,cap=None,account=None,catalog=None):
    root=Path(root).resolve();c=load_profile(root,profile);a=read_json(inside(root,card));gid=a.get("id");ver=a.get("version")
    must(isinstance(gid,str) and re.fullmatch(r"G[0-9]{2,3}",gid) and type(ver)is int and 1<=ver<=999,"invalid job")
    dur=a.get("duration");res=a.get("resolution");ratio=a.get("ratio");prompt=a.get("prompt")
    must(type(dur)is int and dur in c["durations"] and res in c["resolutions"] and ratio in c["resolutions"][res] and a.get("audio") is c["audio"] and a.get("prompt_extend") is False,"card not supported by declared provider capabilities")
    must(isinstance(prompt,str) and 0<len(prompt.strip())<=10000,"invalid prompt")
    mode=c["reference_mode"];media=a.get("media",[])
    must(isinstance(media,list) and len(media)<=9,"too many references")
    if mode=="none":must(not media,"provider profile does not support reference uploads; do not silently discard assets")
    if mode=="single-multipart":must(len(media)<=1,"single-image protocol only")
    blobs=[]
    for r in media:
        must(isinstance(r,dict) and set(r)=={"type","path"} and r["type"] in ("reference_image","first_frame","last_frame"),"local authorized image only")
        if mode=="single-multipart":must(r["type"] in ("reference_image","first_frame"),"single input_reference cannot represent last frame")
        p=inside(root,r["path"]);ext=p.suffix.lower();must(ext in (".jpg",".jpeg",".png") and 0<p.stat().st_size<=10*1024**2,"image PNG/JPEG up to 10 MiB")
        b=p.read_bytes();must(len(b)<=10*1024**2,"file size changed");qlmai.valid_image(b,ext)
        info={"role":r["type"],"path":r["path"],"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b),"mime":qlmai.MIMES[ext]};blobs.append((info,b))
    must(sum(len(x[1]) for x in blobs)<=25*1024**2,"total reference bytes exceed limit")
    roles=[x[0]["role"] for x in blobs];strict=any(x in ("first_frame","last_frame") for x in roles)
    must(not strict or roles.count("first_frame")==1 and roles.count("last_frame")<=1 and all(x in ("first_frame","last_frame") for x in roles),"frame/reference roles conflict")
    scheme=capabilities(c);size=c["resolutions"][res][ratio]
    if c["protocol"]=="openai-video":body={"model":c["model"],"prompt":prompt,"seconds":str(dur),"size":size}
    elif c["protocol"]=="h3-video":body={"model":c["model"],"content":[{"type":"text","text":prompt}],"resolution":res,"duration":dur,"ratio":ratio}
    else:
        refs=[render(scheme["reference_item"],{"$role":x[0]["role"],"$data_url":"data:"+x[0]["mime"]+";base64,"+base64.b64encode(x[1]).decode()}) for x in blobs] if mode=="inline-json" else []
        vals={"$model":c["model"],"$prompt":prompt,"$duration":dur,"$seconds":str(dur),"$resolution":res,"$ratio":ratio,"$size":size,"$audio":c["audio"],"$references":refs}
        body=render(scheme["body"],vals)
    if any(x is not None for x in (quote,limit,cap,account,catalog)):
        must(not c.get("models_path") or isinstance(catalog,str) and qlmai.HEX.fullmatch(catalog),"current catalog hash required for this provider")
        must(all(x is not None for x in (quote,limit,cap,account)) and isinstance(account,str) and qlmai.HEX.fullmatch(account),"quote, caps and scoped account binding required")
        must(0<=qlmai.amount(quote)<=qlmai.amount(limit)<=qlmai.amount(cap) and qlmai.amount(limit)>0,"invalid quote/caps")
    amounts={k:str(qlmai.amount(v)) if v is not None else None for k,v in (("quote",quote),("max",limit),("project_cap",cap))}
    summary={"provider":"custom","provider_name":c["name"],"base_url":c["base_url"],"model":c["model"],"protocol":c["protocol"],"job":f"{gid}-v{ver:03}","size":size,"duration":dur,"ratio":ratio,"media_scope":[x[0] for x in blobs],"profile_sha256":sha(inside(root,profile)),"account_binding":account,"catalog_sha256":catalog,"currency":c["currency"],**amounts,"no_network":True,"price":"manual confirmed quote only, no automatic price claim"}
    summary["approval_sha256"]=digest({"summary":summary,"body_sha256":digest(body),"card_sha256":sha(inside(root,card))})
    return c,body,summary,blobs

class Transport:
    """Key is scoped to exactly the user's configured base URL; never follows redirects."""
    def __init__(self,c,key,base_scope,storage=()):
        must(basecheck(base_scope)==c["base_url"],"key base scope differs from profile")
        must(isinstance(key,str) and len(key)>=8 and not any(ch.isspace() for ch in key),"configure dedicated ALIEN_CUSTOM_API_KEY locally")
        self.base=c["base_url"];self.key=key;self.currency=c["currency"];self.storage={h.strip().lower() for h in storage if h.strip()}
        for h in self.storage:hostcheck(h)
    @property
    def identity(self):return hashlib.sha256((self.base+"\n"+self.currency+"\n"+self.key).encode()).hexdigest()
    def _open(self,method,url,body=None,headers=None):
        # DNS check before network; no automatic redirects or fallback to other domains.
        public_dns(urllib.parse.urlsplit(url).hostname)
        try:return urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url,method=method,data=body,headers=headers or {}),timeout=75)
        except urllib.error.HTTPError as e:
            retry=e.headers.get("Retry-After","");suffix="; Retry-After "+retry if retry.isdecimal() else ""
            raise Guard("custom API HTTP "+str(e.code)+suffix+"; no automatic retry") from None
        except Exception as e:raise Guard("custom API transport stopped: "+type(e).__name__) from None
    def api(self,method,path,body=None,idem=None,multipart=None):
        pathcheck(path);url=self.base+path
        headers={"Authorization":"Bearer "+self.key,"Accept":"application/json"}
        if idem:headers["Idempotency-Key"]=idem
        if multipart:
            payload,ctype=multipart
            headers["Content-Type"]=ctype
        elif body is not None:
            payload=json.dumps(body,ensure_ascii=False).encode();headers["Content-Type"]="application/json"
        else:payload=None
        must(payload is None or len(payload)<=40*1024**2,"request exceeds local payload limit")
        with self._open(method,url,payload,headers) as r:
            data=r.read(4*1024**2+1);must(len(data)<=4*1024**2,"response too large")
            x=json.loads(data);must(isinstance(x,(dict,list)),"invalid response");return x
    def storage_url(self,url):
        must(isinstance(url,str) and len(url)<=16000,"missing result URL")
        u=urllib.parse.urlsplit(url);h=u.hostname or "";hostcheck(h)
        must(u.scheme=="https" and not u.username and not u.password and u.port in (None,443) and not u.fragment and h in self.storage,"storage host not explicitly allowed")
        return url
    def download(self,out,path=None,url=None):
        must((path is None)!=(url is None),"choose one download method")
        if path is not None:
            pathcheck(path);target=self.base+path;headers={"Authorization":"Bearer "+self.key}
        else:
            target=self.storage_url(url);headers={}  # never forward API key to returned URL
        must(not out.exists() and not out.with_suffix(".part").exists(),"existing file or incomplete download; preserve")
        count=0;tmp=out.with_suffix(".part")
        with self._open("GET",target,headers=headers) as r,tmp.open("xb") as fp:
            while True:
                b=r.read(1024*1024)
                if not b:break
                count+=len(b);must(count<=500*1024**2,"result exceeds 500MiB");fp.write(b)
        must(count>32,"empty result")
        with tmp.open("rb") as fp:must(fp.read(8)[4:8]==b"ftyp","not MP4")
        os.replace(tmp,out)
def transport(c):
    return Transport(c,os.environ.get("ALIEN_CUSTOM_API_KEY",""),os.environ.get("ALIEN_CUSTOM_API_BASE",""),os.environ.get("ALIEN_CUSTOM_STORAGE_HOSTS","").split(","))
def multipart(body,blob):
    info,b=blob;boundary="alien-"+uuid.uuid4().hex;raw=[]
    for key,val in body.items():
        must(re.fullmatch(r"[a-z_]+",key) and isinstance(val,str),"invalid multipart field")
        raw.append((f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n"+val+"\r\n").encode())
    ext="png" if info["mime"]=="image/png" else "jpg"
    raw.extend([(f"--{boundary}\r\nContent-Disposition: form-data; name=\"input_reference\"; filename=\"reference.{ext}\"\r\nContent-Type: "+info["mime"]+"\r\n\r\n").encode(),b,b"\r\n",f"--{boundary}--\r\n".encode()])
    return b"".join(raw),"multipart/form-data; boundary="+boundary
def scope(c,t):
    must(t.base==c["base_url"] and t.currency==c["currency"],"transport/profile scope mismatch")
def inspect(c,t):
    scope(c,t)
    result={"provider":c["name"],"base_url":c["base_url"],"account_binding":t.identity,"no_payment":True}
    if c.get("models_path"):
        catalog=t.api("GET",c["models_path"]);result.update(catalog=catalog,catalog_sha256=digest(catalog),read_only=True)
    else:result.update(read_only=False,no_network=True,note="no catalog endpoint declared; verify model and price with provider docs/console")
    return result
class CustomLedger(qlmai.Ledger):
    def __init__(self,root):
        self.path=qlmai.jobs_path(root)/"custom-api-budget.sqlite3"
        must(not self.path.is_symlink() and self.path.resolve().is_relative_to(root),"ledger outside project")
def submit(root,profile,card,quote,limit,cap,approval,t,paid=False,confirm_limit=False,upload=False,catalog=None):
    root=Path(root).resolve()
    must(paid is True and confirm_limit is True,"explicit authorization and dedicated provider hard limit required")
    check_card(root,card);c,body,s,blobs=prepare(root,profile,card,quote,limit,cap,t.identity,catalog)
    scope(c,t)
    must(s["approval_sha256"]==approval,"approval/profile/key/caps changed")
    must(not blobs or upload is True,"explicit approval to upload media required")
    must(quote is not None,"confirmed current quote required")
    existing=root/"jobs"
    if existing.exists():
        must(existing.resolve().is_relative_to(root),"jobs outside project")
        for old in existing.glob("G*-v*.json"):
            must(old.resolve().is_relative_to(root),"job marker outside project")
            r=read_json(old);must(r.get("status") not in ("UPLOADING","UPLOAD_STOPPED","SUBMITTING","SUBMISSION_UNCERTAIN"),"unresolved job; stop")
    if c.get("models_path"):
        actual=t.api("GET",c["models_path"]);must(digest(actual)==catalog and qlmai.has_model(actual,c["model"]),"model/catalog changed; re-review")
    check_card(root,card);_,_,fresh,_=prepare(root,profile,card,quote,limit,cap,t.identity,catalog);must(fresh["approval_sha256"]==approval,"card or media changed")
    p=qlmai.jobs_path(root)/(s["job"]+".json");must(not p.exists(),"job already exists; no repeat")
    CustomLedger(root).reserve(s["job"],limit,cap,t.identity)
    scheme=capabilities(c);idem="alien-custom-"+digest({"approval":approval,"job":s["job"]})
    state={"provider":"custom","job":s["job"],"profile_sha256":s["profile_sha256"],"account_binding":t.identity,"status":"SUBMITTING","idempotency_key":idem,"reserved":s["max"],"currency":s["currency"]}
    with p.open("x",encoding="utf8") as f:json.dump(state,f)
    try:
        multi=multipart(body,blobs[0]) if c["reference_mode"]=="single-multipart" and blobs else None
        r=t.api("POST",scheme["create_path"],body,idem,multipart=multi)
        task=qlmai.identifier(readfield(r,scheme["id_field"]))
        state.update(task_id=task,status="SUBMITTED")
    except Exception:
        state["status"]="SUBMISSION_UNCERTAIN";write_json(p,state);raise Guard("submission uncertain; verify provider, do not resubmit") from None
    write_json(p,state);return state
def fetch(root,profile,job,t):
    root=Path(root).resolve();must(re.fullmatch(r"G[0-9]{2,3}-v[0-9]{3}",job),"invalid job")
    c=load_profile(root,profile);scope(c,t);sfile=inside(root,"jobs/"+job+".json");s=read_json(sfile);scheme=capabilities(c)
    must(s.get("provider")=="custom" and s.get("job")==job and s.get("profile_sha256")==sha(inside(root,profile)) and s.get("account_binding")==t.identity,"job/provider/profile/key mismatch")
    tid=qlmai.identifier(s.get("task_id"));r=t.api("GET",scheme["poll_path"].replace("{id}",tid))
    pollid="task.id" if c["protocol"]=="h3-video" else scheme.get("poll_id_field",scheme["id_field"])
    must(readfield(r,pollid)==tid,"wrong task identity")
    state=readfield(r,scheme["state_field"]);must(state in scheme["success_states"]+scheme["failure_states"]+scheme["pending_states"],"unknown task state")
    s["status"]=state;s["charge_status"]="manual reconciliation required; full reservation retained";write_json(sfile,s)
    if state in scheme["success_states"]:
        d=root/"04_clips";d.mkdir(exist_ok=True);must(d.resolve().is_relative_to(root),"output outside project");out=d/(job+".mp4")
        if out.exists():must(s.get("file_sha256")==sha(out),"existing result not verified")
        else:
            if scheme.get("content_path"):t.download(out,path=scheme["content_path"].replace("{id}",tid))
            else:t.download(out,url=readfield(r,scheme["download_url_field"]))
            s.update(file="04_clips/"+out.name,file_sha256=sha(out));write_json(sfile,s)
    return s
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="cmd",required=True)
    for cmd in ("inspect","prepare","submit","fetch"):
        s=sub.add_parser(cmd);s.add_argument("--project",required=True);s.add_argument("--profile",required=True)
        if cmd in ("inspect","fetch"):s.add_argument("--allow-read",action="store_true")
        if cmd=="fetch":s.add_argument("--job",required=True)
        if cmd in ("prepare","submit"):
            s.add_argument("--card",required=True);s.add_argument("--quote");s.add_argument("--max-spend");s.add_argument("--project-cap");s.add_argument("--catalog-sha256")
        if cmd=="prepare":s.add_argument("--account-binding")
        if cmd=="submit":
            s.add_argument("--approve",required=True)
            for a in ("enable-paid","confirm-key-limit","allow-media-upload"):s.add_argument("--"+a,action="store_true")
    a=p.parse_args()
    try:
        root=Path(a.project).resolve();must(root.is_dir(),"project missing")
        if a.cmd=="prepare":result=prepare(root,a.profile,a.card,a.quote,a.max_spend,a.project_cap,a.account_binding,a.catalog_sha256)[2]
        elif a.cmd=="submit":
            must(a.enable_paid and a.confirm_key_limit,"authorization required");c=load_profile(root,a.profile)
            result=submit(root,a.profile,a.card,a.quote,a.max_spend,a.project_cap,a.approve,transport(c),a.enable_paid,a.confirm_key_limit,a.allow_media_upload,a.catalog_sha256)
        else:
            must(a.allow_read,"explicit account read authorization required");c=load_profile(root,a.profile);t=transport(c)
            result=inspect(c,t) if a.cmd=="inspect" else fetch(root,a.profile,a.job,t)
        print(json.dumps(result,ensure_ascii=True,indent=2))
    except Exception as e:
        print("STOP: "+(str(e) if isinstance(e,Guard) else type(e).__name__),file=sys.stderr);raise SystemExit(2)
if __name__=="__main__":main()
