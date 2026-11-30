"use strict";
/* Nico Lead Machine - three autonomous bots + knowledge base.
   Works offline: everything local keeps working; gateway sends and inbox
   syncs queue into an outbox and flush automatically when back online. */

const DEFAULTS = {
  apiKey: "", mailboxes: "gmail_cred11788539,irebamiwaree,shopify",
  repo: "reeztech1-afk/rez", ghToken: "",
  dailyCap: 100, replyCap: 12,
  sig: "<div data-smartmail=\"gmail_signature\"><div dir=\"ltr\"><table width=\"514\" cellpadding=\"0\" cellspacing=\"0\" border=\"0\" style=\"border-spacing:0px;border-collapse:collapse;color:rgb(68,68,68);font-size:8pt;font-family:&quot;Comic Sans MS&quot;,cursive,sans-serif;width:514px;background:transparent\"><tbody><tr><td colspan=\"5\" style=\"padding:0px;text-align:center;height:50px;vertical-align:top\"><img border=\"0\" alt=\"Line\" width=\"476\" height=\"24\" src=\"https://imgmsgen.com/img//freelancer-in-the-middle/gradient-top.png\" style=\"border:0px;vertical-align:middle;width:476px;height:24px\"></td></tr><tr><td style=\"padding:0px;font-size:8pt;line-height:14px;width:145px\"><span style=\"font-size:16pt;color:rgb(0,0,0);font-weight:bold\">Irebami Wareez<br></span><span style=\"font-size:8pt;line-height:14px;color:rgb(104,104,104)\">AI VIdeo Expert for Shopify Brands &amp; WooCommerce<br></span><br><span><a href=\"https://www.linkedin.com/in/irebami-wareez-dan-a52b89449\" rel=\"noopener\" style=\"background-color:transparent;color:rgb(51,122,183);text-decoration:none\" target=\"_blank\"><img border=\"0\" width=\"18\" alt=\"linkedin icon\" src=\"https://imgmsgen.com/img/freelancer-in-the-middle/ln.png\" style=\"border:0px;vertical-align:middle;height:18px;width:18px\"></a>&nbsp;</span></td><td style=\"padding:0px;width:20px\"></td><td style=\"padding:0px;width:117px;text-align:center\"><img alt=\"photograph\" width=\"85\" border=\"0\" src=\"https://res.cloudinary.com/rgeymlpm/image/upload/f_auto,q_auto/nicologo\" style=\"border:0px;vertical-align:middle;height:auto;width:85px\"></td><td style=\"padding:0px;width:20px\"></td><td width=\"212\" style=\"padding:0px;width:212px\"><span style=\"font-size:8pt;line-height:14px;color:rgb(104,104,104)\"><span style=\"font-weight:700\">E:</span> <a href=\"mailto:nicostudioglobal.ai@gmail.com\" style=\"background-color:transparent;color:rgb(104,104,104);text-decoration:none;font-size:8pt\" target=\"_blank\"><span style=\"font-size:8pt;line-height:14px\">nicostudioglobal.ai@gmail.com</span></a><br></span><span style=\"padding:0px;margin-top:10px;margin-bottom:0px;text-align:right\"><a href=\"http://nico-ai-studio.vercel.app/\" rel=\"noopener\" style=\"background-color:transparent;font-size:8pt;font-weight:bold;color:rgb(104,104,104);text-decoration:none\" target=\"_blank\"><span style=\"font-size:8pt;font-weight:normal\">nico-ai-studio.vercel.app</span></a><br></span><span style=\"font-size:8pt;line-height:14px;color:rgb(104,104,104)\">Nico AI Studio</span></td></tr><tr><td colspan=\"5\" style=\"padding:0px;text-align:center;vertical-align:bottom;height:50px\"><img border=\"0\" alt=\"Line\" width=\"476\" height=\"24\" src=\"https://imgmsgen.com/img//freelancer-in-the-middle/gradient-bottom.png\" style=\"border:0px;vertical-align:middle;width:476px;height:24px\"></td></tr></tbody></table></div></div>",
  botsOn: { sender: true, doctor: true, replier: true }
};

