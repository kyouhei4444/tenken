'use strict';
/* 登録用紙・点検データの形式。画面には依存しない。
   登録用紙（URL の #s= 以降。JSON → zlib → base64url）
     {v:1, u:版(秒), p:[何枚目,全枚数], g:{n,m}元請, s:{i,n}現場, d:{i,n}下請, k:[管理責任者],
      f:[{t:点検表の種類, x:[削除した標準項目], a:[[番号,区分,箇所,内容]]}],
      j:[[番号,機種・型式,号機名,検査有効期限,管理責任者の位置(-1=なし),[対象外項目],[まとめた旧番号],f の位置]]} */
const Core = {
  id(head) {
    const b = crypto.getRandomValues(new Uint8Array(6));
    return head + Array.from(b, x => (x % 36).toString(36)).join('') + Date.now().toString(36).slice(-4);
  },
  today(d = new Date()) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  },
  jpDate(s) {
    const [y, m, d] = s.split('-').map(Number);
    return m + '月' + d + '日（' + '日月火水木金土'[new Date(y, m - 1, d).getDay()] + '）';
  },

  async decode(text) {
    const m = /#s=([A-Za-z0-9_-]+)/.exec(text);
    if (!m) throw new Error('このアプリの登録用紙ではありません。');
    if (typeof DecompressionStream === 'undefined') throw new Error('スマホのOSが古いため読み取れません。OSを更新してください。');
    let r;
    try {
      const bytes = Uint8Array.from(atob(m[1].replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
      r = JSON.parse(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))).text());
    } catch (e) { throw new Error('登録用紙のデータが壊れています。もう一度読み取ってください。'); }
    const pair = o => o && typeof o.i === 'string' && typeof o.n === 'string';
    if (r.v !== 1) throw new Error('この登録用紙には対応していません。アプリを開き直してください。');
    if (!pair(r.s) || !pair(r.d) || !r.g || !Array.isArray(r.j) || !Array.isArray(r.f) || !Array.isArray(r.k) ||
        !Array.isArray(r.p) || !Number.isFinite(r.u)) throw new Error('登録用紙の形式が違います。');
    return r;
  },

  // 読み取った内容を、今の登録に重ねる。スマホで追加した重機は残す。
  merge(old, r) {
    if (old && r.u < old.u) throw new Error('これは古い登録用紙です。新しい用紙を読み取ってください。');
    const same = !!old && old.u === r.u;      // 同じ版の2枚目以降は、重機を足していく
    const dist = r.j.map(a => ({
      i: a[0], n: a[1], g: a[2], e: a[3], k: r.k[a[4]] || '', ng: a[5].map(String), al: a[6], t: r.f[a[7]].t, own: false
    }));
    const ids = new Set(dist.flatMap(m => [m.i, ...m.al]));
    const named = new Set(dist.filter(m => m.g).map(m => m.n + '/' + m.g));
    const before = old ? old.j : [];
    // 用紙で空欄だった有効期限・管理責任者をスマホで入れていたら引き継ぐ
    dist.forEach(m => {
      const b = before.find(x => x.i === m.i || m.al.includes(x.i));
      if (!b) return;
      if (!m.e && b.e) { m.e = b.e; m.e2 = true; }
      if (!m.k && b.k) { m.k = b.k; m.k2 = true; }
    });
    const rest = before.filter(m => !ids.has(m.i) && (m.own ? !(m.g && named.has(m.n + '/' + m.g)) : same));
    return {
      key: r.s.i + '/' + r.d.i, u: r.u, total: r.p[1], got: [...new Set([...(same ? old.got : []), r.p[0]])],
      g: r.g, s: r.s, d: r.d, k: r.k, j: [...rest.filter(m => !m.own), ...dist, ...rest.filter(m => m.own)],
      f: r.f.map(f => ({ t: f.t, x: f.x.map(String), a: f.a.map(a => ({ i: a[0], k: a[1], p: a[2], c: a[3] })) }))
    };
  },

  // その現場で使う点検項目。同じ区分の中では標準→追加の順。
  items(reg, teigi) {
    const f = reg.f.find(x => x.t === teigi.id) || { x: [], a: [] };
    const all = [...teigi.items.filter(i => !f.x.includes(i.i)).map(({ i, k, p, c }) => ({ i, k, p, c })), ...f.a];
    return Object.keys(teigi.sections).flatMap(k => all.filter(i => String(i.k) === k));
  },

  newRecord(reg, m, teigi, person) {
    const items = this.items(reg, teigi), res = {};
    items.forEach(i => { if (m.ng.includes(i.i)) res[i.i] = { r: '／' }; });
    return {
      id: this.id('r'), t: teigi.id, date: this.today(), saved: 0, updated: 0, sent: 0, person: person || '',
      moto: reg.g.n, s: reg.s, d: reg.d, m: { i: m.i, n: m.n, g: m.g, e: m.e, k: m.k, ng: m.ng, own: m.own }, items, res
    };
  },

  // 足りない入力 [{i, why}]
  missing(rec) {
    return rec.items.flatMap(({ i }) => {
      const a = rec.res[i];
      if (!a || !a.r) return [{ i, why: '○か×を押してください。' }];
      if (a.r === '×' && !(a.a || '').trim()) return [{ i, why: '異常の内容を入力してください。' }];
      if (a.r === '×' && !(a.b || '').trim()) return [{ i, why: '処置を入力してください。' }];
      return [];
    });
  },
  hasNg: rec => Object.values(rec.res).some(a => a.r === '×'),
  machineName: m => m.n + (m.g ? '　' + m.g : ''),

  // 送信する点検データ。標準項目は番号だけ、追加項目は文言も入れる。teigis は種類ごとの定義 {sharyo: …}
  pack(recs, teigis) {
    const std = t => new Set(teigis[t].items.map(i => i.i));
    return JSON.stringify({
      app: 'koji-tenken', v: 1, made: Date.now(),
      r: recs.map(({ sent, ...r }) => { const s = std(r.t); return { ...r, items: r.items.map(i => s.has(i.i) ? { i: i.i } : i) }; })
    }, null, 1);
  },
  mail(reg, recs, teigis) {
    const days = recs.map(r => r.date).sort(), a = days[0], b = days[days.length - 1];
    const md = s => Number(s.slice(5, 7)) + '/' + Number(s.slice(8));
    const kinds = [...new Set(recs.map(r => r.t))], one = kinds.length === 1 && kinds[0] === 'sharyo' ? '始業前点検' : '点検';
    const list = [...recs].sort((x, y) => (x.date + x.t + x.m.n).localeCompare(y.date + y.t + y.m.n))
      .map(r => md(r.date) + '　' + (kinds.length > 1 ? '［' + teigis[r.t].target + '］' : '') + this.machineName(r.m) + '　' +
        (this.hasNg(r) ? '×あり' : '異常なし') + '　' + r.person);
    return {
      title: '【' + one + '】' + reg.s.n + '　' + (a === b ? md(a) : md(a) + '〜' + md(b)),
      text: [reg.g.n + ' 御中', '', one + 'の結果を送ります。', '点検表：' + kinds.map(t => teigis[t].name).join('、'),
        '現場名：' + reg.s.n, '業者名：' + reg.d.n, '',
        ...list, '', '添付ファイルを「工事点検アプリ（パソコン用）」で取り込んでください。'].join('\n')
    };
  }
};
