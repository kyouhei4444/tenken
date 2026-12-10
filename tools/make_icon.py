# -*- coding: utf-8 -*-
"""icons/logo.svg から、スマホ・パソコン用のアイコンを作る。  python tools/make_icon.py"""
import io
import json
from pathlib import Path

from PIL import Image

from chrome import Chrome

ICONS = Path(__file__).resolve().parent.parent / 'icons'
svg = (ICONS / 'logo.svg').read_text(encoding='utf-8')
c = Chrome(9335)


def draw(view, text=True):
    """view は切り出す範囲。text=False は、小さくて文字が読めない大きさ用。"""
    c.size(1024, 1024)
    c.js(f'''document.documentElement.innerHTML='<body style="margin:0">'+{json.dumps(svg)};const s=document.querySelector('svg');
      s.setAttribute('viewBox','{view}');s.style.cssText='display:block;width:1024px;height:1024px;background:#1f5f3f';
      if(!{str(text).lower()})document.getElementById('ji').remove();await document.fonts.ready''')
    tmp = ICONS / 'tmp.png'
    c.shot(tmp)
    im = Image.open(io.BytesIO(tmp.read_bytes())).convert('RGB')
    tmp.unlink()
    return im


try:
    full, small = draw('0 0 512 512'), draw('36 -26 440 440', False)
    mask = draw('-64 -64 640 640')                 # Android が丸などに切り抜いても絵が欠けない余白
finally:
    c.close()
for n in (192, 512):
    full.resize((n, n), Image.LANCZOS).save(ICONS / f'icon-{n}.png', optimize=True)
mask.resize((512, 512), Image.LANCZOS).save(ICONS / 'icon-mask-512.png', optimize=True)
sizes = (256, 128, 64, 48, 32, 24, 16)
ims = [(full if n >= 128 else small).resize((n, n), Image.LANCZOS) for n in sizes]
ims[0].save(ICONS / 'app.ico', sizes=[(n, n) for n in sizes], append_images=ims[1:])
