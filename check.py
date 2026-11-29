# 정기 핫딜 수집 고정 스크립트 (2026-11-29). Claude 토큰을 아끼려고 목록 받기·새 글 비교·필터·v5 대략 채점·알림을 여기서 다 해요.
# 사용: python3 check.py [--notify] [--slot 낮|저녁] [--dry]
#  출력 첫 줄: STATUS NONE(새 딜 없음) | LOW(새 딜 있으나 모두 70점 미만, 확인 필요 글 없음) | REVIEW(70점+ 후보·모음글·사양 불명 글 있음 → review/queue.json과 본문·이미지 저장, Claude가 확인 후 알림) | ERROR
#  --notify: NONE/LOW/ERROR일 때 직접 알림(ntfy 푸시는 매번, 메일은 저녁 회차). REVIEW이면 알림하지 않고 Claude에게 넘김(REVIEW-절차.md).
#  상태 파일: seen.json(이미 본 원 글 링크), 기록: ../../17-정기수집-기록.md, 후보: ../누락점검/스크립트/cands_new.json
import json, re, sys, os, html, subprocess, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))            # 대화자료-20261128
VER = os.path.join(os.path.dirname(HERE), '검증')
SEEN = os.path.join(HERE, 'seen.json')
REC = os.path.join(ROOT, '17-정기수집-기록.md')
CANDS = os.path.join(os.path.dirname(HERE), '누락점검', '스크립트', 'cands_new.json')
NTFY = ''
MAIL = ''
# GitHub Actions 저장소에서 돌 때(PCDEAL_REPO 설정): data/·state/ 폴더를 쓰고, 알림 주소는 저장소 Secrets에서 받아요(공개 저장소라 코드에 안 적음).
REPO = os.environ.get('PCDEAL_REPO')
if REPO:
    VER = os.path.join(REPO, 'data'); SEEN = os.path.join(REPO, 'state', 'seen.json'); REC = os.path.join(REPO, 'state', 'record.md'); CANDS = ''
NTFY = os.environ.get('NTFY_URL', '' if REPO else NTFY); MAIL = os.environ.get('MAIL_URL', '' if REPO else MAIL)
OUT = REPO or HERE
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
KST = dt.timezone(dt.timedelta(hours=9)); NOW = dt.datetime.now(KST); TODAY = NOW.date()
args = sys.argv[1:]
NOTIFY = '--notify' in args; DRY = '--dry' in args; SEED = '--seed' in args
SLOT = args[args.index('--slot') + 1] if '--slot' in args else ('낮' if NOW.hour < 15 else '저녁')

def get(url, enc='utf-8'):
    r = subprocess.run(['curl', '-s', '-A', UA, '--max-time', '30', '-w', '\n%{http_code}', url], capture_output=True)
    body, _, code = r.stdout.rpartition(b'\n')
    if code != b'200': raise RuntimeError(f'{url} HTTP {code.decode()}')
    return body.decode(enc, 'replace')

# ---- 1. 목록 받기 ----
items, errs = [], []
# 핫구사 페이지 안의 데이터(community_id·id·title·price·reg_date)를 읽어요. 화면 링크만 읽으면 검색 페이지는 0건이 나와서 바꿈(2026-11-29).
HG_SITE = {'8': 'https://arca.live/b/hotdeal/{}', '7': 'https://www.fmkorea.com/{}', '3': 'https://quasarzone.com/bbs/qb_saleinfo/views/{}',
           '2': 'https://coolenjoy.net/bbs/jirum/{}', '0': 'https://www.ppomppu.co.kr/zboard/view.php?id=ppomppu&no={}', '1': 'https://bbs.ruliweb.com/market/board/1020/read/{}'}
def hotgusa(url):
    s = get(url); n0 = len(items)
    for m in re.finditer(r'\{community_id:(\d+),id:"\d+_(\d+)",title:"((?:[^"\\]|\\.)*)",price:(\d+)(.*?)\}', s):
        c, no, t, price, rest = m.groups()
        try: t = json.loads('"' + t + '"')
        except Exception: pass
        rd = re.search(r'reg_date:"([^"]+)"', rest); rd = rd.group(1) if rd else ''
        link = HG_SITE.get(c, 'https://www.hotgusa.com/product/' + c + '_{}').format(no)
        items.append(dict(link=link, price=int(price) / 1e4, title=t, date=rd[:10] or TODAY.isoformat(), at=rd, src='핫구사', age='', ended='is_end:true' in rest, list=url))
    if len(items) == n0: raise RuntimeError(f'{url} 목록 0건(페이지 형식이 바뀌었을 수 있음)')
