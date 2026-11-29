"""BHMS / Homoeopathy job-notification watcher for Maharashtra.
MODE=alert  -> scan; email immediately only if NEW matching notices are found.
MODE=weekly -> scan; email the Monday digest (all notices from the last 7 days).
"""
import os, json, smtplib, ssl, datetime as dt
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from urllib.parse import urljoin
import requests, urllib3
from bs4 import BeautifulSoup

urllib3.disable_warnings()

# (name, url). Government sites change addresses often: failures are reported in the email.
SOURCES = [
    ("Ministry of Ayush", "https://www.ayush.gov.in/"),
    ("Central Council for Homoeopathy", "https://cch.gov.in/"),
    ("CCRH", "https://ccrhindia.nic.in/"),
    ("National Institute of Homoeopathy", "https://nih.nic.in/"),
    ("National Commission for Homoeopathy", "https://nch.org.in/"),
    ("ESIC Recruitment", "https://www.esic.gov.in/recruitments"),
    ("Employment News", "https://www.employmentnews.gov.in/"),
    ("UPSC", "https://upsc.gov.in/whats-new"),
    ("Directorate of Ayush Maharashtra", "https://ayush.maharashtra.gov.in/"),
    ("Public Health Dept Maharashtra", "https://arogya.maharashtra.gov.in/"),
    ("NHM Maharashtra", "https://nhm.maharashtra.gov.in/"),
    ("MPSC", "https://mpsc.gov.in/"),
    ("DMER Maharashtra", "https://dmer.org/"),
    ("MUHS", "https://muhs.ac.in/"),
]

# A notice must mention homoeopathy/BHMS/Ayush AND look like a job notice.
FIELD = ["bhms", "b.h.m.s", "homoeo", "homeo", "ayush", "आयुष", "होमिओ", "होमियो", "md (hom", "m.d. (hom"]
JOB = ["recruit", "vacanc", "post of", "posts", "application", "walk-in", "walk in", "interview",
       "advertisement", "appointment", "engagement", "contract", "medical officer", "lecturer",
       "professor", "bharti", "भरती", "जाहिरात", "पदभरती", "नियुक्ती", "मुलाखत"]

SEEN_FILE = "data/seen.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; JobAlertBot/1.0)"}
MODE = os.environ.get("MODE", "alert")
TODAY = dt.date.today()


def fetch(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=40)
    except requests.exceptions.SSLError:
        r = requests.get(url, headers=HEADERS, timeout=40, verify=False)
    r.raise_for_status()
    return r.text


def scan(name, url):
    soup = BeautifulSoup(fetch(url), "html.parser")
    found = {}
    for a in soup.find_all("a", href=True):
        title = " ".join(a.get_text(" ", strip=True).split())
        context = " ".join((a.parent.get_text(" ", strip=True) if a.parent else "").split())[:300]
        blob = f"{title} {context}".lower()
        if any(k in blob for k in FIELD) and any(k in blob for k in JOB):
            link = urljoin(url, a["href"])
            if link.startswith("http"):
                found[link] = {"title": (title or context)[:200], "source": name}
    return found


def build_email(items, failed, heading):
    html = [f"<h2>{heading}</h2>"]
    if not items:
        html.append("<p>No new BHMS / Homoeopathy openings were found.</p>")
    by_src = {}
    for url, d in items.items():
        by_src.setdefault(d["source"], []).append((url, d))
    for src, rows in by_src.items():
        html.append(f"<h3>{src}</h3><ul>")
        for url, d in rows:
            html.append(f'<li><a href="{url}">{d["title"]}</a> <small>(found {d["first_seen"]})</small></li>')
        html.append("</ul>")
    if failed:
        html.append("<hr><p><small>Could not check: " + ", ".join(failed) + "</small></p>")
    html.append("<p><small>Check the official notice for eligibility (BHMS / MD Homoeopathy), "
                "last date and how to apply.</small></p>")
    return "".join(html)


def send(subject, html):
    me = os.environ.get("GMAIL_ADDRESS")
    pw = os.environ.get("GMAIL_APP_PASSWORD")

    if not me or not me.strip():
        raise ValueError("GMAIL_ADDRESS is not set")
    if not pw or not pw.strip():
        raise ValueError("GMAIL_APP_PASSWORD is not set")

    me = me.strip()
    pw = pw.strip()

    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, me, me
    msg.attach(MIMEText(html, "html"))

    context = ssl.create_default_context()
    ssl_error = None
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context, timeout=30) as s:
            s.login(me, pw)
            s.send_message(msg)
        return
    except (smtplib.SMTPException, OSError, ssl.SSLError) as exc:
        ssl_error = exc

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
            s.starttls(context=context)
            s.login(me, pw)
            s.send_message(msg)
        return
    except (smtplib.SMTPException, OSError, ssl.SSLError) as exc:
        raise RuntimeError(
            "Email delivery failed over SMTP_SSL port 465 and STARTTLS port 587"
        ) from exc


def main():
    seen = json.load(open(SEEN_FILE))
    first_run = not seen
    new, failed = {}, []
    for name, url in SOURCES:
        try:
            for link, d in scan(name, url).items():
                if link not in seen:
                    d["first_seen"] = TODAY.isoformat()
                    seen[link] = d
                    new[link] = d
        except Exception as e:
            print(f"FAILED {name}: {e}")
            failed.append(name)
    json.dump(seen, open(SEEN_FILE, "w"), indent=1, ensure_ascii=False)

    if MODE == "weekly":
        cutoff = (TODAY - dt.timedelta(days=7)).isoformat()
        week = {u: d for u, d in seen.items() if d["first_seen"] >= cutoff}
        send(f"Weekly BHMS job digest - {TODAY:%d %b %Y}",
             build_email(week, failed, "Weekly digest: BHMS / Homoeopathy openings"))
    elif new:
        heading = "Current BHMS / Homoeopathy notices (first scan)" if first_run else "New BHMS / Homoeopathy notice posted"
        send(f"{'Initial list' if first_run else 'NEW'}: BHMS job notice(s) - {TODAY:%d %b}",
             build_email(new, failed, heading))
    print(f"mode={MODE} new={len(new)} failed={len(failed)}")


if __name__ == "__main__":
    main()
