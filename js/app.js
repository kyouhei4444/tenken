'use strict';
const $ = id => document.getElementById(id);
const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
const iPhone = /iPhone|iPad/.test(navigator.userAgent);
// 点検表の種類（この順でホーム画面に並ぶ）と、その定義 teigi/<種類>.json
const KINDS = ['sharyo', 'ashiba', 'dodome', 'jiyama', 'wire'];
const TEIGI = {};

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
function msg(text, bad) {
  $('msg').hidden = !text;
  $('msg').textContent = text || '';
  $('msg').className = bad ? 'bad' : '';
}
function ask(text, yes, no = 'やめる', cls = 'main') {
  return new Promise(ok => {
    const d = $('dlg');
    d.returnValue = '';
    d.replaceChildren(h('p', {}, text), btn(yes, () => d.close('y'), cls), btn(no, () => d.close('n')));
    d.onclose = () => ok(d.returnValue === 'y');
    d.showModal();
  });
}
const go = path => { location.hash = path; };
const regOf = key => Store.regs.find(r => r.key === key);
const recsOf = reg => Store.recs.filter(r => r.s.i === reg.s.i && r.d.i === reg.d.i);
const keyPath = reg => reg.key.split('/').map(encodeURIComponent).join('/');
const kindsOf = reg => KINDS.filter(t => reg.f.some(f => f.t === t));       // その現場で使う点検表
const sitePath = (reg, t) => '/site/' + keyPath(reg) + '/' + t;
const kindName = r => TEIGI[r.t] ? TEIGI[r.t].target : '';
const copyOf = o => JSON.parse(JSON.stringify(o));

/* ---- 画面の切り替え ---- */
let leave = null, notice = null;
async function route() {
  if (location.hash.startsWith('#s=')) {
    const url = location.href;
    history.replaceState(null, '', location.pathname + '#/');      // 登録内容を URL に残さない
    await register(url);
  }
  if (leave) { leave(); leave = null; }
  if ($('dlg').open) $('dlg').close('n');
  const [, name = '', ...a] = location.hash.split('/').map(decodeURIComponent);
  const page = { '': home, scan, kind, site, check, machine, history: hist, send }[name] || home;
  $('view').replaceChildren();
  $('title').textContent = '工事点検アプリ';
  $('back').hidden = !name;
  msg(...(notice || ['']));
  notice = null;
  page(...a);
  scrollTo(0, 0);
}
// 戻る：点検・対象の画面 → 現場の画面 → 現場の一覧 → ホーム
$('back').onclick = () => {
  const [, name, s, d, t] = location.hash.split('/');
  if (name === 'kind' || name === 'scan' || !s || !d) return go('/');
  if (name === 'site') return go('/kind/' + t);
  if (name === 'history' || name === 'send') {
    const reg = regOf(decodeURIComponent(s) + '/' + decodeURIComponent(d)), k = reg && kindsOf(reg);
    return go(!k ? '/' : '/site/' + s + '/' + d + '/' + (k.includes(Store.get('kind')) ? Store.get('kind') : k[0]));
  }
  go('/site/' + s + '/' + d + '/' + t);
};

/* ---- ホーム：点検表の種類を選ぶ ---- */
function home() {
  if (!Store.regs.length) {
    add(h('h2', {}, '最初に、現場の登録をします'),
      h('p', {}, '元請から配られた登録用紙の2次元バーコードを読み取ってください。'));
  } else {
    add(h('h2', {}, '点検表を選ぶ'));
    KINDS.filter(t => Store.regs.some(r => kindsOf(r).includes(t))).forEach(t => {
      const sites = Store.regs.filter(r => kindsOf(r).includes(t)), un = Store.recs.filter(x => x.t === t && !x.sent).length;
      add(h('button', { type: 'button', class: 'row', onclick: () => go('/kind/' + t) },
        h('b', {}, TEIGI[t].name), h('span', { class: 'sub' }, sites.length === 1 ? sites[0].s.n : '現場 ' + sites.length + 'か所'),
        un > 0 && h('div', { class: 'ng' }, '未送信 ' + un + '件')));
    });
  }
  add(btn('登録用紙を読み取る', () => go('/scan'), Store.regs.length ? '' : 'main'));
  if (!standalone) {
    add(h('h2', {}, 'ホーム画面に追加してください'),
      h('p', {}, iPhone ? '右下の「…」→「共有」→「ホーム画面に追加」を選びます。「…」がないときは共有ボタンからです。' : '右上のメニューから「ホーム画面に追加」を選びます。'),
      iPhone && h('p', { class: 'ng' }, '追加したら、ホーム画面のアプリを開いて、もう一度登録用紙を読み取ってください。この画面の登録は引き継がれません。'),
      h('p', { class: 'sub' }, '追加すると圏外でも使え、点検結果が消えにくくなります。'));
  }
}

