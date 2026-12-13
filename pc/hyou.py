# -*- coding: utf-8 -*-
"""月の点検表（Excel）を作る。様式 youshiki/*.xlsx に書き込むだけで、罫線や印刷設定は様式のまま。
Excel が入っていないパソコンでも作れる（openpyxl）。"""
import calendar
import copy
import datetime
import math
import re
import unicodedata
from pathlib import Path

import openpyxl
from openpyxl.formatting.formatting import ConditionalFormattingList
from openpyxl.styles import Border, Font, Side
from openpyxl.styles.cell_style import StyleArray
from openpyxl.utils import get_column_letter as L

TOP, ROWS = 10, 13               # 点検項目の最初の行と、様式にある行数（12項目＋予備1行）
DAY1 = 15                        # 1日の列（O）
LAST = 50                        # 右端の列（AX）
FONT = 'ＭＳ Ｐゴシック'


def sei(person):
    """点検者は名字だけを載せる（名字と名前の間が空いていれば前半）。"""
    return re.split(r'[\s　]+', str(person).strip())[0]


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
        name = sei(r['person'])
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
    ws.print_area = f'A1:AX{last + 4}'
    return notes


def tlen(s):
    """全角1・半角0.5で数えた長さ。"""
    return sum(0.5 if unicodedata.east_asian_width(ch) in 'NaH' else 1 for ch in s)


def shift(ws, r1, r2, delta, ncol):
    """r1〜r2行（値・書式・高さ・結合）を delta 行ずらす。delta は負でもよい。"""
    if not delta:
        return
    hit = unmerge(ws, r1, r2)
    snap = {(r, c): (ws.cell(r, c).value, copy.copy(ws.cell(r, c)._style)) for r in range(r1, r2 + 1) for c in range(1, ncol + 1)}
    hs = {r: ws.row_dimensions[r].height for r in range(r1, r2 + 1)}
    for r in range(r1, r2 + 1):
        for c in range(1, ncol + 1):
            ws.cell(r, c).value, ws.cell(r, c)._style = None, StyleArray()
        ws.row_dimensions[r].height = None
    for (r, c), (v, s) in snap.items():
        ws.cell(r + delta, c).value, ws.cell(r + delta, c)._style = v, s
    for r, hh in hs.items():
        ws.row_dimensions[r + delta].height = hh
    for b in hit:
        merge(ws, b[0], b[1] + delta, b[2], b[3] + delta)


