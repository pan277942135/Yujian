"""Only isolated, deterministic checks may be reused. External probes always run."""
from pathlib import Path
import hashlib
import json
import os
import subprocess

root=Path(os.environ['E'])
stamp=root/'isolated.json'
records=json.loads(stamp.read_text()) if stamp.exists() else {}
cases={
    'web': (['app/admin_r32','app/admin_r33','scripts/gcp_r33','scripts/gcp_r32/web',
             'app/fish_knowledge','scripts/gcp_r37/target.py','docs/backend/gcp-r37/targets.json'],
            [['python3','scripts/gcp_r33/unified_ui_test.py'],['bash','scripts/gcp_r33/owner_test.sh']]),
    'mobile': (['app','scripts/gcp_r31','scripts/gcp_r3/business.py','docs/backend/gcp-r31/routes.csv',
                'tests/test_fish_knowledge_assets_v13_public.py','tests/test_fish_knowledge_public_media_access.py',
                'tests/test_user_catch_mvp.py','requirements.txt'],
               [['bash','scripts/gcp_r31/local.sh'],[os.environ['PYTHON'],'-m','pytest','-q',
                'tests/test_fish_knowledge_assets_v13_public.py','tests/test_fish_knowledge_public_media_access.py']])
}
for name,(paths,commands) in cases.items():
    h=hashlib.sha256(Path(__file__).read_bytes())
    for path in sorted(subprocess.check_output(['git','ls-files','--',*paths],text=True).splitlines()):
        h.update(path.encode()+b'\0'+hashlib.sha256(Path(path).read_bytes()).digest())
    for path in ['deployment.json','private-slots.csv']:
        if (root/path).exists():
            h.update((root/path).read_bytes())
    log=root/('checks-'+name+'.log')
    if (log.exists() and records.get(name)==[h.hexdigest(),hashlib.sha256(log.read_bytes()).hexdigest()]):
        print(name,'reuse isolated PASS')
        continue
    with log.open('w') as stream:
        for command in commands:
            subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT,check=True)
    records[name]=[h.hexdigest(),hashlib.sha256(log.read_bytes()).hexdigest()]
    tmp=stamp.with_suffix('.tmp')
    tmp.write_text(json.dumps(records))
    tmp.replace(stamp)
    print(name,'isolated PASS')
