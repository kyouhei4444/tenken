# -*- coding: utf-8 -*-
"""登録・登録用紙・点検データの取り込み・月の集計。画面にも Excel にも依存しない。"""
import base64
import calendar
import datetime
import hashlib
import json
import os
import re
import secrets
import shutil
import sys
import threading
import time
import zlib
from pathlib import Path

PHONE_URL = 'https://kyouhei4444.github.io/tenken/'
SHEET_CHARS = 900      # 2次元バーコード1枚の文字数の目安（実機で815文字まで確認済み）
MAX_ITEMS = 20
# exe のときは、一緒に入れたファイルが取り出される場所
ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))
TEIGI = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in (ROOT / 'teigi').glob('*.json')}
# 点検表の種類の並び（画面と登録用紙の順）。最初からある車両系は、種類の指定がないときの既定
KINDS = [k for k in ('sharyo', 'ashiba', 'dodome', 'jiyama', 'wire') if k in TEIGI] + \
    sorted(k for k in TEIGI if k not in ('sharyo', 'ashiba', 'dodome', 'jiyama', 'wire'))
SHURUI = 'sharyo'


def max_items(t):
    """点検項目の上限。標準の項目が多い点検表は、5項目までは足せる。"""
    return max(MAX_ITEMS, len(TEIGI[t]['items']) + 5)


class Err(Exception):
    """画面にそのまま出す、利用者向けのエラー。"""


def new_id(head):
    return head + ''.join(secrets.choice('abcdefghijkmnpqrstuvwxyz23456789') for _ in range(5))


def text(v, label, limit, need=True):
    s = re.sub(r'\s+', ' ', str(v or '').replace('　', ' ')).strip()
    if need and not s:
        raise Err(f'{label}を入力してください。')
    if len(s) > limit:
        raise Err(f'{label}は{limit}文字までにしてください。')
    return s


def day(v, label='日付'):
    s = str(v or '').strip()
    if s:
        try:
            datetime.date.fromisoformat(s)
        except ValueError:
            raise Err(f'{label}が正しくありません。')
    return s


