import concurrent.futures as cf
import json, os, subprocess, sys, time
from pathlib import Path

P, R, S = map(os.environ.get, ("P", "R", "S"))
D, OUT = map(lambda k: Path(os.environ[k]), ("D", "OUT"))
bucket = P + "-r3-media"


def call(*args, data=None):
    stage = " ".join(args[3:5] if args[0] == "gcloud" else args[:3])
    print(stage, flush=True)
    with (OUT / "steps").open("a") as f:
        print(int(time.time()), stage, file=f)
    result = subprocess.run(args, input=data, capture_output=True, timeout=300)
    if result.returncode:
        import re

        classes = re.findall(
            r"PERMISSION_DENIED|NOT_FOUND|FAILED_PRECONDITION|INVALID_ARGUMENT|ALREADY_EXISTS|DatabaseError|ValueError|[0-9]{5}",
            result.stderr.decode(errors="replace"),
        )
        with (OUT / "steps").open("a") as f:
            print(stage, result.returncode, classes[:2], file=f)
        raise RuntimeError(args[0] + " failed " + str(result.returncode))
    return result.stdout.decode().strip()


def g(*args, data=None):
    return call("gcloud", "--project=" + P, "--quiet", *args, data=data)


def probe(pair):
    name, args = pair
    for attempt in range(2):
        try:
            obj = json.loads(g(*args.split(), "--format=json"))
            (OUT / name).write_text(json.dumps(obj))
            return name, obj
        except Exception:
            if attempt:
                raise RuntimeError(name + " precheck failed")
            time.sleep(2)


def plan():
    call("sudo", "-n", "docker", "version")
    checks = dict(
        project="projects describe " + P,
        billing="billing projects describe " + P,
        iam="projects get-iam-policy " + P,
        apis="services list --enabled",
        sql="sql instances describe yujian-r3",
        subnet="compute networks subnets describe default --region=" + R,
        bucket="storage buckets describe gs://" + bucket,
        registry="artifacts repositories describe yujian-r3 --location=" + R,
        runs="run services list --region=" + R,
        policy="run services get-iam-policy yujian-r3-test --region=" + R,
        org="resource-manager org-policies list",
    )
    with cf.ThreadPoolExecutor(4) as pool:
        a = dict(pool.map(probe, checks.items()))
    owner = g("auth", "list", "--filter=status:ACTIVE", "--format=value(account)")
    sql = a["sql"]
    assert (
        str(a["project"]["projectNumber"]) == "675975160410"
        and a["billing"]["billingEnabled"]
    )
    assert any(
        b["role"] == "roles/owner"
        and "user:" + owner in b["members"]
        and "condition" not in b
        for b in a["iam"]["bindings"]
    )
    assert (
        sql["region"] == R
        and sql["databaseVersion"] == "POSTGRES_15"
        and sql["state"] == "RUNNABLE"
    )
    assert sql["settings"]["connectorEnforcement"] == "REQUIRED" and [
        i["type"] for i in sql["ipAddresses"]
    ] == ["PRIVATE"]
    assert sql["settings"]["ipConfiguration"]["privateNetwork"].endswith(
        "/networks/default"
    )
    assert a["subnet"]["network"].endswith("/networks/default")
    assert (
        a["bucket"]["location"].lower() == R
        and a["bucket"]["public_access_prevention"] == "enforced"
    )
    assert a["registry"]["format"] == "DOCKER"
    assert "allUsers" not in str(a["policy"]) and "allAuthenticatedUsers" not in str(
        a["policy"]
    )
    apis = {x["config"]["name"].split(".")[0] for x in a["apis"]}
    assert {"run", "sqladmin", "secretmanager", "storage", "artifactregistry"} <= apis
    print(
        "IAP",
        "iap" in apis,
        "revisions",
        [
            (x["metadata"]["name"], x["status"].get("latestReadyRevisionName"))
            for x in a["runs"]
        ],
    )
    return a, owner


import hashlib, base64, secrets, urllib.request, urllib.error

sa = S + "@" + P + ".iam.gserviceaccount.com"
member = "serviceAccount:" + sa
secret = S + "-reader"
instance = P + ":" + R + ":yujian-r3"
region = "--region=" + R
state = D / "state.json"


def save(obj):
    tmp = D / "state.tmp"
    tmp.write_text(json.dumps(obj))
    tmp.replace(state)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def get(*args):
    return json.loads(g(*args, "--format=json"))


