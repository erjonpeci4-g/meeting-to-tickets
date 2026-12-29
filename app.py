"""The web page for the agent: paste a meeting, see the tasks, approve or reject each ticket.

python start.py      # sets everything up, then runs this

It runs the same graph as run.py. Nothing here can create a ticket without the person's decision: /decide
resumes the graph's review step, and the MCP server still refuses any ticket without a matching approval.
"""
import asyncio, json, re, secrets, sys
from contextlib import asynccontextmanager
from pathlib import Path

import requests
import uvicorn
from langgraph.types import Command
from mcp import Client
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.routing import Route

import graph
import store

HERE = Path(__file__).parent
PORT = 8010
MAX_CHARS = 40_000
agent = graph.build()
waiting = {}            # meeting id -> config of a run that waits for the person
busy = asyncio.Lock()   # one meeting at a time: there is one model
mcp = None
watch = None            # gets every step of the running meeting, so the page can show it live

model, checker = graph.llm, graph.check


async def llm(system, *args, **kw):
    """The agent's own model call, reported to the page."""
    if watch and system is graph.PICK:
        watch('read')
    if watch and system is graph.WRITE:
        watch('write')
    out = await model(system, *args, **kw)
    if watch and system is graph.EXTRACT:
        watch('task', out['title'])
    return out


async def check(*args):
    if watch:
        watch('check')
    out = await checker(*args)
    if watch:
        watch('checked', out['status'])
    return out

graph.llm, graph.check = llm, check


def clean(text):
    """One line per thing said. Drops the numbers and times of a .vtt or .srt export, and splits long speeches
    into sentences, because the agent judges one line at a time."""
    out = []
    for line in text.splitlines():
        line = re.sub(r'<[^>]+>', '', line).strip()
        if not line or line.isdigit() or line.startswith('WEBVTT') or '-->' in line:
            continue
        who, said = re.match(r'([^:.?!]{1,40}: )?(.*)', line, re.S).groups()
        parts = re.split(r'(?<=[.?!])\s+(?=\S)', said) if len(said) > 240 else [said]
        out += [(who or '') + p for p in parts if p]
    return out


def results(s, found):
    """What the page shows: one entry per task, in the order of the meeting. found has the line of each task."""
    drafts = {d['task']: dict(d, draft=k) for k, d in enumerate(s.get('drafts', []))}
    out = []
    with store.connect() as db:
        for i, (t, c) in enumerate(zip(s.get('tasks', []), s.get('checked', []))):
            r = {'status': c['status'], 'title': t['title'], 'line': found[i]}
            if i in drafts:
                d = drafts[i]
                r |= {'draft': d['draft'], 'title': d['title'], 'description': d['description'], 'owner': d['assignee']}
            elif c['status'] == 'duplicate':
                r['ticket'] = {k: v for k, v in store.get(db, c['ticket_id']).items() if k in ('id', 'title')}
            else:
                r['reason'] = c['memory']['reason']
            out.append(r)
    return out


async def page(request):
    return FileResponse(HERE / 'page.html')


async def font(request):
    if request.path_params['part'] not in ('latin', 'latin-ext'):
        return JSONResponse({'error': 'not found'}, 404)
    return FileResponse(HERE / 'fonts' / f"geist-{request.path_params['part']}.woff2", media_type='font/woff2')


async def example(request):
    return JSONResponse({'text': (HERE / 'data' / 'example.txt').read_text(encoding='utf8').strip()})


