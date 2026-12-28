"""Offline H3 draft structural check; never sends prompts or approves generation."""
import argparse,re,math,json
from pathlib import Path
BASE=["integrated_multimodal_description","overall_soundscape","non_diegetic_music"]
REF=["subject_definitions","summary","retention_analysis","detailed_description","overall_soundscape","non_diegetic_music"]
def check(prompt,mode,duration,pictures=0,videos=0,audios=0):
    def require(ok,msg):
        if not ok: raise ValueError(msg)
    require(mode in ("T2VA","I2VA","FL2VA","L2VA","Ref2VA"),"invalid H3 mode")
    require(isinstance(duration,(int,float)) and math.isfinite(duration) and 4<=duration<=15,"outside official 4-15s range")
    require(all(type(v) is int and v>=0 for v in (pictures,videos,audios)),"invalid reference counts")
    if mode=="Ref2VA":
        require(1<=pictures+videos+audios<=12 and pictures<=9 and videos<=3 and audios<=3,"Ref2VA counts")
    else:
        require(pictures=={"T2VA":0,"I2VA":1,"FL2VA":2,"L2VA":1}[mode] and videos==audios==0,"frame mode counts")
    prompt=prompt.strip()
    names=REF if mode=="Ref2VA" else BASE
    hits=list(re.finditer(r"(?m)^([a-z_]+):[ \t]*",prompt))
    require([m.group(1) for m in hits]==names,"incorrect field order")
    fields={m.group(1):prompt[m.end():hits[i+1].start() if i+1<len(hits) else len(prompt)].strip() for i,m in enumerate(hits)}
    require(all(fields.values()),"empty field")
    prefix=prompt[:hits[0].start()].strip()
    if mode in ("T2VA","Ref2VA"):
        require(not prefix,"unexpected prefix")
    else:
        require(re.search(r"(?i)picture\s+1\b",prefix) and ("0.00" in prefix if mode in ("I2VA","FL2VA") else True),"missing frame alignment")
        if mode in ("FL2VA","L2VA"):
            require(re.search(r"(?<![\d.])"+re.escape(f"{duration:.2f}")+r"(?!\d)",prefix),"missing last-frame time")
        if mode=="FL2VA": require(re.search(r"(?i)picture\s+2\b",prefix),"missing second frame")
    body=fields["detailed_description" if mode=="Ref2VA" else BASE[0]]
    cuts=list(re.finditer(r"\[Shot (\d+)\](?:\s+At (\d+):(\d{2})\.(\d{3}))?",body))
    require(cuts and [int(m[1]) for m in cuts]==list(range(1,len(cuts)+1)) and cuts[0][2] is None,"shot order or first timestamp")
    prev=0
    for m in cuts[1:]:
        require(m[2] is not None and int(m[3])<60,"missing/invalid cut timestamp")
        t=int(m[2])*60+int(m[3])+int(m[4])/1000
        require(prev<t<duration,"cut times outside duration or nonascending");prev=t
    require(len(re.findall(r"<d>",prompt))==len(re.findall(r"</d>",prompt))==len(re.findall(r"<d>\[[^\]]+\]\s*[^<>]+(?:<(?:scenetrans|cutoff)>[^<>]*)*</d>",prompt)),"dialogue tags")
    for kind,n in (("Picture",pictures),("Video",videos),("Audio",audios)):
        for ref in re.findall(r"<"+kind+r" (\d+)>",prompt):
            require(1<=int(ref)<=n,"unbound "+kind)
    if mode=="Ref2VA":
        defs=fields["subject_definitions"]
        for subject in re.findall(r"<Subject (\d+)>",prompt):
            require("<Subject "+subject+">" in defs,"undefined subject")
    return {"mode":mode,"duration":duration,"shots":len(cuts),"structure_valid":True,"production_authorized":False}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("prompt",type=Path);p.add_argument("--mode",required=True);p.add_argument("--duration",required=True,type=float)
    for n in ("pictures","videos","audios"):p.add_argument("--"+n,type=int,default=0)
    a=p.parse_args()
    try: print(json.dumps(check(a.prompt.read_text(encoding="utf-8-sig"),a.mode,a.duration,a.pictures,a.videos,a.audios)))
    except (ValueError,OSError) as e:p.exit(1,"INVALID H3 DRAFT: "+str(e)+"\n")
