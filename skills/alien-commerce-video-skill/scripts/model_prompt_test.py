"""Synthetic same-shot tests; no API calls or real generation."""
import copy,json,pathlib,subprocess,sys,tempfile
from model_prompt import review,route,CATALOG,check_card
root=pathlib.Path(__file__).resolve().parents[1]
fixtures={p.stem:json.loads(p.read_text(encoding="utf-8")) for p in (root/"examples/model-rules").glob("*.json")}
assert len(fixtures)==7
out={k:review(v) for k,v in fixtures.items()}
for v in out.values():
    assert v["draft_valid"] and not v["runtime_verified"] and not v["production_authorized"]
    assert "先别猜，看看温度。" in v["prompt"]
    assert len(v["brief_sha256"])==len(v["prompt_sha256"])==64
assert out["same-shot-wan"]["profile"]=="wan3"
assert out["same-shot-wan-reference"]["asset_labels"]=={"A01":"图1","A02":"图2"}
assert out["same-shot-seedance"]["asset_labels"]=={"A01":"图片1","A02":"图片2"}
assert out["same-shot-kling"]["asset_labels"]=={"A01":"@image_1","A02":"@image_2"}
assert out["same-shot-vidu"]["asset_labels"]=={"A01":"[@subject_1]","A02":"[@subject_2]"}
assert out["same-shot-happywan"]["profile"]=="generic"
assert out["same-shot-h3"]["profile"]=="h3"
assert len({o["brief_sha256"] for o in out.values()})==7
assert len({o["prompt_sha256"] for o in out.values()})==7
assert out["same-shot-seedance"]["route_status"]=="manual_or_adapter_needed"
assert out["same-shot-wan"]["route_status"]=="existing_adapter_offline"

# Known routes resolve only exact IDs, all sources and guide paths exist.
seen=set()
for r in CATALOG["routes"]:
    assert (root/CATALOG["profiles"][r["profile"]]["guide"]).is_file()
    for model in r["models"]:
        key=(r["provider"],model)
        assert key not in seen and route(*key)==r
        seen.add(key)
for provider,model in [("custom","wan3.0-video"),("workbuddy","wan3.0-video"),("wan","custom-model-happywan"),("other","minimax-h3")]:
    assert route(provider,model)["profile"]=="generic"
base=fixtures["same-shot-wan"]
unknown=copy.deepcopy(base);unknown["provider"]="custom"
assert review(unknown)["route_status"]=="unknown_route_draft_only"
assert review(unknown)["brief_sha256"]!=out["same-shot-wan"]["brief_sha256"]
# Valid route transitions change hash not production approval.
k45=copy.deepcopy(fixtures["same-shot-kling"]);k45["model"]="kling-4.5-preview"
assert review(k45)["profile"]=="kling45"
wb=copy.deepcopy(fixtures["same-shot-kling"]);wb.update(provider="workbuddy",model="kling-video-v4")
assert review(wb)["route_status"]=="runtime_schema_required"
assert review(wb)["asset_labels"]=={"A01":"图片1","A02":"图片2"}
neg=[]
def changed(key,updates):
    b=copy.deepcopy(fixtures[key]);b.update(updates);neg.append(b)
