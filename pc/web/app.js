'use strict';
const $ = id => document.getElementById(id);
let S, T;                         // サーバーの登録内容と、点検表の定義
let tab = 'genba', cur = { s: null, ym: null };

const clean = kids => kids.flat(3).filter(x => x != null && x !== false && x !== '');
function h(tag, at = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(at)) {
    if (k.startsWith('on')) e[k] = v;
    else if (v === true) e.setAttribute(k, '');
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...clean(kids));
  return e;
}
const add = (...kids) => $('view').append(...clean(kids));
const btn = (text, onclick, cls = '') => h('button', { type: 'button', class: 'b ' + cls, onclick }, text);
function msg(text, bad) { $('msg').hidden = !text; $('msg').textContent = text || ''; $('msg').className = bad ? 'bad' : ''; }
async function api(name, body = {}) {
  let r;
  try { r = await fetch('/api/' + name, { method: 'POST', headers: { 'X-Tenken': '1' }, body: JSON.stringify(body) }); }
  catch (e) { throw new Error('アプリが終了しています。もう一度「工事点検アプリ」を開いてください。'); }
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || '処理できませんでした。');
  return j;
}
// 操作して、登録内容を読み直し、画面を描き直す
async function run(name, body, done) {
  try { const r = await api(name, body); await draw(); msg(done); return r; }
  catch (e) { msg(e.message, true); return null; }
}
const field = (label, el) => h('label', { class: 'f' }, label, el);
const input = (v, at = {}) => { const e = h('input', at); e.value = v || ''; return e; };
const select = (opts, v, at = {}) => {
  const e = h('select', at, opts.map(([k, t]) => h('option', { value: k }, t)));
  e.value = v == null ? '' : v;
  return e;
};
// 入力用の小窓。save が失敗したら閉じずに理由を出す
function form(title, parts, save, label = '保存') {
  const d = $('dlg'), err = h('p', { class: 'ng', role: 'alert' });
  d.replaceChildren(h('h2', {}, title), ...clean(parts), err,
    h('div', { class: 'bar' }, save && btn(label, async () => {
      try { await save(); } catch (e) { err.textContent = e.message; return; }
      d.close();
      await draw();
    }, 'main'), btn(save ? 'やめる' : '閉じる', () => d.close())));
  if (!d.open) d.showModal();
}
const confirmDo = (text, label, fn) => form('確認', [h('p', {}, text)], fn, label);
const nameOf = m => m.n + (m.g ? '　' + m.g : '');
const subName = i => S.sub.find(x => x.i === i).n;

