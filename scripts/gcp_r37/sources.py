"""Only look up legacy card pointers still in conflict. Never allow an unverified image to be published."""
import csv
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path
from PIL import Image
from google.cloud.storage import Client
from google.oauth2.credentials import Credentials
from scripts.gcp_r31.ops import g
from scripts.gcp_r31.private_probe import LocalCaller,Gateway
from starlette.testclient import TestClient

sys.path.insert(0,'docs/backend/gcp-r37')
from kit import TARGET,rows
from probe import select

root=Path(os.environ['E'])
history=json.loads((root.parent/'gcp-r33/20261231T134907Z-3YVX/report.json').read_text())
previous={(r['species_id'],r['role']):r for r in history['rows']}
bucket=Client(project=TARGET['project'],credentials=Credentials(g('auth','print-access-token'))).bucket(TARGET['bucket'])
with (root/'private-slots.csv').open() as f:
    active={(r['species'],r['role']):r for r in csv.DictReader(f)}
with TestClient(Gateway(LocalCaller('https://yujian-r3-test-g5jwioga4q-de.a.run.app')),
                base_url='https://local',client=('127.0.0.1',443)) as client, (root/'sources.csv').open('w') as f:
    catalog=client.get('/api/v1/fish/species').json()
    cache={}
    w=csv.writer(f)
    w.writerow(['species','role','pointer','generation','sha256','result'])
    for row in rows('slots.csv'):
        if row['baseline']!='CONFLICT':
            continue
        sid,role=row['species'],row['role']
        last=active[sid,role]
        if last['result']=='READ':
            continue
        generation=digest=pointer=''
        try:
            if sid not in cache:
                cache[sid]=client.get('/api/v1/fish/species/'+sid+'/detail').json()
            summary,=[s for s in catalog if s['id']==sid]
            path,pointer=select(sid,role,summary,cache[sid])
            name=path.split('/')[-1]
            if pointer!=last['version'] or pointer!='c'+row['card'] or not re.fullmatch(r'v[0-9]+\.webp',name):
                raise ValueError('binding drift')
            blob=bucket.blob(f'fish-assets/fish-knowledge/{sid}/{role.lower()}/{name}')
            blob.reload(timeout=10,retry=None)
            generation=blob.generation
            if not 0<blob.size<=24<<20:
                raise ValueError('image size')
            raw=blob.download_as_bytes(if_generation_match=generation,timeout=10,retry=None)
            digest=hashlib.sha256(raw).hexdigest()
            with Image.open(io.BytesIO(raw)) as im:
                if im.width*im.height>24_000_000:
                    raise ValueError('image size')
                im.load()
            prior=previous[sid,role]
            verified=(prior.get('sha256')==digest and prior.get('generation')==generation
                      and prior.get('projection',{}).get('image_url')==path
                      and str(prior['projection']['card_id'])==row['card'])
            result='VERIFIED_REVIEW_REQUIRED' if verified else 'NEEDS_PROVENANCE'
        except Exception as exc:
            result=type(exc).__name__
        w.writerow([sid,role,pointer,generation,digest,result])
        f.flush()