def rss(url, src, enc='utf-8'):
    s = get(url, enc)
    for it in re.findall(r'<item>(.*?)</item>', s, re.S):
        g = lambda tag: html.unescape(re.sub(r'<!\[CDATA\[|\]\]>', '', (re.search(rf'<{tag}>(.*?)</{tag}>', it, re.S) or [None, ''])[1])).strip()
        title, link = g('title'), html.unescape(html.unescape(g('link'))).replace('&amp;', '&')
        m = re.search(r'([\d,]{6,})\s*원', title)
        if not m: continue   # 가격 없는 글은 완본체 딜로 보지 않음(뽐뿌·루리웹 제목엔 항상 가격이 붙음)
        try: at = __import__('email.utils').utils.parsedate_to_datetime(g('pubDate')).astimezone(KST).isoformat(timespec='seconds')
        except Exception: at = ''
        items.append(dict(link=link, price=int(m.group(1).replace(',', '')) / 1e4, title=title, date=at[:10] or TODAY.isoformat(), at=at, src=src, age='', list=url))
    if not re.search(r'<item>', s): raise RuntimeError(f'{url} RSS 0건')
for f, a in [(hotgusa, ('https://www.hotgusa.com/price-trend/%EC%A1%B0%EB%A6%BDPC',)),
             (hotgusa, ('https://www.hotgusa.com/search/%EC%99%84%EB%B3%B8',)),   # '완본' 검색(완본체·완본 모두 잡힘)
             (rss, ('https://www.ppomppu.co.kr/rss.php?id=ppomppu', '뽐뿌')),
             (rss, ('https://bbs.ruliweb.com/market/board/1020/rss', '루리웹'))]:
    try: f(*a)
    except Exception as e: errs.append(str(e)[:120])

# ---- 2. 새 글만 ----
# seen.json: 이미 본 글(사이트+글 번호). cursor.json: 목록별로 어디까지(가장 최근 글 시각) 봤는지와 확인 시각.
# 새 글 = 본 적 없는 글 중 지난번 가장 최근 글 시각보다 3일 이전이 아닌 것(핫구사가 늦게 올리는 글까지 잡으려고 3일 여유).
# 목록의 가장 오래된 글이 지난번 가장 최근 글보다 새로우면 그 사이 글을 놓쳤을 수 있어 '빈틈' 경고를 남겨요.
CUR = os.path.join(os.path.dirname(SEEN), 'cursor.json')
seen = set(json.load(open(SEEN))) if os.path.exists(SEEN) else set()
cursor = json.load(open(CUR, encoding='utf-8')) if os.path.exists(CUR) else {}
def norm(u):
    h = re.sub(r'^https?://(www\.|m\.)?', '', u).split('/')[0]; n = re.findall(r'(\d{5,})', u)
    return f'{h}/{n[-1]}' if n else re.sub(r'^https?://(www\.|m\.)?', '', u).split('#')[0].rstrip('/')
seen = {norm('https://' + k) for k in seen} | seen
uniq = {}
for it in items: uniq.setdefault(norm(it['link']), it)
LBL = lambda L: {'price-trend': '핫구사 조립PC', 'search': '핫구사 완본 검색', 'ppomppu': '뽐뿌 RSS', 'ruliweb': '루리웹 RSS'}[next(k for k in ('price-trend', 'search', 'ppomppu', 'ruliweb') if k in L)]
gaps, newcur = [], {}
for L in sorted({it['list'] for it in items}):
    ats = sorted(it['at'] for it in items if it['list'] == L and it.get('at'))
    if not ats: continue
    prev = cursor.get(L, {})
    newcur[L] = dict(newest=max(ats[-1], prev.get('newest', '')), oldest_on_page=ats[0], count=len(ats), checked=NOW.isoformat(timespec='seconds'))
    if prev.get('newest') and ats[0] > prev['newest']:
        gaps.append(f"{LBL(L)}: 목록이 {ats[0][:16]}까지만 있어 지난번({prev['newest'][:16]}) 이후 글 일부를 못 봤을 수 있음" + (' (뽐뿌는 전체 게시판 RSS라 짧음, 핫구사 목록이 뽐뿌 글도 모아 보완)' if 'ppomppu' in L else ''))