/* ---- 現場と配布 ---- */
function genba() {
  add(h('h2', {}, '現場'));
  if (!S.moto.n) add(h('p', { class: 'ng' }, '最初に「元請の設定」で、会社名とメールアドレスを登録してください。'));
  const g = S.genba.find(x => x.i === cur.s);
  add(h('div', { class: 'bar' },
    S.genba.length > 0 && select(S.genba.map(x => [x.i, x.n + (x.off ? '（終了）' : '')]), cur.s,
      { 'aria-label': '現場', onchange: e => { cur.s = e.target.value; msg(''); paint(); } }),
    btn('現場を追加', () => genbaForm({}), S.genba.length ? '' : 'main'),
    g && btn('現場の内容を直す', () => genbaForm(g)),
    g && btn(g.off ? '終了を取り消す' : '現場を終了にする', () => run('end_genba', { i: g.i, off: !g.off }, g.off ? '終了を取り消しました。' : '終了にしました。'))));
  if (!g) return;
  add(h('p', { class: 'sub' }, ['場所：' + (g.basho || '未入力'), '番号：' + (g.bango || '未入力'), '作業所長：' + (g.shocho || '未入力')].join('　／　')));
  komoku(g);
  add(h('h2', {}, '下請業者と登録用紙'),
    h('p', { class: 'sub' }, '下請業者ごとに登録用紙を作って配ります。同じ用紙を何人が読み取ってもかまいません。'),
    h('div', { class: 'bar' }, btn('使い方の説明（図解）を開いて印刷', () => window.open('/guide?s=' + g.i, '_blank')),
      h('span', { class: 'sub' }, '登録用紙と一緒に下請へ渡します。A4・4ページ')));
  S.kumi.filter(k => k.s === g.i).forEach(k => kumi(g, k));
  add(h('div', { class: 'bar' }, btn('下請業者を追加', () => {
    const n = input('', { list: 'subs', maxlength: 60 });
    form('下請業者を追加', [field('会社名', n), h('datalist', { id: 'subs' }, S.sub.map(x => h('option', { value: x.n })))],
      () => api('add_kumi', { s: g.i, n: n.value }), '追加');
    n.focus();
  })));
}
function genbaForm(g) {
  const f = { n: input(g.n), basho: input(g.basho), bango: input(g.bango), shocho: input(g.shocho) };
  form(g.i ? '現場の内容を直す' : '現場を追加', [
    field('現場名（点検表の「作業所名」）', f.n), field('作業所場所', f.basho), field('作業所番号', f.bango), field('作業所長', f.shocho),
    h('p', { class: 'sub' }, '場所・番号・所長は点検表に載ります。後からでも入力できます。')],
  async () => {
    const r = await api('set_genba', { i: g.i, ...Object.fromEntries(Object.entries(f).map(([k, e]) => [k, e.value])) });
    cur.s = r.r;
  });
}
function kumi(g, k) {
  const st = { none: ['登録用紙：未作成', ''], ok: ['登録用紙：最新', ''], old: ['登録内容が変わりました。登録用紙を作り直して配ってください。', 'ng'] }[k.haifu];
  const ms = S.kikai.filter(m => m.s === k.s && m.d === k.d);
  add(h('h3', {}, subName(k.d)), h('p', { class: st[1] || 'sub' }, st[0]),
    h('div', { class: 'bar' },
      btn('登録用紙を作る', () => {
        const open = () => { window.open('/sheet?s=' + k.s + '&d=' + k.d, '_blank'); setTimeout(draw, 1200); };
        if (S.komoku[g.i].sharyo.lock) return open();
        confirmDo('登録用紙を作ると、この現場の点検項目が固定されます。点検項目は今の内容でよろしいですか？', '作る', async () => open());
      }, 'main'),
      btn('重機を追加', () => kikaiForm(k, { ng: [] })),
      btn('管理責任者', () => {
        const t = h('textarea', { rows: 5 });
        t.value = k.k.join('\n');
        form('管理責任者（' + subName(k.d) + '）', [field('氏名（1行に1人）', t)], () => api('set_kanri', { s: k.s, d: k.d, k: t.value.split('\n') }));
      }),
      btn('会社名を直す', () => {
        const n = input(subName(k.d));
        form('会社名を直す', [field('会社名', n), h('p', { class: 'sub' }, 'ほかの現場に登録した同じ会社の名前も変わります。')], () => api('rename_sub', { i: k.d, n: n.value }));
      }),
      !ms.length && k.haifu === 'none' && btn('この現場から外す', () => run('del_kumi', { s: k.s, d: k.d }, '外しました。'), 'del')));
  if (!ms.length) { add(h('p', {}, '重機はまだ登録されていません。下請がスマホで追加することもできます。')); return; }
  const items = itemsOf(g.i);
  add(h('table', {}, h('tr', {}, ['機種・型式', '号機名', '検査有効期限', '管理責任者', '対象外の項目', '登録', ''].map(x => h('th', {}, x))),
    ms.map(m => h('tr', { class: m.off ? 'del' : '' }, h('td', {}, m.n), h('td', {}, m.g), h('td', {}, m.e.replace(/-/g, '/')), h('td', {}, m.k),
      h('td', {}, m.ng.map(i => (items.find(x => x.i === i) || {}).p).filter(Boolean).join('、')),
      h('td', {}, (m.src === 'phone' ? 'スマホで追加' : '元請') + (m.off ? '・使用終了' : '')),
      h('td', {}, h('div', { class: 'bar', style: 'margin:0' }, btn('直す', () => kikaiForm(k, m)),
        ms.length > 1 && btn('ほかの重機にまとめる', () => {
          const to = select(ms.filter(x => x !== m).map(x => [x.i, nameOf(x)]), ms.find(x => x !== m).i);
          form('同じ重機をまとめる', [h('p', {}, '「' + nameOf(m) + '」の点検データを、次の重機にまとめます。元には戻せません。'), field('まとめる先', to)],
            () => api('merge_kikai', { frm: m.i, to: to.value }), 'まとめる');
        })))))));
}
function kikaiForm(k, m) {
  const f = { n: input(m.n, { maxlength: 40 }), g: input(m.g, { maxlength: 40 }), e: input(m.e, { type: 'date' }), k: input(m.k, { list: 'kanri', maxlength: 20 }) };
  const off = h('input', { type: 'checkbox' });
  off.checked = !!m.off;
  const boxes = itemsOf(k.s).map(i => {
    const c = h('input', { type: 'checkbox', value: i.i });
    c.checked = m.ng.includes(i.i);
    return [c, h('div', {}, h('label', { style: 'font-weight:normal' }, c, ' ' + i.p + '：' + i.c))];
  });
  form(m.i ? '重機を直す' : '重機を追加', [
    field('機種・型式（例：バックホウ 0.45m3）', f.n), field('号機名（同じ機種が2台以上あるとき）', f.g), field('検査有効期限', f.e), field('管理責任者', f.k),
    h('datalist', { id: 'kanri' }, k.k.map(x => h('option', { value: x }))),
    h('details', { open: m.ng.length > 0 }, h('summary', {}, 'この重機にない項目（点検表に「／」が入ります）'), boxes.map(b => b[1])),
    m.i && h('p', {}, h('label', {}, off, ' 使用終了（次に配る登録用紙から除きます）')),
    m.i && btn('この重機を削除', () => confirmDo('「' + nameOf(m) + '」を削除しますか？', '削除', () => api('del_kikai', { i: m.i })), 'del')],
  () => api('set_kikai', { i: m.i, s: k.s, d: k.d, n: f.n.value, g: f.g.value, e: f.e.value, k: f.k.value, off: off.checked, ng: boxes.filter(b => b[0].checked).map(b => b[0].value) }));
}

