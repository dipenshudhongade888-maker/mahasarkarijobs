#!/usr/bin/env python3
"""Official-source recruitment lead monitor. Discovery only; never publishes jobs."""
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape

# Curated first-party portals. Not every site exposes an RSS feed or API.
PORTALS = [
    ("MPSC", "https://mpsc.gov.in/"),
    ("MPSC Online Application", "https://mpsconline.gov.in/"),
    ("Maharashtra Government", "https://www.maharashtra.gov.in/"),
    ("MahaSwayam Notifications", "https://www.mahaswayam.gov.in/view_notification"),
    ("Maharashtra Police", "https://www.mahapolice.gov.in/"),
    ("Maharashtra DTE", "https://dte.maharashtra.gov.in/"),
    ("Maharashtra DVET", "https://www.dvet.gov.in/"),
    ("UPSC", "https://upsc.gov.in/"),
    ("UPSC Online Recruitment", "https://upsconline.nic.in/"),
    ("SSC", "https://ssc.gov.in/"),
    ("Railway Recruitment Boards", "https://rrbapply.gov.in/"),
    ("Indian Railways", "https://indianrailways.gov.in/"),
    ("IBPS", "https://www.ibps.in/"),
    ("SBI Careers", "https://sbi.co.in/web/careers"),
    ("India Post", "https://www.indiapost.gov.in/"),
    ("India Post GDS", "https://indiapostgdsonline.gov.in/"),
    ("National Career Service", "https://www.ncs.gov.in/"),
    ("Employment News", "https://employmentnews.gov.in/"),
    ("NTA", "https://www.nta.ac.in/"),
    ("DRDO", "https://www.drdo.gov.in/"),
    ("ISRO", "https://www.isro.gov.in/"),
    ("Ministry of Home Affairs", "https://www.mha.gov.in/"),
    ("BSF Recruitment", "https://rectt.bsf.gov.in/"),
    ("Indian Army", "https://joinindianarmy.nic.in/"),
    ("Indian Navy", "https://www.joinindiannavy.gov.in/"),
    ("Indian Air Force AFCAT", "https://afcat.cdac.in/"),
    ("Indian Coast Guard", "https://joinindiancoastguard.cdac.in/"),
    ("RBI Opportunities", "https://opportunities.rbi.org.in/scripts/vacancies.aspx"),
    ("NABARD Careers", "https://www.nabard.org/careers-notices1.aspx?cid=693&id=26"),
    ("SEBI Vacancies", "https://www.sebi.gov.in/sebiweb/about/AboutAction.do?doVacancies=yes"),
]

# Search index is constrained to official domains; each hit still needs manual
# verification on the original government portal and its notice PDF.
QUERIES = [
    'site:mpsc.gov.in OR site:mpsconline.gov.in recruitment OR advertisement OR corrigendum',
    'site:maharashtra.gov.in OR site:mahaswayam.gov.in OR site:mahapolice.gov.in recruitment OR bharti',
    'site:gov.in OR site:nic.in recruitment vacancy advertisement notification India',
    'site:upsc.gov.in OR site:upsconline.nic.in recruitment OR advertisement',
    'site:ssc.gov.in OR site:rrbapply.gov.in OR site:indianrailways.gov.in recruitment notification',
    'site:ibps.in OR site:sbi.co.in/web/careers OR site:opportunities.rbi.org.in vacancy recruitment',
    'site:indiapost.gov.in OR site:indiapostgdsonline.gov.in OR site:ncs.gov.in recruitment vacancy',
    'site:drdo.gov.in OR site:isro.gov.in OR site:mha.gov.in OR site:rectt.bsf.gov.in recruitment',
    'site:employmentnews.gov.in government jobs recruitment',
]
BASE = "https://news.google.com/rss/search?q={}&hl=en-IN&gl=IN&ceid=IN:en"
HEADERS = {"User-Agent": "MahaSarkariJobs-OfficialSourceMonitor/1.1"}

def fetch(query):
    url = BASE.format(urllib.parse.quote(query))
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
        f"# MahaSarkariJobs — Official-source recruitment leads ({today})",
        "",
        "> **Discovery only — not verified vacancies.** Search-index results may be delayed or incomplete. For every lead, the FINAL verification step must be to open the recruiting department/organisation's own official website (not a news site or job portal), locate the same live notification and official PDF, and cross-check all details. If it cannot be confirmed there, mark it UNVERIFIED and do not recommend or publish it. This workflow never publishes to the live website.",
        "",
        "## Official portals to check",
        "",
    ]
    for name, url in PORTALS:
        lines.append(f"- [{name}]({url})")
    lines += ["", "## New recruitment leads", "", f"Found **{len(unique)}** unique search-index leads.", ""]
    if unique:
        for i, (title, publisher, date, link) in enumerate(sorted(unique.values(), key=lambda x: x[2], reverse=True), 1):
            lines += [
                f"### Lead {i}: {title}",
                f"- Publisher shown by news index: {publisher}",
                f"- Date: {date}",
                f"- Discovery result: {link}",
                "- Recruiting department official website: **FINAL CHECK REQUIRED — open the department's own website**",
                "- Matching live notification + official PDF/corrigendum: **Must be found on that website**",
                "- Posts, eligibility, age limit, fees, dates, reservation rules and direct Apply URL: **Cross-check against the official notice**",
                "- Final status: **UNVERIFIED until the department website confirms it**",
                "",
            ]
    else:
        lines += ["No leads were returned by the discovery feeds today.", ""]
    if errors:
        lines += ["## Feed errors", ""] + [f"- {e}" for e in errors] + [""]
    lines += [
        "## Review and approval",
        "",
        "Mandatory final gate for every lead: visit the recruiting department/organisation's own official website; find the exact notification there; open and read its official PDF and every corrigendum; verify that the notification is current and the Apply link leads to the official application portal. Cross-check organisation, post names/count, eligibility, age limit, category/reservation conditions, fees, opening/closing dates and links. A news article, coaching site, aggregator, social post, or search result is never sufficient proof. If the official department site does not confirm the notice or is inaccessible, label it UNVERIFIED — do not present it as confirmed and do not publish it. Only after this final check should the verified summary be sent for the user's approval. No automatic publishing or GitHub Pages data changes are performed.",
        "",
    ]
    with open("job-monitor-report.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"leads={len(unique)}; portals={len(PORTALS)}; feed_errors={len(errors)}")

if __name__ == "__main__":
    main()
