"""Custom API offline tests: all providers, responses and transfers are mocks."""
import unittest,tempfile,json,copy,hashlib,socket,sys
from pathlib import Path
from unittest.mock import patch
from narrative_test import make_fixture,save
from binding_test import make_bound_fixture,lock_card
from binding_gate import digest as file_hash
from provider_test import png
import custom_provider as c,provider_gateway as g
from wan import Guard,digest
EX=Path(__file__).resolve().parent.parent/"examples"
CAT={"data":[{"id":"example-video-model"}]}
IDENT=hashlib.sha256(b"custom-fixture-account").hexdigest()
VIDEO=b"\x00\x00\x00\x20ftyp"+b"fixture-only"*3
class Mock:
    def __init__(self,p):
        self.base=p["base_url"];self.currency=p["currency"];self.identity=IDENT
        self.events=[];self.protocol=p["protocol"];self.catalog=copy.deepcopy(CAT);self.fail=False;self.wrong_id=False
    def api(self,method,path,body=None,idem=None,multipart=None):
        self.events.append(("api",method,path,body,idem,multipart))
        if path=="/models":return self.catalog
        create=method=="POST"
        if create and self.fail:raise OSError("mock network error")
        tid="task124" if self.wrong_id else "task123"
        if self.protocol=="openai-video":return {"id":"task123","status":"queued"} if create else {"id":tid,"status":"completed"}
        if self.protocol=="h3-video":return {"task_id":"task123"} if create else {"task":{"id":tid,"status":"succeeded","content":{"url":"https://storage.example.invalid/video"}}}
        return {"job":{"id":"task123","state":"queued"}} if create else {"job":{"id":tid,"state":"done","output":{"url":"https://storage.example.invalid/video"}}}
    def download(self,out,path=None,url=None):
        self.events.append(("download",path,url));out.write_bytes(VIDEO)
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name).resolve()
        make_fixture(self.root,True);self.card="03_shots/G01-v001.json";self.profile="provider.json"
        self.card_obj={"id":"G01","version":1,"duration":5,"resolution":"480P","ratio":"9:16","audio":True,"prompt_extend":False,"prompt":"Synthetic test prompt, not a real product.","media":[]}
        save(self.root/self.card,self.card_obj);make_bound_fixture(self.root,self.card)
        self.use("openai")
    def tearDown(self):self.tmp.cleanup()
    def use(self,kind):
        self.p=json.loads((EX/f"custom-{kind}.example.json").read_text("utf8"));save(self.root/self.profile,self.p);self.t=Mock(self.p);self.catalog=digest(CAT) if self.p.get("models_path") else None
    def update_profile(self,**kw):self.p.update(kw);save(self.root/self.profile,self.p)
    def update_card(self,**kw):self.card_obj.update(kw);save(self.root/self.card,self.card_obj)
    def approval(self):return c.prepare(self.root,self.profile,self.card,"0.25","0.30","1.00",IDENT,self.catalog)[2]["approval_sha256"]
    def submit(self,**kw):
        args=dict(root=self.root,profile=self.profile,card=self.card,quote="0.25",limit="0.30",cap="1.00",approval=self.approval(),t=self.t,paid=True,confirm_limit=True,upload=True,catalog=self.catalog);args.update(kw);return c.submit(**args)
    def bind_image(self):
        p=self.root/"02_refs/fixture.png";p.parent.mkdir(exist_ok=True);p.write_bytes(png())
        self.update_card(media=[{"type":"reference_image","path":"02_refs/fixture.png"}]);lock_card(self.root,self.card)
        x=self.root/"01_plan/execution_lock.json";lk=json.loads(x.read_text("utf8"));lk["cards"][0]["media_bindings"]=[{"type":"reference_image","path":"02_refs/fixture.png","sha256":file_hash(p),"asset_id":"A01","role":"alien","view":"front","source":"original","approval_ref":"SYNTHETIC-FIXTURE-ONLY"}];save(x,lk);return p
    def test_five_channels_and_offline_prepare(self):
        self.assertIn("custom",g.REGISTRY)
        with patch.object(c,"transport",side_effect=AssertionError("should not use key or network")):
            p,body,s,b=c.prepare(self.root,self.profile,self.card)
            self.assertTrue(s["no_network"]);self.assertEqual(body["size"],"480x864");self.assertEqual(body["seconds"],"5");self.assertEqual(b,[])
    def test_three_protocol_shapes(self):
        self.use("h3");_,body,s,_=c.prepare(self.root,self.profile,self.card);self.assertEqual(body["content"][0]["type"],"text");self.assertEqual(body["ratio"],"9:16")
        self.use("json");_,body,s,_=c.prepare(self.root,self.profile,self.card);self.assertEqual(body["duration"],5);self.assertEqual(body["inputs"],[])
    def test_profile_rejects_arbitrary_key_or_unsafe_base(self):
        for url in ("http://example.invalid","https://127.0.0.1/v1","https://localhost/v1","https://user:pass@example.invalid/v1","https://example.invalid/v1?key=x","https://example.invalid/v1/../admin"):
            self.update_profile(base_url=url)
            with self.assertRaises(Guard):c.load_profile(self.root,self.profile)
        self.use("openai");self.update_profile(api_key="fake")
        with self.assertRaises(Guard):c.load_profile(self.root,self.profile)
    def test_bad_custom_mapping(self):
        self.use("json");self.p["custom"]["create_path"]="https://external.invalid/create";save(self.root/self.profile,self.p)
        with self.assertRaises(Guard):c.load_profile(self.root,self.profile)
        self.use("json");self.p["custom"]["body"]["Authorization"]="fake";save(self.root/self.profile,self.p)
        with self.assertRaises(Guard):c.load_profile(self.root,self.profile)
    def test_dns_private_rejected(self):
        with patch.object(socket,"getaddrinfo",return_value=[(0,0,0,"",("192.168.1.2",443))]):
            with self.assertRaises(Guard):c.public_dns("api.example.invalid")
    def test_dedicated_key_base(self):
        p=c.load_profile(self.root,self.profile)
        with self.assertRaises(Guard):c.Transport(p,"fixture-key-only","https://other.invalid/v1")
        t=c.Transport(p,"fixture-key-only",p["base_url"],["storage.example.invalid"])
        self.assertEqual(t.storage_url("https://storage.example.invalid/a"),"https://storage.example.invalid/a")
        for x in ("http://storage.example.invalid/a","https://evil.invalid/a","https://127.0.0.1/a"):
            with self.assertRaises(Guard):t.storage_url(x)
    def test_inspect(self):
        r=c.inspect(self.p,self.t);self.assertEqual(r["catalog_sha256"],self.catalog);self.assertEqual(len(self.t.events),1)
        self.use("h3");r=c.inspect(self.p,self.t);self.assertTrue(r["no_network"]);self.assertEqual(self.t.events,[])
    def test_incompatible_media_refused(self):
        self.use("h3");self.bind_image()
        with self.assertRaises(Guard):c.prepare(self.root,self.profile,self.card)
    def test_custom_inline_mapping_and_summary_redacted(self):
        self.use("json");self.bind_image();_,body,s,b=c.prepare(self.root,self.profile,self.card)
        self.assertEqual(body["inputs"][0]["kind"],"reference_image");self.assertTrue(body["inputs"][0]["image"].startswith("data:image/png;base64,"))
        self.assertNotIn("base64",json.dumps(s));self.assertEqual(len(s["media_scope"]),1)
    def test_authorization_and_cap_bound(self):
        for kw in ({"paid":False},{"confirm_limit":False},{"limit":"0.31"},{"cap":"1.01"},{"approval":"wrong"}):
            with self.assertRaises(Guard):self.submit(**kw)
        self.t.identity="b"*64
        with self.assertRaises(Guard):self.submit()
        self.assertEqual(self.t.events,[])
    def test_catalog_stale(self):
        self.t.catalog["data"][0]["id"]="wrong"
        with self.assertRaises(Guard):self.submit()
        self.assertFalse(any(e[1]=="POST" for e in self.t.events))
    def test_openai_submit_and_fetch(self):
        s=self.submit();self.assertEqual(s["status"],"SUBMITTED")
        self.assertEqual(self.t.events[-1][2],"/videos");self.assertTrue(self.t.events[-1][4].startswith("alien-custom-"))
        r=c.fetch(self.root,self.profile,s["job"],self.t);self.assertEqual((self.root/r["file"]).read_bytes(),VIDEO)
        c.fetch(self.root,self.profile,s["job"],self.t);self.assertEqual(sum(e[0]=="download" for e in self.t.events),1)
        with self.assertRaises(Guard):self.submit()
        self.assertEqual(sum(e[0]=="api" and e[1]=="POST" for e in self.t.events),1)
    def test_openai_single_image_upload(self):
        self.bind_image()
        with self.assertRaises(Guard):self.submit(upload=False)
        self.assertEqual(self.t.events,[])
        self.submit();multi=self.t.events[-1][-1];self.assertIn(b'name="input_reference"',multi[0]);self.assertIn(png(),multi[0])
    def test_h3_and_json_fetch(self):
        for kind in ["h3","json"]:
            # independent synthetic projects: same generation ID may not be rerouted in one project
            if kind=="json":break
            self.use(kind);s=self.submit();r=c.fetch(self.root,self.profile,s["job"],self.t);self.assertTrue(r["file"].endswith(".mp4"))
    def test_json_submit_fetch(self):
        self.use("json");self.bind_image();s=self.submit();self.assertTrue(self.t.events[-1][3]["inputs"][0]["image"].startswith("data:"));r=c.fetch(self.root,self.profile,s["job"],self.t);self.assertEqual((self.root/r["file"]).read_bytes(),VIDEO)
    def test_unknown_stops_duplicate(self):
        self.t.fail=True
        with self.assertRaises(Guard):self.submit()
        s=json.loads((self.root/"jobs/G01-v001.json").read_text("utf8"));self.assertEqual(s["status"],"SUBMISSION_UNCERTAIN")
        with self.assertRaises(Guard):self.submit()
        self.assertEqual(sum(e[0]=="api" and e[1]=="POST" for e in self.t.events),1)
    def test_wrong_task_and_profile_mutation(self):
        s=self.submit();self.t.wrong_id=True
        with self.assertRaises(Guard):c.fetch(self.root,self.profile,s["job"],self.t)
        self.update_profile(model="changed")
        with self.assertRaises(Guard):c.fetch(self.root,self.profile,s["job"],self.t)
        self.assertFalse(any(e[0]=="download" for e in self.t.events))
    def test_reserved_full_cap(self):
        self.submit();l=c.CustomLedger(self.root)
        with self.assertRaises(Guard):l.reserve("second","0.71","1.00",IDENT)
if __name__=="__main__":unittest.main(verbosity=2)
