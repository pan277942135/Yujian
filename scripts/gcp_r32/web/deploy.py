"""Single-purpose independent R3.2.3 service. Never edit the private reader."""

import base64, hashlib, json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error, urllib.parse
from pathlib import Path

P = "project-9ed80efd-dc7c-4960-b6b"
R = "asia-east1"
S = "yujian-r32-web"
SRC = "yujian-r32-admin"
sa = S + "@" + P + ".iam.gserviceaccount.com"
member = "serviceAccount:" + sa
bucket = P + "-r3-media"
host = R + "-docker.pkg.dev"
region = "--region=" + R
root = Path(os.environ["R323"])
state = root / "web.json"
st = json.loads(state.read_text()) if state.exists() else {}
owner_object = "r323-owner-approval"
keys_object = "r323-passkey-registry"
url = "https://" + S + "-675975160410." + R + ".run.app"


def save(**kw):
    st.update(kw)
    tmp = root / "web.tmp"
    tmp.write_text(json.dumps(st))
    tmp.replace(state)


def run(*args, data=None):
    print(" ".join(args[:3]), flush=True)
    p = subprocess.run(args, input=data, capture_output=True, timeout=400)
    if p.returncode:
        msg = p.stderr.decode(errors="replace")
        if args[0] == "gcloud" and "auth" not in args:
            print(msg.split("This command")[0][:360])
        raise RuntimeError(" ".join(args[:3]))
    return p.stdout.decode().strip()


def g(*args):
    return run("gcloud", *args, "--quiet", "--project=" + P)


def get(*args):
    return json.loads(g(*args, "--format=json"))


def source():
    project = get("projects", "describe", P)
    assert (
        str(project["projectNumber"]) == "675975160410"
        and project["parent"]["id"] == "922925160739"
    )
    for policy in ["run.managed.requireInvokerIam", "iam.allowedPolicyMemberDomains"]:
        d = get(
            "resource-manager",
            "org-policies",
            "describe",
            "constraints/" + policy,
            "--effective",
        )
        if policy.startswith("run"):
            assert not d["booleanPolicy"].get("enforced", False)
        else:
            assert d["listPolicy"]["allowedValues"] == [
                "is:principalSet://iam.googleapis.com/organizations/922925160739"
            ]
    info = get("run", "services", "describe", SRC, region)
    assert info["status"]["traffic"] == [
        {"percent": 100, "revisionName": SRC + "-00004-fal"}
    ]
    spec = info["spec"]["template"]["spec"]
    assert spec["serviceAccountName"] == SRC + "@" + P + ".iam.gserviceaccount.com"
    env = {
        item["name"]: item["value"]
        for item in spec["containers"][0]["env"]
        if "value" in item
    }
    assert env["BUCKET"] == bucket and env["INSTANCE"] == P + ":" + R + ":yujian-r3"
    assert set(env) == {
        "INSTANCE",
        "BUCKET",
        "OWNER",
        "OWNER_SUB",
        "MEDIA_SUB",
        "HISTORY",
    }
    assert env["OWNER_SUB"] == env["MEDIA_SUB"] and env["OWNER_SUB"]
    assert (
        g("auth", "list", "--filter=status:ACTIVE", "--format=value(account)")
        == env["OWNER"]
    )
    bindings = get("projects", "get-iam-policy", P)["bindings"]
    assert [
        b["members"]
        for b in bindings
        if b["role"] == "roles/owner" and "condition" not in b
    ] == [["user:" + env["OWNER"]]]
    assert not any(
        b["role"]
        in (
            "roles/editor",
            "roles/storage.admin",
            "roles/storage.objectAdmin",
            "roles/storage.objectUser",
        )
        for b in bindings
    )
    b = get("storage", "buckets", "describe", "gs://" + bucket)
    assert (
        b["public_access_prevention"] == "enforced" and b["uniform_bucket_level_access"]
    )
    for item in get("storage", "buckets", "get-iam-policy", "gs://" + bucket)[
        "bindings"
    ]:
        if item["role"] in (
            "roles/storage.legacyBucketOwner",
            "roles/storage.legacyObjectOwner",
        ):
            assert all(
                m.startswith(("projectOwner:", "projectEditor:"))
                for m in item["members"]
            )
        else:
            assert item["role"] in (
                "roles/storage.legacyBucketReader",
                "roles/storage.legacyObjectReader",
                "roles/storage.objectCreator",
                "roles/storage.objectViewer",
                "projects/" + P + "/roles/r323Registry",
            )
    return env


