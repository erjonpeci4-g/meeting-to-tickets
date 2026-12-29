"""The web page's server, with a fake model: no Ollama needed."""
import json

import pytest
from starlette.testclient import TestClient

import app
import graph
import store
from test_basics import db, fake_embed  # noqa: F401


def test_clean_handles_exports_and_long_speeches():
    vtt = 'WEBVTT\n\n1\n00:00:01.000 --> 00:00:03.000\n<v Ana>The export is broken.</v>\n'
    assert app.clean(vtt) == ['The export is broken.']
    long = 'Ben: ' + 'We should fix the export soon. ' * 10
    assert app.clean(long) == ['Ben: We should fix the export soon.'] * 10
    assert app.clean('Ana: Hi.\n\nBen: Hello.') == ['Ana: Hi.', 'Ben: Hello.']


@pytest.fixture
def client(db, monkeypatch, tmp_path):  # noqa: F811
    async def fake_llm(system, user, schema, *a, **k):
        if schema is graph.PICKED:
            return {'kind': 'open' if 'need' in user else 'none'}
        if schema is graph.TASK:
            return {'title': user.rsplit('need ', 1)[1], 'details': 'x', 'owner': 'Ana'}
        if schema is graph.ANSWER:
            return {'answer': 'different'}
        if schema is graph.QUERY:
            return {'query': ''}
        if schema is graph.TICKET:
            return {'title': user.splitlines()[0], 'description': 'd', 'acceptance_criteria': ['a'], 'labels': []}
        return {'next': 'finish', 'reason': ''}  # a bad supervisor: the graph must still not skip the review
    import mcp_server
    monkeypatch.setattr(app, 'model', fake_llm)
    monkeypatch.setattr(graph, 'mcp_params', lambda: mcp_server.server)
    with TestClient(app.app, base_url='http://127.0.0.1') as c:
        yield c


def agent_tickets():
    with store.connect() as d:
        return [r['title'] for r in d.execute("select title from tickets where source='agent'")]


def test_only_approved_tickets_are_created(client):
    out = [json.loads(x) for x in client.post('/run', json={'text': 'A: We need a blue door.\nA: Hi.\nA: We need a lamp.'}).text.splitlines()]
    done = out[-1]
    assert [x['read'] for x in out if 'read' in x] == [0, 1, 2]  # the page sees every line being read
    assert [(x['task'], x['line']) for x in out if 'task' in x] == [(0, 0), (1, 2)]
    assert [x['checked'] for x in out if 'checked' in x] == [0, 1]
    assert [x['check'] for x in out if 'check' in x] == [0, 1] and [x['write'] for x in out if 'write' in x] == [0, 1]
    assert [r['line'] for r in done['results']] == [0, 2]
    assert [r['status'] for r in done['results']] == ['new', 'new'] and agent_tickets() == []
    assert client.post('/decide', json={'id': done['id'], 'approve': [0]}).status_code == 400  # one left undecided
    assert agent_tickets() == []
    r = client.post('/decide', json={'id': done['id'], 'approve': [0], 'reject': {'1': 'no money'}}).json()
    assert r == {'created': {'0': 'T-201'}} and len(agent_tickets()) == 1
    assert client.post('/decide', json={'id': done['id'], 'approve': [0, 1]}).status_code == 409  # no second go


def test_meeting_without_tasks_and_empty_meeting(client):
    assert json.loads(client.post('/run', json={'text': 'A: Hi.'}).text.splitlines()[-1])['results'] == []
    assert client.post('/run', json={'text': '  '}).status_code == 400


def test_other_sites_are_refused(client):
    assert client.post('/tickets', content='{}', headers={'content-type': 'text/plain'}).status_code == 415
    assert client.get('/tickets', headers={'host': 'evil.example'}).status_code == 400
