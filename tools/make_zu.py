# -*- coding: utf-8 -*-
"""下請向けの説明（pc/web/guide.html）に載せる画面の図を撮る。スマホ用の画面を変えたら撮り直す。
    python tools/make_zu.py   →  pc/web/zu/*.png
中身はすべて見本データ。押す場所の赤枠と番号も、実際のボタンの位置から付ける。"""
import functools
import http.server
import io
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image

from chrome import Chrome

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'pc'))
import core    # noqa: E402

PORT, W = 8796, 360
ZU = APP / 'pc' / 'web' / 'zu'
LIB = r'''
window.wait = async (f, why) => { for (let i = 0; i < 100; i++) { const v = f(); if (v) return v; await new Promise(r => setTimeout(r, 50)); } throw new Error('出ない：' + why); };
window.find = (t, root = document) => [...root.querySelectorAll('button,label,input,textarea,.ox')].find(b => b.offsetParent && b.textContent.startsWith(t));
window.tap = async (t, root) => { (await wait(() => find(t, root), t)).click(); await new Promise(r => setTimeout(r, 250)); };
window.type = (id, v) => { const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('input')); };
window.ring = (e, n) => {
  const r = e.getBoundingClientRect(), d = document.createElement('div');
  d.className = 'ring';
  d.style.cssText = `position:absolute;z-index:99;pointer-events:none;left:${r.left + scrollX - 5}px;top:${r.top + scrollY - 5}px;width:${r.width + 10}px;height:${r.height + 10}px;border:4px solid #d6300b;border-radius:12px`;
  if (n) { const b = document.createElement('div'); b.textContent = n;
    b.style.cssText = 'position:absolute;right:-6px;top:-17px;width:30px;height:30px;border-radius:50%;background:#d6300b;color:#fff;font:bold 19px/30px sans-serif;text-align:center'; d.append(b); }
  (e.closest('dialog') || document.body).append(d);
  if (e.closest('dialog')) { const q = e.closest('dialog').getBoundingClientRect(); d.style.left = r.left - q.left - 5 + 'px'; d.style.top = r.top - q.top - 5 + 'px'; }
};
window.clear = () => document.querySelectorAll('.ring').forEach(x => x.remove());
document.head.insertAdjacentHTML('beforeend', '<style>:focus-visible{outline:none!important}*{caret-color:transparent!important}</style>');
'''


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    b = core.Book(tempfile.mkdtemp())
    b.set_moto({'n': '見本建設株式会社', 'm': 'tenken@example.com'})
    g = b.set_genba({'n': '見本川 道路改良工事'})
    d = b.add_kumi({'s': g, 'n': '見本土木有限会社'})
    b.set_kikai({'s': g, 'd': d, 'n': 'バックホウ 0.45m3', 'g': '1号機', 'e': '2030-03-31', 'k': '見本 花子', 'ng': []})
    b.set_kikai({'s': g, 'd': d, 'n': '振動ローラ 4t', 'g': '', 'e': '2030-06-30', 'k': '', 'ng': ['8', '9']})
    b.set_use({'s': g, 't': 'ashiba', 'use': True})
    b.set_kikai({'s': g, 'd': d, 't': 'ashiba', 'n': '1工区 枠組足場', 'k': '見本 花子', 'ng': []})
    frag = urlsplit(b.make_sheets(g, d)[0]['url']).fragment

    ZU.mkdir(exist_ok=True)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(H, directory=str(APP)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    c = Chrome()
    try:
        c.size(W, 640, 2.5, True)
        # ホーム画面のアプリとして開いた見え方にする
        c.cmd('Emulation.setEmulatedMedia', features=[{'name': 'display-mode', 'value': 'standalone'}])
        c.cmd('Page.addScriptToEvaluateOnNewDocument', source='Object.defineProperty(navigator,"standalone",{get:()=>true});navigator.canShare=()=>true;navigator.share=async()=>{};')

        def open_(x=''):
            c.go(f'http://127.0.0.1:{PORT}/index.html{x}')
            c.js(LIB + "await wait(()=>window.ready,'起動')")

        def shot(name, h):
            tmp = ZU / 'tmp.png'
            c.shot(tmp, h, W)
            im = Image.open(io.BytesIO(tmp.read_bytes())).convert('RGB').quantize(96, dither=Image.Dither.NONE)
            im.save(ZU / f'{name}.png', optimize=True)
            tmp.unlink()
            c.js('clear()')

        open_()
        c.js("ring(find('登録用紙を読み取る'))")
        shot('hajime', 300)
        # 読み取り画面：カメラの代わりに、用紙を映した絵を流す
        c.js(r'''window.jsQR = () => null;
          const cv = document.createElement('canvas'); cv.width = 640; cv.height = 640; const x = cv.getContext('2d');
          const draw = () => { x.fillStyle = '#8d8578'; x.fillRect(0, 0, 640, 640); x.save(); x.translate(320, 330); x.rotate(-.04); x.fillStyle = '#fff'; x.fillRect(-250, -350, 500, 760);
            x.fillStyle = '#222'; x.font = 'bold 34px sans-serif'; x.fillText('登録用紙', -200, -250); let s = 7; const n = 33, z = 11, o = -n * z / 2;
            const eye = (a, b) => { x.fillStyle = '#222'; x.fillRect(a, b, 7 * z, 7 * z); x.fillStyle = '#fff'; x.fillRect(a + z, b + z, 5 * z, 5 * z); x.fillStyle = '#222'; x.fillRect(a + 2 * z, b + 2 * z, 3 * z, 3 * z); };
            for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { s = (s * 1103515245 + 12345) % 2147483648; const q = (i < 8 && j < 8) || (i > n - 9 && j < 8) || (i < 8 && j > n - 9); if (!q && s / 2147483648 > .5) x.fillRect(o + i * z, o + j * z, z + .6, z + .6); }
            eye(o, o); eye(-o - 7 * z, o); eye(o, -o - 7 * z); x.restore(); };
          draw(); window.tick = setInterval(draw, 100);
          navigator.mediaDevices.getUserMedia = async () => cv.captureStream(10);
          await tap('登録用紙を読み取る'); await wait(() => document.querySelector('video') && document.querySelector('video').videoWidth, '映像'); await new Promise(r => setTimeout(r, 700));''')
        shot('yomitori', 460)
        open_('#' + frag)
        c.js("msg('');ring(find('車両系建設機械'))")
        shot('genba', 300)
        c.js("await tap('車両系建設機械');ring(find('見本川'))")
        shot('genba2', 200)
        c.js("await tap('見本川');ring(find('点検する'))")
        shot('kikai', 500)
        c.js("await tap('点検する');type('person','見本 太郎');ring(document.getElementById('person'))")
        shot('namae', 300)
        c.js("const a=[...document.querySelectorAll('.item')];a.slice(0,3).forEach(b=>b.querySelector('.ox button').click());scrollTo(0,a[0].getBoundingClientRect().top+scrollY-110);"
             "[0,1].forEach(i=>ring(a[i].querySelector('.ox button')))")
        c.js('window.y=scrollY')
        y = c.js('return scrollY')

        def shot_at(name, h):      # スクロールした位置で撮る
            tmp = ZU / 'tmp.png'
            c.shot(tmp)
            im = Image.open(io.BytesIO(tmp.read_bytes())).convert('RGB')
            im = im.crop((0, 0, im.width, int(h * 2.5))).quantize(96, dither=Image.Dither.NONE)
            im.save(ZU / f'{name}.png', optimize=True)
            tmp.unlink()
            c.js('clear()')
        assert y > 0
        shot_at('marubatsu', 415)
        c.js("const a=document.querySelectorAll('.item')[0];a.querySelector('.x').click();type('a1','ホースの継手から油がにじんでいる');type('b1','使用を中止し、修理を依頼');"
             "scrollTo(0,a.getBoundingClientRect().top+scrollY-70);ring(a.querySelector('.x'),'1');ring(document.getElementById('a1'),'2');ring(document.getElementById('b1'),'3')")
        shot_at('batsu', 470)
        c.js("document.querySelectorAll('.item').forEach(b=>b.querySelector('.ox button').click());scrollTo(0,99999);ring(find('点検結果を保存する'))")
        shot_at('hozon', 640)
        im = Image.open(ZU / 'hozon.png')           # 下のボタンの側だけ残す
        im.crop((0, im.height - 710, im.width, im.height - 60)).save(ZU / 'hozon.png', optimize=True)
        c.js("await tap('点検結果を保存する');await wait(()=>document.body.innerText.includes('スマホに保存しました'),'保存');"
             "const e=find('元請に送信する');scrollTo(0,99999);ring(e)")
        shot_at('okuru', 640)
        im = Image.open(ZU / 'okuru.png')
        im.crop((0, im.height - 560, im.width, im.height - 70)).save(ZU / 'okuru.png', optimize=True)
        c.js("await tap('元請に送信する');scrollTo(0,0);ring(find('宛先のメール'),'1');ring(find('メールで送信'),'2')")
        c.size(W, 760, 2.5, True)
        shot('soushin', 575)
        c.size(W, 640, 2.5, True)
        c.js("await tap('メールで送信');await wait(()=>find('送信できた'),'確認');ring(find('送信できた'))")
        shot_at('dekita', 640)
        im = Image.open(ZU / 'dekita.png')
        im.crop((0, 350, im.width, im.height - 350)).save(ZU / 'dekita.png', optimize=True)
        c.js("await tap('送信できた');await wait(()=>document.body.innerText.includes('送信済みにしました'),'送信済み');msg('');const e=find('重機を追加');scrollTo(0,99999);ring(e,'1')")
        shot_at('tsuika1', 640)
        im = Image.open(ZU / 'tsuika1.png')
        im.crop((0, im.height - 790, im.width, im.height - 590 + 270)).save(ZU / 'tsuika1.png', optimize=True)
        c.js("await tap('重機を追加');type('f-n','ブルドーザ 11t');type('f-g','1号機');ring(document.getElementById('f-n'),'2')")
        shot('tsuika2', 420)
        c.js("await tap('‹ 戻る');await tap('点検の履歴');ring(document.querySelector('.row'))")
        shot('rireki', 210)
    finally:
        c.close()
        srv.shutdown()
    for p in sorted(ZU.glob('*.png')):
        print(p.name, Image.open(p).size, p.stat().st_size // 1024, 'KB')


main()
