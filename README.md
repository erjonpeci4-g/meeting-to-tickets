# Meeting-to-tickets agent

Paste a meeting transcript and get ticket drafts. The agent finds the action items, checks the tracker for duplicates and past decisions, drafts tickets, and creates nothing until a person approves each one.

## 1. Target

- **Who it's for:** small software teams that run on a ticket tracker (Jira, GitHub Issues) and hold regular planning calls.
- **The person using it:** the team lead or PM who writes up the tickets after each call.

## 2. Market

- Meeting tools (Zoom, Teams, Fireflies, Otter) already write summaries and action items, but they don't check the tracker: the same task gets filed twice, and ideas the team already turned down come back as new tickets.
- Jira and Linear have AI that drafts tickets from text, one at a time, with no memory of what was decided in earlier meetings.
- The gap: dedupe against the real backlog, remember past decisions, and keep a person in charge of what gets created.

## 3. Problem and depth

- **Hard parts:** telling real commitments apart from chat, finished work and vague wishes; telling a duplicate from a ticket on the same topic ("2FA for admins" vs "backup codes for 2FA"); remembering *why* something was rejected; making sure no ticket is ever created without a person saying yes.
- **My depth:** at Borek I build the same kind of thing for conversations (turning what people say into structured work), with structured LLM output and tests for it.

## 4. Architecture

```
transcript
    │
    ▼
┌────────────┐  chooses the next step (local LLM, checked against what is allowed)
│ supervisor │◄──────────────────────────────────────────────┐
└─────┬──────┘                                               │
      ├──► extractor     action items (title, details, owner, quote) as JSON
      ├──► deduplicator  for each item:                      │
      │                    memory: similar past decision? rejected before → flag it
      │                    agentic RAG: search_tickets via MCP → judge results →
      │                    rewrite the query and search again (up to 3 searches) → duplicate / new
      ├──► writer        ticket drafts for new items (title, description, acceptance criteria, labels)
      └──► review        LangGraph interrupt: a person approves or rejects each draft
                           approve → one-time approval id for that exact draft
                           every decision (approved / rejected + reason / duplicate) goes to memory
                          │
                          ▼
                       create   create_ticket via MCP, with the approval id ──────────┘

MCP server (mcp_server.py): search_tickets, get_ticket, create_ticket
   create_ticket refuses anything without an unused approval id whose hash matches the exact title and text.
   There is no "approve" tool, so no agent and no MCP client can approve its own ticket.

Storage: SQLite (tickets, approvals, decisions) · embeddings: bge-m3 · LLM: Gemma 3 4B, both local through Ollama
```

| File | What it does |
|---|---|
| `graph.py` | The LangGraph supervisor, the three agents, human review and create |
| `mcp_server.py` | The MCP server with the ticket tools (works with any MCP client, such as Claude Desktop) |
| `store.py` | Tracker, approvals and decision memory (SQLite), hybrid search |
| `run.py` | Command line: `python run.py meeting.txt` asks you to approve each draft |
| `data/make_meetings.py` | Builds the 30 test meetings from `data/bank.py` |
| `eval/run_eval.py` | Runs all 30 meetings and scores them; `eval/gate.py` checks the saved scores in CI |

## 5. Build and run

```
uv venv .venv && uv pip install -r requirements.txt
ollama pull gemma3:4b && ollama pull bge-m3
python run.py --reset                      # load the sample backlog (30 tickets)
python run.py data/sample_meeting.txt      # approve or reject each draft in the terminal
python eval/run_eval.py                    # the 30-meeting eval (about RUN_TIME on a laptop GPU)
```

To use the tools from Claude Desktop or Claude Code, add `python mcp_server.py` as a stdio MCP server.

## Evaluation

**Test set:** 30 meetings of a made-up team building an invoicing app, built from a fixed task bank with the right answers known (`data/bank.py`, fixed seed). 84 task mentions: 30 tasks already in the backlog (worded differently), 30 new tasks, 12 new tasks that come up again in a later meeting (by then they should be duplicates of the ticket created the first time), and 6 ideas the team rejects that come up again later. Each meeting also has 2 to 4 lines that are not tasks (finished work, news, chat, vague wishes). The backlog has hard look-alikes, such as "backup codes for 2FA" next to "2FA for admins".

The meetings run in order against one tracker, so tickets created in meeting 3 are there for meeting 9. The person approving is simulated: it approves drafts of real tasks, rejects the rejected ideas with the team's reason, and rejects drafts that aren't tasks.

RESULTS_TABLE

**Caveat:** the meetings are synthetic and short, written from a template bank, so real calls (long, messy, several topics at once) will score lower. The next step is a set of real, anonymised transcripts.

## 6. Launch and signal

- [x] LangGraph supervisor with extractor, deduplicator and writer
- [x] Memory of past decisions (approved, rejected with reason, duplicate)
- [x] Own MCP server for the ticket tools
- [x] Agentic RAG over existing tickets (the agent rewrites its search)
- [x] Human approval before any ticket is created, enforced by the MCP server
- [x] Eval on 30 meetings, gated in CI
- [ ] Connect the MCP server to real Jira or GitHub Issues
- [ ] Web demo on erjon.me

**Portfolio plan:** this project is its own entry on erjon.me (erjonpeci4-g/portfolio); its code stays in this repo. The entry is a page with the architecture, the eval scores from `eval/summary.json`, and an interactive demo: paste a transcript, see the drafts, approve or reject them, and see the tickets appear in a demo tracker that resets every hour. Hosting gets agreed with Erjon before anything is deployed, and the portfolio is deployed only when he asks.
