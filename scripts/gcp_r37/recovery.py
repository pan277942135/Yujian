"""Restore the two approved synthetic catches on a clean Android OS user over transient mTLS."""
import json
import secrets
import socket
import ssl
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from scripts.gcp_r31 import ops
from scripts.gcp_r31.private_probe import LocalCaller, Gateway, certs

out=ops.OUT
package='com.yujian.ai.uiv2'
serial='emulator-5636'


def adb(*args,**kw):
    return ops.cmd('adb','-s',serial,*args,**kw)


def run(provision=False):
    ops.require(adb('emu','avd','name').splitlines()[0]=='R37_A','device drift')
    ops.s.update(json.loads((out.parent/'gcp-r31/20261231T085800Z/checkpoint.json').read_text()))
    ops.assert_private(ops.verify_service()[1])
    ops.require(ops.build_tag()[1]==ops.s['source'],'source drift')
    url=ops.origin(ops.run_info(ops.OLD),ops.OLD)
    ops.require(url==ops.s['upstream'] and ops.request(url,private=True).json()['revision']==ops.s['original_revision'],'upstream drift')
    accounts=[json.loads((out/('private-'+name+'.json')).read_text()) for name in ('a','b')]
    key='r31_'+secrets.token_hex(8)
    if provision:
        uid='0'
    else:
        marker=out/'secondary-user'
        if not marker.exists():
            result=adb('shell','pm','create-user','R37_B')
            ops.require(result.startswith('Success:'),'create user')
            marker.write_text(result.split()[-1])
        uid=marker.read_text().strip()
        ops.require(uid.isdecimal() and int(uid)>0 and 'UserInfo{'+uid+':R37_B:' in adb('shell','pm','list','users'),'wrong user')
        adb('shell','am','start-user','-w',uid,timeout=180)
        for name in (package,package+'.test'):
            adb('shell','cmd','package','install-existing','--user',uid,name)
    directory='cache/'+key
    shell=['shell','-T','run-as',package,'--user',uid]
    with tempfile.TemporaryDirectory(dir=out) as tmp,socket.socket() as listener:
        root=Path(tmp)
        certs(root)
        listener.bind(('127.0.0.1',0))
        config=uvicorn.Config(Gateway(LocalCaller(url)),access_log=False,log_level='critical',
            proxy_headers=False,lifespan='off',ssl_cert_reqs=ssl.CERT_REQUIRED,
            ssl_ca_certs=str(root/'client.crt'),ssl_certfile=str(root/'peer.crt'),ssl_keyfile=str(root/'peer.key'))
        server=uvicorn.Server(config)
        thread=threading.Thread(target=server.run,kwargs={'sockets':[listener]},daemon=True)
        thread.start()
        for _ in range(100):
            if server.started:
                break
            time.sleep(.1)
        ops.require(server.started,'listener')
        remote=adb('reverse','tcp:0','tcp:'+str(listener.getsockname()[1]))
        ops.require(remote.isdigit(),'reverse')
        try:
            adb(*shell,'mkdir',directory)
            for name in ('probe.p12','peer.crt'):
                adb(*shell,'sh','-c',"'cat > "+directory+'/'+name+"'",data=(root/name).read_bytes())
            if provision:
                start=adb('shell','date','+%s')
                report=adb('shell','am','instrument','-w','-e','class','com.yujian.ai.R37QaSessionTest',
                           '-e','synthetic',key,'-e','privatePort',remote,
                           package+'.test/androidx.test.runner.AndroidJUnitRunner',timeout=180)
                (out/'qa-session.log').write_text(report)
                log=adb('logcat','-d','-T',start+'.000','-s','R31Proof:I','*:S')
                ops.require('OK (1 test)' in report and 'QA_KEYSTORE_RESTORED' in log,'QA session')
                print('QA_KEYSTORE_RESTORED')
                return
            adb(*shell,'mkfifo',directory+'/login')
            with subprocess.Popen(['adb','-s',serial,*shell,'sh','-c',"'timeout 90 sh -c \"cat > "+directory+"/login\"'"],
                                  stdin=subprocess.PIPE,stdout=subprocess.DEVNULL) as writer:
                writer.stdin.write(json.dumps(accounts).encode()+b'\n')
                writer.stdin.close()
                start=adb('shell','date','+%s')
                report=adb('shell','am','instrument','--user',uid,'-w','-e','class','com.yujian.ai.MobileR31RuntimeTest',
                           '-e','synthetic',key,'-e','privatePort',remote,'-e','phase','restore',
                           package+'.test/androidx.test.runner.AndroidJUnitRunner',timeout=240)
                (out/'restore.log').write_text(report)
                log=adb('logcat','-d','-T',start+'.000','-s','R31Proof:I','*:S')
                (out/'restore.events').write_text(log)
                ops.require('OK (1 test)' in report and 'RESTORE_TWO_ISOLATED' in log,'restore')
                print('PRIVATE_RESTORE_PASS',uid)
        finally:
            server.should_exit=True
            thread.join(5)
            adb('reverse','--remove','tcp:'+remote)
            adb(*shell,'rm','-f',*[directory+'/'+n for n in ('probe.p12','peer.crt','login')])
            adb(*shell,'rmdir',directory)


if __name__=='__main__':
    import sys
    run(sys.argv[1:]==["provision"])
