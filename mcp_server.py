#!/usr/bin/env python3
"""MCP server for the lead generation machine (repo rez).

Exposes the bots and data files as MCP tools so any MCP client
(Claude Desktop, Mistral connector, IDE agents) can drive the flow:

  queue_status        queue size, sent today, cap, quota, mailbox spread
  send_leads          run the cold sender (needs MISTRAL_API_KEY in env)
  sweep_replies       run the replies/bounces watcher, return the report
  ad_research         run the YouTube ad-research bot
  add_leads           MX-verify, dedupe, prepend leads to the send queue
  suppression_add     add emails/domains to the suppression list
  higgsfield_call     passthrough to the Higgsfield MCP connector (gateway)
  sent_log_tail       last rows of the send log
  bounce_log_tail     last rows of the bounce log
  commit_push         commit and push bot outputs to the repo

Run:  MISTRAL_API_KEY=... python mcp_server.py        (stdio transport)
Env:  REZ_REPO (optional) repo path, default: this file's directory.
The API key is read from the environment at call time and never returned.
"""
import csv, json, os, subprocess, sys
from datetime import datetime, timezone
try:
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:
    from mcp.server.fastmcp import FastMCP as _Server

REPO = os.environ.get("REZ_REPO") or os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(REPO, "tools")
STATE = os.path.join(REPO, "state")
HIGGSFIELD_CONN = "higgsfield_8114"
GATEWAY = "https://api.mistral.ai/v1/connectors"
LOCK = os.path.join(TOOLS, ".send_lock")

mcp = _Server("leadgen-flow")


def _key():
    key = (os.environ.get("MISTRAL_API_KEY") or "").strip()
    if not key:
        raise RuntimeError("MISTRAL_API_KEY is not set in the MCP server environment.")
    return key


def _run(args, timeout=1800):
    env = dict(os.environ)
    env.pop("MISTRAL_API_KEY", None)
    if os.environ.get("MISTRAL_API_KEY"):
        env["MISTRAL_API_KEY"] = os.environ["MISTRAL_API_KEY"]
    p = subprocess.run(args, cwd=REPO, env=env, capture_output=True, text=True, timeout=timeout)
    out = (p.stdout or "")[-4000:]
    if p.returncode != 0:
        return {"ok": False, "returncode": p.returncode, "stdout": out,
                "stderr": (p.stderr or "")[-2000:]}
    return {"ok": True, "stdout": out}


def _today_rows():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rows = []
    f = os.path.join(TOOLS, "cold_sent_log.csv")
    if os.path.exists(f):
        rows = [r for r in csv.reader(open(f)) if len(r) >= 3 and r[0][:10] == today]
    return rows


@mcp.tool()
def queue_status() -> dict:
    """Send-queue and daily-cap snapshot: queue size, sent today, quota, per-mailbox counts."""
    leads = json.load(open(os.path.join(TOOLS, "apify_leads.json")))
    supp = json.load(open(os.path.join(TOOLS, "suppression_list.json")))
    rows = _today_rows()
    mb = {}
    for r in rows:
        if len(r) >= 6 and r[5]:
            mb[r[5]] = mb.get(r[5], 0) + 1
    return {"queue": len(leads), "next_leads": [l["name"] for l in leads[:5]],
            "sent_today": len(rows), "sent_today_status": {s: sum(1 for r in rows if r[3] == s)
            for s in {r[3] for r in rows}},
            "per_mailbox_today": mb, "suppression_emails": len(supp.get("emails", [])),
            "suppression_domains": len(supp.get("domains", []))}


@mcp.tool()
def send_leads() -> dict:
    """Run the cold sender bot (respects ramp cap, suppression, dedupe). Requires MISTRAL_API_KEY. Takes up to 2 hours at full quota."""
    if os.path.exists(LOCK):
        age = datetime.now(timezone.utc).timestamp() - os.path.getmtime(LOCK)
        if age < 2 * 3600:
            return {"ok": False, "error": f"a sender run seems active (lock age {int(age//60)} min); check the GitHub Actions run first"}
    open(LOCK, "w").close()
    try:
        return _run([sys.executable, os.path.join(TOOLS, "cold_sender_bot.py")])
    finally:
        os.remove(LOCK)