/* ---- 点検項目 ---- */
function itemsOf(s) {
  const k = S.komoku[s].sharyo, all = [...T.items.filter(i => !k.x.includes(i.i)), ...k.a];
  return Object.keys(T.sections).flatMap(q => all.filter(i => String(i.k) === q));
}
function komoku(g) {
  const k = S.komoku[g.i].sharyo, n = itemsOf(g.i).length;
  const put = (x, a, done) => run('set_komoku', { s: g.i, x, a }, done);
  add(h('h2', {}, '点検項目（' + n + '項目）'),
    h('p', { class: k.lock ? '' : 'sub' }, k.lock ? '登録用紙を作ったため、固定しています。' : '登録用紙を配る前に、項目を追加・削除できます（' + S.max + '項目まで）。'));
  const row = (i, std) => {
    const gone = std && k.x.includes(i.i);
    return h('tr', { class: gone ? 'del' : '' }, h('td', {}, T.sections[i.k]), h('td', {}, h('span', { class: 'w' }, i.p)), h('td', {}, h('span', { class: 'w' }, i.c)),
      h('td', {}, std ? '標準' : '追加'),
      !k.lock && h('td', {}, gone ? btn('元に戻す', () => put(k.x.filter(x => x !== i.i), k.a, '元に戻しました。'))
        : btn('削除', () => {
          const go = () => std ? put([...k.x, i.i], k.a, '削除しました。') : put(k.x, k.a.filter(a => a.i !== i.i), '削除しました。');
          if (i.keep) confirmDo(i.keep + 'この項目を削除してよろしいですか？', '削除する', go);
          else go();
        })));
  };
  const list = Object.keys(T.sections).flatMap(q => [...T.items.filter(i => String(i.k) === q).map(i => row(i, true)), ...k.a.filter(i => String(i.k) === q).map(i => row(i, false))]);
  add(h('details', { open: !k.lock }, h('summary', {}, '項目の一覧'),
    h('table', {}, h('tr', {}, ['区分', '点検箇所', '点検内容', '種類', !k.lock && ''].filter(x => x !== false).map(x => h('th', {}, x))), list)),
    h('div', { class: 'bar' }, k.lock
      ? btn('固定を解除して項目を変える', () => confirmDo('配布した後で項目を変えると、すべての下請業者に登録用紙を配り直す必要があります。解除しますか？', '解除する', () => api('unlock_komoku', { s: g.i })))
      : btn('項目を追加', () => {
        const q = select(Object.entries(T.sections), '2'), p = input('', { maxlength: 20 }), c = input('', { maxlength: 50 });
        form('点検項目を追加', [field('区分', q), field('点検箇所（例：バックモニター）', p), field('点検内容（例：映像は鮮明か。）', c)],
          () => api('set_komoku', { s: g.i, x: k.x, a: [...k.a, { k: q.value, p: p.value, c: c.value }] }), '追加');
      })));
}

