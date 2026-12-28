"""No paid requests. All paths/roles/permissions are synthetic fixtures."""
from pathlib import Path
import tempfile, copy, hashlib
from asset_gate import check_media, sha
from narrative_gate import GateError
def reject(fn):
    try: fn()
    except (GateError,ValueError,OSError,KeyError,TypeError): return
    raise AssertionError("expected rejection")
def main():
    with tempfile.TemporaryDirectory() as t:
        r=Path(t); (r/"refs").mkdir()
        p=r/"refs"/"a.jpg"; p.write_bytes(b"synthetic first file")
        q=r/"refs"/"b.jpg"; q.write_bytes(b"synthetic second file")
        c={"media":[{"type":"reference_image","path":"refs/a.jpg"},{"type":"reference_image","path":"refs/b.jpg"}]}
        def row(path,role,view):
            return {"path":path,"type":"reference_image","asset_id":role+view,"sha256":sha(r/path),"role":role,"view":view,"source":"user","approval_ref":"synthetic fixture only"}
        b={"media_bindings":[row("refs/a.jpg","human","full"),row("refs/b.jpg","product","front")]}
        assert check_media(r,c,b,{"product_visible":True})["bound_media_count"]==2
        reject(lambda:check_media(r,c,b,{"product_visible":False}))
        a=copy.deepcopy(b); a["media_bindings"].reverse(); reject(lambda:check_media(r,c,a,{"product_visible":True}))
        p.write_bytes(b"file swapped in same path"); reject(lambda:check_media(r,c,b,{"product_visible":True}))
        p.write_bytes(b"synthetic first file")
        a=copy.deepcopy(b); a["media_bindings"][0]["approval_ref"]="";reject(lambda:check_media(r,c,a,{"product_visible":True}))
        a=copy.deepcopy(c);a["media"][0]["type"]="first_frame";reject(lambda:check_media(r,a,b,{"product_visible":True}))
        a=copy.deepcopy(b);a["media_bindings"][0].update(source="derived",parent_path="refs/b.jpg",parent_sha256=sha(q))
        assert check_media(r,c,a,{"product_visible":True})["bound_media_count"]==2
        q.write_bytes(b"changed parent");reject(lambda:check_media(r,c,a,{"product_visible":True}))
        # Only hash authorized URL; do not expose it in lock.
        u="https://example.invalid/audio.wav?synthetic=1"
        a={"media":[{"type":"reference_audio","url":u}]}; b={"media_bindings":[{"type":"reference_audio","asset_id":"voice1","role":"voice","view":"voice","source":"user","approval_ref":"fixture","url_sha256":hashlib.sha256(u.encode()).hexdigest()}]}
        assert check_media(r,a,b,{})["bound_media_count"]==1
        a["media"][0]["url"]+="x";reject(lambda:check_media(r,a,b,{}))
        assert check_media(r,{"media":[]},{"media_bindings":[]},{})["bound_media_count"]==0
        reject(lambda:check_media(r,{"media":[]},{},{}))
    print("PASS: asset order, same-path replacement, unapproved, premature product, mode collision, parent change, remote audio hash, missing lock; synthetic fixtures only.")
if __name__=="__main__":main()