@mcp.tool()
def sweep_replies() -> dict:
    """Sweep the inbox for mailer-daemon bounces and human replies; returns the report."""
    res = _run([sys.executable, os.path.join(TOOLS, "lead_replies_bot.py")], timeout=600)
    f = os.path.join(TOOLS, "lead_replies_report.json")
    if os.path.exists(f):
        try:
            res["report"] = json.load(open(f))
        except Exception:
            pass
    return res


@mcp.tool()
def auto_reply(dry_run: bool = False) -> dict:
    """Think-and-reply agent: classify inbound mail, draft answers from the playbook, send warm-lead replies. Set dry_run to true to draft without sending."""
    env_run = os.environ.copy()
    if dry_run:
        env_run["REPLY_DRY_RUN"] = "1"
    import subprocess as sp
    p = sp.run([sys.executable, os.path.join(TOOLS, "auto_reply_agent.py")],
               cwd=REPO, env=env_run, capture_output=True, text=True, timeout=1800)
    res = {"returncode": p.returncode, "stdout": p.stdout[-3000:], "stderr": p.stderr[-1500:]}
    f = os.path.join(TOOLS, "auto_reply_report.json")
    if os.path.exists(f):
        try:
            res["report"] = json.load(open(f))
        except Exception:
            pass
    return res


@mcp.tool()
def ad_research(queries: list[str] | None = None, results_per_query: int = 10) -> dict:
    """Run the ad-research bot: YouTube ad hooks, scene structure, CTAs, SB7 concepts."""
    env_q = ",".join(queries) if queries else ""
    env = dict(os.environ)
    env["AD_QUERIES"] = env_q
    env["AD_RESULTS"] = str(results_per_query)
    old = os.environ.get("AD_QUERIES")
    os.environ["AD_QUERIES"] = env_q
    os.environ["AD_RESULTS"] = str(results_per_query)
    try:
        res = _run([sys.executable, os.path.join(TOOLS, "ad_research_bot.py")], timeout=1800)
    finally:
        if old is None:
            os.environ.pop("AD_QUERIES", None)
        else:
            os.environ["AD_QUERIES"] = old
    f = os.path.join(TOOLS, "ad_research_report.json")
    if os.path.exists(f):
        try:
            res["concepts"] = json.load(open(f)).get("concepts", [])
        except Exception:
            pass
    return res


@mcp.tool()
def harvest_leads(max_sites: int = 60) -> dict:
    """Run the lead harvest bot: scrape eachspy directories for US fresh-state Shopify/Woo leads, MX-verify, prepend to queue."""
    old = os.environ.get("HARVEST_MAX_SITES")
    os.environ["HARVEST_MAX_SITES"] = str(max_sites)
    try:
        res = _run([sys.executable, os.path.join(TOOLS, "lead_harvest_bot.py")], timeout=1800)
    finally:
        if old is None:
            os.environ.pop("HARVEST_MAX_SITES", None)
        else:
            os.environ["HARVEST_MAX_SITES"] = old
    f = os.path.join(TOOLS, "harvest_report.json")
    if os.path.exists(f):
        try:
            res["report"] = json.load(open(f))
        except Exception:
            pass
    return res


@mcp.tool()
def add_leads(leads: list[dict]) -> dict:
    """Prepend leads to the send queue. Each: {name, site, email, category, city}. MX-verifies every email (constraint 3), dedupes vs queue, send log and suppression."""
    if not leads:
        return {"ok": False, "error": "no leads given"}
    supp = json.load(open(os.path.join(TOOLS, "suppression_list.json")))
    s_emails = {e.lower() for e in supp.get("emails", [])}
    s_domains = {d.lower() for d in supp.get("domains", [])}
    queue = json.load(open(os.path.join(TOOLS, "apify_leads.json")))
    seen = {l.get("email", "").lower() for l in queue}
    f = os.path.join(TOOLS, "cold_sent_log.csv")
    if os.path.exists(f):
        seen |= {r[1].lower() for r in csv.reader(open(f)) if len(r) >= 2 and r[1]}
    clean, rejected = [], []
    for l in leads:
        email = (l.get("email") or "").strip().lower()
        dom = email.split("@")[-1] if "@" in email else ""
        if not email or email in seen or email in s_emails or dom in s_domains:
            rejected.append({"lead": l.get("name"), "reason": "dupe/suppressed"})
            continue
        v = _run([sys.executable, os.path.join(STATE, "verify_email.py"), email], timeout=120)
        verdict = v["stdout"].split()[-1] if v["ok"] and v["stdout"].split() else "ERROR"
        if verdict != "VALID":
            rejected.append({"lead": l.get("name"), "reason": f"MX verdict {verdict}"})
            continue
        clean.append({"name": l.get("name", ""), "site": l.get("site", ""),
                      "email": email, "category": l.get("category", ""),
                      "city": l.get("city", "")})
        seen.add(email)
    if clean:
        json.dump(clean + queue, open(os.path.join(TOOLS, "apify_leads.json"), "w"), indent=1)
    return {"ok": True, "added": len(clean), "rejected": rejected, "queue": len(clean) + len(queue)}


