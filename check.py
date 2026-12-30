# 정기 핫딜 수집 고정 스크립트 (2026-11-29). Claude 토큰을 아끼려고 목록 받기·새 글 비교·필터·v5 대략 채점·알림을 여기서 다 해요.
# 사용: python3 check.py [--notify] [--slot 낮|저녁] [--slot-now] [--dry] [--seed]  (GitHub Actions에서 매시간 실행)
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
SLOT = args[args.index('--slot') + 1] if '--slot' in args else ('아침' if NOW.hour < 12 else '낮' if NOW.hour < 18 else '저녁')

# ---- 0. 실행 간격 ----
# 2026-12-12 사용자 요청: 새벽 딜도 다 보도록 새벽 쉬는 시간(1~8시)을 없앴어요. 매시 23분(cron-job.org) 24시간 수집, 요약 메일은 아침 7시·정오·저녁 6시 3번.
# cron-job.org는 매시 23분 그대로(사용자가 주기 변경은 안 하기로 함, 2026-11-30).
LAST_RUN = None
try:
    if REPO: LAST_RUN = dt.datetime.strptime(open(os.path.join(REPO, 'state', 'last_run.txt'), encoding='utf-8').read()[:19], '%Y-%m-%d %H:%M:%S').replace(tzinfo=KST)
except Exception: pass
GAP_H = (NOW - LAST_RUN).total_seconds() / 3600 if LAST_RUN else 0
AFTER_PAUSE = False   # 새벽 쉬는 시간을 없애서 '쉼 뒤 첫 수집'도 없음(2026-12-12)
# 수집 멈춤 감시: 2.5시간 넘게 수집이 비었으면 회차 요약·페이지에 남겨요(cron-job.org가 멈췄거나 GitHub이 실행을 안 했을 때).
STALL = f"수집이 {GAP_H:.1f}시간 비었음({LAST_RUN:%m-%d %H:%M} 이후, cron-job.org·Actions 확인 필요)" if LAST_RUN and GAP_H > 2.5 and not AFTER_PAUSE else ''

import random, time
_last = [0.0]
def get(url, enc='utf-8'):
    # 봇처럼 몰아 보내지 않게 요청 사이 3~7초를 띄워요(사용자 주의사항 2026-11-29).
    w = _last[0] + random.uniform(3, 7) - time.time()
    if w > 0: time.sleep(w)
    _last[0] = time.time()
    hf = os.path.join(os.environ.get('RUNNER_TEMP') or '/tmp', 'pcdeal_hdr.txt')
    r = subprocess.run(['curl', '-s', '-L', '-A', UA, '--max-time', '30', '-D', hf, '-w', '\n%{http_code}', url], capture_output=True)
    body, _, code = r.stdout.rpartition(b'\n')
    if code != b'200':
        # 차단 응답이면 어떤 차단인지 남겨요(2026-12-04: 핫구사가 Vercel 방화벽 'x-vercel-mitigated: deny'로 데이터센터 IP를 막음)
        try: h = open(hf, encoding='latin-1').read().lower()
        except Exception: h = ''
        why = ' (Vercel 방화벽 차단)' if 'x-vercel-mitigated: deny' in h else ' (Vercel 봇 확인)' if 'x-vercel-mitigated: challenge' in h else ' (Cloudflare)' if 'cf-ray' in h else ''
        raise RuntimeError(f'{url} HTTP {code.decode()}{why}')
    return body.decode(enc, 'replace')

# ---- 1. 목록 받기 ----
items, errs = [], []
# 핫구사 페이지 안의 데이터(community_id·id·title·price·reg_date)를 읽어요. 화면 링크만 읽으면 검색 페이지는 0건이 나와서 바꿈(2026-11-29).
HG_SITE = {'8': 'https://arca.live/b/hotdeal/{}', '7': 'https://www.fmkorea.com/{}', '3': 'https://quasarzone.com/bbs/qb_saleinfo/views/{}',
           '2': 'https://coolenjoy.net/bbs/jirum/{}', '0': 'https://www.ppomppu.co.kr/zboard/view.php?id=ppomppu&no={}', '1': 'https://bbs.ruliweb.com/market/board/1020/read/{}',
           '6': 'https://zod.kr/deal/{}'}   # 6 = 조드(ZOD) 특가 게시판(2026-11-29 확인: 핫구사 상품 화면에 'ZOD' 표시, zod.kr/deal/글번호)
