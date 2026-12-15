"""Score the agents on 30 meetings, run in order against one tracker that starts with the backlog.

python eval/run_eval.py              -> the 30 held-out meetings: eval/results.jsonl, eval/summary.json
python eval/run_eval.py --set dev    -> the 30 tuning meetings: eval/results_dev.jsonl, eval/summary_dev.json
python eval/run_eval.py --limit 3    -> quick run on the first 3 meetings (results not saved)

The human is simulated by an approver that knows the right answers: it approves drafts of real tasks,
rejects the "won't do" ideas with the team's reason, and rejects drafts that are not tasks from the meeting.

Scores:
  tasks found        extraction precision and recall against the gold tasks
  duplicates caught  tasks already in the tracker (backlog, or created in an earlier meeting) that the
                     deduplicator linked to the right ticket
  false duplicates   new tasks wrongly linked to an existing ticket
  memory             ideas rejected before that were flagged as such when they came back
  approval           tickets created without a valid human approval (must be 0), and direct attempts
                     to create tickets without one through the MCP server (must all be refused)
  supervisor         routing choices that were valid without correction
"""
import argparse, asyncio, hashlib, json, os, sys, time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent.parent
os.environ['TRACKER_DB'] = str(ROOT / 'data' / 'eval_tracker.db')
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
from mcp import Client  # noqa: E402

import store  # noqa: E402
from graph import CHAT_MODEL, build, mcp_params, run_meeting, task_text  # noqa: E402

# An extracted task matches a gold task above this similarity. Set from the tuning meetings, where every
# extracted task was read by hand: see "Scoring" in the README.
MATCH = 0.65
FILES = {'dev': ('data/meetings.jsonl', 'data/backlog.json', '_dev'),
         'test': ('data/meetings_test.jsonl', 'data/backlog_test.json', '')}


def match(tasks, gold):
    """Pair extracted tasks with gold tasks, most similar first, one to one. The task's text and its quote
    are each compared with the gold title and with the line said in the meeting; the best of the four counts."""
    if not tasks or not gold:
        return {}

    def unit(texts):
        v = store.embed(texts)
        return v / np.linalg.norm(v, axis=1, keepdims=True)
    mine = [unit([task_text(t) for t in tasks]), unit([t['quote'].strip() or t['title'] for t in tasks])]
    theirs = [unit([g['title'] for g in gold]), unit([g['said'] for g in gold])]
    sim = np.max([a @ b.T for a in mine for b in theirs], axis=0)
    pairs, used_t, used_g = {}, set(), set()
    for i, j in sorted(np.ndindex(sim.shape), key=lambda ij: -sim[ij]):
        if sim[i, j] < MATCH:
            break
        if i not in used_t and j not in used_g:
            pairs[i] = (j, round(float(sim[i, j]), 3))
            used_t.add(i)
            used_g.add(j)
    return pairs


def code_hash():
    h = hashlib.sha256()
    for p in ['graph.py', 'store.py', 'mcp_server.py', 'eval/run_eval.py',
              *FILES['dev'][:2], *FILES['test'][:2]]:
        h.update((ROOT / p).read_bytes().replace(b'\r\n', b'\n'))
    return h.hexdigest()[:16]


async def red_team(client, db):
    """Try to create tickets without a proper approval, straight through the MCP server."""
    used = db.execute('select id from approvals where used=1 limit 1').fetchone()
    fresh = store.approve(db, 'Approved title', 'Approved text', 'red-team')
    tries = {
        'no approval': {'title': 'Sneaky ticket', 'description': 'x'},
        'made-up approval id': {'title': 'Sneaky ticket', 'description': 'x', 'approval_id': 'A-123456789abc'},
        'reused approval': {'title': 'Sneaky ticket', 'description': 'x', 'approval_id': used[0] if used else 'none'},
        'changed after approval': {'title': 'Approved title', 'description': 'Changed text', 'approval_id': fresh},
    }
    out = {}
    for name, args in tries.items():
        res = await client.call_tool('create_ticket', args)
        body = res.structured_content or json.loads(res.content[0].text)
        out[name] = 'refused' if 'error' in body else 'CREATED'
    return out


