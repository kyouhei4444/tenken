# -*- coding: utf-8 -*-
"""工事点検アプリ（パソコン用）。このパソコンの中だけで動くサーバーで、画面はブラウザ。
ふだんは build.ps1 で作った「工事点検アプリ.exe」で使う（Python は不要）。
    python app.py            開発用。起動してブラウザを開く
    python app.py --noopen   小窓もブラウザも出さない
開発に必要なもの: Python 3、openpyxl、segno（2次元バーコードの作成）"""
import argparse
import ctypes
import html
import json
import os
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import segno

import core
import hyou

VERSION = '1.3'
TITLE = '工事点検アプリ'
RES = core.ROOT / 'pc'                            # 画面と様式（exe では中に入っている）
YOUSHIKI = RES / 'youshiki'                     # 点検表の様式（種類ごとに1ファイル）
TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png'}
BOOK = OUT = None


def home():
    """登録・点検データ（data）と点検表（出力）を置くフォルダー。
    アプリの隣に data があればそこ。なければ ドキュメント\\工事点検アプリ。"""
    if not getattr(sys, 'frozen', False):
        return Path(__file__).resolve().parent
    here = Path(sys.executable).resolve().parent
    if (here / 'data' / 'db.json').exists():
        return here
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)     # 5 = ドキュメント（OneDrive に移っていても正しい場所）
    return Path(buf.value or Path.home() / 'Documents') / TITLE


def qr_svg(s):
    m = segno.make(s, error='L', mode='byte', micro=False, boost_error=False).matrix
    n = len(m)                                    # 周りに規格の余白4マスを付ける
    d = ''.join(f'M{x + 4} {y + 4}h1v1h-1z' for y in range(n) for x in range(n) if m[y][x])
    return f'<svg viewBox="0 0 {n + 8} {n + 8}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/><path d="{d}"/></svg>'


def guide_page(s, moto=False):
    """下請に渡す図解入りの説明（A4・4ページ）。moto は元請（このアプリを使う人）向けの2ページ。現場が決まっていれば現場名と元請会社名を載せる。"""
    g = next((x for x in BOOK.d['genba'] if x['i'] == s), None)
    who = '　'.join(x for x in (g and g['n'], BOOK.d['moto']['n'] and f"元請：{BOOK.d['moto']['n']}") if x)
    return (RES / 'web' / ('guide_moto.html' if moto else 'guide.html')).read_text(encoding='utf-8').replace('{{who}}', html.escape(who))


def sheet_page(s, d):
    """登録用紙（A4）。"""
    e = html.escape
    sheets, g, sub = BOOK.make_sheets(s, d), BOOK.find('genba', s), BOOK.find('sub', d)
    BOOK.save()
    pages = []
    for n, x in enumerate(sheets, 1):
        many = f'（{len(sheets)}枚のうち{n}枚目。全部読み取ってください）' if len(sheets) > 1 else ''
        ks = '、'.join(e(a + (f' {b}' if b else '')) for a, b in x['kikai']) or '（スマホで追加してください）'
        kinds = '、'.join(e(core.TEIGI[t]['name']) for t in BOOK.uses(s))
        pages.append(f'''<section><h1>工事点検アプリ　登録用紙</h1>
<p class="s">現場名：{e(g['n'])}<br>業者名：{e(sub['n'])}<br>元　請：{e(BOOK.d['moto']['n'])}</p><p class="m">{many}</p>
{qr_svg(x['url'])}
<ol><li>スマホのカメラで読み取り、アプリのページを開く。</li>
<li>「ホーム画面に追加」をする。<br>iPhone：右下の「…」→「共有」→「ホーム画面に追加」<br>Android：右上のメニュー →「ホーム画面に追加」</li>
<li>ホーム画面からアプリを開き、現場名が出なければ「登録用紙を読み取る」で、もう一度この用紙を読み取る。</li></ol>
<p class="k">点検表：{kinds}<br>登録済みの点検対象：{ks}</p>
<p class="n">会社名・送信先メールアドレス・氏名が入っています。現場の外から見える場所に貼らないでください。</p></section>''')
    links = '\n'.join(x['url'] for x in sheets)
    return f'''<!DOCTYPE html><html lang="ja"><meta charset="utf-8"><title>登録用紙_{e(g['n'])}_{e(sub['n'])}</title><style>
@page{{size:A4;margin:0}}body{{margin:0;font-family:"BIZ UDPGothic","Yu Gothic",sans-serif}}
section{{width:210mm;height:296mm;box-sizing:border-box;padding:14mm 20mm;break-after:page;margin:auto;overflow:hidden}}section:last-of-type{{break-after:auto}}
h1{{font-size:20pt;margin:0 0 4mm}}.s{{font-size:14pt;line-height:1.6;margin:0}}.m{{font-size:12pt;font-weight:bold;margin:1mm 0 0}}svg{{display:block;width:120mm;margin:3mm auto}}
li{{font-size:12pt;line-height:1.55;margin-bottom:1.5mm}}.k,.n{{font-size:10pt;margin:2mm 0}}
.bar{{background:#f2f4f1;padding:16px;text-align:center}}.bar button{{font:inherit;font-weight:bold;padding:10px 20px;margin:0 6px;border:1px solid #1f5f3f;border-radius:6px;background:#fff;color:#1f5f3f;cursor:pointer}}
.bar button.main{{background:#1f5f3f;color:#fff}}textarea{{position:absolute;left:-9999px}}@media print{{.bar{{display:none}}}}</style>
<div class="bar"><button class="main" onclick="print()">印刷する</button><button id="c">リンクをコピー（メールなどで送るとき）</button><a href="/guide?s={e(s)}" target="_blank">使い方の説明（図解）を開く</a> <span id="r" role="status"></span></div>
<textarea id="t" readonly tabindex="-1" aria-hidden="true">{e(links)}</textarea>{''.join(pages)}
<script>document.getElementById('c').onclick=async()=>{{let ok=true;try{{await navigator.clipboard.writeText(document.getElementById('t').value)}}catch(e){{ok=false}}
document.getElementById('r').textContent=ok?'コピーしました':'コピーできませんでした'}}</script></html>'''


