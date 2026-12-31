"""R3.0.2 private path. No public fallback or changes to existing peerings."""
import ipaddress
import os
import re
import time
import urllib.request

from .run import REGION, mark

PSA = "servicenetworking.googleapis.com"
RANGE = "yujian-r3-psa"
PARENT = "5b522f4bf0447f4cb5a49077a6f2fbd289dd92b8"


def metadata(key):
    req = urllib.request.Request(
        "http://169.254.169.254/computeMetadata/v1/" + key,
        headers={"Metadata-Flavor": "Google"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=5) as response:
        if response.headers.get("Metadata-Flavor") != "Google":
            raise ValueError("unexpected metadata response")
        return response.read().decode().strip()


def vm_network(s):
    if metadata("project/project-id") != s.project:
        raise ValueError("VM project mismatch")
    network = metadata("instance/network-interfaces/0/network")
    parts = network.split("/")
    if len(parts) == 4 and parts[2] == "networks":
        parts.insert(2, "global")
    if (len(parts) != 5 or parts[0] != "projects"
            or parts[1] not in (s.project, s.scope["number"])
            or parts[2:4] != ["global", "networks"]
            or not re.fullmatch("[a-z][-a-z0-9]{0,62}", parts[-1])):
        raise ValueError("shared VPC requires host admin")
    return parts[-1]


def subnet(items, network):
    usable = []
    for item in items:
        if (item["network"].split("/")[-1] != network
                or item["region"].split("/")[-1] != REGION
                or item.get("purpose", "PRIVATE") not in ("PRIVATE", "PRIVATE_RFC_1918")
                or not item.get("ipCidrRange")):
            continue
        block = ipaddress.ip_network(item["ipCidrRange"])
        if block.version == 4 and block.prefixlen <= 26:
            usable.append(item["name"])
    requested = os.getenv("R3_SUBNET")
    if requested and requested in usable:
        return requested
    if not requested and len(usable) == 1:
        return usable[0]
    if not requested and network == "default" and "default" in usable:
        return "default"
    raise ValueError("select existing asia-east1 subnet /26 or larger via R3_SUBNET")


def configure(s):
    mark("私网预检 VM VPC、同区子网、Private Services Access")
    network = vm_network(s)
    link = "projects/" + s.project + "/global/networks/" + network
    sub = subnet(s.query("compute", "networks", "subnets", "list",
                         "--regions=" + REGION), network)
    binding = {"vpc": network, "subnet": sub}
    if s.state.get("direct_vpc", binding) != binding:
        raise ValueError("network scope changed")
    if not s.state.get("direct_vpc"):
        if os.getenv("R3_PRIVATE_VPC") != "1":
            raise ValueError("private networking opt-in required")
        s.checkpoint(direct_vpc=binding)
    s.network, s.subnet, s.link = network, sub, link
    enabled = s.g("services", "list", "--enabled", "--format=value(config.name)")
    if PSA not in enabled.splitlines():
        s.g("services", "enable", PSA, timeout=600)
    def connected():
        return any(x.get("reservedPeeringRanges") for x in s.query(
            "services", "vpc-peerings", "list", "--network=" + network,
            "--service=" + PSA))
    if connected():
        mark("复用现有 PSA 连接")
        return
    mark("新建专用 PSA 地址保留与连接")
    ranges = s.query("compute", "addresses", "list", "--global",
                     "--filter=name=" + RANGE)
    if not ranges:
        s.g("compute", "addresses", "create", RANGE, "--global",
            "--purpose=VPC_PEERING", "--prefix-length=16",
            "--network=" + network, "--description=yujian-r3-managed")
    addr = s.query("compute", "addresses", "describe", RANGE, "--global")
    if (not addr["network"].endswith("/" + link)
            or addr["purpose"] != "VPC_PEERING"
            or addr.get("description") != "yujian-r3-managed"):
        raise ValueError("PSA range ownership mismatch")
    s.g("services", "vpc-peerings", "connect", "--service=" + PSA,
        "--ranges=" + RANGE, "--network=" + network, timeout=900)
    for _ in range(30):
        if connected():
            return
        time.sleep(4)
    raise ValueError("PSA not ready")


def validate_sql(instance, link):
    cfg = instance["settings"]
    ips = cfg["ipConfiguration"]
    if (ips.get("ipv4Enabled") is not False
            or not ips.get("privateNetwork", "").endswith(link)
            or not any(ip["type"] == "PRIVATE" for ip in instance.get("ipAddresses", []))
            or any(ip["type"] == "PRIMARY" for ip in instance.get("ipAddresses", []))
            or cfg.get("storageAutoResize") is True
            or str(cfg["dataDiskSizeGb"]) != "10"
            or cfg.get("availabilityType") != "ZONAL"
            or not cfg.get("deletionProtectionEnabled")):
        raise ValueError("SQL private configuration mismatch")


def instance(s, name):
    mark("Cloud SQL 私网实例创建与核验")
    current = [x for x in s.query("sql", "instances", "list") if x["name"] == name]
    owner = s.approval[:24]
    if not current:
        if s.state.get("instance"):
            raise ValueError("SQL checkpoint missing in cloud")
        s.g("beta", "sql", "instances", "create", name,
            "--database-version=POSTGRES_15", "--edition=ENTERPRISE",
            "--region=" + REGION, "--tier=db-f1-micro", "--storage-type=SSD",
            "--storage-size=10", "--no-storage-auto-increase",
            "--availability-type=zonal", "--backup-start-time=18:00",
            "--labels=deployment=yujian-r3,r3-owner=" + owner,
            "--deletion-protection", "--connector-enforcement=REQUIRED",
            "--no-assign-ip", "--network=" + s.link, timeout=2400)
    for _ in range(120):
        info = s.query("sql", "instances", "describe", name)
        if info["settings"].get("userLabels", {}).get("r3-owner") != owner:
            raise ValueError("unrecognized SQL owner")
        if info["state"] == "RUNNABLE":
            validate_sql(info, s.link)
            return info
        if info["state"] != "PENDING_CREATE":
            raise ValueError("SQL not runnable")
        time.sleep(10)
    raise TimeoutError("SQL provisioning")


def compatible(old, scope, state):
    return (old.get("sha") == PARENT and dict(old, sha=scope["sha"]) == scope
            and state.get("bucket") == scope["bucket"]
            and not any(k in state for k in ("instance", "database", "migrator",
                    "migrated", "repository", "image", "revision", "frozen")))