/* ---- 登録用紙の読み取り ---- */
async function register(text) {
  try {
    const r = await Core.decode(text);
    if (r.f.some(f => !TEIGI[f.t])) throw new Error('新しい種類の点検表が入っています。アプリを開き直してください。');
    const reg = Core.merge(regOf(r.s.i + '/' + r.d.i), r);
    await Store.saveReg(reg);
    if (navigator.storage && navigator.storage.persist) navigator.storage.persist();
    const left = reg.total - reg.got.length;
    notice = left > 0
      ? ['登録用紙 ' + reg.total + '枚のうち' + reg.got.length + '枚を読み取りました。残りも読み取ってください。', true]
      : ['登録しました：' + reg.s.n];
    return left > 0 ? 'more' : 'done';
  } catch (e) {
    notice = [e.message, true];
    return 'ng';
  }
}
function scan() {
  $('title').textContent = '登録用紙を読み取る';
  const video = h('video', { playsinline: true, muted: true }), link = h('textarea', { id: 'link' });
  const cam = h('div', {}, video, h('p', {}, '2次元バーコードを画面の中央に映してください。'));
  let media = null, on = true;
  leave = () => { on = false; if (media) media.getTracks().forEach(t => t.stop()); };
  const finish = async text => {
    const r = await register(text);
    if (r === 'done') go('/');
    else { msg(...notice); notice = null; }
    return r;
  };
  add(cam, h('h2', {}, 'リンクで受け取ったとき'), h('label', { for: 'link' }, 'リンクを貼り付ける'), link,
    btn('貼り付けた内容で登録', () => finish(link.value)));
  (async () => {
    try {
      const m = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } }
      });
      if (!on) { m.getTracks().forEach(t => t.stop()); return; }
      media = m;
      video.srcObject = m;
      video.muted = true;
      await video.play();
    } catch (e) {
      if (on) { cam.hidden = true; msg('カメラを開けません。ブラウザの設定でカメラの使用を許可してください。', true); }
      return;
    }
    const cv = document.createElement('canvas'), cx = cv.getContext('2d', { willReadFrequently: true });
    let prev = '';
    while (on) {
      const side = Math.min(video.videoWidth, video.videoHeight);
      if (side) {
        const z = cv.width = cv.height = Math.min(side, 1000);
        cx.drawImage(video, (video.videoWidth - side) / 2, (video.videoHeight - side) / 2, side, side, 0, 0, z, z);
        const hit = jsQR(cx.getImageData(0, 0, z, z).data, z, z, { inversionAttempts: 'dontInvert' });
        if (hit && hit.data && hit.data !== prev) {
          prev = hit.data;
          if (await finish(hit.data) === 'done') return;
        }
      }
      await new Promise(r => setTimeout(r, 100));
    }
  })();
}

/* ---- 点検表の種類：現場を選ぶ ---- */
function kind(t) {
  if (!TEIGI[t]) return go('/');
  Store.set('kind', t);
  $('title').textContent = TEIGI[t].name;
  const last = Store.get('last'), regs = Store.regs.filter(r => kindsOf(r).includes(t));
  if (!regs.length) return go('/');
  add(h('h2', {}, '現場名を選ぶ'));
  [...regs].sort((a, b) => (b.key === last) - (a.key === last)).forEach(r => {
    const un = recsOf(r).filter(x => x.t === t && !x.sent).length;
    add(h('button', { type: 'button', class: 'row', onclick: () => go(sitePath(r, t)) },
      h('b', {}, r.s.n), h('span', { class: 'sub' }, r.d.n), un > 0 && h('div', { class: 'ng' }, '未送信 ' + un + '件')));
  });
}

