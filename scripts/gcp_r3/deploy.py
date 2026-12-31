"""Only deploy an isolated private test service. No DNS, public IAM, traffic promotion or destructive rollback."""

import secrets
import time
import json
import tempfile

import requests
from google.auth.transport.requests import AuthorizedSession
from google.cloud.sql.connector import Connector
from sqlalchemy import create_engine, text

from . import data, objects, private
from .business import exercise
from .run import LIMITS, REGION, SERVICE, command, mark, read, write

INSTANCE = LIMITS["instance"]
DB = LIMITS["db"]
REPO = "yujian-r3"
HOST = REGION + "-docker.pkg.dev"


def secret(s, key, member=None):
    name = "yujian-r3-" + key
    if name not in s.state:
        s.g(
            "secrets",
            "create",
            name,
            "--replication-policy=automatic",
            "--data-file=-",
            data=secrets.token_urlsafe(40).encode(),
        )
        s.checkpoint(**{name: True})
    if member:
        s.g(
            "secrets",
            "add-iam-policy-binding",
            name,
            "--member=" + member,
            "--role=roles/secretmanager.secretAccessor",
        )
    return name


def runtime(s):
    return "yujian-r3-mobile@" + s.project + ".iam.gserviceaccount.com"


def identity(s):
    member = "serviceAccount:" + runtime(s)
    if not s.state.get("identity"):
        s.g(
            "iam",
            "service-accounts",
            "create",
            "yujian-r3-mobile",
            "--display-name=YuJian-R3-mobile",
        )
        s.checkpoint(identity=runtime(s))
    s.g("iam", "service-accounts", "describe", runtime(s))
    s.g(
        "projects",
        "add-iam-policy-binding",
        s.project,
        "--condition=None",
        "--member=" + member,
        "--role=roles/cloudsql.client",
        tries=3,
    )
    for name in ("jwt", "feedback", "db"):
        secret(s, name, member)
    secret(s, "migration")


def media(s):
    bucket = s.storage.bucket(s.bucket)
    if not s.state.get("bucket"):
        bucket.iam_configuration.uniform_bucket_level_access_enabled = True
        bucket.iam_configuration.public_access_prevention = "enforced"
        bucket.labels = {"deployment": "yujian-r3"}
        bucket.create(location=REGION)
        s.checkpoint(bucket=s.bucket)
    bucket.reload()
    if (
        bucket.location.lower() != REGION
        or bucket.labels.get("deployment") != "yujian-r3"
        or str(bucket.project_number) != s.scope["number"]
        or not bucket.iam_configuration.uniform_bucket_level_access_enabled
        or bucket.iam_configuration.public_access_prevention != "enforced"
    ):
        raise ValueError("bucket mismatch")
    member = "serviceAccount:" + runtime(s)
    for role in ("roles/storage.objectViewer", "roles/storage.objectCreator"):
        s.g(
            "storage",
            "buckets",
            "add-iam-policy-binding",
            "gs://" + s.bucket,
            "--member=" + member,
            "--role=" + role,
        )
    previous = read(s.folder / "destinations.json", {})
    if previous and previous.keys() == s.manifest.keys():
        # Source generation and CRC are already rechecked by prepare().
        current = {b.name: objects.meta(b) for b in bucket.list_blobs(timeout=60)
                   if b.name in previous}
        if current == previous and all(
            pin[1:] == s.manifest[key][1:] for key, pin in current.items()
        ):
            print("复核并复用已传对象", len(current))
            return
    objects.transfer(s.source, bucket, s.manifest, s.totals, s.folder, s.pending)


