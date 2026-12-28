"""Offline material byte/order binding. Does not authenticate consent, likeness or media semantics."""
import hashlib, re
from pathlib import Path
from urllib.parse import urlparse
from narrative_gate import require, safe

ROLES={"alien","human","product","scene","tail","voice","other"}
SOURCES={"user","original","derived","real_tail"}
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for part in iter(lambda:f.read(1024*1024),b""): h.update(part)
    return h.hexdigest()
def check_media(root,card,row,shot):
    root=Path(root).resolve()
    items=card.get("media",[])
    refs=row.get("media_bindings")
    require(isinstance(items,list) and isinstance(refs,list) and len(items)==len(refs),"missing or incorrect media_bindings count")
    types=[m.get("type") for m in items]
    strict=any(t in ("first_frame","last_frame") for t in types)
    require(not strict or types.count("first_frame")==1 and types.count("last_frame")<=1 and all(t in ("first_frame","last_frame") for t in types),"first/last frame cannot mix with references")
    for idx,(m,b) in enumerate(zip(items,refs),1):
        require(isinstance(m,dict) and isinstance(b,dict) and b.get("type")==m.get("type"),f"media {idx}: order/type mismatch")
        require(isinstance(b.get("asset_id"),str) and b["asset_id"].strip() and b.get("role") in ROLES and b.get("source") in SOURCES,f"media {idx}: missing asset identity/source")
        require(isinstance(b.get("view"),str) and b["view"].strip() and isinstance(b.get("approval_ref"),str) and b["approval_ref"].strip(),f"media {idx}: missing view/scope approval record")
        if b["role"]=="product":
            require(shot.get("product_visible") is True,f"media {idx}: product ref absent from this shot's visibility plan")
        if "path" in m:
            require(b.get("path")==m["path"],f"media {idx}: order/path mismatch")
            p=safe(root,m["path"])
            require(sha(p)==b.get("sha256"),f"media {idx}: changed/unbound file bytes")
        elif "url" in m:
            require(m["type"]=="reference_audio" and urlparse(m["url"]).scheme in ("https","oss"),f"media {idx}: unsupported remote reference")
            require("url" not in b and b.get("url_sha256")==hashlib.sha256(m["url"].encode()).hexdigest(),f"media {idx}: remote audio binding mismatch or leaked URL")
        else:
            require(False,f"media {idx}: actual input missing")
        if b["source"] in ("derived","real_tail"):
            require(b.get("parent_path") and b.get("parent_sha256"),f"media {idx}: parent source missing")
            require(sha(safe(root,b["parent_path"]))==b["parent_sha256"],f"media {idx}: parent source changed")
    return {"bound_media_count":len(items),"media_bytes_checked":True,"human_approval_not_authenticated":True}
