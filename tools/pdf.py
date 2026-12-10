# -*- coding: utf-8 -*-
"""起動中のアプリのページを PDF にして確かめる。  python tools/pdf.py <URL> <出力.pdf>"""
import sys
from pathlib import Path

from chrome import Chrome

c = Chrome()
try:
    c.go(sys.argv[1])
    c.js('await document.fonts.ready; await Promise.all([...document.images].map(i => i.decode()))')
    c.pdf(Path(sys.argv[2]))
    print(c.js('return [...document.querySelectorAll("section")].map(s => [s.scrollHeight, s.clientHeight])'))
finally:
    c.close()