/* ---- 取り込み ---- */
function torikomi() {
  const pick = h('input', { type: 'file', multiple: true, accept: '.txt,text/plain', hidden: true, onchange: () => load(pick.files) });
  const out = h('div', {});
  const load = async files => {
    const list = [...files];
    if (!list.length) return;
    try {
      const r = await api('import', { files: await Promise.all(list.map(async f => ({ name: f.name, text: await f.text() }))) });
      const sum = k => r.r.reduce((n, x) => n + x[k], 0), bad = r.r.some(x => x.ng.length);
      msg('取り込みました。新しい点検 ' + sum('new') + '件、修正 ' + sum('upd') + '件、取り込み済み ' + sum('same') + '件。' + (bad ? '取り込めなかったデータがあります。' : ''), bad);
      out.replaceChildren(h('h2', {}, '取り込み結果'), h('table', {}, h('tr', {}, ['ファイル', '新しい点検', '修正', '取り込み済み', '内容'].map(x => h('th', {}, x))),
        r.r.map(x => h('tr', {}, h('td', {}, x.name), h('td', {}, String(x.new)), h('td', {}, String(x.upd)), h('td', {}, String(x.same)),
          h('td', {}, x.ng.map(t => h('div', { class: 'ng' }, t)), x.add.map(t => h('div', {}, '重機を登録しました：' + t)))))));
      S = await api('state');
    } catch (e) { msg(e.message, true); }
    pick.value = '';
  };
  const drop = h('div', { id: 'drop' }, h('p', {}, '「点検データ_○○.txt」をここに入れてください（複数まとめて可）'), btn('ファイルを選ぶ', () => pick.click(), 'main'), pick);
  drop.ondragover = e => { e.preventDefault(); drop.className = 'on'; };
  drop.ondragleave = () => { drop.className = ''; };
  drop.ondrop = e => { e.preventDefault(); drop.className = ''; load(e.dataTransfer.files); };
  add(h('h2', {}, '点検データの取り込み'), h('p', {}, 'メールの添付ファイルをパソコンに保存してから、取り込みます。同じファイルを2回取り込んでも、二重にはなりません。'), drop, out);
}

