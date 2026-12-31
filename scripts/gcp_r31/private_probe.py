"""Private-only integration via a transient mutual-TLS ADB connection. No mobile.json or public listener."""
import secrets
import socket
import ssl
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn

from .gateway import Gateway, Upstream
from .ops import OUT, cmd, g, request, require, s, verify_service, assert_private, build_tag


class LocalCaller(Upstream):
    """Use an already authorized VM principal for the upstream. Never send it to the phone."""
    def __init__(self, url):
        from urllib.parse import urlsplit
        from types import SimpleNamespace
        self.tls = ssl.create_default_context()
        self.lock = threading.Lock()
        self.host = urlsplit(url).hostname
        self.identity = SimpleNamespace(valid=True, token=g("auth", "print-identity-token"))


def certs(root):
    for role in ("peer", "client"):
        cmd("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
            "-subj", "/CN=" + role, "-addext", "subjectAltName=IP:127.0.0.1",
            "-keyout", root / (role+".key"), "-out", root / (role+".crt"))
    cmd("openssl", "pkcs12", "-export", "-legacy", "-certpbe", "PBE-SHA1-3DES",
        "-in", root/"client.crt", "-inkey", root/"client.key", "-passout", "pass:", "-out", root/"probe.p12")


def probe(serial, package, label):
    import re
    require(re.fullmatch(r"emulator-[0-9]+", serial) and package == "com.yujian.ai.uiv2", "DEDICATED_AVD")
    require(not s.get("public_verified") and s["source"] == build_tag()[1], "DRIFT")
    assert_private(verify_service()[1])
    from .ops import origin, run_info, OLD
    url = origin(run_info(OLD), OLD)
    require(url == s["upstream"] and request(url, private=True).json()["revision"] == s["original_revision"], "OLD_SERVICE")
    require(label in ("first", "regression", "repair"), "LABEL")
    evidence = OUT / label
    evidence.mkdir(mode=0o700, exist_ok=True)
    def adb(*args, **kw):
        return cmd("adb", "-s", serial, *args, **kw)
    require(adb("shell", "getprop", "ro.build.version.sdk") == "36", "API")
    key = "r31_" + secrets.token_hex(8)
    directory = "cache/" + key
    with tempfile.TemporaryDirectory(dir=OUT) as tmp, socket.socket() as listener:
        root = Path(tmp)
        certs(root)
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        config = uvicorn.Config(Gateway(LocalCaller(url)), access_log=False, log_level="critical",
                                proxy_headers=False, lifespan="off", ssl_cert_reqs=ssl.CERT_REQUIRED,
                                ssl_ca_certs=str(root/"client.crt"), ssl_certfile=str(root/"peer.crt"),
                                ssl_keyfile=str(root/"peer.key"))
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        for _ in range(50):
            if server.started:
                break
            time.sleep(.1)
        require(server.started, "LISTENER")
        remote = adb("reverse", "tcp:0", "tcp:"+str(port))
        require(remote.isdigit(), "REVERSE")
        try:
            adb("shell", "run-as", package, "mkdir", directory)
            for n in ("probe.p12", "peer.crt"):
                adb("shell", "-T", "run-as", package, "sh", "-c", "'cat > "+directory+"/"+n+"'",
                    data=(root/n).read_bytes())
            for phase in ("live", "cold"):
                start = adb("shell", "date", "+%s")
                adb("shell", "am", "force-stop", package)
                report = adb("shell", "am", "instrument", "-w", "-e", "class",
                             "com.yujian.ai.MobileR31RuntimeTest", "-e", "synthetic", key,
                             "-e", "privatePort", remote, "-e", "phase", phase,
                             package + ".test/androidx.test.runner.AndroidJUnitRunner", timeout=480)
                (evidence / (phase+".log")).write_text(report)
                log = adb("logcat", "-d", "-T", start+".000", "-s", "R31Proof:I", "*:S")
                (evidence / (phase+".events")).write_text(log)
                require("OK (1 test)" in report and ("DETAILS" if phase=="live" else "COLD_LOGOUT") in log, "ANDROID_"+phase)
        finally:
            server.should_exit = True
            thread.join(4)
            adb("reverse", "--remove", "tcp:"+remote)
            adb("shell", "run-as", package, "rm", "-f", directory+"/probe.p12", directory+"/peer.crt")
            adb("shell", "run-as", package, "rmdir", directory)


if __name__ == "__main__":
    probe(*sys.argv[1:])
