# HANDOVER — Lead Generation Machine Operating Manual

> This file is the single source of truth for any new session (new org, new chat, sandbox reset).
> Read it fully, then follow "New Session Bootstrap" at the bottom.
> Last updated: 2026-11-29 (wave: Shopify/WooCommerce pivot, queue 480)

## 1. The Mission

- **Goal: 500 sends/day, fully automated** (bots run even when the user is offline).
- Ramp: started 40/day on 2026-11-29, +60/day per day, hard ceiling 500/day (reached ~Dec 7).
- **Current lead supply: Shopify + WooCommerce stores only** (fitness/yoga leads went inactive and drew removal requests). Fresh US states only: CA, WA, OR, CO, NC, TN, NV. 24 old states never to be re-messaged (NY, IL, TX, FL, GA, NJ, OH, IN, MI, MO, VA, PA, MA, WI, MN, MD, CT, IA, KY, NE, KS, DC, NH, AZ).
- The product: 15-second AI product videos (Higgsfield renders). Pitch: free concept video for a reply with the word "STORY".
- Sales framework: **SB7 StoryBrand, COMPRESSED variant only (~55 words)** — see `state/sb7_template.md`. The long version was rejected by the user ("too long"). Standing cold template lives in `tools/cold_sender_bot.py` `build_msg()`.

## 2. Standing Constraints (NEVER violate)

1. **No em dashes (\u2014), no en dashes (\u2013), no "$" in any campaign copy.** The sender asserts this; sanitize() exists because scraped text broke it once.
2. **Verbatim signature card** (`tools/signature_nico.html`, 2,778 bytes) appended to every send inside `<div data-smartmail="gmail_signature">`. Never edit it.
3. **MX-verify every email before first send** (`state/verify_email.py`, raw DNS UDP to 8.8.8.8/1.1.1.1/9.9.9.9).
4. **Check suppression list before every send** (`tools/suppression_list.json`) — removal requests and permanent bounces never get mail again.
5. **WhatsApp only for warm leads** (people who replied). Never cold-blast WhatsApp.
6. **Bounce-fix-before-new-lists rule:** all permanent bounces must be rescued/reclassified before loading a new list.
7. No images generated in-session. Bots must self-trigger (cron/push), not wait for the user.
8. Message body wrapper: `<div style="font-family:Tahoma,Verdana,sans-serif;font-size:14px;line-height:22px;color:#000000">[body]</div><br>` + signature div.

## 3. Repository Layout (branch `vibe/higgsfield-driver-a4cc2b`)

- `tools/cold_sender_bot.py` — Cold Sender v2. Rotates 3 mailboxes, daily cap ramp, dedupe vs `tools/cold_sent_log.csv`, suppression check, sanitize, per-lead try/except (SKIPPED_BAD_CHAR / SKIPPED_ERROR), logs SUPPRESSED. Key constants: `MAILBOXES=["gmail_cred11788539","irebamiwaree","shopify"]`, `PER_MAILBOX_CAP=170`, `HARD_CEILING=500`, `RAMP_START=40`, `RAMP_STEP=60`, `RAMP_START_DATE="2026-11-29"`, `DAILY_OVERRIDES={"2026-11-29":300}`, `PER_MAILBOX_OVERRIDES={"2026-11-29":100}` (these two expire automatically).
- `tools/apify_leads.json` — THE SEND QUEUE. Leads: {name, site, email, category, city}. New leads are prepended (sender works front to back). **Purged 2026-11-29: 480 → 83** (fresh states only + Shopify/Woo only, per §1); the 397 removed leads live in `tools/archived_old_queue.json` and must not be reloaded.
- `tools/cold_sent_log.csv` — dedupe basis + daily counter. Row: [utc_time, email, brand, status, gateway_ref, mailbox].
- `tools/suppression_list.json` — {emails: [...], domains: [...]}.
- `tools/lead_replies_bot.py` — replies/bounces watcher (GREEN, run 46279435933+). Classifies mailer-daemon bounces, tags human vs auto replies, sets temp-delay rechecks. Writes `tools/lead_replies_report.json`.
- `tools/contact_solver.py` + `tools/bounce_targets.json` — contact-form solver. Append an entry to bounce_targets.json and PUSH → workflow self-triggers (~60s). Results via `gh run view <id> --log`. External forms often Cloudflare-blocked (FAIL_HTTP).
- `tools/new_leads_2026-11-29.csv` — shareable CSV of unsent queue (200 rows, 2026-11-29).
- `tools/us_business_pool_1500.csv` — bonus pool: 1,500 US businesses with email+phone (PROCESSED 2026-11-30: 49 WooCommerce survivors queued; do NOT reload raw rows, run `tools/process_pool.py` instead).
- `tools/signature_nico.html` — verbatim signature card.
- `mcp_server.py` + `README_MCP.md` — MCP server exposing the flow as tools (queue, send, sweep, ad research, add leads, suppression, Higgsfield passthrough, commit/push).
- `state/` — durable copies of sandbox state: master CSV, bounce log, replies log, SB7 template, verify_email.py, gateway helper (gw.py), harvest/processing scripts.
- `.github/workflows/cold_sender.yml` — cron 14:00 + 20:00 UTC (9AM + 3PM NY). Commit step hardened: `git pull --rebase` + retry push (after a push conflict once lost a send log).
- `.github/workflows/lead_replies.yml` — every 6h.
- `.github/workflows/contact-solver.yml`, `email-verify.yml` — push-triggered.
- Workflows CANNOT be triggered via `gh workflow run` (403) and secrets CANNOT be set via `gh secret set` — the user clicks "Run workflow" manually on GitHub.