async def run(request):
    """Streams one JSON object per line: the meeting's lines, each step as it happens, then the results or an error."""
    body = await request.json()
    lines = clean(str(body.get('text', ''))[:MAX_CHARS])
    if not lines:
        return JSONResponse({'error': 'Paste a meeting first.'}, 400)
    if busy.locked():
        return JSONResponse({'error': 'Another meeting is still running.'}, 409)

    async def work(say):
        global watch
        line, found, checked, written = -1, [], 0, 0

        def step(what, value=None):
            nonlocal line, checked, written
            if what == 'read':
                line += 1
                say({'read': line})
            elif what == 'task':
                found.append(line)
                say({'task': len(found) - 1, 'line': line, 'title': value})
            elif what == 'check':
                say({'check': checked})
            elif what == 'write':
                say({'write': written})
                written += 1
            else:
                say({'checked': checked, 'status': value})
                checked += 1
        async with busy:
            watch = step
            try:
                say({'lines': lines})
                mid = secrets.token_hex(4)
                config = {'configurable': {'thread_id': mid, 'mcp': mcp}, 'recursion_limit': 30}
                start = {'meeting': mid, 'transcript': '\n'.join(lines), 'route': []}
                await agent.ainvoke(start, config)
                state = await agent.aget_state(config)
                if state.next and not state.values.get('drafts'):  # nothing to approve: finish on its own
                    await agent.ainvoke(Command(resume={'approver': 'page', 'approve': []}), config)
                elif state.next:
                    waiting[mid] = config
                say({'id': mid, 'results': results(state.values, found)})
            except requests.RequestException:
                say({'error': 'Ollama is not answering. Open Ollama, then try again.'})
            except Exception as e:
                print(repr(e), file=sys.stderr)
                say({'error': 'Something went wrong. Please try again.'})
            finally:
                watch = None
                say(None)

    async def stream():
        q = asyncio.Queue()
        task = asyncio.create_task(work(q.put_nowait))
        try:
            while (m := await q.get()) is not None:
                yield json.dumps(m, ensure_ascii=False) + '\n'
        finally:
            task.cancel()  # the page was closed
    return StreamingResponse(stream(), media_type='application/x-ndjson')


async def decide(request):
    """The person's decision on every draft. Only this resumes the graph past its review step."""
    body = await request.json()
    config = waiting.pop(body.get('id'), None)
    if config is None:
        return JSONResponse({'error': 'This meeting was already finished.'}, 409)
    n = len((await agent.aget_state(config)).values['drafts'])
    approve = {int(k) for k in body.get('approve', [])}
    reject = {int(k): str(v).strip()[:300] or 'not approved' for k, v in body.get('reject', {}).items()}
    if approve & set(reject) or approve | set(reject) != set(range(n)):
        waiting[body['id']] = config
        return JSONResponse({'error': 'Say yes or no to every new task first.'}, 400)
    try:
        async with busy:
            out = await agent.ainvoke(Command(resume={'approver': 'page', 'approve': sorted(approve), 'reject': reject}), config)
    except requests.RequestException:
        return JSONResponse({'error': 'Ollama stopped answering. Open it and run the meeting again.'}, 502)
    return JSONResponse({'created': {c['draft']: c['id'] for c in out.get('created', []) if 'id' in c}})


async def tickets(request):
    if request.method == 'POST':  # empties the list
        if busy.locked():
            return JSONResponse({'error': 'Wait until the meeting is finished.'}, 409)
        waiting.clear()
        with store.connect() as db:
            db.executescript('delete from tickets; delete from approvals; delete from decisions;')
    with store.connect() as db:
        rows = db.execute('select id, title, description, assignee from tickets order by created_at desc, id').fetchall()
    return JSONResponse([dict(r) for r in rows])


class JsonOnly:
    """Other websites can't post here: a browser asks first before it sends JSON to another site."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http' and scope['method'] == 'POST' and \
                not dict(scope['headers']).get(b'content-type', b'').startswith(b'application/json'):
            return await JSONResponse({'error': 'JSON only'}, 415)(scope, receive, send)
        await self.app(scope, receive, send)


@asynccontextmanager
async def lifespan(app):
    global mcp
    async with Client(graph.mcp_params()) as client:
        mcp = client
        yield


app = Starlette(lifespan=lifespan, routes=[
    Route('/', page), Route('/font/{part}', font), Route('/example', example), Route('/run', run, methods=['POST']),
    Route('/decide', decide, methods=['POST']), Route('/tickets', tickets, methods=['GET', 'POST'])],
    middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost']), Middleware(JsonOnly)])

if __name__ == '__main__':
    uvicorn.run(app, host='127.0.0.1', port=PORT, log_level='warning')
