"""Activate the existing Web origin only when its private service binding is present."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import release as r
from release import g, check, t, region, out

service=t['gateway']
member='serviceAccount:'+t['admin']+'@'+t['project']+'.iam.gserviceaccount.com'
file=out/'entry.json'
state=json.loads(file.read_text()) if file.exists() else {}
host=f"https://{t['admin']}-{t['number']}.{t['region']}.run.app"


def save():
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(state,indent=2))
    tmp.replace(file)


def binding():
    policy=json.loads(g('run','services','get-iam-policy',service,region,'--format=json'))
    members={m for b in policy.get('bindings',[]) for m in b['members']}
    check(not members.intersection({'allUsers','allAuthenticatedUsers'}),'public gateway')
    return member in {m for b in policy.get('bindings',[]) if b['role']=='roles/run.invoker' and not b.get('condition') for m in b['members']}


def undo():
    for role in ('admin','gateway'):
        if not state.get(role):
            continue
        current=r.inspect(role)
        if current['revision']==state[role]['candidate']:
            r.switch(role,current['revision'],state[role]['before']['revision'])
    if state.get('added') and binding():
        g('run','services','remove-iam-policy-binding',service,region,'--member='+member,'--role=roles/run.invoker')
        state['added']=False
        save()


def gateway():
    live=r.inspect('gateway')
    if not state.get('gateway'):
        check(live['image'].endswith('@sha256:4a7ce793e77b68a34d66a064675dc793ecccc07e22055365df1ea5f4313e0258'),'gateway drift')
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'relay.py'
            path.write_bytes(Path('scripts/gcp_r37/relay.py').read_bytes())
            path.chmod(0o644)
            recipe='FROM '+live['image']+'\nCOPY relay.py /srv/relay.py\nCMD ["uvicorn","relay:app","--host","0.0.0.0","--port","8080","--no-access-log","--no-proxy-headers","--lifespan","off","--log-level","critical"]\n'
            subprocess.run(['docker','build','-t','yj-r37-relay:local','-f','-',d],input=recipe,text=True,check=True)
        subprocess.run(['docker','run','--network=none','--rm','yj-r37-relay:local','python','-c','import relay'],check=True)
        pin=r.push('yj-r37-relay:local','gateway')
        state['gateway']=dict(before=live,pin=pin,candidate=service+'-r37-'+pin.split(':')[-1][:12])
        save()
    item=state['gateway']
    if live['revision']!=item['candidate']:
        check(live['revision']==item['before']['revision'] and live['config']==item['before']['config'],'gateway changed')
        if live['latest']!=item['candidate']:
            check(live['latest']==live['revision'],'other candidate')
            g('run','services','update',service,region,'--image='+item['pin'],'--no-traffic',
              '--revision-suffix='+item['candidate'][len(service)+1:])
        obj=json.loads(g('run','revisions','describe',item['candidate'],region,'--format=json'))
        check(obj['status']['imageDigest']==item['pin'] and any(c['type']=='Ready' and c['status']=='True' for c in obj['status']['conditions']),'not ready')
        r.switch('gateway',live['revision'],item['candidate'])


def verify():
    sys.path.insert(0,'docs/backend/gcp-r31')
    from mobile_probe import Client,check as smoke
    check(binding(),'missing web identity')
    for role in ('gateway','admin'):
        now=r.inspect(role)
        check(now['revision']==state[role]['candidate'] and now['image']==state[role]['pin'],'traffic changed')
    r.probe('admin')
    with Client(host) as client:
        smoke(client)
    receipt=dict(project=t['project'],service=service,url=host,revision=state['gateway']['candidate'],
                 image_digest=state['gateway']['pin'].split('@')[1],backend_sha=state['commit'],
                 web_revision=state['admin']['candidate'],web_digest=state['admin']['pin'].split('@')[1],public_verified=True)
    tmp=out/'mobile.tmp'
    tmp.write_text(json.dumps(receipt))
    tmp.chmod(0o600)
    tmp.replace(out/'mobile.json')


if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='undo-entry':
        undo()
    elif mode=='verify-entry':
        verify()
    elif mode=='enable-entry':
        check(g('projects','describe',t['project'],'--format=value(projectNumber)')==t['number'],'project')
        check(not subprocess.check_output(['git','status','--porcelain']),'uncommitted changes')
        r.inspect('upstream')
        r.inspect('writer')
        if not binding():
            g('run','services','add-iam-policy-binding',service,region,'--member='+member,'--role=roles/run.invoker')
            state['added']=True
            save()
        try:
            check(binding(),'invoker')
            gateway()
            os.environ['R37_ENABLE_WEB_RELAY']='1'
            r.affected=[]
            r.build('admin',r.plan['admin']['before'],r.inspect('admin'))
            state['admin']=r.plan['admin']
            state['commit']=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
            save()
            r.deploy('admin')
            verify()
        except Exception:
            undo()
            raise
