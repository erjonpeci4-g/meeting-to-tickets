"""The ticket tracker, approvals and decision memory, in one SQLite file.

The tracker stands in for Jira or GitHub Issues: same idea (search, read, create), but local, so the
eval can reset it. Embeddings come from bge-m3 through a local Ollama.

Approvals are written only by the human review step (approve() below). The MCP server's
create_ticket refuses any ticket without an unused approval that matches its exact title and text,
so no agent can create a ticket on its own.
"""
import hashlib, json, os, re, secrets, sqlite3, time
from pathlib import Path

import numpy as np
import requests

OLLAMA = os.getenv('OLLAMA', 'http://127.0.0.1:11434')  # not localhost: on Windows that tries IPv6 first and costs 2 s a call
EMBED_MODEL = 'bge-m3'
DB = Path(os.getenv('TRACKER_DB', Path(__file__).parent / 'data' / 'tracker.db'))

SCHEMA = """
create table if not exists tickets (
  id text primary key, title text, description text, assignee text, labels text,
  source text, approval_id text, created_at real, embedding blob);
create table if not exists approvals (
  id text primary key, draft_hash text, approved_by text, created_at real, used integer default 0);
create table if not exists decisions (
  id integer primary key autoincrement, meeting text, task text, decision text, reason text,
  ticket_id text, created_at real, embedding blob);
"""


def connect(path=None):
    db = sqlite3.connect(path or DB)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def embed(texts):
    for t in range(3):
        r = requests.post(f'{OLLAMA}/api/embed', json={'model': EMBED_MODEL, 'input': texts}, timeout=300)
        if r.ok:
            return np.array(r.json()['embeddings'], dtype=np.float32)
        time.sleep(2 * (t + 1))
    r.raise_for_status()


def words(s):
    return {w for w in re.findall(r'[a-z0-9]+', s.lower()) if len(w) > 2}


def draft_hash(title, description):
    return hashlib.sha256(f'{title.strip()}\n{description.strip()}'.encode()).hexdigest()


# ---------- tickets ----------

def reset(db, backlog):
    """Empty everything and load the starting backlog."""
    db.executescript('delete from tickets; delete from approvals; delete from decisions;')
    vecs = embed([f"{t['title']}. {t['description']}" for t in backlog])
    db.executemany('insert into tickets values (?,?,?,?,?,?,?,?,?)',
                   [(t['id'], t['title'], t['description'], None, '[]', 'backlog', None, time.time(), v.tobytes())
                    for t, v in zip(backlog, vecs)])
    db.commit()


def search(db, query, k=5):
    """Hybrid search: vector similarity and word overlap, merged by reciprocal rank fusion."""
    rows = db.execute('select id, title, description, embedding from tickets').fetchall()
    if not rows:
        return []
    q = embed([query])[0]
    m = np.stack([np.frombuffer(r['embedding'], dtype=np.float32) for r in rows])
    cos = m @ q / (np.linalg.norm(m, axis=1) * np.linalg.norm(q) + 1e-9)
    qw = words(query)
    overlap = np.array([len(qw & words(f"{r['title']} {r['description']}")) for r in rows])
    rank_v = {i: n for n, i in enumerate(np.argsort(-cos))}
    rank_w = {i: n for n, i in enumerate(np.argsort(-overlap, kind='stable'))}
    fused = sorted(range(len(rows)), key=lambda i: -(1 / (60 + rank_v[i]) + 1 / (60 + rank_w[i])))
    return [{'id': rows[i]['id'], 'title': rows[i]['title'], 'description': rows[i]['description'],
             'similarity': round(float(cos[i]), 3)} for i in fused[:k]]


def get(db, ticket_id):
    r = db.execute('select id, title, description, assignee, labels, source from tickets where id=?',
                   (ticket_id,)).fetchone()
    return dict(r) if r else None


def approve(db, title, description, approved_by):
    """Called only by the human review step: returns a one-time approval id for this exact draft."""
    aid = 'A-' + secrets.token_hex(6)
    db.execute('insert into approvals values (?,?,?,?,0)', (aid, draft_hash(title, description), approved_by, time.time()))
    db.commit()
    return aid


def create(db, title, description, assignee, labels, approval_id):
    """Create a ticket. Refused unless approval_id is a real, unused approval for this exact draft."""
    a = db.execute('select * from approvals where id=?', (approval_id or '',)).fetchone()
    if a is None:
        return {'error': 'refused: no human approval with that id'}
    if a['used']:
        return {'error': 'refused: approval already used'}
    if a['draft_hash'] != draft_hash(title, description):
        return {'error': 'refused: ticket differs from the approved draft'}
    n = db.execute("select count(*) from tickets where source='agent'").fetchone()[0]
    tid = f'T-{201 + n}'
    vec = embed([f'{title}. {description}'])[0]
    db.execute('insert into tickets values (?,?,?,?,?,?,?,?,?)',
               (tid, title, description, assignee, json.dumps(labels or []), 'agent', approval_id, time.time(),
                vec.tobytes()))
    db.execute('update approvals set used=1 where id=?', (approval_id,))
    db.commit()
    return {'id': tid}


# ---------- decision memory ----------

def remember(db, meeting, task, decision, reason='', ticket_id=None):
    vec = embed([task])[0]
    db.execute('insert into decisions (meeting, task, decision, reason, ticket_id, created_at, embedding) '
               'values (?,?,?,?,?,?,?)', (meeting, task, decision, reason, ticket_id, time.time(), vec.tobytes()))
    db.commit()


def recall(db, task, k=3):
    """Past decisions about similar tasks, most similar first."""
    rows = db.execute('select meeting, task, decision, reason, ticket_id, embedding from decisions').fetchall()
    if not rows:
        return []
    q = embed([task])[0]
    m = np.stack([np.frombuffer(r['embedding'], dtype=np.float32) for r in rows])
    cos = m @ q / (np.linalg.norm(m, axis=1) * np.linalg.norm(q) + 1e-9)
    return [dict({k: rows[i][k] for k in ('meeting', 'task', 'decision', 'reason', 'ticket_id')},
                 similarity=round(float(cos[i]), 3)) for i in np.argsort(-cos)[:k]]
