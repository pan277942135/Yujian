"""Local review packet. Candidate bytes never leave the workspace."""
import base64
import csv
import hashlib
import html
import os
from pathlib import Path
import zipfile

root=Path(os.environ['E'])
kit=Path('docs/backend/gcp-r37')
with (root/'slots.csv').open() as f:
    slots=list(csv.DictReader(f))
page=['''<!doctype html><html lang="zh-CN"><meta charset=utf-8>
<meta name=viewport content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>渔见 AI · 待核图</title><style>
body{max-width:1100px;margin:auto;padding:24px;background:#eff5f3;color:#123b37;font:16px/1.6 system-ui}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:18px}
article{background:white;border-radius:12px;padding:16px}img{width:100%;height:290px;object-fit:contain}
small{display:block;overflow-wrap:anywhere}a{color:#006958}summary{cursor:pointer}details[open] img{height:auto}
</style><h1>渔见 AI · 鱼鉴待核图</h1>
<p>仅供核图。候选图尚未上传，原件按文件名收录在 review.zip 中。发布前请在原后台核对现行版本、角色及文案。</p><main>''']
with zipfile.ZipFile(root/'conflicts.zip') as verified, zipfile.ZipFile(root/'review.zip','w') as z:
    with (root/'conflicts.csv').open() as f:
        conflicts={(x['species'],x['role']):x for x in csv.DictReader(f) if x['result']=='OWNER_REVIEW_REQUIRED'}
    for slot in sorted(slots,key=lambda r:r['species']!='black_carp'):
        sid,role=slot['species'],slot['role']
        file=f'{sid}_{role}.webp'
        matched=conflicts.get((sid,role))
        if slot['status']=='PASS':
            continue
        if slot['action'] in ('STAGE_COVER','STAGE_ECO'):
            raw=(kit/slot['candidate']).read_bytes()
            expected=slot['candidate_sha256']
            note='新候选 · 需核图'
        elif matched and matched['pointer']=='c'+slot['card']:
            raw=verified.read(file)
            expected=matched['sha256']
            note='旧卡 '+matched['pointer']+' · 原件代次 '+matched['generation']+' · 需重新绑定'
        else:
            continue
        digest=hashlib.sha256(raw).hexdigest()
        if digest!=expected:
            raise ValueError('candidate changed')
        z.writestr(file,raw)
        url='data:image/webp;base64,'+base64.b64encode(raw).decode()
        link='https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/'+sid
        page.append(f'<article><b>{html.escape(sid)} · {html.escape(role)}</b><img loading="lazy" alt="{role}" src="{url}"><p>{note}</p><span>{file}</span><small>SHA256 {digest}</small><a href="{link}" rel="noreferrer">在后台核对</a></article>')
    z.write(root/'slots.csv','slots.csv')
    z.write(root/'conflicts.csv','conflicts.csv')
(root/'review.html').write_text(''.join(page)+'</main></html>')
print(len(page)-1,'candidates')
