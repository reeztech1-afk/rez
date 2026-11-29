"""Load apivault (109 shopify/woo) + insanedev (50) leads into the sender queue.

Priority: fresh states (CA WA OR CO NC TN NV) first, then other states.
Steps: parse -> dedupe (queue/sent/suppression/master) -> MX verify -> insert.
"""
import json, csv, re, time
from process_pnnda import mx_ok, BAD, NEW_STATES  # reuse MX checker + filters

LG = "/workspace/leadgen"
REZ = "/workspace/github__reeztech1-afk__rez/tools"

# ---- load dedupe sets ----
existing_q = json.load(open(f"{REZ}/apify_leads.json"))
q_emails = {l["email"].lower() for l in existing_q if l.get("email")}
q_doms = {(l.get("site") or "").split("//")[-1].strip("/").replace("www.", "") for l in existing_q}

sent_emails = set()
for row in csv.reader(open(f"{REZ}/cold_sent_log.csv")):
    if len(row) >= 2 and "@" in row[1]:
        sent_emails.add(row[1].lower())

supp = json.load(open(f"{REZ}/suppression_list.json"))
supp_emails = {e.lower() for e in supp.get("emails", [])}
supp_domains = set(supp.get("domains", []))

master_emails = set()
for row in csv.reader(open(f"{LG}/all_leads_master.csv")):
    for cell in row:
        if "@" in cell:
            master_emails.add(cell.strip().lower())

known_doms = set(json.load(open(f"{LG}/known_domains.json")))
seen_e = q_emails | sent_emails | supp_emails | master_emails
seen_d = q_doms | known_doms

# ---- parse candidates ----
cands = {}

def add(dom, name, email, platform, state, city):
    if not dom or not email or "@" not in email:
        return
    dom = dom.lower().strip().replace("www.", "")
    email = email.lower().strip().strip(";")
    email = email.split(";")[0]  # first email only
    if any(b in email for b in BAD):
        return
    if email in seen_e or dom in seen_d:
        return
    st = state or ""
    cands[dom] = {"name": (name or dom.split(".")[0].replace("-", " ").title())[:60],
                  "site": f"https://{dom}/", "email": email,
                  "category": f"{platform.lower()} store" if platform else "shopify store",
                  "city": st, "_state": st}

# apivault batch 2 (109 shopify/woo rows)
for it in json.load(open(f"{LG}/apivault_batch2.json")):
    add(it.get("Root Domain"), it.get("Company"), it.get("Emails") or "",
        it.get("_platform") or "Shopify", it.get("State") or "", it.get("City") or "")

# insanedev batch 1 (50 leads, emails list)
for it in json.load(open(f"{LG}/insanedev_batch1.json")):
    emails = it.get("emails") or []
    add(it.get("domain"), it.get("name"), (emails[0] if emails else ""),
        "Shopify", it.get("province") or "", it.get("city") or "")

print("candidates after dedupe:", len(cands))

# ---- MX verify ----
fresh, others, dead = [], [], []
for dom, lead in cands.items():
    ok = mx_ok(lead["email"])
    if not ok:
        dead.append(lead); continue
    (fresh if lead["_state"] in NEW_STATES else others).append(lead)
    print(("FRESH " if lead["_state"] in NEW_STATES else "US    ") + f"{lead['_state'] or '??':15} {lead['email']}", flush=True)
    time.sleep(0.12)

clean = [{k: v for k, v in l.items() if not k.startswith("_")} for l in fresh + others]
out = clean + existing_q
json.dump(out, open(f"{REZ}/apify_leads.json", "w"), indent=1)
print(f"\nQUEUE: +{len(clean)} (fresh-state {len(fresh)}, other-US {len(others)}, dead {len(dead)}) -> total {len(out)}")
json.dump({"fresh": fresh, "others": others, "dead": dead}, open(f"{LG}/insanedev_processed.json", "w"), indent=1)
