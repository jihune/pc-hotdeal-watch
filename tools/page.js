// 요약 페이지 화면 스크립트(make_page.py가 index.html 안에 넣어요). 자료는 <script id="boot">의 JSON.
// 시안: L=a 표 + 행 펼치기, b 피드형 목록, c 표 + 오른쪽 상세 패널(좁은 화면에선 a처럼 펼침)
{
  const B = JSON.parse(document.getElementById('boot').textContent);
  const D = B.D, N = B.N, L = B.L, $ = id => document.getElementById(id);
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
    if (t !== 'deals') closePanel();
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
  let bandSel = '', shown = 60, openKey = null;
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

  // 시안 A·C: 표
  function renderTable(list) {
    const tb = el('table', 'deals'), th = el('thead'), hr = el('tr');
    [['', 'ex'], ['날짜', 'dt'], ['점수', 'r'], ['구성', ''], ['체감가', 'r'], ['판매처', 'shop'], ['글', 'lnk']].forEach(([t, c]) => hr.append(el('th', c, t)));
    th.append(hr); tb.append(th);
    const body = el('tbody'); let mo = '';
    const byDate = fs.sort.value === 't';
    const counts = {}; if (byDate) list.forEach(r => { const m = monthOf(r); counts[m] = (counts[m] || 0) + 1; });
    list.slice(0, shown).forEach((r, i) => {
      if (byDate && monthOf(r) !== mo) { mo = monthOf(r); const g = el('tr', 'grp'), c = el('th', null, mo); c.colSpan = 7; c.append(el('span', null, counts[mo] + '건')); g.append(c); body.append(g); }
      const key = r.l + '|' + r.k, tr = el('tr', 'row' + (ST[r.st] ? ' off' : '')), id = 'x' + i;
      const bt = el('button', 'tg'); bt.setAttribute('aria-expanded', 'false'); bt.setAttribute('aria-label', cfg(r) + ' 자세히');
      bt.setAttribute('aria-controls', id);
      const c0 = el('td', 'ex'); c0.append(bt); tr.append(c0);
      tr.append(el('td', 'dt', mmdd(r)));
      const cs = el('td', 'r'); cs.append(scoreEl(r.s)); tr.append(cs);
      const cc = el('td', 'c'); cc.append(cfgCell(r)); tr.append(cc);
      tr.append(el('td', 'r p', won(r.p)));
      tr.append(el('td', 'shop', r.shop || '-'));
      const cl = el('td', 'lnk'), a = el('a', null, r.src || '글'); a.href = r.l; a.target = '_blank'; a.rel = 'noopener'; cl.append(a); tr.append(cl);
      const dr = el('tr', 'det'); dr.id = id; dr.hidden = true; const dc = el('td'); dc.colSpan = 7; dr.append(dc);
      const toggle = () => {
        if (L === 'c' && wide()) { openPanel(r, tr); return; }
        const open = dr.hidden; dr.hidden = !open; bt.setAttribute('aria-expanded', open); tr.classList.toggle('on', open);
        if (open && !dc.firstChild) dc.append(detail(r));
      };
      bt.addEventListener('click', e => { e.stopPropagation(); toggle(); });
      tr.addEventListener('click', e => { if (!e.target.closest('a')) toggle(); });
      body.append(tr, dr);
      if (L === 'c' && openKey === key && wide()) { tr.classList.add('on'); }
    });
    tb.append(body);
    const w = el('div', 'tbl'); w.append(tb); return w;
  }

  // 시안 B: 피드형 목록
  function renderFeed(list) {
    const box = el('div', 'feed'); let mo = '';
    const byDate = fs.sort.value === 't';
    list.slice(0, shown).forEach((r, i) => {
      if (byDate && monthOf(r) !== mo) { mo = monthOf(r); box.append(el('h3', 'fg', mo)); }
      const it = el('article', 'item' + (ST[r.st] ? ' off' : ''));
      const hd = el('button', 'ih'); hd.setAttribute('aria-expanded', 'false'); hd.setAttribute('aria-controls', 'f' + i);
      const s = el('span', 'big ' + band(r.s), r.s == null ? '-' : f1(r.s));
      const mid = el('span', 'im'); mid.append(cfgCell(r));
      const meta = el('span', 'meta'); [mmdd(r), r.shop, r.src].filter(Boolean).forEach(t => meta.append(el('span', null, t))); mid.append(meta);
      const pr = el('span', 'ip', won(r.p));
      hd.append(s, mid, pr);
      const more = el('div', 'ib'); more.id = 'f' + i; more.hidden = true;
      hd.addEventListener('click', () => { const o = more.hidden; more.hidden = !o; hd.setAttribute('aria-expanded', o); it.classList.toggle('on', o); if (o && !more.firstChild) more.append(detail(r)); });
      it.append(hd, more); box.append(it);
    });
    return box;
  }

  // 시안 C: 오른쪽 상세 패널
  const wide = () => matchMedia('(min-width: 1100px)').matches;
  function openPanel(r, tr) {
    const p = $('panel'); p.replaceChildren();
    const h = el('div', 'ph'); const s = el('span', 'big ' + band(r.s), r.s == null ? '-' : f1(r.s));
    const t = el('div'); t.append(el('strong', null, cfg(r)), el('span', 'muted', [r.d, r.shop].filter(Boolean).join('  ')));
    const x = el('button', 'px', '닫기'); x.addEventListener('click', closePanel);
    h.append(s, t, x); p.append(h, el('p', 'pp', '체감가 ' + won(r.p)), detail(r)); p.hidden = false; document.body.classList.add('withpanel');
    document.querySelectorAll('tr.row.on').forEach(e => e.classList.remove('on')); tr.classList.add('on'); openKey = r.l + '|' + r.k;
  }
  function closePanel() { const p = $('panel'); if (!p) return; p.hidden = true; document.body.classList.remove('withpanel'); openKey = null; document.querySelectorAll('tr.row.on').forEach(e => e.classList.remove('on')); }
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closePanel(); });

  function render() {
    const list = rows();
    $('list').replaceChildren(L === 'b' ? renderFeed(list) : renderTable(list));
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
  render(); render2(); show(location.hash.slice(1));
}