def is_new(k, it):
    if k in seen: return False
    p = cursor.get(it['list'], {}).get('newest')
    return not (p and it.get('at') and it['at'] < (dt.datetime.fromisoformat(p) - dt.timedelta(days=3)).isoformat())
new = [it for k, it in uniq.items() if is_new(k, it)]

# ---- 3. 제목으로 구성 읽기·필터 ----
# 채점 기준: 검증/chk/score_v5.py 앞부분(G6·pi, 지금 v6)을 그대로 불러와 써요. 기준이 바뀌어도 그 파일만 고치면 돼요.
sv = open(os.path.join(VER, 'chk', 'score_v5.py'), encoding='utf-8').read().split('T, HALF, BASE0')[0]
sys_argv = sys.argv; sys.argv = [os.path.join(VER, 'chk', 'score_v5.py')]
ns = {}
cwd = os.getcwd(); os.chdir(VER)   # score_v5.py는 같은 폴더의 verify.py를 읽음
try:
    sv = sv.replace("here = sys.argv[0].rsplit('/', 1)[0] if '/' in sys.argv[0] else '.'", f"here = {VER!r}")
    exec(sv, ns)
finally:
    os.chdir(cwd); sys.argv = sys_argv
G, C, pi, INTEL = ns['G6'], ns['ns']['C'], ns['pi'], ns['ns']['INTEL']
# 이미 본문까지 확인했거나 일부러 뺀 글 번호(DB·제외 목록·본문 메모·18번 문서)는 다시 경고하지 않아요.
KNOWN = set()
for f in [os.path.join(VER, 'verified_m.json'), os.path.join(VER, 'excluded14.json'), os.path.join(os.path.dirname(HERE), 'db', 'excluded.json'),
          os.path.join(os.path.dirname(HERE), '누락점검', '본문확인-메모.txt'), os.path.join(ROOT, '18-별도-확인과-기준-개선안-20261128.md'), os.path.join(HERE, 'known_excluded.json'), os.path.join(VER, 'known_ids.txt')]:
    if os.path.exists(f): KNOWN |= set(re.findall(r'\d{5,}', open(f, encoding='utf-8').read()))
postno = lambda u: (re.findall(r'(\d{5,})', u) or [''])[-1]
PCW = re.compile(r'완본|본체|조립|PC|컴퓨터|게이밍|데스크탑', re.I)
LOWGPU = re.compile(r'(?:RTX|RX)?(?:5060(?!TI)|5050|3050|3060|4060)|RX?9060(?!XT)|RX?7600|GTX|내장', re.I)
MULTI = re.compile(r'\d\s*종|모음|라인업|가격별|추천\s*\d', re.I)
BAD = re.compile(r'반본체|노트북|미니\s*PC|알리|리퍼', re.I)                       # 항상 제외
SOFT = re.compile(r'모니터|키보드|마우스|의자|그래픽카드 단품|단품', re.I)            # 완본·본체 글자나 CPU+GPU가 없을 때만 제외('완본체+모니터 증정'은 남김)
def parse(t):
    T = t.upper().replace(' ', '')
    cpu = next((c for c in sorted(C, key=len, reverse=True) if c in T), None)
    if not cpu and '270KP' in T: cpu = '270K'
    gpu = None
    for pat, code in [(r'5060TI', '5060TI'), (r'5070TI', '5070TI'), (r'5080', '5080'), (r'5070', '5070'), (r'9070XT', '9070XT'), (r'9070GRE', '9070GRE'),
                      (r'9070', '9070'), (r'9060XT', '9060XT'), (r'4070TISUPER|4070TIS', '4070TISUPER'), (r'4070TI', '4070TI'), (r'4070SUPER|4070S', '4070SUPER'), (r'4070', '4070')]:
        if re.search(pat, T): gpu = code; break
    if gpu == '5060TI' and re.search(r'5060TI\S{0,6}16G', T): gpu = '5060TI16'
    if gpu == '9060XT' and re.search(r'9060XT\S{0,6}8G', T): gpu = '9060XT8'
    gbs = [int(x) for x in re.findall(r'(?<!\d)(\d{1,3})G(?:B)?(?![HZ])', re.sub(r'D(?:DR)?[45]', '|', T))]   # 'D4 16G'·'DDR5 32GB'가 416·532로 읽히지 않게
    ram = 32 if any(g in (32, 48, 64) for g in gbs) else (None if not gbs or all(g in (8, 12, 16) for g in gbs) and len(gbs) == 1 and gpu and '16G' in T else (min(gbs) if gbs else None))
    if ram is None and gbs == [16] and gpu in ('9070XT', '5070TI', '5080', '9070', '5060TI16', '9060XT'): ram = 'unk'   # 16GB가 VRAM일 수 있음
    rt = 'D4' if 'DDR4' in T or (cpu in ('14400F', '12400F', '13400F', '13500') and 'DDR5' not in T) else 'D5'
    return cpu, gpu, ram, rt