/* ---- 現場：点検する対象（重機・足場など）を選ぶ ---- */
function site(s, d, t) {
  const reg = regOf(s + '/' + d);
  if (!reg || !kindsOf(reg).includes(t)) return go('/');
  Store.set('last', reg.key);
  Store.set('kind', t);
  $('title').textContent = reg.s.n;
  const D = TEIGI[t], T = D.target, list = reg.j.filter(m => m.t === t);
  const recs = recsOf(reg), today = Core.today(), un = recs.filter(r => !r.sent).length, base = keyPath(reg) + '/' + t;
  add(h('p', { class: 'sub' }, '点検表：' + D.name, h('br'), '元請：' + reg.g.n, h('br'), '業者：' + reg.d.n),
    reg.got.length < reg.total && h('p', { class: 'ng' }, '登録用紙があと' + (reg.total - reg.got.length) + '枚あります。最初の画面の「登録用紙を読み取る」で読み取ってください。'),
    h('h2', {}, T + 'を選ぶ'),
    !list.length && h('p', {}, T + 'がまだありません。下のボタンから追加してください。'));
  list.forEach(m => {
    const done = recs.find(r => r.m.i === m.i && r.date === today);
    add(h('div', { class: 'row' }, h('b', {}, Core.machineName(m)),
      done && h('div', {}, '本日点検済み' + (Core.hasNg(done) ? '（×あり）' : '')),
      m.e && m.e < today && h('div', { class: 'ng' }, '検査有効期限が切れています（' + m.e.replace(/-/g, '/') + '）'),
      h('div', { class: 'two' },
        btn(done ? '今日の点検を見る' : '点検する',
          () => go('/check/' + base + '/' + (done ? 'r/' + done.id : 'm/' + encodeURIComponent(m.i))), done ? '' : 'main'),
        btn(T + 'の情報', () => go('/machine/' + base + '/' + encodeURIComponent(m.i))))));
  });
  add(btn(T + 'を追加', () => go('/machine/' + base + '/new')),
    h('h2', {}, '送信と履歴'),
    btn('元請に送信する' + (un ? '（未送信 ' + un + '件）' : ''), () => go('/send/' + keyPath(reg)), un ? 'main' : ''),
    btn('点検の履歴', () => go('/history/' + keyPath(reg))));
}

/* ---- 点検する対象（重機・足場など）の追加・情報 ---- */
function machine(s, d, t, id) {
  const reg = regOf(s + '/' + d);
  if (!reg || !kindsOf(reg).includes(t)) return go('/');
  const D = TEIGI[t], isNew = id === 'new', T = D.target, found = reg.j.find(x => x.i === id && x.t === t);
  if (!isNew && !found) return go(sitePath(reg, t));
  const m = isNew ? { i: Core.id('p'), n: '', g: '', e: '', k: '', ng: [], al: [], t, own: true } : copyOf(found);
  // 元請が登録した重機は、用紙で空欄だったところだけ入力できる
  const canE = m.own || !m.e || m.e2, canK = m.own || !m.k || m.k2;
  $('title').textContent = T + (isNew ? 'を追加' : 'の情報');
  if (!m.own) add(h('p', { class: 'sub' }, '元請が登録した' + T + 'です。空欄だったところだけ入力できます。'));
  const field = (key, label, open, at = {}) => {
    const e = h('input', { id: 'f-' + key, disabled: !open, maxlength: 40, ...at });
    e.value = m[key];
    add(h('label', { for: 'f-' + key }, label), e);
    return e;
  };
  const n = field('n', D.target_n, m.own);
  const g = D.gouki ? field('g', '号機名（同じ機種が2台以上あるとき。例：1号機）', m.own) : { value: m.g || '', focus() {} };
  const e = D.kigen ? field('e', '検査有効期限', canE, { type: 'date' }) : { value: m.e || '' };
  const k = field('k', D.sekinin, canK, { list: 'kanri' });
  const items = Core.items(reg, D), boxes = {};
  add(h('datalist', { id: 'kanri' }, reg.k.map(x => h('option', { value: x }))),
    h('h2', {}, 'この' + T + 'にない項目'),
    h('p', { class: 'sub' }, D.ng_hint),
    items.map(i => {
      const c = boxes[i.i] = h('input', { type: 'checkbox', disabled: !m.own });
      c.checked = m.ng.includes(i.i);
      return h('label', { class: 'chk' }, c, h('span', { class: 'c' }, i.p ? [i.p, h('br'), h('span', { class: 'sub' }, i.c)] : [h('span', { class: 'sub' }, D.sections[i.k] + '：'), i.c]));
    }),
    btn('保存する', async () => {
      const v = { ...m, n: n.value.trim(), g: g.value.trim(), e: e.value, k: k.value.trim() };
      if (!v.n) { msg(D.target_n.split('（')[0] + 'を入力してください。', true); n.focus(); return; }
      if (m.own && reg.j.some(x => x.i !== v.i && x.t === t && x.n === v.n && x.g === v.g)) {
        msg('同じ名前の' + T + 'があります。' + (D.gouki ? '見分けられるように号機名を入力してください。' : '名前を変えてください。'), true);
        (D.gouki ? g : n).focus();
        return;
      }
      if (m.own) v.ng = items.filter(i => boxes[i.i].checked).map(i => i.i);
      else {
        if (canE) v.e2 = true;
        if (canK) v.k2 = true;
      }
      if (v.ng.length === items.length) { msg('すべての項目が対象外になっています。', true); return; }
      const j = isNew ? [...reg.j, v] : reg.j.map(x => x.i === v.i ? v : x);
      try { await Store.saveReg({ ...reg, j }); }
      catch (x) { msg('保存できませんでした。スマホの空き容量を確かめてください。', true); return; }
      notice = ['保存しました：' + Core.machineName(v)];
      go(sitePath(reg, t));
    }, 'main'));
  if (m.own && !isNew) add(btn('この' + T + 'を一覧から消す', async () => {
    if (!await ask('「' + Core.machineName(m) + '」を一覧から消しますか？ 保存した点検結果は残ります。', '消す', 'やめる', 'del')) return;
    await Store.saveReg({ ...reg, j: reg.j.filter(x => x.i !== m.i) });
    go(sitePath(reg, t));
  }, 'del'));
}

