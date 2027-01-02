"""Rebuild Jan 2 receipt with pinned public inputs and local private evidence."""
import csv, json, subprocess, re, sys, io
from pathlib import Path
from mounts import serving

kit=Path('docs/backend/gcp-r36')
out=Path('docs/reports/ADMIN_R36')
main='8656ae7e68f13d3fd5e8e7d945cf0d8fc27c63eb'
base=json.loads((kit/'baseline.json').read_text())
refs={'main':main,'feature/fishpose-k1-d1':main,'codex/admin-r35':base['r35']}
def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()
def read(name):
    return list(csv.DictReader((kit/(name+'.csv')).open()))
def write(name,rows,source='CODE',reason='缺实时只读库及消费证据',status='UNKNOWN'):
    with (out/(name+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys([k for r in rows for k in r]+
            'env source_kind observed_at_utc scope coverage status reason evidence_id'.split())),lineterminator='\n')
        w.writeheader()
        for i,r in enumerate(rows):
            w.writerow(dict(env=r.get('environment','both'),source_kind=source,observed_at_utc=utc,
                scope=name,coverage='PARTIAL',status=status,reason=reason,evidence_id=f'R36A-{name}-{i+1}')|r)
def key(r):return r['species'],r['role']
def index(rows):
    rows=list(rows)
    d={key(r):r for r in rows}
    if len(d)!=len(rows):raise ValueError('duplicate card')
    return d

def field(p):
    inv=json.loads((p/'inventory.json').read_text())
    result=inv['results']
    rows=[]
    labels={'model-factory-console':'工厂','fish-segmentation-demo':'分割','fish-completion-lab':'补全',
            'r33-writer':'写侧','r31-mobile':'移动','r32-web':'网页','r32-admin':'管理','r3-test':'测试'}
    for side,c in json.loads((kit/'config.json').read_text()).items():
        project=result[side+'.project']
        if project['name']!='projects/'+c['number'] or project['projectId']!=c['project']:raise ValueError(side)
        sql=result[side+'.sql']
        if len(sql)!=1 or sql[0]['name']!=c['instance']:raise ValueError('SQL drift')
        t=json.loads((p/(side+'.traffic.json')).read_text())
        services={s['name']:s for s in result[side+'.run']}
        for s in t['rows']:
            latest=services[s['name']]['latestReadyRevision']
            for rev in serving(s):
                m=json.loads((p/(side+'-'+rev.split('/')[-1]+'.mount')).read_text())
                if m['name']!=rev:raise ValueError('revision')
                mounts=[v for vol in m.get('volumes',[]) for v in vol.get('cloudSqlInstance',{}).get('instances',[])]
                target=c['project']+':asia-east1:'+c['instance']
                rows.append(dict(env=side,service=labels[s['name'].split('/')[-1].removeprefix('yujian-')],
                    ready_is_serving=latest.split('/')[-1]==rev.split('/')[-1],
                    traffic=next(r['percent'] for r in s['trafficStatuses'] if r['revision'].split('/')[-1]==rev.split('/')[-1]),
                    traffic_utc=t['utc'],mount_utc=m['utc'],expected_mount=target in mounts,db='UNKNOWN',
                    status='OBSERVED',coverage='asia-east1 revision only',reason='挂载不能证明实际连接'))
    return inv['utc'],rows

