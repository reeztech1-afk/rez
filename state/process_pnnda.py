"""Process the 52 pnda/shopify-woocommerce-stores results into the sender queue.

Run 1 (pnnda_items.json)  = 26 global giants (rank 215-406) -> dropped.
Run 2 (pnnda_items2.json) = 25 real mid-size stores (rank 5024-5237) -> kept.
Steps: filter -> dedupe (queue + sent log + suppression + master) -> MX verify -> append.
"""
import json, csv, re, socket, sys, time

LG = "/workspace/leadgen"
REZ = "/workspace/github__reeztech1-afk__rez/tools"
NEW_STATES = {"California", "Washington", "Oregon", "Colorado", "North Carolina", "Tennessee", "Nevada"}
BAD = ["sentry", "wixpress", "example.com", "godaddy", "shopify.com", "squarespace",
       "mystore.com", "booksy.com", "janeapp.com", "greensock.com", "wix.com"]

def mx_ok(email):
    dom = email.split("@")[-1]
    for server in ("8.8.8.8", "1.1.1.1", "9.9.9.9"):
        try:
            q = (b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00" +
                 b"".join(bytes([len(p)]) + p.encode() for p in dom.split(".")) +
                 b"\x00\x00\x0f\x00\x01")
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(4)
            s.sendto(q, (server, 53))
            data, _ = s.recvfrom(2048); s.close()
            n = int.from_bytes(data[6:8], "big")  # ancount
            if n > 0:
                return True
        except Exception:
            continue
    return False

# ---- load sources ----
run1 = json.load(open(f"{LG}/pnnda_items.json"))
run2 = json.load(open(f"{LG}/pnnda_items2.json"))

existing_q = json.load(open(f"{REZ}/apify_leads.json"))
q_emails = {l["email"].lower() for l in existing_q if l.get("email")}

sent_emails = set()
try:
    for row in csv.reader(open(f"{REZ}/cold_sent_log.csv")):
        if len(row) >= 2 and row[1]:
            sent_emails.add(row[1].lower())
except FileNotFoundError:
    pass

supp = json.load(open(f"{REZ}/suppression_list.json"))
supp_emails = {e.lower() for e in supp.get("emails", [])}
supp_domains = set(supp.get("domains", []))

master_emails = set()
try:
    for row in csv.reader(open(f"{LG}/all_leads_master.csv")):
        for cell in row:
            if "@" in cell:
                master_emails.add(cell.strip().lower())
except FileNotFoundError:
    pass

seen = q_emails | sent_emails | supp_emails | master_emails

# ---- filter ----
kept, dropped = [], []
for it in run1 + run2:
    dom = it.get("domain")
    rank = it.get("rank") or 99999
    emp = it.get("employeeCount") or 0
    state = it.get("state") or ""
    if not dom or rank < 1000 or emp > 500:
        dropped.append((dom, f"giant rank={it.get('rank')} emp={emp}"))
        continue
    if state not in NEW_STATES:
        dropped.append((dom, f"old state {state}"))
        continue
    email = (it.get("email") or "").lower().strip()
    if not email or "@" not in email:
        dropped.append((dom, "no email"))
        continue
    if any(b in email for b in BAD):
        dropped.append((dom, f"bad domain {email}"))
        continue
    if email in supp_emails or any(email.endswith("@" + d) or email.endswith("." + d) for d in supp_domains):
        dropped.append((dom, "suppressed"))
        continue
    if email in seen or dom in {s.split("//")[-1].split("/")[0] for s in
                                [l.get("site", "") for l in existing_q] if s}:
        dropped.append((dom, "dup"))
        continue
    kept.append({"domain": dom, "email": email, "platform": it.get("platform"),
                 "state": state, "city": it.get("city"), "rank": rank,
                 "cats": it.get("categories") or []})

# ---- name brand from domain ----
def brand(dom):
    core = dom.split(".")[0]
    return re.sub(r"[-_]", " ", core).strip().title() or dom

# ---- MX verify ----
verified, dead = [], []
for it in kept:
    ok = mx_ok(it["email"])
    print(("VALID " if ok else "DEAD  ") + it["email"], flush=True)
    (verified if ok else dead).append(it)
    time.sleep(0.15)

# ---- append to queue ----
new_leads = []
for it in verified:
    new_leads.append({
        "name": brand(it["domain"]),
        "site": f"https://{it['domain']}/",
        "email": it["email"],
        "category": f"{it['platform']} store",
        "city": it["state"],
    })

if new_leads:
    out = new_leads + existing_q  # new leads at FRONT (sender iterates in order)
    json.dump(out, open(f"{REZ}/apify_leads.json", "w"), indent=1)
    print(f"\nQUEUE: added {len(new_leads)} new leads at front -> total {len(out)}")
else:
    print("\nQUEUE: nothing new to add")

print(f"MX-verified {len(verified)}, dead {len(dead)}, dropped {len(dropped)}")
json.dump({"kept_verified": verified, "dead": dead,
           "dropped": [(d[0] or "?") + " | " + d[1] for d in dropped]},
          open(f"{LG}/pnnda_processed.json", "w"), indent=1)
for d, why in dropped:
    print("DROP", d, "|", why)
