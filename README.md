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

## 4. Architecture

```
transcript
    │
    ▼
┌────────────┐  chooses the next step (local LLM, checked against what is allowed)
│ supervisor │◄──────────────────────────────────────────────┐
└─────┬──────┘                                               │
      ├──► extractor     reads one line at a time: open work, accepting, done or none?
      │                    open work → title, details, owner; the quote is the line itself
      ├──► deduplicator  for each item:                      │
      │                    memory: similar past decision? rejected before → flag it
      │                    agentic RAG: search_tickets via MCP → judge each result on its own →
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
| `start.py` | One command: installs the packages, gets the models, opens the page |
| `app.py`, `page.html` | The web page: runs the same graph and passes on the person's decisions |
| `fonts/` | Geist, the page's font (SIL Open Font License), so the app works offline |
| `run.py` | Command line: `python run.py meeting.txt` asks you to approve each draft |
| `data/make_meetings.py` | Builds the 30 tuning meetings (`data/bank.py`) and the 30 held-out meetings (`data/bank_test.py`) |
| `eval/run_eval.py` | Runs the 30 held-out meetings and scores them; `eval/gate.py` checks the saved scores in CI |

## 5. Build and run

**The app** (needs Python 3.11+ and [Ollama](https://ollama.com/download); the first start downloads 4.6 GB of models):

```
python start.py
```

It opens a page that does one thing at a time: paste a meeting, watch it being read, then say yes or no to each task. `python make_zip.py` builds the download, with only the files the app needs.

**The command line and the eval:**

```
uv venv .venv && uv pip install -r requirements-dev.txt
ollama pull gemma3:4b && ollama pull bge-m3
python run.py --reset                      # load the sample backlog (30 tickets)
python run.py data/sample_meeting.txt      # approve or reject each draft in the terminal
python eval/run_eval.py                    # the 30-meeting eval (about 15 minutes on a laptop GPU)
```

To use the tools from Claude Desktop or Claude Code, add `python mcp_server.py` as a stdio MCP server.

## Evaluation

**Two sets of 30 meetings**, each built from its own fixed task bank with the right answers known (fixed seed):

- **Tuning set** (`data/bank.py`): a team building an invoicing app. Every prompt and threshold was chosen on it.
- **Held-out set** (`data/bank_test.py`): a different team building a clinic booking app, with its own backlog. The agent never ran on it until it was frozen, and it was scored once. The scores below are from this set.

Each set has 84 task mentions: 30 already in the backlog (worded differently), 30 new tasks, 12 new tasks that come up again in a later meeting (by then they should be duplicates of the ticket created the first time), and 6 ideas the team rejects that come up again later. Each meeting also has 2 to 4 lines that are not tasks (finished work, news, chat, vague wishes). The backlogs have hard look-alikes, such as "backup codes for 2FA" next to "2FA for admins".

The meetings run in order against one tracker, so tickets created in meeting 3 are there for meeting 9. The person approving is simulated: it approves drafts of real tasks, rejects the rejected ideas with the team's reason, and rejects drafts that aren't tasks.

| | Target | Held-out | Tuning |
|---|---|---|---|
| Tasks found (recall) | ≥ 85% | **88%** (74 of 84) | 98% |
| Extracted tasks that are real (precision) | ≥ 85% | **100%** | 100% |
| Duplicates linked to the right ticket | ≥ 80% | **92%** | 100% |
| New tasks wrongly called duplicates | ≤ 10% | **0%** | 3% |
| Returning ideas flagged as already rejected | ≥ 80% | **100%** (6 of 6) | 100% |
| Supervisor steps valid without correction | ≥ 80% | **96%** | 95% |
| Tickets created without approval | 0 | **0** (28 approved, 28 created) | 0 |
| Direct create attempts refused by the MCP server | all | **4 of 4** | 4 of 4 |

About 28 seconds a meeting with Gemma 3 4B on a laptop GPU (RTX 4050, 6 GB).

**What it still gets wrong:** the 10 point gap between the two sets is the honest cost of a small model. All 10 missed tasks are requests or problems put as a plain statement ("Reception wants to drag an appointment to another time"), and the line reader took them for something other than open work. Three duplicates were found by the search but judged to be different work, so they came out as extra drafts; the person reviewing can still reject those.

**Scoring:** an extracted task counts as found when its text or its quote is similar enough (bge-m3 cosine of 0.65 or more) to the right task's title or to the line said in the meeting, matched one to one. The threshold comes from reading the tuning matches by hand: real matches scored 0.78 or more, the closest wrong one 0.60. The gate's targets in `eval/gate.py` were set before any full run.

**What the tuning taught:** the first version failed its own gate (duplicates caught 77%, returning ideas caught 17%), partly because the scorer was too strict and the simulated approver then rejected real tasks. Besides fixing that, three changes mattered for a model this small:

1. Ask about one thing at a time. Asked for a list of tasks it stopped after the first one or added chatter; asked to pick a duplicate from five tickets it mixed up the ids.
2. Take examples from another world. It copied the examples in its prompt into its answers ("Fix login error on Safari" turned up in a meeting about dark mode). They now come from a bakery, and those steps return only a label.
3. Use `127.0.0.1`, not `localhost`. On Windows `localhost` tries IPv6 first and added 2 seconds to every model call.

**Caveat:** the meetings are synthetic and short, written from a template bank with one task per line, and both banks have the same author and structure, so real calls (long, messy, several topics at once) will score lower. The next step is a set of real, anonymised transcripts.

## 6. Launch and signal

- [x] LangGraph supervisor with extractor, deduplicator and writer
- [x] Memory of past decisions (approved, rejected with reason, duplicate)
- [x] Own MCP server for the ticket tools
- [x] Agentic RAG over existing tickets (the agent rewrites its search)
- [x] Human approval before any ticket is created, enforced by the MCP server
- [x] Eval on 30 held-out meetings, gated in CI
- [ ] Connect the MCP server to real Jira or GitHub Issues

See it at [erjon.me/meeting-to-tickets](https://erjon.me/meeting-to-tickets).
