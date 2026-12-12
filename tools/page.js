// 요약 페이지 화면 스크립트(make_page.py가 index.html 안에 넣어요). 자료는 <script id="boot">의 JSON.
// 핫딜 탭은 피드형 목록(2026-12-12 사용자가 시안 B 선택): 한 딜 두 줄, 누르면 세부가 펼쳐져요.
{
  const B = JSON.parse(document.getElementById('boot').textContent);
  const D = B.D, N = B.N, $ = id => document.getElementById(id);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const band = s => s == null ? 's0' : s >= 80 ? 's80' : s >= 75 ? 's75' : s >= 70 ? 's70' : 's0';
  const f1 = v => v == null || v === '' ? null : (+v).toFixed(1);
  const won = v => v == null || v === '' ? '-' : (+v).toFixed(1) + '만';
  const kstNow = () => new Date(Date.now() + 9 * 36e5);
  const daysAgo = n => new Date(kstNow() - n * 864e5).toISOString().slice(0, 10);
  const ST = { cancel: '가격오류 취소', doubt: '표기 오류 의심' };
  const scoreEl = s => { const e = el('span', 'sc ' + band(s), s == null ? '-' : f1(s)); return e; };
  const cfg = r => r.cpu + ' + ' + r.gpu;
  const mmdd = r => (r.t || r.d || '').slice(5, 10).replace('-', '.');

  // 탭
  function show(t) {
    if (!$('t-' + t)) t = 'deals';
    document.querySelectorAll('.tab').forEach(e => { e.hidden = e.id !== 't-' + t; });
    document.querySelectorAll('.tabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.t === t));
  }
  document.querySelectorAll('.tabs button').forEach(b => b.addEventListener('click', () => { history.replaceState(null, '', '#' + b.dataset.t); show(b.dataset.t); }));
  window.addEventListener('hashchange', () => show(location.hash.slice(1)));

  // 펼침 내용(모든 시안 공통)
  function detail(r) {
    const box = el('div', 'kv');
    const add = (k, v, cls) => { if (v == null || v === '') return; const d = el('div', cls); d.append(el('dt', null, k), el('dd', null, v)); box.append(d); };
    add('딜 수준', r.b, 'wide');
    add('판매처', r.shop);
    add('메모리', r.ram);
    add('점수 순위', r.k + '위 / ' + D.length + '건');
    if (r.v4 != null) add('예전 기준(v5)', f1(r.v4) + '점');
    add('성능 지수', f1(r.pi));
    add('부품 확인', r.c);
    if (ST[r.st]) add('상태', ST[r.st]);
    add('부품', r.pt, 'wide');
    add('댓글', r.cm, 'wide');
    const go = el('div', 'wide go'); const a = el('a', null, (r.src || '원 글') + '에서 원 글 열기'); a.href = r.l; a.target = '_blank'; a.rel = 'noopener'; go.append(a); box.append(go);
    return box;
  }
  function cfgCell(r) {
    const c = el('span', 'cfg'); c.append(document.createTextNode(cfg(r)));
    c.append(el('span', 'ram', r.ram === 'DDR4' ? 'DDR4' : ''));
    if (ST[r.st]) c.append(el('span', 'flag', ST[r.st]));
    return c;
  }

  // 필터
  let bandSel = '', shown = 60;
  const fs = { q: $('q'), per: $('per'), src: $('src'), sort: $('sort') };
  function rows() {
    const q = fs.q.value.trim().toLowerCase(), per = fs.per.value, src = fs.src.value;
    const cut = per ? daysAgo(per === '12' ? 365 : 92) : '';
    const out = D.filter(r => {
      if (q && (cfg(r) + ' ' + r.ram + ' ' + (r.shop || '') + ' ' + (r.g ? r.pt : '')).toLowerCase().indexOf(q) < 0) return false;
      if (bandSel && !(r.s >= +bandSel)) return false;
      if (cut && (r.d || '') < cut) return false;
      if (src === 'db' && r.g) return false; if (src === 'g' && !r.g) return false;
      return true;
    });
    const k = fs.sort.value;
    out.sort(k === 't' ? (a, b) => (b.t || '').localeCompare(a.t || '') || (b.s || 0) - (a.s || 0)
      : k === 's' ? (a, b) => (b.s || 0) - (a.s || 0)
      : (a, b) => (a.p == null) - (b.p == null) || a.p - b.p);
    return out;
  }
  const monthOf = r => { const d = r.t || r.d || ''; return d.slice(0, 4) + '년 ' + (+d.slice(5, 7)) + '월'; };

  // 핫딜 목록: 한 딜 두 줄(구성·배지 / 판매처·출처·시각), 오른쪽에 가격과 같은 구성 가격 위치 막대
  const T = document.body.dataset.themeV || '1';
  const SC = { '아카': '#4a5d8a', '펨코': '#2f6fd0', '쿨엔조이': '#23817f', '퀘이사존': '#d9731f', '뽐뿌': '#c2413b', '루리웹': '#2c5cad', '조드': '#6a4cc2', '지마켓 상품': '#1f9a4d', '이토랜드': '#7a6a3a', '지름알림': '#3c9a3c' };
  const vendor = g => /^[6-9]\d{3}/.test(g) ? 'amd' : /^(Arc|B[57]\d0)/.test(g) ? 'intel' : 'nv';
  function tile(r) {
    const v = vendor(r.gpu), t = el('span', 'gt ' + v), m = r.gpu.match(/^(.*?)(?:\s(\d+GB))?$/);
    t.append(el('span', 'gv', v === 'amd' ? 'RADEON' : v === 'intel' ? 'ARC' : 'GEFORCE'), el('b', null, m[1]));
    if (m[2]) t.append(el('span', 'gm', m[2]));
    return t;
  }
  function ago(r) {
    const t = r.t || '';
    if (t.length > 10) { const h = (Date.now() - Date.parse(t.replace(' ', 'T') + ':00+09:00')) / 36e5; if (h >= 0 && h < 48) return h < 1 ? Math.max(1, Math.round(h * 60)) + '분 전' : Math.floor(h) + '시간 전'; }
    return mmdd(r);
  }
  function srcChip(r) {
    const c = el('span', 'src'), i = el('i', null, (r.src || '?').slice(0, 1)); i.style.background = SC[r.src] || '#8a939e'; c.append(i, document.createTextNode(r.src || '링크')); return c;
  }
  function pbar(r) {   // 같은 구성 가격 위치(폴센트·지름알림의 '쌀수록 ← → 비쌀수록' 막대)
    const w = el('span', 'pb');
    if (r.gn == null) { w.append(el('span', 'pbt', '같은 구성 기록 적음')); w.classList.add('none'); return w; }
    const pos = r.hi > r.lo ? (r.p - r.lo) / (r.hi - r.lo) : 0, tr = el('span', 'pbr'), dot = el('i');
    dot.style.left = (pos * 100).toFixed(1) + '%'; tr.append(dot); w.append(tr);
    w.append(el('span', 'pbt', '같은 구성 ' + r.gn + '건 중 ' + (r.gr === 1 ? '가장 쌈' : r.gr >= r.gn ? '가장 비쌈' : r.gr + '번째로 쌈')));
    w.title = '같은 구성 최저 ' + won(r.lo) + ' ~ 최고 ' + won(r.hi);
    return w;
  }
  function renderFeed(list) {
    const box = el('div', 'feed'); let mo = '';
    const byDate = fs.sort.value === 't';
    list.slice(0, shown).forEach((r, i) => {
      if (byDate && monthOf(r) !== mo) { mo = monthOf(r); box.append(el('h3', 'fg', mo)); }
      const it = el('article', 'item ' + band(r.s) + (ST[r.st] ? ' off' : ''));
      const hd = el('button', 'ih'); hd.setAttribute('aria-expanded', 'false'); hd.setAttribute('aria-controls', 'f' + i);
      const s = el('span', 'big ' + band(r.s)); s.append(el('b', null, r.s == null ? '-' : f1(r.s)), el('small', null, '점'));
      const mid = el('span', 'im'), l1 = el('span', 'l1');
      l1.append(el('span', 'cfg', cfg(r)));
      if (r.ram === 'DDR4') l1.append(el('span', 'ram', 'DDR4'));
      if (r.bd) l1.append(el('span', 'bd ' + (r.bd === '역대 최저' ? 'b1' : 'b2'), r.bd));
      if (ST[r.st]) l1.append(el('span', 'flag', ST[r.st]));
      const meta = el('span', 'meta'); if (r.shop) meta.append(el('span', 'shop', r.shop)); meta.append(srcChip(r), el('span', 'when', ago(r)));
      mid.append(l1, meta);
      const right = el('span', 'ir'); right.append(el('span', 'ip', won(r.p)), pbar(r));
      if (T === '1') hd.append(s, tile(r), mid, right); else hd.append(s, mid, right);
      const more = el('div', 'ib'); more.id = 'f' + i; more.hidden = true;
      hd.addEventListener('click', () => { const o = more.hidden; more.hidden = !o; hd.setAttribute('aria-expanded', o); it.classList.toggle('on', o); if (o && !more.firstChild) more.append(detail(r)); });
      it.append(hd, more); box.append(it);
    });
    if (!list.length) box.append(el('p', 'emptyf', '조건에 맞는 딜이 없어요. 필터를 지워 보세요.'));
    return box;
  }

  // 머리 요약 지표
  const st = $('stats');
  if (st) {
    const d7 = daysAgo(7), d30 = daysAgo(30), r7 = D.filter(r => (r.d || '') >= d7), r30 = D.filter(r => (r.d || '') >= d30 && !ST[r.st]);
    const best = r30.reduce((a, r) => (!a || (r.s || 0) > (a.s || 0)) ? r : a, null);
    [['최근 7일 새 딜', r7.length + '건', ''], ['30일 최고 점수', best ? f1(best.s) + '점' : '-', best ? cfg(best) + ', ' + won(best.p) : ''],
     ['역대 80점 이상', D.filter(r => r.s >= 80).length + '건', '전체 ' + D.length + '건 중'], ['마지막 수집', B.lastt, '매시간 모아요']].forEach(([k, v, n]) => {
      const c = el('div', 'stat'); c.append(el('span', 'sk', k), el('b', 'sv' + (k === '30일 최고 점수' && best ? ' ' + band(best.s) : ''), v)); if (n) c.append(el('span', 'sn', n)); st.append(c);
    });
  }

  function render() {
    const list = rows();
    $('list').replaceChildren(renderFeed(list));
    $('count').textContent = list.length + '건';
    const left = list.length - shown; $('more').hidden = left <= 0; $('more').textContent = '더 보기 (' + Math.max(left, 0) + '건 남음)';
    $('reset').hidden = !(fs.q.value || bandSel || fs.per.value || fs.src.value || fs.sort.value !== 't');
  }
  const reset = () => { shown = 60; render(); };
  Object.values(fs).forEach(e => e.addEventListener('input', reset));
  $('band').querySelectorAll('button').forEach(b => {
    const n = b.dataset.b ? D.filter(r => r.s >= +b.dataset.b).length : D.length; b.querySelector('span').textContent = n;
    b.addEventListener('click', () => { bandSel = b.dataset.b; $('band').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); reset(); });
  });
  $('reset').addEventListener('click', () => { fs.q.value = ''; fs.per.value = ''; fs.src.value = ''; fs.sort.value = 't'; bandSel = ''; $('band').querySelectorAll('button').forEach((x, i) => x.setAttribute('aria-pressed', i === 0)); reset(); });
  $('more').addEventListener('click', () => { shown += 100; render(); });

  // 수집 글 탭
  let nK = 'g', nD = -1;
  function render2() {
    const q = $('q2').value.trim().toLowerCase(), kd = $('kd').value, per = $('per2').value;
    const cut = per ? new Date(kstNow() - per * 864e5).toISOString().slice(0, 16).replace('T', ' ') : '';
    const list = N.filter(r => !(q && (r.c + ' ' + r.t).toLowerCase().indexOf(q) < 0) && !(kd && r.k !== kd) && !(cut && r.g < cut));
    list.sort((a, b) => { const x = a[nK], y = b[nK]; if (x == null) return 1; if (y == null) return -1; return (x < y ? -1 : x > y ? 1 : 0) * nD; });
    const f = document.createDocumentFragment();
    list.forEach(r => {
      const tr = el('tr'); tr.append(el('td', 'dt', r.g.slice(5)));
      const s = el('td', 'r'); s.append(scoreEl(r.s)); tr.append(s);
      tr.append(el('td', 'nw', r.c || '-'), el('td', 'r p', won(r.p)));
      const t = el('td', 'title', r.t); if (r.b) t.append(el('div', 'muted small', r.b)); tr.append(t);
      tr.append(el('td', 'nw', r.k));
      const c = el('td', 'nw'), a = el('a', null, r.w); a.href = r.l; a.target = '_blank'; a.rel = 'noopener'; c.append(a); tr.append(c); f.append(tr);
    });
    if (!list.length) { const tr = el('tr', 'empty'), c = el('td', null, '조건에 맞는 글이 없어요.'); c.colSpan = 7; tr.append(c); f.append(tr); }
    $('nw').tBodies[0].replaceChildren(f); $('count2').textContent = list.length + '건 / 60일 ' + N.length + '건';
    document.querySelectorAll('#nw .sb').forEach(b => { b.parentNode.setAttribute('aria-sort', b.dataset.k === nK ? (nD > 0 ? 'ascending' : 'descending') : 'none'); });
  }
  document.querySelectorAll('#nw .sb').forEach(b => b.addEventListener('click', () => { const k = b.dataset.k; if (k === nK) nD = -nD; else { nK = k; nD = k === 'p' ? 1 : -1; } render2(); }));
  ['q2', 'kd', 'per2'].forEach(id => $(id).addEventListener('input', render2));

  // 수집 멈춤 경고
  if (B.last) {
    const h = (Date.now() - Date.parse(B.last)) / 36e5;   // 24시간 수집(2026-12-12부터 새벽 쉼 없음)
    if (h > 2.5) { const e = $('stale'); e.textContent = '수집이 ' + h.toFixed(1) + '시간째 멈춰 있어요(마지막 ' + B.lastt + '). cron-job.org 실행 기록과 GitHub Actions를 확인해 주세요.'; e.hidden = false; }
  }
  // 월별 막대(최근 24개월 딜 수, 색은 그달 최고 점수대). 막대를 누르면 그달로 걸러요.
  const ch = $('chart');
  if (ch) {
    const now = kstNow(), ms = [];
    for (let i = 23; i >= 0; i--) { const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - i, 1)); ms.push(d.toISOString().slice(0, 7)); }
    const agg = {}; D.forEach(r => { const m = (r.t || r.d || '').slice(0, 7); if (!agg[m]) agg[m] = { n: 0, s: 0 }; agg[m].n++; if (!ST[r.st] && r.s > agg[m].s) agg[m].s = r.s; });
    const mx = Math.max(1, ...ms.map(m => (agg[m] || {}).n || 0));
    ms.forEach(m => {
      const a = agg[m] || { n: 0, s: 0 }, c = el('div', 'col'), b = el('span', 'bar ' + (a.n ? band(a.s) : ''));
      b.style.height = (a.n ? Math.max(6, a.n / mx * 100) : 2) + '%';
      c.title = m.replace('-', '년 ') + '월 ' + a.n + '건' + (a.n ? ', 최고 ' + f1(a.s) + '점' : '');
      c.append(b, el('span', 'lb', m.slice(5) === '01' || m === ms[0] ? m.slice(2, 4) + '.' + m.slice(5) : (+m.slice(5)) % 3 === 1 ? m.slice(5) : ''));
      ch.append(c);
    });
  }
  render(); render2(); show(location.hash.slice(1));
}
