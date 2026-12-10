# -*- coding: utf-8 -*-
"""ヘッドレス Chrome を操作する最小限の部品（図の撮影とテスト用。アプリ本体では使わない）。"""
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request

CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'


class Chrome:
    def __init__(self, port=9333, *flags):
        self.prof = tempfile.mkdtemp()
        self.p = subprocess.Popen([CHROME, '--headless=new', '--no-first-run', f'--remote-debugging-port={port}',
                                   f'--user-data-dir={self.prof}', *flags, 'about:blank'], stdout=-3, stderr=-3)
        for _ in range(100):
            try:
                tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json', timeout=1))
                path = next(t for t in tabs if t['type'] == 'page')['webSocketDebuggerUrl'].split(str(port), 1)[1]
                break
            except (OSError, StopIteration):
                time.sleep(0.1)
        self.s = socket.create_connection(('127.0.0.1', port), timeout=60)
        self.s.sendall((f'GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                        f'Sec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n').encode())
        self.f = self.s.makefile('rb')
        while self.f.readline() != b'\r\n':
            pass
        self.n = 0
        self.cmd('Page.enable')

    def _recv(self):
        out = b''
        while True:
            a, b = self.f.read(2)
            n = b & 127
            if n > 125:
                n = struct.unpack('>H' if n == 126 else '>Q', self.f.read(2 if n == 126 else 8))[0]
            out += self.f.read(n)
            if a & 128:
                return json.loads(out)

    def cmd(self, method, **params):
        self.n += 1
        b = json.dumps({'id': self.n, 'method': method, 'params': params}).encode()
        h = struct.pack('>BBH', 0x81, 254, len(b)) if 125 < len(b) < 65536 else struct.pack('>BB', 0x81, 128 | len(b)) if len(b) < 126 \
            else struct.pack('>BBQ', 0x81, 255, len(b))
        self.s.sendall(h + b'\0\0\0\0' + b)
        while True:
            r = self._recv()
            if r.get('id') == self.n:
                if 'error' in r:
                    raise RuntimeError(f"{method}: {r['error']}")
                return r['result']

    def js(self, code):
        """async 関数の中身として実行し、return した値を返す。"""
        r = self.cmd('Runtime.evaluate', expression='(async()=>{' + code + '})()', awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in r:
            raise RuntimeError(r['exceptionDetails']['exception'].get('description'))
        return r['result'].get('value')

    def go(self, url):
        self.cmd('Page.navigate', url='about:blank')
        self.cmd('Page.navigate', url=url)
        for _ in range(100):
            time.sleep(0.1)
            if self.js('return location.href!=="about:blank"&&document.readyState==="complete"'):
                return
        raise RuntimeError('開けない：' + url)

    def size(self, w, h, scale=1, mobile=False):
        self.cmd('Emulation.setDeviceMetricsOverride', width=w, height=h, deviceScaleFactor=scale, mobile=mobile)

    def shot(self, path, h=None, w=None, x=0, y=0):
        clip = {'clip': {'x': x, 'y': y, 'width': w, 'height': h, 'scale': 1}, 'captureBeyondViewport': True} if h else {}
        path.write_bytes(base64.b64decode(self.cmd('Page.captureScreenshot', format='png', **clip)['data']))

    def pdf(self, path):
        path.write_bytes(base64.b64decode(self.cmd('Page.printToPDF', preferCSSPageSize=True, printBackground=True)['data']))

    def close(self):
        self.p.kill()
        self.p.wait()
        shutil.rmtree(self.prof, ignore_errors=True)
