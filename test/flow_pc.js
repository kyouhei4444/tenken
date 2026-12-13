'use strict';
/* パソコン側の画面の通し操作。run_test_pc.py が差し込む。 */
(async () => {
  const ng = [];
  const wait = async (f, why) => {
    for (let i = 0; i < 100; i++) { const v = f(); if (v) return v; await new Promise(r => setTimeout(r, 50)); }
    throw new Error('待っても出ない：' + why + ' / ' + document.getElementById('msg').textContent + ' / ' + document.getElementById('dlg').innerText.slice(-200));
  };
  const D = () => document.getElementById('dlg');
  const root = () => D().open ? D() : document;
  const tap = async (t, n = 0) => (await wait(() => [...root().querySelectorAll('button')].filter(b => b.textContent === t && b.offsetParent)[n], t)).click();
  const put = async (label, v) => {
    const l = await wait(() => [...root().querySelectorAll('label.f')].find(x => x.textContent.startsWith(label)), label);
    l.querySelector('input,select,textarea').value = v;
  };
  const has = t => wait(() => document.body.innerText.includes(t), t);
  const closed = () => wait(() => !D().open, '小窓が閉じる');
  const ok = (c, why) => { if (!c) ng.push(why); };
  const g0 = () => S.genba[0].i;
  const opened = [];
  window.open = u => { opened.push(u); fetch(u).then(r => r.text()).then(t => { window.sheet = t; }); };
  try {
    await wait(() => window.ready, '起動');
    await put('元請会社名', '見本建設株式会社'); await put('点検データ', 'だめ');
    await tap('保存'); await has('メールアドレスの形が正しくありません');
    await put('点検データ', 'tenken@example.com'); await tap('保存'); await has('保存しました');
    await tap('現場と配布'); await tap('現場を追加');
    await tap('保存'); await has('現場名を入力してください');
    await put('現場名', '見本第1工事'); await put('作業所場所', '見本市見本町地内'); await tap('保存'); await closed();
    await has('点検項目（12項目）');
    await tap('項目を追加'); await put('点検箇所', 'バックモニター'); await put('点検内容', '映像は鮮明か。'); await tap('追加'); await closed();
    await has('点検項目（13項目）');
    const rows = () => [...document.querySelectorAll('tr')];
    const del = t => [...rows().find(r => r.textContent.includes(t)).querySelectorAll('button')].find(b => b.textContent === '削除').click();
    del('排土板'); await has('点検項目（12項目）');
    del('各種ブレーキ'); await has('第170条'); await tap('やめる'); await closed();
    ok(document.body.innerText.includes('点検項目（12項目）'), 'やめたのに削除された');
    await tap('下請業者を追加'); await put('会社名', '見本土木有限会社'); await tap('追加'); await closed();
    await tap('重機を追加'); await put('機種・型式', 'バックホウ 0.45m3'); await put('号機名', '1号機'); await put('管理責任者', '見本 花子');
    await tap('保存'); await closed(); await has('1号機');
    // 足場の点検表も使う：項目は足場のもの、足場を登録
    const use = await wait(() => [...document.querySelectorAll('label')].find(l => l.textContent.trim() === '足場 点検'), '使う点検表');
    use.querySelector('input').click(); await has('使う点検表に加えました');
    const sel = await wait(() => [...document.querySelectorAll('select')].find(x => [...x.options].some(o => o.value === 'ashiba')), '点検表の選択');
    sel.value = 'ashiba'; sel.dispatchEvent(new Event('change'));
    await has('点検項目（19項目）'); await has('足場はまだ登録されていません');
    ok(!document.body.innerText.includes('バックホウ'), '足場の画面に重機が出ている');
    await tap('足場を追加'); await put('足場の名前', '1工区 枠組足場'); await put('作業主任者', '見本 花子'); await tap('保存'); await closed();
    await has('1工区 枠組足場');
    await tap('登録用紙を作る'); await has('固定されます'); await tap('作る'); await closed();
    await has('登録用紙：最新'); await has('固定しています');
    await wait(() => window.sheet, '登録用紙');
    ok(window.sheet.includes('<svg') && window.sheet.includes('見本土木有限会社') && window.sheet.includes('足場 点検'), '登録用紙の中身');
    ok(S.komoku[g0()].ashiba.lock && S.komoku[g0()].sharyo.lock, '使う点検表がすべて固定される');
    // 取り込み
    const g = S.genba[0].i, d = S.sub[0].i, m = S.kikai.find(x => x.t === 'sharyo'), its = itemsOf(g, 'sharyo');
    const mk = (id, date, person, bad) => ({
      id, t: 'sharyo', date, saved: 1, updated: 1, person, s: { i: g, n: '' }, d: { i: d, n: '' },
      m: { i: m.i, n: m.n, g: m.g, e: '', k: '', ng: [] }, items: its,
      res: Object.fromEntries(its.map((i, n) => [i.i, bad && !n ? { r: '×', a: '<b>油漏れ</b>', b: '増締め' } : { r: '○' }]))
    });
    const ym = new Date().toLocaleDateString('sv').slice(0, 7);
    const file = new File([JSON.stringify({ app: 'koji-tenken', v: 1, r: [mk('r1', ym + '-01', '見本 太郎'), mk('r2', ym + '-02', '見本 太郎', true), mk('r3', ym + '-02', '別人 次郎')] })], '点検データ.txt');
    await tap('点検データの取り込み');
    const dt = new DataTransfer(); dt.items.add(file); dt.items.add(new File(['x'], 'ちがう.txt'));
    (await wait(() => document.getElementById('drop'), '取り込み欄')).dispatchEvent(new DragEvent('drop', { dataTransfer: dt, cancelable: true, bubbles: true }));
    await has('新しい点検 3件'); await has('点検データのファイルではありません');
    // 月の点検表
    await tap('月の点検表');
    const ks = await wait(() => [...document.querySelectorAll('select')].find(x => [...x.options].some(o => o.value === 'sharyo')), '点検表の選択');
    if (ks.value !== 'sharyo') { ks.value = 'sharyo'; ks.dispatchEvent(new Event('change')); }
    await has('2つ以上ある日が1日');
    document.querySelector('.month button.c').click();
    await wait(() => D().open, '内容の小窓'); ok(!D().querySelector('b'), 'データの文字がHTMLとして扱われた');
    await tap('この点検を点検表に載せる'); await closed();
    await wait(() => !document.querySelector('.month button.c'), '選んだ後');
    await tap('Excelの点検表を作る'); await has('点検表を作りました'); await tap('閉じる'); await closed();
    if (location.search.includes('tab=')) { tab = new URLSearchParams(location.search).get('tab'); await paint(); }
  } catch (e) { ng.push(e.message); }
  await fetch('/done', { method: 'POST', body: JSON.stringify({ ng, errs: window.errs, sheet: window.sheet || '', opened }) });
})();
