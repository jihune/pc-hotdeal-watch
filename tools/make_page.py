# 요약 페이지(GitHub Pages) 만들기: data/·state/ 파일을 읽어 site/index.html 한 장을 만들어요. 매 수집 뒤 Actions에서 실행해요.
# 탭: 전체 순위(DB deals.json + 정기 수집 새 딜 합침) | 새로 수집 | 직접 확인 | 12개월 최저 | 회차 기록
# 스타일은 순위 페이지(ranking.html)와 같은 tools/page.css. 사용: python3 tools/make_page.py [저장소 폴더]  (Claude 토큰 안 씀)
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
def tier(s):
    if s is None or s == '': return '<span class="muted">-</span>'
    s = float(s); t = ('역대급', 't80') if s >= 80 else ('괜찮음', 't70') if s >= 70 else ('패스', 't0')
    return f'<span class="chip {t[1]}">{t[0]}</span>'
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
blk_html = ''.join(f'<p class="stale">{E(h)} 접속이 {d16(b.get("since"))}부터 막혀 있어요({E(b.get("last", ""))}). 3시간마다 한 번만 다시 시험해요.' + (' 그동안 아카·펨코·퀘존·쿨엔·조드 새 글은 자동으로 못 모아요(뽐뿌·루리웹만 수집).' if h == 'hotgusa.com' else '') + '</p>' for h, b in blocks.items())
if 'STATUS CRASH' in last:   # check.py가 중간에 멈춘 실행(2026-12-12 추가)
    blk_html = f'<p class="stale">마지막 수집({E(last[:16])})이 스크립트 오류로 중간에 멈췄어요. 회차 요약·알림이 빠질 수 있어요(오류 알림 메일은 하루 한 번).</p>' + blk_html
rec = tx(os.path.join(ST, 'record.md'))
R = jl(os.path.join(DATA, 'verified_m.json'), [])
deals = jl(os.path.join(DATA, 'deals.json'), [])
rk = tx(os.path.join(DATA, 'ranking.html'))
css = tx(os.path.join(HERE, 'page.css'))
wk = (NOW - dt.timedelta(days=7)).isoformat(timespec='minutes')

# 1. 전체 순위: DB(deals.json) + 정기 수집 새 딜(DB에 아직 없는 글). 본문 확인 결과(reviewed.json)가 있으면 제목 기준 점수 대신 그걸 써요.
GN = {'5060TI': '5060 Ti 8GB', '5060TI16': '5060 Ti 16GB', '9060XT': '9060 XT 16GB', '9060XT8': '9060 XT 8GB', '9070GRE': '9070 GRE', '9070': '9070', '9070XT': '9070 XT',
      '5070': '5070', '5070TI': '5070 Ti', '5080': '5080', '4070': '4070', '4070SUPER': '4070 SUPER', '4070TI': '4070 Ti', '7700XT': '7700 XT'}
indb = {norm(d['l']) for d in deals}
add = {}
for r in recent:
    if r.get('kind') != 'row' or norm(r['link']) in indb: continue
    add[norm(r['link'])] = dict(s=r.get('score'), v4=None, d=r.get('got', '')[:10], shop='', cpu=r.get('cpu') or (r.get('cfg') or '').split('+')[0],
                                gpu=GN.get(r.get('gpu'), r.get('gpu') or ''), ram='DDR4' if r.get('ram') == 'D4' or 'DDR4' in (r.get('cfg') or '') else 'DDR5',
                                p=r.get('price'), b=r.get('base', ''), c='제목 기준(정기 수집)', st='new', l=r['link'], src=site(r['link']), n=False, g=True, pi=r.get('pi'),
                                pt=r.get('title', ''), cm='')
for r in reviewed:
    if norm(r.get('link')) in indb: continue
    a = add.get(norm(r.get('link')), {})
    cfg = r.get('cfg') or ''
    add[norm(r.get('link'))] = dict(a, s=r.get('score'), v4=None, d=str(r.get('checked', ''))[:10], shop=r.get('shop', a.get('shop', '')),
                                    cpu=r.get('cpu') or a.get('cpu') or cfg.split('+')[0], gpu=GN.get(r.get('gpu'), r.get('gpu')) or a.get('gpu') or (cfg.split('+')[1].split()[0] if '+' in cfg else ''),
                                    ram=r.get('ram') or a.get('ram') or ('DDR4' if 'DDR4' in cfg else 'DDR5'), p=r.get('price'), b=r.get('note', ''), c='Gemini 검토(정기 수집)' if r.get('by') == 'Gemini' else '본문 확인(정기 수집)',
                                    st='new', l=r.get('link'), src=site(r.get('link')), n=False, g=True, pi=r.get('pi', a.get('pi')), pt=r.get('parts') or r.get('title', ''), cm=r.get('cmts', ''))
