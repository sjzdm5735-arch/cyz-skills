"""Common provider entry point. Explicit registry; no arbitrary URL/key forwarding."""
import argparse,json,sys
from pathlib import Path
import qlmai,wan
from wan import Guard, must
REGISTRY={
    "workbuddy":{"kind":"agent_native","status":"earlier native sample generated; current version requires live verification","doc":"references/workbuddy-videogen.md"},
    "wan":{"kind":"api","status":"offline request adapter; live unverified","doc":"references/engines.md"},
    "qlmai":{"kind":"api","status":"offline-tested experimental native interface; live unverified","doc":"references/providers.md"},
    "custom":{"kind":"user_configured_api","status":"experimental OpenAI Video / H3 text / mapped JSON; use custom_provider.py","doc":"references/custom-api.md"},
    "manual":{"kind":"manual_import","status":"local media flow; authorized clips only","doc":"references/workflow.md"}
}
def prepare(root,provider,card,model=None,catalog=None,quote=None,limit=None,cap=None,account=None):
    must(provider in REGISTRY,"unknown provider; register a reviewed adapter")
    if provider=="custom":raise Guard("Use scripts/custom_provider.py prepare with an explicit provider profile")
    if provider=="qlmai":return qlmai.prepare(root,card,model or "h3-video-prism",catalog,quote,limit,cap,account)[1]
    if provider=="wan":
        must(model in (None,"wan3.0-video"),"WAN adapter only supports wan3.0-video")
        return wan.prepare(root,card)[1]
    c=wan.read_json(wan.inside(root,card))
    return {"provider":provider,"status":REGISTRY[provider]["status"],"card":str(card),"duration":c.get("duration"),"ratio":c.get("ratio"),"resolution":c.get("resolution"),"model_requested":model,"cost":"unknown, confirm with actual provider","no_network":True,"doc":REGISTRY[provider]["doc"]}
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="cmd",required=True)
    sp.add_parser("list")
    i=sp.add_parser("inspect");i.add_argument("--provider",choices=["qlmai"],required=True);i.add_argument("--allow-read",action="store_true")
    for cmd in ("prepare","submit"):
        q=sp.add_parser(cmd);q.add_argument("--provider",choices=list(REGISTRY) if cmd=="prepare" else ["qlmai"],required=True)
        q.add_argument("--project",required=True);q.add_argument("--card",required=True)
        q.add_argument("--model");q.add_argument("--catalog-sha256");q.add_argument("--quote-credits")
        if cmd=="prepare":
            q.add_argument("--max-credits");q.add_argument("--project-cap");q.add_argument("--account-binding")
        if cmd=="submit":
            for arg in ("approve","max-credits","project-cap"):q.add_argument("--"+arg,required=True)
            for arg in ("enable-paid","allow-media-upload","confirm-key-limit"):q.add_argument("--"+arg,action="store_true")
    f=sp.add_parser("fetch");f.add_argument("--provider",choices=["qlmai"],required=True);f.add_argument("--project",required=True);f.add_argument("--job",required=True);f.add_argument("--allow-read",action="store_true")
    a=p.parse_args()
    try:
        if a.cmd=="list": result=REGISTRY
        elif a.cmd=="inspect":
            must(a.allow_read,"explicit read-only account access required");result=qlmai.inspect(qlmai.transport_from_env())
        else:
            root=Path(a.project).resolve();must(root.is_dir(),"project directory missing")
            if a.cmd=="prepare":result=prepare(root,a.provider,a.card,a.model,a.catalog_sha256,a.quote_credits,a.max_credits,a.project_cap,a.account_binding)
            elif a.cmd=="submit":
                must(a.enable_paid and a.confirm_key_limit,"paid operation and key limit require user authorization")
                result=qlmai.submit(root,a.card,a.model or "h3-video-prism",a.catalog_sha256,a.quote_credits,a.approve,a.max_credits,a.project_cap,qlmai.transport_from_env(),a.allow_media_upload,a.enable_paid,a.confirm_key_limit)
            else:
                must(a.allow_read,"explicit read access required");result=qlmai.fetch(root,a.job,qlmai.transport_from_env())
        print(json.dumps(result,ensure_ascii=True,indent=2))
    except Exception as e:
        # Never display raw exceptions which may include signed URLs or credentials.
        print("STOP: "+(str(e) if isinstance(e,Guard) else type(e).__name__),file=sys.stderr);raise SystemExit(2)
if __name__=="__main__":main()
