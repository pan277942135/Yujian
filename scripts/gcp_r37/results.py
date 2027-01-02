"""Record the R37 private run without promoting it to public or device evidence."""
import csv
import json
import os
from pathlib import Path

root=Path(os.environ['E'])
deployment=json.loads((root/'deployment.json').read_text())
revision=deployment['upstream']['revision']


def read(name):
    with (root/name).open(newline='') as f:
        return list(csv.DictReader(f))


def save(name,items):
    file=root/name
    tmp=file.with_suffix('.tmp')
    with tmp.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(items[0]))
        writer.writeheader()
        writer.writerows(items)
    tmp.replace(file)


live={(r['species'],r['role']):r for r in read('private-slots.csv')}
slots=read('slots.csv')
if len(live)!=len(slots) or len(slots)!=120:
    raise ValueError('partial probe')
for item in slots:
    result=live[item['species'],item['role']]
    if item['status']=='PASS' and item['evidence']!='private-slots.csv':
        continue
    ok=result['result']=='READ'
    reason={'MISSING':'生态图待审核','CONFLICT':'旧链接冲突，保留拒读',
            'AMBIGUOUS':'无唯一绑定','NO_BIND':'封面待审' if item['candidate'] else '无冻结原件'}
    item.update(status='PASS' if ok else 'BLOCKED',evidence='private-slots.csv',build=revision,
                reason='仅私有上游解码' if ok else reason.get(item['baseline'],result['result']))
save('slots.csv',slots)
verify=(root/'verify.log').read_text() if (root/'verify.log').exists() else ''
storage=(root/'storage.log').read_text() if (root/'storage.log').exists() else ''
cases=read('acceptance.csv')
for case in cases:
    key=case['id']
    if case['status'] not in ('NOT_RUN','BLOCKED'):
        continue
    if key=='S01' and all(deployment[role]['candidate'] in verify for role in ('writer','admin')) and (
            'POSTGRES_15' in storage and 'False' in storage and 'enforced' in storage and 'anonymous_grants 0' in storage):
        (root/'targets.log').write_text(storage+verify)
        case.update(status='PASS',build=revision,evidence='targets.log')
    elif key=='S05' and (root/'reuse.log').exists():
        case.update(status='BLOCKED',reason='隔离测试复用通过，部署中断演练待验证',evidence='reuse.log')
    elif key=='C07' and '5 passed' in (root/'pg.log').read_text():
        case.update(status='PASS',build='PG15 isolated / R31 gateway',evidence='pg.log')
    elif key=='W02' and 'PASS 375 reader' in (root/'web3.log').read_text():
        case.update(status='PASS',build='Chromium fixture / 8218b98',evidence='web3.log')
    elif key in ('F01','F02','F03','F04','F05','F06','F07','F11'):
        case.update(status='BLOCKED',reason='仅私有槽位回读，缺实际发布与同包比对',evidence='private-slots.csv')
    elif key in ('W01','W03','W04','W05'):
        case.update(status='BLOCKED',reason='待本人通行密钥或正式权限验收，隔离测试另列',evidence='owner3.log')
    elif key.startswith(('A','C','D','F')) or key=='R02':
        case.update(status='BLOCKED',reason='组织策略拒绝公开网关，未取得正式 APK 回执',evidence='access.log')
    elif key=='S04':
        case.update(status='BLOCKED',reason='尚未确认旧端独占内容，保留原入口')
save('acceptance.csv',cases)
