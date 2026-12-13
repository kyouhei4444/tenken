# -*- coding: utf-8 -*-
"""元の点検表から、前の工事の内容・別ファイルへの参照・会社の管理番号（最下行）を取り除いて様式を作る。
    python make_youshiki.py <車両系建設機械点検表.xlsx>               →  youshiki/sharyo.xlsx
    python make_youshiki.py <安全衛生点検チェックリスト(案).xlsx>     →  youshiki/ashiba・dodome・jiyama・wire.xlsx
2つ目は、シートの位置を teigi/*.json の xl から読む。"""
import json
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles.cell_style import StyleArray

HERE = Path(__file__).resolve().parent
SHEETS = {'ashiba': '足場', 'dodome': '土止め支保工', 'jiyama': '地山掘削', 'wire': 'ワイヤー'}


def drop_row(ws, r):
    """r 行目（会社の管理番号）を空にする。"""
    for m in [m for m in ws.merged_cells.ranges if m.min_row == r]:
        ws.unmerge_cells(str(m))
    for c in ws[r]:
        c.value, c._style = None, StyleArray()


def finish(wb, out):
    wb._external_links = []
    wb.properties = openpyxl.packaging.core.DocumentProperties(creator='工事点検アプリ')
    out.parent.mkdir(exist_ok=True)
    wb.save(out)
    print(out)


def sharyo(src):
    wb = openpyxl.load_workbook(src)
    ws = wb.active
    for ref in ('G3', 'Z3', 'G4', 'O4', 'Z4', 'AK4', 'G5', 'AF5', 'AA6', 'AF6'):
        ws[ref] = None
    for row in ws['O7:AS8']:
        for c in row:
            c.value = None
    ws.data_validations.dataValidation = []
    drop_row(ws, 27)
    ws.print_area = 'A1:AX26'
    finish(wb, HERE / 'youshiki' / 'sharyo.xlsx')


def checklist(src):
    for key, name in SHEETS.items():
        x = json.loads((HERE.parent / 'teigi' / f'{key}.json').read_text(encoding='utf-8'))['xl']
        wb = openpyxl.load_workbook(src)
        for ws in [w for w in wb.worksheets if w.title != name]:
            wb.remove(ws)
        ws = wb[name]
        ws.title = '様式'
        for ref in [*x['head'].values(), x['year'], x['month']]:
            ws[ref] = None
        for r in (x['day'], x['day'] + 1, x['day'] + 2):          # 日・曜日・点検者名
            for c in range(x['day1'], x['day1'] + 31):
                ws.cell(r, c).value = None
        ws.data_validations.dataValidation = []
        drop_row(ws, x['end'] + 1)
        ws.print_area = f"A1:{x['print']}{x['end']}"
        wb.active = 0
        finish(wb, HERE / 'youshiki' / f'{key}.xlsx')


if __name__ == '__main__':
    book = openpyxl.load_workbook(sys.argv[1], read_only=True)
    names = book.sheetnames
    book.close()
    checklist(sys.argv[1]) if all(n in names for n in SHEETS.values()) else sharyo(sys.argv[1])
