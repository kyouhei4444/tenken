# -*- coding: utf-8 -*-
"""工事点検アプリ（パソコン用）。このパソコンの中だけで動くサーバーで、画面はブラウザ。
    python app.py            起動してブラウザを開く
    python app.py --noopen   ブラウザを開かない
必要なもの: Python 3、openpyxl、opencv-python（2次元バーコードの作成）"""
import argparse
import html
import json
import os
import sys
import threading
import traceback
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import cv2

import core
import hyou

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / 'youshiki' / 'sharyo.xlsx'
TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css'}
BOOK = OUT = None


def qr_svg(s):
    p = cv2.QRCodeEncoder_Params()
    p.mode, p.correction_level = cv2.QRCodeEncoder_MODE_BYTE, cv2.QRCodeEncoder_CORRECT_LEVEL_L
    m = cv2.QRCodeEncoder_create(p).encode(s)
    ys, xs = (m == 0).nonzero()          # 付いてくる余白を除き、規格の余白4マスを付け直す
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    n = m.shape[0]
    d = ''.join(f'M{x + 4} {y + 4}h1v1h-1z' for y in range(n) for x in range(n) if m[y, x] == 0)
    return f'<svg viewBox="0 0 {n + 8} {n + 8}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/><path d="{d}"/></svg>'


def sheet_page(s, d):
    """登録用紙（A4）。"""
    e = html.escape
    sheets, g, sub = BOOK.make_sheets(s, d), BOOK.find('genba', s), BOOK.find('sub', d)
    BOOK.save()
    pages = []
    for n, x in enumerate(sheets, 1):
        many = f'（{len(sheets)}枚のうち{n}枚目。全部読み取ってください）' if len(sheets) > 1 else ''
        ks = '、'.join(e(a + (f' {b}' if b else '')) for a, b in x['kikai']) or '（スマホで追加してください）'
        pages.append(f'''<section><h1>工事点検アプリ　登録用紙</h1>
<p class="s">現場名：{e(g['n'])}<br>業者名：{e(sub['n'])}<br>元　請：{e(BOOK.d['moto']['n'])}</p><p class="m">{many}</p>
{qr_svg(x['url'])}
<ol><li>スマホのカメラで読み取り、アプリのページを開く。</li>
<li>「ホーム画面に追加」をする。<br>iPhone：共有ボタン →「ホーム画面に追加」<br>Android：右上のメニュー →「ホーム画面に追加」</li>
<li>ホーム画面からアプリを開き、現場名が出なければ「登録用紙を読み取る」で、もう一度この用紙を読み取る。</li></ol>
<p class="k">登録済みの重機：{ks}</p>
<p class="n">会社名・送信先メールアドレス・氏名が入っています。現場の外から見える場所に貼らないでください。</p></section>''')
    links = '\n'.join(x['url'] for x in sheets)
    return f'''<!DOCTYPE html><html lang="ja"><meta charset="utf-8"><title>登録用紙_{e(g['n'])}_{e(sub['n'])}</title><style>
@page{{size:A4;margin:0}}body{{margin:0;font-family:"BIZ UDPGothic","Yu Gothic",sans-serif}}
section{{width:210mm;height:296mm;box-sizing:border-box;padding:14mm 20mm;break-after:page;margin:auto;overflow:hidden}}section:last-of-type{{break-after:auto}}
h1{{font-size:20pt;margin:0 0 4mm}}.s{{font-size:14pt;line-height:1.6;margin:0}}.m{{font-size:12pt;font-weight:bold;margin:1mm 0 0}}svg{{display:block;width:120mm;margin:3mm auto}}
li{{font-size:12pt;line-height:1.55;margin-bottom:1.5mm}}.k,.n{{font-size:10pt;margin:2mm 0}}
.bar{{background:#f2f4f1;padding:16px;text-align:center}}.bar button{{font:inherit;font-weight:bold;padding:10px 20px;margin:0 6px;border:1px solid #1f5f3f;border-radius:6px;background:#fff;color:#1f5f3f;cursor:pointer}}
.bar button.main{{background:#1f5f3f;color:#fff}}textarea{{position:absolute;left:-9999px}}@media print{{.bar{{display:none}}}}</style>
<div class="bar"><button class="main" onclick="print()">印刷する</button><button id="c">リンクをコピー（メールなどで送るとき）</button><span id="r" role="status"></span></div>
<textarea id="t" readonly tabindex="-1" aria-hidden="true">{e(links)}</textarea>{''.join(pages)}
<script>document.getElementById('c').onclick=async()=>{{let ok=true;try{{await navigator.clipboard.writeText(document.getElementById('t').value)}}catch(e){{ok=false}}
document.getElementById('r').textContent=ok?'コピーしました':'コピーできませんでした'}}</script></html>'''


def state():
    d = BOOK.d
    for g in d['genba']:
        BOOK.komoku(g['i'])
    return {k: d[k] for k in ('moto', 'genba', 'sub', 'komoku', 'kikai')} | {
        'teigi': core.TEIGI, 'max': core.MAX_ITEMS, 'out': str(OUT), 'recs': len(d['rec']),
        'kumi': [{**k, 'haifu': BOOK.haifu_state(k['s'], k['d'])} for k in d['kumi']]}


