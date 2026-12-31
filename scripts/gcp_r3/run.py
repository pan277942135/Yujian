"""SSH coordinator. Persist only protected checkpoints and aggregate progress."""

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
import urllib.parse
import time
from pathlib import Path

sys.path.insert(0, "docs/backend/gcp-r3")
import preflight

REGION = "asia-east1"
SERVICE = "yujian-r3-test"
ACCOUNT = "pan277942135@gmail.com"
APIS = "run sqladmin secretmanager artifactregistry storage iam cloudresourcemanager".split()
PRICES = {
    "SQL PG15 f1-micro 10GiB SSD": [10, 25],
    "Cloud Run 0-2": [0, 10],
    "GCS 50GiB": [1, 3],
    "Artifact Registry": [0, 2],
    "Logging": [0, 3],
    "network 20GiB": [0, 8],
    "backups": [0, 3],
    "Secret Manager": [0, 1],
    "existing VM": [0, 0],
}
LIMITS = dict(
    region=REGION,
    service=SERVICE,
    instance="yujian-r3",
    db="yujian_r3",
    tier="db-f1-micro",
    sql_gib=10,
    instances=[0, 2],
    cpu=1,
    memory="1Gi",
    concurrency=4,
    public=False,
    prices_usd=PRICES,
)
stage = "start"


def mark(name):
    global stage
    stage = name
    print("R3", name, flush=True)


def command(*args, timeout=120, data=None, tries=1):
    for i in range(tries):
        p = subprocess.run(args, input=data, capture_output=True, timeout=timeout)
        if not p.returncode:
            return p.stdout.decode().strip()
        if i + 1 < tries:
            time.sleep(2**i)
    raise RuntimeError("local or cloud command failed")


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def write(path, obj):
    tmp = path.with_suffix(".new")
    tmp.write_text(json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2))
    tmp.chmod(0o600)
    tmp.replace(path)


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