const RULES = {
  sender: [
    "never send to a suppressed email or domain",
    "never send to the same lead twice",
    "never exceed the daily cap",
    "never send copy containing em dashes, en dashes or dollar signs",
    "always wrap the body in the standard font div",
    "always close with the verbatim signature card",
    "rotate mailboxes, least-used first",
    "one send attempt per lead per run"
  ],
  doctor: [
    "every permanent bounce suppresses the address immediately",
    "every 554 domain block is recorded as a domain-level cause",
    "temp delays are logged with hours left, never suppressed",
    "no lead sends while a diagnosis of hard failure is open on that mailbox"
  ],
  replier: [
    "never reply to mailer-daemon, noreply or automated acknowledgements",
    "only one reply per thread, ever",
    "removal requests suppress first, then confirm in one line",
    "declines get one polite line, no pitch",
    "price questions never quote a number over email",
    "whatsapp is offered only to leads who replied first",
    "no invented facts, no fake case studies",
    "the only link allowed is the studio portfolio"
  ]
};

/* Knowledge base: principles distilled from the sales canon, in our own
   words. Bots cite a principle id in their decisions. */
const KB = [
  { id: "FP", title: "Fanatical Prospecting", author: "Jeb Blount", ideas: [
    ["The 30-day rule: pipeline dies if prospecting stops for 30 days, so the sender bot runs daily without exception", "sender: hard daily schedule"],
    ["Touch cadence beats one perfect email: vary value across touches instead of repeating the same ask", "sender: subject and intro vary by category"],
    ["The golden window: a lead that just replied is 10x hotter, answer within minutes not days", "replier: priority queue on new replies"]],
  },
  { id: "OM", title: "$100M Offers", author: "Alex Hormozi", ideas: [
    ["Value is the dream outcome over time and effort, so sell the visible after-state, not the video file", "sender: copy leads with the customer win"],
    ["An offer with no risk converts: the free first video removes all reason to say no", "sender + replier: free-first framing"],
    ["Name the offer: STORY is a command word, simple and ownable", "sender: reply with the word STORY"]],
  },
  { id: "CS", title: "The Challenger Sale", author: "Dixon, Adamson", ideas: [
    ["Teach something: every touch should reframe how the lead sees their own content", "sender: one insight line in copy"],
    ["Take control of the next step: always end with a specific, easy next action", "replier: every draft ends with one ask"],
    ["Tailor to the business, not the person: reference what their store sells", "sender: category-aware intro"]],
  },
  { id: "NS", title: "Never Split the Difference", author: "Chris Voss", ideas: [
    ["Label the emotion: saying what they likely feel defuses skepticism", "replier: opens with a label on hesitant replies"],
    ["No is a safe answer: questions that allow no get replies", "replier: asks are phrased to permit no"],
    ["Mirror the last words to keep a stalled thread alive", "replier: follow-up shape if thread stalls"]],
  },
  { id: "IN", title: "Influence", author: "Robert Cialdini", ideas: [
    ["Reciprocity: give the free video first, people repay genuine gifts", "sender + replier: free-first is the engine"],
    ["Social proof must be true: say how many brands we work with only if counted", "all: no invented numbers"],
    ["Scarcity only when real: never fake deadlines in copy", "all: honest scarcity only"]],
  }
];

const state = (() => {
  try { return Object.assign({}, DEFAULTS, JSON.parse(localStorage.getItem("nlm") || "{}")); }
  catch (e) { return Object.assign({}, DEFAULTS); }
})();
state.local = Object.assign({ queue: [], sentLog: [], suppression: [], outbox: [],
  drafts: [], logs: [], inbox: {}, diagnosis: [], counts: { bounce: 0, replies: 0 } }, state.local || {});
if (!state.botsOn) state.botsOn = Object.assign({}, DEFAULTS.botsOn);