rows, skipped, multis, unclear = [], [], [], []
for it in new:
    t = it['title']
    cpu, gpu, ram, rt = parse(t)
    pc = bool(re.search(r'완본|본체', t)) or bool(cpu and gpu)      # '완본'이 없어도 CPU+GPU가 같이 있으면 완본체 딜로 봄
    if BAD.search(t) or (SOFT.search(t) and not pc) or not (pc or PCW.search(t)): skipped.append(it); continue
    if postno(it['link']) in KNOWN: it['known'] = True; skipped.append(it); continue
    if MULTI.search(t) or len(set(re.findall(r'(?:50[5-9]0|90[67]0|40[6-8]0)(?:\s*(?:TI|XT|GRE|SUPER))?', t.upper().replace(' ', '')))) > 1: it['multi'] = True; multis.append(it); continue
    if isinstance(ram, int) and ram < 32: skipped.append(it); continue
    if LOWGPU.search(t.upper().replace(' ', '')) and not gpu: skipped.append(it); continue   # 5060·3050·9060(비XT) 등 기준 미달 GPU
    if not cpu or not gpu:
        if 80 <= it['price'] <= 450: it['why'] = 'CPU·GPU가 제목에 없음'; unclear.append(it)
        else: skipped.append(it)
        continue
    if not 80 <= it['price'] <= 450: skipped.append(it); continue
    it.update(cpu=cpu, gpu=gpu, ram=rt, ramgb=ram)
    rows.append(it)

# ---- 4. v6 대략 채점(score_v5.py 기준)(부품 미확인: board 5, AS 3, 사양 0, 파워 -5, SSD -2, 기타 -1) ----
R = json.load(open(os.path.join(VER, 'verified_m.json'), encoding='utf-8'))
for r in R: r['pi'] = pi(r); r['wp'] = r['price'] * 1e4 / r['pi']
D_ = dt.date.fromisoformat; key = lambda r: (r['cpu'], r['gpu'], r['ram'][:2])
def v5(r):
    r['pi'] = pi(r); r['wp'] = r['price'] * 1e4 / r['pi']; P, PI, d0 = r['price'], r['pi'], D_(r['date'])
    PU = PI if PI <= 80 else 80 + 0.5 * (PI - 80); v = min(55, 55 * (PU / (P / 100)) / 48)
    ok = lambda x: not x.get('live') and not x.get('cancel') and not x.get('doubt') and d0 - dt.timedelta(days=365) <= D_(x['date']) < d0 + dt.timedelta(days=1)
    prev = [x['wp'] for x in R if ok(x) and D_(x['date']) < d0]; bw = min(prev) if prev else 18210
    pw = max(0, (r['wp'] / bw - 1) * 100); dw = max(0, 20 - 0.8 * pw)
    same = [x for x in R if key(x) == key(r) and ok(x)]
    if same:
        low = min(x['price'] for x in same); ds = max(0, 20 - 0.8 * max(0, (P / low - 1) * 100))
        deal = (ds + dw) / 2 if len(same) == 1 else ds; base = f'12개월 최저 {low:.1f}만 대비 {(P/low-1)*100:+.1f}%'
    else:
        deal = dw; base = f'같은 구성 기록 없음, 원/점 기준 대비 {pw:+.0f}%'
    perf = max(0, min(5, (PI - 60) / 40 * 5)); vr = -3 if r['gpu'] in ('5060TI', '9060XT8') else 0
    return round(v + deal + perf + 5 + 3 + 0 - 8 + vr, 1), base
