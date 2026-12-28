"""Offline draft renderer and routing check. Does not read media, keys or call APIs."""
import argparse, hashlib, json, re, sys
from pathlib import Path
from h3_prompt_check import check as h3_check

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / "references/model-rules/catalog.json").read_text(encoding="utf-8"))
KINDS = ("reference_image", "reference_video", "reference_audio")
FRAME_MODES = {"first":["first_frame"], "first_last":["first_frame","last_frame"], "last":["last_frame"]}
H3_MODES = {"text":"T2VA","first":"I2VA","first_last":"FL2VA","last":"L2VA","reference":"Ref2VA"}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def scalar(value, field):
    require(isinstance(value,str) and value.strip(), "missing "+field)
    return value.strip()

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")).hexdigest()

def route(provider, model):
    matches = [r for r in CATALOG["routes"] if r["provider"]==provider and model in r["models"]]
    require(len(matches)<=1, "ambiguous route")
    if matches:
        return matches[0]
    # Unknown providers or model IDs must not inherit a model merely by name.
    return {"provider":provider,"models":[model],"profile":"generic","duration":[1,30],
            "modes":["text","first","first_last","last","reference"],"limits":[5,1,1],
            "status":"unknown_route_draft_only","note":"No verified runtime or model identity. Bounds are local draft limits only."}

