"""Check the installed payload, not just Gradle task success."""
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

mode=sys.argv[1]
bundle=Path(sys.argv[2])
android=Path(os.environ['ANDROID_ROOT'])
receipt=Path(os.environ['E'])/'mobile.json'
if mode in ('delivery','web-qa'):
    config=json.loads(receipt.read_text())
    url,sha=config['url'],config['backend_sha']
    if not config['public_verified'] or not sha:
        raise ValueError('missing public verification')
elif mode=='private-test':
    url,sha='https://yujian-r31-mobile-g5jwioga4q-de.a.run.app',''
else:
    raise ValueError('unknown mode')
for module in ['app','application-core']:
    source,=(android/module/'build/generated/source/buildConfig/debug').rglob('BuildConfig.java')
    text=source.read_text()
    for key,value in {'USER_API_BASE_URL':url,'FISH_KNOWLEDGE_BASE_URL':url,'FEEDBACK_BASE_URL':url,
                      'MOBILE_BACKEND_SHA':sha,'FEEDBACK_INGEST_KEY':''}.items():
        if f'{key} = "{value}";' not in text:
            raise ValueError(module+' '+key)
apk=bundle/'app.apk'
with zipfile.ZipFile(apk) as z:
    seen=False
    for name in z.namelist():
        if name.endswith('.dex'):
            data=z.read(name)
            if any(marker in data for marker in [b'81.71.1.11',b'yujian-r3-test-',b'BEGIN PRIVATE KEY',b'X-Serverless-Authorization']):
                raise ValueError('unexpected private or legacy endpoint')
            seen |= url.encode() in data
    if not seen:
        raise ValueError('missing endpoint')
tool=sorted(Path(os.environ['ANDROID_HOME']).glob('build-tools/*/aapt'))[-1]
badging=subprocess.check_output([tool,'dump','badging',apk],text=True)
if not re.match("package: name='com.yujian.ai.uiv2' ",badging):
    raise ValueError('package')
for line in badging.splitlines():
    if line.startswith(('package:', 'native-code:','sdkVersion:','targetSdkVersion:')):
        print(line)
print(mode,url,sha or 'private instrumentation only',apk.stat().st_size)
