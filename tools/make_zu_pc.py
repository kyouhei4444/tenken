# -*- coding: utf-8 -*-
"""元請向けの説明（pc/web/guide_moto.html）に載せるパソコン画面と点検表の図を撮る。
    python tools/make_zu_pc.py   →  pc/web/zu/pc_*.png
中身はすべて見本データ。点検表の図だけは Excel が要る（なければ前の図を残す）。"""
import datetime
import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PIL import Image

from chrome import Chrome

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'pc'))
import app     # noqa: E402
import core    # noqa: E402

ZU, PORT, W = APP / 'pc' / 'web' / 'zu', 8793, 860
T = core.TEIGI['sharyo']['items']
RING = r'''window.sleep=n=>new Promise(r=>setTimeout(r,n));
window.find=(t,r=document)=>[...r.querySelectorAll('button')].find(b=>b.offsetParent&&b.textContent.startsWith(t));
window.ring=(e,n)=>{const r=e.getBoundingClientRect(),d=document.createElement('div');d.className='ring';
 d.style.cssText=`position:absolute;z-index:99;left:${r.left+scrollX-5}px;top:${r.top+scrollY-5}px;width:${r.width+10}px;height:${r.height+10}px;border:4px solid #d6300b;border-radius:10px`;
 if(n){const b=document.createElement('div');b.textContent=n;b.style.cssText='position:absolute;right:-12px;top:-18px;width:28px;height:28px;border-radius:50%;background:#d6300b;color:#fff;font:bold 18px/28px sans-serif;text-align:center';d.append(b)}
 document.body.append(d)};
for(let i=0;i<100&&!window.ready;i++)await sleep(50);'''


def rec(g, d, m, name, go, day, ng):
    res = {i['i']: {'r': '○'} for i in T}
    if ng:
        res['1'] = {'r': '×', 'a': '継手から油がにじんでいる', 'b': '増締め'}
    return {'id': f'r{m}{day}', 't': 'sharyo', 'date': f'2026-04-{day:02d}', 'saved': 1, 'updated': 1, 'person': '見本 太郎', 's': {'i': g, 'n': ''}, 'd': {'i': d, 'n': ''},
            'm': {'i': m, 'n': name, 'g': go, 'e': '2030-03-31', 'k': '見本 花子', 'ng': []}, 'items': [{'i': i['i']} for i in T], 'res': res}


def main():
    tmp = Path(tempfile.mkdtemp())
    b = app.BOOK = core.Book(tmp / 'data')
    app.OUT = tmp / 'out'
    b.set_moto({'n': '見本建設株式会社', 'm': 'tenken@example.com'})
    g = b.set_genba({'n': '見本川 道路改良工事', 'basho': '見本市見本町地内', 'bango': '1', 'shocho': '見本 一郎'})
    d = b.add_kumi({'s': g, 'n': '見本土木有限会社'})
    ms = [(b.set_kikai({'s': g, 'd': d, 'n': n, 'g': q, 'e': '2030-03-31', 'k': '見本 花子', 'ng': []}), n, q) for n, q in (('バックホウ 0.45m3', '1号機'), ('振動ローラ 4t', ''))]
    app.BOOK.save()
    data = json.dumps({'app': 'koji-tenken', 'v': 1, 'r': [rec(g, d, *m, day, day == 14 and m is ms[0]) for m in ms for day in range(1, 31)
                       if datetime.date(2026, 4, day).weekday() < 5 and (m is ms[0] or day > 12)]})
    srv = app.Server(('127.0.0.1', PORT), app.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    c = Chrome(9336)

    def shot(name, y, h, w=W):
        p = ZU / f'pc_{name}.png'
        c.shot(p, h, w, 0, y)
        Image.open(p).convert('RGB').quantize(96, dither=Image.Dither.NONE).save(p, optimize=True)
        c.js("document.querySelectorAll('.ring').forEach(x=>x.remove())")

    def top(text):                                # 見出しの位置
        return c.js(f"return [...document.querySelectorAll('h2,h3')].find(x=>x.textContent.startsWith('{text}')).getBoundingClientRect().top+scrollY") - 14
    try:
        c.size(640, 2000, 2, True)                      # 高さは、スクロールバーで幅が変わらないように大きく取る
        c.go(f'http://127.0.0.1:{PORT}/')
        c.js(RING + "find('元請の設定').click();await sleep(200);ring(document.querySelector('input[type=email]').closest('div'))")
        shot('settei', 0, c.js("return document.querySelector('.ring').getBoundingClientRect().bottom") + 14, 640)
        c.js("find('現場と配布').click();await sleep(200);ring(find('現場を追加'))")
        shot('genba', 0, c.js("return document.querySelector('.ring').getBoundingClientRect().bottom") + 60, 640)
        c.size(W, 2000, 2, True)
        c.js('await sleep(200)')
        y = top('点検項目')
        c.js("ring(document.querySelector('table tr:nth-child(2) .b'));ring(find('項目を追加'),'')")
        h = c.js("return [...document.querySelectorAll('table tr')][3].getBoundingClientRect().top+scrollY") - y
        shot('komoku', y, h)
        c.size(1060, 2000, 2, True)
        c.js('await sleep(200)')
        c.js("ring(find('下請業者を追加'),'1');ring(find('重機を追加'),'2');ring(find('登録用紙を作る'),'3');ring(find('使い方の説明'),'4')")
        y = top('下請業者')
        shot('shitauke', y, c.js("const r=find('下請業者を追加').getBoundingClientRect();return r.bottom+scrollY") - y + 16, 1060)
        c.size(640, 2000, 2, True)
        c.js("find('点検データの取り込み').click();await sleep(200);ring(document.getElementById('drop'))")
        shot('torikomi', 0, c.js("return document.querySelector('.ring').getBoundingClientRect().bottom") + 14, 640)
        with b.lock:
            r = b.import_file('a.txt', data)
            assert not r['ng'], r
        c.js("cur.ym='2026-04';find('月の点検表').click();await sleep(500)")
        c.size(1180, 2000, 2, True)
        c.js("paint();await sleep(500);document.querySelectorAll('.ring').forEach(x=>x.remove());ring(document.querySelector('input[type=month]'),'1');ring(find('Excelの点検表'),'2')")
        shot('tsuki', 0, 400, 640)                 # 左側だけ（字が読める大きさにするため）
        app.OUT.mkdir(exist_ok=True)
        x = app.do_excel({'s': g, 'ym': '2026-04'})['path']
        ps = (f"$x=New-Object -ComObject Excel.Application;$x.DisplayAlerts=$false;$b=$x.Workbooks.Open('{x}',0,$true);"
              f"$b.ExportAsFixedFormat(0,'{tmp / 'h.pdf'}');$b.Close($false);$x.Quit()")
        subprocess.run(['powershell', '-NoProfile', '-Command', ps])
        if (tmp / 'h.pdf').exists():
            import pymupdf
            q = pymupdf.open(tmp / 'h.pdf')[0].get_pixmap(dpi=170)
            im = Image.frombytes('RGB', (q.width, q.height), q.samples)
            im.crop((50, 30, im.width - 50, im.height - 50)).quantize(64, dither=Image.Dither.NONE).save(ZU / 'pc_hyou.png', optimize=True)
    finally:
        c.close()
        srv.shutdown()
    for p in sorted(ZU.glob('pc_*.png')):
        print(p.name, Image.open(p).size, p.stat().st_size // 1024, 'KB')


main()