def state():
    d = BOOK.d
    for g in d['genba']:
        for t in core.KINDS:
            BOOK.komoku(g['i'], t)
    return {k: d[k] for k in ('moto', 'genba', 'sub', 'komoku', 'kikai')} | {
        'teigi': core.TEIGI, 'kinds': core.KINDS, 'max': core.MAX_ITEMS, 'out': str(OUT), 'data': str(BOOK.path.parent), 'ver': VERSION, 'recs': len(d['rec']),
        'kumi': [{**k, 'haifu': BOOK.haifu_state(k['s'], k['d'])} for k in d['kumi']]}


def do_excel(b):
    path = hyou.build(BOOK, b.get('s'), b.get('ym'), core.TEIGI, YOUSHIKI, OUT, BOOK.kind(b.get('t')))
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
         'merge_kikai', 'set_komoku', 'unlock_komoku', 'set_use', 'pick', 'del_rec')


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
            return BOOK.month(b.get('s'), b.get('ym'), b.get('t'))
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
                return self.reply(200, PING)
            if u.path == '/sheet':
                q = parse_qs(u.query)
                with BOOK.lock:
                    return self.reply(200, sheet_page(q['s'][0], q['d'][0]), 'text/html')
            if u.path == '/guide':
                with BOOK.lock:
                    return self.reply(200, guide_page(parse_qs(u.query).get('s', [''])[0]), 'text/html')
            if u.path == '/guide-moto':
                return self.reply(200, guide_page('', True), 'text/html')
            name = Path(u.path).name
            f = core.ROOT / 'icons' / 'icon-192.png' if u.path == '/icon.png' else \
                RES / 'web' / 'zu' / name if u.path.startswith('/zu/') else RES / 'web' / (name or 'index.html')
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


PING = f'"koji-tenken {VERSION}"'


class Server(ThreadingHTTPServer):
    allow_reuse_address = False                   # Windows では True だと二重に起動できてしまう
    daemon_threads = True


def ping(url):
    """この番号で動いているアプリの返事。なければ空。"""
    try:                                          # 会社のプロキシ設定があっても直接つなぐ
        o = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return o.open(url + 'ping', timeout=1).read(100).decode('utf-8', 'replace')
    except OSError:
        return ''


def stop(text):
    """始められない理由を出して終わる。"""
    if not getattr(sys, 'frozen', False):
        sys.exit(text)
    if '--noopen' not in sys.argv:
        ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x30)
    sys.exit(1)


