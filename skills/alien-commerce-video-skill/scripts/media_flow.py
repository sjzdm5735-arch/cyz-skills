"""Deterministic offline validation, frame extraction and approved-only assembly."""
import argparse, json, hashlib, os, re, subprocess, sys, shutil
from pathlib import Path
from wan import Guard, must, inside, read_json, write_json
def hashfile(p): 
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def tool(kind):
    return os.environ.get("ALIEN_"+kind.upper()) or shutil.which(kind) or (_ for _ in ()).throw(Guard(kind+" missing; install separately"))
def run(args,timeout=180):
    r=subprocess.run(args,capture_output=True,timeout=timeout)
    must(r.returncode==0,"media tool failed; inspect source/format")
    return r.stdout.decode("utf-8",errors="replace"),r.stderr.decode("utf-8",errors="replace")
def validate(root,plan):
    x=read_json(inside(root,plan))
    if x.get("schema_version")==2 or x.get("story_gate_required") is True:
        from binding_gate import plan_check,GateError
        try:return plan_check(root,x)
        except (GateError,OSError,ValueError,TypeError,KeyError) as e:raise Guard(str(e)) from e
    must(x.get("ratio","9:16") in ("9:16","16:9"),"unsupported plan ratio")
    shots=x["shots"];must(isinstance(shots,list) and 1<=len(shots)<=99,"invalid shots")
    limits=x.get("segment_limits",{"min":2,"max":30})
    must(isinstance(limits,dict) and type(limits.get("min")) is int and type(limits.get("max")) is int and 2<=limits["min"]<=limits["max"]<=30,"invalid segment limits")
    t=0;seen=[]
    for i,s in enumerate(shots,1):
        must(s["id"]==f"G{i:02}" and type(s["start"]) is int and s["start"]==t and type(s["end"]) is int and limits["min"]<=s["end"]-t<=limits["max"],"gap, overlap, duration or id invalid")
        must(("stage" in s) != ("stages" in s),"specify exactly one stage or stages")
        stages=s["stages"] if "stages" in s else [s["stage"]]
        must(isinstance(stages,list) and bool(stages) and all(k in [f"S{j}" for j in range(1,9)] for k in stages),"stage invalid")
        ids=[int(k[1:]) for k in stages]
        must(all(b==a+1 for a,b in zip(ids,ids[1:])) and (not seen or ids[0] in (seen[-1],seen[-1]+1)),"stage order or adjacency invalid")
        must(all(isinstance(s[k],str) and s[k].strip() for k in ("scene","action","dialogue","end_state")),"shot detail missing")
        must(isinstance(s["evidence"],list) and all(isinstance(e,str) and e.strip() for e in s["evidence"]) and s["truth"] in ("fiction","illustration","real","pending"),"evidence/truth missing")
        seen.extend(ids);t=s["end"]
    must(type(x["duration"]) is int and t==x["duration"] and set(seen)==set(range(1,9)),"duration or story coverage mismatch")
    return x
def release_gate(x):
    for s in x["shots"]:
        must(s["truth"]!="pending",f"{s['id']} pending: resolve materials/evidence before final assembly")
        must(s["truth"] not in ("real","illustration") or bool(s["evidence"]),f"{s['id']} missing evidence for real/illustration")
def probe(p):
    s,_=run([tool("ffprobe"),"-v","error","-show_streams","-show_format","-of","json",str(p)])
    d=json.loads(s);v=next((x for x in d["streams"] if x["codec_type"]=="video"),None)
    must(v is not None,"missing video")
    a=next((x for x in d["streams"] if x["codec_type"]=="audio"),None)
    return {"duration":float(d["format"]["duration"]),"video_duration":float(v.get("duration",d["format"]["duration"])),"width":v["width"],"height":v["height"],"fps":v["avg_frame_rate"],"frames":int(v["nb_frames"]) if str(v.get("nb_frames","")).isdigit() else None,"audio":a is not None,"audio_duration":float(a.get("duration",d["format"]["duration"])) if a else None}
