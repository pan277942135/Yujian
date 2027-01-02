"""Prepare the owner review queue, never activate or repurpose a draft."""
import csv
import hashlib
import json
import os
import zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from google.cloud.storage import Client
from google.oauth2.credentials import Credentials
from scripts.gcp_r31.ops import g

root=Path(os.environ['E'])
target=json.loads(Path('docs/backend/gcp-r37/targets.json').read_text())
report=json.loads((root.parent/'gcp-r33/20261231T134907Z-3YVX/report.json').read_text())
history={(r['species_id'],r['role']):r for r in report['rows']}
with (root/'sources.csv').open() as f:
    records=list(csv.DictReader(f))
if len(records)!=68:
    raise RuntimeError('incomplete source report')
bucket=Client(project=target['project'],credentials=Credentials(g('auth','print-access-token'))).bucket(target['bucket'])


def prepare(r):
    sid,role=r['species'],r['role']
    prior=history[sid,role]
    projection=prior.get('projection') or {}
    if not (r['sha256'] and prior.get('sha256')==r['sha256']
            and str(prior.get('generation'))==r['generation'] and prior.get('decoded')
            and 'c'+str(projection.get('card_id'))==r['pointer']
            and projection.get('asset_role')==role and projection.get('asset_status')=='ACTIVE'
            and projection.get('publication_source')=='LEGACY_CARD' and projection.get('version_id') is None):
        return None
    name=projection['image_url'].split('/')[-1]
    path=f'fish-assets/fish-knowledge/{sid}/{role.lower()}/{name}'
    if report['objects'].get(hashlib.sha256(path.encode()).hexdigest())!=[[sid,role]]:
        return None
    raw=bucket.blob(path).download_as_bytes(if_generation_match=int(r['generation']),timeout=15,retry=None)
    if hashlib.sha256(raw).hexdigest()!=r['sha256']:
        return None
    return raw


with zipfile.ZipFile(root/'conflicts.zip','w') as pack, ThreadPoolExecutor(3) as pool:
    for r,raw in zip(records,pool.map(prepare,records)):
        r['result']='BLOCKED_PROVENANCE'
        if raw:
            pack.writestr(r['species']+'_'+r['role']+'.webp',raw)
            r['result']='OWNER_REVIEW_REQUIRED'
    with (root/'conflicts.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
    pack.write(root/'conflicts.csv','conflicts.csv')
print('Owner review candidates',sum(r['result']=='OWNER_REVIEW_REQUIRED' for r in records))