def review(b):
    require(isinstance(b,dict),"brief must be object")
    provider=scalar(b.get("provider"),"provider");model=scalar(b.get("model"),"model")
    r=route(provider,model);p=r["profile"];mode=b.get("mode");d=b.get("duration")
    require(mode in r["modes"],"mode not supported by this draft profile")
    require(type(d) is int and r["duration"][0]<=d<=r["duration"][1],"duration outside this profile's conservative range")
    require(b.get("ratio") in ("9:16","16:9"),"project ratio must be 9:16 or 16:9")
    scalar(b.get("resolution"),"resolution")
    require(type(b.get("audio")) is bool,"audio intent missing")
    if p=="h3": require(b["audio"],"H3 route requires native audio in existing workflow")
    if provider=="wan" and p=="wan3":
        require(b["resolution"].upper() in ("480P","720P","1080P"),"Wan adapter resolution not supported")
    if provider=="qlmai" and p=="h3":
        require(b["resolution"].upper() in ("480P","720P","768P","960P","1080P"),"QLMAI draft resolution not supported; check current catalog")
    assets=b.get("assets",[]);require(isinstance(assets,list),"assets must be list")
    ids={};counts={k:0 for k in KINDS};frames=[];labels={}
    for a in assets:
        require(isinstance(a,dict),"asset must be object")
        i=scalar(a.get("id"),"asset id");require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,39}",i) and i not in ids,"asset id invalid or duplicate")
        role=a.get("role");use=scalar(a.get("use"),"asset use")
        ids[i]=a
        if role in KINDS:
            counts[role]+=1;n=counts[role]
            if p=="h3":
                label="<"+{"reference_image":"Picture","reference_video":"Video","reference_audio":"Audio"}[role]+" "+str(n)+">"
            elif p=="kling4" and provider=="kling_official":
                label="@"+{"reference_image":"image","reference_video":"video","reference_audio":"audio"}[role]+"_"+str(n)
            elif p=="viduq3" and role=="reference_image":
                label="[@subject_"+str(n)+"]"
            else:
                label=({"reference_image":"图","reference_video":"视频","reference_audio":"音频"} if p=="wan3" else {"reference_image":"图片","reference_video":"视频","reference_audio":"音频"})[role]+str(n)
            if role!="reference_image":
                t=a.get("seconds")
                require(type(t) in (int,float) and 0<t<=30,"media duration required for audio/video references")
                if p in ("h3","seedance2"):require(2<=t<=15,"reference audio/video duration outside 2-15s")
        elif role in ("first_frame","last_frame"):
            frames.append(role);label="首帧" if role=="first_frame" else "尾帧"
        else: raise ValueError("unknown asset role")
        labels[i]=label
    if mode=="text":require(not assets,"text mode cannot have references")
    elif mode in FRAME_MODES:require(frames==FRAME_MODES[mode] and len(assets)==len(frames),"strict frame mode cannot mix reference assets or swap frame order")
    elif mode=="reference":require(not frames and bool(assets),"reference mode needs reference media only")
    nums=[counts[k] for k in KINDS]
    require(all(n<=cap for n,cap in zip(nums,r["limits"])),"reference media exceed route's conservative limits")
    if r.get("total_refs"):require(sum(nums)<=r["total_refs"],"total references exceed route limit")
    if p in ("h3","seedance2"):
        for k in KINDS[1:]:
            require(sum(a["seconds"] for a in assets if a["role"]==k)<=15,"aggregate audio/video reference time exceeds 15s")
    scene=scalar(b.get("scene"),"scene").rstrip("。；");style=scalar(b.get("style"),"style").rstrip("。；")
    continuity=scalar(b.get("continuity"),"continuity").rstrip("。；");ending=scalar(b.get("ending"),"ending").rstrip("。；")
    shots=b.get("shots");require(isinstance(shots,list) and bool(shots),"shots missing")
    next_start=0
    for s in shots:
        require(isinstance(s,dict),"shot must be object")
        start,end=s.get("start"),s.get("end")
        require(type(start) is int and type(end) is int and start==next_start and start<end<=d,"shot timeline must be contiguous within duration")
        next_start=end
        scalar(s.get("action"),"shot action");scalar(s.get("camera"),"shot camera")
        bound=s.get("asset_ids",[])
        require(isinstance(bound,list) and all(isinstance(i,str) and i in ids for i in bound),"shot references nonexistent asset")
    require(next_start==d,"timeline must finish at segment duration")
    dialogue=b.get("dialogue",[]);require(isinstance(dialogue,list),"dialogue must be list")
    require(b["audio"] or not dialogue,"silent clip cannot have spoken dialogue")
    for line in dialogue:
        require(isinstance(line,dict),"dialogue item must be object")
        scalar(line.get("speaker"),"speaker");scalar(line.get("text"),"dialogue text")
        st,en=line.get("start"),line.get("end")
        require(type(st) is int and type(en) is int and 0<=st<en<=d,"dialogue outside duration")
    sounds=b.get("soundscape","");require(isinstance(sounds,str),"soundscape must be text")
    require(b["audio"] or not sounds.strip(),"silent clip cannot specify sound")
    constraints=b.get("constraints",[]);require(isinstance(constraints,list) and all(isinstance(x,str) and x.strip() for x in constraints),"invalid constraints")
    if p=="h3":
        prompt=scalar(b.get("h3_prompt"),"h3_prompt; prepare using h3-prompt-review.md")
        pic=nums[0] if mode=="reference" else len(frames)
        h3_check(prompt,H3_MODES[mode],d,pic,nums[1],nums[2])
        for line in dialogue:require(line["text"] in prompt,"approved dialogue absent from H3 prompt")
    else:
        entries=[f"{labels[i]}：{ids[i]['use']}" for i in ids]
        bindings="；".join(entries) if entries else "无外部参考素材"
        seq=[]
        for n,s in enumerate(shots,1):
            refs="；使用"+ "、".join(labels[i] for i in s.get("asset_ids",[])) if s.get("asset_ids") else ""
            seq.append(f"镜头{n}（{s['start']:02d}–{s['end']:02d}秒）：{s['action']}。机位与运镜：{s['camera']}{refs}。")
        voices=[f"{l['start']}–{l['end']}秒，{l['speaker']}说：“{l['text']}”" for l in dialogue]
        audio=("；".join(voices) if voices else "无对白")+"\n"+(sounds.strip().rstrip("。；")+"。" if sounds.strip() else "")+"不生成背景音乐。"
        if not b["audio"]:audio="无声画面，不生成音频。"
        preserve="；".join(constraints) if constraints else "保持身份、物品状态和真实可见信息，不擅自添加商品声明。"
        if p=="wan3":
            parts=[f"总体：{scene}。{style}。",f"参考：{bindings}。","\n".join(seq),f"声音：{audio}",f"连续性：{continuity}；结束时：{ending}。",f"限制：{preserve}。"]
        elif p=="seedance2":
            parts=[f"基础设定：{scene}。{style}。素材分工：{bindings}。",f"按时间顺序表现：\n"+"\n".join(seq),f"声音与说话人：{audio}",f"起始条件与衔接：{continuity}；最终画面：{ending}。保持：{preserve}。"]
        elif p.startswith("kling"):
            parts=[f"镜头目标：{scene}。",f"素材与保留范围：{bindings}。",f"角色表演与物理动作：\n"+"\n".join(seq),f"视觉连续性：{continuity}；末态：{ending}。",f"光影风格：{style}。",f"声音：{audio}",f"画面约束：{preserve}。"]
        elif p=="viduq3":
            parts=[f"主体与情境：{scene}。参考主体：{bindings}。","\n".join(seq),f"节奏、连续性与风格：{continuity}；{style}；{ending}。",f"对白及环境声：{audio}",f"保留要求：{preserve}。"]
        else:
            parts=[f"场景：{scene}。风格：{style}。",f"素材用途（以实际工具映射）：{bindings}。","\n".join(seq),f"起始与末态：{continuity}；{ending}。",f"声音：{audio}",f"限制：{preserve}。"]
        prompt="\n".join(parts)
    return {"schema":"alien.model_prompt_review/1","provider":provider,"model":model,"mode":mode,
            "profile":p,"profile_level":CATALOG["profiles"][p]["level"],"guide":CATALOG["profiles"][p]["guide"],
            "sources":CATALOG["profiles"][p]["sources"],"source_checked":CATALOG["checked"],
            "route_status":r["status"],"route_note":r.get("note",""),"draft_valid":True,
            "runtime_verified":False,"production_authorized":False,"brief_sha256":fingerprint(b),
            "catalog_sha256":fingerprint(CATALOG),"prompt_sha256":hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            "asset_labels":labels,"prompt":prompt,"warning":"Draft check only; review actual media, model schema, exact wording, costs and approval gates before generating."}