class Session:
    def __init__(self, project, base):
        if (
            not re.fullmatch("[a-z][a-z0-9-]{4,28}[a-z0-9]", project)
            or project == preflight.OLD
        ):
            raise ValueError("explicit new project required")
        self.project = project
        self.folder = base / project
        self.folder.mkdir(exist_ok=True, mode=0o700)
        self.sha = command("git", "rev-parse", "HEAD")
        self.bucket = project + "-r3-media"
        self.image = "yujian-r3:" + self.sha
        self.state = read(self.folder / "state.json", {})

    def g(self, *args, **kwargs):
        return command(
            "gcloud",
            "--quiet",
            "--account=" + ACCOUNT,
            "--project=" + self.project,
            *args,
            **kwargs,
        )

    def query(self, *args, fields="json"):
        return json.loads(self.g(*args, "--format=" + fields, tries=2))

    def checkpoint(self, **fields):
        self.state.update(fields)
        write(self.folder / "state.json", self.state)

    def plan(self):
        mark("身份、目标、结算与源代次")
        if (
            ACCOUNT
            not in command(
                "gcloud", "auth", "list", "--format=value(account)"
            ).splitlines()
        ):
            raise ValueError("missing personal gcloud identity")
        project = self.query("projects", "describe", self.project)
        number = str(project["projectNumber"])
        if (
            project["projectId"] != self.project
            or number == "571785698442"
            or project["lifecycleState"] != "ACTIVE"
        ):
            raise ValueError("old project")
        billing = self.query("billing", "projects", "describe", self.project)
        if not billing.get("billingEnabled"):
            raise ValueError("billing disabled")
        enabled = set(
            self.g(
                "services", "list", "--enabled", "--format=value(config.name)"
            ).splitlines()
        )
        _, _, bucket, name = preflight.SQL.split("/", 3)
        url = (
            "https://storage.googleapis.com/storage/v1/b/"
            + bucket
            + "/o/"
            + urllib.parse.quote(name, safe="")
        )
        request = urllib.request.Request(
            url,
            headers={"Authorization": "Bearer " + self.g("auth", "print-access-token")},
        )
        with urllib.request.urlopen(request, timeout=45) as result:
            obj = json.load(result)
        source = [
            int(obj["generation"]),
            int(obj["size"]),
            obj.get("crc32c") or obj["crc32c_hash"],
        ]
        if not source[1] or not source[2]:
            raise ValueError("source metadata")
        inventory = {}
        for api, args in {
            "run": ["run", "services", "list", "--region=" + REGION],
            "storage": ["storage", "buckets", "list"],
            "artifactregistry": [
                "artifacts",
                "repositories",
                "list",
                "--location=" + REGION,
            ],
            "sqladmin": ["sql", "instances", "list"],
            "secretmanager": ["secrets", "list"],
            "iam": ["iam", "service-accounts", "list"],
        }.items():
            if api + ".googleapis.com" in enabled:
                inventory[api] = [
                    x.get("name", x.get("metadata", {}).get("name", "")).split("/")[-1]
                    for x in self.query(*args)
                ]
        for values in inventory.values():
            values.sort()
        scope = dict(
            project=self.project,
            number=number,
            identity=ACCOUNT,
            billing=digest(billing.get("billingAccountName")),
            source=source,
            settings=LIMITS,
            sha=self.sha,
            bucket=self.bucket,
            rollback="freeze private revision, no client cutover",
        )
        plan = dict(
            scope=scope,
            inventory=inventory,
            missing_apis=sorted(
                a + ".googleapis.com"
                for a in APIS
                if a + ".googleapis.com" not in enabled
            ),
        )
        write(self.folder / "plan.json", plan)
        print(
            self.project,
            number,
            REGION,
            "USD/月 11–55（低流量估算，非上限，不计赠金）",
            PRICES,
        )
        print(
            "缺少 API",
            plan["missing_apis"],
            "资源数",
            {k: len(v) for k, v in inventory.items()},
        )
        self.scope = scope
        return plan

    def connect(self):
        from google.cloud import storage
        from google.oauth2.credentials import Credentials

        def refresh(request, scopes=None):
            return self.g("auth", "print-access-token"), dt.datetime.now(
                dt.timezone.utc
            ).replace(tzinfo=None) + dt.timedelta(minutes=40)

        self.creds = Credentials(None, refresh_handler=refresh)
        self.storage = storage.Client(project=self.project, credentials=self.creds)
        self.source = self.storage.bucket(preflight.DATA.split("/")[2])

    def prepare(self, plan):
        from . import deferred, objects, restore

        self.connect()
        pin = plan["scope"]["source"]
        key = digest(plan["scope"])
        cache = read(self.folder / "prepare.json", {})
        path = self.folder / "history.jsonl"
        mark("分段下载和 CRC32C")
        _, _, bucket, name = preflight.SQL.split("/", 3)
        blob = self.storage.bucket(bucket).blob(name, generation=pin[0])
        source = objects.download(blob, pin, self.folder)
        local = objects.sha(source)
        allowed = deferred.baseline(self.folder, pin, cache, local, write)
        mark("构建非 root 镜像，断网 PG15 恢复和两次升级")
        archive = subprocess.check_output(
            ["git", "archive", "HEAD", "app", "scripts/gcp_r3"], timeout=60
        )
        command(
            "docker",
            "build",
            "-f",
            "scripts/gcp_r3/Dockerfile",
            "-t",
            self.image,
            "-",
            data=archive,
            timeout=1800,
        )
        image_id = command("docker", "image", "inspect", self.image, "--format={{.Id}}")
        if (
            cache.get("key") == key
            and cache.get("sha256") == local
            and path.exists()
            and cache.get("rows") == objects.sha(path)
        ):
            summary = cache["summary"]
        else:
            summary = restore.restore(self.folder, source, image_id, self.bucket)
            cache = dict(key=key, sha256=local, rows=objects.sha(path), summary=summary)
            write(self.folder / "prepare.json", cache)
        mark("按数据库引用核对源对象")
        manifest, totals = objects.inventory(self.source, summary["refs"])
        audit = deferred.reconcile(summary["refs"], manifest, totals, allowed, path)
        self.pending = sorted(audit["pending"])
        write(self.folder / "fish-assets-review.json", audit)
        print("鱼鉴待补", len(self.pending), "已找回", len(audit["found"]),
              "其他缺失", len(audit["blocking"]))
        write(self.folder / "manifest.json", manifest)
        write(self.folder / "inventory.json", totals)
        print(
            "恢复对账",
            summary["counts"],
            "待复核",
            summary["issues"],
            "对象",
            len(manifest),
        )
        if (
            not summary["counts"]["users"]
            or not summary["counts"]["fish_species"]
            or audit["blocking"]
        ):
            raise ValueError("incomplete baseline")
        if (
            summary["issues"]
            or sum(x[1] for x in manifest.values()) > 50 * 1024**3
            or path.stat().st_size > 2 * 1024**3
        ):
            raise ValueError("unresolved data or size exceeds estimate")
        deferred.validate(totals, self.pending)
        inputs = [plan["scope"], local, cache["rows"], manifest, image_id]
        if self.pending:
            inputs.append(self.pending)
        self.approval = digest(inputs)
        self.rows_sha = cache["rows"]
        self.summary = summary
        self.manifest = manifest
        self.totals = totals
        self.image_id = image_id

    def authorize(self, plan, mode):
        if self.state.get("approval") == self.approval:
            return
        if self.state:
            raise ValueError("scope changed")
        if any(
            "yujian-r3" in name or name == self.bucket
            for names in plan["inventory"].values()
            for name in names
        ):
            raise ValueError("existing resources require ownership review")
        print(
            "仅新建私有 R3 测试资源，启用所列 API，迁移历史副本并写入合成测试数据。无公网、训练或生产切流。"
        )
        print("授权摘要", self.approval)
        print(
            "规格",
            LIMITS,
            "备份代次",
            plan["scope"]["source"][0],
            "目标桶",
            self.bucket,
        )
        if (
            mode != "resume"
            or not sys.stdin.isatty()
            or input("确认以上项目和全部自费范围请输入项目编号，否则回车停止：").strip()
            != plan["scope"]["number"]
        ):
            raise SystemExit(5)
        again = self.plan()
        if plan != again:
            raise ValueError("plan changed")
        self.checkpoint(
            approval=self.approval,
            pending_fish_assets=len(self.pending),
            scope=plan["scope"],
            approved_apis=plan["missing_apis"],
        )