def fill_list(ws, base, d, x):
    """足場・土止め支保工・地山の掘削・玉掛け用具の様式（区分｜項目｜1〜31日｜備考（法令））に1か月分を書く。
    位置は teigi の xl。項目の行は作り直し、項目が様式の行数と違えば下の欄（異常処置〜点検記号）をずらす。"""
    top, end, ncol = x['top'], x['top'] + x['rows'] - 1, openpyxl.utils.column_index_from_string(x['print'])
    s0, s1 = x['sec']
    t0, t1 = x['text']
    l0, l1 = x['law']
    day1, size = x['day1'], x['font']
    # 1行ずつの並び：('item', 項目, 区分内の番号) / ('spare',) / ('foot', 文)。区分ごとに予備の空行を付ける
    blocks = []
    for key, name in d['sections'].items():
        its = [i for i in d['items'] if str(i['k']) == key]
        if its:
            blocks.append((name, [('item', i, n) for n, i in enumerate(its, 1)] + [('spare',)] * x.get('spare', 0)))
    if d.get('foot'):
        blocks.append(('', [('foot', d['foot'])]))
    total = sum(len(b[1]) for b in blocks)
    delta, last = total - x['rows'], top + total - 1
    style = {k: {c: copy.copy(ws.cell(r, c)._style) for c in range(1, ncol + 1)} for k, r in (('first', top), ('mid', top + 1), ('last', end))}
    bottom = {c: ws.cell(end, c).border.bottom for c in range(1, ncol + 1)}
    sec_style = copy.copy(ws.cell(top, s0)._style)
    base_h = min(ws.row_dimensions[r].height or 15 for r in range(top, end + 1))     # 1行の項目の高さ
    unmerge(ws, top, end)
    shift(ws, end + 1, x['end'], delta, ncol)
    for r in range(top, max(last, end) + 1):          # 様式より項目が少なければ、余った行は下の欄が上書きしている
        if r > last:
            break
        src = style['first' if r == top else 'last' if r == last else 'mid']
        for c in range(1, ncol + 1):
            ws.cell(r, c).value, ws.cell(r, c)._style = None, copy.copy(src[c])
        ws.row_dimensions[r].height = base_h
        merge(ws, t0, r, t1, r)
        if l1 > l0:
            merge(ws, l0, r, l1, r)
    rows, r = [], top
    for name, lines in blocks:
        r0, r1 = r, r + len(lines) - 1
        for q, ln in enumerate(lines, r0):
            ws.cell(q, s0)._style = copy.copy(sec_style)
            if ln[0] == 'item':
                i, n = ln[1], ln[2]
                text = (f'{n}.' if x.get('num') else '') + i['c']
                lines_n = sum(max(1, math.ceil(tlen(p) / x['cpl'])) for p in text.split('\n'))
                fs = size - 1 if lines_n > 3 else size
                c = put(ws, f'{L(t0)}{q}', text, wrap_text=True, shrink_to_fit=False, horizontal='left', vertical='center')
                c.font = Font(name=FONT, sz=fs)
                ws.row_dimensions[q].height = max(base_h, round(lines_n * fs * 1.5 + 4.5, 2))
                if i.get('law'):
                    c = put(ws, f'{L(l0)}{q}', f"（{i['law']}）", shrink_to_fit=True, wrap_text=False, horizontal='left', vertical='center')
                    c.font = Font(name=FONT, sz=9)
                rows.append((q, i))
            elif ln[0] == 'foot':
                c = put(ws, f'{L(t0)}{q}', ln[1], wrap_text=True, shrink_to_fit=False, horizontal='left', vertical='center')
                c.font = Font(name=FONT, sz=size)
                ws.row_dimensions[q].height = max(base_h, round(math.ceil(tlen(ln[1]) / x['cpl']) * size * 1.5 + 4.5, 2))
        if s1 > s0 or r1 > r0:
            merge(ws, s0, r0, s1, r1)
        if name:
            put(ws, f'{L(s0)}{r0}', name)
            room = sum(ws.row_dimensions[q].height or base_h for q in range(r0, r1 + 1))
            ws.cell(r0, s0).font = Font(name=FONT, sz=max(5, min(9, int(room / max(1, len(name)) * 0.8))))
        if r1 < last:                                  # 区分の境目に、様式の最後の行と同じ下罫線を引く
            for c in range(1, ncol + 1):
                b = ws.cell(r1, c).border
                ws.cell(r1, c).border = Border(left=b.left, right=b.right, top=b.top, bottom=bottom[c])
        r = r1 + 1
    # 見出し
    for key, ref in x['head'].items():
        put(ws, ref, d.get(key) or None, shrink_to_fit=True, wrap_text=False)
    if 'target' not in x['head']:
        put(ws, x['title'], f"{base[x['title']].value}　（{d['kikai']}）", shrink_to_fit=True)
    ws[x['year']], ws[x['month']] = d['y'] - 2018, d['m']
    days = calendar.monthrange(d['y'], d['m'])[1]
    who, fix = x['day'] + 2, end + 1 + delta          # 点検者名の行、異常処置の行
    notes = []
    for n in range(1, 32):
        c = L(day1 + n - 1)
        ok = n <= days
        ws[f"{c}{x['day']}"] = n if ok else None
        ws[f"{c}{x['day'] + 1}"] = '月火水木金土日'[datetime.date(d['y'], d['m'], n).weekday()] if ok else None
        rec = d['days'].get(n) if ok else None
        if not rec:
            continue
        name = sei(rec['person'])
        put(ws, f'{c}{who}', name, textRotation=255, shrink_to_fit=False)
        ws[f'{c}{who}'].font = Font(name=FONT, sz=max(4, min(10, int(22 / max(1, len(name))))))
        fixes = []
        for q, i in rows:
            a = rec['res'].get(i['i'])
            if not a:
                continue
            ws[f'{c}{q}'] = a['r']
            if a['r'] == '×':
                fixes.append(a['b'])
                notes.append(n)
        if fixes:
            short = len(fixes) == 1 and len(fixes[0]) <= 6
            put(ws, f'{c}{fix}', fixes[0] if short else '一覧参照', textRotation=255)
            ws[f'{c}{fix}'].font = Font(name=FONT, sz=8)
    # 土日の色（条件付き書式）を、項目の行に合わせて付け直す
    ws.conditional_formatting = ConditionalFormattingList()
    for cf in base.conditional_formatting:
        refs = []
        for g in cf.sqref.ranges:
            b = list(g.bounds)
            if b[3] == end:
                b[3] = last
            refs.append(f'{L(b[0])}{b[1]}:{L(b[2])}{b[3]}')
        for rule in cf.rules:
            ws.conditional_formatting.add(' '.join(refs), copy.copy(rule))
    ws.print_area = f"A1:{x['print']}{x['end'] + delta}"
    ws.page_setup.scale = None
    ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
    return notes