/* ---- 月の点検表 ---- */
async function tsuki() {
  add(h('h2', {}, '月の点検表'));
  if (!S.genba.length) { add(h('p', {}, '現場がまだ登録されていません。')); return; }
  const now = new Date();
  cur.ym = cur.ym || now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0');
  const ym = input(cur.ym, { type: 'month', 'aria-label': '年月', onchange: () => { if (ym.value) { cur.ym = ym.value; msg(''); paint(); } } });
  add(h('div', { class: 'bar' }, select(S.genba.map(x => [x.i, x.n]), cur.s, { 'aria-label': '現場', onchange: e => { cur.s = e.target.value; msg(''); paint(); } }), ym,
    btn('Excelの点検表を作る', async () => {
      try {
        const r = await api('excel', { s: cur.s, ym: cur.ym });
        form('点検表を作りました', [h('p', {}, r.name), h('p', { class: 'sub' }, '保存場所：' + S.out),
          h('div', { class: 'bar' }, btn('Excelで開く', () => api('open', { name: r.name }).catch(e => msg(e.message, true)), 'main'), btn('保存場所を開く', () => api('open').catch(e => msg(e.message, true))))]);
      } catch (e) { msg(e.message, true); }
    }, 'main'), btn('保存場所を開く', () => api('open').catch(e => msg(e.message, true)))));
  let r;
  try { r = await api('month', { s: cur.s, ym: cur.ym }); } catch (e) { msg(e.message, true); return; }
  if (!r.rows.length) { add(h('p', {}, 'この現場には重機の登録がありません。')); return; }
  const days = Array.from({ length: r.last }, (_, i) => i + 1), wd = d => new Date(r.y, r.m - 1, d).getDay();
  const cls = d => ({ 0: 'sun', 6: 'sat' }[wd(d)] || '');
  const clash = r.rows.reduce((n, x) => n + Object.values(x.days).filter(d => d.conflict).length, 0);
  add(clash > 0 && h('p', { class: 'ng' }, '同じ重機・同じ日に点検が2つ以上ある日が' + clash + '日あります。枠の付いた日を押して、載せるほうを選んでください。選ぶまでは新しいほうを載せます。'),
    h('p', { class: 'sub' }, '○ 異常なし　× 異常あり　空欄 点検データなし。押すと内容を確認できます。'),
    h('div', { class: 'wide' }, h('table', { class: 'month' },
      h('tr', {}, h('th', { class: 'name' }, '重機'), days.map(d => h('th', { class: cls(d) }, String(d), h('br'), '日月火水木金土'[wd(d)])), h('th', {}, '日数')),
      r.rows.map(x => h('tr', {}, h('td', { class: 'name' }, nameOf(x.kikai), h('br'), h('span', { class: 'sub' }, subName(x.kikai.d))),
        days.map(d => {
          const a = x.days[d];
          if (!a) return h('td', { class: cls(d) });
          const ng = Object.values(a.use.res).some(v => v.r === '×');
          return h('td', { class: cls(d) }, h('button', { type: 'button', class: (ng ? 'x ' : '') + (a.conflict ? 'c' : ''), 'aria-label': nameOf(x.kikai) + ' ' + d + '日', onclick: () => detail(x, d, a) }, ng ? '×' : '○'));
        }), h('td', {}, String(Object.keys(x.days).length)))))));
}
function detail(x, d, a) {
  form(nameOf(x.kikai) + '　' + cur.ym.replace('-', '年') + '月' + d + '日', a.all.map(r => [
    h('h3', {}, '点検者：' + r.person, a.all.length > 1 && r.id === a.use.id && h('span', { class: 'sub' }, '（点検表に載せる）')),
    h('p', { class: 'sub' }, '保存：' + new Date(r.updated).toLocaleString('ja-JP')),
    h('table', {}, r.items.map(i => h('tr', {}, h('td', {}, r.res[i.i].r), h('td', {}, i.p),
      h('td', {}, i.c, r.res[i.i].r === '×' && h('div', { class: 'ng' }, '異常：' + r.res[i.i].a, h('br'), '処置：' + r.res[i.i].b))))),
    h('div', { class: 'bar' }, a.all.length > 1 && (r.id !== a.use.id || a.conflict) && btn('この点検を点検表に載せる', async () => { if (await run('pick', { id: r.id }, '点検表に載せる点検を選びました。')) $('dlg').close(); }),
      btn('この点検データを削除', () => confirmDo(r.person + 'さんの' + d + '日の点検データを、このパソコンから削除しますか？ 同じファイルを取り込み直すと元に戻ります。', '削除', () => api('del_rec', { id: r.id })), 'del'))]));
}

/* ---- 元請の設定 ---- */
function settei() {
  const n = input(S.moto.n, { maxlength: 60 }), m = input(S.moto.m, { type: 'email', maxlength: 100 });
  add(h('h2', {}, '元請の設定'), h('div', { style: 'max-width:480px' }, field('元請会社名', n), field('点検データを受け取るメールアドレス', m),
    h('p', { class: 'sub' }, '下請のスマホに表示され、送信先になります。'),
    btn('保存', () => run('set_moto', { n: n.value, m: m.value }, '保存しました。'), 'main')),
    h('h2', {}, 'データの保存場所'), h('p', {}, '登録と点検データ：' + S.data, h('br'), '作った点検表：' + S.out),
    h('p', { class: 'sub' }, 'パソコンを替えるときは、この2つのフォルダーを写してください。　版：' + S.ver));
}

/* ---- 全体 ---- */
const TABS = { genba: ['現場と配布', genba], torikomi: ['点検データの取り込み', torikomi], tsuki: ['月の点検表', tsuki], settei: ['元請の設定', settei] };
function paint() {
  $('tabs').replaceChildren(...Object.entries(TABS).map(([k, [name]]) =>
    h('button', { type: 'button', 'aria-current': k === tab && 'page', onclick: () => { tab = k; msg(''); paint(); } }, name)));
  if (!S.genba.some(g => g.i === cur.s)) cur.s = (S.genba.find(g => !g.off) || S.genba[0] || {}).i || null;
  $('view').replaceChildren();
  return TABS[tab][1]();
}
async function draw() { S = await api('state'); T = S.teigi.sharyo; await paint(); }
draw().then(() => { if (!S.moto.n) { tab = 'settei'; paint(); } window.ready = true; }, e => msg(e.message, true));
