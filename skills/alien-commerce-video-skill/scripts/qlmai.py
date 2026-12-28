"""QLMAI native video adapter. Public documentation based; live API not yet verified."""
import hashlib, json, os, re, sqlite3, urllib.request, urllib.parse, urllib.error, time, wave, io, ipaddress
from pathlib import Path
from contextlib import closing
from decimal import Decimal, InvalidOperation
from binding_gate import check_card
from wan import Guard, must, inside, digest, read_json, write_json, NoRedirect
from asset_gate import sha

BASE="https://www.qlmai.com/api/open/v1"
RATES={"480p":5,"720p":8,"768p":8,"960p":12,"1080p":16}
MODELS={"h3-video-prism","h3-video","h3-video-flex","h3-video-frames"}
FINAL={"succeeded","failed","cancelled"}
STATUSES=FINAL|{"queued","confirming","delayed","generating","finalizing","cancelling"}
MIMES={".png":"image/png",".jpg":"image/jpeg",".jpeg":"image/jpeg",".wav":"audio/wav"}
ID=re.compile(r"[A-Za-z0-9_-]{1,128}")
HEX=re.compile(r"[a-f0-9]{64}")

def amount(value):
    try: d=Decimal(str(value))
    except (InvalidOperation,ValueError,TypeError): raise Guard("invalid credit amount") from None
    must(d.is_finite() and 0<=d<=100000000 and d.as_tuple().exponent>=-2,"invalid credit amount")
    return d

def identifier(s): 
    must(isinstance(s,str) and ID.fullmatch(s),"invalid provider ID")
    return s

def valid_image(data,ext):
    if ext==".png":
        must(len(data)>=24 and data[:8]==b"\x89PNG\r\n\x1a\n" and data[12:16]==b"IHDR","invalid PNG")
        w=int.from_bytes(data[16:20],"big"); h=int.from_bytes(data[20:24],"big")
    else:
        must(data.startswith(b"\xff\xd8"),"invalid JPEG")
        i=2; w=h=0
        while i+4<=len(data):
            if data[i]!=255: break
            while i<len(data) and data[i]==255: i+=1
            if i>=len(data): break
            marker=data[i];i+=1
            if marker in (0xd8,0xd9,0xda): break
            if i+2>len(data): break
            n=int.from_bytes(data[i:i+2],"big")
            if n<2 or i+n>len(data): break
            if marker in (0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf) and n>=7:
                h=int.from_bytes(data[i+3:i+5],"big");w=int.from_bytes(data[i+5:i+7],"big");break
            i+=n
    must(w>=64 and h>=64 and w*h<=12000000,"image dimensions outside supported limits")