def object_meta(name, meta):
    # Owner creates a fixed zero-byte object. The runtime can never create, replace or delete it.
    token = g("auth", "print-access-token")
    endpoint = "https://storage.googleapis.com/storage/v1/b/" + bucket + "/o"
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    if name not in st:
        payload = json.dumps(
            dict(name=name, metadata=meta, cacheControl="private,no-store")
        ).encode()
        upload = (
            endpoint.replace("/storage/v1/", "/upload/storage/v1/")
            + "?uploadType=multipart&ifGenerationMatch=0"
        )
        parts = (
            b"--r323boundary\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
            + payload
            + b"\r\n--r323boundary\r\nContent-Type: application/octet-stream\r\n\r\n\r\n--r323boundary--\r\n"
        )
        req = urllib.request.Request(
            upload,
            headers={
                **headers,
                "Content-Type": "multipart/related; boundary=r323boundary",
            },
            data=parts,
        )
        with urllib.request.urlopen(req, timeout=20) as response:
            save(**{name: json.load(response)["generation"]})
    req = urllib.request.Request(endpoint + "/" + name, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as response:
        obj = json.load(response)
    assert (
        obj["generation"] == st[name]
        and obj["size"] == "0"
        and set(meta) == set(obj["metadata"])
    )
    return obj


def provision(env):
    if "uid" not in st:
        assert S not in {
            s["metadata"]["name"] for s in get("run", "services", "list", region)
        }
        save(
            uid=get(
                "iam",
                "service-accounts",
                "create",
                S,
                "--display-name=R323 browser reader",
            )["uniqueId"]
        )
        time.sleep(8)
    assert get("iam", "service-accounts", "describe", sa)["uniqueId"] == st["uid"]
    subject = hashlib.sha256(env["OWNER_SUB"].encode()).hexdigest()
    cfg = {
        owner_object: {"approve": "unapproved"},
        keys_object: {
            "registry": json.dumps(dict(subject=subject, keys={}, used=0, epoch=0))
        },
    }
    for name, meta in cfg.items():
        obj = object_meta(name, meta)
        if name == keys_object:
            assert json.loads(obj["metadata"]["registry"])["subject"] == subject
        env["GEN_" + name.replace("-", "_")] = obj["generation"]
    role = "projects/" + P + "/roles/r323Registry"
    if not st.get("custom"):
        g(
            "iam",
            "roles",
            "create",
            "r323Registry",
            "--title=R323 key metadata",
            "--permissions=storage.objects.get,storage.objects.update",
            "--stage=GA",
        )
        save(custom=True)
    assert set(
        get("iam", "roles", "describe", "r323Registry")["includedPermissions"]
    ) == {"storage.objects.get", "storage.objects.update"}
    if not st.get("iam"):
        g(
            "secrets",
            "add-iam-policy-binding",
            SRC + "-reader",
            "--member=" + member,
            "--role=roles/secretmanager.secretAccessor",
        )
        g(
            "projects",
            "add-iam-policy-binding",
            P,
            "--member=" + member,
            "--role=roles/cloudsql.client",
            '--condition=expression=resource.name.endsWith("/instances/yujian-r3"),title=r323_sql',
        )
        prefix = "projects/_/buckets/" + bucket + "/objects/"
        expr = " || ".join(
            [
                f'resource.name.startsWith("{prefix}{x}/")'
                for x in ("user_avatars", "user_catches", "fish-bside", "fish-assets")
            ]
            + [f'resource.name=="{prefix}{owner_object}"']
        )
        for title, r, condition in [
            ("r323_read", "roles/storage.objectViewer", expr),
            ("r323_registry", role, f'resource.name=="{prefix}{keys_object}"'),
        ]:
            for wait in (12, 24, 0):
                try:
                    g(
                        "storage",
                        "buckets",
                        "add-iam-policy-binding",
                        "gs://" + bucket,
                        "--role=" + r,
                        "--member=" + member,
                        "--condition=expression=" + condition + ",title=" + title,
                    )
                    break
                except RuntimeError:
                    if not wait:
                        raise
                    time.sleep(wait)
        save(iam=True)


def image():
    run("bash", "scripts/gcp_r32/web/build.sh")
    docker = ["sudo", "-n", "docker"]
    local = run(*docker, "image", "inspect", S + ":local", "--format={{.Id}}")
    repo = host + "/" + P + "/yujian-r3/" + S
    tag = repo + ":r323-" + local[7:24]
    if local != st.get("local"):
        run(*docker, "tag", local, tag)
        with tempfile.TemporaryDirectory() as cfg:
            auth = base64.b64encode(
                ("oauth2accesstoken:" + g("auth", "print-access-token")).encode()
            ).decode()
            (Path(cfg) / "config.json").write_text(
                json.dumps({"auths": {host: {"auth": auth}}})
            )
            run(*docker, "--config", cfg, "push", tag)
        save(local=local)
    digest = g(
        "artifacts",
        "docker",
        "images",
        "describe",
        tag,
        "--format=value(image_summary.digest)",
    )
    assert digest.startswith("sha256:") and len(digest) == 71
    return repo + "@" + digest


def describe():
    svc = get("run", "services", "describe", S, region)
    assert (
        svc["metadata"]["labels"]["deployment"] == S
        and svc["metadata"]["uid"] == st["service"]
    )
    assert not get("run", "services", "get-iam-policy", S, region).get("bindings")
    return svc


def deploy(env):
    if st.get("service"):
        describe()
    else:
        assert S not in {
            s["metadata"]["name"] for s in get("run", "services", "list", region)
        }
    pin = image()
    file = root / "env.json"
    file.write_text(json.dumps(env))
    if pin != st.get("deployed"):
        args = ["--no-allow-unauthenticated"] if not st.get("service") else []
        g(
            "run",
            "deploy",
            S,
            region,
            "--image=" + pin,
            "--labels=deployment=" + S,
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
            "--env-vars-file=" + str(file),
            "--set-secrets=DB_PASSWORD=" + SRC + "-reader:1",
            *args,
        )
        svc = get("run", "services", "describe", S, region)
        save(
            service=svc["metadata"]["uid"],
            deployed=pin,
            revision=svc["status"]["latestReadyRevisionName"],
        )
    svc = describe()
    assert url in json.loads(svc["metadata"]["annotations"]["run.googleapis.com/urls"])
    assert svc["spec"]["template"]["spec"]["serviceAccountName"] == sa
    assert get("run", "revisions", "describe", st["revision"], region)["status"][
        "imageDigest"
    ].endswith(pin.split("@")[1])
    if (
        svc["metadata"]["annotations"].get("run.googleapis.com/invoker-iam-disabled")
        != "true"
    ):
        g("run", "services", "update", S, region, "--no-invoker-iam-check")
    svc = describe()
    assert (
        svc["metadata"]["annotations"]["run.googleapis.com/invoker-iam-disabled"]
        == "true"
    )
    print(url, svc["status"]["traffic"])


if __name__ == "__main__":
    if not __debug__:
        sys.exit(64)
    if sys.argv[1] == "close":
        describe()
        g("run", "services", "update", S, region, "--invoker-iam-check")
    elif sys.argv[1] == "deploy":
        env = source()
        provision(env)
        deploy(env)