for r in rows:
    r['parts'] = ''; r['score'], r['base'] = v5(r)
rows.sort(key=lambda r: -r['score'])
cand = [r for r in rows if r['score'] >= 70]
for r in rows:
    if r['ramgb'] in ('unk', None) and r['score'] >= 60: r['why'] = '램 용량이 제목에 없음'; unclear.append(r)
for m in multis: m['why'] = '모음글(구성별 가격 확인 필요)'
review = [dict(r, why=r.get('why', '제목 기준 70점 이상')) for r in cand] + multis + [u for u in unclear if u not in cand]
status = 'ERROR' if len(errs) == 4 else 'REVIEW' if review else 'LOW' if rows else 'NONE'

# ---- 5. 출력 ----
fmt = lambda r: f"{r['score']}점 {r['cpu']}+{r['gpu']}{' DDR4' if r['ram']=='D4' else ''}{' (램 용량 제목에 없음)' if r['ramgb'] in ('unk', None) else ''} {r['price']:.1f}만 | {r['title'][:60]} | {r['base']} | 부품 미확인 | {r['link']}"
print('STATUS', status)
print(f"회차 {TODAY} {SLOT}, 목록 {len(items)}건(중복 제거 {len(uniq)}), 새 글 {len(new)}건, 새 32GB 완본체 {len(rows)}건, 70점+ 후보 {len(cand)}건")
for r in rows[:8]: print(' -', fmt(r))
for q in review: print(' - 확인 필요:', q['why'], '|', f"{q['price']:.1f}만", '|', q['title'][:60], '|', q['link'])

# ---- 5-1. 확인 필요 글의 본문·이미지 모으기(Claude가 읽을 수 있게 review/글번호/ 아래에 저장) ----
SEL = [('arca.live', 'utf-8', '.article-content'), ('fmkorea.com', 'utf-8', '.rd_body'), ('quasarzone.com', 'utf-8', '.view-content'),
       ('ppomppu.co.kr', 'euc-kr', '.board-contents'), ('ruliweb.com', 'utf-8', '.view_content'), ('coolenjoy.net', 'utf-8', '#bo_v_con')]
def collect(q):
    import time
    from bs4 import BeautifulSoup
    no = postno(q['link']) or str(abs(hash(q['link'])))[:10]; d = os.path.join(OUT, 'review', no); os.makedirs(d, exist_ok=True)
    site = next((x for x in SEL if x[0] in q['link']), None); info = dict(q, dir=os.path.relpath(d, OUT), body='', images=[], fetch='')
    if not site: info['fetch'] = '본문을 읽을 수 없는 출처'; return info
    try:
        time.sleep(3)
        r = subprocess.run(['curl', '-s', '-L', '-A', UA, '--max-time', '30', '-w', '\n%{http_code}', q['link']], capture_output=True)
        body, _, code = r.stdout.rpartition(b'\n')
        if code != b'200': raise RuntimeError('HTTP ' + code.decode())
        doc = BeautifulSoup(body.decode(site[1], 'replace'), 'html.parser'); b = doc.select_one(site[2])
        if not b: raise RuntimeError('본문 영역 없음(봇 확인 화면일 수 있음)')
        info['body'] = b.get_text('\n', strip=True)[:8000]
        imgs = [i.get('data-original') or i.get('data-src') or i.get('src') for i in b.select('img')]
        imgs = [('https:' + u if u.startswith('//') else u) for u in imgs if u and not u.startswith('data:')][:15]
        for k, u in enumerate(imgs):
            fn = os.path.join(d, f'img{k:02d}' + (os.path.splitext(u.split('?')[0])[1][:5] or '.jpg'))
            rr = subprocess.run(['curl', '-s', '-L', '-A', UA, '-e', q['link'], '--max-time', '30', '-o', fn, '-w', '%{http_code}', u], capture_output=True, text=True)
            if rr.stdout == '200' and os.path.getsize(fn) > 2000: info['images'].append(os.path.basename(fn))
            elif os.path.exists(fn): os.remove(fn)
        info['fetch'] = f"본문 {len(info['body'])}자, 이미지 {len(info['images'])}/{len(imgs)}장"
    except Exception as e:
        info['fetch'] = '못 읽음: ' + str(e)[:80]
    open(os.path.join(d, 'body.txt'), 'w', encoding='utf-8').write(f"{q['title']}\n{q['link']}\n가격 {q['price']}만, 사유: {q['why']}\n\n{info['body']}")
    return info
