# -*- coding: utf-8 -*-
"""通しテスト。  python test/run_test.py [出力フォルダー]
パソコン側で登録 → 登録用紙のリンクをスマホ画面（ヘッドレス Chrome）で開く → 重機の追加と点検 → 送信データを
パソコン側で取り込む → 月の点検表（Excel）を作る、までを実際のコードで流す。"""
import functools
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

import openpyxl

sys.stdout.reconfigure(encoding='utf-8')
APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'pc'))
import core    # noqa: E402
import hyou    # noqa: E402

CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
PORT = 8799
got, done = {}, threading.Event()
fails = []


def check(name, ok, info=''):
    print('OK ' if ok else 'NG ', name, '' if ok else info)
    if not ok:
        fails.append(name)


def raises(name, fn, word):
    try:
        fn()
        check(name, False, '通ってしまった')
    except core.Err as e:
        check(name, word in str(e), str(e))


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.split('?')[0] == '/__test':
            src = (APP / 'index.html').read_text(encoding='utf-8')
            src = src.replace('<body>', '<body><script>window.errs=[];onerror=m=>{errs.push(String(m))};onunhandledrejection=e=>{errs.push(String(e.reason))};'
                              'Object.defineProperty(navigator,"serviceWorker",{value:{register:async()=>{}}});</script>', 1)
            src = src.replace('</body>', f'<script>{(APP / "test" / "flow.js").read_text(encoding="utf-8")}</script></body>')
            b = src.encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(b)
        else:
            super().do_GET()

    def do_POST(self):
        got.update(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
        self.send_response(204)
        self.end_headers()
        done.set()


def phone(url):
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(H, directory=str(APP)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    prof = tempfile.mkdtemp()
    p = subprocess.Popen([CHROME, '--headless=new', '--no-first-run', f'--user-data-dir={prof}', '--window-size=412,900',
                          f'http://127.0.0.1:{PORT}/__test#' + urlsplit(url).fragment], stdout=-3, stderr=-3)
    ok = done.wait(60)
    p.kill()
    p.wait()
    srv.shutdown()
    shutil.rmtree(prof, ignore_errors=True)
    check('スマホ側の流れが最後まで動く', ok and not got.get('errs') and not got.get('ng'), json.dumps(got, ensure_ascii=False)[:1500])


def lists(b):
    """足場・土止め支保工・地山の掘削・玉掛け用具：項目を減らした／増やした月の点検表。"""
    s = b.set_genba({'n': '見本工事 点検表4種', 'basho': '見本市見本町地内', 'bango': '99-03', 'shocho': '見本 一郎'})
    dd = b.add_kumi({'s': s, 'n': '見本土木有限会社'})
    for t, x, a, ng, name in (('ashiba', [], 0, ['12'], '1工区 枠組足場'), ('dodome', ['3', '4', '5', '6', '7', '8', '9'], 0, [], 'No.5 立坑'),
                              ('jiyama', [], 7, [], 'No.10〜No.15 床掘り'), ('wire', ['14', '15', '16', '17'], 2, ['7'], 'ワイヤーロープ φ12×4m')):
        tg, xl = core.TEIGI[t], core.TEIGI[t]['xl']
        b.set_use({'s': s, 't': t, 'use': True})
        b.set_komoku({'s': s, 't': t, 'x': x, 'a': [{'k': 1, 'c': f'追加した項目その{n}。問題はないか。'} for n in range(a)]})
        m = b.set_kikai({'s': s, 'd': dd, 't': t, 'n': name, 'k': '見本 花子', 'ng': ng})
        items = b.items(s, t)
        recs = []
        for dy in range(1, 31):
            if dy % 7 in (4, 5):
                continue
            res = {i['i']: {'r': '／' if i['i'] in ng else '○'} for i in items}
            if dy in (7, 16):
                res['2'] = {'r': '×', 'a': '不具合あり', 'b': '補修' if dy == 7 else '使用を中止し、交換した'}
            recs.append({'id': f'r{t}{dy}', 't': t, 'date': f'2026-04-{dy:02d}', 'saved': 1, 'updated': 1, 'person': ['見本 太郎', '=SUM(1)'][dy % 2],
                         's': {'i': s, 'n': ''}, 'd': {'i': dd, 'n': ''}, 'm': {'i': m, 'n': name, 'g': '', 'e': '', 'k': '見本 花子', 'ng': ng},
                         'items': [{'i': i['i']} if i['i'].isdigit() else i for i in items], 'res': res})
        r = b.import_file('m.txt', json.dumps({'app': 'koji-tenken', 'v': 1, 'r': recs}))
        path = hyou.build(b, s, '2026-04', core.TEIGI, APP / 'pc' / 'youshiki', OUT, t)
        wb = openpyxl.load_workbook(path)
        ws = wb.worksheets[0]
        L = openpyxl.utils.get_column_letter
        rows = len(items) + xl['spare'] * len({i['k'] for i in items}) + (1 if tg.get('foot') else 0)
        fix = xl['top'] + rows                  # 異常処置の行
        c7 = L(xl['day1'] + 6)                  # 7日の列
        texts = [ws.cell(xl['top'] + n, xl['text'][0]).value for n in range(rows)]
        h = xl['head']
        check(f'{t}：取り込み', r['new'] == 22 and not r['ng'], str(r))
        check(f'{t}：点検表の値', path.name.startswith(tg['file']) and ws[h['genba']].value == '見本工事 点検表4種' and ws[h['sub']].value == '見本土木有限会社'
              and ws[h['kanri']].value == '見本 花子' and ws[xl['year']].value == 8 and ws[xl['month']].value == 4
              and ws.cell(xl['day'], xl['day1'] + 29).value == 30 and ws.cell(xl['day'], xl['day1'] + 30).value is None
              and ws.cell(xl['top'], xl['day1']).value == '○' and ws.cell(xl['top'] + 1, xl['day1'] + 6).value == '×'
              and ws[f'{c7}{fix}'].value == '補修' and ws.cell(fix, 1).value == '異常処置'
              and all(any(i['c'] in (v or '') for v in texts) for i in items)
              and (name in str(ws[h['target']].value) if 'target' in h else name in ws[xl['title']].value)
              and ws.print_area == f"'{ws.title}'!$A$1:${xl['print']}${xl['end'] + rows - xl['rows']}"
              and '異常処置一覧' in wb.sheetnames
              and all(' ' not in str(q[-1]) for q in wb['異常処置一覧'].iter_rows(min_row=2, values_only=True) if q[0])
              and all(c.data_type != 'f' for w in wb for q in w.iter_rows() for c in q),
              f'{path.name} {texts[:3]} {ws[f"{c7}{fix}"].value} {ws.print_area}')
        if ng:
            q = next(n for n, i in enumerate(items) if i['i'] == ng[0])
            hit = [n for n, v in enumerate(texts) if v and items[q]['c'] in v][0]
            check(f'{t}：対象外は「／」', ws.cell(xl['top'] + hit, xl['day1']).value == '／')


def main():
    data = OUT / 'data'
    shutil.rmtree(data, ignore_errors=True)
    b = core.Book(data)
    b.set_moto({'n': '見本建設株式会社', 'm': 'tenken@example.com'})
    g = b.set_genba({'n': '見本第1工事（道路改良その1）', 'basho': '見本市見本町地内', 'bango': '99-01', 'shocho': '見本 一郎'})
    d = b.add_kumi({'s': g, 'n': '見本土木有限会社'})
    raises('同じ下請を2回入れられない', lambda: b.add_kumi({'s': g, 'n': '見本土木有限会社'}), '登録済み')
    b.set_komoku({'s': g, 'x': ['9'], 'a': [{'k': 2, 'p': 'バックモニター', 'c': '映像は鮮明か。'}, {'k': 1, 'p': 'ミラー', 'c': '割れ、汚れはないか。'}]})
    raises('21項目は断る', lambda: b.set_komoku({'s': g, 'x': [], 'a': [{'k': 1, 'p': f'箇所{n}', 'c': '内容'} for n in range(9)]}), '20項目')
    k1 = b.set_kikai({'s': g, 'd': d, 'n': 'バックホウ 0.45m3', 'g': '1号機', 'e': '2027-03-31', 'k': '見本 花子', 'ng': []})
    b.set_kikai({'s': g, 'd': d, 'n': '振動ローラ 3〜4t', 'g': '', 'e': '', 'k': '', 'ng': ['8']})
    raises('使わない点検表には対象を登録できるが用紙に入らない', lambda: b.set_use({'s': g, 't': 'sharyo', 'use': False}), '1つ以上')
    b.set_use({'s': g, 't': 'ashiba', 'use': True})
    b.set_kikai({'s': g, 'd': d, 't': 'ashiba', 'n': '1工区 枠組足場', 'k': '見本 花子', 'ng': ['12']})
    b.set_kikai({'s': g, 'd': d, 't': 'jiyama', 'n': '使わない掘削箇所', 'k': '', 'ng': []})
    pl = b.payload(g, d)
    check('用紙には使う点検表だけ', [f['t'] for f in pl['f']] == ['sharyo', 'ashiba'] and len(pl['j']) == 3 and pl['j'][2][7] == 1, json.dumps(pl, ensure_ascii=False)[:300])
    sheets = b.make_sheets(g, d)
    check('登録用紙は1枚', len(sheets) == 1)
    raises('用紙を作ると項目は固定', lambda: b.set_komoku({'s': g, 'x': [], 'a': []}), '固定')
    raises('足場の項目も固定', lambda: b.set_komoku({'s': g, 't': 'ashiba', 'x': [], 'a': []}), '固定')
    check('配布状態は最新', b.haifu_state(g, d) == 'ok')

    phone(sheets[0]['url'])
    r = b.import_file('a.txt', got['data'])
    check('取り込み：新しい点検3件・スマホ追加の重機1台', (r['new'], len(r['add']), r['ng']) == (3, 1, []), str(r))
    check('もう一度取り込んでも増えない', b.import_file('a.txt', got['data'])['same'] == 3)
    ash = [x for x in b.d['rec'].values() if x['t'] == 'ashiba']
    check('足場の点検が取り込まれ、文言が標準から補われる', len(ash) == 1 and len(ash[0]['items']) == 19 and ash[0]['items'][0]['c'].startswith('作業床')
          and ash[0]['res']['12']['r'] == '／')
    check('重機が増えたので用紙は要更新', b.haifu_state(g, d) == 'old')
    j = json.loads(got['data'])
    j['r'][0]['updated'] += 1000
    j['r'][0]['person'] = '見本 次郎'
    check('直して送り直すと置き換わる', b.import_file('b.txt', json.dumps(j))['upd'] == 1)
    check('関係ないファイルは断る', b.import_file('x.txt', 'こんにちは')['ng'] != [])
    j2 = json.loads(got['data'])
    j2['r'][0]['s'] = {'i': 'zzz', 'n': 'よその現場'}
    check('登録のない現場は断る', '登録のない現場' in b.import_file('y.txt', json.dumps(j2))['ng'][0])

    # 同じ重機を別の人が追加した場合：号機名が同じなら自動で1台、なければ手でまとめる
    base = next(x for x in j['r'] if x['m']['own'] and x['t'] == 'sharyo')
    n0 = len(b.d['kikai'])
    for i, (mid, gg) in enumerate((('pOTHER1', base['m']['g']), ('pOTHER2', ''))):
        x = json.loads(json.dumps(base))
        x.update(id=f'rX{i}', person='別人 三郎')
        x['m'].update(i=mid, g=gg)
        b.import_file('c.txt', json.dumps({'app': 'koji-tenken', 'v': 1, 'r': [x]}))
    check('号機名が同じなら自動で1台になる', len(b.d['kikai']) == n0 + 1)
    own = b.kikai_by_id(base['m']['i'])
    b.merge_kikai({'frm': 'pOTHER2', 'to': own['i']})
    ym = base['date'][:7]
    row = next(x for x in b.month(g, ym)['rows'] if x['kikai'] is own)
    day = int(base['date'][8:])
    check('まとめると同じ日の重なりが分かる', row['days'][day]['conflict'] and len(row['days'][day]['all']) == 3)
    b.pick({'id': base['id']})
    row = next(x for x in b.month(g, ym)['rows'] if x['kikai'] is own)
    check('載せる点検を選べる', row['days'][day]['use']['id'] == base['id'] and not row['days'][day]['conflict'])

    # 重機が多いときは用紙を分ける
    for n in range(25):
        b.set_kikai({'s': g, 'd': d, 'n': f'機種その{n}の長い名前 {n}.5m3', 'g': f'{n}号機', 'e': f'2027-{n % 12 + 1:02d}-11', 'k': '', 'ng': []})
    many = b.make_sheets(g, d)
    check('多いときは分割・各枚が短い', len(many) > 1 and all(len(x['url']) <= 1000 for x in many) and sum(len(x['kikai']) for x in many) == 29,
          str([len(x['url']) for x in many]))

    # 1か月分（4月＝30日まで）。3通りの項目数で点検表を作る
    t = core.TEIGI['sharyo']
    for label, x, a in (('標準12', [], 0), ('削除5', ['3', '5', '6', '9', '12'], 0), ('追加20', [], 8)):
        s = b.set_genba({'n': f'見本工事 {label}', 'basho': '見本市見本町地内', 'bango': '99-02', 'shocho': '見本 一郎'})
        dd = b.add_kumi({'s': s, 'n': '見本土木有限会社'})
        b.set_komoku({'s': s, 'x': x, 'a': [{'k': 1 + n % 2, 'p': f'追加した箇所{n}', 'c': '点検する内容をここに書く。問題はないか。'} for n in range(a)]})
        m = b.set_kikai({'s': s, 'd': dd, 'n': 'バックホウ 0.45m3', 'g': '1号機', 'e': '2027-03-31', 'k': '見本 花子', 'ng': ['8']})
        items = b.items(s)
        recs = []
        for dy in range(1, 31):
            if dy % 7 in (4, 5):          # 2026年4月の土日は休み
                continue
            res = {i['i']: {'r': '／' if i['i'] == '8' else '○'} for i in items}
            if dy in (7, 16, 17):
                res['1'] = {'r': '×', 'a': 'ホースの継手から油がにじんでいる', 'b': '増締め' if dy == 7 else '使用を中止し、整備工場へ修理を依頼した'}
            recs.append({'id': f'r{label}{dy}', 't': 'sharyo', 'date': f'2026-04-{dy:02d}', 'saved': 1, 'updated': 1,
                         'person': ['見本 太郎', '長谷川 次郎', '=SUM(1)'][dy % 3], 's': {'i': s, 'n': ''}, 'd': {'i': dd, 'n': ''},
                         'm': {'i': m, 'n': 'バックホウ 0.45m3', 'g': '1号機', 'e': '2027-03-31', 'k': '見本 花子', 'ng': ['8']},
                         'items': items, 'res': res})
        r = b.import_file('m.txt', json.dumps({'app': 'koji-tenken', 'v': 1, 'r': recs}))
        check(f'{label}：1か月分を取り込む', r['new'] == 22 and not r['ng'], str(r))
        path = hyou.build(b, s, '2026-04', core.TEIGI, APP / 'pc' / 'youshiki', OUT)
        ws = openpyxl.load_workbook(path).worksheets[0]
        last = 22 + max(0, len(items) - 13)
        check(f'{label}：点検表の値', path.name.startswith('重機点検表_') and ws['G3'].value == f'見本工事 {label}' and ws['AA6'].value == 8 and ws['AF6'].value == 4 and ws['O10'].value == '○'
              and ws['U10'].value == '×' and ws['AR7'].value == 30 and ws['AS7'].value is None and ws['AS8'].value is None and ws['R10'].value is None
              and [ws[f'D{10 + n}'].value.replace('\n', '') for n in range(len(items))] == [i['c'] for i in items]
              and ws[f'U{last + 1}'].value == '増締め' and ws[f'A{last + 1}'].value == '異常処置'
              and all(c.data_type != 'f' for w in openpyxl.load_workbook(path) for q in w.iter_rows() for c in q))
    p2 = hyou.build(b, s, '2026-04', core.TEIGI, APP / 'pc' / 'youshiki', OUT)
    check('前に作った点検表は上書きしない', p2 != path and path.exists())
    p2.unlink()
    lists(b)
    b.save()
    check('保存して読み直せる', core.Book(data).d == json.loads(json.dumps(b.d)))
    print('出力:', OUT)
    print('失敗:', fails or 'なし')
    sys.exit(bool(fails))


main()