@mcp.tool()
def suppression_add(emails: list[str] = [], domains: list[str] = [], reason: str = "") -> dict:
    """Add emails and/or domains to the suppression list (removal requests, permanent bounces). NEVER send to these again."""
    f = os.path.join(TOOLS, "suppression_list.json")
    supp = json.load(open(f))
    added_e = [e for e in emails if e.lower() not in [x.lower() for x in supp.get("emails", [])]]
    added_d = [d for d in domains if d.lower() not in [x.lower() for x in supp.get("domains", [])]]
    supp["emails"] = sorted(set(supp.get("emails", [])) | {e for e in emails})
    supp["domains"] = sorted(set(supp.get("domains", [])) | {d for d in domains})
    json.dump(supp, open(f, "w"), indent=1)
    log = os.path.join(STATE, "bounce_log_w47.csv")
    with open(log, "a", newline="") as fh:
        csv.writer(fh).writerows([[datetime.now(timezone.utc).strftime("%Y-%m-%d"), e, "", "SUPPRESSED", reason] for e in added_e])
    return {"ok": True, "added_emails": added_e, "added_domains": added_d}


@mcp.tool()
def higgsfield_call(tool: str, arguments: dict, credentials_name: str = "") -> dict:
    """Call a tool on the Higgsfield MCP connector via the Mistral gateway. Main tool: use_higgsfield (action/page). Others: genjutsu_upload, show_result."""
    import ssl, urllib.request, urllib.error
    body = {"arguments": arguments}
    if credentials_name:
        body["credentialsName"] = credentials_name
    req = urllib.request.Request(
        f"{GATEWAY}/{HIGGSFIELD_CONN}/tools/{tool}/call",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + _key(), "Content-Type": "application/json"})
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(req, timeout=120, context=ctx) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "error": e.read().decode(errors="ignore")[:500]}


@mcp.tool()
def sent_log_tail(n: int = 20) -> list:
    """Last n rows of the cold send log: [utc_time, email, brand, status, gateway_ref, mailbox]."""
    f = os.path.join(TOOLS, "cold_sent_log.csv")
    rows = [r for r in csv.reader(open(f)) if len(r) >= 3]
    return rows[-n:]


@mcp.tool()
def bounce_log_tail(n: int = 20) -> list:
    """Last n rows of the bounce log."""
    f = os.path.join(STATE, "bounce_log_w47.csv")
    rows = [r for r in csv.reader(open(f)) if r]
    return rows[-n:]


@mcp.tool()
def commit_push(message: str) -> dict:
    """Commit and push bot outputs (send log, reports, queue) to the repo branch."""
    add = _run(["git", "add", "-A", "tools", "state", "HANDOVER.md", ".github"], timeout=120)
    if not add["ok"]:
        return add
    chk = _run(["git", "diff", "--cached", "--quiet"], timeout=60)
    if chk["returncode"] == 0:
        return {"ok": True, "note": "nothing to commit"}
    c = _run(["git", "commit", "-m", message], timeout=120)
    if not c["ok"]:
        return c
    p = _run(["git", "pull", "--rebase", "origin", "vibe/higgsfield-driver-a4cc2b"], timeout=120)
    p2 = _run(["git", "push", "origin", "HEAD"], timeout=120)
    if not p2["ok"]:
        p3 = _run(["git", "pull", "--rebase", "origin", "vibe/higgsfield-driver-a4cc2b"], timeout=120)
        p2 = _run(["git", "push", "origin", "HEAD"], timeout=120)
    return p2


if __name__ == "__main__":
    mcp.run()