def do_excel(b):
    path = hyou.build(BOOK, b.get('s'), b.get('ym'), core.TEIGI, TEMPLATE, OUT)
    if not path:
        raise core.Err('この月の点検データがありません。')
    return {'path': str(path), 'name': path.name}


def do_open(b):
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / Path(str(b.get('name') or '')).name if b.get('name') else OUT
    if not p.exists():
        raise core.Err('ファイルが見つかりません。')
    os.startfile(p)


SAVES = ('set_moto', 'set_genba', 'end_genba', 'add_kumi', 'rename_sub', 'del_kumi', 'set_kanri', 'set_kikai', 'del_kikai',
         'merge_kikai', 'set_komoku', 'unlock_komoku', 'pick', 'del_rec')


def api(name, b):
    with BOOK.lock:
        if name in SAVES:
            before = json.dumps(BOOK.d)
            try:
                r = getattr(BOOK, name)(b)
                BOOK.save()
            except Exception:
                BOOK.d = json.loads(before)       # 途中で失敗したら元に戻す
                raise
            return {'r': r}
        if name == 'import':
            before = json.dumps(BOOK.d)
            try:
                r = [BOOK.import_file(f['name'], f['text']) for f in b['files']]
                BOOK.save()
            except Exception:
                BOOK.d = json.loads(before)
                raise
            return {'r': r}
        if name == 'state':
            return state()
        if name == 'month':
            return BOOK.month(b.get('s'), b.get('ym'))
        if name == 'excel':
            return do_excel(b)
        if name == 'open':
            return do_open(b) or {}
    raise core.Err('できない操作です。')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype='application/json'):
        body = body.encode('utf-8') if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', ctype + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """ほかのサイトから呼ばれないよう、宛先がこのパソコン自身のときだけ受ける。"""
        ok = {f'{h}:{self.server.server_port}' for h in ('127.0.0.1', 'localhost')}
        return self.headers.get('Host') in ok and self.headers.get('Sec-Fetch-Site', 'same-origin') in ('same-origin', 'none')

    def do_GET(self):
        if not self.local():
            return self.reply(403, '')
        u = urlsplit(self.path)
        try:
            if u.path == '/ping':
                return self.reply(200, '"koji-tenken"')
            if u.path == '/sheet':
                q = parse_qs(u.query)
                with BOOK.lock:
                    return self.reply(200, sheet_page(q['s'][0], q['d'][0]), 'text/html')
            f = HERE / 'web' / ('index.html' if u.path == '/' else Path(u.path).name)
            if f.is_file() and f.suffix in TYPES:
                return self.reply(200, f.read_bytes(), TYPES[f.suffix])
            self.reply(404, '')
        except core.Err as e:
            self.reply(400, f'<!DOCTYPE html><meta charset="utf-8"><p>{html.escape(str(e))}</p>', 'text/html')

    def do_POST(self):
        if not self.local() or self.headers.get('X-Tenken') != '1':
            return self.reply(403, '{}')
        try:
            n = int(self.headers.get('Content-Length', 0))
            if n > 50_000_000:
                raise core.Err('ファイルが大きすぎます。何回かに分けて取り込んでください。')
            r = api(self.path.removeprefix('/api/'), json.loads(self.rfile.read(n) or '{}'))
            self.reply(200, json.dumps(r, ensure_ascii=False))
        except core.Err as e:
            self.reply(400, json.dumps({'error': str(e)}, ensure_ascii=False))
        except Exception as e:
            traceback.print_exc()
            self.reply(500, json.dumps({'error': f'処理できませんでした（{type(e).__name__}: {e}）'}, ensure_ascii=False))


def main():
    global BOOK, OUT
    a = argparse.ArgumentParser()
    a.add_argument('--noopen', action='store_true')
    a.add_argument('--port', type=int, default=8791)
    a.add_argument('--data', default=str(HERE / 'data'))
    a.add_argument('--out', default=str(HERE / '出力'))
    a = a.parse_args()
    url = f'http://127.0.0.1:{a.port}/'
    try:                                          # もう起動していれば、画面を開くだけ
        if urllib.request.urlopen(url + 'ping', timeout=1).read() == b'"koji-tenken"':
            if not a.noopen:
                webbrowser.open(url)
            return
    except OSError:
        pass
    if not TEMPLATE.exists():
        sys.exit('様式 youshiki/sharyo.xlsx がありません。make_youshiki.py で作ってください。')
    BOOK, OUT = core.Book(a.data), Path(a.out)
    srv = ThreadingHTTPServer(('127.0.0.1', a.port), Handler)
    print(f'工事点検アプリ　{url}\nこの画面を閉じると、アプリが終了します。', flush=True)
    if not a.noopen:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    srv.serve_forever()


if __name__ == '__main__':
    main()
