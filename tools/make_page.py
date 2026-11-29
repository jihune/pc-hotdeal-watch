# 요약 페이지(GitHub Pages) 만들기: state/·data/ 파일을 읽어 site/index.html 한 장을 만들어요. 매 수집 뒤 Actions에서 실행해요.
# 스타일은 순위 페이지(ranking.html)와 같은 tools/page.css를 써요. 사용: python3 tools/make_page.py [저장소 폴더]  (Claude 토큰 안 씀)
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
SRC = {'arca.live': '아카', 'quasarzone': '퀘이사존', 'fmkorea': '펨코', 'coolenjoy': '쿨엔조이', 'ppomppu': '뽐뿌', 'ruliweb': '루리웹', 'hotgusa': '핫구사'}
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

recent = jl(os.path.join(ST, 'recent.json'), [])
manual = jl(os.path.join(ST, 'manual_check.json'), [])
reviewed = jl(os.path.join(ST, 'reviewed.json'), [])
last = tx(os.path.join(ST, 'last_run.txt')).strip()
rec = tx(os.path.join(ST, 'record.md'))
R = jl(os.path.join(DATA, 'verified_m.json'), [])
css = tx(os.path.join(HERE, 'page.css'))
wk = (NOW - dt.timedelta(days=7)).isoformat(timespec='minutes')
n7 = sum(1 for r in recent if r.get('got', '') >= wk)
best7 = max([r.get('score') or 0 for r in recent if r.get('got', '') >= wk and r.get('kind') == 'row'] or [0])
m_last = re.match(r'(\S+ \S+)', last); lastt = m_last.group(1)[5:16] if m_last else '-'

# 1. 최근 수집 글(60일) — 자료는 JSON으로 넣고 표는 스크립트가 필터·정렬해서 그려요
KIND = {'row': '채점', 'multi': '모음글', 'unclear': '사양 불명'}
rows = [{'g': r.get('got', '')[:16].replace('T', ' '), 's': r.get('score'), 'c': r.get('cfg') or '', 'p': r.get('price'), 'b': r.get('base') or r.get('why') or '',
         'k': KIND.get(r.get('kind'), ''), 't': r.get('title', ''), 'l': r.get('link', ''), 'w': site(r.get('link', ''))} for r in recent]
data_js = json.dumps(rows, ensure_ascii=False).replace('</', '<\\/')

# 2. Claude 확인 결과
rv = sorted(reviewed, key=lambda r: r.get('checked', ''), reverse=True)[:30]
rv_html = ''.join(f'<tr><td class="num nw">{d16(r.get("checked"))}</td><td class="num score">{num(r.get("score"))}</td><td>{tier(r.get("score"))}</td><td class="nw">{E(r.get("cfg"))}</td>'
                  f'<td class="num">{num(r.get("price"))}만</td><td class="base">{E(r.get("note"))}</td><td class="title">{E(r.get("title"))}</td><td class="nw">{A(r.get("link"))}</td></tr>' for r in rv) \
          or '<tr class="empty"><td colspan="8">아직 본문까지 확인한 새 글이 없어요.</td></tr>'

# 3. 직접 확인 필요
mn = sorted(manual, key=lambda m: m.get('added', ''), reverse=True)
mn_html = ''.join(f'<tr><td class="num nw">{d16(m.get("added"))}</td><td class="nw">{E(m.get("why"))}</td><td class="num">{num(m.get("price"))}만</td><td class="num">{num(m.get("score"))}</td>'
                  f'<td class="title">{E(m.get("title"))}</td><td class="nw">{A(m.get("link"))}</td></tr>' for m in mn) \
          or '<tr class="empty"><td colspan="6">직접 확인할 글이 없어요.</td></tr>'

# 4. 구성별 12개월 최저 체감가(DB)
D = lambda s: dt.date.fromisoformat(s)
y1 = NOW.date() - dt.timedelta(days=365)
grp = {}
for r in R:
    if r.get('cancel') or r.get('doubt') or not r.get('date') or D(r['date']) < y1: continue
    k = (r['cpu'], r['gpu'], 'DDR4' if str(r.get('ram', '')).startswith('D4') else 'DDR5'); grp.setdefault(k, []).append(r)
