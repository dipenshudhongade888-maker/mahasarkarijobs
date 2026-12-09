#!/usr/bin/env python3
"""Prepare an approval-only report of expired recruitment entries.

This script is deliberately read-only: it never edits index.html or deletes PDFs.
A listing becomes a candidate only after its lastDate plus a 2-day grace period.
"""
import json
import os
import re
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from datetime import datetime

ROOT = Path(".")
INDEX = ROOT / "index.html"
REPORT = ROOT / "expired-cleanup-report.md"
IST = ZoneInfo("Asia/Kolkata")
GRACE_DAYS = 2


def extract_job_objects(source: str):
    marker = "const JOBS = ["
    start = source.find(marker)
    if start < 0:
        raise RuntimeError("Could not find 'const JOBS = [' in index.html")
    i = start + len(marker)
    objects = []
    depth = 0
    in_string = None
    escaped = False
    obj_start = None
    while i < len(source):
        ch = source[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\\\":
                escaped = True
            elif ch == in_string:
                in_string = None
        else:
            if ch in ('"', "'", "`"):
                in_string = ch
            elif ch == "{":
                if depth == 0:
                    obj_start = i
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0 and obj_start is not None:
                    objects.append(source[obj_start:i + 1])
                    obj_start = None
            elif ch == "]" and depth == 0:
                break
        i += 1
    return objects


def js_string(obj: str, key: str):
    match = re.search(r'\\b' + re.escape(key) + r'\\s*:\\s*"((?:\\\\.|[^"\\\\])*)"', obj)
    return match.group(1) if match else None


def local_pdf_paths(obj: str):
    found = set()
    urls = re.findall(r'"([^"]+\\.pdf(?:\\?[^"]*)?)"', obj, flags=re.I)
    for value in urls:
        path = urlparse(value).path
        candidates = []
        if path.startswith("/mahasarkarijobs/"):
            candidates.append(path[len("/mahasarkarijobs/"):])
        elif path.startswith("/"):
            candidates.append(path.lstrip("/"))
        elif not path.startswith(("http://", "https://")):
            candidates.append(path)
        basename = Path(path).name
        if basename:
            candidates.extend([f"pdfs/{basename}", basename])
        for rel in candidates:
            rel = rel.split("?", 1)[0]
            if rel.lower().endswith(".pdf") and (ROOT / rel).is_file():
                found.add(rel)
    return sorted(found)


def main():
    source = INDEX.read_text(encoding="utf-8")
    today = datetime.now(IST).date()
    candidates = []
    for obj in extract_job_objects(source):
        title = js_string(obj, "title")
        last_date = js_string(obj, "lastDate")
        if not title or not last_date:
            continue
        try:
            deadline = date.fromisoformat(last_date)
        except ValueError:
            continue
        # A candidate only after the deadline day and the two full grace days.
        eligible_on = deadline + timedelta(days=GRACE_DAYS + 1)
        if today < eligible_on:
            continue
        candidates.append({
            "title": title,
            "lastDate": last_date,
            "eligibleFrom": eligible_on.isoformat(),
            "pdfFiles": local_pdf_paths(obj),
        })

    lines = [
        f"# MahaSarkariJobs — Expired recruitment cleanup review ({today.isoformat()})",
        "",
        "> **Approval required. This is a proposal only. No website entry or PDF has been changed or deleted.**",
        "",
        f"- Grace period: {GRACE_DAYS} full days after the listed last date.",
        f"- Eligible expired recruitment entries found: **{len(candidates)}**",
        "",
    ]
    if not candidates:
        lines += ["No recruitment entries have passed the grace period.", ""]
    else:
        for number, item in enumerate(candidates, 1):
            lines += [
                f"## {number}. {item['title']}",
                f"- Application last date: **{item['lastDate']}**",
                f"- Eligible for review from: {item['eligibleFrom']}",
                "- Proposed website action: remove this job record from `index.html` after approval.",
            ]
            if item["pdfFiles"]:
                lines.append("- Associated repository PDF(s) proposed for deletion after approval:")
                lines.extend([f"  - `{p}`" for p in item["pdfFiles"]])
            else:
                lines.append("- Associated repository PDF: **No matching local PDF found** (external PDF links are not deleted).")
            lines.append("")
    lines += [
        "## Approval process",
        "",
        "Review each entry and its deadline/corrigendum before approving. The user must explicitly approve in the ChatGPT conversation. Only approved entries may then be removed from the job data, along with the exact associated local PDF files. If a deadline extension or corrigendum exists, the entry must be excluded from deletion and its date corrected first. No automatic deletion is permitted by this workflow.",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    Path("expired-cleanup-report.json").write_text(
        json.dumps({"date": today.isoformat(), "graceDays": GRACE_DAYS, "candidates": candidates}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"cleanup_candidates={len(candidates)}; grace_days={GRACE_DAYS}; read_only=true")


if __name__ == "__main__":
    main()