allrows = [d for d in deals] + [v for v in add.values() if v.get('s') is not None]
allrows.sort(key=lambda r: -(r.get('s') or 0))
for i, r in enumerate(allrows, 1): r['k'] = i
m = re.search(r'<section>\s*<h2>이 가격이면 산다.*?</section>', rk, re.S)
buyline = m.group(0).replace('<h2>이 가격이면 산다</h2>', '<h2>이 가격이면 산다 <span class="muted" style="font-size:.8em;font-weight:400">(DB 갱신 때 함께 바뀜)</span></h2>') if m else ''
m = re.search(r'<p class="note">누락 글 점검.*?</p>', rk, re.S); rknote = m.group(0) if m else ''
y1s = (NOW.date() - dt.timedelta(days=365)).isoformat()

# 2. 새로 수집(60일): 채점 행·모음글·사양 불명 전부
KIND = {'row': '채점', 'multi': '모음글', 'unclear': '사양 불명'}
newrows = [{'g': r.get('got', '')[:16].replace('T', ' '), 's': r.get('score'), 'c': r.get('cfg') or '', 'p': r.get('price'), 'b': r.get('base') or r.get('why') or '',
            'k': KIND.get(r.get('kind'), ''), 't': r.get('title', ''), 'l': r.get('link', ''), 'w': site(r.get('link', ''))} for r in recent]
n7 = sum(1 for r in recent if r.get('got', '') >= wk)