lows = sorted(((k, min(v, key=lambda r: r['price']), len(v)) for k, v in grp.items() if len(v) >= 3), key=lambda x: x[1]['price'])
low_html = ''.join(f'<tr><td class="nw">{E(k[0])} + {E(k[1])} ({k[2]})</td><td class="num">{r["price"]:.1f}만</td><td class="num nw">{E(r["date"])}</td><td>{E(r.get("shop"))}</td><td class="num">{n}</td><td class="nw">{A(r.get("link"))}</td></tr>'
                   for k, r, n in lows)

# 5. 최근 회차 기록
parts = [p for p in re.split(r'\n(?=## )', rec) if p.startswith('## ')][-6:][::-1]
def logfmt(p):
    p = re.sub(r'<!DOCTYPE.*', '(봇 확인 화면)', p)
    head, _, body = p.partition('\n')
    body = re.sub(r'(https?://[^\s<]+)', lambda m: f'<a href="{m.group(1)}" target="_blank" rel="noopener">{site(m.group(1))}</a>', E(body.strip()))
    return f'<details><summary>{E(head[3:])}</summary><pre>{body}</pre></details>'
log_html = ''.join(logfmt(p) for p in parts) or '<p class="muted">기록이 없어요.</p>'

page = f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>완본체 핫딜 수집 현황</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&family=JetBrains+Mono:wght@400;600&display=swap">
<style>{css}</style></head><body>
<div class="wrap">
  <header class="lead">
    <h1>완본체 핫딜 수집 현황</h1>
    <p>핫구사 조립PC 목록·키워드 검색과 뽐뿌·루리웹을 매시간 모아, 채점 기준 v6으로 제목만 보고 대략 점수를 매긴 목록이에요. 부품을 아직 못 봐서 8점을 미리 뺐어요. 70점 이상이거나 모음글·사양 불명 글은 낮·저녁에 본문을 확인하고, 75점 이상이면 바로 알려요.</p>
    <div class="stats"><span>마지막 수집 <b>{E(lastt)}</b></span><span>최근 7일 새 글 <b>{n7}건</b></span><span>최근 7일 최고 <b>{best7:.1f}점</b></span><span>직접 확인 <b>{len(mn)}건</b></span><span>본문 확인 <b>{len(reviewed)}건</b></span></div>
  </header>

  <section>
    <h2>최근 수집 글</h2>
    <div class="controls">
      <input type="search" id="q" placeholder="CPU, GPU, 제목 검색" aria-label="검색">
      <label>종류 <select id="kd"><option value="">전체</option><option>채점</option><option>모음글</option><option>사양 불명</option></select></label>
      <label>기간 <select id="per"><option value="7">최근 7일</option><option value="">60일 전체</option></select></label>
      <span class="count" id="count"></span>
    </div>
    <div class="tbl"><table id="all"><thead><tr>
      <th class="sort" data-k="g">수집</th><th class="sort" data-k="s">점수</th><th>등급</th><th>구성</th><th class="sort" data-k="p">가격</th><th>딜 수준 근거</th><th>종류</th><th>제목</th><th>링크</th>
    </tr></thead><tbody></tbody></table></div>
    <p class="note">가격은 글에 적힌 가격이에요. 카드할인·적립을 뺀 체감가는 본문을 확인할 때 반영해요. 12개월 최저 비교는 아래 표와 같은 DB 기준이에요.</p>
  </section>

  <section>
    <h2>본문 확인 결과</h2>
    <div class="tbl"><table><thead><tr><th>확인</th><th>점수</th><th>등급</th><th>구성</th><th>체감가</th><th>메모</th><th>제목</th><th>링크</th></tr></thead><tbody>{rv_html}</tbody></table></div>
  </section>

  <section id="manual">
    <h2>직접 확인 필요</h2>
    <p class="muted" style="margin-bottom:10px">사이트가 막아서 본문을 자동으로 못 읽은 글이에요. 집 PC의 Claude 데스크톱 앱에서 확인하면 다음 수집 때 목록에서 빠져요.</p>
    <div class="tbl"><table><thead><tr><th>추가</th><th>사유</th><th>가격</th><th>대략 점수</th><th>제목</th><th>링크</th></tr></thead><tbody>{mn_html}</tbody></table></div>
  </section>

  <section>
    <h2>구성별 12개월 최저 체감가</h2>
    <p class="muted" style="margin-bottom:10px">DB에 최근 12개월 3건 이상 있는 구성만 보여요. 가격오류 취소·표기 오류 의심 딜은 뺐어요.</p>
    <div class="tbl"><table><thead><tr><th>구성</th><th>최저 체감가</th><th>날짜</th><th>판매처</th><th>건수</th><th>링크</th></tr></thead><tbody>{low_html}</tbody></table></div>
  </section>

  <section>
    <h2>최근 회차 기록</h2>
    <div class="log">{log_html}</div>
    <p class="note">페이지 갱신 {NOW:%Y-%m-%d %H:%M} KST</p>
  </section>
