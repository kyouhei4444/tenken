# -*- coding: utf-8 -*-
"""月の点検表（Excel）を作る。様式 youshiki/sharyo.xlsx に書き込むだけで、罫線や印刷設定は様式のまま。
Excel が入っていないパソコンでも作れる（openpyxl）。"""
import copy
import datetime
import math
import re
from pathlib import Path

import openpyxl
from openpyxl.formatting.formatting import ConditionalFormattingList
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter as L

TOP, ROWS = 10, 13               # 点検項目の最初の行と、様式にある行数（12項目＋予備1行）
DAY1 = 15                        # 1日の列（O）
LAST = 50                        # 右端の列（AX）
FONT = 'ＭＳ Ｐゴシック'


def put(ws, ref, v, **align):
    c = ws[ref]
    c.value = v
    if isinstance(v, str):
        c.data_type = 's'            # = で始まる文字も数式にしない
    if align:
        a = copy.copy(c.alignment)
        for k, x in align.items():
            setattr(a, k, x)
        c.alignment = a
    return c


def era(d):
    return f'R{d.year - 2018}.{d.month}.{d.day}'


def unmerge(ws, r1, r2):
    """r1〜r2行目に始まる結合を外し、その範囲を返す。"""
    hit = [m.bounds for m in ws.merged_cells.ranges if r1 <= m.min_row <= r2]
    for b in hit:
        ws.unmerge_cells(start_column=b[0], start_row=b[1], end_column=b[2], end_row=b[3])
    return hit


def merge(ws, c1, r1, c2, r2):
    ws.merge_cells(start_column=c1, start_row=r1, end_column=c2, end_row=r2)


def fit_rows(ws, items, sections):
    """点検項目の行を、項目数と区分に合わせる。戻り値は増やした行数。"""
    end = TOP + ROWS - 1                                   # 様式の最後の項目行（22）
    extra = max(0, len(items) - ROWS)
    styles = {(r, c): copy.copy(ws.cell(r, c)._style) for r in range(TOP, end + 6) for c in range(1, LAST + 1)}
    borders = {c: copy.copy(ws.cell(TOP + 10, c).border) for c in range(1, LAST + 1)}
    unmerge(ws, TOP, end)
    if extra:                                              # 項目より下（異常処置〜欄外）を下げる
        low = unmerge(ws, end + 1, end + 5)
        vals = {(r, c): ws.cell(r, c).value for r in range(end + 1, end + 6) for c in range(1, LAST + 1)}
        hs = {r: ws.row_dimensions[r].height for r in range(end + 1, end + 6)}
        for r in range(end + 5, end, -1):
            for c in range(1, LAST + 1):
                ws.cell(r, c).value = None
            for c in range(1, LAST + 1):
                t = ws.cell(r + extra, c)
                t._style = copy.copy(styles[r, c])
                t.value = vals[r, c]
            ws.row_dimensions[r + extra].height = hs[r]
        for b in low:
            merge(ws, b[0], b[1] + extra, b[2], b[3] + extra)
        ws.page_setup.scale = None
        ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)
        ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
    last = end + extra
    for r in range(TOP, last + 1):
        src = end if r == last else TOP if r == TOP else TOP + 10      # 最初・最後の行だけ罫線が違う
        for c in range(1, LAST + 1):
            x = ws.cell(r, c)
            x.value = None
            x._style = copy.copy(styles[src, c])
            if src == TOP + 10:
                x.border = borders[c]
        ws.row_dimensions[r].height = ws.row_dimensions[TOP].height
        merge(ws, 2, r, 3, r)
        merge(ws, 4, r, 14, r)
    r = TOP
    for key, name in sections.items():
        n = sum(str(i['k']) == key for i in items)
        if not n:
            continue
        for q in range(r, r + n):
            ws.cell(q, 1)._style = copy.copy(styles[TOP if r == TOP else TOP + 3, 1])
        if n > 1:
            merge(ws, 1, r, 1, r + n - 1)
        ws.cell(r, 1).value = name
        size = 6 if n > 2 else 4
        ws.cell(r, 1).font = Font(name=FONT, sz=size)
        r += n
    for k, i in enumerate(items):
        p = i['p'].replace('シリンダ・', 'シリンダ・\n').replace('冷却水・', '冷却水\n')
        c = i['c'].replace('よいか。（操作', 'よいか。\n（操作')
        for col, v, fit, small in (('B', p, 8, 12), ('D', c, 24, 40)):     # fit 文字までは1行、small 文字を超えたら字を小さく
            wrap = '\n' in v or len(v) > fit
            x = put(ws, f'{col}{TOP + k}', v, wrap_text=wrap, shrink_to_fit=not wrap)
            if max(map(len, v.split('\n'))) > small:
                x.font = Font(name=FONT, sz=7 if col == 'B' else 8)
    return extra