changed("same-shot-wan",{"duration":31})
changed("same-shot-wan",{"resolution":"4K"})
changed("same-shot-wan",{"mode":"text"})
changed("same-shot-wan",{"mode":"last"})
changed("same-shot-wan",{"assets":base["assets"]+[{"id":"AU","role":"reference_audio","use":"voice","seconds":3}]})
changed("same-shot-wan",{"assets":[{"id":"V01","role":"reference_video","use":"motion","seconds":5}],"mode":"reference"})
changed("same-shot-wan",{"shots":[{"start":1,"end":5,"action":"move","camera":"fixed","asset_ids":["F01"]}]})
changed("same-shot-wan",{"shots":[{"start":0,"end":5,"action":"move","camera":"fixed","asset_ids":["Z99"]}]})
changed("same-shot-wan",{"shots":[{"start":0,"end":4,"action":"move","camera":"fixed"}]})
changed("same-shot-wan",{"dialogue":[{"speaker":"alien","text":"hello","start":1,"end":6}]})
changed("same-shot-wan",{"audio":False})
changed("same-shot-seedance",{"duration":3})
changed("same-shot-seedance",{"mode":"first_last"})
changed("same-shot-seedance",{"assets":[{"id":"V1","role":"reference_video","use":"motion","seconds":8},{"id":"V2","role":"reference_video","use":"motion","seconds":8}]})
changed("same-shot-seedance",{"assets":[{"id":"V","role":"reference_video","use":"motion","seconds":16}]})
changed("same-shot-kling",{"assets":[{"id":"D","role":"reference_image","use":"face"},{"id":"D","role":"reference_image","use":"product"}]})
changed("same-shot-vidu",{"assets":[{"id":"R","role":"reference_audio","use":"voice","seconds":5}]})
changed("same-shot-h3",{"h3_prompt":fixtures["same-shot-h3"]["h3_prompt"].replace("先别猜，看看温度。","changed")})
changed("same-shot-h3",{"duration":16})
changed("same-shot-h3",{"mode":"last","assets":[{"id":"F01","role":"last_frame","use":"end"}]})
changed("same-shot-h3",{"provider":"qlmai","model":"h3-video-prism"}) # strict frames incompatible
changed("same-shot-happywan",{"mode":"first_last","assets":[{"id":"F01","role":"last_frame","use":"end"},{"id":"F02","role":"first_frame","use":"start"}]})
for b in neg:
    try:review(b)
    except ValueError:pass
    else:raise AssertionError("expected rejection "+repr(b))
# Actual card matching checks that changed prompts/routes and role order do not reuse stale reviews.
report=out["same-shot-wan"]
card={k:base[k] for k in ("duration","ratio","resolution","audio")}
card.update(prompt=report["prompt"],media=[{"type":"first_frame","path":"02_refs/fake.jpg"}])
assert check_card(base,card,report)["card_matches_draft"]
stale_cases=[(base,dict(card,prompt=card["prompt"]+" changed"),report),
             (base,dict(card,resolution="480P"),report),
             (base,dict(card,media=[{"type":"last_frame"}]),report),
             (unknown,card,report)]
for b,c,o in stale_cases:
    try: check_card(b,c,o)
    except ValueError:pass
    else:raise AssertionError("expected stale report rejection")
# User-facing CLI is exercised, not just functions.
r=subprocess.run([sys.executable,"-B",str(root/"scripts/model_prompt.py"),str(root/"examples/model-rules/same-shot-wan.json")],capture_output=True,text=True,check=True)
assert json.loads(r.stdout)==out["same-shot-wan"]
with tempfile.TemporaryDirectory() as tmp:
    folder=pathlib.Path(tmp); cp=folder/"card.json"; rp=folder/"report.json"
    cp.write_text(json.dumps(card),encoding="utf-8");rp.write_text(json.dumps(report),encoding="utf-8")
    result=subprocess.run([sys.executable,"-B",str(root/"scripts/model_prompt.py"),str(root/"examples/model-rules/same-shot-wan.json"),"--card",str(cp),"--report",str(rp)],capture_output=True,text=True,check=True)
    assert json.loads(result.stdout)["card_matches_draft"]
    cp.write_text(json.dumps(dict(card,prompt="changed")),encoding="utf-8")
    bad=subprocess.run([sys.executable,"-B",str(root/"scripts/model_prompt.py"),str(root/"examples/model-rules/same-shot-wan.json"),"--card",str(cp),"--report",str(rp)],capture_output=True,text=True)
    assert bad.returncode!=0
print("PASS: 7 same-shot routes, 3 route transition cases, "+str(len(seen))+" exact IDs, "+str(len(neg))+" rejected input cases, 4 stale card rejections, CLI; no network")
