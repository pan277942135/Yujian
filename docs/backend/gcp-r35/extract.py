"""Extract the embedded images into a private temporary preview-only directory."""
import base64,json
from prepare import prepare
p=prepare()
s=p.read_text(encoding='utf8')
F,B=[json.JSONDecoder().raw_decode(s.split(k,1)[1])[0] for k in ('const F=',',B=')]
out=p.parent/'preview_only'
def save(key,url):
    path=(out/(key+'.webp')).resolve()
    if out not in path.parents:raise ValueError(key)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(base64.b64decode(url.split(',')[1],validate=True))
for f in F:
    save('still/'+f['id'],f['img'])
    for role,a in zip('COVER_HERO HERO IDENTIFICATION ECO GEAR SKILL'.split(),f['assets']):
        if a:save('guide/'+f['id']+'/'+role,a[0])
for k,_,_,_,url,_ in B:save('badge/'+k,url)
assert len(list(out.rglob('*.webp')))==229
print(out)