def database(s):
    instance = private.instance(s, INSTANCE)
    settings = instance["settings"]
    if (
        instance["region"] != REGION
        or instance["databaseVersion"] != "POSTGRES_15"
        or settings["userLabels"].get("deployment") != "yujian-r3"
        or settings["tier"] != "db-f1-micro"
        or settings["connectorEnforcement"] != "REQUIRED"
        or not settings["backupConfiguration"]["enabled"]
    ):
        raise ValueError("SQL mismatch")
    s.checkpoint(instance=INSTANCE)
    mark("Cloud SQL 迁移身份与数据库")
    password = s.g("secrets", "versions", "access", "1", "--secret=yujian-r3-migration")
    if not s.state.get("migrator"):
        # Pass credentials in a TLS body, never in process arguments.
        api = AuthorizedSession(s.creds)
        base = f"https://sqladmin.googleapis.com/sql/v1beta4/projects/{s.project}"
        resp = api.post(
            f"{base}/instances/{INSTANCE}/users",
            json={"name": "r3_migration", "password": password},
            timeout=45,
        )
        if not resp.ok:
            raise RuntimeError("migration user HTTP " + str(resp.status_code))
        s.checkpoint(migrator=resp.json()["name"])
    operation = s.query("sql", "operations", "describe", s.state["migrator"])
    if operation["status"] != "DONE":
        s.g("sql", "operations", "wait", s.state["migrator"], timeout=300)
        operation = s.query("sql", "operations", "describe", s.state["migrator"])
    if operation.get("error") or operation["status"] != "DONE":
        raise ValueError("migration identity")
    app_password = s.g("secrets", "versions", "access", "1", "--secret=yujian-r3-db")
    if (
        not all(c.isalnum() or c in "_-" for c in app_password)
        or len(app_password) < 32
    ):
        raise ValueError("password format")
    mark("PG15 私网连接器、角色与事务导入")
    from google.cloud.sql.connector import IPTypes
    with Connector(credentials=s.creds, refresh_strategy="LAZY") as connector:
        def connect(name):
            return connector.connect(
                instance["connectionName"], "pg8000",
                ip_type=IPTypes.PRIVATE, timeout=30,
                user="r3_migration", password=password, db=name,
            )

        # PG15 grants CREATE in public to the DB owner. Keep ownership off r3_app.
        if not s.state.get("database"):
            for attempt in range(6):
                try:
                    admin = connect("postgres")
                    break
                except Exception:
                    if attempt == 5:
                        raise
                    time.sleep(5)
            try:
                admin.autocommit = True
                cursor = admin.cursor()
                cursor.execute("SELECT pg_get_userbyid(datdba) FROM pg_database "
                               "WHERE datname='yujian_r3'")
                existing = cursor.fetchone()
                if not existing:
                    s.checkpoint(creating_database=True)
                    cursor.execute("CREATE DATABASE yujian_r3 OWNER r3_migration")
                elif not s.state.get("creating_database") or existing[0] != "r3_migration":
                    raise ValueError("unknown database")
                s.checkpoint(database=DB)
            finally:
                admin.close()
        engine = create_engine("postgresql+pg8000://", creator=lambda: connect(DB),
                               hide_parameters=True, pool_pre_ping=True)
        try:
            with engine.begin() as c:
                c.exec_driver_sql("SET TIME ZONE 'UTC'")
                if not c.scalar(text("SELECT has_schema_privilege('public','CREATE')")):
                    raise ValueError("migration role lacks schema CREATE")
                if not c.scalar(text("SELECT 1 FROM pg_roles WHERE rolname='r3_app'")):
                    c.exec_driver_sql(
                        "CREATE ROLE r3_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD '"
                        + app_password
                        + "'"
                    )
                elif not s.state.get("app_role"):
                    raise ValueError("existing app role")
            s.checkpoint(app_role=True)
            mark("历史数据导入及行数核验")
            data.load(
                engine, s.folder / "history.jsonl", s.approval, s.summary["counts"]
            )
            mark("应用角色最小权限")
            with engine.begin() as c:
                c.exec_driver_sql("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
                c.exec_driver_sql("GRANT USAGE ON SCHEMA public TO r3_app")
                c.exec_driver_sql(
                    "GRANT SELECT, INSERT, UPDATE ON users, user_privacy_settings, fish_catches TO r3_app"
                )
                c.exec_driver_sql(
                    "GRANT SELECT, INSERT ON species_catalog, user_privacy_audit, feedback_events, inference_assets TO r3_app"
                )
                for table in data.tables():
                    c.exec_driver_sql(f'GRANT SELECT ON "{table.name}" TO r3_app')
                c.exec_driver_sql(
                    "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO r3_app"
                )
        finally:
            engine.dispose()
    s.checkpoint(migrated=True)


def push(s):
    if not s.state.get("repository"):
        repos = s.query("artifacts", "repositories", "list", "--location=" + REGION)
        exists = any(x["name"].split("/")[-1] == REPO for x in repos)
        if exists and not s.state.get("creating_repo"):
            raise ValueError("unrecognized image repository")
        if not exists:
            s.checkpoint(creating_repo=True)
            s.g(
                "artifacts", "repositories", "create", REPO,
                "--location=" + REGION, "--repository-format=docker",
                "--labels=r3-owner=" + s.approval[:24], "--immutable-tags",
            )
        details = s.query("artifacts", "repositories", "describe", REPO, "--location=" + REGION)
        if (details.get("labels", {}).get("r3-owner") != s.approval[:24]
                or not details.get("dockerConfig", {}).get("immutableTags")):
            raise ValueError("repository mismatch")
        s.checkpoint(repository=REPO)
    repo = f"{HOST}/{s.project}/{REPO}/mobile"
    tag = repo + ":" + s.sha
    if not s.state.get("image"):
        with tempfile.TemporaryDirectory(dir=s.folder) as config:
            docker = ["docker", "--config", config]
            command(
                *docker,
                "login",
                "-u",
                "oauth2accesstoken",
                "--password-stdin",
                HOST,
                data=s.g("auth", "print-access-token").encode(),
            )
            command(*docker, "tag", s.image_id, tag)
            command(*docker, "push", tag, timeout=1800, tries=2)
    metadata = s.query("artifacts", "docker", "images", "describe", tag)
    summary = metadata.get("image_summary") or metadata.get("imageSummary") or {}
    digest = summary["digest"]
    if not digest.startswith("sha256:") or len(digest) != 71:
        raise ValueError("registry digest format")
    image = repo + "@" + digest
    if s.state.get("image", image) != image:
        raise ValueError("digest changed")
    s.checkpoint(image=image)
    return image


def service(s):
    desc = s.query("run", "services", "describe", SERVICE, "--region=" + REGION)
    if (
        desc["metadata"]["labels"].get("deployment") != "yujian-r3"
        or desc["metadata"]["labels"].get("r3-owner") != s.state["approval"][:24]
        or desc["metadata"]["namespace"] != s.state["scope"]["number"]
    ):
        raise ValueError("service ownership")
    policy = s.query("run", "services", "get-iam-policy", SERVICE, "--region=" + REGION)
    if any(
        set(binding["members"]) & {"allUsers", "allAuthenticatedUsers"}
        for binding in policy.get("bindings", [])
    ):
        raise ValueError("public IAM")
    if (
        desc["metadata"]
        .get("annotations", {})
        .get("run.googleapis.com/invoker-iam-disabled")
        == "true"
    ):
        raise ValueError("IAM bypass")
    return desc


def apply(s, plan):
    if s.state.get("frozen"):
        raise ValueError("frozen")
    if s.plan()["scope"] != plan["scope"]:
        raise ValueError("input drift")
    if not set(plan["missing_apis"]) <= set(s.state["approved_apis"]):
        raise ValueError("additional APIs")
    if plan["missing_apis"]:
        s.g("services", "enable", *plan["missing_apis"], timeout=600)
    regions = s.query("run", "regions", "list")
    if REGION not in [
        x.get("locationId")
        or x.get("name", "").split("/")[-1]
        or x.get("metadata", {}).get("name")
        for x in regions
    ]:
        raise ValueError("region")
    tiers = s.query("sql", "tiers", "list")
    if not any(
        t.get("tier") == "db-f1-micro" and REGION in t.get("region", []) for t in tiers
    ):
        raise ValueError("SQL tier unavailable")
    private.configure(s)
    mark("专用运行身份与私有桶")
    identity(s)
    media(s)
    if objects.sha(s.folder / "history.jsonl") != s.rows_sha:
        raise ValueError("changed export")
    mark("隔离 PG15 和事务导入")
    database(s)
    mark("上传固定摘要镜像")
    image = push(s)
    mark("部署私有测试服务")
    if not s.state.get("revision"):
        existing = s.query("run", "services", "list", "--region=" + REGION)
        if any(item["metadata"]["name"] == SERVICE for item in existing):
            desc = service(s)
            if (not s.state.get("deploying") or
                    desc["metadata"]["labels"].get("r3-owner") != s.approval[:24]):
                raise ValueError("unexpected service")
            if desc["status"].get("latestReadyRevisionName") == desc["status"]["latestCreatedRevisionName"]:
                s.checkpoint(revision=desc["status"]["latestReadyRevisionName"])
                return
        s.checkpoint(deploying=True)
        env = dict(
            R3_PROJECT=s.project, R3_SQL_IP="PRIVATE",
            APP_GIT_COMMIT=s.sha,
            GCS_BUCKET=s.bucket,
            DB_USER="r3_app",
            DB_NAME=DB,
            CLOUD_SQL_CONNECTION_NAME=f"{s.project}:{REGION}:{INSTANCE}",
        )
        s.g(
            "run",
            "deploy",
            SERVICE,
            "--region=" + REGION,
            "--image=" + image,
            "--service-account=" + runtime(s),
            "--network=" + s.network, "--subnet=" + s.subnet,
            "--vpc-egress=private-ranges-only",
            "--execution-environment=gen2",
            "--labels=deployment=yujian-r3,r3-owner=" + s.approval[:24],
            "--no-allow-unauthenticated",
            "--min-instances=0",
            "--max-instances=2",
            "--cpu=1",
            "--memory=1Gi",
            "--concurrency=4",
            "--timeout=120",
            "--set-env-vars=" + ",".join(f"{k}={v}" for k, v in env.items()),
            "--set-secrets=USER_JWT_SECRET=yujian-r3-jwt:1,FEEDBACK_INGEST_KEY=yujian-r3-feedback:1,DB_PASSWORD=yujian-r3-db:1",
            timeout=900,
        )
        desc = service(s)
        if desc["status"].get("latestCreatedRevisionName") != desc["status"].get("latestReadyRevisionName"):
            raise ValueError("new revision not ready")
        s.checkpoint(revision=desc["status"]["latestReadyRevisionName"])


class Client(requests.Session):
    def __init__(self, s, url):
        super().__init__()
        if not url.startswith("https://") or not url.endswith(".run.app"):
            raise ValueError("Run URL")
        self.url = url
        self.headers["X-Serverless-Authorization"] = "Bearer " + s.g(
            "auth", "print-identity-token"
        )

    def request(self, method, path, **kw):
        kw.pop("allow_redirects", None)
        return super().request(
            method, self.url + path, allow_redirects=False, timeout=90, **kw
        )


def verify(s):
    mark("私有修订、镜像、运行身份与真实业务断言")
    desc = service(s)
    rev = s.state["revision"]
    status = desc["status"]
    if status["latestReadyRevisionName"] != rev or not any(
        t.get("revisionName") == rev and t.get("percent") == 100
        for t in status["traffic"]
    ):
        raise ValueError("traffic drift")
    actual = s.query("run", "revisions", "describe", rev, "--region=" + REGION)
    annotations = actual["metadata"].get("annotations", {})
    links = json.loads(annotations.get("run.googleapis.com/network-interfaces", "[]"))
    binding = s.state["direct_vpc"]
    if (annotations.get("run.googleapis.com/vpc-access-egress") != "private-ranges-only"
            or not any(x.get("network", "").split("/")[-1] == binding["vpc"]
                       and x.get("subnetwork", "").split("/")[-1] == binding["subnet"]
                       for x in links)):
        raise ValueError("Run VPC mismatch")
    if (
        actual["spec"]["serviceAccountName"] != runtime(s)
        or actual["status"]["imageDigest"] not in (
            s.state["image"], s.state["image"].split("@")[-1])
    ):
        raise ValueError("revision mismatch")
    with Client(s, status["url"]) as client:
        mark("Cloud Run 私有访问和 PG15 就绪")
        unauth = requests.get(status["url"] + "/health", allow_redirects=False, timeout=30)
        if unauth.status_code not in (401, 403):
            raise ValueError("anonymous invocation not denied")
        for attempt in range(8):
            try:
                response = client.get("/health")
            except (requests.Timeout, requests.ConnectionError):
                if attempt == 7:
                    raise
                time.sleep(6)
                continue
            if response.status_code == 200:
                break
            if response.status_code not in (429, 500, 502, 503, 504) or attempt == 7:
                raise RuntimeError("health HTTP " + str(response.status_code))
            time.sleep(6)
        health = response.json()
        if health != {"git_commit": s.state["scope"]["sha"], "revision": rev}:
            raise ValueError("health mismatch")
        if not __debug__:
            raise RuntimeError("assertions disabled")
        mark("账号头像隐私及鱼获上传、重试、回读、隔离")
        exercise(client)
        mark("鱼鉴列表与详情一致性")
        result = client.get("/api/v1/fish/species")
        result.raise_for_status()
        catalog = result.json()
        if not catalog:
            raise ValueError("empty catalog")
        for row in catalog:
            item = client.get("/api/v1/fish/species/" + row["id"] + "/detail")
            item.raise_for_status()
            detail = item.json()
            for k in ("cover_hero_image", "cover_hero_version_id", "cover_hero_status"):
                if row[k] != detail[k]:
                    raise ValueError("catalog mismatch")
    write(
        s.folder / "verified.json",
        dict(
            revision=rev,
            image=s.state["image"],
            account_and_catch="PASS",
            first_species="PASS", species_checked=len(catalog),
            pending_fish_assets=s.state.get("pending_fish_assets", 0),
        ),
    )
    url = status["url"]
    write(
        s.folder / "client-test.json",
        dict(
            android={
                k: url
                for k in (
                    "YUJIAN_API_BASE_URL",
                    "YUJIAN_FISH_KNOWLEDGE_BASE_URL",
                    "YUJIAN_FEEDBACK_BASE_URL",
                )
            },
            ios={"YUJIAN_R3_URL": url},
            access="Requires Run invoker, do not embed credentials",
        ),
    )
    s.checkpoint(verified=rev)
    print("私有测试修订业务冒烟 PASS，未切流")


def freeze(s):
    mark("冻结私有测试写入，保留新增数据")
    before = service(s)
    if s.state.get("frozen"):
        if s.state["frozen"] != before["status"]["latestReadyRevisionName"]:
            raise ValueError("revision changed")
        return
    if before["status"]["latestReadyRevisionName"] != s.state["revision"]:
        raise ValueError("unknown revision")
    s.g(
        "run",
        "services",
        "update",
        SERVICE,
        "--region=" + REGION,
        "--update-env-vars=R3_FROZEN=1",
        timeout=600,
    )
    after = service(s)
    with Client(s, after["status"]["url"]) as client:
        response = client.post("/api/v1/auth/register", json={})
        if (response.status_code != 503 or response.json().get("detail") != "writes paused"
                or client.get("/health").status_code != 200):
            raise ValueError("write freeze not verified")
    s.checkpoint(frozen=after["status"]["latestReadyRevisionName"])
