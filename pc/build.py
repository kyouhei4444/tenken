# -*- coding: utf-8 -*-
"""Python の入っていないパソコンでも動く「工事点検アプリ.exe」を作る。
    pip install pyinstaller openpyxl segno pillow
    python pc/build.py   →  pc/工事点検アプリ.exe と、配布用の release/koji-tenken-windows.zip
インストーラーも作るときは、Inno Setup 6 の ISCC.exe の場所を付ける。
    python pc/build.py "C:/Program Files (x86)/Inno Setup 6/ISCC.exe"   →  release/koji-tenken-setup.exe"""
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PC = Path(__file__).resolve().parent
ROOT = PC.parent
EXE = PC / '工事点検アプリ.exe'

NEED = ('sharyo', 'ashiba', 'dodome', 'jiyama', 'wire')
if any(not (PC / 'youshiki' / f'{n}.xlsx').exists() for n in NEED):
    sys.exit('様式 youshiki/*.xlsx が足りません。先に make_youshiki.py で作ってください。')
tmp = Path(tempfile.mkdtemp())
datas = {PC / 'web': 'pc/web', ROOT / 'teigi': 'teigi', ROOT / 'icons': 'icons'} | \
    {PC / 'youshiki' / f'{n}.xlsx': 'pc/youshiki' for n in NEED}
cmd = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--log-level', 'WARN', '--onefile', '--windowed', '--noupx',
       '--name', 'koji-tenken', '--icon', str(ROOT / 'icons' / 'app.ico'),
       '--distpath', str(tmp / 'dist'), '--workpath', str(tmp / 'work'), '--specpath', str(tmp)]
for src, dst in datas.items():
    cmd += ['--add-data', f'{src};{dst}']
for m in ('openpyxl', 'et_xmlfile', 'segno'):          # 使った部品の使用許諾も一緒に入れる
    cmd += ['--copy-metadata', m]
for m in ('numpy', 'PIL', 'lxml', 'cv2', 'pandas', 'matplotlib', 'tkinter'):   # openpyxl が任意で使うだけの大きな部品
    cmd += ['--exclude-module', m]
subprocess.run(cmd + [str(PC / 'app.py')], check=True)
shutil.copy2(tmp / 'dist' / 'koji-tenken.exe', EXE)
shutil.rmtree(tmp, ignore_errors=True)
print(f'できました: {EXE}（{EXE.stat().st_size / 1e6:.1f} MB）')

ZIP = ROOT / 'release' / 'koji-tenken-windows.zip'
ZIP.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in (EXE, PC / 'はじめにお読みください.txt'):
        z.write(f, f'工事点検アプリ/{f.name}')
print('できました:', ZIP)

if len(sys.argv) > 1:
    ver = re.search(r"^VERSION = '(.+?)'", (PC / 'app.py').read_text(encoding='utf-8'), re.M)[1]
    subprocess.run([sys.argv[1], '/Qp', f'/DVer={ver}', str(PC / 'setup.iss')], check=True)
    print('できました:', ROOT / 'release' / 'koji-tenken-setup.exe', ver)