## 4. Credentials & Connectors (Mistral org settings)

- **Mistral API key** — user generates at console.mistral.ai; stored in sandbox at `/workspace/leadgen/.hfkey` (chmod 600, NEVER commit). Sandbox resets wipe it; ask the user to paste a fresh one. Old keys should be revoked (security standing note).
- **Gmail connector** — 3 oauth2 credentials, ALL aliases of ONE inbox:
  - `gmail_cred11788539` (default, nico) — cold outreach
  - `irebamiwaree` — warm/replies inbox role (Vera Moore's thread lives here; unreachable via session tools, but REACHABLE via REST gateway with credentialsName)
  - `shopify` — spare/third rotation
- **Apify connector** — name `apify_b55e`, TWO credentials ("default" and "wareez") — **both point to the SAME Apify account** (proven: identical lead history + shared charge limit). $5 monthly platform credit is EXHAUSTED as of 2026-11-29 (~$5.18 billed). Resets monthly (~Dec 29). Old connector `apify_07bc` = dead old account, can be deleted.
- **GitHub** — repo `reeztech1-afk/rez`, gh CLI authenticated.

## 5. Gateway Patterns (REST — the session tools only reach DEFAULT credentials)

```python
KEY = open("/workspace/leadgen/.hfkey").read().strip()
# FULL WORKING HELPER: state/gw.py (Mistral gateway for Apify). Same pattern for Gmail:
url = f"https://api.mistral.ai/v1/connectors/{CONN}/tools/{TOOL}/call"
body = {"credentialsName": cred, "arguments": {...}}   # Bearer KEY
```

- Gmail CONN: use the Gmail connector's id (find via connector tools list); tools: `send_email` (to[], subject, body, htmlBody, replyToMessageId), `search_threads` (Gmail syntax, pageSize ≤ 50 + nextPageToken), `get_thread` (threadId).
- Apify CONN: `apify_b55e`; tools: `call-actor` (args: actor, input, maxTotalChargeUsd, waitSecs=0 mandatory — else 504), `get-actor-run` (runId, waitSecs 40 poll), `get-dataset-items` (datasetId, limit, offset), `fetch-actor-details` (returns markdown), `get-key-value-store-record` (keyValueStoreId, **recordKey** — not "key"), `search-actors`.
- **Quirks:** 429s are common → sleep 30s + retry. pageSize=100 returns garbage (use 50). Gateway wraps results as {"content":[{"type":"text","text":...}]} → parse with `json.JSONDecoder().raw_decode(text)` to tolerate trailing data. curl is blocked; use python urllib with ssl no-verify.

## 6. Apify Actor Intel (pricing/free tiers, tested 2026-11-29)

| Actor | Model | Free tier | Verdict |
|---|---|---|---|
| `pnda/shopify-woocommerce-stores` | $0.00315/store pay-per-event | 25 stores/run, 2 runs/day, 5 runs/mo — HARD self-gate, refuses paid stores | good daily trickle: 50/day free |
| `insanedev/shopify-store-list` | $0.0055/lead | 50 stores per 30 DAYS per account (sample) | sample used up |
| `apivault_labs/website-leads-database` | $0.003/record | none, but bills $5 credit happily | **BEST: $5 → ~1,600 records.** Input: workflow=export, platforms=["shopify_sites","woocommerce_sites"] (exact enum!), country=["US"], hasEmail=true, outputPreset="contacts", sortBy="Last Found", sortDesc=true, maxItems≤1600/run. Continuation: copy resumeInput from KV record EXPORT_CONTINUATION |
| `sandy_yclept/shopify-store-leads` | $3.2/1K, bills only stores with email | unknown | untested |
| `storeinspect/shopify-store-search` | per store | 25 free trial rows | untested |
| `clearpath/shopify-store-leads` | ? | ? | untested |

Supply math: free tier ≈ 250 stores/month vs 15,000/month burn at 500/day. **Fix = Apify credit top-up ($5 ≈ 1,600 leads) or Starter $39/mo.**

Processing pipeline (proven): fetch dataset → dedupe (queue + cold_sent_log + suppression + master + known_domains.json) → MX verify → filter legal/HR inboxes (privacy@ dpo@ legal@ abuse@ careers@ hr@ jobs@ press@ media@ dmca@) → prepend to queue. Reference scripts: `state/process_pools.py`, `state/process_pnnda.py` (note: its inline MX builder had a double-join bug — fixed version is in process_pnnda.py's mx_ok, retested 24/24).

## 7. Bounce Taxonomy & Recovery

- 550 = permanent. 554 5.7.1 = domain block (treat permanent). "retry for N hours" = temp delay (recheck at window). "domain couldn't be found" = NXDOMAIN dead.
- On permanent bounce: add email (+domain if junk) to suppression, log to `state/bounce_log_w47.csv`, optionally queue domain to contact solver.
- **Send-log crisis playbook** (if a run's commit-push fails, the log is lost → next run would RE-SEND): recover recipients via Gmail REST gateway search `newer_than:1d from:me subject:"video idea for"` per mailbox, pageSize 50 + nextPageToken, dedupe, rebuild `cold_sent_log.csv` (reference: `state/rebuild2.py`).
- Bounce status 2026-11-29: rate ~2% of 285 sends = healthy. 11 bounce-rescues delivered (message IDs in master CSV), FORGO parked (all 3 printed addresses dead), 6 temp-delays to recheck (Aminnah, Aqua Jet Razor, Central Nail Supply, Niagara Cyclo Massage, label.m USA→permanent, Trynatics→suppressed).
- Removal requests: exactly one ever — norma@yoganorma.com (confirmed, suppressed).

## 8. Active Deals (CRM)

- **Sue Phillips (Sue Phillips Parfums) — HOTTEST.** WhatsApp +1 917 449 1134 (channel locked: NO more email). Loves the videos ("the video look great"). Corrected video (spray neck not face on plane) is rendered and ready; WhatsApp delivery message drafted (user pastes it with the link). NEXT: when she reacts, Stage 3 price reveal — "A set of three across the line is a flat one-time rate, want the numbers?" — **the user's set-of-three price figure was NEVER provided; ask for it.** **Handles verified 2026-11-30 from her site/press page:** IG @scentfullysue (main, ~51K) + @suephillipsfragrance + @scenterprises + @therealSuePhillips; TikTok @scentfullysue (~469, her gap); X @scentfullysue (4,633 posts); FB @SuePhillipsFragrance (~6.4K); Threads @scenterprises (815); YouTube + Pinterest present. Angle: IG fortress, TikTok empty, production problem not content problem. She asked in email "explain who you are and what you do" (replies log) — answer that with the corrected video delivery. User is running a trust-first sequence (deliver video free, engage her posts, teach the TikTok gap, THEN weekly pitch). **USER RULE: do NOT mention the AI video service in any trust-phase message.** Touch 1 = deliver corrected video + who-we-are line only; Touch 2 = silent engagement; Touch 3 = TikTok gap observation ending with calibrated question, no service mention; Touch 4 = weekly pitch ONLY if she brings up content or asks what we do.
- **Vera Moore Cosmetics** — replied warmly. Her thread is in the irebamiwareez mailbox. Reply drafted (asks WhatsApp permission). User's choice: Option A (they paste it themselves) or Option B (send from nico's mailbox; need her email address).
- **Mohamad (Ali Beauty Supply)** — WhatsApp +1 954 701 3478, owes a pick of 5 AI influencer characters → then reel concepts + content plan.
- **Dee (MAHI)** — 15s "Saucy Mahi" narration version delivered; video in process.
- **Goodnow Farms** — site pitch sent, awaiting reply. Their auto-reply + one human (AV Labs) already tagged by replies bot.
- **10 rescued brands** — day-3 follow-up date = 2026-12-02.
- **Vera watch + temp-delay rechecks** — see replies_log.

## 9. Bots Status

| Bot | Status | Blocker |
|---|---|---|
| Lead-replies (Bot 2) | BUILT, GREEN, cron 6h | — |
| Auto-reply agent (Bot 5) | BUILT 2026-11-30 (`tools/auto_reply_agent.py` + `tools/reply_playbook.md`, cron 01:15/07:15/13:15/19:15 UTC offset from Bot 2) | thinks on its own: classifies inbound per mailbox (REMOVE/DECLINE/PRICE/STORY/INTERESTED/QUESTION), drafts via Mistral chat API with the playbook as knowledge base (templates as fallback), sends threaded replies (replyToMessageId) with wrapper + signature card; permanent bounces and removal requests auto-suppressed; one reply per thread, cap 12/run; REPLY_DRY_RUN=1 for draft-only; MCP tool `auto_reply` |
| Pool rescue pass | TESTED 2026-11-30: 0 yield (`tools/pool_state_rescue.py`) | deep-probes the pool's 396 state-unknown rows through about/faq/shipping pages; only 1 state recoverable, pool is EXHAUSTED. Do not rerun without a new pool. Eachspy reality: categories are top-30 global traffic only, so focused-state yield is thin (NV: 0 even on 22 niche categories); beauty categories are giant brands (MAC, Clinique, Huda) - curated small-brand niche list is now the default in Bot 4 |
| Cold sender v2 (Bot 2b) | BUILT, GREEN, cron 9AM+3PM NY | — |
| Lead-harvest (Bot 4) | BUILT, GREEN (first run 2026-11-30: 11 verified leads) | cron 11:30 UTC daily; $0 eachspy source, categories rotate by day; **dynamic state focus** (added 2026-11-30 per user): each run targets ONE fresh state that has zero sends today (fewest-sends state as fallback; STATE_FOCUS env overrides) |
| Contact solver | BUILT, push-triggered | — |
| Ad-research (Bot 3) | BUILT, GREEN (local smoke test: 7/10 transcripts, 2 concepts) | manual-trigger only, user clicks Run workflow (Ad Research Bot); runner IPs may hit YouTube 429s (bot degrades to NO_TRANSCRIPT rows) | — spec in §10 |
| YouTube portfolio (Bot 1) | spec'd | blocked on user's Composio YouTube MCP setup |
| Goodnow Pages workflow | fails until user enables GitHub Pages once in repo settings | — |
| MCP server (`mcp_server.py`) | BUILT, GREEN (stdio handshake + tools verified locally) | runs client-side; see README_MCP.md |

## 10. Next Task Queue (priority order)

1. ~~Ad-research bot script~~ **DONE 2026-11-29**: `tools/ad_research_bot.py` + manual-trigger `.github/workflows/ad_research.yml`. yt-dlp flat search, youtube-transcript-api transcripts (fallback: yt-dlp auto-subs json3, needs curl_cffi for impersonation), first-15s hook types, scene beats, CTAs, pacing, output `tools/ad_research_report.json` + SB7 Level B six-beat concepts. Tune queries via AD_QUERIES env.
1b. **Queue purged 2026-11-29** (user-approved): old pre-pivot leads incl. banned states removed; 83 unsent fresh-state Shopify/Woo leads remain, roughly one day at cap 100. Top-up or new harvest needed urgently.
2. **Lead supply** — DAILY HARVEST LIVE (see §9 Bot 4) + **pool processed 2026-11-30** (`tools/process_pool.py` ran the 1,500-row bonus pool through the full pipeline: dedupe vs queue/sent/suppression/master/archived, platform detect, commerce gate, fresh-state verify, email hygiene, MX gate; 49 kept, all WooCommerce, prepended to queue; full breakdown in `tools/pool_processed.json`; script is reusable for any future pool CSV). Apify top-up or pnda free tier (50/day) still the scale fix. Original note: process `tools/us_business_pool_1500.csv` if the user wants; otherwise wait for Apify credit reset (~Dec 29) or user top-up ($5 → ~1,600 leads via apivault, exact input in §6).
3. **Sue price reveal** (needs user's figure) → build reveal: anchor, inclusions (3 scored videos ready to post), free-rebuild guarantee, deadline.
4. Temp-delay rechecks + day-3 follow-ups (Dec 1–2) via replies bot output.
5. ~~Sales book program~~ **SATISFIED 2026-11-30**: all 5 books distilled into the app KB (see §13 App) and `tools/reply_playbook.md` for the server-side auto-reply agent.
6. Bots 1 & 3 per §9 blockers.

## 12b. App: Nico Lead Machine (Android APK, built 2026-11-30)

- **APK**: `app/nico-lead-machine-v1.1.apk` (committed on this branch; GitHub Releases blocked from the session — user downloads from the branch file view on their phone). Signed with a debug keystore (CN=Android Debug); sideload requires "unknown sources". Verified: apksigner verify OK, aapt2 badging OK, assets + classes.dex present, `node --check` clean.
- **Architecture**: WebView shell (`app/src/index.html` + `app/src/app.js`, package com.nico.leadmachine, minSdk 24 / target 34). Offline-first: localStorage `nlm` key; actions taken offline queue in an outbox that auto-flushes on reconnect (online event + 30s interval). External URLs blocked in WebView.
- **3 bots in-app** (each with visible RULES in the Bots tab, runnable in dry-run/5 or full):
  - SenderBot: sends queue via Mistral Gmail gateway; enforces suppression, dedupe, daily cap, MX, least-used mailbox rotation, wrapper + verbatim signature card (injected at build from `tools/signature_nico.html`), forbidden-char sanitize.
  - Mail Doctor: sweeps mailer-daemon per mailbox; classifies PERMANENT / DOMAIN BLOCK / TEMP / SPAM FLAG / OTHER; auto-suppresses permanent bounces; shows diagnosis + fix per mailbox.
  - ReplierBot: classifies intent (REMOVE/DECLINE/PRICE/STORY/INTERESTED/QUESTION), answers from the KB with one reply per thread, auto-suppresses removals, reply cap.
- **Knowledge base**: 5 books distilled in own words, each idea tagged with the bot that applies it: Fanatical Prospecting, $100M Offers, Challenger Sale, Never Split the Difference, Influence (Knowledge tab reader).
- **Tabs**: Dashboard (stats + toggles + live log), Leads, Inbox (Gmail monitor per mailbox), Bots, Knowledge, Settings (Mistral key, mailboxes, GitHub repo/token for state sync, caps, signature, export/reset).
- **Rebuild**: `python3 app/build_apk.py` (needs JDK at /tmp/jdk, build-tools r34 at /tmp/androidsdk/android-14, platform-34 at /tmp/androidsdk/android-34 — re-download per §11 if sandbox reset; bootstrap commands in git history of the file header comment).
- **Live web deploy (2026-11-30)**: https://nico-lead-machine.vercel.app (Vercel project `nico-lead-machine`, team nicoaistudio) — same app as a PWA; APK also downloadable at https://nico-lead-machine.vercel.app/nico-lead-machine-v1.1.apk. All routes verified 200.
- **Honest limits**: no emulator in sandbox — first-run testing happens on the phone; live send/monitor needs the user's mstrl_ key pasted in Settings.

## 11. Environment Survival Guide

- Sandbox resets happen WITHOUT warning: clone repo back with `gh repo clone reeztech1-afk/rez /workspace/github__reeztech1-afk__rez -- --depth 1` then `git checkout vibe/higgsfield-driver-a4cc2b`. Recover state from `state/`. Recover send logs from Gmail sent mail (§7 playbook). Recreate `/workspace/leadgen/.hfkey`.
- `TZ=America/New_York date` for NY time. curl is BLOCKED (python urllib only). No `gh workflow run` / `gh secret set`.
- GitHub push conflicts mid-run: workflows now `git pull --rebase` before push.

## 12. New Session Bootstrap (paste this to the new chat)

> Read HANDOVER.md in the repo (branch vibe/higgsfield-driver-a4cc2b) fully — it is the complete operating manual. Then: 1) I will paste a fresh Mistral API key, save it to /workspace/leadgen/.hfkey chmod 600. 2) Check the 3PM/9AM cold sender runs and the lead-replies runs via gh run list. 3) Sweep mailer-daemon bounces and new replies. 4) Continue task queue §10 item 1 (ad-research bot).
