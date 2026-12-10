# -*- coding: utf-8 -*-
"""exe の通しテスト。  python test/run_test_exe.py [出力フォルダー] [--exe インストールした exe]
exe を別のフォルダーに写し、Python が見えない環境変数で起動して、登録→登録用紙→取り込み→点検表まで行う。"""
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding='utf-8')
APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'tools'))
from chrome import Chrome    # noqa: E402

ARGS = sys.argv[1:]
SRC = Path(ARGS.pop(ARGS.index('--exe') + 1)) if '--exe' in ARGS else APP / 'pc' / '工事点検アプリ.exe'
ARGS = [a for a in ARGS if a != '--exe']
OUT = Path(ARGS[0] if ARGS else tempfile.mkdtemp()).resolve() / 'exe'
PORT, fails = 8795, []
FIT = """[...document.querySelectorAll('section')].every(s=>{const n=s.querySelector('.note'),g=s.querySelector('.g');const low=n?n.getBoundingClientRect().top:s.getBoundingClientRect().bottom;return s.scrollHeight<=s.clientHeight&&s.scrollWidth<=s.clientWidth&&[...g.querySelectorAll('*')].every(e=>e.getBoundingClientRect().bottom<=low+1)})"""      # 図や表が、下の囲みや紙の端に重ならないこと
URL = f'http://127.0.0.1:{PORT}/'


def check(name, ok, info=''):
    print('OK ' if ok else 'NG ', name, '' if ok else info)
    if not ok:
        fails.append(name)


def api(name, **b):
    r = urllib.request.Request(URL + 'api/' + name, json.dumps(b).encode(), {'X-Tenken': '1'})
    return json.load(urllib.request.urlopen(r, timeout=20))


