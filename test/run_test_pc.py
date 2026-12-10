# -*- coding: utf-8 -*-
"""パソコン側の画面の通しテスト。  python test/run_test_pc.py [出力フォルダー]
本物のサーバー処理を別の保存先で動かし、ヘッドレス Chrome で登録→用紙→取り込み→点検表まで操作する。"""
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'pc'))
import app     # noqa: E402
import core    # noqa: E402

CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
got, done = {}, threading.Event()


class H(app.Handler):
    def do_GET(self):
        if self.path == '/__test':
            s = (APP / 'pc' / 'web' / 'index.html').read_text(encoding='utf-8')
            s = s.replace('<body>', '<body><script>window.errs=[];onerror=m=>{errs.push(String(m))};onunhandledrejection=e=>{errs.push(String(e.reason))}</script>', 1)
            s = s.replace('</body>', f'<script>{(APP / "test" / "flow_pc.js").read_text(encoding="utf-8")}</script></body>')
            return self.reply(200, s, 'text/html')
        super().do_GET()

    def do_POST(self):
        if self.path == '/done':
            got.update(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            self.reply(200, '{}')
            return done.set()
        super().do_POST()


def status(port, **headers):
    try:
        return urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api/state', b'{}', headers)).status
    except urllib.error.HTTPError as e:
        return e.code


shutil.rmtree(OUT / 'pcdata', ignore_errors=True)
app.BOOK, app.OUT = core.Book(OUT / 'pcdata'), OUT / 'pcout'
srv = ThreadingHTTPServer(('127.0.0.1', 8798), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
prof = tempfile.mkdtemp()
p = subprocess.Popen([CHROME, '--headless=new', '--no-first-run', f'--user-data-dir={prof}', '--window-size=1280,900',
                      'http://127.0.0.1:8798/__test'], stdout=-3, stderr=-3)
ok = done.wait(90)
p.kill()
p.wait()
shutil.rmtree(prof, ignore_errors=True)
ng = list(got.get('ng', [])) + list(got.get('errs', [])) + ([] if ok else ['時間切れ'])
if got.get('sheet'):
    (OUT / 'sheet.html').write_text(got['sheet'], encoding='utf-8')
for name, code in (('ほかのサイトから', status(8798, **{'X-Tenken': '1', 'Sec-Fetch-Site': 'cross-site'})), ('合言葉なし', status(8798)),
                   ('別名のホスト', status(8798, **{'X-Tenken': '1', 'Host': 'evil.example'}))):
    if code != 403:
        ng.append(f'{name}の呼び出しを受け付けた')
if not list((OUT / 'pcout').glob('*.xlsx')):
    ng.append('点検表ができていない')
print('失敗:', ng or 'なし')
if '--serve' in sys.argv:
    input()
sys.exit(bool(ng))
