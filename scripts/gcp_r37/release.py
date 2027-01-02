"""Incremental Web and Writer rollout. Only update existing services with single-revision traffic."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from target import target as t, instance, validate

sys.path.insert(0, 'scripts/gcp_r33')
from write_release import push
from provision import g

out = Path(os.environ['E'])
state = out/'deployment.json'
plan = json.loads(state.read_text()) if state.exists() else {}
region = '--region='+t['region']
roles = ('writer','admin')
sources = {'writer':['core.py','writer.py'],
           'admin':['index.html','style.css','reader.py','ui.js','web/bridge.py','web/main.py','web/fishpose.py','web/login.js','web/mobile.py']}
base = {'writer':'e30326cf1d80ec7f0d2b6fc3765d562c237d33008fd8fb5b0fc8218d1540a917',
        'admin':'f7c071ae38ce8aceaf1b39d74fba0d807ca8025da380bc0466f4ad577bb83cd4'}


def save():
    tmp=state.with_suffix('.tmp')
    tmp.write_text(json.dumps(plan,indent=2))
    tmp.replace(state)


def check(ok,msg):
    if not ok:
        raise RuntimeError(msg)


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()


def inspect(role):
    name=t[role]
    obj=json.loads(g('run','services','describe',name,region,'--format=json'))
    routes=obj['status']['traffic']
    check(len(routes)==1 and routes[0]['percent']==100,'split traffic')
    rev=routes[0]['revisionName']
    active=json.loads(g('run','revisions','describe',rev,region,'--format=json'))
    spec=active['spec']
    image=active['status']['imageDigest']
    env={e['name']:e.get('value') for e in spec['containers'][0]['env']}
    if role in roles:
        check(spec['serviceAccountName']==name+'@'+t['project']+'.iam.gserviceaccount.com','service identity')
    if role=='writer':
        policy=json.loads(g('run','services','get-iam-policy',name,region,'--format=json'))
        members={m for b in policy.get('bindings',[]) if b['role']=='roles/run.invoker' for m in b['members']}
        check(members=={'serviceAccount:'+t['admin']+'@'+t['project']+'.iam.gserviceaccount.com'},'writer IAM drift')
        check(obj['metadata']['annotations'].get('run.googleapis.com/invoker-iam-disabled')!='true','public writer')
        if image.endswith('@sha256:'+base[role]):
            # Pinned R33 binary hardcodes the project, instance, DB and bucket.
            check(not {'INSTANCE','BUCKET','DB_NAME'}.intersection(env),'unexpected legacy config')
        else:
            validate(role,env)
    elif role=='gateway':
        check(env['R31_UPSTREAM']==plan['upstream']['url'],'upstream drift')
    else:
        validate(role,env)
    result=dict(revision=rev,image=image,url=obj['status']['url'],traffic=routes,
                config=digest(spec),latest=obj['status']['latestCreatedRevisionName'])
    print(role,rev,image.split('@')[-1],flush=True)
    return result


def build(role,old,current):
    root=Path('app/admin_r33' if role=='writer' else 'app/admin_r32')
    files={f:root/f for f in sources[role]}
    files.update({'target.py':Path('scripts/gcp_r37/target.py'),'targets.json':Path('docs/backend/gcp-r37/targets.json')})
    key=digest({f:hashlib.sha256(p.read_bytes()).hexdigest() for f,p in files.items()})
    if plan[role].get('key')==key:
        return
    if plan[role].get('candidate'):
        check(current['revision']==plan[role]['candidate'] and current['image']==plan[role]['pin'],
              'new source needs the previous rollout resolved first')
        old=current
    else:
        check(old['image'].endswith('@sha256:'+base[role]),'unexpected base image')
    tag='yj-r37-'+role+':'+key[:16]
    with tempfile.TemporaryDirectory() as tmp:
        for name,path in files.items():
            dst=Path(tmp)/name
            dst.parent.mkdir(exist_ok=True)
            shutil.copyfile(path,dst)
            dst.chmod(0o644)
        recipe='FROM '+old['image']+'\n'+''.join('COPY '+f+' ./'+f+'\n' for f in files)
        subprocess.run(['docker','build','-t',tag,'-f','-',tmp],input=recipe,text=True,check=True)
        env=['-e','INSTANCE='+instance,'-e','DB_NAME='+t['database'],'-e','BUCKET='+t['bucket']]
        mod='writer' if role=='writer' else 'web.main'
        subprocess.run(['docker','run','--rm','--network=none',*env,tag,'python','-c','import '+mod],check=True)
    pin=push(tag,t[role])
    plan[role].update(before=old,key=key,pin=pin,candidate=t[role]+'-r37-'+pin.split(':')[-1][:12])
    save()


def switch(role,src,dst):
    check(inspect(role)['revision']==src,'traffic drift')
    g('run','services','update-traffic',t[role],region,'--to-revisions='+dst+'=100')
    check(inspect(role)['revision']==dst,'traffic not confirmed')


def rollback(affected=roles):
    for role in reversed(affected):
        item=plan.get(role,{})
        if item.get('candidate') and inspect(role)['revision']==item['candidate']:
            switch(role,item['candidate'],item['before']['revision'])


def probe(role):
    name=t[role]
    url=f"https://{name}-{t['number']}.{t['region']}.run.app"
    paths={'writer':[('/execute',(401,403))],'admin':[('/',(200,)),('/admin/api/v1/me',(401,403))]}
    for path,expected in paths[role]:
        try:
            with urllib.request.urlopen(url+path,data=b'' if role=='writer' else None,timeout=40) as r:
                status=r.status
                if path=='/':
                    check(b'id="login"' in r.read(),'missing login')
        except urllib.error.HTTPError as e:
            status=e.code
        print(name,path,status,flush=True)
        check(status in expected,'boundary check')


def deploy(role):
    item=plan[role]
    current=inspect(role)
    build(role,item['before'],current)
    old=item['before']
    new=item['candidate']
    if current['revision']!=new:
        check(current['revision']==old['revision'] and current['config']==old['config'],'revision drift')
        if current['latest']!=new:
            check(current['latest']==old['revision'],'another candidate exists')
            args=['--image='+item['pin'],'--revision-suffix='+new[len(t[role])+1:],'--no-traffic']
            if role=='admin' and os.getenv('R37_ENABLE_WEB_RELAY')=='1':
                args+=['--update-env-vars=R37_MOBILE=1']
            if role=='writer':
                args+=['--update-env-vars=INSTANCE='+instance+',DB_NAME='+t['database']+',BUCKET='+t['bucket']]
            g('run','services','update',t[role],region,*args)
        revision=json.loads(g('run','revisions','describe',new,region,'--format=json'))
        check(revision['status']['imageDigest']==item['pin'] and any(
            c['type']=='Ready' and c['status']=='True' for c in revision['status']['conditions']),'candidate not ready')
        validate(role,{e['name']:e.get('value') for e in revision['spec']['containers'][0]['env']})
        affected.append(role)
        switch(role,old['revision'],new)
    else:
        check(current['image']==item['pin'],'unexpected active image')
    probe(role)


mode=sys.argv[1] if len(sys.argv)>1 else 'status'
if __name__!='__main__':
    mode='library'
if mode=='rollback':
    rollback()
    sys.exit()
if mode!='library':
    check(g('projects','describe',t['project'],'--format=value(projectNumber)')==t['number'],'project')
for role in (() if mode=='library' else ('upstream','gateway',*roles)):
    live=inspect(role)
    if role in roles:
        plan.setdefault(role,dict(before=live))
    else:
        plan[role]=live
if mode=='resume':
    affected=[]
    save()
    for role in roles:
        try:
            deploy(role)
        except Exception:
            rollback(affected)
            raise
elif mode=='verify':
    for role in roles:
        probe(role)