# 3. 직접 확인 필요
mn = sorted(manual, key=lambda m: m.get('added', ''), reverse=True)
mn_html = ''.join(f'<tr><td class="num nw">{d16(m.get("added"))}</td><td class="nw">{E(m.get("why"))}</td><td class="num">{num(m.get("price"))}만</td><td class="num">{num(m.get("score"))}</td>'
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

page = f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>완본체 핫딜 순위</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&family=JetBrains+Mono:wght@400;600&display=swap">
<style>{css}</style></head><body>
<div class="wrap">
  <header class="lead">
    <h1>완본체 핫딜 순위</h1>
    <p>2023~2026 완본체 핫딜 DB 전체를 채점 기준 v6으로 매긴 순위에, 매시간 새로 모은 딜을 합친 페이지예요. 80점 이상 역대급, 70~80 괜찮음, 70 미만 패스. DB 가격은 체감가(카드할인·적립·리뷰캐시 차감)이고, 새로 모은 딜은 본문을 확인하기 전까지 글에 적힌 가격과 제목 기준 대략 점수(부품 미확인 8점 감점)예요.</p>
    <p id="stale" class="stale" hidden></p>
    {blk_html}
    <div class="stats" id="stats"></div>
    <nav class="tabs" role="tablist">
      <button data-t="rank">전체 순위</button><button data-t="new">새로 수집 <b>{n7}</b></button><button data-t="manual">직접 확인 <b>{len(mn)}</b></button><button data-t="low">12개월 최저</button><button data-t="log">회차 기록</button>
    </nav>
  </header>

  <div class="tab" id="t-rank">
    <section>
      <h2>지금 판매중인 딜</h2>
      <p class="muted" style="margin-bottom:10px">DB에서 판매중으로 확인된 딜과 최근 7일 새로 모은 딜이에요.</p>
      <div class="tbl"><table id="live"><thead><tr>
        <th>전체 순위</th><th>v6</th><th>등급</th><th>판매처</th><th>구성</th><th>체감가</th><th>딜 수준 근거</th><th>상태</th><th>링크</th>
      </tr></thead><tbody></tbody></table></div>
    </section>
    {buyline}
    <section>
      <h2>전체 순위</h2>
      <div class="controls">
        <input type="search" id="q" placeholder="CPU, GPU, 판매처 검색" aria-label="검색">
        <label>등급 <select id="tier"><option value="">전체</option><option value="80">역대급 80+</option><option value="70">70점 이상</option><option value="lt70">패스(70 미만)</option></select></label>
        <label>상태 <select id="st"><option value="">전체</option><option value="live">지금 판매중</option><option value="new">새로 수집</option><option value="ended">종료</option><option value="cancel">가격오류 취소·표기 오류 의심</option></select></label>
        <label>자료 <select id="src"><option value="">전체</option><option value="db">기존 DB</option><option value="n">누락 점검에서 추가</option><option value="g">정기 수집</option></select></label>
        <label>기간 <select id="per"><option value="">전체</option><option value="12">최근 12개월</option></select></label>
        <span class="count" id="count"></span>
      </div>
      <div class="tbl"><table id="all"><thead><tr>
        <th class="sort" data-k="k">순위</th><th class="sort" data-k="s">v6</th><th>등급</th><th class="sort" data-k="v4">v5</th><th class="sort" data-k="d">날짜</th><th>판매처</th><th>구성</th><th class="sort" data-k="p">체감가</th><th class="sort" data-k="pi">성능지수</th><th>딜 수준 근거</th><th>부품확인</th><th>부품·댓글</th><th>상태</th><th>링크</th>
      </tr></thead><tbody></tbody></table></div>
      {rknote}
      <p class="note">'제목 기준(정기 수집)'은 매시간 수집에서 제목만 보고 매긴 점수예요. 본문을 확인하면 '본문 확인(정기 수집)'으로 바뀌고, DB에 들어가면 기존 DB 행으로 합쳐져요.</p>
    </section>
  </div>

  <div class="tab" id="t-new" hidden>
    <section>
      <h2>새로 수집한 글</h2>
      <p class="muted" style="margin-bottom:10px">핫딜시트·핫구사·지름알림 목록과 뽐뿌·루리웹 RSS를 매시간(24시간) 모은 글이에요. 제목에 VRAM이 없는 5060 Ti·9060 XT는 8GB·16GB 중 높은 점수로 보여요. 70점 이상이거나 모음글·사양 불명 글은 아침 7시·정오·저녁 6시 회차에 본문을 확인하고, 75점 이상이면 바로 알려요.</p>
      <div class="controls">
        <input type="search" id="q2" placeholder="CPU, GPU, 제목 검색" aria-label="검색">
        <label>종류 <select id="kd"><option value="">전체</option><option>채점</option><option>모음글</option><option>사양 불명</option></select></label>
        <label>기간 <select id="per2"><option value="7">최근 7일</option><option value="">60일 전체</option></select></label>
        <span class="count" id="count2"></span>
      </div>
      <div class="tbl"><table id="nw"><thead><tr>
        <th class="sort2" data-k="g">수집</th><th class="sort2" data-k="s">점수</th><th>등급</th><th>구성</th><th class="sort2" data-k="p">가격</th><th>딜 수준 근거</th><th>종류</th><th>제목</th><th>링크</th>
      </tr></thead><tbody></tbody></table></div>
      <p class="note">가격은 글에 적힌 가격이에요. 카드할인·적립을 뺀 체감가는 본문을 확인할 때 반영해요.</p>
    </section>
  </div>

  <div class="tab" id="t-manual" hidden>
    <section>
      <h2>직접 확인 필요</h2>
      <p class="muted" style="margin-bottom:10px">사이트가 막아서 본문을 자동으로 못 읽은 글이에요. 집 PC의 Claude 데스크톱 앱에서 확인하면 다음 수집 때 목록에서 빠져요.</p>
      <div class="tbl"><table><thead><tr><th>추가</th><th>사유</th><th>가격</th><th>대략 점수</th><th>제목</th><th>링크</th></tr></thead><tbody>{mn_html}</tbody></table></div>
    </section>
    <section>
      <h2>Claude 확인 대기 <span class="muted" style="font-size:.8em;font-weight:400">{len(cw)}건</span></h2>
      <p class="muted" style="margin-bottom:10px">Gemini 1차 검토에서 70점 이상이거나 판단이 어려운 글이에요. Claude가 확인하면 빠지고, 못 하면 저녁마다 다시 요청하다 2주 뒤 위 직접 확인 목록으로 옮겨요.</p>
      <div class="tbl"><table><thead><tr><th>보낸 시각</th><th>사유</th><th>가격</th><th>제목 · Gemini 결과</th><th>링크</th></tr></thead><tbody>{cw_html}</tbody></table></div>
    </section>
    <section>
      <h2>기준표에 없는 부품 <span class="muted" style="font-size:.8em;font-weight:400">{len(up)}개</span></h2>
      <p class="muted" style="margin-bottom:10px">새 CPU·GPU·칩셋이나 목록에 없는 SSD·파워예요. 임시 점수(추정)로 채점했거나 Claude 확인으로 보냈어요. 저장소 data/parts_rules.json(성능 지수는 data/verify.py)에 넣으면 다음부터 정식 점수로 매겨요.</p>
      <div class="tbl"><table><thead><tr><th>종류</th><th>부품</th><th>처리</th><th>횟수</th><th>마지막</th><th>글</th></tr></thead><tbody>{up_html}</tbody></table></div>
    </section>
    <section>
      <h2>성능 지수 갱신 후보 <span class="muted" style="font-size:.8em;font-weight:400">{len(ic)}개 · {iw_note}</span></h2>
      <p class="muted" style="margin-bottom:10px">주 1회 Tom's Hardware GPU(1440p 래스터 fps)·CPU(1080p 게임 점수) 표를 읽어, 새로 올라온 것·값이 바뀐 것·딜에 나왔는데 지수 표에 없는 것을 모아요. 자동 반영은 안 하고, 필요할 때 Claude에게 검토를 요청하면 기존 방식(여러 벤치마크·가이드·과거 핫딜 비교)으로 지수를 정해 반영해요.</p>
      <div class="tbl"><table><thead><tr><th>종류</th><th>Tom's 이름</th><th>코드</th><th>Tom's 값</th><th>사유</th><th>처음</th></tr></thead><tbody>{ic_html}</tbody></table></div>
    </section>
  </div>

  <div class="tab" id="t-low" hidden>
    <section>
      <h2>구성별 12개월 최저 체감가</h2>
      <p class="muted" style="margin-bottom:10px">DB에 최근 12개월 3건 이상 있는 구성만 보여요. 가격오류 취소·표기 오류 의심 딜은 뺐어요.</p>
      <div class="tbl"><table><thead><tr><th>구성</th><th>최저 체감가</th><th>날짜</th><th>판매처</th><th>건수</th><th>링크</th></tr></thead><tbody>{low_html}</tbody></table></div>
    </section>
  </div>

  <div class="tab" id="t-log" hidden>
    <section>
      <h2>최근 회차 기록</h2>
      <div class="log">{log_html}</div>
    </section>
  </div>
  <p class="note">마지막 수집 {E(lastt)} · 페이지 갱신 {NOW:%Y-%m-%d %H:%M} KST · DB {len(deals)}건</p>
</div>
<script>
(function(){{
  var D={JS(allrows)}, N={JS(newrows)}, Y1='{y1s}', $=function(id){{return document.getElementById(id)}};
  // 탭
  function show(t){{if(!$('t-'+t))t='rank';document.querySelectorAll('.tab').forEach(function(e){{e.hidden=e.id!=='t-'+t}});
    document.querySelectorAll('.tabs button').forEach(function(b){{b.setAttribute('aria-selected',b.dataset.t===t)}})}}
  document.querySelectorAll('.tabs button').forEach(function(b){{b.addEventListener('click',function(){{history.replaceState(null,'','#'+b.dataset.t);show(b.dataset.t)}})}});
  show(location.hash.slice(1));
  window.addEventListener('hashchange',function(){{show(location.hash.slice(1))}});
  // 공통
  function tier(s){{return s>=80?['역대급','t80']:s>=70?['괜찮음','t70']:['패스','t0']}}
  function stLabel(st){{return st==='live'?['지금 판매중','live']:st==='new'?['새로 수집','live']:st==='cancel'?['가격오류 취소','cancel']:st==='doubt'?['표기 오류 의심','cancel']:st==='open'?['글 기준 판매중','t0']:['종료','t0']}}
  function td(row,text,cls){{var c=document.createElement('td');if(cls)c.className=cls;c.textContent=(text==null||text==='')?'-':text;row.appendChild(c);return c}}
  function chip(row,lab){{var c=document.createElement('td');if(lab){{var s=document.createElement('span');s.className='chip '+lab[1];s.textContent=lab[0];c.appendChild(s)}}else c.textContent='-';row.appendChild(c)}}
  function link(row,u,t){{var c=document.createElement('td');c.className='nw';var a=document.createElement('a');a.href=u;a.target='_blank';a.rel='noopener';a.textContent=t;c.appendChild(a);row.appendChild(c)}}
  function det(row,r){{var c=document.createElement('td');c.className='det';if(r.pt||r.cm){{var d=document.createElement('details');var s=document.createElement('summary');s.textContent='보기';d.appendChild(s);if(r.pt){{var a=document.createElement('div');a.textContent=r.pt;d.appendChild(a)}}if(r.cm){{var b=document.createElement('div');b.className='muted';b.textContent='댓글: '+r.cm;d.appendChild(b)}}c.appendChild(d)}}else{{c.textContent='-'}}row.appendChild(c)}}
  function cfg(r){{return r.cpu+' + '+r.gpu+' ('+r.ram+')'}}
  function f1(v){{return v==null?null:(+v).toFixed(1)}}
  function arrows(sel,k,dir){{document.querySelectorAll(sel).forEach(function(th){{var o=th.querySelector('.ar');if(o)o.remove();if(th.dataset.k===k){{var s=document.createElement('span');s.className='ar';s.textContent=dir>0?'▲':'▼';th.appendChild(s)}}}})}}
  function sorter(sel,get,set,render){{document.querySelectorAll(sel).forEach(function(th){{th.tabIndex=0;
    var go=function(){{var k=th.dataset.k,c=get();if(k===c[0])set(k,-c[1]);else set(k,(k==='k'||k==='p')?1:-1);render()}};
    th.addEventListener('click',go);th.addEventListener('keydown',function(e){{if(e.key==='Enter'||e.key===' '){{e.preventDefault();go()}}}})}})}}
  function cmp(k,dir){{return function(a,b){{var x=a[k],y=b[k];if(x==null)return 1;if(y==null)return -1;return (x<y?-1:x>y?1:0)*dir}}}}
  // 판매중 표
  (function(){{var tb=$('live').tBodies[0],wk=new Date(Date.now()+9*3600e3-7*864e5).toISOString().slice(0,10);
    D.filter(function(r){{return r.st==='live'||(r.st==='new'&&r.d>=wk)}}).sort(cmp('k',1)).forEach(function(r){{
      var tr=document.createElement('tr');td(tr,r.k+'/'+D.length,'num');td(tr,f1(r.s),'num score');chip(tr,tier(r.s));
      td(tr,r.shop,'nw');td(tr,cfg(r),'nw');td(tr,r.p==null?null:f1(r.p)+'만','num');td(tr,r.b,'base');chip(tr,stLabel(r.st));link(tr,r.l,r.src);tb.appendChild(tr)}});
    if(!tb.rows.length){{var tr=document.createElement('tr');tr.className='empty';var e=document.createElement('td');e.colSpan=9;e.textContent='지금 판매중인 딜이 없어요.';tr.appendChild(e);tb.appendChild(tr)}}
  }})();
  // 전체 순위
  var sK='k',sD=1;
  function render(){{
    var q=$('q').value.trim().toLowerCase(),t=$('tier').value,st=$('st').value,src=$('src').value,per=$('per').value;
    var rows=D.filter(function(r){{
      if(q&&(cfg(r)+' '+r.shop+' '+r.d+' '+(r.g?r.pt:'')).toLowerCase().indexOf(q)<0)return false;
      if(t==='80'&&r.s<80)return false;if(t==='70'&&r.s<70)return false;if(t==='lt70'&&r.s>=70)return false;
      if(st==='live'&&r.st!=='live')return false;if(st==='new'&&r.st!=='new')return false;if(st==='cancel'&&r.st!=='cancel'&&r.st!=='doubt')return false;if(st==='ended'&&['live','new','cancel','doubt'].indexOf(r.st)>=0)return false;
      if(src==='db'&&(r.n||r.g))return false;if(src==='n'&&!r.n)return false;if(src==='g'&&!r.g)return false;
      if(per==='12'&&r.d<Y1)return false;return true}});
    rows.sort(cmp(sK,sD));
    var f=document.createDocumentFragment();
    rows.forEach(function(r){{var tr=document.createElement('tr');
      td(tr,r.k,'num');td(tr,f1(r.s),'num score');chip(tr,tier(r.s));td(tr,f1(r.v4),'num');td(tr,r.d,'nw num');td(tr,r.shop);td(tr,cfg(r),'nw');
      td(tr,r.p==null?null:f1(r.p)+'만','num');td(tr,f1(r.pi),'num');td(tr,r.b,'base');td(tr,r.c,'nw');det(tr,r);chip(tr,stLabel(r.st));link(tr,r.l,r.src);f.appendChild(tr)}});
    $('all').tBodies[0].replaceChildren(f);
    $('count').textContent=rows.length+'건 / 전체 '+D.length+'건';arrows('th.sort',sK,sD)}}
  sorter('th.sort',function(){{return [sK,sD]}},function(k,d){{sK=k;sD=d}},render);
  ['q','tier','st','src','per'].forEach(function(id){{$(id).addEventListener('input',render)}});
  render();
  var n80=D.filter(function(r){{return r.s>=80}}).length,n70=D.filter(function(r){{return r.s>=70}}).length,nl=D.filter(function(r){{return r.st==='live'}}).length,ng=D.filter(function(r){{return r.g}}).length;
  (function(){{var L='{last_iso}';if(!L)return;var h=(Date.now()-Date.parse(L))/36e5;var k=new Date(Date.now()+9*36e5).getUTCHours()+new Date(Date.now()+9*36e5).getUTCMinutes()/60;
    var ok=2.5;if(h>ok){{var e=document.getElementById('stale');e.textContent='수집이 '+h.toFixed(1)+'시간째 멈춰 있어요(마지막 {E(lastt)}). cron-job.org 실행 기록과 GitHub Actions를 확인해 주세요.';e.hidden=false}}}})();
  [['전체',D.length+'건'],['80점 이상',n80+'건'],['70점 이상',n70+'건'],['지금 판매중',nl+'건'],['정기 수집 추가',ng+'건'],['마지막 수집','{E(lastt)}']].forEach(function(p){{
    var s=document.createElement('span');s.textContent=p[0]+' ';var b=document.createElement('b');b.textContent=p[1];s.appendChild(b);$('stats').appendChild(s)}});
  // 새로 수집
  var nK='g',nD=-1;
  function render2(){{
    var q=$('q2').value.trim().toLowerCase(),kd=$('kd').value,per=$('per2').value,cut='';
    if(per)cut=new Date(Date.now()+9*3600e3-per*864e5).toISOString().slice(0,16).replace('T',' ');
    var rows=N.filter(function(r){{if(q&&(r.c+' '+r.t).toLowerCase().indexOf(q)<0)return false;if(kd&&r.k!==kd)return false;if(cut&&r.g<cut)return false;return true}});
    rows.sort(cmp(nK,nD));var f=document.createDocumentFragment();
    rows.forEach(function(r){{var tr=document.createElement('tr');
      td(tr,r.g.slice(5),'num nw');td(tr,f1(r.s),'num score');chip(tr,r.s==null?null:tier(r.s));td(tr,r.c,'nw');td(tr,r.p==null?null:f1(r.p)+'만','num');td(tr,r.b,'base');td(tr,r.k,'nw');td(tr,r.t,'title');link(tr,r.l,r.w);f.appendChild(tr)}});
    if(!rows.length){{var tr=document.createElement('tr');tr.className='empty';var e=document.createElement('td');e.colSpan=9;e.textContent='조건에 맞는 글이 없어요.';tr.appendChild(e);f.appendChild(tr)}}
    $('nw').tBodies[0].replaceChildren(f);$('count2').textContent=rows.length+'건 / 60일 '+N.length+'건';arrows('th.sort2',nK,nD)}}
  sorter('th.sort2',function(){{return [nK,nD]}},function(k,d){{nK=k;nD=d}},render2);
  ['q2','kd','per2'].forEach(function(id){{$(id).addEventListener('input',render2)}});
  render2();
}})();
</script></body></html>'''
os.makedirs(os.path.join(REPO, 'site'), exist_ok=True)
open(os.path.join(REPO, 'site', 'index.html'), 'w', encoding='utf-8').write(page)
print('페이지 생성:', len(page), '바이트, 순위', len(allrows), '(정기 수집 추가', len(allrows) - len(deals), ') 새 글', len(newrows), '직접 확인', len(mn))
