import base64, tempfile, os, re, sys, json, subprocess
from pathlib import Path
from provision import g, P, W, SA, WEB, member, root

host = "asia-east1-docker.pkg.dev"
region = "--region=asia-east1"
old = WEB + "-r33-daaf062d8113"
url = "https://yujian-r33-writer-675975160410.asia-east1.run.app"
docker = ["sudo", "-n", "docker"]
state = root / "owner.json"


def cmd(*args):
    return subprocess.check_output(args, text=True).strip()


def push(local, remote):
    repo = f"{host}/{P}/yujian-r3/" + remote
    iid = cmd(*docker, "inspect", "--type=image", local, "--format={{.Id}}")
    tag = repo + ":owner-" + iid[7:23]
    cmd(*docker, "tag", iid, tag)
    with tempfile.TemporaryDirectory() as cfg:
        auth = base64.b64encode(
            ("oauth2accesstoken:" + g("auth", "print-access-token")).encode()
        ).decode()
        (Path(cfg) / "config.json").write_text(
            json.dumps({"auths": {host: {"auth": auth}}})
        )
        cmd(*docker, "--config", cfg, "push", tag)
    digest = g(
        "artifacts",
        "docker",
        "images",
        "describe",
        tag,
        "--format=value(image_summary.digest)",
    )
    assert re.fullmatch("sha256:[a-f0-9]{64}", digest)
    pin = repo + "@" + digest
    assert pin in json.loads(
        cmd(*docker, "inspect", iid, "--format={{json .RepoDigests}}")
    )
    return pin


def service(name):
    obj = json.loads(g("run", "services", "describe", name, region, "--format=json"))
    assert (
        obj["spec"]["template"]["spec"]["serviceAccountName"]
        == name + "@" + P + ".iam.gserviceaccount.com"
    )
    return obj


def active():
    traffic = service(WEB)["status"]["traffic"]
    assert len(traffic) == 1 and traffic[0]["percent"] == 100
    return traffic[0]["revisionName"]


def route(src, dst):
    assert (
        active() == src and service(WEB)["status"]["latestCreatedRevisionName"] == new
    )
    g(
        "run",
        "services",
        "update-traffic",
        WEB,
        region,
        "--to-revisions=" + dst + "=100",
    )
    assert active() == dst


def writer():
    registry = json.loads(
        g(
            "storage",
            "objects",
            "describe",
            "gs://" + P + "-r3-media/r323-passkey-registry",
            "--format=json",
        )
    )
    subject = json.loads(registry["custom_fields"]["registry"])["subject"]
    assert re.fullmatch("[0-9a-f]{64}", subject)
    pin = push(W + ":local", W)
    print(pin, flush=True)
    g(
        "run",
        "deploy",
        W,
        region,
        "--image=" + pin,
        "--service-account=" + SA,
        "--no-allow-unauthenticated",
        "--network=default",
        "--subnet=default",
        "--vpc-egress=private-ranges-only",
        "--min-instances=0",
        "--max-instances=1",
        "--cpu=1",
        "--memory=1Gi",
        "--concurrency=1",
        "--timeout=120",
        "--set-secrets=DB_PASSWORD=yujian-r33-db:1,PROOF=yujian-r33-proof:1",
        "--set-env-vars=AUDIENCE="
        + url
        + ",SUBJECT="
        + subject
        + ",REGISTRY_GENERATION="
        + str(registry["generation"]),
    )
    g(
        "run",
        "services",
        "add-iam-policy-binding",
        W,
        region,
        "--role=roles/run.invoker",
        "--member=" + member(WEB),
    )
    bindings = json.loads(
        g("run", "services", "get-iam-policy", W, region, "--format=json")
    )["bindings"]
    assert bindings == [dict(role="roles/run.invoker", members=[member(WEB)])]
    assert (
        service(W)["metadata"]["annotations"].get(
            "run.googleapis.com/invoker-iam-disabled"
        )
        != "true"
    )
    assert cmd(
        "curl",
        "-sS",
        "-X",
        "POST",
        "-o",
        "/dev/null",
        "-w",
        "%{http_code}",
        url + "/execute",
    ) in ("401", "403")
    return pin


def verify():
    code = (
        Path("scripts/gcp_r32/web/live.py")
        .read_text()
        .replace("gcp-r32/browser-323", "gcp-r33")
        .replace(
            "['me','overview'",
            "['asset-history/grass_carp/GEAR','slots','me','overview'",
        )
        .replace("write/v1/assets", "write/v1/upload")
    )
    subprocess.run([sys.executable, "-c", code], check=True)


if __name__ == "__main__":
    if sys.argv[1] == "rollback":
        new = json.loads(state.read_text())["new"]
        route(new, old)
    elif sys.argv[1] == "verify":
        assert active() == json.loads(state.read_text())["new"]
        verify()
    elif sys.argv[1] == "deploy":
        assert active() == old and not state.exists()
        writer_pin = writer()
        pin = push("yujian-r33-owner:local", WEB)
        suffix = "owner-" + pin.split(":")[-1][:12]
        new = WEB + "-" + suffix
        assert active() == old
        g(
            "run",
            "services",
            "update",
            WEB,
            region,
            "--image=" + pin,
            "--revision-suffix=" + suffix,
            "--no-traffic",
            "--update-env-vars=WRITER=" + url,
            "--update-secrets=PROOF=yujian-r33-proof:1",
        )
        assert g(
            "run",
            "revisions",
            "describe",
            new,
            region,
            "--format=value(status.imageDigest)",
        ).endswith(pin.split("@")[-1])
        temp = state.with_suffix(".tmp")
        temp.write_text(json.dumps(dict(old=old, new=new, pin=pin, writer=writer_pin)))
        temp.replace(state)
        route(old, new)
        try:
            verify()
        except BaseException:
            route(new, old)
            raise
        print(new)
    else:
        sys.exit(64)