/* ---- 点検 ---- */
function check(s, d, t, how, id) {
  const reg = regOf(s + '/' + d);
  if (!reg || !TEIGI[t]) return go('/');
  const D = TEIGI[t], old = how === 'r' ? Store.recs.find(r => r.id === id && r.t === t) : null, m = reg.j.find(x => x.i === id && x.t === t);
  if (!old && !m) return go(sitePath(reg, t));
  const fresh = old ? copyOf(old) : Core.newRecord(reg, m, D, Store.get('person'));
  // 電話などで中断しても続きから入力できる。新しい点検は、その日の同じ項目のときだけ。
  const dkey = 'draft-' + id, draft = Store.get(dkey);
  const usable = draft && (old ? draft.updated === old.updated
    : draft.opened === Core.today() && JSON.stringify([draft.items, draft.m]) === JSON.stringify([fresh.items, fresh.m]));
  const rec = usable ? draft : fresh;
  rec.opened = rec.opened || Core.today();
  const keep = () => Store.set(dkey, rec);
  $('title').textContent = Core.machineName(rec.m);

  const date = h('input', { id: 'date', type: 'date', max: Core.today() });
  date.value = rec.date;
  date.oninput = () => { rec.date = date.value; keep(); };
  const person = h('input', { id: 'person', maxlength: 20, autocomplete: 'family-name' });
  person.value = rec.person;
  person.oninput = () => { rec.person = person.value; keep(); };
  const law = Object.fromEntries(D.items.map(i => [i.i, i.law]));
  add(h('p', { class: 'sub' }, D.name),
    h('label', { for: 'date' }, '点検日'), date,
    h('label', { for: 'person' }, '点検者（名字のみ）'), person,
    h('p', { class: 'sub' }, D.marks), D.foot && h('p', { class: 'sub' }, '※' + D.foot));

  const els = {};
  Object.entries(D.sections).forEach(([sec, name]) => {
    const list = rec.items.filter(i => String(i.k) === sec);
    if (!list.length) return;
    add(h('h2', {}, name));
    list.forEach(i => {
      const a = rec.res[i.i] = rec.res[i.i] || {};
      const box = els[i.i] = h('div', { class: 'item' }, i.p && h('b', {}, i.p), h('span', { class: 'c' }, i.c),
        law[i.i] && h('span', { class: 'sub law' }, '（' + law[i.i] + '）'));
      add(box);
      if (a.r === '／') { box.append(h('p', { class: 'sub' }, '対象外')); return; }
      const text = (key, label) => {
        const t = h('textarea', { id: key + i.i, maxlength: 200 });
        t.value = a[key] || '';
        t.oninput = () => { a[key] = t.value; keep(); };
        return [h('label', { for: key + i.i }, label), t];
      };
      const more = h('div', {}, text('a', '異常の内容'), text('b', '処置（例：使用を中止し、修理を依頼）'));
      const os = ['○', '×'].map(r => h('button', {
        type: 'button', class: r === '×' ? 'x' : '', 'aria-label': (i.p || i.c.slice(0, 30)) + ' ' + (r === '○' ? '異常なし' : '修理などが必要'),
        onclick: () => { a.r = r; paint(); box.classList.remove('miss'); keep(); }
      }, r));
      const paint = () => {
        os.forEach((b, n) => b.setAttribute('aria-pressed', String(a.r === '○×'[n])));
        more.hidden = a.r !== '×';
      };
      paint();
      box.append(h('div', { class: 'ox' }, os), more);
    });
  });

  const save = btn('点検結果を保存する', async () => {
    Object.values(els).forEach(b => b.classList.remove('miss'));
    rec.person = rec.person.trim().split(/[\s　]+/)[0];
    if (!rec.date || rec.date > Core.today()) { msg('点検日を確かめてください。先の日付は入れられません。', true); date.focus(); return; }
    if (!rec.person) { msg('点検者名を入力してください。', true); person.focus(); return; }
    if (recsOf(reg).some(r => r.id !== rec.id && r.t === rec.t && r.m.i === rec.m.i && r.date === rec.date)) {
      msg(Core.jpDate(rec.date) + 'の点検はもう保存されています。「点検の履歴」から直してください。', true);
      return;
    }
    const miss = Core.missing(rec);
    if (miss.length) {
      miss.forEach(x => els[x.i].classList.add('miss'));
      msg('入力が足りない項目が' + miss.length + '件あります。' + miss[0].why, true);
      els[miss[0].i].scrollIntoView({ block: 'start' });
      return;
    }
    const out = copyOf(rec);
    delete out.opened;
    Object.values(out.res).forEach(a => { if (a.r !== '×') { delete a.a; delete a.b; } });
    out.updated = Math.max(Date.now(), rec.updated + 1);
    out.saved = out.saved || out.updated;
    out.sent = 0;
    save.disabled = true;
    try { await Store.saveRec(out); }
    catch (x) { save.disabled = false; msg('保存できませんでした。スマホの空き容量を確かめてください。', true); return; }
    Store.set(dkey, null);
    Store.set('person', out.person);
    notice = ['スマホに保存しました：' + Core.machineName(out.m) + '　' + Core.jpDate(out.date)];
    go(sitePath(reg, t));
  }, 'main');
  add(save);
  if (!old) return;
  if (old.sent) {
    add(h('p', { class: 'sub' }, 'この点検は送信済みです。直して保存したら、もう一度送信してください。元請のパソコンでは新しいほうに置き換わります。'));
  } else {
    add(btn('この点検を削除', async () => {
      if (!await ask(Core.jpDate(old.date) + '　' + Core.machineName(old.m) + 'の点検を削除しますか？ 元に戻せません。', '削除する', 'やめる', 'del')) return;
      await Store.delRec(old.id);
      Store.set(dkey, null);
      notice = ['削除しました。'];
      go(sitePath(reg, t));
    }, 'del'));
  }
}

