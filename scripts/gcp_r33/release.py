"""Only the existing Web service. Keep DB, IAM, credentials and network unchanged."""

import base64, json, os, re, subprocess, sys, tempfile
from pathlib import Path

root = Path.home() / "yujian-backend/evidence/gcp-r33"
state = root / "web.json"
project = "project-9ed80efd-dc7c-4960-b6b"
service = "yujian-r32-web"
old = service + "-00001-5wf"
region = "--region=asia-east1"
host = "asia-east1-docker.pkg.dev"
repo = f"{host}/{project}/yujian-r3/{service}"
docker = ["sudo", "-n", "docker"]


def cmd(*args):
    return subprocess.check_output(args, text=True).strip()


def g(*args):
    return cmd("gcloud", "--project=" + project, *args)


def svc():
    data = json.loads(
        g("run", "services", "describe", service, region, "--format=json")
    )
    spec = data["spec"]["template"]["spec"]
    assert (
        spec["serviceAccountName"]
        == service + "@" + project + ".iam.gserviceaccount.com"
    )
    traffic = data["status"]["traffic"]
    assert len(traffic) == 1 and traffic[0]["percent"] == 100
    return traffic[0]["revisionName"], data["status"]["latestCreatedRevisionName"]


def route(expected, target):
    current, latest = svc()
    assert current == expected and latest == new
    g(
        "run",
        "services",
        "update-traffic",
        service,
        region,
        "--to-revisions=" + target + "=100",
    )
    assert svc()[0] == target


def verify():
    path = root / "anonymous.py"
    code = (
        Path("scripts/gcp_r32/web/live.py")
        .read_text()
        .replace("gcp-r32/browser-323", "gcp-r33")
        .replace("['me','overview'", "['slots','me','overview'")
        .replace("write/v1/assets", "write/v1/upload")
    )
    path.write_text(code)
    subprocess.run([sys.executable, str(path)], check=True)


action = sys.argv[1]
if action == "deploy":
    assert svc() == (old, old) and not state.exists()
    local = cmd(
        *docker, "image", "inspect", "yujian-r33-read:local", "--format={{.Id}}"
    )
    suffix = "r33-" + local[7:19]
    tag = repo + ":" + suffix
    new = service + "-" + suffix
    cmd(*docker, "tag", local, tag)
    with tempfile.TemporaryDirectory() as temp:
        auth = base64.b64encode(
            ("oauth2accesstoken:" + g("auth", "print-access-token")).encode()
        ).decode()
        (Path(temp) / "config.json").write_text(
            json.dumps({"auths": {host: {"auth": auth}}})
        )
        cmd(*docker, "--config", temp, "push", tag)
    digest = g(
        "artifacts",
        "docker",
        "images",
        "describe",
        tag,
        "--format=value(image_summary.digest)",
    )
    assert re.fullmatch("sha256:[0-9a-f]{64}", digest)
    assert repo + "@" + digest in json.loads(
        cmd(*docker, "inspect", local, "--format={{json .RepoDigests}}")
    )
    assert svc() == (old, old)
    g(
        "run",
        "services",
        "update",
        service,
        region,
        "--image=" + repo + "@" + digest,
        "--revision-suffix=" + suffix,
        "--no-traffic",
    )
    assert svc() == (old, new)
    assert g(
        "run",
        "revisions",
        "describe",
        new,
        region,
        "--format=value(status.imageDigest)",
    ).endswith(digest)
    tmp = state.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(new=new, old=old, digest=digest)))
    tmp.replace(state)
    print(new, digest, flush=True)
    route(old, new)
    try:
        verify()
    except BaseException:
        route(new, old)
        raise
elif action in ("verify", "rollback"):
    new = json.loads(state.read_text())["new"]
    assert re.fullmatch(service + "-r33-[0-9a-f]{12}", new)
    if action == "rollback":
        route(new, old)
    else:
        assert svc() == (new, new)
        verify()
else:
    sys.exit(64)
