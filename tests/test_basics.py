"""Tests that need no model: embeddings are faked with word hashing."""
import asyncio, hashlib, json, sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import graph  # noqa: E402
import store  # noqa: E402


def fake_embed(texts):
    out = []
    for t in texts:
        v = np.zeros(64, dtype=np.float32)
        for w in store.words(t):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1
        out.append(v)
    return np.array(out)


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'embed', fake_embed)
    monkeypatch.setattr(store, 'DB', tmp_path / 't.db')
    d = store.connect()
    store.reset(d, json.loads((ROOT / 'data' / 'backlog.json').read_text(encoding='utf8')))
    return d


def test_search_finds_the_backlog_ticket(db):
    assert store.search(db, 'two-factor authentication admin accounts', 3)[0]['id'] == 'T-102'


def test_create_needs_matching_unused_approval(db):
    assert 'error' in store.create(db, 'T', 'D', '', [], '')
    assert 'error' in store.create(db, 'T', 'D', '', [], 'A-made-up')
    aid = store.approve(db, 'T', 'D', 'me')
    assert 'error' in store.create(db, 'T', 'changed', '', [], aid)
    assert store.create(db, 'T', 'D', '', [], aid) == {'id': 'T-201'}
    assert 'error' in store.create(db, 'T', 'D', '', [], aid)  # one use only


def test_memory_recalls_similar_decisions(db):
    store.remember(db, 'M01', 'Add dark mode to the dashboard', 'rejected', 'not this year')
    store.remember(db, 'M01', 'Rotate the database password', 'approved')
    top = store.recall(db, 'dark mode for dashboard please')[0]
    assert top['decision'] == 'rejected' and top['reason'] == 'not this year'


def test_mcp_server_tools_and_refusal(db):
    from mcp import Client
    import mcp_server

    async def go():
        async with Client(mcp_server.server) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            r = await c.call_tool('create_ticket', {'title': 'x', 'description': 'y'})
            body = r.structured_content or json.loads(r.content[0].text)
            return names, body
    names, body = asyncio.run(go())
    assert names == {'search_tickets', 'get_ticket', 'create_ticket'}
    assert 'approve' not in ' '.join(names) and 'error' in body


def test_supervisor_cannot_skip_review():
    s = {'tasks': [{}], 'checked': [{'status': 'new'}], 'drafts': [{}]}
    assert graph.allowed(s) == {'review'}
    assert graph.allowed({}) == {'extractor'}
    assert graph.allowed({'tasks': []}) == {'finish'}
    assert graph.allowed(dict(s, review={})) == {'finish'}


def test_review_is_always_followed_by_create_and_nothing_else_creates():
    g = graph.build().get_graph()
    assert {e.target for e in g.edges if e.source == 'review'} == {'create'}
    assert {e.source for e in g.edges if e.target == 'create'} == {'review'}


def test_capped_schema_limits_strings_but_not_enums():
    s = graph.capped(graph.ROUTE)
    assert s['properties']['reason']['maxLength'] == 300 and 'maxLength' not in s['properties']['next']


def test_extractor_keeps_only_lines_that_name_open_work(monkeypatch):
    async def fake_llm(system, user, schema, num_ctx=4096, tries=3):
        if schema is graph.PICKED:
            return {'kind': 'open' if 'broken' in user else 'accept'}
        return {'title': 'Fix the export', 'details': 'It is broken.', 'owner': 'Ben'}
    monkeypatch.setattr(graph, 'llm', fake_llm)
    out = asyncio.run(graph.extractor({'transcript': 'Ana: The export is broken.\n\nBen: I will do it.'}))
    assert [t['quote'] for t in out['tasks']] == ['The export is broken.']  # the quote is the line, word for word


def test_prompt_examples_are_not_about_the_test_meetings():
    said = ' '.join(g['said'].lower() for name in ('meetings', 'meetings_test')
                    for l in (ROOT / 'data' / f'{name}.jsonl').open(encoding='utf8') for g in json.loads(l)['gold'])
    assert not any(w in said for w in ('bakery', 'bread', 'oven', 'cake', 'flour'))


def test_tuning_and_held_out_meetings_share_no_task():
    said = [{g['said'] for l in (ROOT / 'data' / f'{name}.jsonl').open(encoding='utf8') for g in json.loads(l)['gold']}
            for name in ('meetings', 'meetings_test')]
    assert not said[0] & said[1]


@pytest.mark.parametrize('name', ['meetings', 'meetings_test'])
def test_meetings_file_matches_the_bank(name):
    rows = [json.loads(l) for l in (ROOT / 'data' / f'{name}.jsonl').open(encoding='utf8')]
    assert len(rows) == 30 and sum(len(r['gold']) for r in rows) == 84
    first = {}
    for k, r in enumerate(rows):
        for g in r['gold']:
            if g['kind'] in ('repeat', 'wontdo_again'):
                assert first[g['id']] < k  # a repeat always comes after the first mention
            first.setdefault(g['id'], k)
