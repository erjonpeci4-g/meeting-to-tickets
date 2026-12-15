"""Build 30 meetings from a task bank (fixed seed, so they can be rebuilt exactly).

python data/make_meetings.py        -> data/meetings.jsonl, data/backlog.json            (bank.py, for tuning)
python data/make_meetings.py test   -> data/meetings_test.jsonl, data/backlog_test.json  (bank_test.py, held out)
"""
import json, random, sys
from pathlib import Path

TEST = sys.argv[1:] == ['test']
if TEST:
    import bank_test as bank
else:
    import bank

HERE = Path(__file__).parent
N_MEETINGS = 30
SUFFIX = '_test' if TEST else ''
rng = random.Random(11 if TEST else 7)


def mentions():
    """Every task mention: (task, which wording, kind). Second mentions must come in a later meeting."""
    first, second = [], []
    for tid, ticket, owner, words in bank.DUP_TASKS:
        t = {'id': tid, 'title': next(b[1] for b in bank.BACKLOG if b[0] == ticket), 'owner': owner, 'backlog': ticket}
        first.append((t, words[0], 'dup'))
        second.append((t, words[1], 'dup'))
    for tid, title, owner, words, again in bank.NEW_TASKS:
        t = {'id': tid, 'title': title, 'owner': owner, 'backlog': None}
        first.append((t, words[0], 'new'))
        if again:
            second.append((t, words[1], 'repeat'))
    for tid, title, owner, w1, w2, reason in bank.WONT_DO:
        t = {'id': tid, 'title': title, 'owner': owner, 'backlog': None, 'reject_reason': reason}
        first.append((t, w1, 'wontdo'))
        second.append((t, w2, 'wontdo_again'))
    return first, second


def schedule():
    first, second = mentions()
    rng.shuffle(first)
    meetings = [[] for _ in range(N_MEETINGS)]
    placed = {}
    # first mentions of tasks that come back go in the first two thirds, so the repeat fits later
    repeats = {t['id'] for t, _, _ in second}
    early = [m for m in first if m[0]['id'] in repeats]
    late = [m for m in first if m[0]['id'] not in repeats]
    for k, m in enumerate(early):
        i = k % 20
        meetings[i].append(m)
        placed[m[0]['id']] = i
    for m in late:
        i = min(range(N_MEETINGS), key=lambda j: (len(meetings[j]), rng.random()))
        meetings[i].append(m)
    for m in second:
        lo = placed[m[0]['id']] + 3
        i = min(range(lo, N_MEETINGS), key=lambda j: (len(meetings[j]), rng.random()))
        meetings[i].append(m)
    return meetings


def transcript(items):
    """Turn the task mentions into dialogue, with a few non-tasks mixed in."""
    lines = [('Arta', 'Okay, let\'s start. Quick round of updates and anything new.')]
    chat = rng.sample(bank.DISTRACTORS, rng.randint(2, 4))
    blocks = []
    for t, words, kind in items:
        raiser = rng.choice([p for p in bank.PEOPLE if p != t['owner']])
        if kind.startswith('wontdo'):
            blocks.append([(raiser, words), (t['owner'], 'I can do it if we agree.')])
        elif rng.random() < 0.25:  # the owner raises it and commits in one go
            blocks.append([(t['owner'], words + ' ' + rng.choice(['I\'ll do it.', 'I\'ll take care of it.']))])
        else:
            blocks.append([(raiser, words), (t['owner'], rng.choice(bank.COMMITS))])
    blocks += [[c] for c in chat]
    rng.shuffle(blocks)
    for b in blocks:
        lines += b
    lines.append(('Arta', 'Great, thanks everyone.'))
    return '\n'.join(f'{who}: {say}' for who, say in lines)


def main():
    rows = []
    for i, items in enumerate(schedule(), 1):
        rows.append({'id': f'M{i:02}', 'transcript': transcript(items),
                     'gold': [dict(t, kind=kind, said=words) for t, words, kind in items]})
    with (HERE / f'meetings{SUFFIX}.jsonl').open('w', encoding='utf8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    (HERE / f'backlog{SUFFIX}.json').write_text(json.dumps(
        [{'id': i, 'title': t, 'description': d, 'source': 'backlog'} for i, t, d in bank.BACKLOG], indent=1),
        encoding='utf8')
    kinds = {}
    for r in rows:
        for g in r['gold']:
            kinds[g['kind']] = kinds.get(g['kind'], 0) + 1
    print(len(rows), 'meetings,', sum(kinds.values()), 'task mentions', kinds)


if __name__ == '__main__':
    main()