def make(template, path, sheets, title='機種・型式'):
    """sheets = [{genba, basho, bango, shocho, sub, kanri, kikai, kigen, y, m, sections, items, days:{日: 点検}, xl, foot}]
    xl があれば fill_list（足場など）、なければ車両系の fill で書く。"""
    wb = openpyxl.load_workbook(template)
    base, rows, used = wb.active, [], set()
    for d in sheets:
        ws = wb.copy_worksheet(base)
        t = re.sub(r"[\\/*?:\[\]']", ' ', d['kikai']).strip()[:26] or '点検表'
        name, n = t, 2
        while name.lower() in used:
            name, n = f'{t}({n})', n + 1
        used.add(name.lower())
        ws.title = name
        if fill_list(ws, base, d, d['xl']) if d.get('xl') else fill(ws, base, d):
            for n, r in sorted(d['days'].items()):
                for i in d['items']:
                    a = r['res'].get(i['i'])
                    if a and a['r'] == '×':
                        rows.append([f"{d['m']}/{n}", d['sub'], d['kikai'], i.get('p') or d['sections'][str(i['k'])], i['c'], a['a'], a['b'], sei(r['person'])])
    wb.remove(base)
    if rows:
        ws = wb.create_sheet('異常処置一覧')
        line = Side(style='thin')
        ws['A1'] = f"異常処置一覧　{sheets[0]['genba']}　令和{sheets[0]['y'] - 2018}年{sheets[0]['m']}月"
        ws['A1'].font = Font(name=FONT, sz=14, b=True)
        for r, row in enumerate([['月日', '協力業者', title, '点検箇所', '点検内容', '異常の内容', '処置', '点検者']] + rows, 3):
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


def build(book, s, ym, teigi, youshiki, folder, t='sharyo'):
    """登録と点検データから、その現場・月・点検表の種類の点検表を作ってパスを返す。youshiki は様式のフォルダー。"""
    mon, g, tg = book.month(s, ym, t), book.find('genba', s), teigi[t]
    subs, sheets = {x['i']: x['n'] for x in book.d['sub']}, []
    for row in mon['rows']:
        if not row['days']:
            continue
        k, use = row['kikai'], {n: x['use'] for n, x in row['days'].items()}
        # 月の途中で点検項目が変わったら、変更前後の項目をすべて並べる
        seen = {i['i']: i for r in use.values() for i in r['items']}
        std = {i['i']: i for i in tg['items']}
        order = [{**seen[i], **({'law': std[i]['law']} if std[i].get('law') else {})} for i in std if i in seen] + \
            [v for i, v in seen.items() if i not in std]
        newest = use[max(use)]['m']
        limit = k['e'] or newest['e']
        sheets.append({
            'genba': g['n'], 'basho': g['basho'], 'bango': g['bango'], 'shocho': g['shocho'], 'sub': subs[k['d']],
            'kanri': k['k'] or newest['k'], 'kikai': k['n'] + (f"　{k['g']}" if k['g'] else ''), 'target': k['n'],
            'kigen': era(datetime.date.fromisoformat(limit)) if limit else '', 'y': mon['y'], 'm': mon['m'],
            'sections': tg['sections'], 'items': [i for sec in tg['sections'] for i in order if str(i['k']) == sec], 'days': use,
            'xl': tg.get('xl'), 'foot': tg.get('foot')})
    if not sheets:
        return None
    folder, yd = Path(folder), Path(youshiki)
    yd = yd if yd.is_dir() else yd.parent
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{tg['file']}_{re.sub(r'[\\/:*?\"<>|]', '_', g['n'])}_R{mon['y'] - 2018}-{mon['m']:02d}"
    path, n = folder / f'{stem}.xlsx', 2
    while path.exists():                       # 前に作ったもの（押印・手直し済みかもしれない）は上書きしない
        path, n = folder / f'{stem}({n}).xlsx', n + 1
    make(yd / (tg['xl']['file'] if tg.get('xl') else 'sharyo.xlsx'), path, sheets,
         '機種・型式' if t == 'sharyo' else tg['target'])
    return path
