"""GET only serving revision identifiers and SQL mounts omitted by service templates."""
from traffic import audit, Path, json, subprocess, datetime, sys
import re

def serving(service):
    root=service['name']+'/revisions/'
    active=[r for r in service['trafficStatuses'] if r.get('percent',0)>0]
    if sum(r['percent'] for r in active)!=100:
        raise ValueError('traffic')
    for r in active:
        revision=r['revision'].split('/')[-1]
        if not re.fullmatch('[a-z0-9-]+',revision) or r['revision'] not in (revision,root+revision):
            raise ValueError('revision')
        yield root+revision

if __name__=='__main__':
    p=Path(sys.argv[1]).resolve()
    if p.parent!=Path.home()/'yujian-backend/evidence/gcp-r36' or p.stat().st_mode&0o077:
        raise ValueError('private folder')
    get=audit.google(subprocess.check_output(['gcloud','auth','print-access-token','--quiet'],text=True,timeout=20).strip())
    for side,cfg in audit.CFG.items():
        prefix='projects/'+cfg['project']+'/locations/asia-east1/services/'
        for service in json.loads((p/(side+'.traffic.json')).read_text())['rows']:
            if not re.fullmatch(prefix+'[a-z0-9-]+',service['name']):continue
            for rev in serving(service):
                file=p/(side+'-'+rev.split('/')[-1]+'.mount')
                if file.exists():continue
                try:
                    result=get('https://run.googleapis.com/v2/'+rev,fields='name,volumes(cloudSqlInstance(instances))')
                    if result['name']!=rev:raise ValueError('identity')
                    result['utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
                    with file.open('x') as out:json.dump(result,out)
                    print(side,len(result.get('volumes',[])))
                except Exception as exc:print(side,type(exc).__name__)