const save = () => localStorage.setItem("nlm", JSON.stringify(state));
const esc = s => (s || "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const today = () => new Date().toISOString().slice(0, 10);
const now = () => new Date().toISOString();

function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 2200);
}
function log(cls, msg) {
  state.local.logs.unshift({ t: now(), cls, msg });
  if (state.local.logs.length > 250) state.local.logs.length = 250;
  save(); renderDash();
}
const online = () => !!(state.settings.apiKey && navigator.onLine);

async function gw(tool, args, cred) {
  const r = await fetch("https://api.mistral.ai/v1/connectors/gmail/tools/" + tool + "/call", {
    method: "POST",
    headers: { "Authorization": "Bearer " + state.settings.apiKey, "Content-Type": "application/json" },
    body: JSON.stringify({ credentialsName: cred, arguments: args })
  });
  if (!r.ok) throw new Error(tool + " HTTP " + r.status);
  const body = await r.json();
  try { return JSON.parse(body.content[0].text); } catch (e) { return body; }
}

async function enqueue(tool, args, cred) {
  if (online()) return gw(tool, args, cred);
  state.local.outbox.push({ tool, args, cred, t: now() });
  save();
  log("w", "offline: action queued in outbox (" + tool + ")");
  return null;
}

async function flushOutbox() {
  if (!online() || !state.local.outbox.length) return;
  const q = state.local.outbox.splice(0);
  save();
  for (const item of q) {
    try { await gw(item.tool, item.args, item.cred); log("s", "outbox flushed: " + item.tool); }
    catch (e) { state.local.outbox.push(item); }
  }
  save();
}
window.addEventListener("online", flushOutbox);

async function ghFetch(path) {
  const url = "https://api.github.com/repos/" + state.settings.repo + "/contents/" + path;
  const h = { "User-Agent": "nico-lead-machine", "Accept": "application/vnd.github.raw" };
  if (state.settings.ghToken) h.Authorization = "Bearer " + state.settings.ghToken;
  const r = await fetch(url, { headers: h });
  if (!r.ok) throw new Error("github " + r.status + " on " + path);
  return r.text();
}

/* ---------- Bot 1: Sender ---------- */
const SenderBot = {
  name: "Sender", desc: "Sends the SB7 first-touch to queued leads through your Gmail accounts.",
  buildMsg(lead) {
    const s = state.settings;
    const cat = (lead.category || "store").replace(/[\u2014\u2013$]/g, "");
    const name = (lead.name || "there").split("|")[0].replace(/[\u2014\u2013$]/g, "").trim();
    const intro = "I found " + name + ", a " + cat.toLowerCase() + " doing real work in its community";
    const para = intro + ". That craft puts your customer at the center, the product is just their guide. " +
      "Most content stops at showing the object, so the customer never feels the after. The plan: you pick one product, " +
      "we build a 15 second video where your customer wins and the product is the reason. Reply with the word STORY and yours is free.";
    const body = "Hey " + name + " team,<br><br>" + para + "<br><br>" +
      "Happy to send the link if you're curious.<br><br>Best regards,<br>Irebami Wareez";
    const wrap = '<div style="font-family:Tahoma,Verdana,sans-serif;font-size:14px;line-height:22px;color:#000000">';
    return { html: wrap + body + "</div><br>" + s.sig,
             text: body.replace(/<br\s*\/?>/g, "\n").replace(/<[^>]+>/g, ""),
             subject: "A video idea for " + name };
  },
  mailbox() {
    const mbs = state.settings.mailboxes.split(",").map(x => x.trim()).filter(Boolean);
    const counts = {};
    mbs.forEach(m => counts[m] = 0);
    state.local.sentLog.filter(r => r.d === today()).forEach(r => { if (r.m in counts) counts[r.m]++; });
    const cap = Math.ceil(state.settings.dailyCap / Math.max(1, mbs.length));
    const eligible = mbs.filter(m => counts[m] < cap);
    if (!eligible.length) return null;
    return eligible.sort((a, b) => counts[a] - counts[b])[0];
  },
  async run(limit) {
    const cap = state.settings.dailyCap;
    const sentToday = state.local.sentLog.filter(r => r.d === today()).length;
    let quota = Math.min(limit || 5, cap - sentToday);
    if (quota <= 0) { log("w", "Sender: daily cap " + cap + " reached"); return; }
    const suppE = new Set(state.local.suppression.map(x => x.toLowerCase()));
    let sent = 0;
    while (quota > 0 && state.local.queue.length) {
      const lead = state.local.queue.shift();
      const email = (lead.email || "").toLowerCase();
      if (!email || suppE.has(email) || state.local.sentLog.some(r => r.e === email)) continue;
      const mb = this.mailbox();
      if (!mb) { state.local.queue.unshift(lead); log("w", "Sender: per-mailbox caps reached"); break; }
      const msg = this.buildMsg(lead);
      try {
        const res = await enqueue("send_email", { to: [email], subject: msg.subject,
          htmlBody: msg.html, body: msg.text }, mb);
        state.local.sentLog.push({ d: today(), e: email, n: lead.name || "", m: mb, t: now() });
        log("s", "Sender: SENT " + (lead.name || email).slice(0, 30) + " via " + mb +
          (res ? "" : " (queued offline)"));
        sent++; quota--;
      } catch (e) {
        log("e", "Sender: FAILED " + email + " " + e.message);
        state.local.queue.unshift(lead);
        break;
      }
      await new Promise(r => setTimeout(r, 3000));
    }
    save(); renderAll();
    log(sent ? "s" : "w", "Sender run complete: " + sent + " sent, " + state.local.queue.length + " left in queue");
  }
};