def runinfo():
    return get("run", "services", "describe", S, region)


def policy():
    return get("run", "services", "get-iam-policy", S, region).get("bindings", [])


def check(service):
    t = service["spec"]["template"]
    ann = t["metadata"]["annotations"]
    net = json.loads(ann["run.googleapis.com/network-interfaces"])[0]
    assert all(net[k].split("/")[-1] == "default" for k in ("network", "subnetwork"))
    assert (
        t["spec"]["serviceAccountName"] == sa and t["spec"]["containerConcurrency"] == 4
    )
    assert str(ann["autoscaling.knative.dev/maxScale"]) == "1"
    assert service["metadata"]["labels"]["deployment"] == S
    assert (
        service["metadata"]["annotations"].get(
            "run.googleapis.com/invoker-iam-disabled", "false"
        )
        == "false"
    )


def verify(owner, candidate=None):
    service = runinfo()
    check(service)
    url = service["status"]["url"]
    if candidate:
        url = next(
            t["url"]
            for t in service["status"]["traffic"]
            if t.get("tag") == "r32-check" and t["revisionName"] == candidate
        )
    assert url.startswith(
        "https://" + ("r32-check---" if candidate else "") + S + "-"
    ) and url.endswith(".run.app")
    assert not policy()  # Owner access is inherited, no direct grants.
    tok = g("auth", "print-identity-token")

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    client = urllib.request.build_opener(NoRedirect)
    for name in [
        "anonymous",
        "forged",
        "me",
        "health",
        "overview",
        "users",
        "catches",
        "species",
    ]:
        headers = (
            {}
            if name == "anonymous"
            else {
                "Authorization": "Bearer " + tok,
                "X-R32-Identity": tok if name != "forged" else "bad",
            }
        )
        req = urllib.request.Request(
            url
            + "/admin/api/v1/"
            + ("me" if name in ("anonymous", "forged") else name),
            headers=headers,
        )
        try:
            with client.open(req, timeout=60) as res:
                assert name not in ("anonymous", "forged") and res.status == 200
                data = json.load(res)
                if name == "me":
                    assert data["account"] == owner and data["media"]
                    if candidate:
                        assert data["revision"] == candidate
                if name == "health":
                    assert data["ready"]
                if name == "overview":
                    (OUT / "totals").write_text(json.dumps(data))
        except urllib.error.HTTPError as e:
            if name not in ("anonymous", "forged") or e.code not in (401, 403):
                raise RuntimeError(name + " " + str(e.code))
        print(name, "PASS")
    actual = (
        next(
            t["revisionName"]
            for t in service["status"]["traffic"]
            if t.get("percent") == 100
        )
        if not candidate
        else candidate
    )
    print("PREVIEW", url, actual)


