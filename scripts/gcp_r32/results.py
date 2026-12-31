"""Record only cases with current evidence. Manual acceptance stays pending."""

import csv, json, os
from pathlib import Path

out = Path(os.environ["OUT"])
report = json.loads((out / "audit.json").read_text())
cases = list(csv.DictReader(Path("docs/backend/gcp-r32/acceptance.csv").open()))
verified = {
    "A01": "guard.py",
    "A02": "IAM anonymous and mobile rejection",
    "A07": "masked paginated users and empty nickname search",
    "A08": "per-user counts and catch filters",
    "A13": "media path and kind rejection",
}
if (out / "snapshot.json").exists():
    verified["A06"] = "snapshot.json and audit.json"
blocked = {
    "A04": "等待所有者本人浏览器确认",
    "A05": "缺未授权第二身份及撤权窗口",
    "B09": "Android 属于独立任务",
    "B10": "无真实写入对象、窗口、身份与回退授权",
}
with (out / "results.csv").open("w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow("case_id,status,environment,revision,evidence,reason".split(","))
    for case in cases:
        key = case["case_id"]
        w.writerow(
            [
                key,
                (
                    "PASS"
                    if key in verified
                    else "BLOCKED" if key in blocked else "NOT_RUN"
                ),
                "PREVIEW",
                report["revision"],
                verified.get(key, ""),
                blocked.get(key, "" if key in verified else "本次自动检查未完整覆盖"),
            ]
        )
