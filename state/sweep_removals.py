import json, time, urllib.request, urllib.error
key = open('.hfkey').read().strip()
def gw(tool, args, cred="gmail_cred11788539"):
    payload = {"credentialsName": cred, "arguments": args}
    req = urllib.request.Request(f"https://api.mistral.ai/v1/connectors/gmail/tools/{tool}/call",
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer "+key, "Content-Type": "application/json"})
    for a in range(6):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                out = json.loads(r.read())
            return json.loads(out["content"][0]["text"])
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(25); continue
            raise
    raise RuntimeError("rate limited")

KEYWORDS = ("remove","unsubscribe","stop","don't contact","do not contact","dont contact","take us off","no thanks","not interested","opt out")
found = []
res = gw("search_threads", {"query": "newer_than:1d -from:mailer-daemon@googlemail.com", "pageSize": 50})
threads = res.get("threads", res if isinstance(res, list) else [])
print("reply threads (1d):", len(threads), flush=True)
for i, t in enumerate(threads):
    tid = t.get("id")
    try:
        th = gw("get_thread", {"threadId": tid})
    except Exception as e:
        print("  skip", tid, e); continue
    msgs = th.get("messages", [])
    for m in msgs:
        frm = m.get("from") or ""
        if isinstance(frm, dict): frm = frm.get("address","") or str(frm)
        subj = m.get("subject") or ""
        snippet = (m.get("snippet") or "")
        blob = (subj + " " + snippet).lower()
        if any(w in blob for w in KEYWORDS):
            found.append({"thread": tid, "from": frm, "subject": subj, "snippet": snippet[:250]})
    print(f"  {i+1}/{len(threads)} scanned, removals so far: {len(found)}", flush=True)
    time.sleep(1)
json.dump(found, open('removal_requests.json','w'), indent=1)
print("REMOVAL/COMPLAINT replies:", len(found))
for f in found:
    print("-", f["from"], "|", f["subject"][:70])
    print("   ", f["snippet"][:160])