def resume(a, owner):
    scope = digest(
        json.dumps(
            [
                P,
                S,
                owner,
                sa,
                secret,
                instance,
                "read-media-v1",
                json.loads(Path("docs/backend/gcp-r32/target.json").read_text()),
            ],
            sort_keys=True,
        )
    )
    st = json.loads(state.read_text()) if state.exists() else {}
    if not st:
        if os.getenv("R32_APPROVED") != "owner-readonly-media":
            sys.exit("BLOCKED owner approval required")
        assert not any(x["metadata"]["name"] == S for x in a["runs"])
        assert not any(x["email"] == sa for x in get("iam", "service-accounts", "list"))
        assert not any(x["name"].endswith("/" + secret) for x in get("secrets", "list"))
        st = {"scope": scope}
        save(st)
    assert st["scope"] == scope
    if "service" in st:
        service = runinfo()
        assert service["metadata"]["uid"] == st["service"]
        assert not policy()
        if st.get("verified"):
            assert all(
                t["revisionName"] in (st["verified"], st["candidate"])
                for t in service["status"]["traffic"]
            )
        check(service)
        assert policy() in (
            [],
            [{"role": "roles/run.invoker", "members": ["user:" + owner]}],
        )
    else:
        assert not any(x["metadata"]["name"] == S for x in a["runs"])
    call("bash", "scripts/gcp_r32/build.sh")
    docker = ["sudo", "-n", "docker"]
    image = call(
        *docker, "image", "inspect", "yujian-r32-admin:local", "--format={{.Id}}"
    )
    if image != st.get("image"):
        host = R + "-docker.pkg.dev"
        repo = host + "/" + P + "/yujian-r3/" + S
        tag = repo + ":r32-" + image[7:23]
        call(*docker, "tag", image, tag)
        import tempfile

        with tempfile.TemporaryDirectory() as cfg:
            cli = docker + ["--config", cfg]
            auth = base64.b64encode(
                ("oauth2accesstoken:" + g("auth", "print-access-token")).encode()
            ).decode()
            (Path(cfg) / "config.json").write_text(
                json.dumps({"auths": {host: {"auth": auth}}})
            )
            call(*cli, "push", tag)
        sha = g(
            "artifacts",
            "docker",
            "images",
            "describe",
            tag,
            "--format=value(image_summary.digest)",
        )
        assert len(sha) == 71 and sha.startswith("sha256:")
        st.update(image=image, pin=repo + "@" + sha)
        save(st)
    assert (
        g(
            "artifacts",
            "docker",
            "images",
            "describe",
            st["pin"],
            "--format=value(image_summary.digest)",
        )
        == st["pin"].split("@")[1]
    )
    if "uid" not in st:
        st["uid"] = get("iam", "service-accounts", "create", S, "--display-name=" + S)[
            "uniqueId"
        ]
        save(st)
    for delay in [3, 6, 12, 0]:
        try:
            assert (
                get("iam", "service-accounts", "describe", sa)["uniqueId"] == st["uid"]
            )
            break
        except RuntimeError:
            if not delay:
                raise
            time.sleep(delay)
    if "secret" not in st:
        g(
            "secrets",
            "create",
            secret,
            "--replication-policy=automatic",
            "--data-file=-",
            data=secrets.token_urlsafe(36).encode(),
        )
        st["secret"] = True
        save(st)
    d = dict(
        instance=instance,
        create=not st.get("cards_v2"),
        release_idle=os.getenv("R32_RELEASE_IDLE") == "1" and st.get("reader"),
        pw=g("secrets", "versions", "access", "1", "--secret=" + secret),
        migration=g(
            "secrets", "versions", "access", "1", "--secret=yujian-r3-migration"
        ),
        access=g("auth", "print-access-token"),
    )
    call(
        *docker,
        "run",
        "--rm",
        "-i",
        "--network=host",
        "-v",
        str(Path(__file__).with_name("grants.py").resolve()) + ":/grants.py:ro",
        image,
        "python",
        "/grants.py",
        data=json.dumps(d).encode(),
    )
    st["reader"] = True
    st["cards_v2"] = True
    save(st)
    g(
        "secrets",
        "add-iam-policy-binding",
        secret,
        "--member=" + member,
        "--role=roles/secretmanager.secretAccessor",
    )
    g(
        "projects",
        "add-iam-policy-binding",
        P,
        "--member=" + member,
        "--role=roles/cloudsql.client",
        '--condition=expression=resource.name.endsWith("/instances/yujian-r3"),title=r32_sql',
    )
    expr = " || ".join(
        f'resource.name.startsWith("projects/_/buckets/{bucket}/objects/{x}/")'
        for x in ("user_avatars", "user_catches", "fish-bside", "fish-assets")
    )
    g(
        "storage",
        "buckets",
        "add-iam-policy-binding",
        "gs://" + bucket,
        "--member=" + member,
        "--role=roles/storage.objectViewer",
        "--condition=expression=" + expr + ",title=r32_get",
    )
    part = g("auth", "print-identity-token").split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(part + "==="))
    assert claims["email"] == owner and claims["email_verified"] is True
    hist = D.parents[1] / "gcp-r3" / P / "fish-assets-review.json"
    from history_check import inventory

    refs = inventory(hist, bucket, g("auth", "print-access-token"))
    (OUT / "historical.json").write_text(json.dumps(refs))
    params = dict(
        OWNER=owner,
        OWNER_SUB=claims["sub"],
        MEDIA_SUB=claims["sub"],
        BUCKET=bucket,
        INSTANCE=instance,
        HISTORY=json.dumps(refs),
    )
    config = OUT / "env.json"
    config.write_text(json.dumps(params))
    if st.get("deployed") != st["pin"]:
        assert not st.get("service") or st.get("verified")
        flags = ["--no-traffic", "--tag=r32-check"] if st.get("service") else []
        g(
            "run",
            "deploy",
            S,
            region,
            "--image=" + st["pin"],
            "--service-account=" + sa,
            "--network=default",
            "--subnet=default",
            "--vpc-egress=private-ranges-only",
            "--min-instances=0",
            "--max-instances=1",
            "--cpu=1",
            "--memory=512Mi",
            "--concurrency=4",
            "--port=8080",
            "--no-allow-unauthenticated",
            "--labels=deployment=" + S,
            "--env-vars-file=" + str(config),
            "--set-secrets=DB_PASSWORD=" + secret + ":1",
            *flags,
        )
        service = runinfo()
        check(service)
        st.update(
            service=service["metadata"]["uid"],
            deployed=st["pin"],
            candidate=service["status"]["latestReadyRevisionName"],
        )
        save(st)
        assert policy() in (
            [],
            [{"role": "roles/run.invoker", "members": ["user:" + owner]}],
        )
    assert get("run", "revisions", "describe", st["candidate"], region)["status"][
        "imageDigest"
    ].endswith(st["pin"].split("@")[1])
    assert not policy()
    if st.get("verified") and st["verified"] != st["candidate"]:
        try:
            verify(owner, st["candidate"])
        except Exception:
            g("run", "services", "update-traffic", S, region, "--remove-tags=r32-check")
            st["deployed"] = None
            save(st)
            raise
        g(
            "run",
            "services",
            "update-traffic",
            S,
            region,
            "--to-revisions=" + st["candidate"] + "=100",
            "--remove-tags=r32-check",
        )
    try:
        verify(owner)
    except Exception:
        if st.get("verified") != st["candidate"]:
            rollback(owner)
        raise
    if st.get("verified") != st["candidate"]:
        st.update(previous=st.get("verified"), verified=st["candidate"])
        save(st)