def main(mode):
    base = Path(os.environ["R3_EVIDENCE"])
    project = os.getenv("R3_PROJECT", "").strip()
    if not project:
        report = preflight.check()
        write(base / "preflight.json", report)
        print("BLOCKED 必须明确指定新项目。", PRICES)
        return 3
    session = Session(project, base)
    if mode in ("verify", "rollback"):
        from .deploy import freeze, verify

        if session.state.get("scope", {}).get("project") != project:
            return 5
        return (verify if mode == "verify" else freeze)(session)
    plan = session.plan()
    if mode == "plan":
        return 0
    if command(
        "git", "status", "--porcelain", "--untracked-files=no"
    ) or session.sha != command("git", "rev-parse", "origin/main"):
        raise ValueError("requires clean origin/main")
    session.prepare(plan)
    if mode == "prepare":
        return 0
    session.authorize(plan, mode)
    from .deploy import apply, verify

    if session.state.get("verified") and session.state.get(
        "verified"
    ) == session.state.get("revision"):
        from .deploy import service

        if (
            session.state.get("frozen")
            or service(session)["status"]["latestReadyRevisionName"]
            != session.state["verified"]
        ):
            raise ValueError("revision changed")
        print("已核对同一私有修订，复用业务验证")
        return 0
    apply(session, plan)
    try:
        verify(session)
    except Exception:
        from .deploy import freeze

        mark("验收失败，冻结测试写入")
        freeze(session)
        raise


def start(mode):
    try:
        sys.exit(main(mode))
    except Exception as e:
        result = {"stage": stage, "error": type(e).__name__, "status": "BLOCKED"}
        write(Path(os.environ["R3_EVIDENCE"]) / "blocked.json", result)
        print(result)
        sys.exit(6)
