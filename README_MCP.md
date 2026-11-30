# MCP Server for the Lead Generation Flow

`mcp_server.py` exposes the whole machine as MCP tools. Any MCP client
(Claude Desktop, Cursor, an IDE agent, or a custom connector) can drive it:
send leads, sweep replies, research ads, add leads, manage suppression,
call Higgsfield, and commit results back to the repo.

## Setup

```bash
pip install "mcp[cli]"        # tested with mcp 2.x (auto-falls back to 1.x API)
git clone https://github.com/reeztech1-afk/rez
export MISTRAL_API_KEY=...    # the mstrl_ key; only sent to api.mistral.ai, never logged
python mcp_server.py          # stdio transport
```

## Claude Desktop / Cursor config

```json
{
  "mcpServers": {
    "vercel": {
      "url": "https://mcp.vercel.com"
    },
    "leadgen-flow": {
      "command": "python3",
      "args": ["/absolute/path/to/rez/mcp_server.py"],
      "env": {
        "MISTRAL_API_KEY": "<your key>",
        "REZ_REPO": "/absolute/path/to/rez"
      }
    }
  }
}
```

## Tools

| Tool | What it does | Needs key |
|---|---|---|
| `queue_status` | queue size, next leads, sent today, quota, mailbox spread, suppression size | no |
| `send_leads` | runs `tools/cold_sender_bot.py` (ramp cap, suppression, dedupe, signature card); refuses if a run seems active | yes |
| `sweep_replies` | runs `tools/lead_replies_bot.py`, returns bounces + replies report | yes |
| `ad_research` | runs `tools/ad_research_bot.py` (queries, results_per_query), returns SB7 concepts | no |
| `harvest_leads` | runs `tools/lead_harvest_bot.py`: $0 eachspy harvest, fresh states + MX gate, prepends to queue | no |
| `add_leads` | MX-verify (only VALID passes) + dedupe vs queue/log/suppression + prepend to queue | no |
| `suppression_add` | add emails/domains; never mailed again | no |
| `higgsfield_call` | passthrough to the Higgsfield connector (`use_higgsfield`, `genjutsu_upload`, `show_result`) | yes |
| `sent_log_tail` / `bounce_log_tail` | read recent log rows | no |
| `commit_push` | commit + push bot outputs (rebase + retry) | no |

## Standing constraints (enforced by the wrapped scripts, not by the client)

- No em/en dashes, no `$` in campaign copy; verbatim signature card on every send.
- MX-verify before first send; suppression list checked before every send.
- WhatsApp only for warm leads. Bounce-fix-before-new-lists.
- The API key stays in the server's environment and is never returned by any tool.