def check_card(brief,card,report):
    """Verify actual draft card against offline report; never authorize submission."""
    expected=review(brief)
    require(report==expected,"stale or modified review: route, asset roles or brief changed")
    require(isinstance(card,dict),"card must be object")
    for key in ("duration","ratio","resolution","audio"):
        require(card.get(key)==brief.get(key),"card differs from checked brief: "+key)
    require(card.get("prompt")==expected["prompt"],"card prompt changed; review again")
    media=card.get("media")
    require(isinstance(media,list) and all(isinstance(m,dict) for m in media),"card media list missing")
    require([m.get("type") for m in media]==[a["role"] for a in brief.get("assets",[])],"card media role/order differs")
    return {"card_matches_draft":True,"brief_sha256":expected["brief_sha256"],"prompt_sha256":expected["prompt_sha256"],
            "runtime_verified":False,"production_authorized":False,"warning":"Actual media identity and hash, provider schema, facts and authorization still require original production gates."}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief",type=Path,nargs="?")
    parser.add_argument("--list",action="store_true")
    parser.add_argument("--card",type=Path);parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    try:
        if args.list:result=CATALOG
        else:
            require(args.brief is not None,"brief required")
            brief=json.loads(args.brief.read_text(encoding="utf-8-sig"))
            require(bool(args.card)==bool(args.report),"--card and --report must be supplied together")
            if args.card:
                result=check_card(brief,json.loads(args.card.read_text(encoding="utf-8-sig")),json.loads(args.report.read_text(encoding="utf-8-sig")))
            else: result=review(brief)
        print(json.dumps(result,ensure_ascii=True,indent=2))
    except (OSError,ValueError,TypeError,KeyError) as e:
        parser.exit(1,"INVALID MODEL DRAFT: "+str(e)+"\n")
if __name__=="__main__":main()
