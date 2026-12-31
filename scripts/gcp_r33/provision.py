import json, subprocess, secrets, sys, os
from pathlib import Path

os.umask(0o077)
P = "project-9ed80efd-dc7c-4960-b6b"
W = "yujian-r33-writer"
WEB = "yujian-r32-web"
SA = W + "@" + P + ".iam.gserviceaccount.com"
root = Path.home() / "yujian-backend/evidence/gcp-r33"


def g(*args, data=None):
    return (
        subprocess.check_output(
            ["gcloud", "--quiet", "--project=" + P, *args], input=data
        )
        .decode()
        .strip()
    )


def member(name):
    return "serviceAccount:" + name + "@" + P + ".iam.gserviceaccount.com"


def setup():
    assert (
        g("projects", "describe", P, "--format=value(projectNumber)") == "675975160410"
    )
    if (
        SA
        not in g(
            "iam", "service-accounts", "list", "--format=value(email)"
        ).splitlines()
    ):
        g("iam", "service-accounts", "create", W)
    for name in ("yujian-r33-db", "yujian-r33-proof"):
        if name not in [
            s.split("/")[-1]
            for s in g("secrets", "list", "--format=value(name)").splitlines()
        ]:
            g(
                "secrets",
                "create",
                name,
                "--replication-policy=automatic",
                "--data-file=-",
                data=secrets.token_urlsafe(40).encode(),
            )
        for svc in ([W, WEB] if name.endswith("proof") else [W]):
            g(
                "secrets",
                "add-iam-policy-binding",
                name,
                "--role=roles/secretmanager.secretAccessor",
                "--member=" + member(svc),
            )
    subprocess.run(["bash", "scripts/gcp_r33/db.sh", "grant"], check=True)
    g(
        "projects",
        "add-iam-policy-binding",
        P,
        "--member=" + member(W),
        "--role=roles/cloudsql.client",
        '--condition=expression=resource.name.endsWith("/instances/yujian-r3"),title=r33_sql',
    )
    prefix = "projects/_/buckets/" + P + "-r3-media/objects/"
    roles = g("iam", "roles", "list", "--format=value(name)").splitlines()
    for op, condition in [
        (
            "get",
            f'resource.name.startsWith("{prefix}fish-assets/") || resource.name=="{prefix}r323-passkey-registry"',
        ),
        ("create", f'resource.name.startsWith("{prefix}fish-assets/fish-knowledge/")'),
    ]:
        role = "r33" + op
        full = "projects/" + P + "/roles/" + role
        perm = "storage.objects." + op
        if full not in roles:
            g(
                "iam",
                "roles",
                "create",
                role,
                "--title=" + role,
                "--permissions=" + perm,
                "--stage=GA",
            )
        assert (
            g("iam", "roles", "describe", role, "--format=value(includedPermissions)")
            == perm
        )
        if full not in roles:
            import time

            time.sleep(30)
        g(
            "storage",
            "buckets",
            "add-iam-policy-binding",
            "gs://" + P + "-r3-media",
            "--member=" + member(W),
            "--role=" + full,
            "--condition=expression=" + condition + ",title=" + role,
        )
    print("R33 service permissions ready")


if __name__ == "__main__":
    setup()
