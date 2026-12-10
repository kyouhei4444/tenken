# -*- coding: utf-8 -*-
"""元の点検表から、前の工事の内容・別ファイルへの参照・会社の管理番号（27行目）を取り除いて様式を作る。
    python make_youshiki.py <車両系建設機械点検表.xlsx>   →  youshiki/sharyo.xlsx"""
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles.cell_style import StyleArray

wb = openpyxl.load_workbook(sys.argv[1])
ws = wb.active
for ref in ('G3', 'Z3', 'G4', 'O4', 'Z4', 'AK4', 'G5', 'AF5', 'AA6', 'AF6'):
    ws[ref] = None
for row in ws['O7:AS8']:
    for c in row:
        c.value = None
ws.data_validations.dataValidation = []
for m in [m for m in ws.merged_cells.ranges if m.min_row == 27]:      # 27行目：会社の管理番号
    ws.unmerge_cells(str(m))
for c in ws[27]:
    c.value, c._style = None, StyleArray()
ws.print_area = 'A1:AX26'
wb._external_links = []
wb.properties = openpyxl.packaging.core.DocumentProperties(creator='工事点検アプリ')
out = Path(__file__).parent / 'youshiki' / 'sharyo.xlsx'
out.parent.mkdir(exist_ok=True)
wb.save(out)
print(out)
