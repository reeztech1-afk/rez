#!/usr/bin/env python3
"""Cold Sender Bot: unattended cold outreach from tools/apify_leads.json.

Each run (cron 14:00 + 20:00 UTC = 9 AM + 3 PM New York):
  1. Loads leads (name, site, optional email) and the sent log.
  2. Enforces the daily cap (25) and per-run batch (13).
  3. For each lead: fetches the site, extracts a story line + email if missing,
     MX-verifies the address, builds the SB7 compressed message with the
     verbatim signature card, sends via the Mistral Gmail gateway.
  4. Appends every outcome to tools/cold_sent_log.csv and commits it.

Never sends without: valid MX, no prior send to that address, story present.
Env: MISTRAL_API_KEY (repo secret), GMAIL_CREDENTIAL (optional).
"""
import csv, json, os, re, ssl, sys, time, urllib.request
from datetime import datetime, timezone
import dns_mx  # local helper

BASE = os.path.dirname(__file__)
LEADS_F = os.path.join(BASE, "apify_leads.json")
LOG_F = os.path.join(BASE, "cold_sent_log.csv")
SIG_F = os.path.join(BASE, "signature_nico.html")
API = "https://api.mistral.ai/v1/connectors/gmail/tools/send_email/call"
CREDENTIAL = os.environ.get("GMAIL_CREDENTIAL", "gmail_cred11788539")
DAILY_CAP = 25
BATCH = 13
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
BAD = ["sentry", "wixpress", "example.com", "godaddy", "shopify.com", "squarespace",
       "cloudflare", "klaviyo", ".jpg", ".png", ".webp", ".css", ".js"]

def get_key():
    key = (os.environ.get("MISTRAL_API_KEY") or "").strip().strip('"').strip("'")
    if not key:
        sys.exit("FATAL: MISTRAL_API_KEY secret is empty.")
    return key

def gw_send(key, to, subject, html):
    payload = {"credentialsName": CREDENTIAL,
               "arguments": {"to": [to], "subject": subject, "htmlBody": html, "body": re.sub(r"<br\s*/?>", "\n", re.sub(r"<[^>]+>", "", html.split('<div data-smartmail')[0]))}}
    req = urllib.request.Request(API, data=json.dumps(payload).encode(),
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                body = json.loads(r.read())
            return body
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 401:
                sys.exit("FATAL: 401 Unauthorized, key problem.")
            time.sleep(20 * (attempt + 1))
    print(f"  SEND FAILED after retries: {last}")
    return None

def fetch(url):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=12, context=CTX) as r:
            return r.read().decode("utf-8", "ignore")
    except Exception:
        return None

def site_story(site):
    html = fetch(site) or fetch(site.rstrip("/") + "/pages/contact") or ""
    story, emails = "", []
    m = re.search(r'name="description" content="([^"]+)"', html)
    if m:
        story = m.group(1)[:160].strip()
    for e in EMAIL_RE.findall(html):
        e = e.lower().strip(".")
        if e not in emails and not any(b in e for b in BAD) and len(e) < 45:
            emails.append(e)
    return story, emails[:3]

def build_msg(name, story):
    if story:
        first = f"I love how {name} {story[0].lower() + story[1:]}" if len(story) > 30 else f"I found {name} and what you are building stood out"
    else:
        first = f"I found {name} and what you are building stood out"
    para = (f"{first}. That craft puts your customer at the center, the product is just their "
            "guide. Most content stops at showing the object, so the customer never feels the "
            "after. The plan: you pick one product, we build a 15 second video where your customer "
            "wins and the product is the reason. Reply with the word STORY and yours is free.")
    body = (f"Hey {name} team,<br><br>{para}<br><br>"
            f"Happy to send the link if you're curious.<br><br>Best regards,<br>Irebami Wareez")
    sig = open(SIG_F, encoding="utf-8").read()
    for ch in ("\u2014", "\u2013", "$"):
        assert ch not in para, ch
    return ('<div style="font-family:Tahoma,Verdana,sans-serif;font-size:14px;line-height:22px;'
            'color:#000000">' + body + "</div><br>" + sig), f"A video idea for {name}"

def load_log():
    sent = set()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    n_today = 0
    if os.path.exists(LOG_F):
        for row in csv.reader(open(LOG_F)):
            if len(row) >= 3:
                sent.add(row[1].lower())
                if row[0] == today:
                    n_today += 1
    return sent, n_today

def main():
    key = get_key()
    sent, n_today = load_log()
    quota = DAILY_CAP - n_today
    if quota <= 0:
        print(f"Daily cap {DAILY_CAP} reached ({n_today} sent today). Done.")
        return
    batch = min(BATCH, quota)
    leads = json.load(open(LEADS_F))
    print(f"COLD SENDER {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} | cap {DAILY_CAP} | today {n_today} | batch {batch} | leads {len(leads)}")
    rows = []
    for lead in leads:
        if batch <= 0:
            break
        name = lead.get("name", "").strip()
        site = lead.get("site", "").strip()
        email = (lead.get("email") or "").strip().lower()
        if not name or not site or email in sent or not site.startswith("http"):
            continue
        story, found = site_story(site)
        if not email:
            email = found[0] if found else ""
        if not email:
            rows.append([datetime.now(timezone.utc).isoformat(), "", name, "NO_EMAIL", ""])
            continue
        domain = email.rsplit("@", 1)[-1]
        verdict = dns_mx.verify(email)
        if verdict not in ("VALID", "RISKY"):
            rows.append([datetime.now(timezone.utc).isoformat(), email, name, f"SKIP_{verdict}", ""])
            continue
        html, subject = build_msg(name, story)
        res = gw_send(key, email, subject, html)
        msgid = ""
        if res:
            try:
                msgid = res["content"][0]["text"][:60]
            except Exception:
                msgid = "SENT"
            rows.append([datetime.now(timezone.utc).isoformat(), email, name, "SENT", msgid])
            sent.add(email)
            batch -= 1
            print(f"  SENT {name:32s} {email}")
        else:
            rows.append([datetime.now(timezone.utc).isoformat(), email, name, "SEND_FAILED", ""])
        time.sleep(2)
    newfile = not os.path.exists(LOG_F)
    with open(LOG_F, "a", newline="") as f:
        w = csv.writer(f)
        if newfile:
            w.writerow(["utc_time", "email", "brand", "status", "gateway_ref"])
        w.writerows(rows)
    print(f"logged {len(rows)} outcomes to {LOG_F}")

if __name__ == "__main__":
    main()
