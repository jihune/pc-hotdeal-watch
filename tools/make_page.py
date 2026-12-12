# 요약 페이지(GitHub Pages) 만들기: data/·state/ 파일을 읽어 site/index.html 한 장을 만들어요. 매 수집 뒤 Actions에서 실행해요.
# 탭: 핫딜(DB deals.json + 정기 수집 새 딜, 최신순) | 수집 글 | 직접 확인 | 기준가 | 회차 기록
# 스타일 tools/page.css, 화면 스크립트 tools/page.js. 사용: python3 tools/make_page.py [저장소 폴더]  (Claude 토큰 안 씀)
# 2026-12-12: '판매중' 표시 없앰(커뮤니티 품절 표시는 믿기 어려움), 기본 정렬 최신 글순, 점수 색 80·75·70선, 핫딜 탭은 피드형 목록(시안 B), 세부는 펼칠 때만.
import json, os, re, sys, html, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(HERE)
ST, DATA = os.path.join(REPO, 'state'), os.path.join(REPO, 'data')
KST = dt.timezone(dt.timedelta(hours=9)); NOW = dt.datetime.now(KST)
def jl(p, d):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return d
def tx(p):
    try: return open(p, encoding='utf-8').read()
    except Exception: return ''
E = lambda s: html.escape(str(s if s is not None else ''))
SRC = {'arca.live': '아카', 'quasarzone': '퀘이사존', 'fmkorea': '펨코', 'coolenjoy': '쿨엔조이', 'ppomppu': '뽐뿌', 'ruliweb': '루리웹', 'zod.kr': '조드', 'hotgusa': '핫구사', 'etoland': '이토랜드', 'dealbada': '딜바다', 'jirum-alarm': '지름알림'}
def site(u):
    for k, v in SRC.items():
        if k in str(u): return v
    return '링크'
def A(u):
    u = str(u or '')
    return f'<a href="{E(u)}" target="_blank" rel="noopener">{site(u)}</a>' if re.match(r'https?://', u) else '-'
def sc(s):   # 점수 숫자를 점수대 색으로(80·75·70선)
    if s in (None, ''): return '<span class="muted">-</span>'
    s = float(s); c = 's80' if s >= 80 else 's75' if s >= 75 else 's70' if s >= 70 else 's0'
    return f'<span class="sc {c}">{s:.1f}</span>'
num = lambda v, f='{:.1f}': f.format(float(v)) if v not in (None, '') else '-'
d16 = lambda s: E(str(s or '')[5:16].replace('T', ' '))   # 월-일 시:분
def norm(u):   # 같은 글 판단: 사이트 + 글 번호
    u = str(u or ''); n = re.findall(r'\d{5,}', u)
    return (site(u), n[-1]) if n else (site(u), u)
JS = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

recent = jl(os.path.join(ST, 'recent.json'), [])
manual = jl(os.path.join(ST, 'manual_check.json'), [])
reviewed = jl(os.path.join(ST, 'reviewed.json'), [])
last = tx(os.path.join(ST, 'last_run.txt')).strip()
blocks = jl(os.path.join(ST, 'blocks.json'), {})   # check.py가 적는 접속 차단 중인 출처(2026-12-04)
blk_items = [f'<li>{E(h)} 접속이 {d16(b.get("since"))}부터 막혀 있어요({E(b.get("last", ""))}). 3시간마다 한 번만 다시 시험해요.' + (' 그동안 아카·펨코·퀘존·쿨엔·조드 새 글은 자동으로 못 모아요(뽐뿌·루리웹만 수집).' if h == 'hotgusa.com' else '') + '</li>' for h, b in blocks.items()]
blk_html = (f'<details class="warn"><summary>자동 수집이 {len(blk_items)}곳에서 막혀 있어요</summary><ul>' + ''.join(blk_items) + '</ul></details>') if blk_items else ''
if 'STATUS CRASH' in last:   # check.py가 중간에 멈춘 실행(2026-12-12 추가)
    blk_html = f'<p class="stale">마지막 수집({E(last[:16])})이 스크립트 오류로 중간에 멈췄어요. 회차 요약·알림이 빠질 수 있어요(오류 알림 메일은 하루 한 번).</p>' + blk_html