shutil.rmtree(OUT, ignore_errors=True)
(OUT / 'data').mkdir(parents=True)
(OUT / 'data' / 'db.json').write_text('{"v":1}', encoding='utf-8')      # 隣に data があれば、そこを使う
exe = OUT / '工事点検アプリ.exe'
shutil.copy2(SRC, exe)
win = os.environ['SystemRoot']
env = {k: v for k, v in os.environ.items() if k.upper() in ('SYSTEMROOT', 'TEMP', 'TMP', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'WINDIR')}
env['PATH'] = f'{win}\\System32;{win}'
check('この環境では Python が見つからない', shutil.which('python', path=env['PATH']) is None)
t0 = time.time()
p = subprocess.Popen([str(exe), '--noopen', '--port', str(PORT)], env=env, cwd=win)
c = None
try:
    while True:
        try:
            urllib.request.urlopen(URL + 'ping', timeout=1)
            break
        except OSError:
            if time.time() - t0 > 60 or p.poll() is not None:
                raise SystemExit('exe が起動しない')
            time.sleep(0.2)
    print(f'   起動まで {time.time() - t0:.1f}秒')
    st = api('state')
    check('隣の data を使う', Path(st['data']) == OUT / 'data' and Path(st['out']) == OUT / '出力', st['data'])
    api('set_moto', n='見本建設株式会社', m='tenken@example.com')
    g = api('set_genba', n='見本第1工事', basho='見本市', bango='1', shocho='見本 一郎')['r']
    d = api('add_kumi', s=g, n='見本土木有限会社')['r']
    for n in range(40):
        k = api('set_kikai', s=g, d=d, n=f'機種その{n}の長い名前 0.{n + 10}m3', g=f'{n + 1}号機', e=f'2030-{n % 12 + 1:02d}-11', k='', ng=[])['r']
    c = Chrome(9334)
    c.go(f'{URL}sheet?s={g}&d={d}')
    js = (APP / 'js' / 'jsQR.js').read_text(encoding='utf-8')
    c.js('const s=document.createElement("script");s.textContent=' + json.dumps(js) + ';document.head.append(s)')
    r = c.js('''const want=document.getElementById('t').value.split('\\n'),got=[];
      for(const v of document.querySelectorAll('section>svg')){const x=v.cloneNode(true);x.setAttribute('xmlns','http://www.w3.org/2000/svg');x.setAttribute('width',900);x.setAttribute('height',900);
        const i=new Image();i.src='data:image/svg+xml,'+encodeURIComponent(x.outerHTML);await i.decode();const q=document.createElement('canvas');q.width=q.height=900;const g=q.getContext('2d');g.drawImage(i,0,0);
        const h=jsQR(g.getImageData(0,0,900,900).data,900,900);got.push(h&&h.data)}
      return {want,got,fit:[...document.querySelectorAll('section')].every(s=>s.scrollHeight<=s.clientHeight)}''')
    check('登録用紙の2次元バーコードが全部読める', r['want'] == r['got'] and len(r['got']) > 1, str([len(x or "") for x in r["got"]]))
    check('登録用紙がはみ出さない', r['fit'])
    print('   用紙', len(r['got']), '枚、最長', max(map(len, r['want'])), '文字')
    c.go(f'{URL}guide?s={g}')
    r = c.js('''await Promise.all([...document.images].map(i=>i.decode()));
      return {n:document.querySelectorAll('section').length,fit:'''+FIT+''',
       who:document.querySelector('.top').innerText,img:document.images.length}''')
    check('説明：4ページ・図あり・現場名入り・はみ出しなし', r['n'] == 4 and r['fit'] and r['img'] > 10 and '見本第1工事' in r['who'] and '見本建設' in r['who'], str(r))
    c.pdf(OUT / '説明.pdf')
    c.go(f'{URL}guide-moto')
    r = c.js('await Promise.all([...document.images].map(i=>i.decode()));return {n:document.querySelectorAll("section").length,fit:'+FIT+'}')
    check('元請向けの説明：3ページ・はみ出しなし', r == {'n': 3, 'fit': True}, str(r))
    c.pdf(OUT / '説明_元請.pdf')
    c.size(1280, 900)
    c.go(URL)
    c.js("for(let i=0;i<100&&!window.ready;i++)await new Promise(r=>setTimeout(r,50))")
    check('画面に説明のボタンがある', c.js("return [...document.querySelectorAll('button')].some(b=>b.textContent.startsWith('使い方の説明'))"))
    c.shot(OUT / '画面.png')
    items = st['teigi']['sharyo']['items']
    rec = {'id': 'r1', 't': 'sharyo', 'date': '2026-12-09', 'saved': 1, 'updated': 1, 'person': '見本 太郎', 's': {'i': g, 'n': ''}, 'd': {'i': d, 'n': ''},
           'm': {'i': k, 'n': 'バックホウ', 'g': '40号機', 'e': '2030-03-31', 'k': '見本 花子', 'ng': []},
           'items': [{'i': i['i']} for i in items], 'res': {i['i']: {'r': '○'} for i in items}}
    r = api('import', files=[{'name': 'a.txt', 'text': json.dumps({'app': 'koji-tenken', 'v': 1, 'r': [rec]})}])
    check('取り込み', r['r'][0]['new'] == 1, str(r))
    x = Path(api('excel', s=g, ym='2026-12')['path'])
    ws = openpyxl.load_workbook(x).worksheets
    check('点検表ができる', any(w['G3'].value == '見本第1工事' and w['W10'].value == '○' for w in ws), x.name)
    # 2つ目を起動しても二重にならない
    q = subprocess.run([str(exe), '--noopen', '--port', str(PORT)], env=env, cwd=win, timeout=60)
    check('二重に起動しない', q.returncode == 0 and p.poll() is None, str(q.returncode))
    class Old(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'"koji-tenken"')

        def log_message(self, *a):
            pass
    old = http.server.HTTPServer(('127.0.0.1', PORT + 5), Old)
    threading.Thread(target=old.serve_forever, daemon=True).start()
    t0 = time.time()
    q = subprocess.run([str(exe), '--noopen', '--port', str(PORT + 5)], env=env, cwd=win, timeout=60)
    check('前の版が動いていたら始めない', q.returncode == 1, str(q.returncode))
    print(f'   2回目以降の起動 {time.time() - t0:.1f}秒')
finally:
    if c:
        c.close()
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], capture_output=True)
print('出力:', OUT)
print('失敗:', fails or 'なし')
sys.exit(bool(fails))
