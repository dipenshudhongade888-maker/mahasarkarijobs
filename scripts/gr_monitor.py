#!/usr/bin/env python3
"""Discover Maharashtra GR leads from official-domain search results.
Discovery only: every result requires verification on the original GR/department portal.
Never publishes or edits the live website.
"""
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html import unescape

PORTALS = [
    ("Maharashtra GR Portal", "https://gr.maharashtra.gov.in/"),
    ("Maharashtra Government", "https://www.maharashtra.gov.in/"),
    ("General Administration Department", "https://gad.maharashtra.gov.in/"),
    ("Finance Department", "https://finance.maharashtra.gov.in/"),
    ("Water Resources Department", "https://wrd.maharashtra.gov.in/"),
    ("Public Works Department", "https://pwd.maharashtra.gov.in/"),
    ("Public Health Department", "https://phd.maharashtra.gov.in/"),
    ("Medical Education and Drugs Department", "https://medical.maharashtra.gov.in/"),
    ("School Education Department", "https://education.maharashtra.gov.in/"),
    ("Higher and Technical Education Department", "https://htedu.maharashtra.gov.in/"),
    ("Home Department", "https://home.maharashtra.gov.in/"),
    ("Revenue Department", "https://revenue.maharashtra.gov.in/"),
    ("Rural Development Department", "https://rdd.maharashtra.gov.in/"),
    ("Urban Development Department", "https://urban.maharashtra.gov.in/"),
    ("Agriculture Department", "https://agri.maharashtra.gov.in/"),
    ("Tribal Development Department", "https://tribal.maharashtra.gov.in/"),
    ("Social Justice Department", "https://sjsa.maharashtra.gov.in/"),
    ("Women and Child Development Department", "https://womenchild.maharashtra.gov.in/"),
    ("Skill Development Department", "https://www.mahaswayam.gov.in/"),
]

# Department-neutral discovery across the Maharashtra GR portal and all state department domains.
QUERIES = [
    'site:gr.maharashtra.gov.in (शासन निर्णय OR शासन आदेश OR GR) (भरती OR पदभरती OR सरळसेवा OR नियुक्ती OR पदनिर्मिती)',
    'site:gr.maharashtra.gov.in (रिक्त पदे OR पदे भरण्यास OR पदभरती प्रक्रिया OR भरती प्रक्रिया OR सेवाप्रवेश नियम)',
    'site:gr.maharashtra.gov.in (आकृतिबंध OR सुधारित आकृतिबंध OR मंजूर पदे OR पदसंख्या OR पदनिर्मिती)',
    'site:gr.maharashtra.gov.in (वयोमर्यादा OR वय सवलत OR परीक्षा शुल्क OR आरक्षण) (भरती OR नियुक्ती OR सरळसेवा)',
    'site:gr.maharashtra.gov.in (अनुकंपा नियुक्ती OR कंत्राटी नियुक्ती OR बाह्ययंत्रणेद्वारे भरती OR कंत्राटी भरती)',
    'site:*.maharashtra.gov.in (शासन निर्णय OR शासन आदेश OR GR) (भरती OR पदभरती OR सरळसेवा OR नियुक्ती OR पदनिर्मिती OR रिक्त पदे)',
    'site:maharashtra.gov.in (शासन निर्णय OR शासन आदेश) (भरती OR पदभरती OR सरळसेवा OR नियुक्ती OR पदनिर्मिती OR रिक्त पदे)',
    'site:gr.maharashtra.gov.in (मंत्रिमंडळ निर्णय OR मंत्रिमंडळ मान्यता) (पदनिर्मिती OR भरती OR रिक्त पदे OR नियुक्ती)',
]
BASE = "https://news.google.com/rss/search?q={}&hl=mr&gl=IN&ceid=IN:mr"
HEADERS = {"User-Agent": "MahaSarkariJobs-Maharashtra-GR-Monitor/1.0"}
LOOKBACK_DAYS = 14

def fetch(query):
    url = BASE.format(urllib.parse.quote(query + f" when:{LOOKBACK_DAYS}d"))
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
            published = parsedate_to_datetime(pub).astimezone(timezone.utc)
            date = published.strftime("%Y-%m-%d %H:%M UTC")
        except Exception:
            published, date = None, pub or "Date unavailable"
        if title and link:
            rows.append((title, publisher, date, link, published))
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
        f"# MahaSarkariJobs — Maharashtra GR monitoring report ({today})",
        "",
        "> **Discovery only — not verified GRs.** Scope: Maharashtra State Government only, across every department. Include only new job-related GRs/orders on recruitment, appointments, sanctioned/vacant posts, recruitment rules, age/fee/reservation conditions or staffing structures. Exclude Central Government, other states and unrelated GRs. Search-index coverage may be delayed or incomplete. A search result is not proof of a GR; verify the exact record and original PDF on the Maharashtra GR portal or issuing department's official website. This workflow never publishes to the live website.",
        "",
        f"Search window: last {LOOKBACK_DAYS} days. Scope: Maharashtra State Government only.",
        "",
        "## Official portals to check",
        "",
    ]
    for name, url in PORTALS:
        lines.append(f"- [{name}]({url})")
    lines += ["", "## Potential GR leads", "", f"Found **{len(unique)}** unique search-index results.", ""]
    if unique:
        ordered = sorted(unique.values(), key=lambda x: x[4] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        for i, (title, publisher, date, link, _) in enumerate(ordered, 1):
            lines += [
                f"### Lead {i}: {title}",
                f"- Search-index publisher: {publisher}",
                f"- Published: {date}",
                f"- Discovery result: {link}",
                "- Maharashtra GR portal / issuing department official page: **OPEN AND VERIFY**",
                "- Original GR/order PDF and GR number/date: **NOT YET VERIFIED**",
                "- Relevance to recruitment, sanctioned posts, vacancies or staffing structure: **CHECK THE OPERATIVE TEXT**",
                "- Classification: **UNVERIFIED — do not publish yet**",
                "",
            ]
    else:
        lines += ["No potential GR leads were returned by the search feeds today. This does not prove that no new GR was issued.", ""]
    if errors:
        lines += ["## Search feed errors", ""] + [f"- {e}" for e in errors] + [""]
    lines += [
        "## Mandatory verification and approval",
        "",
        "1. Open the exact record on https://gr.maharashtra.gov.in/ or the issuing Maharashtra department's official website.",
        "2. Open the original signed/issued PDF. Confirm GR number, issue date, department, subject and the operative decision.",
        "3. Classify it accurately: (a) final Government Resolution/order, (b) cabinet decision with final GR awaited, or (c) unrelated/irrelevant. Do not describe cabinet approval as a final GR.",
        "4. Search across ALL Maharashtra State Government departments, not only the sample portal list. Include job-related GRs/orders on recruitment, appointments, sanctioned/vacant posts, recruitment/service-entry rules, age or fee concessions, reservation conditions, compassionate/contractual recruitment and staffing structures. Exclude Central Government, other states and unrelated GRs.",
        "5. Send only verified candidates with department, GR number/date, subject, original official PDF and job relevance. Separate final GRs from cabinet decisions awaiting a GR.",
        "6. Wait for the user's explicit permission before adding anything to the website, uploading PDFs, changing repository files or deploying. Never publish automatically.",
        "",
    ]
    with open("gr-monitor-report.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"potential_gr_leads={len(unique)}; official_portals={len(PORTALS)}; feed_errors={len(errors)}")

if __name__ == "__main__":
    main()
