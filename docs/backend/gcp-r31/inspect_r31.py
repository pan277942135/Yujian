"""Local-only source inventory; never prints credential values or modifies either repo."""
import argparse, csv, json, subprocess
from pathlib import Path

def git(p,*args):
    return subprocess.check_output(["git","-C",str(p),*args],text=True).strip()
def inspect(backend, android):
    report={}
    for name, root in (("backend",backend),("android",android)):
        report[name]={"sha":git(root,"rev-parse","HEAD"),
                      "dirty":bool(git(root,"status","--porcelain")),
                      "workflows":[x.name for x in sorted((root/".github/workflows").glob("*.y*ml"))]}
    signals=["81.71.1.11","YUJIAN_FEEDBACK_INGEST_KEY","YUJIAN_API_BASE_URL",
             "YUJIAN_FISH_KNOWLEDGE_BASE_URL","YUJIAN_FEEDBACK_BASE_URL",
             "profile_version","/catches?limit=","offset=","/me/avatar",
             "X-Serverless-Authorization","--no-allow-unauthenticated","R3_MOBILE"]
    for root, files in [(backend,["app/mobile.py","app/auth_api.py","app/catches_api.py","scripts/gcp_r3/deploy.py"]),
                        (android,["app/build.gradle.kts","application-core/build.gradle.kts"]+
                         ["application-core/src/main/java/com/yujian/ai/"+p+"Repository.kt"
                          for p in ("auth/Auth","knowledge/FishKnowledge","catches/Catch")])]:
        for name in files:
            file=root/name
            lines=file.read_text().splitlines() if file.exists() else None
            report[name]="MISSING" if lines is None else {
                word:[i for i,line in enumerate(lines,1) if word in line]
                for word in signals if any(word in line for line in lines)}
    with Path(__file__).with_name("routes.csv").open() as file:
        expected={(r["方法"],r["路径"]) for r in csv.DictReader(file)}
    spec=json.loads((backend/"docs/backend/gcp-r3/delivery/openapi.json").read_text())
    actual={(m.upper(),p) for p,item in spec["paths"].items() for m in item
            if m in ("get","put","post","patch","delete")}
    report["snapshot_missing"]=sorted(expected-actual)
    report["snapshot_extra"]=sorted(actual-expected)
    return report

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("backend",type=Path)
    cli.add_argument("android",type=Path)
    print(json.dumps(inspect(**vars(cli.parse_args())),indent=2))