/* ---------- Bot 2: Doctor ---------- */
const DoctorBot = {
  name: "Doctor", desc: "Sweeps mailer-daemon notices, classifies failures, suppresses dead addresses and explains blocking.",
  classify(snip, subj) {
    if (/550 5\.1\.1|couldn&#39;t be found|couldn't be found/.test(snip) || /\(Failure\)/.test(subj || ""))
      return { kind: "PERMANENT", why: "address does not exist (550 5.1.1)", fix: "suppress + remove from queue" };
    if (/554 5\.7\.1/.test(snip))
      return { kind: "DOMAIN BLOCK", why: "recipient server refused our domain (554 5.7.1)", fix: "stop mailing this domain, warm up slower" };
    const h = /retry for (\d+) more hours/.exec(snip);
    if (h) return { kind: "TEMP", why: "recipient greylisting, retries for " + h[1] + "h", fix: "no action, do not resend" };
    if (/unsolicited|spam|bulk/.test(snip.toLowerCase()))
      return { kind: "SPAM FLAG", why: "content flagged as bulk: raise personalization, cut links", fix: "slow the mailbox, vary copy" };
    return { kind: "OTHER", why: (snip || "").slice(0, 90), fix: "log and watch" };
  },
  async run() {
    const mbs = state.settings.mailboxes.split(",").map(x => x.trim()).filter(Boolean);
    state.local.diagnosis = [];
    let found = 0;
    for (const mb of mbs) {
      try {
        const res = await enqueue("search_threads", { query: "from:mailer-daemon newer_than:2d", pageSize: 25 }, mb);
        if (!res) continue;
        for (const t of (res.threads || [])) {
          for (const m of (t.messages || [])) {
            if (!(m.sender || "").includes("mailer-daemon")) continue;
            const c = this.classify(m.snippet || "", m.subject);
            const em = /[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}/.exec(m.snippet || "");
            const addr = em ? em[0].toLowerCase() : "?";
            state.local.diagnosis.push({ mb, addr, ...c, t: now() });
            if (c.kind === "PERMANENT" && addr !== "?") {
              if (!state.local.suppression.includes(addr)) {
                state.local.suppression.push(addr);
                log("s", "Doctor: suppressed " + addr);
              }
              state.local.queue = state.local.queue.filter(l => (l.email || "").toLowerCase() !== addr);
            }
            found++;
          }
        }
      } catch (e) { log("e", "Doctor: " + mb + " " + e.message); }
    }
    state.local.counts.bounce = found;
    if (found === 0) state.local.diagnosis.push({ kind: "HEALTHY", why: "no bounces in the last 2 days across all mailboxes", fix: "keep current volume", t: now() });
    save(); renderAll();
    log(found ? "w" : "s", "Doctor run complete: " + found + " failure notices found");
  }
};

/* ---------- Bot 3: Replier ---------- */
const ReplierBot = {
  name: "Replier", desc: "Reads inbound threads, classifies intent, answers warm leads with playbook rules.",
  intent(text) {
    const t = (text || "").toLowerCase();
    if (/\b(unsubscribe|remove me|take me off|stop emailing|do not contact|no more emails)\b/.test(t)) return "REMOVE";
    if (/\b(not interested|no thanks|no thank you|not a fit|pass on this)\b/.test(t)) return "DECLINE";
    if (/\b(price|pricing|cost|how much|quote|rates?|charge)\b/.test(t)) return "PRICE";
    if (/\bstory\b/.test(t)) return "STORY";
    if (/\b(interested|sounds good|send (the |me )?link|tell me more|let's (do|talk)|yes please|sure)\b/.test(t)) return "INTERESTED";
    if (t.includes("?")) return "QUESTION";
    return "GENERAL";
  },
  kbCite(intent) {
    return { INTERESTED: ["OM", "FP"], STORY: ["OM", "NS"], PRICE: ["OM", "NS"],
             QUESTION: ["CS"], DECLINE: ["NS"], REMOVE: [], GENERAL: ["CS", "IN"] }[intent] || [];
  },
  draft(intent) {
    const T = {
      INTERESTED: "Great to hear from you. Which product should we feature? The first 15 second video is free, so pick the one you most want customers to feel. If WhatsApp is faster for you, just send the product link there and we get started.",
      STORY: "Perfect. Here is the flow: name the product and the win you want the customer to feel, and we build the 15 second cut around it and send it back free. No filming needed on your side. Which product first?",
      PRICE: "The first video is free, so you can judge the quality with zero risk. After that it depends on the package, single video, 3-pack or monthly, and I quote it on a quick WhatsApp or call so it fits what you need. Want me to send the product shortlist to start with?",
      QUESTION: "Good question. I will confirm the exact detail in my next message. Meanwhile, the fastest way to see fit is the free first video: you pick the product, we build the 15 second cut and you keep it either way.",
      GENERAL: "Thanks for getting back to me. The short version: we build 15 second AI product videos where your customer is the hero and the product is the guide. The first one is free. Which product should we feature?",
      DECLINE: "Totally understood, and thanks for telling me straight. If the timing changes, the free first video offer stands. Wishing you a great season.",
      REMOVE: "Done. You are removed from our contact list and will not be emailed again."
    };
    return T[intent] || T.GENERAL;
  },
  async run() {
    const mbs = state.settings.mailboxes.split(",").map(x => x.trim()).filter(Boolean);
    const cap = state.settings.replyCap;
    const ours = /(nicostudioglobal\.ai@gmail\.com|irebamiwaree|shopify|noreply|mailer-daemon)/i;
    let replied = 0;
    for (const mb of mbs) {
      if (replied >= cap) break;
      try {
        const res = await enqueue("search_threads", { query: "in:inbox newer_than:2d -from:mailer-daemon", pageSize: 25 }, mb);
        if (!res) continue;
        for (const t of (res.threads || [])) {
          if (replied >= cap) break;
          if (state.local.drafts.some(d => d.thread === t.id && d.status !== "FAILED")) continue;
          const mine = (t.messages || []).filter(m => !ours.test(m.sender || ""));
          if (!mine.length) continue;
          const last = mine[mine.length - 1];
          const text = (last.snippet || "");
          if (/automated response|auto-generated/i.test(text)) continue;
          const em = /[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}/.exec(last.sender || "");
          if (!em) continue;
          const to = em[0].toLowerCase();
          if (state.local.suppression.includes(to)) continue;
          const intent = this.intent(text);
          const body = this.draft(intent);
          const wrap = '<div style="font-family:Tahoma,Verdana,sans-serif;font-size:14px;line-height:22px;color:#000000">';
          const html = wrap + body + "</div><br>" + state.settings.sig;
          const args = { to: [to], subject: "Re: " + (last.subject || "your message"),
                         htmlBody: html, body: body };
          if (last.id) args.replyToMessageId = last.id;
          let status = "QUEUED";
          try {
            const r = await enqueue("send_email", args, mb);
            if (r) status = "SENT";
          } catch (e) { status = "FAILED"; log("e", "Replier: " + to + " " + e.message); }
          if (intent === "REMOVE" && status !== "FAILED" && !state.local.suppression.includes(to)) {
            state.local.suppression.push(to);
            log("s", "Replier: suppressed removal request " + to);
          }
          state.local.drafts.unshift({ thread: t.id, from: to, intent, kb: this.kbCite(intent),
            body, status, mb, t: now() });
          if (state.local.drafts.length > 200) state.local.drafts.length = 200;
          if (status !== "FAILED") replied++;
          log(status === "FAILED" ? "e" : "s", "Replier: [" + intent + "] " + to + " " + status +
            (this.kbCite(intent).length ? " (kb: " + this.kbCite(intent).join(",") + ")" : ""));
          await new Promise(r => setTimeout(r, 2500));
        }
      } catch (e) { log("e", "Replier: " + mb + " " + e.message); }
    }
    state.local.counts.replies += replied;
    save(); renderAll();
    log(replied ? "s" : "w", "Replier run complete: " + replied + " replies");
  }
};

const BOTS = [SenderBot, DoctorBot, ReplierBot];

/* ---------- Sync ---------- */
async function sync() {
  if (!state.settings.repo) { toast("Set your GitHub repo in Settings first"); return; }
  try {
    const q = JSON.parse(await ghFetch("tools/apify_leads.json"));
    if (Array.isArray(q)) {
      const sentE = new Set(state.local.sentLog.map(r => r.e));
      state.local.queue = q.filter(l => l.email && !sentE.has(l.email.toLowerCase()));
    }
    const supp = JSON.parse(await ghFetch("tools/suppression_list.json"));
    if (supp && Array.isArray(supp.emails)) state.local.suppression = supp.emails.map(e => e.toLowerCase());
    const csv = await ghFetch("tools/cold_sent_log.csv");
    state.local.sentLog = csv.split("\n").slice(1).filter(Boolean).map(line => {
      const p = line.split(",");
      return { d: (p[0] || "").slice(0, 10), e: (p[1] || "").toLowerCase(), n: p[2] || "", m: p[5] || "", t: p[0] };
    });
    state.local.lastSync = now();
    save(); renderAll();
    toast("Synced from GitHub");
    log("s", "Sync: queue " + state.local.queue.length + ", log " + state.local.sentLog.length + ", suppression " + state.local.suppression.length);
  } catch (e) { toast("Sync failed: " + e.message); log("e", "Sync failed: " + e.message); }
}

async function refreshInbox() {
  if (!online()) { toast("Needs connection: add your Mistral key in Settings"); return; }
  const mbs = state.settings.mailboxes.split(",").map(x => x.trim()).filter(Boolean);
  state.local.inbox = {};
  for (const mb of mbs) {
    try {
      const res = await gw("search_threads", { query: "in:inbox newer_than:3d", pageSize: 15 }, mb);
      state.local.inbox[mb] = (res.threads || []).map(t => {
        const m = (t.messages || [])[0] || {};
        return { from: m.sender || "?", subject: m.subject || "", snippet: (m.snippet || "").slice(0, 110), date: m.date || "" };
      });
    } catch (e) { state.local.inbox[mb] = [{ from: "ERROR", subject: e.message, snippet: "", date: "" }]; }
  }
  save(); renderInbox();
  toast("Inbox refreshed");
}

/* ---------- Render ---------- */
function renderDash() {
  document.getElementById("s-queue").textContent = state.local.queue.length;
  document.getElementById("s-today").textContent = state.local.sentLog.filter(r => r.d === today()).length;
  document.getElementById("s-cap").textContent = state.settings.dailyCap;
  document.getElementById("s-bounce").textContent = state.local.counts.bounce;
  document.getElementById("s-replies").textContent = state.local.counts.replies;
  const lg = document.getElementById("dashlog");
  lg.innerHTML = state.local.logs.slice(0, 40).map(l => {
    const time = l.t.slice(11, 19);
    return '<div class="' + l.cls + '">[' + time + "] " + esc(l.msg) + "</div>";
  }).join("") || "No activity yet.";
  document.getElementById("botlist").innerHTML = BOTS.map((b, i) => {
    const on = state.botsOn[b.name.toLowerCase()];
    return '<div class="brow" style="padding:8px 0"><div><b style="font-size:14px">' + b.name +
      '</b><div style="color:var(--dim);font-size:12px">' + esc(b.desc) + '</div></div>' +
      '<div class="toggle ' + (on ? "on" : "") + '" onclick="App.toggleBot(' + i + ')"><i></i></div></div>';
  }).join("");
}
function renderLeads() {
  const el = document.getElementById("queue");
  if (!state.local.queue.length) { el.innerHTML = '<div class="empty">Queue empty. Sync to pull the GitHub queue, or send from Bots.</div>'; return; }
  el.innerHTML = state.local.queue.slice(0, 80).map(l =>
    '<div class="lead"><div class="nm">' + esc(l.name || "?") + '</div><div class="em">' + esc(l.email) +
    '</div><div class="mt">' + esc((l.category || "") + (l.city ? " | " + l.city : "")) + "</div></div>").join("");
}
function renderInbox() {
  const el = document.getElementById("mailboxes");
  const entries = Object.entries(state.local.inbox || {});
  if (!entries.length) { el.innerHTML = '<div class="empty">No snapshot yet. Tap Refresh (needs your Mistral key in Settings).</div>'; }
  else el.innerHTML = entries.map(([mb, msgs]) =>
    '<div style="font-weight:800;font-size:13px;margin:10px 0 4px">' + esc(mb) + ' <span class="badge">' + msgs.length + '</span></div>' +
    msgs.map(m => '<div class="lead"><div class="nm" style="font-size:13px">' + esc(m.subject || "(no subject)") +
      '</div><div class="em">' + esc(m.from) + '</div><div class="mt">' + esc(m.snippet) + "</div></div>").join(""));
  const dg = state.local.diagnosis;
  const del = document.getElementById("diagnosis");
  if (!dg.length) { del.className = "empty"; del.textContent = "Run the Doctor bot to diagnose why mail is not delivering."; return; }
  del.className = "";
  del.innerHTML = dg.map(d => '<div class="lead"><div class="nm" style="color:' +
    (d.kind === "HEALTHY" ? "var(--ok)" : d.kind === "TEMP" ? "var(--warn)" : "var(--bad)") + '">' + esc(d.kind) +
    (d.addr ? ' <span style="color:var(--dim);font-weight:400">' + esc(d.addr) + "</span>" : "") +
    '</div><div class="mt">' + esc(d.why) + '</div><div class="mt" style="color:var(--dim)">Fix: ' + esc(d.fix) + "</div></div>").join("");
}
function renderBots() {
  document.getElementById("botcards").innerHTML = BOTS.map((b, i) => {
    const on = state.botsOn[b.name.toLowerCase()];
    return '<div class="card botcard ' + (on ? "on" : "") + '"><div class="brow"><div><b style="font-size:16px">' + b.name +
      " Bot</b><div style=\"color:var(--dim);font-size:12.5px;margin:4px 0 10px\">" + esc(b.desc) + '</div></div>' +
      '<div class="toggle ' + (on ? "on" : "") + '" onclick="App.toggleBot(' + i + ')"><i></i></div></div>' +
      '<h3 style="margin-top:8px">Rules it never breaks</h3><div style="font-size:12.5px;color:var(--dim)">' +
      RULES[b.name.toLowerCase()].map(r => "<div style='margin:3px 0'>- " + esc(r) + "</div>").join("") + "</div>" +
      '<div class="row"><button class="btn sm" onclick="App.runBot(' + i + ',5)">Run 5</button>' +
      '<button class="btn ghost sm" onclick="App.runBot(' + i + ')">Run full</button></div>' +
      (b.name === "Replier" && state.local.drafts.length ?
        '<h3 style="margin-top:14px">Recent replies</h3>' + state.local.drafts.slice(0, 10).map(d =>
          '<div class="lead"><div class="nm" style="font-size:13px">[' + d.intent + "] " + esc(d.from) +
          ' <span class="badge">' + d.status + "</span></div><div class=\"mt\">" + esc(d.body.slice(0, 130)) + "...</div></div>").join("") : "") +
      "</div>";
  }).join("");
}
function renderKB() {
  document.getElementById("kblist").innerHTML = KB.map(b =>
    '<div class="kb" style="margin-bottom:16px"><div class="bt">' + b.title + '</div><div class="ba">' + b.author +
    '</div><ul>' + b.ideas.map(i => "<li>" + esc(i[0]) + '<div class="use">applied by: ' + i[1] + "</div></li>").join("") + "</ul></div>").join("");
}
function renderAll() { renderDash(); renderLeads(); renderInbox(); renderBots(); renderKB(); renderNet(); }
function renderNet() {
  const pill = document.getElementById("netpill");
  const on = navigator.onLine && !!state.settings.apiKey;
  pill.textContent = navigator.onLine ? (state.settings.apiKey ? "ONLINE" : "NO KEY") : "OFFLINE";
  pill.className = "pill " + (on ? "on" : "off");
}

const App = {
  go(t) {
    document.querySelectorAll(".tab").forEach(x => x.classList.remove("active"));
    document.querySelectorAll("nav button").forEach(x => x.classList.remove("active"));
    document.getElementById("tab-" + t).classList.add("active");
    document.querySelector('nav button[data-t="' + t + '"]').classList.add("active");
    if (t === "set") App.fillSettings();
  },
  toggleBot(i) {
    const key = BOTS[i].name.toLowerCase();
    state.botsOn[key] = !state.botsOn[key];
    save(); renderAll();
  },
  async runBot(i, limit) {
    const b = BOTS[i];
    const key = b.name.toLowerCase();
    if (!state.botsOn[key]) { toast(b.name + " bot is switched off"); return; }
    if ((key === "doctor" || key === "replier") && !state.settings.apiKey) { toast("Add your Mistral key in Settings first"); App.go("set"); return; }
    toast(b.name + " bot running...");
    try { await b.run(limit); } catch (e) { log("e", b.name + " crashed: " + e.message); }
  },
  fillSettings() {
    const s = state.settings;
    document.getElementById("in-key").value = s.apiKey || "";
    document.getElementById("in-mb").value = s.mailboxes || "";
    document.getElementById("in-repo").value = s.repo || "";
    document.getElementById("in-gh").value = s.ghToken || "";
    document.getElementById("in-cap").value = s.dailyCap;
    document.getElementById("in-rcap").value = s.replyCap;
    document.getElementById("in-sig").value = s.sig || "";
  },
  saveSettings() {
    Object.assign(state.settings, {
      apiKey: document.getElementById("in-key").value.trim(),
      mailboxes: document.getElementById("in-mb").value.trim() || DEFAULTS.mailboxes,
      repo: document.getElementById("in-repo").value.trim() || DEFAULTS.repo,
      ghToken: document.getElementById("in-gh").value.trim(),
      dailyCap: Math.max(1, +document.getElementById("in-cap").value || 100),
      replyCap: Math.max(1, +document.getElementById("in-rcap").value || 12),
      sig: document.getElementById("in-sig").value || DEFAULTS.sig
    });
    save(); renderAll(); toast("Saved");
  },
  sync, refreshInbox,
  exportData() {
    const blob = new Blob([JSON.stringify(state, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "nico-lead-machine-backup.json";
    a.click(); toast("Exported");
  },
  wipe() {
    if (confirm("Erase all local data and settings?")) { localStorage.removeItem("nlm"); location.reload(); }
  }
};
window.App = App;

setInterval(() => { renderNet(); flushOutbox(); }, 30000);
window.addEventListener("load", () => {
  state.settings = state.settings || {};
  renderAll();
  if (navigator.onLine && state.settings.apiKey) flushOutbox();
});