def fill(ws, base, d):
    """1台・1か月分。d は make() の説明を参照。"""
    items, extra = d['items'], fit_rows(ws, d['items'], d['sections'])
    last = TOP + ROWS - 1 + extra
    for ref, v in (('G3', d['genba']), ('Z3', d['basho']), ('G4', d['bango']), ('O4', d['shocho']), ('Z4', d['sub']),
                   ('AK4', d['kanri']), ('G5', d['kikai']), ('AF5', d['kigen'])):
        put(ws, ref, v or None, shrink_to_fit=True, wrap_text=False)
    ws['AA6'], ws['AF6'] = d['y'] - 2018, d['m']
    days = (datetime.date(d['y'] + d['m'] // 12, d['m'] % 12 + 1, 1) - datetime.date(d['y'], d['m'], 1)).days
    notes, over = [], False
    for n in range(1, 32):
        c = L(DAY1 + n - 1)
        ok = n <= days
        ws[f'{c}7'] = n if ok else None
        ws[f'{c}8'] = '月火水木金土日'[datetime.date(d['y'], d['m'], n).weekday()] if ok else None
        r = d['days'].get(n) if ok else None
        if not r:
            continue
        name = re.split(r'[\s　]+', r['person'].strip())[0]
        put(ws, f'{c}9', name, textRotation=255, shrink_to_fit=False)
        ws[f'{c}9'].font = Font(name=FONT, sz=max(4, min(10, int(22 / max(1, len(name))))))
        fixes = []
        for k, i in enumerate(items):
            a = r['res'].get(i['i'])
            if not a:
                continue
            ws[f'{c}{TOP + k}'] = a['r']
            if a['r'] == '×':
                fixes.append(a['b'])
                notes.append(f"{n}日 {i['p']}：{a['a']}→{a['b']}")
        if fixes:
            short = len(fixes) == 1 and len(fixes[0]) <= 6
            put(ws, f'{c}{last + 1}', fixes[0] if short else '備考参照', textRotation=255)
            ws[f'{c}{last + 1}'].font = Font(name=FONT, sz=8)
    # 備考欄（AT〜AX）。入りきらない分は「異常処置一覧」シートを見てもらう
    merge(ws, 46, 9, 50, last)
    lines, text = 0, []
    room = int((29.25 + 27.75 * (last - TOP + 1)) / 9.6) - 2
    for t in notes:
        t = re.sub(r'\s+', ' ', t)
        need = math.ceil(len(t) / 10)
        if lines + need > room:
            over = True
            break
        lines += need
        text.append(t)
    if over:
        text.append('ほかは「異常処置一覧」シート')
    put(ws, 'AT9', '\n'.join(text) or None, horizontal='left', vertical='top', wrap_text=True)
    ws['AT9'].font = Font(name=FONT, sz=7)
    # 土日の色（条件付き書式）を、増やした行まで付け直す
    ws.conditional_formatting = ConditionalFormattingList()
    for cf in base.conditional_formatting:
        for rule in cf.rules:
            ws.conditional_formatting.add(str(cf.sqref).replace('AS22', f'AS{last}'), copy.copy(rule))
    ws.print_area = f'A1:AX{last + 5}'
    return notes


def make(template, path, sheets):
    """sheets = [{genba, basho, bango, shocho, sub, kanri, kikai, kigen, y, m, sections, items, days:{日: 点検}}]"""
    wb = openpyxl.load_workbook(template)
    base, rows, used = wb.active, [], set()
    for d in sheets:
        ws = wb.copy_worksheet(base)
        t = re.sub(r"[\\/*?:\[\]']", ' ', d['kikai']).strip()[:26] or '重機'
        name, n = t, 2
        while name.lower() in used:
            name, n = f'{t}({n})', n + 1
        used.add(name.lower())
        ws.title = name
        if fill(ws, base, d):
            for n, r in sorted(d['days'].items()):
                for i in d['items']:
                    a = r['res'].get(i['i'])
                    if a and a['r'] == '×':
                        rows.append([f"{d['m']}/{n}", d['sub'], d['kikai'], i['p'], i['c'], a['a'], a['b'], r['person']])
    wb.remove(base)
    if rows:
        ws = wb.create_sheet('異常処置一覧')
        line = Side(style='thin')
        ws['A1'] = f"異常処置一覧　{sheets[0]['genba']}　令和{sheets[0]['y'] - 2018}年{sheets[0]['m']}月"
        ws['A1'].font = Font(name=FONT, sz=14, b=True)
        for r, row in enumerate([['月日', '協力業者', '機種・型式', '点検箇所', '点検内容', '異常の内容', '処置', '点検者']] + rows, 3):
            for c, v in enumerate(row, 1):
                x = put(ws, f'{L(c)}{r}', v, wrap_text=True, vertical='center', horizontal='center' if r == 3 or c == 1 else 'left')
                x.font = Font(name=FONT, sz=10, b=r == 3)
                x.border = Border(left=line, right=line, top=line, bottom=line)
        for c, w in zip('ABCDEFGH', (7, 18, 22, 18, 28, 28, 28, 12)):
            ws.column_dimensions[c].width = w
        ws.page_setup.orientation, ws.page_setup.paperSize = 'landscape', 9
        ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.print_title_rows = '3:3'
    for ws in wb:
        ws.sheet_view.tabSelected = ws is wb.worksheets[0]
    wb.active = 0
    wb.save(path)


def build(book, s, ym, teigi, template, folder):
    """登録と点検データから、その現場・月の点検表を作ってパスを返す。"""
    mon, g = book.month(s, ym), book.find('genba', s)
    subs, sheets = {x['i']: x['n'] for x in book.d['sub']}, []
    for row in mon['rows']:
        if not row['days']:
            continue
        k, use = row['kikai'], {n: x['use'] for n, x in row['days'].items()}
        t = teigi[k['t']]
        # 月の途中で点検項目が変わったら、変更前後の項目をすべて並べる
        seen = {i['i']: i for r in use.values() for i in r['items']}
        std = [i['i'] for i in t['items']]
        order = [seen[i] for i in std if i in seen] + [v for i, v in seen.items() if i not in std]
        newest = use[max(use)]['m']
        limit = k['e'] or newest['e']
        sheets.append({
            'genba': g['n'], 'basho': g['basho'], 'bango': g['bango'], 'shocho': g['shocho'], 'sub': subs[k['d']],
            'kanri': k['k'] or newest['k'], 'kikai': k['n'] + (f"　{k['g']}" if k['g'] else ''),
            'kigen': era(datetime.date.fromisoformat(limit)) if limit else '', 'y': mon['y'], 'm': mon['m'],
            'sections': t['sections'], 'items': [i for sec in t['sections'] for i in order if str(i['k']) == sec], 'days': use})
    if not sheets:
        return None
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"始業前点検表_{re.sub(r'[\\/:*?\"<>|]', '_', g['n'])}_R{mon['y'] - 2018}-{mon['m']:02d}"
    path, n = folder / f'{stem}.xlsx', 2
    while path.exists():                       # 前に作ったもの（押印・手直し済みかもしれない）は上書きしない
        path, n = folder / f'{stem}({n}).xlsx', n + 1
    make(template, path, sheets)
    return path
