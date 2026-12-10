'use strict';
// 実機確認用の試作。登録内容は URL の # 以降（JSON → deflate → base64url）で受け取る。
const $ = id => document.getElementById(id);
const REG = 'tenken-shisaku-reg', LOG = 'tenken-shisaku-log';
const SHURUI = { sharyo: '車両系建設機械 始業前点検' };   // 点検表の種類
const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
const place = standalone ? 'ホーム画面のアプリ' : 'ブラウザ';

function message(text, ng) { $('msg').textContent = text; $('msg').className = ng ? 'msg ng' : 'msg'; }

function log(text) {
  const lines = JSON.parse(localStorage.getItem(LOG) || '[]');
  lines.push(new Date().toLocaleTimeString('ja-JP') + ' [' + place + '] ' + text);
  localStorage.setItem(LOG, JSON.stringify(lines.slice(-30)));
  show();
}

function show() {
  $('where').textContent = '今開いているのは：' + place;
  const r = JSON.parse(localStorage.getItem(REG) || 'null');
  $('reg').textContent = r ? [
    '現場名：' + r.s.n, '元請：' + r.g.n, '送信先：' + r.g.m, '下請：' + r.d.n,
    '重機：' + r.j.length + '台' + r.j.map(x => '\n　・' + x[1]).join(''),
    ...r.f.map(f => '点検表：' + (SHURUI[f.t] || '不明（' + f.t + '）') +
      '\n削除した標準項目：' + (f.x.length ? f.x.join('、') : 'なし') +
      '\n追加した項目：' + f.a.length + '件' + f.a.map(x => '\n　・' + x[1] + '：' + x[2]).join(''))
  ].join('\n') : '（登録なし）';
  $('log').textContent = navigator.userAgent + '\n' + JSON.parse(localStorage.getItem(LOG) || '[]').join('\n');
}

async function decode(text) {
  const m = /#s=([A-Za-z0-9_-]+)/.exec(text);
  if (!m) throw new Error('このアプリの2次元バーコードではありません');
  if (typeof DecompressionStream === 'undefined') throw new Error('この機種は圧縮データに対応していません');
  const b = atob(m[1].replace(/-/g, '+').replace(/_/g, '/'));
  const bytes = Uint8Array.from(b, c => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'));
  let r;
  try { r = JSON.parse(await new Response(stream).text()); }
  catch (e) { throw new Error('データが壊れています。もう一度読み取ってください'); }
  if (r.v !== 1 || !r.s || !r.g || !r.d || !Array.isArray(r.j) || !Array.isArray(r.f) ||
      !r.f.every(f => Array.isArray(f.x) && Array.isArray(f.a))) {
    throw new Error('登録内容の形式が違います');
  }
  return r;
}

async function register(text, how) {
  try {
    const r = await decode(text);
    localStorage.setItem(REG, JSON.stringify(r));
    log('登録できた（' + how + '、重機' + r.j.length + '台・追加項目' + r.f.reduce((n, f) => n + f.a.length, 0) + '件、' + text.length + '文字）');
    message('登録しました：' + r.s.n);
    return true;
  } catch (e) {
    log('登録できない（' + how + '）' + e.message);
    message('登録できませんでした。' + e.message, true);
    return false;
  }
}

let media = null, started = 0;
function stop() {
  if (media) media.getTracks().forEach(t => t.stop());
  media = null;
  $('cam').hidden = true;
}
async function scan() {
  if (media) return;
  try {
    media = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } }
    });
  } catch (e) {
    log('カメラを開けない ' + e.name);
    message('カメラを開けませんでした。カメラの使用を許可してください。', true);
    return;
  }
  $('cam').hidden = false;
  $('video').srcObject = media;
  await $('video').play();
  started = Date.now();
  message('2次元バーコードを画面の中央に映してください');
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  const tick = async () => {
    if (!media) return;
    const v = $('video'), side = Math.min(v.videoWidth, v.videoHeight);
    if (side) {
      const size = canvas.width = canvas.height = Math.min(side, 1000);
      ctx.drawImage(v, (v.videoWidth - side) / 2, (v.videoHeight - side) / 2, side, side, 0, 0, size, size);
      const hit = jsQR(ctx.getImageData(0, 0, size, size).data, size, size, { inversionAttempts: 'dontInvert' });
      if (hit && hit.data) {
        stop();
        await register(hit.data, 'アプリ内の読み取り ' + ((Date.now() - started) / 1000).toFixed(1) + '秒');
        return;
      }
    }
    setTimeout(tick, 100);
  };
  tick();
}

function sampleFile() {
  const data = { 形式: 1, 見本: true, 現場名: '見本第1工事', 重機: 'バックホウ0.45m3 1号機', 点検日: '2026-12-10', 点検者: '見本 太郎', 結果: { 1: '○', 2: '○', 3: '×' } };
  return new File([JSON.stringify(data, null, 1)], '点検データ_見本.txt', { type: 'text/plain' });
}

$('scan').onclick = scan;
$('stop').onclick = () => { stop(); log('読み取りをやめた'); message(''); };
$('paste').onclick = () => register($('link').value.trim(), '貼り付け');
$('share').onclick = async () => {
  const files = [sampleFile()];
  if (!navigator.canShare || !navigator.canShare({ files })) {
    log('添付共有に非対応');
    message('この機種は添付ファイルの共有に対応していません。「ファイルとして保存」を試してください。', true);
    return;
  }
  try {
    await navigator.share({ files, title: '【始業前点検】見本第1工事', text: '点検データを送ります。（見本）' });
    log('共有画面を開けた');
    message('メールに添付ファイルが付いて届いたか確かめてください');
  } catch (e) {
    log('共有を中止または失敗 ' + e.name);
    message('送信をやめたか、失敗しました（' + e.name + '）', true);
  }
};
$('save').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(sampleFile());
  a.download = '点検データ_見本.txt';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  log('ファイル保存を押した');
};
$('copy').onclick = async () => {
  try { await navigator.clipboard.writeText($('log').textContent); message('コピーしました'); }
  catch (e) { message('コピーできませんでした。文字を長押しして選んでください。', true); }
};
$('clear').onclick = () => {
  if (!confirm('登録と確認結果を消しますか？')) return;
  localStorage.removeItem(REG); localStorage.removeItem(LOG); message(''); show();
};

async function fromUrl() {
  if (!location.hash.startsWith('#s=')) return;
  const url = location.href;
  history.replaceState(null, '', location.pathname);   // 個人情報を URL に残さない
  await register(url, 'カメラやリンクから開いた');
}
addEventListener('hashchange', fromUrl);
show();
fromUrl();
