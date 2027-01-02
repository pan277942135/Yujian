"""Supplement a completed observe once with traffic only. Run with python3 -B."""
import json, sys, subprocess, datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'docs/backend/gcp-r36'))
import audit

def collect(get, side, inventory):
    cfg=audit.CFG[side]
    project=cfg['project']
    if inventory['results'][side+'.project']['name']!='projects/'+cfg['number']:
        raise ValueError('identity')
    root=f'projects/{project}/locations/asia-east1/services'
    services=audit.listing(get,'https://run.googleapis.com/v2/'+root,'services',10,
                           fields='nextPageToken,services(name,trafficStatuses(revision,percent))')
    if sorted(s['name'] for s in services)!=sorted(s['name'] for s in inventory['results'][side+'.run']):
        raise ValueError('drift')
    return services

if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    if folder.parent!=Path.home()/'yujian-backend/evidence/gcp-r36' or folder.stat().st_mode&0o077:
        raise ValueError('private folder required')
    inv=json.loads((folder/'inventory.json').read_text())
    get=audit.google(subprocess.check_output(['gcloud','auth','print-access-token','--quiet'],text=True,timeout=20).strip())
    for side in audit.CFG:
        path=folder/(side+'.traffic.json')
        if path.exists():continue
        try:
            rows=collect(get,side,inv)
            with path.open('x') as out:
                json.dump(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),rows=rows),out)
            print(side,len(rows))
        except Exception as exc:
            print(side,type(exc).__name__)
