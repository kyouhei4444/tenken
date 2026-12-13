'use strict';
/* スマホ画面の通し操作。run_test.py が index.html に差し込む。ボタンは表示文字で探して押す。 */
(async () => {
  const ng = [], shots = {};
  const wait = async (f, why) => {
    for (let i = 0; i < 100; i++) { const v = f(); if (v) return v; await new Promise(r => setTimeout(r, 50)); }
    throw new Error('待っても出ない：' + why + ' / ' + document.getElementById('msg').textContent);
  };
  const find = (t, root = document) => [...root.querySelectorAll('button')].find(b => b.textContent.startsWith(t) && b.offsetParent);
  const tap = async (t, root) => (await wait(() => find(t, root), t)).click();
  const type = (id, v) => { const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('input')); };
  const has = (t, why) => wait(() => document.body.innerText.includes(t), why || t);
  const ok = (c, why) => { if (!c) ng.push(why); };
  let shared = null;
  navigator.canShare = () => true;
  navigator.share = async x => { shared = x; };
  let data = '';
  try {
    await wait(() => window.ready, '起動');
    await has('登録しました：見本第1工事');
    ok(!location.href.includes('#s='), 'URLに登録内容が残っている');
    // ホーム：使う点検表が並ぶ → 種類 → 現場 → 対象
    await has('足場 点検');
    ok(!document.body.innerText.includes('地山の掘削'), '使わない点検表が出ている');
    await tap('車両系建設機械'); await tap('見本第1工事');
    await has('バックホウ 0.45m3　1号機');
    ok(!document.body.innerText.includes('1工区 枠組足場'), '足場が重機の一覧に出ている');
    // 点検：途中で入力漏れ → ×の入力 → 保存
    await tap('点検する');
    await has('バックモニター'); await has('ミラー');
    ok(!document.body.innerText.includes('排土板'), '削除した項目が出ている');
    ok(document.querySelectorAll('.item').length === 13, '項目数が13でない');
    await tap('点検結果を保存する');
    await has('点検者名を入力してください');
    type('person', '見本 太郎');
    const all = () => [...document.querySelectorAll('.item')];
    all().slice(1).forEach(b => b.querySelector('.ox button').click());
    await tap('点検結果を保存する');
    await has('入力が足りない項目が1件');
    all()[0].querySelector('.ox .x').click();
    await tap('点検結果を保存する');
    await has('異常の内容を入力');
    type('a1', '継手から油がにじんでいる'); type('b1', '増締め');
    // 画面を離れても入力途中が残る
    await tap('‹ 戻る'); await tap('点検する'); await wait(() => document.getElementById('a1'), '点検画面');
    ok(document.getElementById('a1').value === '継手から油がにじんでいる', '入力途中が消えた');
    await tap('点検結果を保存する');
    await has('スマホに保存しました'); await has('本日点検済み（×あり）');
    // 対象外の項目がある重機：対象外の表示
    const row = [...document.querySelectorAll('.row')].find(r => r.textContent.includes('振動ローラ'));
    await tap('点検する', row);
    await has('対象外');
    await tap('‹ 戻る');
    // 重機の途中追加
    await tap('重機を追加'); await wait(() => document.getElementById('f-n'), '重機の追加画面');
    type('f-n', 'バックホウ 0.45m3'); type('f-g', '1号機');
    await tap('保存する'); await has('同じ名前の重機があります');
    type('f-n', 'ブルドーザ 11t'); type('f-g', '2号機'); type('f-k', '見本 花子');
    await tap('保存する'); await has('保存しました：ブルドーザ');
    const add = await wait(() => [...document.querySelectorAll('.row')].find(r => r.textContent.includes('ブルドーザ')), '追加した重機');
    await tap('点検する', add);
    await wait(() => document.querySelectorAll('.item').length === 13, '点検画面');
    ok(document.getElementById('person').value === '見本 太郎', '点検者名が引き継がれない');
    all().forEach(b => b.querySelector('.ox button').click());
    await tap('点検結果を保存する'); await has('スマホに保存しました：ブルドーザ');
    // 足場の点検：ホーム → 足場 → 現場 → 足場を選ぶ
    await tap('‹ 戻る'); await tap('‹ 戻る'); await has('点検表を選ぶ');
    await tap('足場 点検'); await tap('見本第1工事'); await has('足場を選ぶ');
    await tap('点検する', await wait(() => [...document.querySelectorAll('.row')].find(r => r.textContent.includes('1工区 枠組足場')), '足場'));
    await has('作業床は巾４０ｃｍ'); await has('安衛則563'); await has('別途点検表');
    ok(document.querySelectorAll('.item').length === 19, '足場の項目数が19でない');
    ok(document.getElementById('person').value === '見本 太郎', '足場でも点検者名が入る');
    all().filter(b => b.querySelector('.ox')).forEach(b => b.querySelector('.ox button').click());
    ok(all().filter(b => !b.querySelector('.ox')).length === 1, '対象外の項目が1つでない');
    await tap('点検結果を保存する'); await has('スマホに保存しました：1工区 枠組足場'); await has('本日点検済み');
    // 送信（重機2件・足場1件をまとめて）
    await tap('元請に送信する（未送信 3件）');
    await has('tenken@example.com'); await has('［足場］');
    await tap('メールで送信（3件）');
    await wait(() => shared, '共有');
    data = await shared.files[0].text();
    shots.file = shared.files[0].name; shots.title = shared.title; shots.text = shared.text;
    ok(shared.title.startsWith('【点検】') && shared.text.includes('足場 点検'), 'メールの件名・本文');
    await tap('送信できた'); await has('3件を送信済みにしました');
    ok(!document.body.innerText.includes('未送信'), '送信後も未送信が残る');
    await tap('点検の履歴'); await has('送信済み');
    // 読み直しても残る
    await Store.open();
    ok(Store.recs.length === 3 && Store.recs.every(r => r.sent), '保存が残っていない');
    // 登録用紙の読み直し：追加した重機は残る。古い用紙は断る
    const reg = Store.regs[0], own = reg.j.filter(m => m.own);
    ok(own.length === 1, '追加した重機の数');
    const r = { v: 1, u: reg.u + 10, p: [1, 2], g: reg.g, s: reg.s, d: reg.d, k: [], f: [{ t: 'sharyo', x: [], a: [] }], j: [['k1', '新しい重機', '', '', -1, [], [], 0]] };
    const a = Core.merge(reg, r), b = Core.merge(a, { ...r, p: [2, 2], j: [['k2', '2枚目の重機', '', '', -1, [], [], 0]] });
    ok(a.j.length === 2 && b.j.length === 3 && b.got.length === 2, '2枚に分かれた用紙');
    ok(Core.merge(reg, { ...r, j: [['k3', 'ブル', '2', '', -1, [], [own[0].i], 0]] }).j.length === 1, 'まとめた重機が二重になる');
    let old = false;
    try { Core.merge(reg, { ...r, u: reg.u - 1 }); } catch (e) { old = true; }
    ok(old, '古い用紙を受け付けた');
  } catch (e) { ng.push(e.message); }
  await fetch('/r', { method: 'POST', body: JSON.stringify({ data, ng, errs: window.errs, ...shots }) });
})();