def prepare(root,card,model="h3-video-prism",catalog=None,quote=None,limit=None,cap=None,account=None):
    """No network, no writes, no reading credentials. Returns immutable payload + summary."""
    root=Path(root).resolve(); c=read_json(inside(root,card))
    must(isinstance(c,dict) and set(c)<=set("id version duration resolution ratio audio prompt_extend prompt media".split()),"invalid card")
    gid=c.get("id"); ver=c.get("version"); dur=c.get("duration"); res=c.get("resolution")
    must(isinstance(gid,str) and re.fullmatch(r"G[0-9]{2,3}",gid) and type(ver)is int and 1<=ver<=999,"invalid job")
    must(model in MODELS and type(dur)is int and 4<=dur<=30 and isinstance(res,str) and res.lower() in RATES and c.get("ratio") in ("9:16","16:9"),"unsupported model/duration/resolution/ratio")
    res=res.lower()
    # Current docs conflict for Flex >15s; conservatively cap at 15 pending actual catalog.
    if model in ("h3-video-flex","h3-video-frames"):
        must(dur<=15,"this adapter conservatively limits this model to 15s")
    if dur>15: must(res in ("480p","720p","768p"),"long clip resolution not supported")
    must(c.get("audio") is True and c.get("prompt_extend") is False,"H3 output always has sound; no automatic prompt rewrite")
    prompt=c.get("prompt");must(isinstance(prompt,str) and 1<=len(prompt.strip()) and len(prompt.encode("utf-16-le"))//2<=18000,"prompt missing or too long")
    media=c.get("media",[]);must(isinstance(media,list) and len(media)<=12,"invalid media list")
    roles=[]; blobs=[]; total_audio=0.0
    for item in media:
        must(isinstance(item,dict) and set(item)=={"type","path"},"only approved local files are supported; no remote audio/video URLs")
        role=item["type"];must(role in ("reference_image","reference_audio","first_frame","last_frame"),"unsupported role")
        p=inside(root,item["path"]); ext=p.suffix.lower()
        must(ext in MIMES and 0<p.stat().st_size<=20*1024**2,"unsupported format or file over 20 MiB")
        b=p.read_bytes();must(0<len(b)<=20*1024**2,"file changed or exceeds limit")
        if role=="reference_audio":
            must(ext==".wav","reference audio must be a local WAV")
            with wave.open(io.BytesIO(b),"rb") as f:
                total_audio+=f.getnframes()/f.getframerate()
        else:
            must(ext in (".png",".jpg",".jpeg"),"image role needs PNG/JPEG")
            valid_image(b,ext)
        scope={"role":role,"path":item["path"],"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"mime":MIMES[ext]}
        blobs.append((scope,b));roles.append(role)
    frames=model=="h3-video-frames"
    if frames:
        must(roles.count("first_frame")==1 and roles.count("last_frame")<=1 and len(roles)<=2 and all(r in ("first_frame","last_frame") for r in roles),"frames model needs first frame, optional last, no other refs")
    else:
        must(all(r in ("reference_image","reference_audio") for r in roles) and roles.count("reference_image")<=9 and roles.count("reference_audio")<=3 and total_audio<=15,"multi-reference limits or frame/reference conflict")
    body={"model":model,"prompt":prompt,"parameters":{"duration":dur,"resolution":res,"aspect_ratio":c["ratio"]},"optimize_prompt":False,"route_goal":"balanced","note":f"{gid}-v{ver:03}"}
    if frames: body["mode"]="frames_to_video"
    job=body["note"]
    public=max(20,dur*RATES[res]);quoted=None
    if any(x is not None for x in (catalog,quote,limit,cap,account)):
        must(isinstance(catalog,str) and HEX.fullmatch(catalog) and quote is not None and limit is not None and cap is not None and isinstance(account,str) and HEX.fullmatch(account),"live review requires catalog, quote, task/project caps and account binding")
        quoted=str(amount(quote));must(0<amount(quoted)<=amount(limit)<=amount(cap),"invalid quote/task/project cap")
    summary={"provider":"qlmai","model":model,"job":job,"mode":body.get("mode","multi_reference"),"parameters":body["parameters"],"public_estimate_credits":public,"public_estimate_cny":str(Decimal(public)/100),"price_note":"public 2026-12-28 estimate, not a workspace quote","quoted_credits":quoted,"catalog_sha256":catalog,"max_credits":str(amount(limit)) if limit is not None else None,"project_cap":str(amount(cap)) if cap is not None else None,"account_binding":account,"media_scope":[x[0] for x in blobs],"audio_always_on":True,"no_network":True}
    summary["approval_sha256"]=digest({"summary":summary,"body":body,"card_sha256":sha(inside(root,card))})
    return body,summary,blobs

class HttpTransport:
    """Only known API receives API key; storage receives provider-issued upload headers."""
    def __init__(self,key,storage_hosts=()):
        must(isinstance(key,str) and len(key)>=12 and not any(ch.isspace() for ch in key),"set QLMAI_API_KEY locally")
        self.key=key
        self.hosts={x.lower() for x in storage_hosts}
    @property
    def identity(self): return hashlib.sha256(self.key.encode()).hexdigest()
    def _open(self,request,timeout=60):
        try: return urllib.request.build_opener(NoRedirect()).open(request,timeout=timeout)
        except urllib.error.HTTPError as e:
            retry=e.headers.get("Retry-After","")
            suffix=("; Retry-After "+retry+"s") if retry.isdecimal() and len(retry)<8 else ""
            raise Guard("QLMAI HTTP "+str(e.code)+suffix+"; stop, do not retry automatically") from None
        except Exception as e: raise Guard("transport failure: "+type(e).__name__) from None
    def api(self,method,path,body=None,idem=None):
        must(re.fullmatch(r"/(?:models|wallet|uploads(?:/[A-Za-z0-9_-]{1,128}/complete)?|generations(?:/[A-Za-z0-9_-]{1,128})?)",path),"unsupported API path")
        headers={"Authorization":"Bearer "+self.key,"Accept":"application/json"}
        if body is not None: headers["Content-Type"]="application/json"
        if idem is not None: headers["Idempotency-Key"]=idem
        req=urllib.request.Request(BASE+path,data=None if body is None else json.dumps(body,ensure_ascii=False).encode(),method=method,headers=headers)
        with self._open(req) as resp:
            data=resp.read(4*1024**2+1);must(len(data)<=4*1024**2,"oversized response")
            obj=json.loads(data)
            must(isinstance(obj,(dict,list)),"unexpected response")
            return obj
    def storage_url(self,url):
        must(isinstance(url,str),"missing authorized storage URL")
        u=urllib.parse.urlsplit(url); host=(u.hostname or "").lower()
        must(u.scheme=="https" and not u.username and not u.password and u.port in (None,443) and host and not u.fragment,"invalid storage URL")
        try: ipaddress.ip_address(host)
        except ValueError: pass
        else: raise Guard("IP storage URLs not allowed")
        must("." in host and not host.endswith((".local",".localhost",".internal")) and (host=="www.qlmai.com" or host=="qlmai.com" or host in self.hosts),"storage host not approved: "+host)
        return url
    def put(self,url,headers,b):
        self.storage_url(url);must(isinstance(headers,dict) and all(isinstance(k,str) and isinstance(v,str) and not any(c in k+v for c in "\r\n") for k,v in headers.items()),"invalid upload headers")
        must(not any(self.key in v for v in headers.values()),"refusing to forward API key")
        must(not any(k.lower() in ("host","cookie","proxy-authorization","connection","transfer-encoding") for k in headers),"unsafe upload headers")
        for k,v in headers.items():
            if k.lower()=="content-length":must(v==str(len(b)),"upload length mismatch")
        with self._open(urllib.request.Request(url,data=b,method="PUT",headers=headers),90) as resp:
            must(200<=resp.status<300,"upload failed")
    def download(self,url,out,size):
        self.storage_url(url); must(not out.exists() and not out.with_suffix(".part").exists(),"output already exists; preserve it")
        partial=out.with_suffix(".part"); count=0
        with self._open(urllib.request.Request(url,method="GET"),90) as resp, partial.open("xb") as fp:
            while True:
                b=resp.read(1024*1024)
                if not b: break
                count+=len(b);must(count<=500*1024**2,"video too large");fp.write(b)
        must(count>32 and (size is None or count==size),"incomplete video")
        with partial.open("rb") as fp: must(fp.read(8)[4:8]==b"ftyp","not MP4")
        os.replace(partial,out)

def transport_from_env():
    hosts=os.environ.get("QLMAI_STORAGE_HOSTS","")
    return HttpTransport(os.environ.get("QLMAI_API_KEY",""),[h.strip() for h in hosts.split(",") if h.strip()])

def inspect(t):
    catalog=t.api("GET","/models"); wallet=t.api("GET","/wallet")
    return {"catalog":catalog,"catalog_sha256":digest(catalog),"wallet":wallet,"account_binding":t.identity,"live_read_only":True,"review_required":True}

def has_model(obj,name):
    # The response envelope is not specified in the public field table; recognize
    # only an exact model entry, never infer model availability from substrings.
    if isinstance(obj,list): return any(has_model(x,name) for x in obj)
    if isinstance(obj,dict):
        if any(obj.get(k)==name for k in ("id","key","model","model_key")): return True
        if name in obj and isinstance(obj[name],dict):return True
        return any(has_model(v,name) for v in obj.values() if isinstance(v,(dict,list)))
    return False

def jobs_path(root):
    p=root/"jobs";p.mkdir(exist_ok=True);must(p.resolve().is_relative_to(root),"jobs path outside project")
    return p

class Ledger:
    # A project-local QLMAI cap, distinct from provider-side key spending limit.
    def __init__(self,root):
        self.path=jobs_path(root)/"qlmai-budget.sqlite3"
        must(not self.path.is_symlink() and self.path.resolve().is_relative_to(root),"ledger outside project")
    def db(self):
        c=sqlite3.connect(self.path,timeout=8)
        c.execute("CREATE TABLE IF NOT EXISTS budget (k INTEGER PRIMARY KEY CHECK(k=1), cap TEXT NOT NULL, identity TEXT NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS reservations (job TEXT PRIMARY KEY, reserved TEXT NOT NULL, charged TEXT, status TEXT NOT NULL)")
        return c
    def reserve(self,job,lim,cap,identity):
        lim=amount(lim);cap=amount(cap);must(lim>0 and cap>=lim,"invalid project budget")
        with closing(self.db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            r=c.execute("SELECT cap,identity FROM budget WHERE k=1").fetchone()
            if r is None: c.execute("INSERT INTO budget VALUES(1,?,?)",(str(cap),identity))
            else: must(amount(r[0])==cap and r[1]==identity,"project budget or API key changed; stop")
            rows=c.execute("SELECT job,reserved,charged,status FROM reservations").fetchall()
            must(not any(x[3]=="BREACH" for x in rows),"previous charge exceeded authorized limit")
            must(not any(x[0]==job for x in rows),"job already reserved; do not duplicate")
            used=sum((amount(x[2]) if x[2] is not None else amount(x[1]) for x in rows),Decimal(0))
            must(used+lim<=cap,"project cumulative budget insufficient")
            c.execute("INSERT INTO reservations VALUES(?,?,NULL,?)",(job,str(lim),"RESERVED"));c.commit()
    def settle(self,job,charged,status,identity):
        with closing(self.db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            r=c.execute("SELECT reserved,charged,status FROM reservations WHERE job=?",(job,)).fetchone()
            key=c.execute("SELECT identity FROM budget WHERE k=1").fetchone()
            must(r is not None and key and key[0]==identity,"ledger identity mismatch")
            if charged is None: return
            d=amount(charged)
            must(r[1] is None or amount(r[1])==d,"terminal charge changed")
            flag="BREACH" if d>amount(r[0]) else status.upper()
            c.execute("UPDATE reservations SET charged=?,status=? WHERE job=?",(str(d),flag,job));c.commit()
            must(flag!="BREACH","provider charge exceeded approved limit; stop all new submissions")

def upload(t,scope,b):
    # Filename is neutral: no local or customer-specific name.
    ext=Path(scope["path"]).suffix.lower()
    r=t.api("POST","/uploads",{"filename":"reference-"+scope["sha256"][:12]+ext,"content_type":scope["mime"],"byte_length":len(b),"sha256":scope["sha256"],"reuse_existing":True})
    aid=identifier(r.get("asset_id"))
    if not (r.get("reused") is True and r.get("state")=="READY"):
        put=r.get("upload",{});must(put.get("method","PUT")=="PUT","unsupported upload method")
        t.put(put.get("url"),put.get("headers",{}),b)
        done=t.api("POST","/uploads/"+aid+"/complete")
        must(isinstance(done,dict),"upload completion not confirmed")
        # Public docs don't specify the completion response schema. Fail closed
        # unless state or status explicitly confirms READY; do not submit a pending asset.
        must(str(done.get("state",done.get("status",""))).upper()=="READY","upload not confirmed READY; verify in provider console")
        if done.get("asset_id") is not None:must(done["asset_id"]==aid,"asset changed")
    return {"asset_id":aid,"role":scope["role"]}

def submit(root,card,model,catalog,quote,approval,limit,cap,t,allow_upload=False,paid=False,key_limit_confirmed=False):
    """No silent provider fallback. Explicit live gate; tests inject a mock transport."""
    root=Path(root).resolve()
    must(paid is True and key_limit_confirmed is True,"explicit paid and provider key-limit confirmation required")
    check_card(root,card)
    body,s,blobs=prepare(root,card,model,catalog,quote,limit,cap,t.identity)
    must(s["approval_sha256"]==approval,"approval digest changed")
    must(s["quoted_credits"] is not None and amount(limit)>=amount(s["quoted_credits"]),"approved task budget below reviewed quote")
    must(not blobs or allow_upload is True,"explicit media transfer authorization required")
    existing=root/"jobs"
    if existing.exists():
        must(existing.resolve().is_relative_to(root),"jobs outside project")
        for old in existing.glob("G*-v*.json"):
            must(old.resolve().is_relative_to(root),"job marker outside project")
            data=read_json(old)
            must(data.get("status") not in ("UPLOADING","UPLOAD_STOPPED","SUBMITTING","SUBMISSION_UNCERTAIN"),"unresolved previous job; reconcile manually before further generation")
    # Validate current catalog before sending the prompt and any private assets.
    actual=t.api("GET","/models")
    must(digest(actual)==catalog and has_model(actual,model),"catalog/model changed; re-review current quote")
    wallet=t.api("GET","/wallet")
    must(wallet.get("status")=="ACTIVE" and amount(wallet.get("available"))>=amount(limit),"wallet unavailable or insufficient")
    check_card(root,card)
    _,fresh,_=prepare(root,card,model,catalog,quote,limit,cap,t.identity);must(fresh["approval_sha256"]==approval,"card/media changed")
    p=jobs_path(root)/(s["job"]+".json")
    must(not p.exists(),"job exists; do not submit again or switch engines")
    ident=t.identity
    ledger=Ledger(root);ledger.reserve(s["job"],limit,cap,ident)
    # Persist job reservation and idempotency before any upload or create.
    idem="alien-"+digest({"approval":approval,"account":ident,"job":s["job"]})
    state={"job":s["job"],"provider":"qlmai","model":model,"approval_sha256":approval,"idempotency_key":idem,"account_sha256":ident,"status":"UPLOADING","reserved_credits":str(amount(limit))}
    with p.open("x",encoding="utf8") as f: json.dump(state,f,ensure_ascii=False)
    try:
        inputs=[upload(t,scope,b) for scope,b in blobs]
        if inputs:body["inputs"]=inputs
        state["status"]="SUBMITTING";write_json(p,state)
        response=t.api("POST","/generations",body,idem)
        must(response.get("model")==model and response.get("status") in STATUSES,"unexpected generation response")
        state.update(task_id=identifier(response.get("id")),status=response["status"])
    except Exception as e:
        state["status"]="SUBMISSION_UNCERTAIN" if state["status"]=="SUBMITTING" else "UPLOAD_STOPPED"
        write_json(p,state)
        raise Guard("stopped: "+state["status"]+"; inspect provider console, do not retry automatically ("+type(e).__name__+")") from None
    write_json(p,state);return state

def fetch(root,job,t):
    root=Path(root).resolve();must(re.fullmatch(r"G[0-9]{2,3}-v[0-9]{3}",job),"invalid job")
    p=inside(root,"jobs/"+job+".json");s=read_json(p)
    must(s.get("provider")=="qlmai" and s.get("job")==job and s.get("account_sha256")==t.identity,"provider or key mismatch")
    task=identifier(s.get("task_id"))
    r=t.api("GET","/generations/"+task);status=r.get("status")
    must(r.get("id")==task and r.get("model")==s["model"] and status in STATUSES,"task identity/status mismatch")
    s["status"]=status
    if status in FINAL:
        credits=r.get("credits",{})
        charged=credits.get("charged") if isinstance(credits,dict) else None
        Ledger(root).settle(job,charged,status,t.identity)
        if charged is not None: s["charged_credits"]=str(amount(charged))
        else:s["charge_status"]="unknown (reservation retained)"
    write_json(p,s)
    if status=="succeeded":
        outputs=r.get("outputs",[])
        videos=[o for o in outputs if isinstance(o,dict) and o.get("mime_type")=="video/mp4"]
        must(len(videos)==1,"expected a single MP4; manual review required")
        o=videos[0]; aid=identifier(o.get("asset_id"))
        d=root/"04_clips";d.mkdir(exist_ok=True);must(d.resolve().is_relative_to(root),"output outside project")
        out=d/(job+".mp4")
        if out.exists():must(s.get("file_sha256")==sha(out) and s.get("output_asset_id")==aid,"existing result differs; do not overwrite")
        else:
            n=o.get("byte_length");size=int(n) if n is not None else None
            must(size is None or 32<size<=500*1024**2,"invalid video size")
            t.download(o.get("download_url"),out,size)
            s.update(file="04_clips/"+out.name,file_sha256=sha(out),output_asset_id=aid);write_json(p,s)
    return s
