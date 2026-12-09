#!/usr/bin/env python3
"""Automatically remove recruitment entries after their expired display window.

Policy:
- Remove a job from the active list on its listed lastDate.
- Show it in the blurred Expired Jobs section for five calendar days, starting on lastDate.
- Remove the job and its unshared local notification PDF(s) on lastDate + 5 days.
"""
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

ROOT = Path(".")
INDEX = ROOT / "index.html"
REPORT_MD = ROOT / "expired-cleanup-report.md"
REPORT_JSON = ROOT / "expired-cleanup-report.json"
IST = ZoneInfo("Asia/Kolkata")
DELETE_ON_DAY_AFTER_LAST_DATE = 5


def extract_job_objects(source: str):
    marker = "const JOBS = ["
    start = source.find(marker)
    if start < 0:
        raise RuntimeError("Could not find const JOBS array in index.html")
    array_start = start + len(marker)
    i = array_start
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
            elif ch == "\\":
                escaped = True
            elif ch == in_string:
                in_string = None
        else:
            if ch in ('"', "'", chr(96)):
                in_string = ch
            elif ch == "{":
                if depth == 0:
                    obj_start = i
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0 and obj_start is not None:
                    objects.append((obj_start, i + 1, source[obj_start:i + 1]))
                    obj_start = None
            elif ch == "]" and depth == 0:
                return array_start, i, objects
        i += 1
    raise RuntimeError("Could not find end of JOBS array")


def js_string(obj: str, key: str):
    pattern = r'\b' + re.escape(key) + r'\s*:\s*"((?:\\.|[^"\\])*)"'
    match = re.search(pattern, obj)
    return match.group(1) if match else None


def local_pdf_paths(obj: str):
    found = set()
    values = re.findall(r'"([^"]+\.pdf(?:\?[^"]*)?)"', obj, flags=re.I)
    for value in values:
        path = urlparse(value).path
        if path.startswith("/mahasarkarijobs/"):
            rel = path[len("/mahasarkarijobs/"):]
        elif path.startswith("/pdfs/"):
            rel = path.lstrip("/")
        elif path.startswith("pdfs/"):
            rel = path
        elif not path.startswith(("http://", "https://", "/")):
            rel = path
        else:
            continue
        if rel.lower().endswith(".pdf") and (ROOT / rel).is_file():
            found.add(rel)
    return sorted(found)


def main():
    source = INDEX.read_text(encoding="utf-8")
    today = datetime.now(IST).date()
    array_start, array_end, objects = extract_job_objects(source)

    removals = []
    for start, end, obj in objects:
        title = js_string(obj, "title")
        last_date = js_string(obj, "lastDate")
        if not title or not last_date:
            continue
        if re.search(r"\bretainExpired\s*:\s*true\b", obj):
            continue
        try:
            deadline = date.fromisoformat(last_date)
        except ValueError:
            continue
        delete_on = deadline + timedelta(days=DELETE_ON_DAY_AFTER_LAST_DATE)
        if today >= delete_on:
            removals.append({
                "start": start, "end": end, "title": title,
                "lastDate": last_date, "deleteOn": delete_on.isoformat(),
                "pdfFiles": local_pdf_paths(obj),
            })

    removed_spans = {(x["start"], x["end"]) for x in removals}
    remaining_objects = [
        obj for start, end, obj in objects if (start, end) not in removed_spans
    ]
    remaining_pdf_refs = set()
    for obj in remaining_objects:
        remaining_pdf_refs.update(local_pdf_paths(obj))

    updated = source
    current_array_end = array_end
    for item in sorted(removals, key=lambda x: x["start"], reverse=True):
        start, end = item["start"], item["end"]
        next_comma = updated.find(",", end, current_array_end)
        if next_comma != -1:
            removed_length = next_comma + 1 - start
            updated = updated[:start] + updated[next_comma + 1:]
        else:
            prev_comma = updated.rfind(",", array_start, start)
            if prev_comma == -1:
                removed_length = end - start
                updated = updated[:start] + updated[end:]
            else:
                removed_length = end - prev_comma
                updated = updated[:prev_comma] + updated[end:]
        current_array_end -= removed_length

    if removals:
        INDEX.write_text(updated, encoding="utf-8")

    removed_pdfs = []
    for item in removals:
        for rel in item["pdfFiles"]:
            if rel in remaining_pdf_refs:
                continue
            path = ROOT / rel
            if path.is_file():
                path.unlink()
                removed_pdfs.append(rel)

    report = {
        "date": today.isoformat(),
        "policy": {
            "activeGraceDaysAfterLastDate": 0,
            "expiredDisplayDays": 5,
            "deleteOnDayAfterLastDate": DELETE_ON_DAY_AFTER_LAST_DATE,
        },
        "removedJobs": [
            {k: v for k, v in item.items() if k not in ("start", "end")}
            for item in removals
        ],
        "deletedPdfFiles": sorted(set(removed_pdfs)),
    }
    lines = [
        f"# MahaSarkariJobs — Automatic expired cleanup ({today.isoformat()})",
        "",
        "- Active grace period after last date: **0 days**",
        "- Blurred Expired Jobs display period: **5 days**",
        f"- Removal threshold: **lastDate + {DELETE_ON_DAY_AFTER_LAST_DATE} days**",
        f"- Removed job records: **{len(removals)}**",
        f"- Deleted local PDF files: **{len(set(removed_pdfs))}**",
        "",
    ]
    if removals:
        for n, item in enumerate(removals, 1):
            lines.append(f"{n}. **{item['title']}** — last date {item['lastDate']}; removed on/after {item['deleteOn']}.")
    else:
        lines.append("No expired entries reached the removal date today.")
    if removed_pdfs:
        lines += ["", "## Deleted PDFs"] + [f"- {p}" for p in sorted(set(removed_pdfs))]
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"removed_jobs={len(removals)}; deleted_pdfs={len(set(removed_pdfs))}; policy=0d_active_grace+5d_expired_display")


if __name__ == "__main__":
    main()