def rollback(owner):
    st = json.loads(state.read_text())
    service = runinfo()
    assert service["metadata"]["uid"] == st["service"]
    check(service)
    old = (
        st.get("previous")
        if st.get("candidate") == st.get("verified")
        else st.get("verified")
    )
    if old:
        assert not policy() and old.startswith(S + "-")
        assert (
            get("run", "revisions", "describe", old, region)["metadata"]["labels"][
                "serving.knative.dev/service"
            ]
            == S
        )
        g(
            "run",
            "services",
            "update-traffic",
            S,
            region,
            "--to-revisions=" + old + "=100",
        )
        st.update(verified=old, previous=None, deployed=None)
        save(st)
    else:
        if policy():
            g(
                "run",
                "services",
                "remove-iam-policy-binding",
                S,
                region,
                "--role=roles/run.invoker",
                "--member=user:" + owner,
            )
        assert not policy()
        assert get("iam", "service-accounts", "describe", sa)["uniqueId"] == st["uid"]
        g("iam", "service-accounts", "disable", sa)


def snapshot():
    st = json.loads(state.read_text())
    report = json.loads((OUT / "audit.json").read_text())
    assert st["verified"] == st["candidate"] == report["revision"]
    assert get("run", "revisions", "describe", st["verified"], region)["status"][
        "imageDigest"
    ].endswith(st["pin"].split("@")[1])
    rows = json.loads((OUT / "object-status.json").read_text())
    data = dict(
        access=g("auth", "print-access-token"),
        pw=g("secrets", "versions", "access", "1", "--secret=" + secret),
        instance=instance,
        objects={r["reference"]: r["state"] for r in rows},
    )
    result = call(
        "sudo",
        "-n",
        "docker",
        "run",
        "--rm",
        "-i",
        "--network=host",
        "-v",
        str(Path(__file__).with_name("snapshot.py").resolve()) + ":/snapshot.py:ro",
        st["image"],
        "python",
        "/snapshot.py",
        data=json.dumps(data).encode(),
    )
    values = json.loads(result)
    assert all(
        report["totals"][k] == values[k]
        for k in ("users", "catches", "species", "active_slots")
    )
    (OUT / "snapshot.json").write_text(result)
    print(values)


if __name__ == "__main__":
    if not __debug__:
        sys.exit(64)
    a, owner = plan()
    action = sys.argv[1]
    if action == "resume":
        resume(a, owner)
    elif action == "rollback":
        rollback(owner)
    elif action == "verify":
        verify(owner)
        subprocess.run([sys.executable, "scripts/gcp_r32/audit.py"], check=True)
        snapshot()
        subprocess.run([sys.executable, "scripts/gcp_r32/results.py"], check=True)
        sys.exit("BLOCKED browser and acceptance evidence required")