rec = tx(os.path.join(ST, 'record.md'))
R = jl(os.path.join(DATA, 'verified_m.json'), [])
deals = jl(os.path.join(DATA, 'deals.json'), [])
rk = tx(os.path.join(DATA, 'ranking.html'))
css = tx(os.path.join(HERE, 'page.css'))
js = tx(os.path.join(HERE, 'page.js'))
wk = (NOW - dt.timedelta(days=7)).isoformat(timespec='minutes')

# 1. 전체 순위: DB(deals.json) + 정기 수집 새 딜(DB에 아직 없는 글). 본문 확인 결과(reviewed.json)가 있으면 제목 기준 점수 대신 그걸 써요.
GN = {'5060TI': '5060 Ti 8GB', '5060TI16': '5060 Ti 16GB', '9060XT': '9060 XT 16GB', '9060XT8': '9060 XT 8GB', '9070GRE': '9070 GRE', '9070': '9070', '9070XT': '9070 XT',
      '5070': '5070', '5070TI': '5070 Ti', '5080': '5080', '4070': '4070', '4070SUPER': '4070 SUPER', '4070TI': '4070 Ti', '7700XT': '7700 XT'}
indb = {norm(d['l']) for d in deals}
add = {}
for r in recent:
    if r.get('kind') != 'row' or norm(r['link']) in indb: continue
    at = (r.get('at') or r.get('got') or '')[:16].replace('T', ' ')
    add[norm(r['link'])] = dict(s=r.get('score'), v4=None, d=at[:10], t=at, shop='', cpu=r.get('cpu') or (r.get('cfg') or '').split('+')[0],
                                gpu=GN.get(r.get('gpu'), r.get('gpu') or ''), ram='DDR4' if r.get('ram') == 'D4' or 'DDR4' in (r.get('cfg') or '') else 'DDR5',
                                p=r.get('price'), b=r.get('base', ''), c='제목 기준(정기 수집)', st='new', l=r['link'], src=site(r['link']), n=False, g=True, pi=r.get('pi'),
                                pt=r.get('title', ''), cm='')
for r in reviewed:
    if norm(r.get('link')) in indb: continue
    a = add.get(norm(r.get('link')), {})
    cfg = r.get('cfg') or ''
    ck = str(r.get('checked', ''))[:16].replace('T', ' ')
    add[norm(r.get('link'))] = dict(a, s=r.get('score'), v4=None, d=a.get('d') or ck[:10], t=a.get('t') or ck, shop=r.get('shop', a.get('shop', '')),
                                    cpu=r.get('cpu') or a.get('cpu') or cfg.split('+')[0], gpu=GN.get(r.get('gpu'), r.get('gpu')) or a.get('gpu') or (cfg.split('+')[1].split()[0] if '+' in cfg else ''),
                                    ram={'D4': 'DDR4', 'D5': 'DDR5'}.get(r.get('ram'), r.get('ram')) or a.get('ram') or ('DDR4' if 'DDR4' in cfg else 'DDR5'), p=r.get('price'), b=r.get('note', ''), c='Gemini 검토(정기 수집)' if r.get('by') == 'Gemini' else '본문 확인(정기 수집)',
                                    st='new', l=r.get('link'), src=site(r.get('link')), n=False, g=True, pi=r.get('pi', a.get('pi')), pt=r.get('parts') or r.get('title', ''), cm=r.get('cmts', ''))
allrows = [d for d in deals] + [v for v in add.values() if v.get('s') is not None]
allrows.sort(key=lambda r: -(r.get('s') or 0))
for i, r in enumerate(allrows, 1):
    r['k'] = i; r.setdefault('t', r.get('d') or '')
    r.pop('v4', None) if r.get('v4') == r.get('s') else None   # v5와 v6이 같으면 펼침 화면에서 안 보여요
allrows.sort(key=lambda r: (r.get('t') or '', r.get('s') or 0), reverse=True)   # 기본: 최신 글순
y1s = (NOW.date() - dt.timedelta(days=365)).isoformat()
# 같은 구성(CPU+GPU+램 종류) 가격 위치: DB 전체에서 몇 번째로 싼지, 최저~최고 범위(가격 위치 막대·배지용). 가격오류 취소·표기 오류 의심은 뺌.
cfgk = lambda r: (r.get('cpu'), r.get('gpu'), r.get('ram'))
grp_all = {}
for r in allrows:
    if r.get('p') and r.get('st') not in ('cancel', 'doubt'): grp_all.setdefault(cfgk(r), []).append(r)
