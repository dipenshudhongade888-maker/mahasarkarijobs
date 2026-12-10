#!/usr/bin/env python3
"""Discover official exam, admit-card, answer-key and result update leads.
Discovery only. Never publishes to the live site; verify every result on the
exam authority's own official website and original notice/result PDF.
"""
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape

PORTALS = [
    ("MPSC", "https://mpsc.gov.in/"),
    ("MPSC Online", "https://mpsconline.gov.in/"),
    ("UPSC", "https://upsc.gov.in/"),
    ("UPSC Online", "https://upsconline.nic.in/"),
    ("SSC", "https://ssc.gov.in/"),
    ("Railway Recruitment Boards", "https://www.rrbapply.gov.in/"),
    ("IBPS", "https://www.ibps.in/"),
    ("NTA", "https://www.nta.ac.in/"),
    ("Maharashtra State Examination Council", "https://www.mscepune.in/"),
    ("Maharashtra State Board", "https://mahahsscboard.in/"),
    ("Maharashtra CET Cell", "https://cetcell.mahacet.org/"),
    ("DRDO", "https://www.drdo.gov.in/"),
    ("ISRO", "https://www.isro.gov.in/"),
]
QUERIES = [
    'site:mpsc.gov.in (निकाल OR निकालपत्र OR वेळापत्रक OR परीक्षा दिनांक OR प्रवेशपत्र OR उत्तरतालिका OR जाहिरात)',
    'site:mpsconline.gov.in (निकाल OR प्रवेशपत्र OR परीक्षा OR वेळापत्रक OR उत्तरतालिका)',
    'site:upsc.gov.in (examination OR result OR admit card OR e-admit card OR timetable OR answer key)',
    'site:ssc.gov.in (result OR admit card OR examination schedule OR answer key OR notice)',
    'site:rrbapply.gov.in (result OR admit card OR exam date OR city intimation OR answer key)',
    'site:ibps.in (result OR call letter OR admit card OR examination calendar OR notification)',
    'site:nta.ac.in (result OR admit card OR examination date OR answer key OR public notice)',
    'site:mscepune.in OR site:mahahsscboard.in OR site:cetcell.mahacet.org (निकाल OR वेळापत्रक OR प्रवेशपत्र OR परीक्षा OR उत्तरतालिका)',
    'site:drdo.gov.in OR site:isro.gov.in (result OR admit card OR written test OR interview schedule OR recruitment exam)',
]
BASE = "https://news.google.com/rss/search?q={}&hl=en-IN&gl=IN&ceid=IN:en"
HEADERS = {"User-Agent": "MahaSarkariJobs-Exam-Update-Monitor/1.0"}

def fetch(query):
    url = BASE.format(urllib.parse.quote(query + " when:30d"))
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as response:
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
    unique, errors = {}, []
    for query in QUERIES:
        try:
            for row in fetch(query):
                unique[row[3]] = row
        except Exception as exc:
            errors.append(f"{query}: {type(exc).__name__}: {exc}")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [
        f"# MahaSarkariJobs — Exam, admit-card and result leads ({today})",
        "",
        "> **Discovery only — not verified updates.** Search results are leads, not proof. Confirm every item on the responsible examination authority's own official website and open the original notice/result PDF. This workflow never publishes automatically.",
        "",
        "## Official examination portals",
        "",
    ]
    lines.extend(f"- [{name}]({url})" for name, url in PORTALS)
    lines += ["", "## Potential exam / result updates", "", f"Found **{len(unique)}** unique search-index leads in the last 30 days.", ""]
    if unique:
        for i, (title, publisher, date, link) in enumerate(sorted(unique.values(), key=lambda x: x[2], reverse=True), 1):
            lines += [
                f"### Lead {i}: {title}",
                f"- Search publisher: {publisher}",
                f"- Date: {date}",
                f"- Discovery link: {link}",
                "- Official authority page and matching notice/result PDF: **VERIFY REQUIRED**",
                "- Update type (exam date / timetable / admit card / answer key / result / merit list / interview): **CLASSIFY AFTER OPENING THE OFFICIAL NOTICE**",
                "- Affected exam, year, stage, post and candidate group: **VERIFY**",
                "- Final status: **UNVERIFIED — do not publish yet**",
                "",
            ]
    else:
        lines += ["No potential updates were returned by the feeds today. This does not prove that no official update was issued.", ""]
    if errors:
        lines += ["## Feed errors", ""] + [f"- {e}" for e in errors] + [""]
    lines += [
        "## Mandatory review rules",
        "",
        "1. Open the examination authority's own official website and locate the exact notice, result, admit card or schedule.",
        "2. Confirm exam name, year, stage, post, notice number, publish date, candidate group and any revised/cancelled status.",
        "3. Link only to official notices, result PDFs or official login portals. Never use third-party download links.",
        "4. Distinguish provisional answer keys from final answer keys, result from scorecard, and exam-city intimation from admit card.",
        "5. If official confirmation is unavailable, mark UNVERIFIED and do not publish.",
        "6. Send verified summaries for the user's approval. No automatic website publishing, file edits or deployment.",
        "",
    ]
    with open("exam-update-report.md", "w", encoding="utf-8") as f:
        f.write("\\n".join(lines) + "\\n")
    print(f"leads={len(unique)}; official_portals={len(PORTALS)}; feed_errors={len(errors)}")

if __name__ == "__main__":
    main()