def qc(root,clip,out,duration,ratio="9:16",action_times=None):
    import math
    p=inside(root,clip); d=inside(root,out,False);must(not d.exists(),"QC dir already exists; preserve prior attempt")
    info=probe(p);must(info["duration"]>0,"invalid duration")
    must(ratio in ("9:16","16:9"),"unsupported QC ratio")
    action_times=[] if action_times is None else action_times
    must(isinstance(action_times,list) and len(action_times)<=30 and all(isinstance(t,(int,float)) and not isinstance(t,bool) and math.isfinite(t) and 0<=t<info["video_duration"] for t in action_times),"invalid key action time")
    d.mkdir(parents=True)
    info["sha256"]=hashfile(p);info["clip"]=clip
    # Checks for candidate risks; human review mandatory even if no flags.
    ff=tool("ffmpeg")
    args=[ff,"-hide_banner","-i",str(p),"-vf","blackdetect=d=0.2:pix_th=0.10,freezedetect=n=-60dB:d=1.5"]
    if info["audio"]:args+=["-af","silencedetect=n=-50dB:d=1.5"]
    _,err=run(args+["-f","null","-"])
    info["risk_flags"]=[l.strip() for l in err.splitlines() if any(k in l for k in ("black_start","freeze_start","silence_start"))]
    for k,frac in (("first",0),("25",.25),("mid",.5),("75",.75)):
        run([ff,"-v","error","-ss",str(info["video_duration"]*frac),"-i",str(p),"-map","0:v:0","-frames:v","1","-n",str(d/(k+".png"))])
    info["action_frames"]=[]
    for i,t in enumerate(action_times,1):
        name=f"action-{i:02}.png"
        run([ff,"-v","error","-ss",str(t),"-i",str(p),"-map","0:v:0","-frames:v","1","-n",str(d/name)])
        must((d/name).is_file(),"key action frame unavailable")
        info["action_frames"].append({"time_seconds":t,"file":name})
    # Reverse at most the last second of decoded frames, take first of reverse = actual final frame.
    run([ff,"-v","error","-sseof","-1","-i",str(p),"-map","0:v:0","-an","-vf","reverse","-frames:v","1","-n",str(d/"tail.png")])
    must((d/"tail.png").is_file(),"tail extraction failed")
    info["ratio"]=ratio; target=9/16 if ratio=="9:16" else 16/9
    info["technical_pass"]=(abs(info["duration"]-duration)<=.25 and info["audio"] and abs(info["width"]/info["height"]-target)<target*.02)
    info["human_review_required"]=True
    write_json(d/"report.json",info)
    return info
