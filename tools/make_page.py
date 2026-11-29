# 요약 페이지(GitHub Pages) 만들기: state/·data/ 파일을 읽어 site/index.html 한 장을 만들어요. 매 수집 뒤 Actions에서 실행해요.
# 사용: python3 tools/make_page.py [저장소 폴더]   (Claude 토큰 안 씀, 외부 요청 없음)
import json, os, re, sys, html, datetime as dt
REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST, DATA = os.path.join(REPO, 'state'), os.path.join(REPO, 'data')
KST = dt.timezone(dt.timedelta(hours=9)); NOW = dt.datetime.now(KST)
def jl(p, d):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return d
def tx(p):
    try: return open(p, encoding='utf-8').read()
    except Exception: return ''
E = lambda s: html.escape(str(s if s is not None else ''))
def L(u, t='원 글'):
    u = str(u or '')
    return f'<a class="btn" href="{E(u)}" target="_blank" rel="noopener">{E(t)}</a>' if re.match(r'https?://', u) else ''
def badge(s):
    if s is None or s == '': return '<span class="sc na">-</span>'
    s = float(s); c = 'hi' if s >= 75 else 'mid' if s >= 70 else 'lo'
    return f'<span class="sc {c}">{s:.1f}</span>'
SRC = {'arca.live': '아카', 'quasarzone': '퀘존', 'fmkorea': '펨코', 'coolenjoy': '쿨엔', 'ppomppu': '뽐뿌', 'ruliweb': '루리웹', 'hotgusa': '핫구사'}
def site(r):
    for k, v in SRC.items():
        if k in str(r.get('link', '')): return v
    return E(r.get('src', ''))

recent = jl(os.path.join(ST, 'recent.json'), [])
manual = jl(os.path.join(ST, 'manual_check.json'), [])
reviewed = jl(os.path.join(ST, 'reviewed.json'), [])
last = tx(os.path.join(ST, 'last_run.txt')).strip()
rec = tx(os.path.join(ST, 'record.md'))
R = jl(os.path.join(DATA, 'verified_m.json'), [])

# 1. 최근 7일 제목 기준 상위
wk = (NOW - dt.timedelta(days=7)).isoformat(timespec='minutes')
top = sorted([r for r in recent if r.get('kind') == 'row' and r.get('got', '') >= wk], key=lambda r: -(r.get('score') or 0))[:15]
def card(r, extra=''):
    return (f'<div class="card"><div class="row1">{badge(r.get("score"))}<b>{E(r.get("cfg") or r.get("why") or "")}</b>'
            f'<span class="price">{float(r.get("price") or 0):.1f}만</span></div>'
            f'<div class="t">{E(r.get("title", ""))}</div>'
            f'<div class="m">{E(r.get("base", ""))}{" · " if r.get("base") else ""}{site(r)} · {E(str(r.get("at") or r.get("got") or r.get("added") or "")[:16].replace("T", " "))}{extra}</div>'
            f'<div class="act">{L(r.get("link"))}</div></div>')
top_html = ''.join(card(r) for r in top) or '<p class="empty">최근 7일 동안 조건에 맞는 새 완본체 글이 없어요.</p>'

# 2. Claude 확인 결과(본문·이미지 확인 뒤 정식 점수)
rv = sorted(reviewed, key=lambda r: r.get('checked', ''), reverse=True)[:15]
rv_html = ''.join(card(dict(r, base=r.get('note', '')), f' · 확인 {E(str(r.get("checked", ""))[:16].replace("T", " "))}') for r in rv) or '<p class="empty">아직 Claude가 본문까지 확인한 새 글이 없어요. 확인하면 여기와 알림으로 알려요.</p>'

# 3. 직접 확인 필요
mn = sorted(manual, key=lambda m: m.get('added', ''), reverse=True)
mn_html = ''.join(card(m) for m in mn) or '<p class="empty">직접 확인할 글이 없어요.</p>'

# 4. 구성별 12개월 최저(DB, 체감가)
D = lambda s: dt.date.fromisoformat(s)
y1 = NOW.date() - dt.timedelta(days=365)
ok = [r for r in R if not r.get('cancel') and not r.get('doubt') and r.get('date') and D(r['date']) >= y1]
grp = {}
for r in ok:
    k = (r['cpu'], r['gpu'], 'DDR4' if str(r.get('ram', '')).startswith('D4') else 'DDR5'); grp.setdefault(k, []).append(r)
lows = sorted(((k, min(v, key=lambda r: r['price']), len(v)) for k, v in grp.items() if len(v) >= 3), key=lambda x: -x[2])[:14]
low_html = ''.join(f'<tr><td>{E(k[0])}+{E(k[1])} <small>{E(k[2])}</small></td><td class="n">{r["price"]:.1f}만</td><td>{E(r["date"])}</td><td class="n">{n}</td><td>{L(r.get("link"), "글")}</td></tr>'
                   for k, r, n in sorted(lows, key=lambda x: x[1]['price']))

# 5. 최근 회차 기록
parts = re.split(r'\n(?=## )', rec)
logs = [p for p in parts if p.startswith('## ')][-4:][::-1]
def logfmt(p):
    p = re.sub(r'<!DOCTYPE.*', '(봇 확인 화면)', p)
    head, _, body = p.partition('\n')
    body = re.sub(r'(https?://\S+)', lambda m: f'<a href="{m.group(1)}" target="_blank" rel="noopener">링크</a>', E(body))
    return f'<details><summary>{E(head[3:])}</summary><pre>{body}</pre></details>'
log_html = ''.join(logfmt(p) for p in logs) or '<p class="empty">기록 없음</p>'