for r in allrows:
    g = grp_all.get(cfgk(r), [])
    if len(g) < 3 or not r.get('p') or r.get('st') in ('cancel', 'doubt'): continue
    ps = sorted(x['p'] for x in g); r['lo'], r['hi'], r['gn'] = ps[0], ps[-1], len(ps)
    r['gr'] = 1 + sum(1 for x in ps if x < r['p'] - 1e-9)
    y = [x['p'] for x in g if (x.get('d') or '') >= y1s]
    if r['gr'] == 1: r['bd'] = '역대 최저'
    elif (r.get('d') or '') >= y1s and len(y) >= 3 and r['p'] <= min(y) + 1e-9: r['bd'] = '12개월 최저'
m = re.search(r'<section>\s*<h2>이 가격이면 산다.*?</section>', rk, re.S)
buyline = m.group(0).replace('<h2>이 가격이면 산다</h2>', '<h2>이 가격이면 산다</h2>').replace('지금 판매중인 상품의', 'DB를 마지막으로 갱신할 때 확인한 상품의') if m else ''
m = re.search(r'<p class="note">누락 글 점검.*?</p>', rk, re.S); rknote = m.group(0) if m else ''

# 2. 새로 수집(60일): 채점 행·모음글·사양 불명 전부
KIND = {'row': '채점', 'multi': '모음글', 'unclear': '사양 불명'}
newrows = [{'g': r.get('got', '')[:16].replace('T', ' '), 's': r.get('score'), 'c': r.get('cfg') or '', 'p': r.get('price'), 'b': r.get('base') or r.get('why') or '',
            'k': KIND.get(r.get('kind'), ''), 't': r.get('title', ''), 'l': r.get('link', ''), 'w': site(r.get('link', ''))} for r in recent]
n7 = sum(1 for r in recent if r.get('got', '') >= wk)

# 3. 직접 확인 필요
mn = sorted(manual, key=lambda m: m.get('added', ''), reverse=True)
mn_html = ''.join(f'<tr><td class="num nw">{d16(m.get("added"))}</td><td class="nw">{E(m.get("why"))}</td><td class="num">{num(m.get("price"))}만</td><td class="num">{sc(m.get("score"))}</td>'
                  f'<td class="title">{E(m.get("title"))}</td><td class="nw">{" · ".join(A(u) for u in [m.get("link")] + list(m.get("dups") or []))}</td></tr>' for m in mn) \
          or '<tr class="empty"><td colspan="6">직접 확인할 글이 없어요.</td></tr>'
# Claude 확인 대기(Gemini 1차 70점+·판단 어려움, Claude가 결과를 남기면 빠짐)와 기준표에 없는 부품(data/parts_rules.json에 넣으면 다음부터 정식 점수)
cw = jl(os.path.join(ST, 'claude_wait.json'), [])
cw_html = ''.join(f'<tr><td class="num nw">{d16(c.get("sent"))}</td><td class="nw">{E(str(c.get("why", ""))[:80])}</td><td class="num">{num(c.get("price"))}만</td>'
                  f'<td class="title">{E(c.get("title"))}<br><span class="muted">{E(str(c.get("gres", ""))[:200])}</span></td><td class="nw">{A(c.get("link"))}</td></tr>' for c in cw) \
          or '<tr class="empty"><td colspan="5">Claude 확인을 기다리는 글이 없어요.</td></tr>'
up = sorted(jl(os.path.join(ST, 'unknown_parts.json'), []), key=lambda u: u.get('last', ''), reverse=True)
up_html = ''.join(f'<tr><td class="nw">{E(u.get("kind"))}</td><td class="title">{E(u.get("name"))}</td><td class="nw">{E(u.get("how"))}</td><td class="num">{u.get("n", 1)}</td>'
                  f'<td class="num nw">{d16(u.get("last"))}</td><td class="nw">{" · ".join(A(x) for x in (u.get("links") or [])[-3:])}</td></tr>' for u in up[:100]) \
          or '<tr class="empty"><td colspan="6">기준표에 없는 부품이 아직 없어요.</td></tr>'