def assemble(root,plan,manifest,out):
    x=validate(root,plan);release_gate(x)
    if x.get("story_gate_required") is True:
        from narrative_gate import check as story_check, GateError
        try: story_check(root,"production")
        except (GateError,OSError,ValueError,TypeError,KeyError) as e: raise Guard("story preflight: "+str(e)) from e
    ratio=x.get("ratio","9:16");target=9/16 if ratio=="9:16" else 16/9
    m=read_json(inside(root,manifest));clips=m["clips"];must(len(clips)==len(x["shots"]),"missing clips")
    args=[tool("ffmpeg"),"-v","error","-n"];filters=[];infos=[]
    if x.get("schema_version")==2:
        from binding_gate import check_card,GateError,digest
        must(m.get("plan_sha256")==digest(inside(root,plan)),"manifest is not bound to reviewed plan")
    for i,(shot,c) in enumerate(zip(x["shots"],clips)):
        must(c["id"]==shot["id"] and c["approved"] is True and c["visual_audio_review"]=="pass" and type(c["version"])is int,"unapproved or wrong clip")
        if x.get("schema_version")==2:
            try: verified=check_card(root,c.get("approved_card"))
            except (GateError,OSError,ValueError,TypeError,KeyError) as e:raise Guard("clip/card preflight: "+str(e)) from e
            must(c.get("card_sha256")==verified["card_sha256"] and Path(c["approved_card"]).name==f"{c['id']}-v{c['version']:03}.json","manifest card version mismatch")
        p=inside(root,c["file"]);r=read_json(inside(root,c["qc"]));info=probe(p)
        must(p.name==f"{c['id']}-v{c['version']:03}.mp4" and r.get("clip")==c["file"],"clip identity/QC path mismatch")
        must(hashfile(p)==c["sha256"]==r["sha256"] and r["technical_pass"] is True,"hash/QC mismatch")
        must(abs(info["duration"]-(shot["end"]-shot["start"]))<=.25 and info["audio"],"invalid media duration/audio")
        must(r.get("ratio","9:16")==ratio and abs(info["width"]/info["height"]-target)<target*.035,"unexpected aspect ratio or QC mismatch")
        args+=["-i",str(p)];infos.append(info)
    # Normalize dimensions with fit/pad only; preserve common 24fps from actual WorkBuddy.
    import math
    from fractions import Fraction
    if ratio=="9:16":
        height=math.ceil(max(v["height"] for v in infos)/32)*32;width=height*9//16
    else:
        width=math.ceil(max(v["width"] for v in infos)/32)*32;height=width*9//16
    rates=[Fraction(v["fps"]) for v in infos];fps=24 if all(v==24 for v in rates) else 30
    for i,info in enumerate(infos):
        frames=info["frames"] if rates[i]==fps and info["frames"] else round(info["video_duration"]*fps)
        must(frames>0,"no video frames");samples=round(frames*48000/fps)
        filters.extend([f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},tpad=stop_mode=clone:stop_duration=1,trim=end_frame={frames},setpts=PTS-STARTPTS,format=yuv420p[v{i}]",f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=end_sample={samples},asetpts=PTS-STARTPTS[a{i}]"])
    n=len(clips);filters.append("".join(f"[v{i}][a{i}]" for i in range(n))+f"concat=n={n}:v=1:a=1[V][A]")
    dst=inside(root,out,False);must(not dst.exists() and dst.suffix.lower()==".mp4","output exists or unsupported")
    dst.parent.mkdir(parents=True,exist_ok=True)
    run(args+["-filter_complex",";".join(filters),"-map","[V]","-map","[A]","-c:v","libx264","-preset","fast","-crf","19","-c:a","aac","-b:a","192k","-movflags","+faststart",str(dst)],timeout=900)
    result=probe(dst);result["sha256"]=hashfile(dst);result["ratio"]=ratio
    must(abs(result["duration"]-x["duration"])<=max(.75,n*.1),"assembled runtime mismatch")
    result["human_review_required"]=True
    write_json(dst.with_suffix(".qc.json"),result);return result
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="cmd",required=True)
    for n in ("validate","qc","assemble"):
        q=sp.add_parser(n);q.add_argument("--project",required=True)
        if n in ("validate","assemble"):q.add_argument("--plan",required=True)
        if n=="assemble":q.add_argument("--manifest",required=True);q.add_argument("--out",required=True)
        if n=="qc":q.add_argument("--clip",required=True);q.add_argument("--out",required=True);q.add_argument("--duration",required=True,type=float);q.add_argument("--ratio",choices=["9:16","16:9"],default="9:16");q.add_argument("--action-time",action="append",type=float,default=[])
    a=p.parse_args()
    try:
        root=Path(a.project).resolve();must(root.is_dir(),"project missing")
        if a.cmd=="validate":x=validate(root,a.plan);r={"validated_shots":len(x["shots"]),"duration":x["duration"]}
        elif a.cmd=="qc":r=qc(root,a.clip,a.out,a.duration,a.ratio,a.action_time)
        else:r=assemble(root,a.plan,a.manifest,a.out)
        print(json.dumps(r,ensure_ascii=False,indent=2))
    except (Guard,OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as e:
        print("STOP:",str(e) if isinstance(e,Guard) else type(e).__name__,file=sys.stderr);sys.exit(2)
if __name__=="__main__":main()