# 6. 최근 60일 전체
allr = sorted(recent, key=lambda r: r.get('got', ''), reverse=True)
all_html = ''.join(f'<tr data-q="{E((r.get("title","")+" "+(r.get("cfg") or "")).lower())}"><td>{E(r.get("got","")[5:16].replace("T"," "))}</td><td>{badge(r.get("score"))}</td>'
                   f'<td>{E(r.get("cfg") or r.get("why") or "")}</td><td class="n">{float(r.get("price") or 0):.1f}만</td><td class="tt">{E(r.get("title",""))}</td><td>{L(r.get("link"), "글")}</td></tr>' for r in allr)

page = f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PC 핫딜 감시</title><meta name="robots" content="noindex">
<style>
:root{{--bg:#f6f7f9;--card:#fff;--fg:#1b1f24;--mute:#5f6b7a;--line:#e3e6ea;--acc:#2f6fdb;--hi:#c62828;--mid:#e08a00;--lo:#7a8591}}
@media (prefers-color-scheme:dark){{:root{{--bg:#111418;--card:#1b2027;--fg:#e8ebef;--mute:#9aa5b1;--line:#2c333c;--acc:#6ea0ff;--hi:#ff6b6b;--mid:#ffb547;--lo:#8792a0}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif}}
main{{max-width:860px;margin:0 auto;padding:16px}}h1{{font-size:22px;margin:4px 0}}h2{{font-size:17px;margin:26px 0 8px}}
.sub{{color:var(--mute);font-size:13px}}.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;margin:8px 0}}
.row1{{display:flex;gap:8px;align-items:center;flex-wrap:wrap}}.price{{margin-left:auto;font-weight:700}}.t{{margin:4px 0;word-break:break-all}}.m{{color:var(--mute);font-size:13px}}
.act{{margin-top:6px}}.btn{{display:inline-block;padding:4px 12px;border:1px solid var(--acc);border-radius:999px;color:var(--acc);text-decoration:none;font-size:13px}}
.sc{{display:inline-block;min-width:46px;text-align:center;border-radius:8px;padding:1px 6px;color:#fff;font-weight:700}}.sc.hi{{background:var(--hi)}}.sc.mid{{background:var(--mid)}}.sc.lo{{background:var(--lo)}}.sc.na{{background:var(--line);color:var(--mute)}}
.empty{{color:var(--mute)}}table{{width:100%;border-collapse:collapse;background:var(--card);font-size:14px}}td,th{{border-bottom:1px solid var(--line);padding:6px;text-align:left;vertical-align:top}}.n{{text-align:right;white-space:nowrap}}
.wrap{{overflow-x:auto}}.tt{{min-width:220px}}pre{{white-space:pre-wrap;word-break:break-all;font-size:13px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px}}
summary{{cursor:pointer;padding:6px 0}}input{{width:100%;padding:8px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--fg);font-size:15px}}
nav a{{color:var(--acc);margin-right:12px;font-size:14px;white-space:nowrap}}a{{color:var(--acc)}}
</style></head><body><main>
<h1>PC 완본체 핫딜 감시</h1>
<div class="sub">페이지 갱신 {NOW:%m-%d %H:%M} KST · 마지막 수집 {E(last)}</div>
<nav><a href="#top">상위 딜</a><a href="#review">Claude 확인</a><a href="#manual">직접 확인</a><a href="#low">12개월 최저</a><a href="#log">회차 기록</a><a href="#all">전체 글</a></nav>
<h2 id="top">최근 7일 상위 (제목 기준 대략 점수)</h2><div class="sub">점수는 채점 기준 v6로 제목만 보고 매긴 값이에요. 부품을 못 봐서 8점을 미리 뺐어요. 75점 이상이면 바로 알려요.</div>{top_html}
<h2 id="review">Claude 본문 확인 결과</h2>{rv_html}
<h2 id="manual">직접 확인 필요 ({len(mn)}건)</h2><div class="sub">사이트가 막아서 본문을 자동으로 못 읽은 글이에요. 집 PC의 Claude 데스크톱 앱에서 확인해 주세요.</div>{mn_html}
<h2 id="low">구성별 12개월 최저 체감가 (DB, 3건 이상 구성)</h2><div class="wrap"><table><tr><th>구성</th><th class="n">최저</th><th>날짜</th><th class="n">건수</th><th></th></tr>{low_html}</table></div>
<h2 id="log">최근 회차 기록</h2>{log_html}
<h2 id="all">최근 60일 전체 글 ({len(allr)}건)</h2><input id="q" placeholder="검색 (예: 9070, 14400f)"><div class="wrap"><table id="tb"><tr><th>수집</th><th>점수</th><th>구성</th><th class="n">가격</th><th>제목</th><th></th></tr>{all_html}</table></div>
<p class="sub">출처: 핫구사 조립PC·키워드 검색, 뽐뿌·루리웹 RSS. 가격은 글에 적힌 가격이에요(카드할인 등은 본문 확인 때 반영).</p>
</main><script>
document.getElementById('q').addEventListener('input',function(e){{var v=e.target.value.toLowerCase().trim();document.querySelectorAll('#tb tr[data-q]').forEach(function(r){{r.style.display=!v||r.dataset.q.indexOf(v)>=0?'':'none'}})}});
</script></body></html>'''
os.makedirs(os.path.join(REPO, 'site'), exist_ok=True)
open(os.path.join(REPO, 'site', 'index.html'), 'w', encoding='utf-8').write(page)
print('페이지 생성:', len(page), '바이트, 상위', len(top), '전체', len(allr), '직접 확인', len(mn))
