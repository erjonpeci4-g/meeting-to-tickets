"""Turn a meeting transcript into tickets, asking you to approve each draft.

python run.py transcript.txt          # uses data/tracker.db (python run.py --reset loads the sample backlog)
"""
import argparse, asyncio, json, sys
from pathlib import Path

from mcp import Client

import store
from graph import build, mcp_params, run_meeting


def ask_human(payload):
    print(f"\n=== Review for {payload['meeting']} ===")
    for d in payload['duplicates']:
        print(f"  already tracked: {d['task']['title']}  ->  {d['ticket_id']}")
    for d in payload['previously_rejected']:
        print(f"  rejected before: {d['task']['title']}  ({d['reason']})")
    approve, reject = [], {}
    for k, d in enumerate(payload['drafts']):
        print(f"\n[{k}] {d['title']}  (assignee: {d['assignee'] or '-'}, labels: {', '.join(d['labels'])})")
        print('    ' + d['description'].replace('\n', '\n    '))
        a = input('Create this ticket? [y/N/reason to reject] ').strip()
        if a.lower() in ('y', 'yes', 'po'):
            approve.append(k)
        else:
            reject[k] = a if a and a.lower() not in ('n', 'no', 'jo') else 'not approved'
    return {'approver': 'cli-user', 'approve': approve, 'reject': reject}


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('transcript', nargs='?')
    ap.add_argument('--reset', action='store_true', help='empty the tracker and load data/backlog.json')
    a = ap.parse_args()
    if a.reset:
        with store.connect() as db:
            store.reset(db, json.loads((Path(__file__).parent / 'data' / 'backlog.json').read_text(encoding='utf8')))
        print('tracker reset')
    if not a.transcript:
        return
    text = Path(a.transcript).read_text(encoding='utf8')
    async with Client(mcp_params()) as client:
        out = await run_meeting(build(), client, Path(a.transcript).stem, text, ask_human)
    for c in out.get('created', []):
        print('created', c.get('id') or c)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    asyncio.run(main())