def build(p):
    global utc
    utc,services=field(p)
    if len(services)!=8:raise ValueError('service drift')
    for side in ['old','new']:
        for scope,coverage,reason in [
            ('project','1/1','编号匹配'),('sql','1/1','实例名匹配，库未核'),
            ('db','0/1','无只读别名'),('buckets','0/2' if side=='old' else '0/1','禁止计量列表'),
            ('prefixes','8 historical; live unknown','只复用R3汇总'),
            ('roles','180 historical; live unknown','动态目录不可见'),
            ('mobile','UNKNOWN','无同包证据')]:
            services.append(dict(env=side,scope=scope,coverage=coverage,reason=reason,
                source_kind='observe+prior',status='OBSERVED' if scope in ('project','sql') else 'BLOCKED'))
    write('coverage',services,'GET')
    paths=[]
    for k,v in base['files'].items():
        branch,path=k.split()
        actual=git('rev-parse',refs[branch]+':'+path)
        paths.append(dict(branch=branch,path=path,baseline=v,current=actual,status='MATCH' if actual==v else 'CHANGED'))
    write('baseline',paths,'git','按blob核对')
    hist=json.loads((p/'r3-historical.json').read_text())
    if hist['mismatch'] or hist['manifest_sha256']!='afd42cd444ddfd79f9075985502fd3de5bb2b4f4b9ad26994adbeb149437482d' or hist['inventory_sha256']!='bf66e38ec8fbdfcff30c9128a276b83f12a7c6ed1319c0846c024722035c17eb':
        raise ValueError('history drift')
    storage=[]
    for prefix in 'raw incoming cleaning datasets/accepted_pool detector-datasets experiments models fish-assets fish_knowledge fish-bside bside-assets image_studio user_avatars user_catches backup'.split():
        storage.append(dict(prefix=prefix,**{k:int(hist['totals'][prefix][k]) if prefix in hist['totals'] else 'UNKNOWN' for k in ('source','referenced','orphan','missing')},pins=hist['matched'].get(prefix,'UNKNOWN'),
            logical_bytes=hist['bytes'].get(prefix,'UNKNOWN'),generation_scope='manifest only',owner_class_region_retention_consumer='UNKNOWN'))
    write('storage',storage,'R3 historical','未列桶或对象，历史未命中不能推断删除')
    write('db-diff',[r|dict(columns='UNKNOWN',indexes='UNKNOWN',constraints='UNKNOWN',rls='UNKNOWN',estimated='UNKNOWN',exact='UNKNOWN',window='UNKNOWN') for r in read('table-map')])
    slots=index(csv.DictReader(open('docs/reports/MAIN_CLOSURE_09/Slots.tsv'),delimiter='\t'))
    conflicts=index(csv.DictReader(io.StringIO(git('show',base['r35']+':docs/reports/ADMIN_R35/conflicts.tsv')),delimiter='\t'))
    roles=[]
    for r in read('role-map'):
        k=key(r)
        hit=slots.get(k,{})
        if hit.get('state','OUTSIDE_SIX')!=r['r015'] or (k in conflicts)!=(r['r015']=='CONFLICT'):raise ValueError(k)
        digest=r.pop('original_candidate_sha256')
        if k in conflicts:
            c=conflicts[k]
            if not digest.startswith(c['candidate_sha256_prefix']) or any(c[x]!=hit[x] for x in ('card','version_id','claims','http')):raise ValueError(k)
        roles.append(r|hit|dict(original_role={'GEAR':'RECORD','SKILL':'FISHING','ECO':'ECOLOGY'}.get(k[1],k[1]),
            candidate=digest[:12],priority='P0' if k in conflicts or r['r015']=='AMBIGUOUS' else 'P1',
            action='核声明版本、文案冻结、代次与原图摘要，保留指针' if k in conflicts else r['next'],
            current_active_gateway_generation='UNKNOWN',intersection45='UNKNOWN'))
    if len(index(roles))!=180 or len(conflicts)!=68:raise ValueError('coverage')
    write('roles',roles,'R015+R35')
    write('gaps',[r for r in roles if r['r015'] not in ('READ','OUTSIDE_SIX')],'R015+R35')
    write('history45',[dict(prefix='fish-assets',missing=45,intersection='UNKNOWN',join_key='species+role+generation')],'R3','仅总量，无逐项关联')
    write('assets',[r|dict(license='UNKNOWN',use='仅版本依赖' if r['kind']=='swim' else '禁止跨用途替代') for r in read('r35-ref')]+
        [dict(kind=k,use='隔离，待核来源、授权与版本') for k in ['mask','透明体','贴纸','A02规则','实验室bytea']])
    costs=[]
    for r in read('costs'):
        for side in (['old','new'] if r['environment']=='both' else [r['environment']]):
            cat=r['category']
            costs.append({k:v or 'UNKNOWN' for k,v in r.items()}|dict(environment=side,
                capacity={'Cloud SQL':'db-f1-micro ALWAYS 10GB','Cloud Run':'3 services' if side=='old' else '5 services'}.get(cat,'UNKNOWN'),
                region='asia-east1' if cat.startswith('Cloud') else 'UNKNOWN'))
    write('costs',costs,'GET+template','无同账期账单及SKU')
    write('decision',[r|dict(owner=r['proposed_authority'],retention='待法务定期，持续保留',evidence='代码及合同，见能力表',
        counter='消费者及实时写权未证实',rollback='关闭域入口，恢复原路由并核对'+r['exit_gate'],
        recommendation={'保留':'KEEP','复用':'REUSE','条件性收口':'RETIRE_CANDIDATE','整合到R35界面':'MERGE_PLAN','只做映射':'LINK'}.get(r['proposed_action'],'KEEP')) for r in read('decisions')],'DESIGN','owner_pending','HOLD')
    nav=re.findall(r'\("(/[^"]*)", "([^"]+)", "(?:exact|prefix)"\)',git('show',main+':app/unified_nav.py'))
    cap=[dict(entry=path,feature=name,owner='D1' if path=='/legacy/fishpose' else '旧研发/内容',access='保留原权限，仅链接',implementation='代码入口') for path,name in nav]
    for entry,feature,owner,access,impl in [
        ('R32','目录与有效卡','运营','读','reader'),('R33','保存/激活/恢复/历史','发布管理员','受控写','core'),
        ('R35','标准/动态/徽章','素材管理员','实验读写','library35'),('R35','停用与会话代次','测试管理员','模拟写','lab_identity'),
        ('R31','身份/鱼获/隐私','移动用户','业务读写','实际包未验')]:
        cap.append(dict(entry=entry,feature=feature,owner=owner,access=access,implementation=impl))
    write('capabilities',cap)
    write('datasets',[dict(dataset=d,split=s,measure=q,license='UNKNOWN',admitted_pose=0) for d,s,q in [
        ('Accepted Pool','all','47批 6337审核 6167内容'),('DS_M1_v1.1','all','5395行 4469内容 4442同审核'),
        ('DET_DS_v0.3','train/val/test','正4933/617/617 负492/62/61 框4978/623/621'),
        ('D01','train','2183→973'),('D01','val','40→18'),('D01','test','50→30'),('D01','隔离','3894→0'),
        ('鳜鱼','train/val/test/隔离','138/3/2/264→59/1/2/0')]],'D01','实时撤回与用途未核')
    write('models',[dict(task=k,contract=spec,run_id='UNKNOWN',data_version='UNKNOWN',class_map='UNKNOWN',metrics_gold='UNKNOWN',
        release_git_sha='UNKNOWN',artifact='UNKNOWN',registry='UNKNOWN',consumer='UNKNOWN') for k,spec in
        [('DET_FISH','YOLOX_NANO 416 fish NMS0.45'),('分类','expand15% letterbox224'),('分割','服务可见'),('姿态','D1审核'),('补全','服务可见'),('B面','资产不证明模型')]])
if __name__=='__main__':build(Path(sys.argv[1]))