iw = jl(os.path.join(ST, 'index_watch.json'), {})
ic = sorted(iw.get('cand') or [], key=lambda c: c.get('first', ''), reverse=True)
ic_html = ''.join(f'<tr><td class="nw">{E(c.get("kind"))}</td><td class="title">{E(c.get("name"))}</td><td class="nw">{E(c.get("code", ""))}</td><td class="num">{E(c.get("value", ""))}</td>'
                  f'<td class="nw">{E(c.get("why"))}</td><td class="num nw">{d16(c.get("first"))}</td></tr>' for c in ic[:100]) \
          or '<tr class="empty"><td colspan="6">' + ('아직 확인 전이에요.' if not iw.get('last') else '갱신 후보가 없어요.') + '</td></tr>'
iw_note = f"마지막 확인 {d16(iw.get('last'))}" + (f" · 오류: {E(iw.get('error'))}" if iw.get('error') else '')

# 4. 구성별 12개월 최저 체감가(DB)
D_ = lambda s: dt.date.fromisoformat(s)
grp = {}
for r in R:
    if r.get('cancel') or r.get('doubt') or not r.get('date') or r['date'] < y1s: continue
    k = (r['cpu'], r['gpu'], 'DDR4' if str(r.get('ram', '')).startswith('D4') else 'DDR5'); grp.setdefault(k, []).append(r)
lows = sorted(((k, min(v, key=lambda r: r['price']), len(v)) for k, v in grp.items() if len(v) >= 3), key=lambda x: x[1]['price'])
low_html = ''.join(f'<tr><td class="nw">{E(k[0])} + {E(GN.get(k[1], k[1]))} ({k[2]})</td><td class="num">{r["price"]:.1f}만</td><td class="num nw">{E(r["date"])}</td><td>{E(r.get("shop"))}</td><td class="num">{n}</td><td class="nw">{A(r.get("link"))}</td></tr>'
                   for k, r, n in lows)

# 5. 최근 회차 기록
parts = [p for p in re.split(r'\n(?=## )', rec) if p.startswith('## ')][-8:][::-1]
def logfmt(p):
    p = re.sub(r'<!DOCTYPE.*', '(봇 확인 화면)', p)
    head, _, body = p.partition('\n')
    body = re.sub(r'(https?://[^\s<]+)', lambda m: f'<a href="{m.group(1)}" target="_blank" rel="noopener">{site(m.group(1))}</a>', E(body.strip()))
    return f'<details><summary>{E(head[3:])}</summary><pre>{body}</pre></details>'
log_html = ''.join(logfmt(p) for p in parts) or '<p class="muted">기록이 없어요.</p>'
m_last = re.match(r'(\S+ \S+)', last); lastt = m_last.group(1)[5:16] if m_last else '-'
last_iso = (m_last.group(1).replace(' ', 'T') + '+09:00') if m_last else ''

THEME = os.environ.get('PAGE_THEME', '1')   # 2차 시안 미리보기용
PREVIEW = os.environ.get('PAGE_PREVIEW')
pv_html = ('<nav class="pv" aria-label="시안">' + ''.join(f'<a href="{f}"' + (' aria-current="page"' if k == THEME else '') + f'>{t}</a>' for k, f, t in
           [('1', 'index.html', '시안 1 · 카드형(알구몬·폴센트 참고)'), ('2', 't2.html', '시안 2 · 남색 머리 + 요약 지표(지름알림 참고)'), ('3', 't3.html', '시안 3 · 미니멀 + 가격 막대(핫딜시트·토스 참고)')]) + '</nav>') if PREVIEW else ''