</div>
<script>
(function(){{
  var D={data_js}, sortK='g', sortDir=-1, $=function(id){{return document.getElementById(id)}};
  function tier(s){{return s>=80?['역대급','t80']:s>=70?['괜찮음','t70']:['패스','t0']}}
  function td(tr,t,c){{var e=document.createElement('td');if(c)e.className=c;e.textContent=(t==null||t==='')?'-':t;tr.appendChild(e);return e}}
  function render(){{
    var q=$('q').value.trim().toLowerCase(), kd=$('kd').value, per=$('per').value, cut='';
    if(per){{var d=new Date(Date.now()+9*3600e3-per*864e5);cut=d.toISOString().slice(0,16).replace('T',' ')}}
    var rows=D.filter(function(r){{
      if(q&&(r.c+' '+r.t).toLowerCase().indexOf(q)<0)return false;
      if(kd&&r.k!==kd)return false; if(cut&&r.g<cut)return false; return true}});
    rows.sort(function(a,b){{var x=a[sortK],y=b[sortK];if(x==null)return 1;if(y==null)return -1;return (x<y?-1:x>y?1:0)*sortDir}});
    var f=document.createDocumentFragment();
    rows.forEach(function(r){{
      var tr=document.createElement('tr');
      td(tr,r.g.slice(5),'num nw');td(tr,r.s==null?null:r.s.toFixed(1),'num score');
      var c=document.createElement('td');if(r.s!=null){{var t=tier(r.s),s=document.createElement('span');s.className='chip '+t[1];s.textContent=t[0];c.appendChild(s)}}else c.textContent='-';tr.appendChild(c);
      td(tr,r.c,'nw');td(tr,r.p==null?null:r.p.toFixed(1)+'만','num');td(tr,r.b,'base');td(tr,r.k,'nw');td(tr,r.t,'title');
      var l=document.createElement('td');l.className='nw';var a=document.createElement('a');a.href=r.l;a.target='_blank';a.rel='noopener';a.textContent=r.w;l.appendChild(a);tr.appendChild(l);
      f.appendChild(tr)}});
    if(!rows.length){{var tr=document.createElement('tr');tr.className='empty';var e=document.createElement('td');e.colSpan=9;e.textContent='조건에 맞는 글이 없어요.';tr.appendChild(e);f.appendChild(tr)}}
    $('all').tBodies[0].replaceChildren(f);
    $('count').textContent=rows.length+'건 / 60일 '+D.length+'건';
    document.querySelectorAll('th.sort').forEach(function(th){{var o=th.querySelector('.ar');if(o)o.remove();
      if(th.dataset.k===sortK){{var s=document.createElement('span');s.className='ar';s.textContent=sortDir>0?'▲':'▼';th.appendChild(s)}}}});
  }}
  document.querySelectorAll('th.sort').forEach(function(th){{th.tabIndex=0;
    var go=function(){{var k=th.dataset.k;if(k===sortK)sortDir=-sortDir;else{{sortK=k;sortDir=k==='p'?1:-1}}render()}};
    th.addEventListener('click',go);th.addEventListener('keydown',function(e){{if(e.key==='Enter'||e.key===' '){{e.preventDefault();go()}}}})}});
  ['q','kd','per'].forEach(function(id){{$(id).addEventListener('input',render)}});
  render();
}})();
</script></body></html>'''
os.makedirs(os.path.join(REPO, 'site'), exist_ok=True)
open(os.path.join(REPO, 'site', 'index.html'), 'w', encoding='utf-8').write(page)
print('페이지 생성:', len(page), '바이트, 최근 글', len(rows), '직접 확인', len(mn), '본문 확인', len(reviewed))
