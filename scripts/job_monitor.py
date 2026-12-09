#!/usr/bin/env python3
"""Discovery-only job lead monitor. Never publishes jobs to the live site."""
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape

QUERIES = [
    'Maharashtra government recruitment OR bharti OR rojgar official notification',
    'India central government recruitment OR vacancy official notification',
    'MPSC recruitment OR Maharashtra government jobs notification',
]
BASE = "https://news.google.com/rss/search?q={}&hl=en-IN&gl=IN&ceid=IN:en"
HEADERS = {"User-Agent": "MahaSarkariJobs-JobMonitor/1.0 (public recruitment discovery)"}

def fetch(query):
    url = BASE.format(urllib.parse.quote(query))
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as response:
        root = ET.fromstring(response.read())
    rows = []
    for item in root.findall("./channel/item"):
        title = unescape(item.findtext("title", "").strip())
        link = item.findtext("link", "").strip()
        source = item.find("source")
        publisher = source.text.strip() if source is not None and source.text else "Unknown publisher"
        pub = item.findtext("pubDate", "").strip()
        try:
            date = parsedate_to_datetime(pub).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        except Exception:
            date = pub or "Date unavailable"
        if title and link:
            rows.append((title, publisher, date, link))
    return rows

def main():
    unique = {}
    errors = []
    for query in QUERIES:
        try:
            for row in fetch(query):
                unique[row[3]] = row
        except Exception as exc:
            errors.append(f"{query}: {type(exc).__name__}: {exc}")

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [
        f"# MahaSarkariJobs — Daily recruitment leads ({today})",
        "",
        "> **Discovery report only.** News-search results are leads, not verified vacancies. Open the original government/commission/department notice and confirm every detail before approval. Nothing is published to the live website by this workflow.",
        "",
        f"Found **{len(unique)}** unique news leads.",
        "",
    ]
    if unique:
        for i, (title, publisher, date, link) in enumerate(sorted(unique.values(), key=lambda x: x[2], reverse=True), 1):
            lines += [f"## Lead {i}: {title}", f"- Publisher shown by news index: {publisher}", f"- Date: {date}", f"- Discovery link: {link}", "- Official source/PDF: **Not yet verified**", "- Eligibility, vacancies, and last date: **Not yet verified**", ""]
    else:
        lines += ["No leads were returned by the discovery feeds today.", ""]
    if errors:
        lines += ["## Feed errors", ""] + [f"- {e}" for e in errors] + [""]
    lines += [
        "## Approval procedure",
        "",
        "Do not publish based on this report alone. Verify the official notice and application link first. To request publication, share the report/lead in the ChatGPT conversation and explicitly approve the verified job. The live site is not modified automatically.",
        "",
    ]
    with open("job-monitor-report.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"leads={len(unique)}")

if __name__ == "__main__":
    main()