queue = []
if review and not DRY and not SEED:
    import shutil; shutil.rmtree(os.path.join(OUT, 'review'), ignore_errors=True)   # 지난 회차 묶음은 지움(이미 확인 끝남)
    queue = [collect(q) for q in review[:12]]
    json.dump(queue, open(os.path.join(OUT, 'review', 'queue.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for q in queue: print('   수집:', postno(q['link']), q['fetch'])
if errs: print('오류:', '; '.join(errs))
for L, c in newcur.items(): print(f"수집 범위: {LBL(L)} {c['oldest_on_page'][:16]} ~ {c['newest'][:16]} ({c['count']}건)")
for g_ in gaps: print('빈틈 경고:', g_)

# ---- 6. 기록·상태 저장 ----
if SEED:
    json.dump(sorted(seen | set(uniq)), open(SEEN, 'w'), ensure_ascii=False); json.dump(dict(cursor, **newcur), open(CUR, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('seen 초기화', len(seen | set(uniq))); sys.exit(0)
if not DRY and status != 'ERROR':
    json.dump(sorted(seen | set(uniq)), open(SEEN, 'w'), ensure_ascii=False); json.dump(dict(cursor, **newcur), open(CUR, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if rows and os.path.exists(CANDS):
        cs = json.load(open(CANDS, encoding='utf-8'))
        for r in rows:
            cs.append([r['date'], f"{r['src']} {r['link']}", r['cpu'], r['gpu'] + ('8' if r['gpu'] == '5060TI' else ''), round(r['price'], 3),
                       dict(board=5, spec=0, pen=-8, **({'ddr4': True} if r['ram'] == 'D4' else {})), f"정기수집 {TODAY} {SLOT} 스크립트, 제목 기준, 부품 미확인, v5 {r['score']}"])
        json.dump(cs, open(CANDS, 'w', encoding='utf-8'), ensure_ascii=False)

# ---- 7. 알림 (CAND은 Claude가 확인 후) ----
note = ''
if NOTIFY and not DRY and NTFY and status in ('NONE', 'LOW', 'ERROR'):
    top = rows[0] if rows else None
    subj = '[PC 핫딜] 오늘 75점+ 없음' if status != 'ERROR' else '[PC 핫딜] 수집 오류'
    body = f"{TODAY} {SLOT} 회차: 새 글 {len(new)}건, 새 32GB 완본체 {len(rows)}건.\n" + (f"최고점: {fmt(top)}\n" if top else '')  + "출처: 핫구사 조립PC 추이·완본체 검색, 뽐뿌·루리웹 RSS (score_v5.py 기준, 제목 기준 대략 점수)" + (f"\n오류: {'; '.join(errs)}" if errs else '') + (f"\n빈틈 경고: {'; '.join(gaps)}" if gaps else '')
    r1 = subprocess.run(['curl', '-s', '--max-time', '20', '-d', body, NTFY + '?title=' + __import__('urllib.parse').parse.quote(subj)], capture_output=True, text=True)
    note = 'ntfy ' + ('성공' if '"id"' in r1.stdout else '실패')
    if SLOT == '저녁' and MAIL:
        r2 = subprocess.run(['curl', '-s', '--max-time', '30', '-X', 'POST', '-H', 'Accept: application/json', '-H', 'Referer: https://claude.ai/',
                             '--form-string', '_subject=' + subj, '--form-string', '_template=box', '--form-string', '_captcha=false', '--form-string', '내용=' + body, MAIL], capture_output=True, text=True)
        note += ', 메일 ' + ('성공' if '"true"' in r2.stdout else '실패 ' + r2.stdout[:80])
    print('알림:', note)
if not DRY and status not in ('CAND', 'REVIEW'):
    with open(REC, 'a', encoding='utf-8') as f:
        f.write(f"\n## {TODAY} {SLOT} (스크립트, score_v5.py 기준 대략 점수)\n목록 {len(uniq)}건 중 새 글 {len(new)}건, 새 32GB 완본체 {len(rows)}건. " +
                (f"최고 {fmt(rows[0])}. " if rows else '') + f"75점 이상 없음. 알림: {note or '안 함'}." + (f" 오류: {'; '.join(errs)}" if errs else '') + "\n")