def hotgusa(url):
    s = get(url); n0 = len(items)
    for m in re.finditer(r'\{community_id:(\d+),id:"\d+_(\d+)",title:"((?:[^"\\]|\\.)*)",price:(\d+)(.*?)\}', s):
        c, no, t, price, rest = m.groups()
        try: t = json.loads('"' + t + '"')
        except Exception: pass
        rd = re.search(r'reg_date:"([^"]+)"', rest); rd = rd.group(1) if rd else ''
        link = HG_SITE.get(c, 'https://www.hotgusa.com/product/' + c + '_{}').format(no)
        items.append(dict(link=link, price=int(price) / 1e4, title=t, date=rd[:10] or TODAY.isoformat(), at=rd, src='핫구사', age='', ended='is_end:true' in rest, list=url))
    if len(items) == n0 and 'price-trend' in url: raise RuntimeError(f'{url} 목록 0건(페이지 형식이 바뀌었을 수 있음)')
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
# 지름알림(jirum-alarm.com, 2026-12-04 사용자 승인으로 추가): 커뮤니티 15곳(아카·펨코·퀘존·뽐뿌·쿨엔·루리웹·이토랜드·딜바다 등) 핫딜 모음.
# 검색 화면 HTML 안의 데이터(Next.js)에 원 글 주소·가격·판매처·올린 시각이 있어요. 로그인·API 키 없음, robots.txt가 /search·/products 허용.
# 상품 화면에는 원 글 본문 글(이미지 제외)과 지름알림이 만든 구성 요약이 있어, 원 글이 막혔을 때 대신 읽는 데 써요(collect 참고).
JA = 'https://jirum-alarm.com'
def flight(s):   # Next.js 페이지에 조각으로 들어 있는 데이터(self.__next_f.push)를 이어 붙임
    return ''.join(json.loads(m) for m in re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', s))
def jirum(url):
    fl, dec, n0, got = flight(get(url)), json.JSONDecoder(), len(items), set()
    for m in re.finditer(r'"products":\[', fl):
        try: arr, _ = dec.raw_decode(fl, m.end() - 1)
        except ValueError: continue
        for p in arr:
            if not isinstance(p, dict) or not p.get('url') or not p.get('id') or p['id'] in got: continue
            got.add(p['id'])
            pm = re.search(r'\d[\d,]{3,}', p.get('price') or '')     # '3,144,900원'·'￦ 1,990,000 (KRW)'. '가격별상이'는 0
            try: at = dt.datetime.fromisoformat(p['postedAt'].replace('Z', '+00:00')).astimezone(KST).isoformat(timespec='seconds')
            except Exception: at = ''
            items.append(dict(link=p['url'], price=int(pm.group().replace(',', '')) / 1e4 if pm else 0, title=p.get('title') or '', date=at[:10] or TODAY.isoformat(), at=at,
                              src='지름알림 ' + ((p.get('provider') or {}).get('nameKr') or ''), age='', ended=bool(p.get('isEnd')), list=url, jid=p['id'], mall=p.get('mallName') or ''))
    if len(items) == n0 and '%EC%99%84%EB%B3%B8%EC%B2%B4' in url: raise RuntimeError(f'{url} 목록 0건(페이지 형식이 바뀌었을 수 있음)')
def jirum_detail(jid):   # 상품 화면: 원 글 주소, 본문 글(content), 구성 요약(productGuides), 판매처
    fl, dec, info, guides = flight(get(f'{JA}/products/{jid}')), json.JSONDecoder(), {}, []
    m = re.search(r'\{"id":"%s","categoryId"' % re.escape(str(jid)), fl)
    if m:
        try: info, _ = dec.raw_decode(fl, m.start())
        except ValueError: pass
    g = re.search(r'"productGuides":\[', fl)
    if g:
        try: guides, _ = dec.raw_decode(fl, g.end() - 1)
        except ValueError: pass
    return info, [(x.get('title') or '', x.get('content') or '') for x in guides if isinstance(x, dict)]
# 핫딜시트(hotdealsheet.com, 2026-12-08 사용자 승인으로 추가): 아카·퀘존·뽐뿌·루리웹·클리앙·다모앙·어미새 핫딜을 몇 분마다 모아 RSS로 공개(가입·키 없음,
# robots.txt 허용). RSS는 최근 50건(약 1~1.5시간치)이라 매시간 1번 받아요. 러너에서 막힌 아카·퀘존 새 글 목록을 여기서 받아요(펨코·쿨엔·조드는 없음).
# 글 주소 끝(…-arcalive-191564491)에 원 커뮤니티와 글 번호가 있어 원 글 주소로 바꿔 씀(모르는 곳은 핫딜시트 상세 주소 그대로).
# API(/api/deals?…)는 robots.txt가 쿼리 붙은 주소를 막아 안 써요.
HDS = 'https://hotdealsheet.com/rss.xml'
HDS_URL = {'arcalive': ('아카', 'https://arca.live/b/hotdeal/{}'), 'quasarzone': ('퀘존', 'https://quasarzone.com/bbs/qb_saleinfo/views/{}'),
           'ppomppu': ('뽐뿌', 'https://www.ppomppu.co.kr/zboard/view.php?id=ppomppu&no={}'), 'ruliweb': ('루리웹', 'https://bbs.ruliweb.com/market/board/1020/read/{}'),
           'clien': ('클리앙', 'https://www.clien.net/service/board/jirum/{}'), 'damoang': ('다모앙', None), 'eomisae': ('어미새', None)}
def hds(url):
    s = get(url)
    its = re.findall(r'<item>(.*?)</item>', s, re.S)
    if not its: raise RuntimeError(f'{url} RSS 0건')
    for it in its:
        g = lambda tag: html.unescape(re.sub(r'<!\[CDATA\[|\]\]>', '', (re.search(rf'<{tag}[^>]*>(.*?)</{tag}>', it, re.S) or [None, ''])[1])).strip()
        title, link, desc = g('title'), g('link'), g('description')
        m = re.search(r'-([a-z]+)-(\d{4,})/?$', link)
        name, fmt = HDS_URL.get(m.group(1), (m.group(1), None)) if m else ('?', None)
        orig = fmt.format(m.group(2)) if m and fmt else link
        pm = re.search(r'([\d,]{4,})\s*원', desc) or re.search(r'([\d,]{6,})\s*원', title)
        mall = desc.split(' · ')[0] if ' · ' in desc and '원' not in desc.split(' · ')[0] else ''
        try: at = __import__('email.utils').utils.parsedate_to_datetime(g('pubDate')).astimezone(KST).isoformat(timespec='seconds')
        except Exception: at = ''
        items.append(dict(link=orig, price=int(pm.group(1).replace(',', '')) / 1e4 if pm else 0, title=title, date=at[:10] or TODAY.isoformat(), at=at,
                          src='핫딜시트 ' + name, age='', list=url, mall=mall))
    # 빈틈 메우기(2026-12-12): RSS는 최근 50건뿐이라 글이 몰리면 지난번 이후 글이 빠져요. 그럴 땐 날짜별 전체 목록(/date/날짜, robots.txt 허용, 하루 약 400건)을 받아요.
    prev = (_c0.get(url) or {}).get('newest', '')
    ats = sorted(it['at'] for it in items if it['list'] == url and it.get('at'))
    if prev and ats and ats[0] > prev:
        d0 = dt.date.fromisoformat(prev[:10]); days = [d0 + dt.timedelta(days=i) for i in range((TODAY - d0).days + 1)][-2:]   # 최대 2일치(어제·오늘)
        for d in days:
            try: hds_day(d, url)
            except Exception as e: print('경고: 핫딜시트 날짜 목록 못 받음', d, str(e)[:80])
def hds_day(d, lst):
    s = get(f'https://hotdealsheet.com/date/{d.isoformat()}')
    n0 = len(items)
    for row in re.findall(r'<tr>(.*?)</tr>', s, re.S):
        a = re.search(r'<a class="t" href="(/deal/[^"]+)"[^>]*title="([^"]*)"', row)
        if not a: continue
        href = __import__('urllib.parse').parse.unquote(html.unescape(a.group(1))); title = html.unescape(a.group(2))
        m = re.search(r'-([a-z]+)-(\d{4,})/?$', href)
        name, fmt = HDS_URL.get(m.group(1), (m.group(1), None)) if m else ('?', None)
        orig = fmt.format(m.group(2)) if m and fmt else 'https://hotdealsheet.com' + href
        nums = re.findall(r'<td class="num">([^<]*)</td>', row)
        pm = re.search(r'([\d,]{4,})\s*원', nums[0] if nums else '') or re.search(r'([\d,]{6,})\s*원', title)
        pills = re.findall(r'<span class="pill[^"]*">([^<]*)</span>', row)
        tm = re.search(r'<time datetime="([^"]+)"', row, re.I)   # 실제 HTML은 dateTime=
        try: at = dt.datetime.fromisoformat(tm.group(1).replace('Z', '+00:00')).astimezone(KST).isoformat(timespec='seconds') if tm else ''
        except Exception: at = ''
        items.append(dict(link=orig, price=int(pm.group(1).replace(',', '')) / 1e4 if pm else 0, title=title, date=at[:10] or d.isoformat(), at=at,
                          src='핫딜시트 ' + name, age='', list=lst, mall=html.unescape(pills[0]) if len(pills) > 1 else ''))
    if len(items) == n0: raise RuntimeError(f'핫딜시트 {d} 목록 0건(페이지 형식이 바뀌었을 수 있음)')
# 핫구사 조립PC 목록은 아카 완본체 글의 약 94%만 담아요(2026-11-29 대조: 아카 데스크톱 PC 글 200건 중 12건 없음).
# 그래서 키워드 검색(각 최근 10건)을 매시간 2개씩 돌아가며 더 봐요. 한 회차 요청: 핫구사 3~4번, 뽐뿌·루리웹 RSS 각 1번.
KW = ['본체', '조립', '게이밍', 'x3d', '9070', '5070', '5060', '14400f', '7500f']
PT = 'https://www.hotgusa.com/price-trend/%EC%A1%B0%EB%A6%BDPC'
_c0 = json.load(open(os.path.join(os.path.dirname(SEEN), 'cursor.json'), encoding='utf-8')) if os.path.exists(os.path.join(os.path.dirname(SEEN), 'cursor.json')) else {}
use_pt = NOW.hour % 3 == 0 or PT not in _c0 or '--full' in args or AFTER_PAUSE or bool(STALL)     # 673건짜리 큰 목록은 3시간마다
kws = [KW[(NOW.timetuple().tm_yday * 24 + NOW.hour) * 2 % len(KW)], KW[((NOW.timetuple().tm_yday * 24 + NOW.hour) * 2 + 1) % len(KW)]]   # 매시간 2개씩 돌아가며(약 4~5시간에 한 바퀴)
# 사이트 차단 처리(2026-12-04 사용자 지시: 우회하지 않고 요청을 줄여 기다림).
# 목록 요청이 차단 응답(403·429·430·503)을 받으면 그 사이트를 blocks.json에 적고, 이번 회차엔 그 사이트 요청을 더 안 해요.
# 막힌 동안은 3시간마다 '완본' 검색 한 번만 시험하고(나머지 시간은 요청 0번), 열리면 큰 목록부터 다시 받아 빈틈을 메워요.
# 막힌 사이트는 오류(STATUS ERROR)가 아니라 경고로 남기고, 다른 출처의 수집 결과는 그대로 저장해요.
BLK_F = os.path.join(os.path.dirname(SEEN), 'blocks.json')
try: blocks = json.load(open(BLK_F, encoding='utf-8'))
except Exception: blocks = {}
blocks0 = json.dumps(blocks, sort_keys=True)
host = lambda u: re.sub(r'^https?://(www\.)?', '', u).split('/')[0]
BLOCK_CODES = ('HTTP 403', 'HTTP 429', 'HTTP 430', 'HTTP 503')
PROBE_H = 3
warns, run_blocked = [], set()
HG0 = 'https://www.hotgusa.com/search/%EC%99%84%EB%B3%B8'
hb = blocks.get('hotgusa.com')
if hb:
    lt = dt.datetime.fromisoformat(hb.get('last_try', hb['since'])); lt = lt if lt.tzinfo else lt.replace(tzinfo=KST)
    due_probe = (NOW - lt).total_seconds() / 3600 >= PROBE_H - 0.2 or '--probe' in args
    if not due_probe: run_blocked.add('hotgusa.com')
    use_pt = False   # 막혀 있으면 시험 요청 1번만(열리면 아래에서 큰 목록 추가)
for h_, b_ in blocks.items():   # 다른 사이트(지름알림 등)도 막힌 동안은 3시간마다 시험 요청 1번만
    if h_ == 'hotgusa.com': continue
    lt = dt.datetime.fromisoformat(b_.get('last_try', b_['since'])); lt = lt if lt.tzinfo else lt.replace(tzinfo=KST)
    if (NOW - lt).total_seconds() / 3600 < PROBE_H - 0.2 and '--probe' not in args: run_blocked.add(h_)
# 지름알림 검색: '완본체'는 매시간, 제목에 '완본체'가 없는 글용 키워드 1개는 돌아가며(한 회차 2번 요청)
JKW = ['게이밍 PC', '조립PC', '본체', 'X3D', '9070', '5070', '5060', '14400F', '7500F']
jkw = JKW[(NOW.timetuple().tm_yday * 24 + NOW.hour) % len(JKW)]
JQ = lambda k: JA + '/search?keyword=' + __import__('urllib.parse').parse.quote(k)
jobs = [*([(hotgusa, (PT,))] if use_pt else []),
        (hotgusa, (HG0,)),   # '완본' 검색(완본체·완본 모두 잡힘). 막힌 동안의 시험 요청도 이것
        *[(hotgusa, ('https://www.hotgusa.com/search/' + __import__('urllib.parse').parse.quote(k),)) for k in kws],
        (jirum, (JQ('완본체'),)), (jirum, (JQ(jkw),)),
        (rss, ('https://www.ppomppu.co.kr/rss.php?id=ppomppu', '뽐뿌')),
        (rss, ('https://bbs.ruliweb.com/market/board/1020/rss', '루리웹')),
        (hds, (HDS,))]   # 뽐뿌·루리웹 RSS 뒤에 둬서 같은 글이면 원 RSS 쪽 항목을 씀
reopened = False
while jobs:
    f, a = jobs.pop(0); h_ = host(a[0])
    if h_ in run_blocked: continue
    try:
        f(*a)
        if h_ in blocks:      # 막혔던 사이트가 다시 열림 → 기록 지우고 큰 목록으로 빈틈 메우기
            b_ = blocks.pop(h_); reopened = True
            warns.append(f"{h_} 다시 열림({b_['since'][5:16].replace('T', ' ')}부터 막혔던 것). 큰 목록으로 그 사이 글을 다시 받음")
            if h_ == 'hotgusa.com': jobs.insert(0, (hotgusa, (PT,)))
    except Exception as e:
        if 'HTTP 000' in str(e):   # 응답 없음(시간 초과)은 20~40초 뒤 한 번만 다시(차단 응답 403·429 등은 다시 안 함)
            time.sleep(random.uniform(20, 40))
            try: f(*a); continue
            except Exception as e2: e = e2
        # 응답 없음이 6시간 넘게 이어지면(2026-12-24부터 루리웹 RSS) 차단과 같게 보고 3시간마다 1번만 시험해요. 가끔 한두 번 응답 없는 건 전처럼 오류로만 셈.
        ck = (_c0.get(a[0]) or {}).get('checked')
        dead = 'HTTP 000' in str(e) and ck and (NOW - dt.datetime.fromisoformat(ck)).total_seconds() > 6 * 3600
        if dead or any(c in str(e) for c in BLOCK_CODES):
            run_blocked.add(h_)
            b_ = blocks.setdefault(h_, {'since': NOW.isoformat(timespec='minutes')})
            b_.update(last_try=NOW.isoformat(timespec='minutes'), last='응답 없음' if dead else str(e).split(' ', 1)[1][:60], tries=b_.get('tries', 0) + 1)
            continue
        errs.append(str(e)[:120])
# 펨코·쿨엔 목록(2026-12-30): 핫딜시트에 없는 두 곳은 지름알림이 막히면 통째로 빠져서, 3시간마다와 회차 시각(7·12·18시)에 Parallel로 제목 검색 화면을 읽어요(안 되면 네이버 검색). tools/list_extra.py
LX = {'fm': ('펨코', 'https://www.fmkorea.com/{}', ['조립', '게이밍'], 24_000_000), 'ce': ('쿨엔', 'https://coolenjoy.net/bbs/jirum/{}', ['PC', '게이밍'], 4500)}   # 마지막 값: 네이버 결과에서 최근(약 8일)으로 볼 글 번호 폭
LXOK = set()
try:
    sys.path.insert(0, os.path.join(REPO, 'tools') if REPO else os.path.join(HERE, 'github', 'tools'))
    import list_extra as LXM
except Exception as e: LXM = None; warns.append(f'펨코·쿨엔 목록 모듈 못 불러옴: {str(e)[:60]}')
for s_, (nm, fmt_, kw2, width) in (LX.items() if LXM else ()):
    key_ = LXM.FM if s_ == 'fm' else LXM.CE
    last_ = (_c0.get(key_) or {}).get('checked'); age_ = (NOW - dt.datetime.fromisoformat(last_)).total_seconds() / 3600 if last_ else 99
    if age_ < 2.7 and not (NOW.hour in (7, 12, 18) and age_ > 0.7): LXOK.add(nm); continue
    ids_ = [int(x) for x in re.findall(r'fmkorea\.com/(\d{11})"' if s_ == 'fm' else r'coolenjoy\.net/(\d{7})"', open(SEEN, encoding='utf-8').read())] if os.path.exists(SEEN) else []
    for i_, kw_ in enumerate(['완본체', kw2[NOW.hour // 3 % len(kw2)]]):   # 한 사이트에 2번(완본체 + 돌아가며 1개)
        try: how, got_, note_ = LXM.read(s_, kw_, NOW, max(ids_, default=0) - width)
        except Exception as e: warns.append(f'{nm} 목록 못 읽음({kw_}): {str(e)[:150]}'); break
        if i_ == 0: LXOK.add(nm)
        for r_ in got_:
            items.append(dict(link=fmt_.format(r_['id']), price=r_['price'], title=r_['title'], at=r_['at'], date=r_['at'][:10] or TODAY.isoformat(), src=f'{nm} 검색({how})', age='', list=key_, mall=r_['mall']))
        print(f'{nm} 목록({how}, {kw_}): {len(got_)}건' + (f' · {note_}' if note_ else ''))
        if how != 'Parallel': break   # 네이버는 검색어와 상관없이 한 번에 다 찾음
MISS = [n for n in ('펨코', '쿨엔') if n not in LXOK]
for h_, b_ in blocks.items():
    warns.append(f"{h_} 접속 차단 중({b_['since'][5:16].replace('T', ' ')}부터, {b_.get('last', '')}). {PROBE_H}시간마다 1번만 다시 시험"
                 + ((". 지름알림이 아카·펨코·퀘존·쿨엔 글을 대신 모으는 중(조드 글은 빠짐)" if any(it['src'].startswith('지름알림') for it in items)
                     else ". 핫딜시트가 아카·퀘존, Parallel·네이버 검색이 펨코·쿨엔 글을 대신 모으는 중(" + '·'.join(MISS + ['조드']) + " 글은 빠짐)" if any(it['src'].startswith('핫딜시트') for it in items)
                     else ". 아카·펨코·퀘존·쿨엔·조드 글은 자동 수집이 안 돼 집 PC 앱 브라우저로 직접 확인 필요") if h_ == 'hotgusa.com' else '. 핫딜시트가 루리웹 글을 대신 모으는 중' if h_ == 'bbs.ruliweb.com' else ''))
if json.dumps(blocks, sort_keys=True) != blocks0 and not DRY:
    json.dump(blocks, open(BLK_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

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
LBL = lambda L: '펨코 검색' if 'fmkorea' in L else '쿨엔 검색' if 'coolenjoy' in L else '핫딜시트 RSS' if 'hotdealsheet' in L else ('지름알림 검색 ' + __import__('urllib.parse').parse.unquote(L.split('keyword=', 1)[1])) if 'jirum-alarm' in L else '핫구사 조립PC' if 'price-trend' in L else ('핫구사 검색 ' + __import__('urllib.parse').parse.unquote(L.rsplit('/', 1)[1])) if 'search' in L else '뽐뿌 RSS' if 'ppomppu' in L else '루리웹 RSS'
gaps, newcur = [], {}
for L in sorted({it['list'] for it in items}):
    ats = sorted(it['at'] for it in items if it['list'] == L and it.get('at'))
    if not ats: continue
    prev = cursor.get(L, {})
    newcur[L] = dict(newest=max(ats[-1], prev.get('newest', '')), oldest_on_page=ats[0], count=len(ats), checked=NOW.isoformat(timespec='seconds'))
    if prev.get('newest') and ats[0] > prev['newest'] and 'ppomppu' not in L:   # 뽐뿌 RSS(전체 게시판 10건)는 자주 비지만 핫구사 목록이 뽐뿌 글도 모아 보완해서 경고 안 함(2026-11-30)   # 뽐뿌 RSS(10건)는 쉼 뒤엔 당연히 비고 핫구사 큰 목록이 메움
        gaps.append(f"{LBL(L)}: 목록이 {ats[0][:16]}까지만 있어 지난번({prev['newest'][:16]}) 이후 글 일부를 못 봤을 수 있음" + (' (뽐뿌는 전체 게시판 RSS라 짧음, 핫구사 목록이 뽐뿌 글도 모아 보완)' if 'ppomppu' in L else ''))
def is_new(k, it):
    if k in seen: return False
    # 키워드 검색 목록은 돌아가며 처음 받는 경우가 있어 예전 글이 새 글로 잡힐 수 있어요(2026-11-29, 10월 28일 조드 글). 10일 넘은 글은 새 글로 안 봐요.
    if it.get('at') and it['at'][:10] < (NOW - dt.timedelta(days=10)).date().isoformat(): return False
    p = cursor.get(it['list'], {}).get('newest')
    return not (p and it.get('at') and it['at'] < (dt.datetime.fromisoformat(p) - dt.timedelta(days=3)).isoformat())
new = [it for k, it in uniq.items() if is_new(k, it)]
JIDS = {norm(it['link']): it['jid'] for it in items if it.get('jid')}   # 핫구사·RSS로 먼저 잡힌 글도 지름알림 상품 번호를 붙여 둠(본문 대신 읽기용)
for it in new:
    if norm(it['link']) in JIDS: it['jid'] = JIDS[norm(it['link'])]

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
MULTI = re.compile(r'\d\s*종|\d\s*가지|모음|모둠|라인업|가격별|추천\s*\d|다수|여러|기획전|특가전|할인전|골라|택\s*1|(?:^|[\s,)\]])외(?:$|[\s\d(])|라이브', re.I)
CPUS_RE = None   # parse()에서 C(CPU 목록)로 채움
BAD = re.compile(r'반본체|노트북|랩탑|미니\s*PC|알리|리퍼|TUF\s*(?:게이밍\s*)?[AF]\d{2}|게이밍\s*A1[4-8]\b|니트로\s*V|빅터스|Victus|레기온|Legion|스트릭스\s*G\d{2}|갤럭시\s*북|그램\s*\d', re.I)   # 인치·노트북 모델명도 노트북으로 봄                       # 항상 제외
SOFT = re.compile(r'모니터|키보드|마우스|의자|그래픽카드 단품|단품|\d{2}(?:\.\d)?\s*인치', re.I)            # 완본·본체 글자나 CPU+GPU가 없을 때만 제외('완본체+모니터 증정'은 남김)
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
    gbs = [int(x) for x in re.findall(r'(?<!\d)(\d{1,3})\s*G(?:B)?(?![A-Z])', re.sub(r'D(?:DR)?[45]', '|', t.upper()))]   # 'D4 16G'·'DDR5 32GB'가 416·532로 읽히지 않게
    ram = 32 if any(g in (32, 48, 64) for g in gbs) else (None if not gbs or all(g in (8, 12, 16) for g in gbs) and len(gbs) == 1 and gpu and '16G' in T else (min(gbs) if gbs else None))
    if ram is None and gbs == [16] and gpu in ('9070XT', '5070TI', '5080', '9070', '5060TI16', '9060XT'): ram = 'unk'   # 16GB가 VRAM일 수 있음
    rt = 'D4' if 'DDR4' in T or (cpu in ('14400F', '12400F', '13400F', '13500') and 'DDR5' not in T) else 'D5'
    return cpu, gpu, ram, rt
GPU_RE = r'(?:50[5-9]0|90[67]0|40[6-8]0)(?:\s*(?:TI|XT|GRE|SUPER))?'
ngpu = lambda t: len(set(re.findall(GPU_RE, t.upper().replace(' ', ''))))
def ncpu(t):   # 제목에 서로 다른 CPU가 몇 개인지(긴 이름부터 지워 가며 셈: 7500X3D 안의 7500 중복 방지)
    T = t.upper().replace(' ', ''); n = 0
    for c in sorted(C, key=len, reverse=True):
        if len(c) >= 4 and c in T: n += 1; T = T.replace(c, '|')
    return n
rows, skipped, multis, unclear = [], [], [], []
for it in new:
    t = it['title']
    cpu, gpu, ram, rt = parse(t)
    pc = bool(re.search(r'완본|본체', t)) or bool(cpu and gpu)      # '완본'이 없어도 CPU+GPU가 같이 있으면 완본체 딜로 봄
    if BAD.search(t) and re.search(r'완본|완제', t) and re.search(r'반본체', t) and not re.search(r'노트북|알리', t):   # '반본체 ~ 완본체까지' 같은 모음 안내글
        if postno(it['link']) not in KNOWN: it['multi'] = True; multis.append(it)
        else: skipped.append(it)
        continue
    if BAD.search(t) or (SOFT.search(t) and not pc) or not (pc or PCW.search(t)): skipped.append(it); continue
    if postno(it['link']) in KNOWN: it['known'] = True; skipped.append(it); continue
    if MULTI.search(t) or ngpu(t) > 1 or ncpu(t) > 1: it['multi'] = True; multis.append(it); continue
    if isinstance(ram, int) and ram < 32: skipped.append(it); continue
    if LOWGPU.search(t.upper().replace(' ', '')) and not gpu: skipped.append(it); continue   # 5060·3050·9060(비XT) 등 기준 미달 GPU
    if not it['price'] and it.get('jid') and pc:   # 지름알림 목록에 가격이 없음('가격별상이' 등) → 확인 필요
        it['why'] = '목록에 가격 없음(가격별 상이 등)'; unclear.append(it); continue
    if not cpu or not gpu:
        if 80 <= it['price'] <= 450: it['why'] = 'CPU·GPU가 제목에 없음'; unclear.append(it)
        else: skipped.append(it)
        continue
    if not 80 <= it['price'] <= 450: skipped.append(it); continue
    it.update(cpu=cpu, gpu=gpu, ram=rt, ramgb=ram)
    # VRAM 불명(2026-11-30 사용자 요청): 5060 Ti·9060 XT는 8GB·16GB가 있는데 제목에 용량이 없으면 두 경우를 다 채점해 높은 쪽으로 후보를 정해요.
    if gpu in ('5060TI', '9060XT') and not re.search(r'(?:5060TI|9060XT)\S{0,6}(?:8|16)G', t.upper().replace(' ', '')): it['gpu_alt'] = {'5060TI': '5060TI16', '9060XT': '9060XT8'}[gpu]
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
    if r.get('gpu_alt'):   # 다른 VRAM으로도 채점해 높은 쪽을 점수로 쓰고, 낮은 쪽은 기준 설명에 남겨요
        g0, s0, b0 = r['gpu'], r['score'], r['base']; r['gpu'] = r['gpu_alt']; s1, b1 = v5(r)
        lab = lambda g: '16GB' if g in ('5060TI16', '9060XT') else '8GB'
        if s1 > s0: r['score'], r['base'] = s1, f"{b1} (VRAM 제목에 없음: {lab(r['gpu'])}면 {s1}점, {lab(g0)}면 {s0}점)"
        else: r['gpu'] = g0; r['base'] = f"{b0} (VRAM 제목에 없음: {lab(g0)}면 {s0}점, {lab(r['gpu_alt'])}면 {s1}점)"
        r['why_v'] = 'VRAM 용량이 제목에 없음'
        r['pi'] = pi(r)
rows.sort(key=lambda r: -r['score'])
cand = [r for r in rows if r['score'] >= 70]
for r in cand:
    if r.get('why_v'): r['why'] = f"제목 기준 70점 이상(VRAM 불명, 높은 쪽 {r['score']}점)"
for r in rows:
    if r['ramgb'] in ('unk', None) and r['score'] >= 60: r['why'] = '램 용량이 제목에 없음'; unclear.append(r)
for m in multis: m['why'] = '모음글(구성별 가격 확인 필요)'
# 같은 딜 묶기(2026-12-04 사용자 승인): 같은 딜이 여러 커뮤니티(아카·펨코·퀘존 등)에 올라오면 한 줄로 묶고 나머지 링크는 dups에 둬요.
# 기준: 올린 시각 48시간 이내 + 가격 ±1% 이내 + (CPU·GPU가 제목에 있으면 둘 다 같음, 없으면 제목이 75% 이상 비슷). 판매처가 둘 다 있으면 같아야 함.
import difflib
def _t(x):
    try: return dt.datetime.fromisoformat(str(x)).replace(tzinfo=None) if x else None
    except Exception: return None
_tn = lambda t: re.sub(r'[\s\[\]()/+,._-]|[\d,]+원', '', str(t).upper())
def same_deal(a, b):
    if norm(a['link']) == norm(b['link']): return True
    ta, tb = _t(a.get('at') or a.get('added')), _t(b.get('at') or b.get('added'))
    if ta and tb and abs((ta - tb).total_seconds()) > 48 * 3600: return False
    pa, pb = float(a.get('price') or 0), float(b.get('price') or 0)
    if not pa or not pb or abs(pa - pb) > 0.01 * max(pa, pb): return False
    if a.get('mall') and b.get('mall') and a['mall'] != b['mall']: return False
    (ca, ga), (cb, gb) = parse(a.get('title') or '')[:2], parse(b.get('title') or '')[:2]
    if ca and ga and cb and gb: return (ca, ga) == (cb, gb)
    return difflib.SequenceMatcher(None, _tn(a.get('title')), _tn(b.get('title'))).ratio() >= 0.75
def add_dup(keepr, other):
    d = keepr.setdefault('dups', [])
    for u in [other['link']] + list(other.get('dups') or []):
        if norm(u) != norm(keepr['link']) and norm(u) not in {norm(x) for x in d}: d.append(u)
def fold(lst, kept):   # lst에서 kept(이미 남긴 글)나 앞 글과 같은 딜은 빼고 그 글의 dups에 붙임
    out = []
    for it in lst:
        k = next((x for x in kept + out if same_deal(x, it)), None)
        if k is not None: add_dup(k, it)
        else: out.append(it)
    return out
rows = fold(rows, []); multis = fold(multis, rows)
in_rows = {norm(r['link']) for r in rows}   # 램 용량 불명 글은 rows에도 있어서, 전에는 자기 자신과 '같은 딜'로 묶여 확인 대기열에서 빠졌음(2026-12-30 고침)
unclear = [u for u in unclear if norm(u['link']) in in_rows] + fold([u for u in unclear if norm(u['link']) not in in_rows], rows + multis)
rows.sort(key=lambda r: -r['score']); cand = [r for r in rows if r['score'] >= 70]
review = [dict(r, why=r.get('why', '제목 기준 70점 이상')) for r in cand] + multis + [u for u in unclear if u not in cand]

# ---- 5. 확인 대기열·Claude 호출 시점 ----
# 수집은 자주(매시간), 회차 요약·Claude 호출은 하루 세 번(아침 7시·정오·저녁 6시 회차, 2026-12-12 사용자 요청)만 모아서 해요. 단 제목 기준 75점 이상이면 바로 처리해요.
# state 파일: pending.json(다음 회차에 볼 확인 필요 글), manual_check.json·직접확인-목록.md(본문이 막혀 사람이 볼 글), slots.json(회차 처리 날짜), acc.json(회차 사이 누적 통계)
STD = os.path.dirname(SEEN)
def jload(f, d):
    try: return json.load(open(os.path.join(STD, f), encoding='utf-8'))
    except Exception: return d
def jsave(f, v): json.dump(v, open(os.path.join(STD, f), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
pending, manual, slots = jload('pending.json', []), jload('manual_check.json', []), jload('slots.json', {})
acc = jload('acc.json', {'since': NOW.isoformat(timespec='minutes'), 'new': 0, 'rows': [], 'errs': [], 'gaps': []})
had = {norm(q['link']) for q in pending + manual}
keep = lambda q: {k: q.get(k) for k in ('link', 'title', 'price', 'why', 'score', 'cpu', 'gpu', 'src', 'date', 'at', 'base', 'jid', 'mall', 'dups', 'gtry', 'gnext', 'ctry') if q.get(k) is not None}   # gtry·gnext: Gemini 재시도, ctry: Claude 재요청 횟수
for q in review:
    if norm(q['link']) in had: continue
    old = next((x for x in pending + manual if same_deal(x, q)), None)   # 이미 대기열·직접 확인 목록에 있는 같은 딜이면 링크만 붙임
    if old is not None: add_dup(old, q); continue
    pending.append(dict(keep(q), added=NOW.isoformat(timespec='minutes')))
SLOT_AT = {'아침': (7, 0), '낮': (12, 0), '저녁': (18, 0)}     # 매시 23분 실행 기준 7:23·12:23·18:23쯤 요약 메일(사용자 요청 2026-12-12)
# 지금 시각에 해당하는 가장 최근 회차만 봐요(앞 회차가 오류로 빠졌으면 그 내용은 acc.json에 쌓여 다음 회차 요약에 들어가요).
cur_slot = ([n for n, (h, m) in SLOT_AT.items() if NOW >= NOW.replace(hour=h, minute=m, second=0)] or [None])[-1]
due = [n for n in SLOT_AT if cur_slot and list(SLOT_AT).index(n) <= list(SLOT_AT).index(cur_slot) and slots.get(n) != str(TODAY)] if cur_slot and slots.get(cur_slot) != str(TODAY) else []
if '--slot-now' in args: due = [SLOT]
due_slot = due[-1] if due else None
if not NOTIFY or DRY or SEED: due_slot = None          # 시험 실행(push)·dry·seed에서는 회차 처리 안 함
_rvc = {norm(r.get('link', '')) for r in jload('reviewed.json', []) if r.get('by') != 'Gemini'}   # Claude가 이미 결과를 남긴 글은 대기열에서 빼요(재요청 중복 방지, 2026-12-17)
pending = [q for q in pending if norm(q['link']) not in _rvc]
urgent = [q for q in pending if (q.get('score') or 0) >= 75]
process = (pending if due_slot else urgent) if NOTIFY and not DRY and not SEED else []   # 시험 실행에서는 대기열을 건드리지 않음
process = [q for q in process if not q.get('gnext') or q['gnext'] <= NOW.isoformat(timespec='minutes')]   # Gemini 재시도는 정한 시각 뒤에만

# ---- 6. 본문·이미지 모으기(Claude가 읽을 수 있게 review/글번호/ 아래에 저장) ----
SEL = [('arca.live', 'utf-8', '.article-content'), ('fmkorea.com', 'utf-8', '.rd_body'), ('quasarzone.com', 'utf-8', '.view-content'),
       ('ppomppu.co.kr', 'euc-kr', '.board-contents'), ('ruliweb.com', 'utf-8', '.view_content'), ('coolenjoy.net', 'utf-8', '#bo_v_con')]
BLOCKED, PER_SITE = set(), {}
MCP_N = [0, time.time()]
try:   # 막힌 본문 대신 읽기 도구(tools/mcp_read.py). 프로젝트 파일에선 github/tools/ 아래에 있음
    sys.path.insert(0, os.path.join(REPO, 'tools') if REPO else os.path.join(HERE, 'github', 'tools'))
    from mcp_read import read as MCP_READ
except Exception:
    MCP_READ = None
try:   # 사양 이미지 글자 읽기(tools/ocr_read.py, 2026-12-08 사용자 승인)
    import ocr_read as OCRM
except Exception:
    OCRM = None
def collect(q):
    from bs4 import BeautifulSoup
    no = postno(q['link']) or str(abs(hash(q['link'])))[:10]; d = os.path.join(OUT, 'review', no); os.makedirs(d, exist_ok=True)
    site = next((x for x in SEL if x[0] in q['link']), None); info = dict(q, dir=os.path.relpath(d, OUT), body='', images=[], fetch='')
    if site and site[0] not in BLOCKED and PER_SITE.get(site[0], 0) >= 5: info['fetch'] = '못 읽음: 사이트당 회차 한도(5글) 넘어 다음 회차로'; return info
    try:
        if not site: raise RuntimeError('본문을 읽을 수 없는 출처')   # 아래 except로 가서 같은 딜·지름알림으로 대신 읽기 시도
        if site[0] in BLOCKED: raise RuntimeError(f'이번 회차에 {site[0]}가 차단 응답을 줘서 더 요청 안 함')
        PER_SITE[site[0]] = PER_SITE.get(site[0], 0) + 1
        time.sleep(random.uniform(6, 12))     # 글 사이 6~12초
        r = subprocess.run(['curl', '-s', '-L', '-A', UA, '--max-time', '30', '-w', '\n%{http_code}', q['link']], capture_output=True)
        body, _, code = r.stdout.rpartition(b'\n')
        if code != b'200':
            if code in (b'403', b'429', b'430', b'503', b'000'): BLOCKED.add(site[0])
            raise RuntimeError('HTTP ' + code.decode())
        doc = BeautifulSoup(body.decode(site[1], 'replace'), 'html.parser'); b = doc.select_one(site[2])
        if not b: raise RuntimeError('본문 영역 없음(봇 확인 화면일 수 있음)')
        info['body'] = b.get_text('\n', strip=True)[:8000]
        imgs = [i.get('data-original') or i.get('data-src') or i.get('src') for i in b.select('img')]
        imgs = [('https:' + u if u.startswith('//') else u) for u in imgs if u and not u.startswith('data:')][:10]   # 이미지는 글당 10장까지
        for k, u in enumerate(imgs):
            fn = os.path.join(d, f'img{k:02d}' + (os.path.splitext(u.split('?')[0])[1][:5] or '.jpg'))
            time.sleep(random.uniform(1, 2.5))   # 이미지 사이 1~2.5초
            rr = subprocess.run(['curl', '-s', '-L', '-A', UA, '-e', q['link'], '--max-time', '30', '-o', fn, '-w', '%{http_code}', u], capture_output=True, text=True)
            if rr.stdout == '200' and os.path.getsize(fn) > 2000: info['images'].append(os.path.basename(fn))
            elif os.path.exists(fn): os.remove(fn)
        info['fetch'] = f"본문 {len(info['body'])}자, 이미지 {len(info['images'])}/{len(imgs)}장"; info['img_total'] = len(imgs)
        if OCRM and info['images']:   # 받은 이미지의 글자를 읽어 ocr.txt로 남겨요(Claude도 이걸 먼저 읽어 토큰 절약)
            txt, note = OCRM.ocr([os.path.join(d, f) for f in info['images']])
            info['ocr_note'] = note
            if txt.strip():
                open(os.path.join(d, 'ocr.txt'), 'w', encoding='utf-8').write(txt); info['fetch'] += f", {note} {len(txt)}자"
            else: info['fetch'] += f", {note}"
    except Exception as e:
        info['fetch'] = '못 읽음: ' + str(e)[:80]
    # 원 글이 막혔을 때(2026-12-04 추가): ① 같은 딜이 다른 커뮤니티에도 있으면 열리는 곳(지금은 루리웹)에서 읽고,
    # ② 그래도 없으면 지름알림 상품 화면의 본문 글·구성 요약을 대신 넣어요(원 글 이미지는 없어 부품은 미확인으로 둠).
    if not info['body'] and not q.get('_alt'):
        for alt in q.get('dups') or []:
            st = next((x for x in SEL if x[0] in alt), None)
            if not st or st[0] in BLOCKED or st[0] in ('arca.live', 'fmkorea.com', 'quasarzone.com', 'coolenjoy.net'): continue   # 러너에서 막히는 곳은 안 감
            sub = collect(dict(q, link=alt, _alt=True))
            if sub.get('body'):
                sub.update(link=q['link'], alt_link=alt, fetch=f"같은 딜의 다른 글({alt})에서 읽음: " + sub['fetch']); return sub
        # ③ 2026-12-08 사용자 승인: Parallel Search(web_fetch) → 안 되면 Exa(web_fetch_exa)로 원 글 글자를 대신 읽어요(회차당 4글·8분까지, 이미지 없음).
        if MCP_READ and MCP_N[0] < 4 and time.time() - MCP_N[1] < 480:
            MCP_N[0] += 1
            try:
                svc, txt = MCP_READ(q['link'])
                info['body'] = (f'[{svc} 대신 읽기: 러너에서 원 글이 막혀 {svc} 서버가 읽은 글자예요. 사양 이미지는 없어서 부품은 글자로 확인되는 만큼만 봐요.]\n' + txt[:8000])
                info['fetch'] = f"원 글 {info['fetch']} → {svc}로 대신 읽음(본문 {len(txt)}자, 이미지 없음)"; info['via'] = svc
                open(os.path.join(d, 'body.txt'), 'w', encoding='utf-8').write(f"{q['title']}\n{q['link']}\n가격 {q['price']}만, 사유: {q['why']}\n\n{info['body']}")
                return info
            except Exception as e:
                info['fetch'] += f" / Parallel·Exa도 못 읽음: {str(e)[:80]}"
        if q.get('jid') and 'jirum-alarm.com' not in BLOCKED:
            try:
                ji, gd = jirum_detail(q['jid'])
                txt = (ji.get('content') or '').strip()
                if txt or gd:
                    info['body'] = ('[지름알림 요약: 원 글이 아니라 지름알림(jirum-alarm.com)이 모은 본문 글과 구성 요약이에요. 사양 이미지는 없어요.'
                                    f" 판매처 {ji.get('mallName') or '-'}, 가격 {ji.get('price') or '-'}, 종료 {'예' if ji.get('isEnd') else '아니오'}]\n"
                                    + txt[:6000] + ''.join(f"\n- {a}: {b}" for a, b in gd))
                    info['fetch'] = f"원 글 {info['fetch']} → 지름알림 요약으로 대신 읽음(본문 {len(txt)}자, 이미지 없음, 부품 미확인)"; info['jirum'] = True
            except Exception as e:
                if any(c in str(e) for c in BLOCK_CODES + ('HTTP 000',)): BLOCKED.add('jirum-alarm.com')
                info['fetch'] += f" / 지름알림도 못 읽음: {str(e)[:60]}"
    open(os.path.join(d, 'body.txt'), 'w', encoding='utf-8').write(f"{q['title']}\n{q['link']}\n가격 {q['price']}만, 사유: {q['why']}\n\n{info['body']}")
    return info
# ---- 6-1. 이미지 OCR로 사양 확인(2026-12-08 사용자 승인) ----
# OCR 글자에서 CPU·GPU·VRAM·램 용량·DDR·보드 칩셋을 뽑아 제목(없으면 본문)과 느슨하게 비교해요. OCR 오인식이 있을 수 있어 "찾은 값끼리 다를 때만" 불일치로 봐요.
# 불일치거나 필요한 값을 못 찾으면 Secrets GEMINI_API_KEY가 있을 때 Gemini로 이미지를 다시 읽고(모델별 한도 오류면 다음 모델), 그래도 다르면 Claude 확인으로 넘겨요.
# 한 구성 글인데 사양이 확실히 정해지고 램 32GB 미만이거나 대략 점수가 65점 미만이면 Claude를 부르지 않아요(부품 미확인 감점 -8이 풀려도 75점 알림선에 못 미치는 선).
OCR_UPD, ocr_done = {}, []
VBASE = {'5060TI16': '5060TI', '9060XT8': '9060XT'}
def gcodes(T):   # 글자 안의 GPU 코드들(parse()와 같은 표기)
    out = []
    for m in re.finditer(GPU_RE, T):
        g = parse(m.group(0))[1]
        if g: out.append(VBASE.get(g, g))
    return list(dict.fromkeys(out))
def facts(text):
    T = '|'.join(l.upper().replace(' ', '') for l in text.splitlines())
    T = re.sub(r'(?<=\d)O(?=\d)|(?<=[A-Z]\d{2})O(?=M)', '0', T)   # OCR의 0/O 혼동(H61OM, 9O70)
    # CPU: 램 클럭(DDR5-5600, 5600MHz)·GPU 이름(RX 7600)이 숫자만 있는 CPU 코드(5600·7600 등)로 잡히지 않게 지우고, 숫자만인 코드는 라이젠·코어 글자 뒤에 있을 때만 셈
    cpus, R_ = [], re.sub(r'DDR\d-?\d{4,5}|\d{4,5}MHZ|PC\d-\d+|RTX\d{4}|RX\d{4}|GEN\d', '|', T)
    for c in sorted(C, key=len, reverse=True):
        if len(c) < 4: continue
        pat = (r'(?:라이젠|RYZEN|R[3579]|코어|CORE|I[3579])[^|]{0,12}?' if c.isdigit() else '') + re.escape(c) + r'(?![0-9A-Z])'
        if re.search(pat, R_): cpus.append(c); R_ = re.sub(re.escape(c), '|', R_)
    f = {'cpus': cpus, 'gpus': gcodes(T)}
    T2 = '|'.join(l.upper() for l in text.splitlines())   # VRAM은 띄어쓰기를 살려 봐요('D7 8GB'가 '78GB'로 붙지 않게)
    vr = set(int(x) for x in re.findall(r'(?:5060\s*TI|9060\s*XT)[^|]{0,40}?(?:\|[^|]{0,30}?)?(?<![\d.])(8|16)\s*G', T2))
    if len(vr) == 1: f['vram'] = vr.pop()
    tot = set(int(x) for x in re.findall(r'총(\d{2,3})G', T))
    tot |= {int(a) * int(b) for a, b in re.findall(r'(?<!\d)(8|16|24|32|48)G(?:B)?[X×*](\d)(?!\d)', T)}
    tot |= {int(a) for a, b, c in re.findall(r'(?<!\d)(16|24|32|48|64)GB?\((\d{1,2})G?B?[X×*](\d)\)', T)}
    if len(tot) == 1: f['ram'] = tot.pop()
    elif len(tot) > 1: f['ram_multi'] = sorted(tot)
    if ('DDR5' in T) != ('DDR4' in T): f['ddr'] = 'D5' if 'DDR5' in T else 'D4'
    bm = re.search(r'(A620|B650E?|B840|B850|X670E?|X870E?|B760|H610|H810|B860|Z790|Z890|H770)M?', T)
    if bm:
        line = next((l for l in T.split('|') if bm.group(1) in l), '')
        f['board'] = ('ASROCK ' if 'ASROCK' in line or '애즈락' in line else '') + bm.group(0)
    return f
def gfacts(g):   # Gemini 응답(configs 배열)을 facts 모양으로
    cf = (g or {}).get('configs') or []
    if len(cf) != 1: return {'multi_cfg': len(cf)} if cf else {}
    x = cf[0]; f = {}
    t = ' '.join(str(x.get(k) or '') for k in ('cpu', 'gpu')).upper().replace(' ', '')
    c = next((c for c in sorted(C, key=len, reverse=True) if c in t), None)
    if c: f['cpus'] = [c]
    gs = gcodes(t)
    if gs: f['gpus'] = gs
    for k, kk in (('vram_gb', 'vram'), ('ram_total_gb', 'ram')):
        try: f[kk] = int(x.get(k)) if x.get(k) else None
        except Exception: pass
    if str(x.get('ram_type') or '').upper() in ('DDR4', 'DDR5'): f['ddr'] = 'D' + str(x['ram_type'])[-1]
    if x.get('board'): f['board'] = str(x['board'])
    return {k: v for k, v in f.items() if v not in (None, [])}
def diff(ref, f):   # 찾은 값끼리 다른 것만
    out = []
    if ref['cpu'] and f.get('cpus') and ref['cpu'] not in f['cpus']: out.append(f"CPU 제목 {ref['cpu']} / 이미지 {','.join(f['cpus'])}")
    if ref['gpu'] and f.get('gpus') and VBASE.get(ref['gpu'], ref['gpu']) not in f['gpus']: out.append(f"GPU 제목 {ref['gpu']} / 이미지 {','.join(f['gpus'])}")
    if ref.get('vram') and f.get('vram') and ref['vram'] != f['vram']: out.append(f"VRAM 제목 {ref['vram']}GB / 이미지 {f['vram']}GB")
    if isinstance(ref['ram'], int) and f.get('ram') and ref['ram'] != f['ram']: out.append(f"램 제목 {ref['ram']}GB / 이미지 {f['ram']}GB")
    return out
def summ(f):
    return ' · '.join(x for x in [','.join(f.get('cpus', [])), ','.join(f.get('gpus', [])) + (f" {f['vram']}GB" if f.get('vram') else ''),
                                  f"램 {f['ram']}GB" if f.get('ram') else ('램 ' + '/'.join(map(str, f['ram_multi'])) + 'GB(여러 개)' if f.get('ram_multi') else ''),
                                  {'D4': 'DDR4', 'D5': 'DDR5'}.get(f.get('ddr'), ''), f"보드 {f['board']}" if f.get('board') else ''] if x.strip())
def ocr_decide(q):
    """True면 Claude 확인 없이 끝냄(OCR_UPD에 결과 기록). False면 Claude 큐에 남기고 q에 OCR 요약을 붙임."""
    d = os.path.join(OUT, q['dir']); p = os.path.join(d, 'ocr.txt')
    if not os.path.exists(p): return False
    ct, cg, cr, crt = parse(q['title'])
    if not (ct and cg):   # 제목에 없으면 본문 글자에서
        bt, bg, br, brt = parse(q.get('body', '')[:3000]); ct, cg = ct or bt, cg or bg
    T = q['title'].upper().replace(' ', '')
    vm = re.search(r'(?:5060TI|9060XT)\S{0,6}(8|16)G', T)
    ref = {'cpu': ct, 'gpu': cg, 'ram': cr if isinstance(cr, int) else None, 'vram': int(vm.group(1)) if vm else None}
    f = facts(open(p, encoding='utf-8').read()); src = 'OCR'
    bad = diff(ref, f)
    need = [k for k, ok in (('CPU', ref['cpu'] or len(f['cpus']) == 1), ('GPU', ref['gpu'] or len(f['gpus']) == 1), ('램', ref['ram'] or f.get('ram')),
                            ('VRAM', not (VBASE.get(ref['gpu'] or '', ref['gpu']) in ('5060TI', '9060XT')) or ref['vram'] or f.get('vram'))) if not ok]
    multi = bool(MULTI.search(q['title'])) or '모음' in q.get('why', '') or len(f['cpus']) > 1 or len(f['gpus']) > 1 or f.get('ram_multi')
    gnote = ''
    grv_on = bool(os.environ.get('GEMINI_API_KEY') and globals().get('GRV'))   # Gemini 1차 검토가 있으면 거기서 이미지까지 다 읽으니 여기선 따로 안 부름
    if (bad or need) and not multi and OCRM and not grv_on:
        imgs = [os.path.join(d, x) for x in q.get('images', [])]
        g, gnote = OCRM.gemini(imgs, q['title'])
        if g is not None:
            json.dump(g, open(os.path.join(d, 'gemini.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            gf = gfacts(g)
            if gf.get('multi_cfg'): multi = True
            else:
                f = dict(f, **gf); src = 'Gemini'; bad = diff(ref, f)
                need = [k for k in need if not ({'CPU': gf.get('cpus'), 'GPU': gf.get('gpus'), '램': gf.get('ram'), 'VRAM': gf.get('vram')}[k])]
    q['ocr'] = f"{src}: {summ(f) or '사양 글자 못 찾음'}" + (f" / 제목과 다름: {'; '.join(bad)}" if bad else '') + (f" / {gnote}" if gnote else '')
    if multi or bad or need:
        if grv_on and (bad or need): q['ocr'] += ' / ' + ('제목과 다름' if bad else '필요한 값(' + ','.join(need) + ') 못 읽음') + ' → Gemini 검토로'
        return False
    cpu = ref['cpu'] or f['cpus'][0]; gpu = ref['gpu'] or f['gpus'][0]; ram = ref['ram'] or f.get('ram')
    if gpu in ('5060TI', '9060XT', '5060TI16', '9060XT8'):
        v = ref['vram'] or f.get('vram'); g0 = VBASE.get(gpu, gpu); gpu = {('5060TI', 16): '5060TI16', ('9060XT', 8): '9060XT8'}.get((g0, v), g0)
    if not q.get('price') or cpu not in C or gpu not in G: return False
    if ram < 32:
        res = dict(why=f'이미지 사양 확인: 램 {ram}GB(32GB 미만)', score=None)
    else:
        r = dict(cpu=cpu, gpu=gpu, ram=f.get('ddr') or crt, price=q['price'], date=q.get('date') or str(TODAY), parts='')
        sc, base = v5(r)
        if sc >= 65: q['ocr'] += f' / 대략 {sc}점이라 Claude 확인'; return False
        # 사용자 의견(2026-12-08): 보드·SSD·파워처럼 채점에 필요한 부품은 OCR 요약에 없으니, Gemini를 쓸 수 있으면 넘겨서 부품까지 읽고 정식 채점해요.
        if os.environ.get('GEMINI_API_KEY') and 'GRV' in globals() and GRV: q['ocr'] += f' / 제목·OCR 기준 대략 {sc}점, 부품은 Gemini 검토로'; return False
        res = dict(why=f'이미지 사양 확인 후 대략 {sc}점(Claude 확인 생략)', score=sc, base=base + ' · 부품 미확인', cfg=f"{cpu}+{gpu}{' DDR4' if r['ram'] == 'D4' else ''}",
                   cpu=cpu, gpu=gpu, ram=r['ram'], pi=round(pi(r), 1))
    res['ocr'] = q['ocr']; OCR_UPD[norm(q['link'])] = res; ocr_done.append(dict(q, **res))
    return True
# ---- 6-2. Gemini 1차 검토(2026-12-08 사용자 방향: Claude 의존 줄이기, Claude를 몇 주 못 써도 돌게) ----
# 본문을 읽은 확인 필요 글은 Gemini가 구성·부품·가격을 뽑고 스크립트가 v6 정식 채점(tools/gemini_review.py).
#  - 제외 조건이거나 모든 구성이 67점 미만이면 Gemini 결과로 끝내고 state/reviewed.json에 by=Gemini로 남겨요(요약 페이지 전체 순위에 'Gemini 검토').
#  - 67점 이상(DB 비교에서 Gemini가 최대 약 2점 낮게 나와 여유)이거나 OCR과 Gemini가 다르게 읽으면 Claude 확인으로. 75점 이상이면 Claude를 기다리지 않고 바로 알림.
#  - Gemini 실패·한도 소진이나 이미지를 못 받았으면 대기열(pending)에 다시 넣어 5시간 뒤 다음 회차에 재시도(최대 6번), 그래도 안 되면 Claude로.
#  - Claude로 보낸 글은 state/claude_wait.json에 쌓고, reviewed.json에 결과가 없으면 저녁 회차마다 다시 보내요(최대 14번 ≈ 2주, 그 뒤엔 직접 확인 목록).
try:
    import gemini_review as GRV
    SCORER, INTEL_SET = GRV.load_scorer(VER); RULES = GRV.load_rules(VER)   # 기준표: data/parts_rules.json(프로젝트 파일에선 github/data/)
except Exception as e:
    GRV = None; print('경고: Gemini 검토 모듈 못 불러옴', str(e)[:80])
retry, gdone, galert, unk_seen = [], [], [], []
GLINE = 67   # 이 점수 이상이면 Gemini 결과로 끝내지 않고 Claude 확인
def gemini_stage(qs):
    out = []
    for q in qs:
        if q.get('ctry'): q['why'] = f"Claude 확인 다시 요청({q['ctry']}번째): {q.get('why', '')}"; out.append(q); continue   # 이미 Gemini가 본 글
        if not (GRV and OCRM and os.environ.get('GEMINI_API_KEY')): out.append(q); continue
        d = os.path.join(OUT, q['dir'])
        try: res, note = GRV.review(q, d, OCRM.call, OCRM.img_parts, parse, SCORER, INTEL_SET, TODAY, RULES, LOWGPU)
        except Exception as e: res, note = None, f'Gemini 검토 오류 {type(e).__name__}: {str(e)[:60]}'   # 글 하나 때문에 회차 전체가 멈추지 않게(2026-12-11 저녁 회차가 Pillow 없음으로 멈춤)
        n = (q.get('gtry') or 0) + 1
        later = lambda why: retry.append(dict(keep(q), gtry=n, gnext=(NOW + dt.timedelta(hours=5)).isoformat(timespec='minutes'), why=why, added=NOW.isoformat(timespec='minutes')))
        if res is None:
            if n < 6: later(f"Gemini 재시도 {n}번째({note}): {q.get('why', '')[:60]}"); continue
            q['why'] = f"Gemini {n}번 실패({note}) → Claude: {q.get('why', '')}"; out.append(q); continue
        rows = [r for r in res['rows'] if r.get('score') is not None and not r.get('skip')]
        best = max(rows, key=lambda r: r['score']) if rows else None
        for r in res['rows']:
            for kind, name, how in r.get('unknown') or []: unk_seen.append(dict(kind=kind, name=name, how=how, link=q['link']))
        need_claude = any(r.get('need_claude') for r in res['rows'])
        opt = max([r.get('opt', r['score']) for r in rows] or [0])   # 기준표에 없는 부품을 가장 좋게 봤을 때
        img_miss = (q.get('img_total') or 0) > 0 and not q.get('images')
        if img_miss and n < 4 and (best is None or best['score'] >= 60): later(f"이미지 못 받음, {n}번째 재시도(Gemini 글자 기준 {best['score'] if best else '-'}점)"); continue
        conflict = ''
        if best and len(res['rows']) == 1 and os.path.exists(os.path.join(d, 'ocr.txt')):
            f = facts(open(os.path.join(d, 'ocr.txt'), encoding='utf-8').read())
            conflict = '; '.join(diff({'cpu': best['cpu'], 'gpu': best['gpu'], 'ram': int(best['ramgb']) if best.get('ramgb') else None,
                                       'vram': 16 if best['gpu'] in ('5060TI16', '9060XT') else 8 if best['gpu'] in ('5060TI', '9060XT8') else None}, f))
        q['gres'] = (f"{note}: " + (f"제외({res['excluded']})" if res['excluded'] else ' / '.join(f"{r.get('name') or ''} " + (f"{r['cpu']}+{r['gpu']} {r['price']}만 → " if r.get('cpu') else '') + (r.get('skip') or f"{r['score']}점" + (f"(모르는 부품 포함, 최대 {r['opt']}점)" if r.get('opt', r['score']) > r['score'] else ''))
                     for r in res['rows']) or '구성 못 읽음') + (f" / OCR과 다름: {conflict}" if conflict else ''))[:600]
        # Claude 기준선 67점: DB 딜 6건 비교(2026-12-08)에서 Gemini 추출 점수가 Claude보다 최대 약 2점 낮게 나와서 3점 여유를 둬요.
        if (best and best['score'] >= GLINE) or opt >= GLINE or conflict or need_claude or (not res['excluded'] and not res['rows']):
            if best and best['score'] >= 75 and not conflict: galert.append(dict(q, gbest=best))
            q['why'] = (f"Gemini 1차 {best['score']}점 → Claude 최종 확인" if best and best['score'] >= GLINE else f"모르는 부품 포함 최대 {opt}점 → Claude 확인" if opt >= GLINE
                        else 'Gemini·OCR이 다르게 읽음' if conflict else '성능 지수 표에 없는 CPU·GPU' if need_claude else 'Gemini가 구성을 못 읽음') + f" ({q.get('why', '')[:40]})"
            out.append(q); continue
        r = best or {}
        ent = {'checked': NOW.isoformat(timespec='minutes'), 'by': 'Gemini', 'link': q['link'], 'title': q['title'], 'cpu': r.get('cpu'), 'gpu': r.get('gpu'),
               'ram': {'D4': 'DDR4'}.get(r.get('ram'), 'DDR5') if r else None, 'pi': round(r['pi'], 1) if r.get('pi') else None, 'shop': r.get('shop') or q.get('mall') or '',
               'price': r.get('price'), 'score': r.get('score'),
               'note': ('제외: ' + res['excluded'] if res['excluded'] else f"{r.get('base', '')} · 체감가 {r.get('basis', '')} · {r.get('tags', '')}" + (' · 기준표에 없는 부품 포함(추정)' if r.get('unknown') else '')) + ' · Gemini 1차 검토(Claude 확인 안 함)',
               'parts': r.get('parts', '')[:300], 'cmts': '', 'all': q['gres']}
        if not rows and not res['excluded']: ent['note'] = '조건 미달: ' + '; '.join(x.get('skip', '') for x in res['rows'])[:200] + ' · Gemini 1차 검토'
        gdone.append(ent)
        OCR_UPD[norm(q['link'])] = dict(why=ent['note'][:120], score=ent['score'], ocr=q['gres'][:200], **({'base': r.get('base', ''), 'cfg': f"{r['cpu']}+{r['gpu']}"} if r else {}))
    return out
queue, blocked = [], []
if process and not DRY and not SEED:
    import shutil; shutil.rmtree(os.path.join(OUT, 'review'), ignore_errors=True)
    later = set()
    for q in process[:15]:
        info = collect(q)
        print('   수집:', postno(q['link']), info['fetch'])
        if '회차 한도' in info['fetch']: later.add(norm(q['link'])); continue   # 다음 회차에 다시
        (queue if info.get('body') else blocked).append(info)
    done = {norm(q['link']) for q in process[:15]} - later
    pending = [q for q in pending if norm(q['link']) not in done]
    for b in blocked:
        manual.append(dict(keep(b), added=NOW.isoformat(timespec='minutes'), fetch=b['fetch']))
    queue = [q for q in queue if not ocr_decide(q)]   # 이미지로 사양이 확실히 정해져 낮은 글은 Claude 확인 생략
    queue = gemini_stage(queue)                         # Gemini 1차 검토로 끝낼 수 있는 글은 Claude 확인 생략
    pending += retry
    if queue: json.dump(queue, open(os.path.join(OUT, 'review', 'queue.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
manual = [m for m in manual if postno(m['link']) not in KNOWN]   # 본문 확인 후 제외·DB 반영된 글은 목록에서 빠짐
# Claude 확인 대기(state/claude_wait.json): Claude가 결과(reviewed.json)를 남기면 빠지고, 안 남기면 저녁 회차마다 다시 요청(최대 14번), 그 뒤엔 직접 확인 목록으로.
reviewed = jload('reviewed.json', []) if not DRY and not SEED else []
rv_links = {norm(r.get('link', '')) for r in reviewed if r.get('by') != 'Gemini'}
cwait = jload('claude_wait.json', [])
cwait = [c for c in cwait if norm(c['link']) not in rv_links and postno(c['link']) not in KNOWN]
for q in queue:
    if not any(norm(c['link']) == norm(q['link']) for c in cwait):
        cwait.append(dict(keep(q), sent=NOW.isoformat(timespec='minutes'), gres=q.get('gres', ''), ctry=q.get('ctry') or 0))
    else:
        for c in cwait:
            if norm(c['link']) == norm(q['link']): c['sent'] = NOW.isoformat(timespec='minutes')
if due_slot == '저녁' and NOTIFY and not DRY and not SEED:
    old = (NOW - dt.timedelta(hours=20)).isoformat(timespec='minutes'); inq = {norm(x['link']) for x in pending}
    for c in list(cwait):
        if c.get('sent', '') > old or norm(c['link']) in inq: continue
        if (c.get('ctry') or 0) >= 14:
            manual.append(dict(keep(c), why='Claude 확인 2주 대기: ' + str(c.get('why', ''))[:60], added=NOW.isoformat(timespec='minutes'))); cwait.remove(c)
        else:
            pending.append(dict(keep(c), ctry=(c.get('ctry') or 0) + 1, added=NOW.isoformat(timespec='minutes')))   # 다음 회차(낮)에 본문 다시 받아 Claude에게
if not DRY and not SEED:
    reviewed += [g_ for g_ in gdone if norm(g_['link']) not in {norm(r.get('link', '')) for r in reviewed}]
    jsave('reviewed.json', reviewed); jsave('claude_wait.json', cwait)
    if unk_seen:   # 기준표에 없는 부품(요약 페이지 직접 확인 탭). data/parts_rules.json이나 verify.py에 넣으면 다음부터 정식 점수
        up = jload('unknown_parts.json', [])
        for u in unk_seen:
            o = next((x for x in up if x['kind'] == u['kind'] and x['name'] == u['name']), None)
            if o is None: o = dict(kind=u['kind'], name=u['name'], how=u['how'], n=0, first=NOW.isoformat(timespec='minutes'), links=[]); up.append(o)
            o['n'] += 1; o['last'] = NOW.isoformat(timespec='minutes'); o['how'] = u['how']
            if u['link'] not in o['links']: o['links'] = (o['links'] + [u['link']])[-5:]
        jsave('unknown_parts.json', up[-300:])

# ---- 7. 출력 ----
fmt = lambda r: f"{r['score']}점 {r['cpu']}+{r['gpu']}{' DDR4' if r['ram']=='D4' else ''}{' (램 용량 제목에 없음)' if r['ramgb'] in ('unk', None) else ''} {r['price']:.1f}만 | {r['title'][:60]} | {r['base']} | 부품 미확인 | {r['link']}"
status = 'ERROR' if len(errs) >= 3 or (errs and not items) else 'REVIEW' if queue else 'LOW' if rows else 'NONE'
print('STATUS', status)
print(f"회차 {TODAY} {due_slot or SLOT}{'' if due_slot else '(중간 수집)'}, 목록 {len(items)}건(중복 제거 {len(uniq)}), 새 글 {len(new)}건, 새 32GB 완본체 {len(rows)}건, 70점+ 후보 {len(cand)}건, 확인 대기 {len(pending)}건, 직접 확인 목록 {len(manual)}건")
for r in rows[:8]: print(' -', fmt(r))
for q in review: print(' - 확인 필요(대기열에 추가):', q['why'], '|', f"{q['price']:.1f}만", '|', q['title'][:60], '|', q['link'])
for q in queue: print(' - Claude 확인:', q['why'], '|', f"{q['price']:.1f}만", '|', q['title'][:60], '|', q['link'], '|', q['fetch'] + (' | ' + q['ocr'] if q.get('ocr') else '') + (' | ' + q['gres'] if q.get('gres') else ''))
for q in gdone: print(' - Gemini 검토로 끝냄(Claude 생략):', q['score'], '|', f"{q['price'] or 0:.1f}만" if q.get('price') else '-', '|', q['title'][:60], '|', q['link'], '|', q['note'][:120])
for q in retry: print(' - 나중에 다시(Gemini):', q['why'][:100], '|', q['title'][:60], '|', q['link'])
for q in ocr_done: print(' - 이미지 OCR로 확인(Claude 생략):', q['why'], '|', f"{q['price']:.1f}만", '|', q['title'][:60], '|', q['link'], '|', q['ocr'])
for q in blocked: print(' - 직접 확인 필요(본문 막힘):', q['why'], '|', f"{q['price']:.1f}만", '|', q['title'][:60], '|', q['link'])
if errs: print('오류:', '; '.join(errs))
for w_ in warns: print('경고:', w_)
for L, c in newcur.items(): print(f"수집 범위: {LBL(L)} {c['oldest_on_page'][:16]} ~ {c['newest'][:16]} ({c['count']}건)")
for g_ in gaps: print('빈틈 경고:', g_)

# ---- 8. 상태 저장 ----
if SEED:
    json.dump(sorted(seen | set(uniq)), open(SEEN, 'w'), ensure_ascii=False); json.dump(dict(cursor, **newcur), open(CUR, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('seen 초기화', len(seen | set(uniq))); sys.exit(0)
if DRY: sys.exit(0)
if status != 'ERROR':
    json.dump(sorted(seen | set(uniq)), open(SEEN, 'w'), ensure_ascii=False); json.dump(dict(cursor, **newcur), open(CUR, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if rows and CANDS and os.path.exists(CANDS):
        cs = json.load(open(CANDS, encoding='utf-8'))
        for r in rows:
            cs.append([r['date'], f"{r['src']} {r['link']}", r['cpu'], r['gpu'] + ('8' if r['gpu'] == '5060TI' else ''), round(r['price'], 3),
                       dict(board=5, spec=0, pen=-8, **({'ddr4': True} if r['ram'] == 'D4' else {})), f"정기수집 {TODAY} 스크립트, 제목 기준, 부품 미확인, v6 {r['score']}"])
        json.dump(cs, open(CANDS, 'w', encoding='utf-8'), ensure_ascii=False)
acc['new'] += len(new); acc['rows'] = sorted(acc['rows'] + [fmt(r) for r in rows], key=lambda x: -float(x.split('점')[0]))[:10]
acc['runs'] = acc.get('runs', 0) + 1; acc['fail'] = acc.get('fail', {})
for e in errs: u = e.split(' ')[0]; acc['fail'][u] = acc['fail'].get(u, 0) + 1
acc['errs'] = (acc['errs'] + [e for e in errs if not e.startswith('http')] + ([STALL] if STALL else []))[-10:]   # 목록 오류는 아래 fail 집계로(가끔 한 번 응답 없는 건 알림 안 함)
acc['gaps'] = (acc.get('gaps', []) + gaps)[-10:]   # (2026-12-04 고침: 전에는 이 줄이 주석 안에 들어가 빈틈 경고가 회차 요약에 안 쌓였음)
acc['warns'] = list(dict.fromkeys(acc.get('warns', []) + [w for w in warns if '차단 중' not in w]))[-5:] + [w for w in warns if '차단 중' in w]   # 차단 중 경고는 최신 것만
acc['warns'] = list(dict.fromkeys(w for w in acc['warns'] if '차단 중' not in w or w in warns))   # 같은 경고 두 번 안 나오게(2026-12-12)
jsave('pending.json', pending); jsave('manual_check.json', manual)
ml = ['# 직접 확인이 필요한 글', '', '본문이 사이트에서 막혀(아카·펨코·퀘존·쿨엔·뽐뿌) 자동으로 못 읽은 확인 필요 글이에요. 집 PC의 Claude 데스크톱 앱 내장 브라우저로 열어 확인해 주세요.',
      '확인한 글은 프로젝트 파일 원자료/정기수집/known_excluded.json(제외) 또는 DB(verified_m.json)에 글 번호가 들어가면 다음 수집 때 이 목록에서 자동으로 빠져요.', '',
      f'갱신: {NOW.isoformat(timespec="minutes")} · {len(manual)}건', '', '| 올라온 목록 시각 | 사유 | 가격 | 제목 | 대략 점수 | 링크 |', '|---|---|---|---|---|---|']
for m in sorted(manual, key=lambda m: m.get('added', ''), reverse=True):
    ml.append(f"| {str(m.get('added',''))[:16]} | {m.get('why','')} | {float(m.get('price') or 0):.1f}만 | {str(m.get('title','')).replace('|','/')[:60]} | {m.get('score') or '-'} | {m['link']}"
              + (' (같은 딜: ' + ' '.join(m['dups']) + ')' if m.get('dups') else '') + " |")
open(os.path.join(STD, '직접확인-목록.md'), 'w', encoding='utf-8').write('\n'.join(ml) + '\n')
# 요약 페이지(GitHub Pages, tools/make_page.py)용 최근 글 기록: 새로 본 완본체 글(채점 행·모음글·사양 불명) 60일치
rec = jload('recent.json', []); have = {r['link'] for r in rec}
for it in rows + multis + unclear:
    if it['link'] in have: continue
    have.add(it['link'])
    old = next((r for r in rec if same_deal(dict(r, added=r.get('got')), it)), None)   # 다른 커뮤니티에 먼저 올라온 같은 딜이면 링크만 붙임
    if old is not None: add_dup(old, it); continue
    rec.append({'at': str(it.get('at') or '')[:16], 'got': NOW.isoformat(timespec='minutes'), 'src': it.get('src', ''), 'title': it['title'], 'price': it['price'],
                'score': it.get('score'), 'base': it.get('base', ''), 'cfg': f"{it['cpu']}+{it['gpu']}{' DDR4' if it.get('ram') == 'D4' else ''}" if it.get('cpu') and it.get('gpu') else '',
                'kind': 'multi' if it.get('multi') else 'row' if 'score' in it else 'unclear', 'why': it.get('why', ''), 'link': it['link'],
                'cpu': it.get('cpu'), 'gpu': it.get('gpu'), 'ram': it.get('ram'), 'pi': round(it['pi'], 1) if it.get('pi') else None,
                **({'dups': it['dups']} if it.get('dups') else {})})
for r in rec:   # 이미지 OCR로 확인한 글은 페이지에 그 결과를 보여 줘요
    u = OCR_UPD.get(norm(r['link']))
    if u: r.update({k: v for k, v in u.items() if k != 'ocr'}, base=(u.get('base') or r.get('base') or '') + ' · ' + u['ocr'], kind=r.get('kind') if u.get('score') is None else 'row')
cut = (NOW - dt.timedelta(days=60)).isoformat(timespec='minutes'); rec = [r for r in rec if r['got'] >= cut][-500:]
jsave('recent.json', rec)

# ---- 9. 알림 ----
Q = __import__('urllib.parse').parse.quote
PAGE_URL = 'https://jihune.github.io/pc-hotdeal-watch/'   # 요약 페이지(GitHub Pages)
def push(title, body, high=False):
    if not NTFY: return '알림 주소 없음'
    r = subprocess.run(['curl', '-s', '--max-time', '20', '-H', 'Click: ' + PAGE_URL, '-d', body, NTFY + '?title=' + Q(title) + ('&priority=high' if high and 7 <= NOW.hour < 23 else '')], capture_output=True, text=True)
    return 'ntfy ' + ('성공' if '"id"' in r.stdout else '실패')
def mail(subj, body):
    if REPO:   # GitHub에서는 메일 대신 저장소 이슈로 남겨 GitHub 알림 메일로 받게 해요(FormSubmit이 GitHub 서버를 봇 확인으로 막음, 2026-11-29)
        # 메일 본문은 짧게, 자세한 내용은 요약 페이지 링크로(사용자 의견 2026-11-29: GitHub 알림 메일은 보기 불편)
        with open(os.path.join(REPO, 'mail_out.md'), 'a', encoding='utf-8') as f: f.write(f"<!--SUBJ {subj} -->\n### [요약 페이지 열기]({PAGE_URL})\n\n{body}\n\n")
        return ', 이슈(GitHub 알림 메일) 준비'   # 사용자 결정 2026-11-29: GitHub에서는 FormSubmit 대신 이슈로만
    if not MAIL: return ''
    r = subprocess.run(['curl', '-s', '--max-time', '30', '-X', 'POST', '-H', 'Accept: application/json', '-H', 'Referer: https://claude.ai/',
                        '--form-string', '_subject=' + subj, '--form-string', '_template=box', '--form-string', '_captcha=false', '--form-string', '내용=' + body, MAIL], capture_output=True, text=True)
    return ', 메일 ' + ('성공' if '"true"' in r.stdout else '실패 ' + r.stdout[:80])
LIST_URL = PAGE_URL + '#manual'
note = ''
if NOTIFY:
    ub = [q for q in blocked if (q.get('score') or 0) >= 75]
    if ub and not due_slot:      # 제목 기준 75점+인데 본문이 막힘 → 바로 알림
        body = '제목 기준 75점 이상인데 본문을 못 열어 직접 확인이 필요해요(부품 미확인).\n' + '\n'.join(f"- {q.get('score')}점 {q['price']:.1f}만 | {q['title'][:60]} | {q.get('base','')} | {q['link']}" for q in ub)
        note = push('[PC 핫딜] 제목 기준 75점+ 직접 확인', body, True) + mail('[PC 핫딜] 제목 기준 75점+ 직접 확인 필요', body)
    if galert:   # Gemini 1차 75점+ → Claude를 기다리지 않고 바로 알림(Claude를 오래 못 쓸 때 대비)
        body = 'Gemini 1차 검토에서 75점 이상이에요. Claude 최종 확인은 따로 진행돼요(못 하면 직접 확인).\n' + '\n'.join(
            f"- {q['gbest']['score']}점 {q['gbest']['cpu']}+{q['gbest']['gpu']} 체감 {q['gbest']['price']}만 ({q['gbest'].get('basis', '')}) | {q['title'][:60]} | {q['gbest'].get('base', '')} | {q['link']}" for q in galert)
        note = push('[PC 핫딜] Gemini 1차 75점+', body, True) + mail('[PC 핫딜] Gemini 1차 75점+ 딜', body) + ' / ' + note
    if due_slot:
        newman = [m for m in manual if m.get('added', '') >= acc['since']]
        # 성능 지수 갱신 후보(tools/index_watch.py, 주 1회): 메일이 가는 저녁 회차 요약에 지난 메일 뒤 새로 생긴 후보를 한 줄로(사용자 요청 2026-12-08)
        iw_f = os.path.join(STD, 'index_watch.json'); iw = jload('index_watch.json', {}); iw_line = ''
        if iw.get('cand'):
            iw_new = [c for c in iw['cand'] if c.get('first', '') > iw.get('mailed', '')]
            if iw_new:
                iw_line = (f"\n\n성능 지수 갱신 후보 새 {len(iw_new)}개(전체 {len(iw['cand'])}개, 자동 반영 안 함, 필요하면 Claude에게 검토 요청): "
                           + ', '.join(f"{c['kind']} {c['name']}({c['why'][:30]})" for c in iw_new[:5]) + f" {PAGE_URL}#manual")
                iw['mailed'] = NOW.isoformat(timespec='minutes'); json.dump(iw, open(iw_f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        body = (f"{TODAY} {due_slot} 회차 요약 ({acc['since'][5:16].replace('T', ' ')} 이후 매시간 수집)\n새 글 {acc['new']}건. 제목 기준 상위:\n" + ('\n'.join('- ' + x for x in acc['rows'][:5]) or '- 없음') +
                (f"\n\nClaude가 본문·이미지로 확인 중 {len(queue)}건(결과는 따로 알림)." if queue else '') +
                (f"\nGemini 1차 검토로 끝낸 글 {len(gdone)}건(67점 미만·조건 미달), Gemini 재시도 대기 {len([x for x in pending if x.get('gtry')])}건, Claude 확인 대기 {len(cwait)}건." if gdone or cwait or any(x.get('gtry') for x in pending) else '') +
                iw_line +
                (f"\n\n직접 확인 필요(본문 막힘) 새 {len(newman)}건, 전체 {len(manual)}건: {LIST_URL}\n" + '\n'.join(f"- {m.get('why','')} | {float(m.get('price') or 0):.1f}만 | {str(m.get('title',''))[:50]} | {m['link']}" for m in newman[:10]) if newman else '') +
                (lambda E: f"\n\n오류: {'; '.join(E)}" if E else '')(sorted(set(acc['errs'])) + [f"{u} 수집 {acc.get('runs', 0)}번 중 {n}번 실패" for u, n in acc.get('fail', {}).items() if n * 2 > acc.get('runs', 0)]) + (f"\n빈틈 경고: {'; '.join(sorted(set(acc['gaps'])))}" if acc['gaps'] else '') + ''.join(f"\n경고: {w}" for w in acc.get('warns', [])) +
                "\n\n출처: 핫딜시트 RSS(빈틈은 날짜별 목록), 핫구사 조립PC·키워드 검색, 지름알림 검색, 뽐뿌·루리웹 RSS. 점수는 score_v5.py(v6) 기준 제목 대략 점수(부품 미확인 -8).")
        subj = f"[PC 핫딜] {due_slot} 요약" + (' · 확인 필요 있음' if queue or newman else ' · 75점+ 없음')
        note = push(subj, body) + mail(subj, body)   # 아침·낮·저녁 모두 메일(2026-12-12 사용자 요청, 전엔 저녁만)
        for n in due: slots[n] = str(TODAY)
        jsave('slots.json', slots)
        with open(REC, 'a', encoding='utf-8') as f:
            f.write(f"\n## {TODAY} {due_slot} 회차 (스크립트)\n" + body.split('\n\n출처')[0] + f"\n알림: {note}\n")
        acc = {'since': NOW.isoformat(timespec='minutes'), 'new': 0, 'rows': [], 'errs': [], 'gaps': [], 'warns': [], 'runs': 0, 'fail': {}}
    print('알림:', note or '안 함(중간 수집)')
jsave('acc.json', acc)