chart_html = '' if THEME == '1' else '<figure class="chart"><figcaption>최근 24개월 딜 수 <span>막대 색은 그달 최고 점수대</span></figcaption><div id="chart"></div></figure>'
stats_html = '' if THEME == '3' else '<div class="stats" id="stats"></div>'
BOOT = {'D': allrows, 'N': newrows, 'Y1': y1s, 'last': last_iso, 'lastt': lastt}
page = f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>완본체 핫딜</title>
<meta name="claude:search" content="완본체 게임용 PC 핫딜을 최신 글순으로 보여 주는 표. 점수대별 색, 검색·필터, 행을 누르면 부품과 점수 근거가 펼쳐져요.">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.css">
<style>{css}</style></head><body class="t{THEME}" data-theme-v="{THEME}">
{pv_html}
<div class="wrap">
  <header class="top">
    <div class="ttl">
      <h1>완본체 핫딜</h1>
      <p class="sub">2023년부터 모은 완본체 핫딜을 채점 기준 v6로 매겼어요. 최신 글이 위에 오고, 행을 누르면 부품과 점수 근거가 펼쳐져요.</p>
    </div>
    <p class="upd">마지막 수집 <b>{E(lastt)}</b></p>
    {stats_html}
    {chart_html}
  </header>
  <p id="stale" class="stale" hidden></p>
  {blk_html}
  <nav class="tabs" role="tablist">
    <button data-t="deals">핫딜</button><button data-t="new">수집 글 <b>{n7}</b></button><button data-t="manual">직접 확인 <b>{len(mn) + len(cw)}</b></button><button data-t="low">기준가</button><button data-t="log">회차 기록</button>
  </nav>

  <main class="tab" id="t-deals">
    <div class="bar">
      <input type="search" id="q" placeholder="CPU, GPU, 판매처로 찾기" aria-label="찾기">
      <div class="seg" id="band" role="group" aria-label="점수대">
        <button data-b="" aria-pressed="true">전체 <span></span></button>
        <button data-b="80"><i class="dot s80"></i>80점 이상 <span></span></button>
        <button data-b="75"><i class="dot s75"></i>75점 이상 <span></span></button>
        <button data-b="70"><i class="dot s70"></i>70점 이상 <span></span></button>
      </div>
      <select id="per" aria-label="기간"><option value="">전체 기간</option><option value="12">최근 12개월</option><option value="3">최근 3개월</option></select>
      <select id="src" aria-label="자료"><option value="">모든 자료</option><option value="db">기존 DB</option><option value="g">정기 수집</option></select>
      <select id="sort" aria-label="정렬"><option value="t">최신순</option><option value="s">점수 높은 순</option><option value="p">가격 낮은 순</option></select>
      <button class="link" id="reset" hidden>필터 지우기</button>
      <span class="count" id="count"></span>
    </div>
    <div id="list"></div>
    <button class="more" id="more" hidden>더 보기</button>
    <p class="note">점수 색은 80점 이상(역대급), 75점 이상(바로 알림), 70점 이상, 그 아래로 나눠요. DB 가격은 카드할인·적립·리뷰캐시를 뺀 체감가예요. 정기 수집으로 새로 모은 딜은 본문을 확인하기 전까지 글에 적힌 가격과 제목 기준 대략 점수(부품 미확인 8점 감점)예요.</p>
    {rknote}
  </main>

  <section class="tab" id="t-new" hidden>
    <p class="lede">핫딜시트·핫구사·지름알림 목록과 뽐뿌·루리웹 RSS를 매시간(24시간) 모은 글이에요. 제목에 VRAM이 없는 5060 Ti·9060 XT는 8GB·16GB 중 높은 점수로 보여요. 70점 이상이거나 모음글·사양 불명 글은 아침 7시·정오·저녁 6시 회차에 본문을 확인하고, 75점 이상이면 바로 알려요.</p>
    <div class="bar">
      <input type="search" id="q2" placeholder="CPU, GPU, 제목으로 찾기" aria-label="찾기">
      <select id="kd" aria-label="종류"><option value="">모든 종류</option><option>채점</option><option>모음글</option><option>사양 불명</option></select>
      <select id="per2" aria-label="기간"><option value="7">최근 7일</option><option value="">60일 전체</option></select>
      <span class="count" id="count2"></span>
    </div>
    <div class="tbl"><table id="nw"><thead><tr>
      <th><button class="sb" data-k="g">수집</button></th><th class="r"><button class="sb" data-k="s">점수</button></th><th>구성</th><th class="r"><button class="sb" data-k="p">가격</button></th><th>제목</th><th>종류</th><th>글</th>
    </tr></thead><tbody></tbody></table></div>
    <p class="note">가격은 글에 적힌 가격이에요. 카드할인·적립을 뺀 체감가는 본문을 확인할 때 반영해요.</p>
  </section>

  <section class="tab" id="t-manual" hidden>
    <h2>직접 확인 필요</h2>
    <p class="lede">사이트가 막아서 본문을 자동으로 못 읽은 글이에요. 집 PC의 Claude 데스크톱 앱에서 확인하면 다음 수집 때 목록에서 빠져요.</p>
    <div class="tbl"><table><thead><tr><th>추가</th><th>사유</th><th class="r">가격</th><th class="r">대략 점수</th><th>제목</th><th>글</th></tr></thead><tbody>{mn_html}</tbody></table></div>
    <h2>Claude 확인 대기 <span class="muted">{len(cw)}건</span></h2>
    <p class="lede">Gemini 1차 검토에서 70점 이상이거나 판단이 어려운 글이에요. Claude가 확인하면 빠지고, 못 하면 저녁마다 다시 요청하다 2주 뒤 위 목록으로 옮겨요.</p>
    <div class="tbl"><table><thead><tr><th>보낸 시각</th><th>사유</th><th class="r">가격</th><th>제목과 Gemini 결과</th><th>글</th></tr></thead><tbody>{cw_html}</tbody></table></div>
    <h2>기준표에 없는 부품 <span class="muted">{len(up)}개</span></h2>
    <p class="lede">새 CPU·GPU·칩셋이나 목록에 없는 SSD·파워예요. 임시 점수(추정)로 채점했거나 Claude 확인으로 보냈어요. 저장소 data/parts_rules.json(성능 지수는 data/verify.py)에 넣으면 다음부터 정식 점수로 매겨요.</p>
    <div class="tbl"><table><thead><tr><th>종류</th><th>부품</th><th>처리</th><th class="r">횟수</th><th>마지막</th><th>글</th></tr></thead><tbody>{up_html}</tbody></table></div>
    <h2>성능 지수 갱신 후보 <span class="muted">{len(ic)}개, {iw_note}</span></h2>
    <p class="lede">주 1회 Tom's Hardware GPU(1440p 래스터 fps)·CPU(1080p 게임 점수) 표를 읽어, 새로 올라온 것·값이 바뀐 것·딜에 나왔는데 지수 표에 없는 것을 모아요. 자동 반영은 안 하고, 필요할 때 Claude에게 검토를 요청하면 기존 방식으로 지수를 정해 반영해요.</p>
    <div class="tbl"><table><thead><tr><th>종류</th><th>Tom's 이름</th><th>코드</th><th class="r">Tom's 값</th><th>사유</th><th>처음</th></tr></thead><tbody>{ic_html}</tbody></table></div>
  </section>

  <section class="tab" id="t-low" hidden>
    <h2>구성별 12개월 최저 체감가</h2>
    <p class="lede">DB에 최근 12개월 3건 이상 있는 구성만 보여요. 가격오류 취소·표기 오류 의심 딜은 뺐어요. 새 딜의 '딜 수준'은 이 값과 비교해요.</p>
    <div class="tbl"><table><thead><tr><th>구성</th><th class="r">최저 체감가</th><th>날짜</th><th>판매처</th><th class="r">건수</th><th>글</th></tr></thead><tbody>{low_html}</tbody></table></div>
    {buyline}
  </section>

  <section class="tab" id="t-log" hidden>
    <h2>최근 회차 기록</h2>
    <div class="log">{log_html}</div>
  </section>
  <p class="foot">페이지 갱신 {NOW:%Y-%m-%d %H:%M} KST, DB {len(deals)}건</p>
</div>
<script id="boot" type="application/json">{JS(BOOT)}</script>
<script>{js}</script></body></html>'''

os.makedirs(os.path.join(REPO, 'site'), exist_ok=True)
open(os.path.join(REPO, 'site', 'index.html'), 'w', encoding='utf-8').write(page)
print('페이지 생성:', len(page), '바이트, 순위', len(allrows), '(정기 수집 추가', len(allrows) - len(deals), ') 새 글', len(newrows), '직접 확인', len(mn))
