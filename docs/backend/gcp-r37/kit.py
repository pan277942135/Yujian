"""R3.7 offline kit. Standard library only; zero cloud writes."""
import argparse
import csv
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROLES = "COVER_HERO HERO IDENTIFICATION ECO GEAR SKILL".split()
TARGET = json.loads((HERE / "targets.json").read_text())


def require(test, code):
    if not test:
        raise ValueError(code)


def rows(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as f:
        data = list(csv.DictReader(f))
    require(all(None not in x and None not in x.values() for x in data), name)
    return data


def check():
    slots = rows("slots.csv")
    ids = {r["species"] for r in slots}
    require(len(ids) == 20 and len(slots) == 120, "matrix")
    require({(r["species"], r["role"]) for r in slots} == {(s, k) for s in ids for k in ROLES}, "role mismatch")
    states = Counter(r["baseline"] for r in slots)
    require(states == dict(READ=13, NO_BIND=19, CONFLICT=68, MISSING=17, AMBIGUOUS=3), "snapshot")
    files = set()
    for r in slots:
        sid, role = r["species"], r["role"]
        require(re.fullmatch("[a-z0-9_]+", sid) and re.fullmatch("[a-f0-9]{64}",r["original_sha256"]), "source")
        require((r["source_present"] == "0") == (sid == "mud_carp" and role == "COVER_HERO"), "missing")
        pending = r["action"] in ("STAGE_COVER", "STAGE_ECO", "RESOLVE_BINDING")
        require(bool(r["candidate"]) == pending, "candidate")
        if pending:
            name = f"candidates/{sid}/{role}.webp"
            require(name == r["candidate"], name)
            raw = (HERE/name).read_bytes()
            require(raw[:4] == b"RIFF" and raw[8:12] == b"WEBP" and
                    hashlib.sha256(raw).hexdigest() == r["candidate_sha256"], name)
            files.add(HERE/name)
    require(len(files) == 38 and files == set((HERE/"candidates").rglob("*.webp")), "webp")
    cases = rows("acceptance.csv")
    require(len(cases) == len({x["id"] for x in cases}) == 42, "tests")
    routes = rows("routes.csv")
    require(len(routes) == len({(x["方法"],x["路径"]) for x in routes}) == 31, "API")
    require({r["路径"] for r in routes if r["R31_policy"] == "DENY"} ==
            {"/api/feedback/ingest","/api/v1/inference/upload"}, "denied")
    print("R37_KIT_OK 120 slots / 38 candidates / 31 routes / 42 checks")


def init(out):
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in ("acceptance", "slots"):
        dest = out / (name + ".csv")
        base = rows(name + ".csv")
        if dest.exists():
            print("RESUME", name)
            continue
        with dest.open("x", newline="") as f:
            w = csv.DictWriter(f, fieldnames=[*base[0], "status", "evidence", "build", "reason"])
            w.writeheader()
            for row in base:
                w.writerow(dict(row, status="NOT_RUN"))
        print("CREATED", name)


def report(out):
    good = True
    for name, keys in (("acceptance",["id"]), ("slots",["species","role"])):
        with (out / (name + ".csv")).open(newline="") as f:
            results = list(csv.DictReader(f))
        def key(row):
            return tuple(row[k] for k in keys)
        expected = {key(r) for r in rows(name+".csv")}
        require(len(results) == len(expected) and {key(r) for r in results} == expected, name)
        for r in results:
            require(r["status"] in {"PASS","FAIL","BLOCKED","NOT_RUN"}, "status")
            if r["status"] == "PASS":
                p = (out / r["evidence"]).resolve()
                require(p.is_relative_to(out.resolve()) and p.is_file() and p.stat().st_size and r["build"].strip(), str(key(r)))
            elif r["status"] != "NOT_RUN":
                require(r["reason"].strip(), str(key(r)))
        print(name,dict(Counter(r["status"] for r in results)))
        good &= all(r["status"] == "PASS" for r in results)
    return 0 if good else 3


def verify_config(path):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size<=4096 and
            path.stat().st_mode & 0o777 == 0o600, "config file")
    cfg=json.loads(path.read_text())
    require(cfg.get("project")==TARGET["project"] and cfg.get("service")==TARGET["gateway"]
            and cfg.get("public_verified") is True, "origin scope")
    for name,pat in {"url":r"https://yujian-r31-mobile-[a-z0-9-]+(\.[a-z0-9-]+)*\.run\.app",
                     "revision":r"yujian-r31-mobile-[0-9]{5}-[a-z0-9]+",
                     "image_digest":r"sha256:[a-f0-9]{64}", "backend_sha":"[a-f0-9]{40}"}.items():
        require(re.fullmatch(pat,cfg.get(name,"")),name)
    return cfg


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["check","init","report","config"])
    parser.add_argument("path", type=Path, nargs="?")
    args=parser.parse_args()
    if args.mode != "check" and not args.path:
        parser.error("missing path")
    if args.mode=="check": check()
    if args.mode=="init": init(args.path)
    if args.mode=="report": raise SystemExit(report(args.path))
    if args.mode=="config":
        verify_config(args.path)
        print("CONFIG_SHAPE_OK_ONLY")