/* ---- 履歴 ---- */
const sorted = recs => [...recs].sort((a, b) => b.date.localeCompare(a.date) || b.updated - a.updated);
function hist(s, d) {
  const reg = regOf(s + '/' + d);
  if (!reg) return go('/');
  $('title').textContent = '点検の履歴';
  const recs = sorted(recsOf(reg)), many = kindsOf(reg).length > 1;
  add(!recs.length && h('p', {}, '保存した点検はまだありません。'),
    recs.map(r => h('button', { type: 'button', class: 'row', onclick: () => go('/check/' + keyPath(reg) + '/' + r.t + '/r/' + r.id) },
      h('b', {}, Core.jpDate(r.date) + '　' + (many ? '［' + kindName(r) + '］' : '') + Core.machineName(r.m)),
      h('span', { class: 'sub' }, r.person + '　' + (r.sent ? '送信済み' : '')),
      !r.sent && h('span', { class: 'ng' }, '未送信'), Core.hasNg(r) && h('div', { class: 'ng' }, '×あり'))));
}

/* ---- 送信 ---- */
function send(s, d) {
  const reg = regOf(s + '/' + d);
  if (!reg) return go('/');
  $('title').textContent = '元請に送信する';
  const recs = sorted(recsOf(reg)), sel = new Set(recs.filter(r => !r.sent).map(r => r.id)), many = kindsOf(reg).length > 1;
  if (!recs.length) { add(h('p', {}, '保存した点検はまだありません。')); return; }
  const picked = () => recs.filter(r => sel.has(r.id));
  const file = () => new File([Core.pack(picked(), TEIGI)],
    '点検データ_' + reg.s.n.replace(/[\\/:*?"<>|\s]+/g, '_').slice(0, 40) + '_' + Core.today().replace(/-/g, '') + '.txt', { type: 'text/plain' });
  const mark = async () => {
    const list = picked();
    if (!await ask('メールを送信できましたか？', '送信できた', 'まだ送っていない')) { msg('未送信のままにしました。'); return; }
    const now = Date.now();
    for (const r of list) await Store.saveRec({ ...r, sent: now });
    notice = [list.length + '件を送信済みにしました。'];
    go(sitePath(reg, kindsOf(reg).includes(Store.get('kind')) ? Store.get('kind') : kindsOf(reg)[0]));
  };
  const b1 = btn('', async () => {
    const files = [file()];
    if (!navigator.canShare || !navigator.canShare({ files })) {
      msg('このスマホでは添付の画面を開けません。「ファイルとして保存」を使ってください。', true);
      return;
    }
    try { await navigator.share({ files, ...Core.mail(reg, picked(), TEIGI) }); }
    catch (e) {
      const quit = e.name === 'AbortError';
      msg(quit ? '送信をやめました。' : '送信の画面を開けませんでした。「ファイルとして保存」を使ってください。', !quit);
      return;
    }
    mark();
  }, 'main');
  const b2 = btn('ファイルとして保存（上のボタンで送れないとき）', () => {
    const f = file(), a = h('a', { download: f.name, href: URL.createObjectURL(f) });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 20000);
    mark();
  });
  const paint = () => {
    b1.textContent = 'メールで送信（' + sel.size + '件）';
    b1.disabled = b2.disabled = !sel.size;
  };
  add(h('h2', {}, '1. 宛先をコピー'),
    h('p', {}, reg.g.n, h('br'), reg.g.m || '（メールアドレスの登録がありません。元請に確認してください）'),
    reg.g.m && btn('宛先のメールアドレスをコピー', async () => {
      try { await navigator.clipboard.writeText(reg.g.m); msg('宛先をコピーしました。メールの宛先欄に貼り付けてください。'); }
      catch (e) { msg('コピーできませんでした。上のメールアドレスを長押しして選んでください。', true); }
    }),
    h('h2', {}, '2. 送る点検を選ぶ'),
    recs.slice(0, 200).map(r => {
      const c = h('input', { type: 'checkbox', onchange: () => { if (c.checked) sel.add(r.id); else sel.delete(r.id); paint(); } });
      c.checked = sel.has(r.id);
      return h('label', { class: 'chk' }, c, h('span', {}, Core.jpDate(r.date) + '　' + (many ? '［' + kindName(r) + '］' : '') + Core.machineName(r.m), h('br'),
        h('span', { class: 'sub' }, r.person + (Core.hasNg(r) ? '　×あり' : '') + (r.sent ? '　送信済み' : ''))));
    }),
    h('h2', {}, '3. メールアプリを選んで送信'), b1, b2);
  paint();
}

/* ---- 起動 ---- */
(async () => {
  try {
    await Promise.all(KINDS.map(async t => { TEIGI[t] = await (await fetch('teigi/' + t + '.json')).json(); }));
    await Store.open();
  } catch (e) {
    msg('アプリを開けませんでした。電波のある場所で開き直してください。（' + e.message + '）', true);
    return;
  }
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
  addEventListener('hashchange', route);
  await route();
  window.ready = true;
})();
