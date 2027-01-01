"""Generate private audit working sheets. Does not open any network connection."""
import json,csv,sys,os,tempfile
from collections import Counter,defaultdict
from pathlib import Path
from audit import readcsv,verify
def safe(x):
    s=str(x)
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) else s
def table(folder,name,head,rows):
    with (folder/name).open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(head.split())
        for row in rows:w.writerow([safe(x) for x in row])
def produce(data,folder):
    results=data['results']; sides=['old','new']
    flags=data['status']
    found=defaultdict(list);versions=defaultdict(int);base={}
    extra={'TRANSPARENT_MAIN','TRANSPARENT_ALT','COVER_LIST'}
    for row in readcsv('role-map.csv'):base[row['species'],row['role']]=row
    for s in sides:
        for kind in ('active','extra_roles'):
            for r in results.get(s+'.'+kind,[]):
                k=(r['species'],r['role'])
                base.setdefault(k,{});found[s,k].append(r)
        for r in results.get(s+'.versions',[]):
            k=(r['species_id'],r['role'])
            if k[1] is None:k=(k[0],'UNRESOLVED')
            base.setdefault(k,{})
            versions[s,k]+=r['count_versions']
    def cell(s,k):
        rows=found[s,k]; v=versions[s,k] if s+'.versions' in results else '?'
        if not rows:
            kind='extra_roles' if k[1] in extra else 'active'
            return [v,'NO_ROW_IN_SCOPE' if s+'.'+kind in results else 'UNKNOWN','','','']
        if len(rows)>1:return [v,'MULTIPLE','','','']
        row=rows[0];meta=row.get('object_metadata') or ['','','']
        label=('BINDING_REVIEW' if not row.get('ref') and row.get('candidates') else row.get('lookup','UNKNOWN'))
        if row.get('claimed'):label+='|CHECK_CLAIM'
        return [v,label,row.get('ref') or '',meta[0],meta[1]]
    table(folder,'roles.csv','species role r015 old_versions old_result old_ref old_generation old_bytes new_versions new_result new_ref new_generation new_bytes next decision',
        [[*k,r.get('r015','EXTRA'),*cell('old',k),*cell('new',k),r.get('next','REVIEW'),'HOLD'] for k,r in sorted(base.items())])
    known={('public',r['table']):r['r3_policy'] for r in readcsv('table-map.csv')}
    info={}
    for s in sides:
        for r in results.get(s+'.catalog',[]):
            k=r['ns'],r['rel'];known.setdefault(k,'OTHER')
            info[s,k]=[r['kind'],r['readable'],r['estimated_rows'],r['rls']]
    table(folder,'tables.csv','schema relation r3 old_kind old_read old_estimate old_rls new_kind new_read new_estimate new_rls',[ [*k,v,*info.get(('old',k),['UNKNOWN']*4),*info.get(('new',k),['UNKNOWN']*4)] for k,v in sorted(known.items()) ])
    evidence=[];index={}
    for name,d in results.items():
        if '.objects' in name:index.update(d['objects'])
    for s in sides:
        for kind in ('datasets','runs','models','publish'):
            for r in results.get(s+'.'+kind,[]):
                refs=[(k[:-7],v) for k,v in r.items() if k.endswith('_ref_id')]
                for field,ref in refs or [('NONE',None)]:
                    evidence.append([s,kind,r.get('dataset_version',''),r.get('run_id',''),r.get('model_version',''),r.get('status',''),field,ref or '', 'METADATA_ONLY' if ref in index else 'UNVERIFIED'])
    table(folder,'lineage.csv','env registry dataset run model status field ref_id evidence',evidence)
    table(folder,'coverage.csv','scope status',sorted(flags.items()) or [('offline','REFERENCE_ONLY')])
    (folder/'STATUS.txt').write_text('HOLD · '+data['utc']+'\n'+str(Counter(flags.values()))+'\n仅作工作底表。无记录、未授权、区域或分页受限均不可推断不存在。\n',encoding='utf8')
if __name__=='__main__':
    os.umask(0o077);verify()
    src=Path(sys.argv[1]).resolve()
    folder=Path(tempfile.mkdtemp(dir=src.parent,prefix='sheets-'))
    produce(json.loads(src.read_text()),folder);print(folder)
