"""GCP R3 read-only triage. No raw command output, tokens or object keys logged."""
import json, os, subprocess, tempfile, time
from pathlib import Path

OLD = "gemini-api-project-503706"
DATA = "gs://yujian-model-factory-571785698442/"
SQL = "gs://yujian-db-export-gemini-api-project-503706-20261013125739/yujian_registry_20261013_125739.sql.gz"

def run(*args):
    try:
        p = subprocess.run(["gcloud","--quiet",*args],capture_output=True,text=True,
                           timeout=45,stdin=subprocess.DEVNULL)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None

def check(call=run, target=""):
    src = call("config","get-value","project")
    account = call("auth","list","--filter=status:ACTIVE","--format=value(account)")
    project = target or src
    r = dict(active_account=account, configured_project=src, candidate=project,
             target_explicit=bool(target), old_project_excluded=bool(project and project!=OLD))
    if project and project!=OLD:
        r["project_number"]=call("projects","describe",project,"--format=value(projectNumber)")
        r["billing"]=call("billing","projects","describe",project,"--format=value(billingEnabled)")
        r["enabled_services"]=call("services","list","--enabled","--project",project,
                                   "--format=value(config.name)")
    r["sql_metadata"]=call("storage","objects","describe",SQL,"--format=value(size,generation)")
    r["prefix_samples"]={}
    for key in "user_avatars user_catches fish-assets fish-bside bside-assets backup models".split():
        item=call("storage","objects","list",DATA+key+"/**","--limit=1","--format=value(name)")
        r["prefix_samples"][key]="unverified" if item is None else ("listed" if item else "empty")
    r["summary"]="BASIC_METADATA_ONLY" if (target and r.get("project_number") and
        str(r.get("billing")).lower()=="true" and r["sql_metadata"] and account and
        r.get("enabled_services") and all(x=="listed" for x in r["prefix_samples"].values())) else "REVIEW"
    return r

if __name__=="__main__":
    os.umask(0o077)
    base=Path.home()/"yujian-backend/evidence/gcp-r3"
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%dT%H%M%SZ-",time.gmtime()),dir=base))
    report=check(target=os.environ.get("R3_PROJECT","").strip())
    (out/"preflight.json").write_text(json.dumps(report,indent=2))
    print(report["summary"],out)
    raise SystemExit(0 if report["summary"]=="BASIC_METADATA_ONLY" else 3)
