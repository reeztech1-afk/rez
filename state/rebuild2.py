import json, time, re, urllib.request, urllib.error, csv
key = open('.hfkey').read().strip()
def gw(tool, args, cred):
    payload = {"credentialsName": cred, "arguments": args}
    req = urllib.request.Request(f"https://api.mistral.ai/v1/connectors/gmail/tools/{tool}/call",
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer "+key, "Content-Type": "application/json"})
    for a in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                outer = json.loads(r.read())
            obj, _ = json.JSONDecoder().raw_decode(outer["content"][0]["text"])
            return obj
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(30); continue
            raise
    raise RuntimeError("429")

threads = []
token = None
for page in range(10):
    args = {"query": 'newer_than:1d from:me subject:"video idea for"', "pageSize": 50}
    if token: args["pageToken"] = token
    res = gw("search_threads", args, "gmail_cred11788539")
    if not isinstance(res, dict): print("bad shape"); break
    threads += res.get("threads") or []
    print("page", page+1, "-> cumulative", len(threads), flush=True)
    json.dump(threads, open('sent_threads_partial.json','w'))
    token = res.get("nextPageToken")
    if not token: break
    time.sleep(2)

rows = []
for t in threads:
    for m in (t.get("messages") or []):
        to = m.get("toRecipients") or m.get("to") or ""
        if isinstance(to, list): to = ",".join(str(x) for x in to)
        if not to: continue
        rows.append({"mailbox": "gmail_cred11788539", "to": to, "date": str(m.get("date") or ""),
                     "msg": str(m.get("id") or ""), "snippet": (m.get("snippet") or "")[:60]})
json.dump(rows, open('sent_recovered.json','w'), indent=1)
seen = {}
for r in rows:
    for e in re.findall(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', r["to"]):
        e = e.lower()
        if 'nicostudioglobal.ai' in e: continue
        seen.setdefault(e, r)
print("sent messages:", len(rows), "| unique recipients:", len(seen))
with open('/workspace/github__reeztech1-afk__rez/tools/cold_sent_log.csv','a',newline='') as f:
    w = csv.writer(f)
    for e, r in seen.items():
        w.writerow([r["date"], e, "RECOVERED-FROM-SENT", "SENT", r["msg"][:50], r["mailbox"]])
print("log rebuilt with", len(seen), "rows")
