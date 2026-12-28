"""Synthetic fixtures: no real network or credentials."""
import copy,hashlib,json,tempfile,unittest,struct,zlib
from pathlib import Path
from unittest.mock import patch
import qlmai as q,provider_gateway as g
from narrative_test import make_fixture,save
from binding_test import make_bound_fixture,lock_card
from binding_gate import digest as file_hash
from wan import Guard,digest
CAT={"data":[{"id":"h3-video-prism","price":5},{"id":"h3-video-frames","price":5}]}
IDENT=hashlib.sha256(b"fixture").hexdigest()
MEDIA=b"\x00\x00\x00\x20ftyp"+b"fixture-result"*3
def png():
    def chunk(t,b):return struct.pack(">I",len(b))+t+b+struct.pack(">I",zlib.crc32(t+b)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",64,64,8,2,0,0,0))+chunk(b"IDAT",zlib.compress((b"\x00"+b"\x33"*192)*64))+chunk(b"IEND",b"")
class Mock:
    identity=IDENT
    def __init__(self):
        self.events=[];self.catalog=copy.deepcopy(CAT);self.wallet={"available":"1000","reserved":"0","status":"ACTIVE"};self.reuse=True;self.fail=False;self.charge="25";self.model="h3-video-prism"
    def api(self,method,path,body=None,idem=None):
        self.events.append(("api",method,path,body,idem))
        if path=="/models":return self.catalog
        if path=="/wallet":return self.wallet
        if path=="/uploads":return {"asset_id":"asset123","state":"READY" if self.reuse else "PENDING","reused":self.reuse,"upload":{"method":"PUT","url":"https://storage.example.invalid/upload","headers":{"Content-Type":"image/png"}}}
        if path=="/uploads/asset123/complete":return {"asset_id":"asset123","state":"READY"}
        if path=="/generations":
            if self.fail:raise OSError("simulated failure")
            self.model=body["model"];return {"id":"task123","model":self.model,"status":"queued"}
        if path=="/generations/task123":return {"id":"task123","model":self.model,"status":"succeeded","credits":{"held":"0","charged":self.charge},"outputs":[{"asset_id":"out123","mime_type":"video/mp4","byte_length":len(MEDIA),"download_url":"https://storage.example.invalid/get"}]}
        raise AssertionError(path)
    def put(self,url,headers,b):self.events.append(("put",url,headers,hashlib.sha256(b).hexdigest()))
    def download(self,url,out,size):self.events.append(("download",url,size));assert size==len(MEDIA);out.write_bytes(MEDIA)
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name).resolve();make_fixture(self.root,True)
        self.card="03_shots/G01-v001.json"
        self.c={"id":"G01","version":1,"duration":5,"resolution":"480P","ratio":"9:16","audio":True,"prompt_extend":False,"prompt":"Synthetic test prompt, not a real product.","media":[]}
        save(self.root/self.card,self.c);make_bound_fixture(self.root,self.card);self.t=Mock();self.catalog=digest(CAT)
    def tearDown(self):self.tmp.cleanup()
    def update(self,**kw):self.c.update(kw);save(self.root/self.card,self.c)
    def submit(self,model="h3-video-prism",**kw):
        a=q.prepare(self.root,self.card,model,self.catalog,"25","25","50",IDENT)[1]["approval_sha256"]
        args=dict(root=self.root,card=self.card,model=model,catalog=self.catalog,quote="25",approval=a,limit="25",cap="50",t=self.t,allow_upload=True,paid=True,key_limit_confirmed=True);args.update(kw);return q.submit(**args)
    def bind_image(self,role="reference_image"):
        p=self.root/"02_refs/fixture.png";p.parent.mkdir(exist_ok=True);p.write_bytes(png())
        self.update(media=[{"type":role,"path":"02_refs/fixture.png"}]);lock_card(self.root,self.card)
        x=self.root/"01_plan/execution_lock.json";lk=json.loads(x.read_text("utf8"));lk["cards"][0]["media_bindings"]=[{"type":role,"path":"02_refs/fixture.png","sha256":file_hash(p),"asset_id":"A01","role":"alien","view":"front","source":"original","approval_ref":"SYNTHETIC-FIXTURE-ONLY"}];save(x,lk);return p
    def test_registry_no_network(self):
        with patch.object(q,"transport_from_env",side_effect=AssertionError("network")):
            self.assertEqual(set(g.REGISTRY),{"workbuddy","wan","qlmai","manual","custom"})
            for k in ("workbuddy","wan","qlmai","manual"):self.assertTrue(g.prepare(self.root,k,self.card)["no_network"])
            with self.assertRaises(Guard):g.prepare(self.root,"custom",self.card)
            with self.assertRaises(Guard):g.prepare(self.root,"arbitrary",self.card)
    def test_prices(self):
        for res,cost in [("480P",25),("768P",40),("1080P",80)]:
            self.update(resolution=res);self.assertEqual(q.prepare(self.root,self.card)[1]["public_estimate_credits"],cost)
        self.update(duration=4,resolution="480P");self.assertEqual(q.prepare(self.root,self.card)[1]["public_estimate_credits"],20)
    def test_limits(self):
        self.update(duration=16,resolution="1080P")
        with self.assertRaises(Guard):q.prepare(self.root,self.card)
        self.update(duration=16,resolution="480P");self.assertEqual(q.prepare(self.root,self.card)[1]["public_estimate_credits"],80)
        with self.assertRaises(Guard):q.prepare(self.root,self.card,"h3-video-flex")
        self.update(duration=5)
        with self.assertRaises(Guard):q.prepare(self.root,self.card,"h3-video-frames")
        self.bind_image("first_frame");self.assertEqual(q.prepare(self.root,self.card,"h3-video-frames")[0]["mode"],"frames_to_video")
        with self.assertRaises(Guard):q.prepare(self.root,self.card,"h3-video-prism")
    def test_audio_and_remote_reject(self):
        self.update(audio=False)
        with self.assertRaises(Guard):q.prepare(self.root,self.card)
        self.update(audio=True,prompt_extend=True)
        with self.assertRaises(Guard):q.prepare(self.root,self.card)
        self.update(prompt_extend=False,media=[{"type":"reference_audio","url":"https://example.invalid/a.wav"}])
        with self.assertRaises(Guard):q.prepare(self.root,self.card)
    def test_inspect_read_only(self):
        r=q.inspect(self.t);self.assertEqual(r["catalog_sha256"],self.catalog);self.assertEqual([e[1:3] for e in self.t.events],[("GET","/models"),("GET","/wallet")])
    def test_approval_required(self):
        for kw in ({"paid":False},{"key_limit_confirmed":False},{"approval":"wrong"},{"limit":"24"}):
            with self.assertRaises(Guard):self.submit(**kw)
        self.assertEqual(self.t.events,[])
    def test_approval_binds_budget_and_key(self):
        for kw in ({"limit":"26"},{"cap":"51"}):
            with self.assertRaises(Guard):self.submit(**kw)
        self.t.identity="a"*64
        with self.assertRaises(Guard):self.submit()
        self.assertEqual(self.t.events,[])
    def test_upload_consent_and_stale_asset(self):
        p=self.bind_image()
        with self.assertRaises(Guard):self.submit(allow_upload=False)
        p.write_bytes(png()+b"changed")
        with self.assertRaises(ValueError):self.submit()
        self.assertEqual(self.t.events,[])
    def test_catalog_and_wallet(self):
        self.t.catalog["data"][0]["price"]=6
        with self.assertRaises(Guard):self.submit()
        self.assertEqual([e[2] for e in self.t.events],["/models"])
        self.t.catalog=copy.deepcopy(CAT);self.t.events.clear();self.t.wallet["available"]="1"
        with self.assertRaises(Guard):self.submit()
        self.assertEqual([e[2] for e in self.t.events],["/models","/wallet"])
    def test_native_submit_fetch_dedup(self):
        s=self.submit();self.assertEqual(s["status"],"queued");e=self.t.events[-1]
        self.assertEqual(e[3]["parameters"],{"duration":5,"resolution":"480p","aspect_ratio":"9:16"});self.assertTrue(e[4].startswith("alien-"))
        r=q.fetch(self.root,s["job"],self.t);self.assertEqual(r["charged_credits"],"25");self.assertEqual((self.root/r["file"]).read_bytes(),MEDIA)
        q.fetch(self.root,s["job"],self.t);self.assertEqual(sum(e[0]=="download" for e in self.t.events),1)
        with self.assertRaises(Guard):self.submit()
        self.assertEqual(sum(e[0]=="api" and e[2]=="/generations" for e in self.t.events),1)
    def test_reuse_reference(self):
        self.bind_image();self.submit();self.assertEqual(self.t.events[-1][3]["inputs"],[{"asset_id":"asset123","role":"reference_image"}]);self.assertFalse(any(e[0]=="put" for e in self.t.events))
    def test_new_upload_ready(self):
        self.bind_image("first_frame");self.t.reuse=False;self.submit("h3-video-frames")
        self.assertTrue(any(e[0]=="put" for e in self.t.events));self.assertTrue(any(e[0]=="api" and e[2]=="/uploads/asset123/complete" for e in self.t.events))
        self.assertEqual(self.t.events[-1][3]["mode"],"frames_to_video")
    def test_uncertain_no_repeat(self):
        self.t.fail=True
        with self.assertRaises(Guard):self.submit()
        self.assertEqual(json.loads((self.root/"jobs/G01-v001.json").read_text("utf8"))["status"],"SUBMISSION_UNCERTAIN")
        with self.assertRaises(Guard):self.submit()
        self.assertEqual(sum(e[0]=="api" and e[2]=="/generations" for e in self.t.events),1)
    def test_ledger(self):
        l=q.Ledger(self.root);l.reserve("a","25","50",IDENT)
        with self.assertRaises(Guard):l.reserve("b","26","50",IDENT)
        l.settle("a","0","failed",IDENT);l.reserve("b","30","50",IDENT)
        with self.assertRaises(Guard):l.reserve("c","21","50",IDENT)
        with self.assertRaises(Guard):l.settle("b","31","succeeded",IDENT)
        with self.assertRaises(Guard):l.reserve("c","1","50",IDENT)
    def test_cross_provider_collision(self):
        p=self.root/"jobs";p.mkdir();(p/"G01-v001.json").write_text('{"provider":"wan"}',encoding="utf8")
        with self.assertRaises(Guard):self.submit()
        self.assertFalse(any(e[0]=="api" and e[2]=="/generations" for e in self.t.events))
    def test_storage_boundary(self):
        t=q.HttpTransport("synthetic-key-not-real",["storage.example.invalid","localhost","test.internal"])
        self.assertEqual(t.storage_url("https://storage.example.invalid/file"),"https://storage.example.invalid/file")
        for url in ("https://evil.invalid/a","http://storage.example.invalid/a","https://127.0.0.1/a","https://storage.example.invalid:123/file","https://user@storage.example.invalid/a","https://localhost/a","https://test.internal/a"):
            with self.assertRaises(Guard):t.storage_url(url)
        with self.assertRaises(Guard):t.put("https://storage.example.invalid/a",{"Authorization":"Bearer synthetic-key-not-real"},b"test")
    def test_unknown_charge(self):
        s=self.submit();self.t.charge=None;q.fetch(self.root,s["job"],self.t)
        with self.assertRaises(Guard):q.Ledger(self.root).reserve("second","26","50",IDENT)
    def test_wrong_task(self):
        s=self.submit();self.t.model="h3-video-flex"
        with self.assertRaises(Guard):q.fetch(self.root,s["job"],self.t)
        self.assertFalse(any(e[0]=="download" for e in self.t.events))
if __name__=="__main__":unittest.main(verbosity=2)
