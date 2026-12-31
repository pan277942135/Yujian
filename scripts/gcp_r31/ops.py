"""Checkpointed R3.1 deployment. Existing SQL, storage and R3 revisions are read-only infrastructure."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import requests

P = "project-9ed80efd-dc7c-4960-b6b"
REGION = "asia-east1"
SERVICE, OLD = "yujian-r31-mobile", "yujian-r3-test"
SA = f"{SERVICE}@{P}.iam.gserviceaccount.com"
HOST = REGION + "-docker.pkg.dev"
REPOSITORY = f"{HOST}/{P}/yujian-r3/gateway"
D = Path("docs/backend/gcp-r31")
X = Path("scripts/gcp_r31")
OUT = Path(os.environ["YJ_R31_OUT"])
ANDROID = Path(os.environ["ANDROID_ROOT"])
STATE = OUT / "checkpoint.json"
s = json.loads(STATE.read_text()) if STATE.exists() else {}
REG = ("--project=" + P, "--region=" + REGION)
IAM = ("--member=allUsers", "--role=roles/run.invoker")
docker = ["docker"]


def require(ok, code):
    if not ok:
        raise RuntimeError(code)


def record(name, data):
    tmp = OUT / (name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.chmod(0o600)
    tmp.replace(OUT / name)


def mark(event, **changes):
    s.update(changes)
    record("checkpoint.json", s)
    with (OUT / "stages").open("a") as log:
        print(int(time.time()), event, file=log)
    print(event, flush=True)


def cmd(*args, data=None, timeout=100):
    p = subprocess.run(args, input=data, capture_output=True, timeout=timeout)
    if p.returncode:
        if b"permitted customer" in p.stderr or b"FAILED_PRECONDITION" in p.stderr and b"organization policy" in p.stderr:
            raise RuntimeError("ORG_POLICY")
        match = re.search(rb"PERMISSION_DENIED|NOT_FOUND|INVALID_ARGUMENT|ALREADY_EXISTS|UNAUTHENTICATED|ACCESS_TOKEN_SCOPE_INSUFFICIENT", p.stderr)
        raise RuntimeError(Path(args[0]).name + "_" + (match[0].decode() if match else str(p.returncode)))
    return p.stdout.decode().strip()


def g(*args):
    return cmd("gcloud", "--project=" + P, "--quiet", *args, timeout=420)


def read(*args):
    return json.loads(g(*args, "--format=json"))


def run_info(name):
    return read("run", "services", "describe", name, *REG[1:])


def policy(name):
    return read("run", "services", "get-iam-policy", name, *REG[1:])


def public(obj):
    return any(m in {"allUsers", "allAuthenticatedUsers"} for b in obj.get("bindings", []) for m in b["members"])


def request(url, path="/health", private=False):
    with requests.Session() as session:
        session.trust_env = False
        headers = {"Authorization": "Bearer " + g("auth", "print-identity-token")} if private else {}
        return session.get(url + path, headers=headers, timeout=(10, 75), allow_redirects=False)


def origin(info, name):
    url = info["status"]["url"]
    require(re.fullmatch(r"https://" + name + r"-[a-z0-9-]+(?:\.[a-z0-9-]+)*\.run\.app", url), "WRONG_HOST")
    return url


def preflight():
    mark("PREFLIGHT")
    require(g("auth", "list", "--filter=status:ACTIVE", "--format=value(account)"), "NO_ACCOUNT")
    try:
        cmd("docker", "version")
    except RuntimeError:
        docker[:] = ["sudo", "-n", "docker"]
        cmd(*docker, "version")
    require(shutil.disk_usage(OUT).free > 5 << 30, "DISK")
    require((ANDROID / "gradlew").is_file(), "ANDROID_ROOT")
    record("inventory.json", json.loads(cmd(sys.executable, D / "inspect_r31.py", ".", ANDROID)))
    record("equipment.json", dict(adb=len([x for x in cmd("adb", "devices").splitlines() if x.endswith("device")]),
                                  gradle=(Path.home() / ".gradle/caches").exists()))
    baseline = json.loads((OUT.parents[1] / "gcp-r3" / P / "state.json").read_text())
    old = run_info(OLD)
    rev = old["status"]["latestReadyRevisionName"]
    require(baseline["migrated"] and rev == baseline["revision"] == baseline["verified"], "R3_DRIFT")
    url = origin(old, OLD)
    require(not public(policy(OLD)) and request(url).status_code in (401, 403), "UPSTREAM_PUBLIC")
    status = request(url, private=True)
    require(status.status_code == 200 and status.json()["revision"] == rev, "PRIVATE_READ")
    sql = read("sql", "instances", "describe", "yujian-r3")
    require(sql["region"] == REGION and sql["settings"]["ipConfiguration"]["ipv4Enabled"] is False
            and not any(x["type"] == "PRIMARY" for x in sql["ipAddresses"]), "SQL_DRIFT")
    bucket = "gs://" + P + "-r3-media"
    meta = read("storage", "buckets", "describe", bucket)
    require(meta["uniform_bucket_level_access"] and not public(read("storage", "buckets", "get-iam-policy", bucket)), "BUCKET_DRIFT")
    require(read("artifacts", "repositories", "describe", "yujian-r3", "--location="+REGION)["dockerConfig"]["immutableTags"], "REGISTRY_DRIFT")
    require(not any("serviceAccount:"+SA in b["members"] for b in read("projects", "get-iam-policy", P)["bindings"]), "EXCESS_ROLE")
    names = {x["metadata"]["name"] for x in read("run", "services", "list", *REG[1:])}
    if s.get("revision"):
        require(SERVICE in names, "MISSING_GATEWAY")
    if SERVICE in names:
        require(s.get("deploying") and s.get("image"), "SERVICE_COLLISION")
        verify_service()
    accounts = read("iam", "service-accounts", "list")
    require(s.get("creating_identity") or not any(x["email"] == SA for x in accounts), "SA_COLLISION")
    require(s.get("upstream", url) == url, "TARGET_DRIFT")
    mark("PRIVATE_BASELINE_OK", upstream=url, original_revision=rev)


def build_tag():
    files = [X / n for n in ("gateway.py", "requirements.lock", "Dockerfile")] + [D / "routes.csv"]
    fingerprint = hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()
    return files, fingerprint


def prepare():
    files, fingerprint = build_tag()
    require(s.get("source", fingerprint) == fingerprint, "IMAGE_SOURCE_DRIFT")
    tag = "yujian-r31:" + fingerprint
    if s.get("local_id"):
        require(cmd(*docker, "image", "inspect", tag, "--format={{.Id}}") == s["local_id"], "LOCAL_IMAGE_DRIFT")
        return
    mark("ISOLATED_PG15")
    os.environ["PYTHON"] = sys.executable
    test = cmd("bash", X / "local.sh", timeout=240)
    (OUT / "isolated.log").write_text(test)
    mark("BUILD")
    cmd(*docker, "build", "-f", X / "Dockerfile", "-t", tag, "-", data=subprocess.check_output(["tar", "-cf", "-", *files]), timeout=900)
    cmd(*docker, "run", "--rm", "--network=none", tag, "python", "-c", "from scripts.gcp_r31.gateway import RULES; assert len(RULES)==31")
    mark("LOCAL_OK", source=fingerprint, tag=tag, local_id=cmd(*docker, "image", "inspect", tag, "--format={{.Id}}"))


def verify_service():
    info = run_info(SERVICE)
    r = info["status"]
    spec = info["spec"]["template"]["spec"]
    container = spec["containers"][0]
    limits = container["resources"]["limits"]
    annot = info["spec"]["template"]["metadata"]["annotations"]
    require(int(annot.get("autoscaling.knative.dev/minScale", "0")) == 0
            and int(annot["autoscaling.knative.dev/maxScale"]) == 2
            and spec["containerConcurrency"] == 4 and spec["timeoutSeconds"] == 90
            and limits["cpu"] in {"1", "1000m"} and limits["memory"] == "512Mi"
            and info["metadata"]["annotations"].get("run.googleapis.com/invoker-iam-disabled", "false") == "false",
            "RESOURCE_OR_IAM_DRIFT")
    require(len(spec["containers"]) == 1 and spec["serviceAccountName"] == SA and container["image"] == s["image"]
            and {x["name"]: x.get("value") for x in container.get("env", [])} == {"R31_UPSTREAM": s["upstream"]}
            and not spec.get("volumes"), "DEPLOY_DRIFT")
    rev = r["latestReadyRevisionName"]
    require(s.get("revision", rev) == rev and any(t.get("revisionName") == rev and t.get("percent") == 100 for t in r["traffic"]), "TRAFFIC_DRIFT")
    url = origin(info, SERVICE)
    require(url == s.get("url", url), "URL_DRIFT")
    return rev, url


def rollback(rehearsal=False):
    require(s.get("deploying"), "NO_OWN_GATEWAY")
    _, url = verify_service()
    if public(policy(SERVICE)):
        g("run", "services", "remove-iam-policy-binding", SERVICE, *REG[1:], *IAM)
    assert_private(url)
    (OUT / "mobile.json").unlink(missing_ok=True)
    mark("ENTRY_CLOSED", public_verified=False, rehearsal=rehearsal, granted=False)


def assert_private(url):
    require(not public(policy(SERVICE)), "PUBLIC_POLICY")
    for pause in (0, 3, 8, 16):
        time.sleep(pause)
        if request(url).status_code in (401, 403):
            return
    raise RuntimeError("ANONYMOUS_NOT_DENIED")


def approve():
    if s.get("owner_scope") == s["source"]:
        return
    print("R3.1: asia-east1 0–2 × 1 CPU/512MiB. Registry, egress and active usage billable. "
          "Private preview, then public HTTPS allowlist and synthetic test only. " + s["local_id"])
    require(sys.stdin.isatty() and input("Owner approval [APPROVE-R31]: ") == "APPROVE-R31", "OWNER_APPROVAL_REQUIRED")
    mark("OWNER_APPROVED", owner_scope=s["source"])


def deploy():
    require(not cmd("git", "status", "--porcelain", "--", X, D), "COMMIT_GATEWAY_FIRST")
    approve()
    if not s.get("image"):
        config = OUT / "docker"
        config.mkdir(exist_ok=True, mode=0o700)
        tag = REPOSITORY + ":" + s["source"]
        dc = [*docker, "--config", config]
        try:
            cmd(*dc, "login", HOST, "-u", "oauth2accesstoken", "--password-stdin", data=g("auth", "print-access-token").encode())
            cmd(*dc, "tag", s["local_id"], tag)
            existing = read("artifacts", "docker", "images", "list", REPOSITORY, "--include-tags")
            if not any(s["source"] in r.get("tags", []) for r in existing):
                cmd(*dc, "push", tag, timeout=900)
            item = read("artifacts", "docker", "images", "describe", tag)
            digest = (item.get("image_summary") or item["imageSummary"])["digest"]
            require(re.fullmatch("sha256:[0-9a-f]{64}", digest), "IMAGE")
            cmd(*dc, "pull", REPOSITORY + "@" + digest)
            require(cmd(*dc, "inspect", "--format={{.Id}}", REPOSITORY+"@"+digest) == s["local_id"], "REGISTRY_MISMATCH")
            mark("PINNED", image=REPOSITORY+"@"+digest, backend_sha=cmd("git", "rev-parse", "HEAD"))
        finally:
            cmd(*dc, "logout", HOST)
    mark("IDENTITY", creating_identity=True)
    if not any(x["email"] == SA for x in read("iam", "service-accounts", "list")):
        g("iam", "service-accounts", "create", SERVICE, "--display-name=R31 mobile only")
    member = "serviceAccount:" + SA
    if not any(b["role"] == "roles/run.invoker" and member in b["members"] for b in policy(OLD).get("bindings", [])):
        for pause in (0, 5, 12, 25):
            time.sleep(pause)
            try:
                g("run", "services", "add-iam-policy-binding", OLD, "--role=roles/run.invoker", "--member="+member, *REG[1:])
                break
            except RuntimeError as err:
                if str(err) != "gcloud_INVALID_ARGUMENT" or pause == 25:
                    raise
    require([b["role"] for b in policy(OLD).get("bindings", []) if member in b["members"]] == ["roles/run.invoker"], "UPSTREAM_ROLE")
    if not s.get("revision"):
        existing = read("run", "services", "list", *REG[1:])
        if not any(x["metadata"]["name"] == SERVICE for x in existing):
            mark("PRIVATE_DEPLOY", deploying=True)
            g("run", "deploy", SERVICE, *REG[1:], "--service-account="+SA, "--image="+s["image"],
              "--no-allow-unauthenticated", "--min-instances=0", "--max-instances=2", "--cpu=1",
              "--memory=512Mi", "--concurrency=4", "--timeout=90s", "--cpu-throttling", "--no-cpu-boost",
              "--set-env-vars=R31_UPSTREAM="+s["upstream"])
        rev, url = verify_service()
        assert_private(url)
        for pause in (0, 7, 15, 30):
            time.sleep(pause)
            if request(url, private=True).status_code == 200:
                break
        else:
            raise RuntimeError("PRIVATE_GATEWAY")
        mark("PRIVATE_GATEWAY_OK", revision=rev, url=url)
    if not s.get("rehearsal"):
        require(request(s["url"], "/docs", True).status_code == 404 and
                request(s["url"], "/api/v1/fish/species", True).status_code == 200,
                "PRIVATE_POLICY")
        open_entry()
        rollback(rehearsal=True)
        require(request(s["upstream"], private=True).status_code == 200, "ROLLBACK_BASE")
    open_entry()


def open_entry():
    if not public(policy(SERVICE)):
        mark("OPEN_ALLOWLIST", granted=True)
        g("run", "services", "add-iam-policy-binding", SERVICE, *REG[1:], *IAM)
    for pause in (0, 3, 8, 16):
        time.sleep(pause)
        if request(s["url"]).status_code == 200:
            break
    else:
        raise RuntimeError("PUBLIC_HEALTH")


def verify():
    rev, url = verify_service()
    require(s["owner_scope"] == build_tag()[1] and public(policy(SERVICE)), "PUBLIC_SCOPE")
    sys.path.insert(0, str(D))
    from mobile_probe import Client, check
    from scripts.gcp_r3.business import exercise
    with Client(url) as client:
        check(client)
        mark("PUBLIC_READ_OK")
        require(__debug__, "ASSERTS_REQUIRED")
        require(not s.get("write_pending"), "RECONCILE_INCOMPLETE_WRITE")
        if not s.get("business"):
            mark("SYNTHETIC", write_pending=True)
            exercise(client)
            mark("BUSINESS_OK", write_pending=False, business=True)
    record("mobile.json", dict(project=P, service=SERVICE, url=url, revision=rev,
                               image_digest=s["image"].split("@")[1], backend_sha=s["backend_sha"], public_verified=True))
    mark("PUBLIC_VERIFIED", public_verified=True)


def main(mode):
    if mode == "status":
        print({k: s.get(k) for k in ("original_revision", "revision", "local_id", "business", "public_verified", "org_restricted", "android_verified")})
        return
    if mode == "rollback":
        rollback()
        preflight()
        return
    preflight()
    if mode == "plan":
        return
    if mode == "private":
        require(s.get("owner_scope") == build_tag()[1] and s.get("revision") and not s.get("public_verified"),
                "PRIVATE_PREVIEW_REQUIRED")
        require(request(s["url"], private=True).status_code == 200, "PRIVATE_GATEWAY")
        assert_private(s["url"])
        require(request(s["url"], "/api/v1/fish/species", True).status_code == 200 and
                request(s["url"], "/docs", True).status_code == 404, "PRIVATE_READS")
        mark("PRIVATE_HTTP_OK")
        return
    if mode == "resume":
        require(not s.get("org_restricted"), "ORG_POLICY")
    if mode in ("prepare", "resume"):
        prepare()
    if mode == "prepare":
        return
    try:
        if mode == "resume":
            deploy()
        verify()
    except Exception as exc:
        if s.get("granted"):
            rollback()
        if str(exc) == "ORG_POLICY":
            mark("PUBLIC_RESTRICTED", org_restricted=True)
        raise
    head = cmd("git", "-C", ANDROID, "rev-parse", "HEAD")
    if s.get("android_verified") != head:
        mark("ANDROID")
        cmd("bash", X / "android.sh", timeout=2400)
        mark("ANDROID_OK", android_verified=head)


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as exc:
        import traceback
        line = traceback.extract_tb(exc.__traceback__)[-1]
        print(Path(line.filename).name, line.lineno)
        message = str(exc) if type(exc) is RuntimeError and re.fullmatch("[A-Za-z0-9_.-]+", str(exc)) else type(exc).__name__
        mark("STOP_" + message)
        sys.exit(1)