class Book:
    """登録と点検データ（data/db.json）。"""

    def __init__(self, folder):
        self.path = Path(folder) / 'db.json'
        self.lock = threading.RLock()
        self.d = {'v': 1, 'moto': {'n': '', 'm': ''}, 'genba': [], 'sub': [], 'kumi': [], 'komoku': {},
                  'kikai': [], 'rec': {}, 'pick': {}, 'haifu': {}}
        if self.path.exists():
            self.d.update(json.loads(self.path.read_text(encoding='utf-8')))

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():      # その日の最初の保存の前に控えを取る（30日分）
            bk = self.path.parent / 'backup'
            bk.mkdir(exist_ok=True)
            today = bk / f'db_{datetime.date.today():%Y%m%d}.json'
            if not today.exists():
                shutil.copy2(self.path, today)
                for old in sorted(bk.glob('db_*.json'))[:-30]:
                    old.unlink()
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(tmp, self.path)

    # ---- 探す ----
    def find(self, kind, i, label=None):
        for x in self.d[kind]:
            if x['i'] == i:
                return x
        raise Err(f'{label or "登録"}が見つかりません。画面を開き直してください。')

    def kumi(self, s, d):
        for k in self.d['kumi']:
            if k['s'] == s and k['d'] == d:
                return k
        raise Err('この現場に、その下請業者は登録されていません。')

    @staticmethod
    def kind(t):
        t = t or SHURUI
        if t not in TEIGI:
            raise Err('点検表の種類を選んでください。')
        return t

    def komoku(self, s, t=SHURUI):
        """現場・点検表の種類ごとの項目の増減と、その現場で使うか（use）。車両系は最初から使う。"""
        k = self.d['komoku'].setdefault(s, {}).setdefault(t, {'x': [], 'a': [], 'lock': False})
        k.setdefault('use', t == SHURUI)
        return k

    def uses(self, s):
        """その現場で使う点検表の種類。"""
        return [t for t in KINDS if self.komoku(s, t)['use']]

    def items(self, s, t=SHURUI):
        """現場で使う点検項目（同じ区分の中では 標準→追加）。"""
        k, tg = self.komoku(s, t), TEIGI[t]
        al = [i for i in tg['items'] if i['i'] not in k['x']] + k['a']
        return [i for sec in tg['sections'] for i in al if str(i['k']) == sec]

    def kikai_by_id(self, i):
        for m in self.d['kikai']:
            if m['i'] == i or i in m['al']:
                return m
        return None

    # ---- 登録 ----
    def set_moto(self, b):
        n, m = text(b.get('n'), '元請会社名', 60), text(b.get('m'), 'メールアドレス', 100)
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', m):
            raise Err('メールアドレスの形が正しくありません。')
        self.d['moto'] = {'n': n, 'm': m}

    def set_genba(self, b):
        v = {'n': text(b.get('n'), '現場名', 60), 'basho': text(b.get('basho'), '作業所場所', 60, False),
             'bango': text(b.get('bango'), '作業所番号', 20, False), 'shocho': text(b.get('shocho'), '作業所長', 20, False)}
        if any(g['n'] == v['n'] and g['i'] != b.get('i') for g in self.d['genba']):
            raise Err('同じ名前の現場が登録されています。')
        if b.get('i'):
            self.find('genba', b['i'], '現場').update(v)
            return b['i']
        i = new_id('g')
        self.d['genba'].append({'i': i, **v})
        for t in KINDS:
            self.komoku(i, t)
        return i

    def end_genba(self, b):
        self.find('genba', b.get('i'), '現場')['off'] = bool(b.get('off'))

    def add_kumi(self, b):
        """現場に下請業者を入れる。会社名が登録済みならそれを使う。"""
        s = self.find('genba', b.get('s'), '現場')['i']
        n = text(b.get('n'), '下請業者名', 60)
        sub = next((x for x in self.d['sub'] if x['n'] == n), None)
        if not sub:
            sub = {'i': new_id('s'), 'n': n}
            self.d['sub'].append(sub)
        if any(k['s'] == s and k['d'] == sub['i'] for k in self.d['kumi']):
            raise Err('その下請業者は、この現場に登録済みです。')
        self.d['kumi'].append({'s': s, 'd': sub['i'], 'k': []})
        return sub['i']

    def rename_sub(self, b):
        n = text(b.get('n'), '下請業者名', 60)
        if any(x['n'] == n and x['i'] != b.get('i') for x in self.d['sub']):
            raise Err('同じ名前の下請業者が登録されています。')
        self.find('sub', b.get('i'), '下請業者')['n'] = n

    def del_kumi(self, b):
        k = self.kumi(b.get('s'), b.get('d'))
        if any(m['s'] == k['s'] and m['d'] == k['d'] for m in self.d['kikai']) or f"{k['s']}/{k['d']}" in self.d['haifu']:
            raise Err('重機が登録されているか、登録用紙を配布済みのため、外せません。')
        self.d['kumi'].remove(k)

    def set_kanri(self, b):
        names = [text(x, '管理責任者', 20, False) for x in b.get('k', [])]
        self.kumi(b.get('s'), b.get('d'))['k'] = list(dict.fromkeys(x for x in names if x))

    def set_kikai(self, b):
        """点検の対象（重機・足場・掘削箇所・玉掛け用具など）を登録する。"""
        k = self.kumi(b.get('s'), b.get('d'))
        old = self.find('kikai', b['i'], '点検の対象') if b.get('i') else None
        t = old['t'] if old else self.kind(b.get('t'))
        tg = TEIGI[t]
        v = {'n': text(b.get('n'), tg['target_n'].split('（')[0], 40),
             'g': text(b.get('g'), '号機名', 40, False) if tg.get('gouki') else '',
             'e': day(b.get('e'), '検査有効期限') if tg.get('kigen') else '', 'k': text(b.get('k'), tg['sekinin'], 20, False)}
        ids = [i['i'] for i in self.items(k['s'], t)]
        v['ng'] = [i for i in ids if i in b.get('ng', [])]
        if len(v['ng']) == len(ids):
            raise Err('すべての項目が対象外になっています。')
        if any(m['i'] != b.get('i') and (m['s'], m['d'], m['t'], m['n'], m['g']) == (k['s'], k['d'], t, v['n'], v['g'])
               for m in self.d['kikai']):
            raise Err(f"同じ名前の{tg['target']}があります。" + ('見分けられるように号機名を入力してください。' if tg.get('gouki') else '名前を変えてください。'))
        if v['k'] and v['k'] not in k['k']:
            k['k'].append(v['k'])
        if old:
            old.update(v, off=bool(b.get('off')))
            return b['i']
        i = new_id('k')
        self.d['kikai'].append({'i': i, 's': k['s'], 'd': k['d'], 't': t, **v, 'al': [], 'src': 'pc', 'off': False})
        return i

    def del_kikai(self, b):
        m = self.find('kikai', b.get('i'), '点検の対象')
        if any(self.kikai_by_id(r['m']['i']) is m for r in self.d['rec'].values()):
            raise Err(f"点検データがある{TEIGI[m['t']]['target']}は削除できません。「使用終了」にしてください。")
        self.d['kikai'].remove(m)

    def merge_kikai(self, b):
        """同じ重機が2台に分かれて登録されたとき、frm を to にまとめる。"""
        frm, to = self.find('kikai', b.get('frm'), '重機'), self.find('kikai', b.get('to'), '重機')
        if frm is to or (frm['s'], frm['d'], frm['t']) != (to['s'], to['d'], to['t']):
            raise Err('同じ現場・同じ下請業者・同じ種類の、別の点検対象を選んでください。')
        to['al'] += [frm['i']] + frm['al']
        for key in ('e', 'k'):
            to[key] = to[key] or frm[key]
        self.d['kikai'].remove(frm)

    # ---- 点検項目 ----
    def set_komoku(self, b):
        s, kind = self.find('genba', b.get('s'), '現場')['i'], self.kind(b.get('t'))
        t, k = TEIGI[kind], self.komoku(s, kind)
        if k['lock']:
            raise Err('登録用紙を作ったため、点検項目は固定されています。変えるときは固定を解除してください。')
        x = [i['i'] for i in t['items'] if i['i'] in b.get('x', [])]
        a, seen = [], set()
        with_p = any('p' in i for i in t['items'])        # 車両系だけ「点検箇所」と「点検内容」に分かれている
        for it in b.get('a', []):
            if str(it.get('k')) not in t['sections']:
                raise Err('追加した項目の区分を選んでください。')
            v = {'k': int(it['k']), 'p': text(it.get('p'), '点検箇所', 20) if with_p else '',
                 'c': text(it.get('c'), '点検内容', 50 if with_p else 80)}
            # 文言を変えた項目は別の番号にする（過去の点検結果と混ざらないように）
            old = next((o for o in k['a'] if o['i'] == it.get('i') and {q: o[q] for q in v} == v), None)
            i = old['i'] if old and old['i'] not in seen else new_id('a')
            seen.add(i)
            a.append({'i': i, **v})
        n = len(t['items']) - len(x) + len(a)
        if n == 0:
            raise Err('点検項目がなくなってしまいます。1つ以上残してください。')
        if n > max_items(kind):
            raise Err(f'点検項目は{max_items(kind)}項目までです（今は{n}項目）。')
        k.update(x=x, a=a)

    def unlock_komoku(self, b):
        s = self.find('genba', b.get('s'), '現場')['i']
        for t in KINDS:
            self.komoku(s, t)['lock'] = False

    def set_use(self, b):
        """その現場で使う点検表の種類を選ぶ。登録用紙に入り、スマホのホーム画面に出る。"""
        s, t = self.find('genba', b.get('s'), '現場')['i'], self.kind(b.get('t'))
        if not b.get('use') and self.uses(s) == [t]:
            raise Err('使う点検表を1つ以上選んでください。')
        self.komoku(s, t)['use'] = bool(b.get('use'))

    # ---- 登録用紙 ----
    def payload(self, s, d):
        """登録用紙に入れる内容（版とページを除く）。形式は js/core.js の説明を参照。"""
        g, sub, k, ts = self.find('genba', s), self.find('sub', d), self.kumi(s, d), self.uses(s)
        ms = [m for m in self.d['kikai'] if m['s'] == s and m['d'] == d and not m.get('off') and m['t'] in ts]
        live = {t: {i['i'] for i in self.items(s, t)} for t in ts}
        fs = [self.komoku(s, t) for t in ts]
        return {
            'v': 1, 'g': self.d['moto'], 's': {'i': s, 'n': g['n']}, 'd': {'i': d, 'n': sub['n']}, 'k': k['k'],
            'f': [{'t': t, 'x': [int(x) for x in f['x']], 'a': [[a['i'], a['k'], a['p'], a['c']] for a in f['a']]} for t, f in zip(ts, fs)],
            'j': [[m['i'], m['n'], m['g'], m['e'], k['k'].index(m['k']) if m['k'] in k['k'] else -1,
                   [int(n) if n.isdigit() else n for n in m['ng'] if n in live[m['t']]], m['al'], ts.index(m['t'])] for m in ms]}

    @staticmethod
    def link(data):
        raw = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        return PHONE_URL + '#s=' + base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode().rstrip('=')

    def haifu_state(self, s, d):
        """なし / 最新 / 古い（配り直しが必要）"""
        h = self.d['haifu'].get(f'{s}/{d}')
        return 'none' if not h else 'ok' if h['h'] == self._hash(self.payload(s, d)) else 'old'

    @staticmethod
    def _hash(p):
        return hashlib.sha256(json.dumps(p, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]

    def make_sheets(self, s, d):
        """登録用紙のリンクを作る（入りきらなければ重機を複数枚に分ける）。点検項目はここで固定する。"""
        if not self.d['moto']['n'] or not self.d['moto']['m']:
            raise Err('先に「元請の設定」で会社名とメールアドレスを登録してください。')
        p, key = self.payload(s, d), f'{s}/{d}'
        hs, old = self._hash(p), self.d['haifu'].get(key)
        if not old or old['h'] != hs:
            self.d['haifu'][key] = old = {'h': hs, 'u': max(int(time.time()), (old or {}).get('u', 0) + 1)}
        for t in self.uses(s):
            self.komoku(s, t)['lock'] = True
        groups, cur = [], []
        for m in p['j']:
            if cur and len(self.link({**p, 'u': old['u'], 'p': [1, 9], 'j': cur + [m]})) > SHEET_CHARS:
                groups.append(cur)
                cur = []
            cur = cur + [m]
        groups.append(cur)
        return [{'url': self.link({**p, 'u': old['u'], 'p': [n, len(groups)], 'j': g}), 'kikai': [m[1:3] for m in g]}
                for n, g in enumerate(groups, 1)]

    # ---- 取り込み ----
    def import_file(self, name, body):
        """1ファイルを取り込み、結果 {name, new, upd, same, ng:[理由], add:[重機名]} を返す。"""
        out = {'name': str(name)[:120], 'new': 0, 'upd': 0, 'same': 0, 'ng': [], 'add': []}
        try:
            j = json.loads(str(body).lstrip('﻿'))
            assert j['app'] == 'koji-tenken' and isinstance(j['r'], list)
        except Exception:
            out['ng'].append('点検データのファイルではありません。')
            return out
        if j.get('v') != 1:
            out['ng'].append('新しい形式のデータです。パソコン用アプリを更新してください。')
            return out
        for r in j['r'][:5000]:
            try:
                rec = self._check(r)
            except Err as e:
                out['ng'].append(str(e))
                continue
            except Exception:
                out['ng'].append('形式の違う点検データが入っています。')
                continue
            had = self.d['rec'].get(rec['id'])
            if had and had['updated'] >= rec['updated']:
                out['same'] += 1
                continue
            added = self._kikai_from(rec)
            if added:
                out['add'].append(added)
            self.d['rec'][rec['id']] = rec
            out['upd' if had else 'new'] += 1
        out['ng'] = list(dict.fromkeys(out['ng']))
        return out

    def _check(self, r):
        """外から来たデータなので、必要な項目だけを形を確かめて取り出す。"""
        def st(v, n):
            if not isinstance(v, str) or len(v) > n:
                raise ValueError
            return v
        t = TEIGI.get(r['t'])
        if not t:
            raise Err('このアプリにない種類の点検表です。パソコン用アプリを更新してください。')
        if not any(g['i'] == r['s']['i'] for g in self.d['genba']):
            raise Err(f"このパソコンに登録のない現場です：{st(r['s']['n'], 80)}")
        if not any(k['s'] == r['s']['i'] and k['d'] == r['d']['i'] for k in self.d['kumi']):
            raise Err(f"この現場に登録のない下請業者です：{st(r['d']['n'], 80)}")
        datetime.date.fromisoformat(st(r['date'], 10))
        m, std = r['m'], {i['i']: i for i in t['items']}
        items, res = [], {}
        for it in r['items'][:60]:
            i = st(it['i'], 20)
            src = std.get(i) or it
            if str(src['k']) not in t['sections']:
                raise ValueError
            items.append({'i': i, 'k': int(src['k']), 'p': st(src.get('p', ''), 60), 'c': st(src['c'], 300)})
            a = r['res'][i]
            if a['r'] not in ('○', '×', '／'):
                raise ValueError
            res[i] = {'r': a['r'], **({'a': st(a.get('a', ''), 400), 'b': st(a.get('b', ''), 400)} if a['r'] == '×' else {})}
        if not items:
            raise ValueError
        return {'id': st(r['id'], 30), 't': r['t'], 'date': r['date'], 'saved': int(r['saved']), 'updated': int(r['updated']),
                'person': st(r['person'], 40), 's': r['s']['i'], 'd': r['d']['i'],
                'm': {'i': st(m['i'], 30), 'n': st(m['n'], 60), 'g': st(m['g'], 60), 'e': day(st(m['e'], 10)),
                      'k': st(m['k'], 40), 'ng': [st(x, 20) for x in m['ng'][:60]]},
                'items': items, 'res': res}

    def _kikai_from(self, rec):
        """点検データの重機が未登録なら登録する。追加したらその名前を返す。"""
        m, k = rec['m'], self.kumi(rec['s'], rec['d'])
        hit = self.kikai_by_id(m['i'])
        if hit and (hit['s'], hit['d'], hit['t']) != (rec['s'], rec['d'], rec['t']):
            raise Err('点検対象の登録が別の現場または別の点検表と重なっています。')
        # 号機名まで同じなら同じ重機とみなす。号機名がないと別の重機かもしれないので分けておく
        if not hit and m['g']:
            hit = next((x for x in self.d['kikai'] if (x['s'], x['d'], x['t'], x['n'], x['g']) == (rec['s'], rec['d'], rec['t'], m['n'], m['g'])), None)
            if hit:
                hit['al'].append(m['i'])
        if m['k'] and m['k'] not in k['k']:
            k['k'].append(m['k'])
        if hit:
            for key in ('e', 'k'):
                hit[key] = hit[key] or m[key]
            return None
        self.d['kikai'].append({'i': m['i'], 's': rec['s'], 'd': rec['d'], 't': rec['t'], 'n': m['n'], 'g': m['g'], 'e': m['e'],
                                'k': m['k'], 'ng': m['ng'], 'al': [], 'src': 'phone', 'off': False})
        return m['n'] + (f"　{m['g']}" if m['g'] else '')

    # ---- 月の集計 ----
    def month(self, s, ym, t=SHURUI):
        self.find('genba', s, '現場')
        t = self.kind(t)
        if not re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])', str(ym)):
            raise Err('年月を選んでください。')
        y, mo = int(ym[:4]), int(ym[5:])
        rows = {m['i']: {'kikai': m, 'days': {}} for m in self.d['kikai'] if m['s'] == s and m['t'] == t}
        for r in self.d['rec'].values():
            if r['s'] == s and r['date'].startswith(ym):
                m = self.kikai_by_id(r['m']['i'])
                if m and m['i'] in rows:
                    rows[m['i']]['days'].setdefault(int(r['date'][8:]), []).append(r)
        out = []
        for i, row in rows.items():
            if row['kikai'].get('off') and not row['days']:
                continue
            days = {}
            for dd, rs in sorted(row['days'].items()):
                rs.sort(key=lambda r: -r['updated'])
                pick = self.d['pick'].get(f'{i}|{ym}-{dd:02d}')
                use = next((r for r in rs if r['id'] == pick), None)
                days[dd] = {'use': use or rs[0], 'all': rs, 'conflict': len(rs) > 1 and not use}
            out.append({'kikai': row['kikai'], 'days': days})
        order = {x['i']: n for n, x in enumerate(self.d['sub'])}
        out.sort(key=lambda r: (order.get(r['kikai']['d'], 999), r['kikai']['n'], r['kikai']['g']))
        return {'y': y, 'm': mo, 'last': calendar.monthrange(y, mo)[1], 'rows': out}

    def pick(self, b):
        r = self.d['rec'].get(b.get('id'))
        if not r:
            raise Err('点検データが見つかりません。')
        self.d['pick'][f"{self.kikai_by_id(r['m']['i'])['i']}|{r['date']}"] = r['id']

    def del_rec(self, b):
        if not self.d['rec'].pop(b.get('id'), None):
            raise Err('点検データが見つかりません。')
