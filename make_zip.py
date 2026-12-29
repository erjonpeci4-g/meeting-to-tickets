"""Builds dist/meeting-to-tickets.zip with only what someone needs to run the app.

python make_zip.py
"""
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
FILES = ['start.py', 'app.py', 'page.html', 'graph.py', 'store.py', 'mcp_server.py', 'requirements.txt',
         'data/example.txt', 'fonts/geist-latin.woff2', 'fonts/geist-latin-ext.woff2', 'fonts/OFL.txt']

out = HERE / 'dist' / 'meeting-to-tickets.zip'
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in FILES:
        z.write(HERE / f, f'meeting-to-tickets/{f}')
print(out, f'{out.stat().st_size / 1024:.0f} KB')