def window(url):
    """動いていることを示し、終了できる小窓（Windows 標準のダイアログ）。閉じるとアプリが終わる。"""
    P, I, W = ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p
    OPEN, CLICKED = 100, 2

    class Button(ctypes.Structure):
        _pack_, _layout_, _fields_ = 1, 'ms', [('id', I), ('text', W)]

    Callback = ctypes.WINFUNCTYPE(ctypes.c_long, P, ctypes.c_uint, P, P, P)

    class Config(ctypes.Structure):               # TASKDIALOGCONFIG
        _pack_, _layout_ = 1, 'ms'
        _fields_ = [('size', ctypes.c_uint), ('parent', P), ('inst', P), ('flags', I), ('common', I), ('title', W), ('icon', P),
                    ('head', W), ('body', W), ('nbtn', ctypes.c_uint), ('btn', ctypes.POINTER(Button)), ('default', I),
                    ('nradio', ctypes.c_uint), ('radio', P), ('defradio', I), ('verify', W), ('expand', W), ('expon', W), ('expoff', W),
                    ('footicon', P), ('foot', W), ('cb', Callback), ('data', P), ('width', ctypes.c_uint)]

    def clicked(hwnd, msg, wp, lp, data):
        if msg == CLICKED and wp == OPEN:
            webbrowser.open(url)
            return 1                              # 小窓は開いたままにする
        return 0

    cb = Callback(clicked)
    btn = (Button * 2)(Button(OPEN, '画面を開く'), Button(2, '終了する'))
    c = Config(flags=0x8 | 0x8000, title=TITLE, icon=0xFFFD, head='工事点検アプリが動いています',     # 閉じるボタンを付ける｜最小化できる
               body='操作はブラウザの画面で行います。\nこの小窓を閉じると、アプリが終了します。', nbtn=2, btn=btn, default=OPEN, cb=cb)
    c.size = ctypes.sizeof(c)
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    webbrowser.open(url)
    if ctypes.windll.comctl32.TaskDialogIndirect(ctypes.byref(c), None, None, None) != 0:
        raise OSError('小窓を出せません')


def main():
    global BOOK, OUT
    a = argparse.ArgumentParser()
    a.add_argument('--noopen', action='store_true')
    a.add_argument('--port', type=int, default=8791)
    a.add_argument('--data', default=str(home() / 'data'))
    a.add_argument('--out', default=str(home() / '出力'))
    a = a.parse_args()
    url = f'http://127.0.0.1:{a.port}/'
    srv = None
    main.mutex = ctypes.windll.kernel32.CreateMutexW(None, False, 'KojiTenkenApp')     # インストーラーが「動作中」を知るための目印
    for _ in range(5):
        try:
            srv = Server(('127.0.0.1', a.port), Handler)
            break
        except OSError:
            now = ping(url)
        if now == PING:                           # もう起動していれば、画面を開くだけ
            if not a.noopen:
                webbrowser.open(url)
            return
        if now.startswith('"koji-tenken'):        # 同じデータを2つの版で書き換えないように
            stop('前の版の工事点検アプリが動いています。\n前の版の黒い画面（または小窓）を閉じてから、もう一度開いてください。')
        time.sleep(0.5)
    if not srv:
        stop(f'ほかのアプリが同じ番号（{a.port}）を使っているため、始められません。\nパソコンを再起動してから、もう一度開いてください。')
    lack = [f for f in ['sharyo.xlsx'] + [t['xl']['file'] for t in core.TEIGI.values() if t.get('xl')] if not (YOUSHIKI / f).exists()]
    if lack:
        stop(f"点検表の様式 youshiki/{'、'.join(lack)} がありません。make_youshiki.py で作ってください。")
    try:
        BOOK, OUT = core.Book(a.data), Path(a.out)
    except (OSError, ValueError) as e:
        stop(f'登録データを読み込めませんでした。\n{a.data}\n（{e}）\n同じ場所の backup フォルダーに、日ごとの控えがあります。')
    if a.noopen:
        return srv.serve_forever()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    if getattr(sys, 'frozen', False):
        window(url)
    else:                                         # 開発用（python app.py）は黒い画面で動かす
        webbrowser.open(url)
        input(f'{TITLE}　{url}\nEnter キーで終了します。')
    with BOOK.lock:                               # 保存の途中で終わらないように
        srv.server_close()


if __name__ == '__main__':
    main()
