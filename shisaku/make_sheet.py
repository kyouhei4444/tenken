"""実機確認用の配布用紙（見本データだけ）を作る。  python make_sheet.py
出力: 確認用紙.html（Chrome で開いて PDF にする。同梱の 確認用紙.pdf はこれを変換したもの）"""
import base64, json, sys, zlib
from pathlib import Path
import cv2

URL = 'https://kyouhei4444.github.io/tenken/shisaku/'
HERE = Path(__file__).parent

KIKAI = ['バックホウ0.45m3 1号機', 'バックホウ0.45m3 2号機', 'バックホウ0.25m3', 'バックホウ0.1m3', 'ブルドーザ11t',
         '振動ローラ3〜4t', 'タイヤローラ8〜20t', 'ホイールローダ1.2m3', 'モータグレーダ3.1m', 'ハンドガイドローラ0.8t']
KOMOKU = [[2, 'バックモニター', '映像は鮮明か。汚れはないか。'], [1, 'ミラー', '割れ、汚れ、角度のずれはないか。'],
          [2, 'シートベルト', '傷みはないか。確実に締まるか。'], [1, '消火器', '所定の位置にあるか。期限は切れていないか。'],
          [2, '回転灯・旋回警報', '点灯するか。音は鳴るか。']]


def payload(kikai, komoku, sakujo):
    return {'v': 1, 'g': {'n': '見本建設株式会社', 'm': 'tenken@example.com'},
            's': {'i': 'g7k2m9', 'n': '見本第1工事（道路改良その1）'}, 'd': {'i': 's4p8', 'n': '見本土木有限会社'},
            'k': ['見本 花子'], 'j': [['j%02d' % i, n, 809, 0] for i, n in enumerate(KIKAI[:kikai], 1)],
            'f': [{'t': 'sharyo', 'x': sakujo, 'a': KOMOKU[:komoku]}]}   # f = 点検表の種類ごとの項目


def link(data):
    raw = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return URL + '#s=' + base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode().rstrip('=')


def qr_svg(text):
    p = cv2.QRCodeEncoder_Params()
    p.mode = cv2.QRCodeEncoder_MODE_BYTE
    p.correction_level = cv2.QRCodeEncoder_CORRECT_LEVEL_L
    m = cv2.QRCodeEncoder_create(p).encode(text)
    ys, xs = (m == 0).nonzero()          # 余白を除いた範囲に切り出し、規格の余白4を付け直す
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    n = m.shape[0]
    d = ''.join(f'M{x + 4} {y + 4}h1v1h-1z' for y in range(n) for x in range(n) if m[y, x] == 0)
    return n, f'<svg viewBox="0 0 {n + 8} {n + 8}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/><path d="{d}"/></svg>'


def main():
    pages = []
    for name, k, a, x in (('A', 0, 0, []), ('B', 3, 2, [9]), ('C', 10, 5, [9])):
        u = link(payload(k, a, x))
        n, svg = qr_svg(u)
        print(name, f'重機{k}台 追加項目{a}件', len(u), '文字', f'{n}x{n}マス', f'1マス {120 / (n + 8):.2f}mm')
        pages.append(f'''<section><h1>重機始業前点検　登録用紙（確認用 {name}）</h1>
<p class="s">現場名：見本第1工事（道路改良その1）<br>下請業者：見本土木有限会社<br>重機 {k}台・追加した点検項目 {a}件</p>
{svg}<ol><li>スマホのカメラで読み取り、アプリのページを開く。</li>
<li>「ホーム画面に追加」をする。<br>iPhone：共有ボタン →「ホーム画面に追加」　Android：右上のメニュー →「ホーム画面に追加」</li>
<li>ホーム画面からアプリを開き、「2次元バーコードを読み取る」で、もう一度この用紙を読み取る。</li></ol>
<p class="n">見本データです。実在の会社・工事ではありません。</p></section>''')
    (HERE / '確認用紙.html').write_text('''<!DOCTYPE html><html lang="ja"><meta charset="utf-8"><title>確認用紙</title><style>
@page{size:A4;margin:0}body{margin:0;font-family:"BIZ UDPGothic","Yu Gothic",sans-serif}
section{width:210mm;height:296mm;box-sizing:border-box;padding:18mm 20mm;break-after:page}section:last-child{break-after:auto}
h1{font-size:20pt;margin:0 0 6mm}.s{font-size:14pt;line-height:1.7;margin:0}svg{display:block;width:120mm;margin:4mm auto}
li{font-size:13pt;line-height:1.6;margin-bottom:2mm}.n{font-size:10pt}</style>''' + ''.join(pages), encoding='utf-8')


if __name__ == '__main__':
    main()