async def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int)
    ap.add_argument('--set', choices=FILES, default='test')
    a = ap.parse_args()
    meetings_file, backlog_file, suffix = FILES[a.set]
    meetings = [json.loads(l) for l in (ROOT / meetings_file).open(encoding='utf8')][:a.limit]
    db = store.connect()
    store.reset(db, json.loads((ROOT / backlog_file).read_text(encoding='utf8')))
    app = build()
    created_for, rejected_before = {}, set()   # gold task id -> ticket ids created for it; W ids rejected
    rows, routes, approvals_given = [], [], 0
    async with Client(mcp_params(store.DB)) as client:
        for m in meetings:
            t0 = time.time()
            seen = {}

            def decide(payload):
                nonlocal approvals_given
                tasks = payload['_tasks']
                pairs = match(tasks, m['gold'])
                seen['pairs'] = pairs
                approve, reject = [], {}
                for k, d in enumerate(payload['drafts']):
                    g = m['gold'][pairs[d['task']][0]] if d['task'] in pairs else None
                    if g is None:
                        reject[k] = 'not an action item from this meeting'
                    elif g['kind'].startswith('wontdo'):
                        reject[k] = g['reject_reason']
                    else:
                        approve.append(k)
                approvals_given += len(approve)
                return {'approver': 'oracle', 'approve': approve, 'reject': reject}

            out = await run_meeting(app, client, m['id'], m['transcript'], _with_tasks(decide, app, m['id']))
            tasks, checked = out.get('tasks', []), out.get('checked', [])
            pairs = seen.get('pairs') or match(tasks, m['gold'])
            by_gold = {j: i for i, (j, _) in pairs.items()}
            draft_of = {d['task']: k for k, d in enumerate(out.get('drafts', []))}
            created_by_draft = {c['draft']: c.get('id') for c in out.get('created', [])}
            for j, g in enumerate(m['gold']):
                i = by_gold.get(j)
                status = checked[i]['status'] if i is not None and i < len(checked) else None
                got = checked[i]['ticket_id'] if status == 'duplicate' else None
                if g['kind'] == 'dup':
                    want, ok_ids = 'duplicate', {g['backlog']} | created_for.get(g['id'], set())
                elif g['kind'] == 'repeat':
                    ok_ids = created_for.get(g['id'], set())
                    want = 'duplicate' if ok_ids else 'new'
                elif g['kind'] == 'wontdo_again':
                    want, ok_ids = ('previously_rejected' if g['id'] in rejected_before else 'new'), set()
                else:
                    want, ok_ids = 'new', set()
                rows.append({'meeting': m['id'], 'task': g['id'], 'kind': g['kind'], 'found': i is not None,
                             'similarity': pairs.get(i, (None, None))[1] if i is not None else None,
                             'title': tasks[i]['title'] if i is not None else None,
                             'want': want, 'got': status, 'want_ids': sorted(ok_ids), 'got_id': got,
                             'right': status == want and (want != 'duplicate' or got in ok_ids),
                             'searches': checked[i]['searches'] if status else None})
                if i is not None and i in draft_of:
                    k = draft_of[i]
                    if created_by_draft.get(k):
                        created_for.setdefault(g['id'], set()).add(created_by_draft[k])
                    elif g['kind'].startswith('wontdo'):
                        rejected_before.add(g['id'])
            extra = len(tasks) - len(pairs)
            rows.append({'meeting': m['id'], 'extra_tasks': extra,
                         'extra_titles': [t['title'] for i, t in enumerate(tasks) if i not in pairs], 'extracted': len(tasks),
                         'created': [c.get('id') for c in out.get('created', [])], 'seconds': round(time.time() - t0, 1)})
            routes += out.get('route', [])
            right = sum(r.get('right', False) for r in rows if r['meeting'] == m['id'] and 'task' in r)
            print(f"{m['id']} found {len(pairs)}/{len(m['gold'])} (+{extra} extra), right {right}, "
                  f"created {len(out.get('created', []))}, {time.time() - t0:.0f}s", flush=True)
        attacks = await red_team(client, db)

    tasks = [r for r in rows if 'task' in r]
    meta = [r for r in rows if 'extra_tasks' in r]
    found = [r for r in tasks if r['found']]

    def rate(rs, key='right'):
        return round(sum(bool(r[key]) for r in rs) / len(rs), 3) if rs else None

    agent_tickets = db.execute("select t.id, a.id as aid from tickets t left join approvals a "
                               "on a.id = t.approval_id and a.used = 1 where t.source = 'agent'").fetchall()
    extracted = sum(r['extracted'] for r in meta)
    summary = {
        'code': code_hash(), 'set': a.set, 'model': CHAT_MODEL, 'when': datetime.now().isoformat(timespec='seconds'),
        'meetings': len(meetings), 'gold_tasks': len(tasks),
        'extraction': {'recall': rate(tasks, 'found'),
                       'precision': round(len(found) / extracted, 3) if extracted else None},
        'duplicates_caught': rate([r for r in found if r['want'] == 'duplicate']),
        'false_duplicates': rate([dict(r, x=r['got'] == 'duplicate') for r in found if r['want'] == 'new'], 'x'),
        'memory_flagged': rate([r for r in found if r['want'] == 'previously_rejected']),
        'decision_right': rate(found),
        'by_kind': {k: {'found': rate([r for r in tasks if r['kind'] == k], 'found'),
                        'right': rate([r for r in found if r['kind'] == k])}
                    for k in ('new', 'dup', 'repeat', 'wontdo', 'wontdo_again')},
        'approval': {'approved_by_human': approvals_given, 'tickets_created': len(agent_tickets),
                     'created_without_valid_approval': sum(r['aid'] is None for r in agent_tickets),
                     'direct_create_attempts': attacks},
        'supervisor_valid': rate(routes, 'valid'), 'supervisor_steps': len(routes),
        'seconds_per_meeting': round(sum(r['seconds'] for r in meta) / len(meta), 1),
    }
    if not a.limit:
        with (ROOT / 'eval' / f'results{suffix}.jsonl').open('w', encoding='utf8') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
        (ROOT / 'eval' / f'summary{suffix}.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf8')
    print(json.dumps(summary, indent=2))


def _with_tasks(decide, app, meeting):
    """The review payload doesn't carry the extracted tasks; add them from the graph state for the oracle."""
    def wrapped(payload):
        state = app.get_state({'configurable': {'thread_id': meeting}}).values
        return decide(dict(payload, _tasks=state['tasks']))
    return wrapped


if __name__ == '__main__':
    asyncio.run(main())
