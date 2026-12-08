# 수집 보강 일회성 비교 시험(2026-12-08, 처음엔 1주 시험이었다가 사용자 지시로 한 번만 수동 실행: .github/workflows/source-test.yml): 네이버 API HUB 검색과 Jina Reader(r.jina.ai)
# - 네이버: 웹문서·카페·블로그 검색으로 아카·펨코·퀘존 등 핫딜 글이 잡히는지, 우리가 못 본(seen.json에 없는) 글이 있는지 봐요.
#   키는 Secrets의 NAVER_CLIENT_ID·NAVER_CLIENT_SECRET. 약관(취지 밖 저장·가공 금지)에 맞춰 제목·요약은 저장하지 않고 링크·사이트·PC 글 여부만 남겨요.
# - Jina Reader: 러너에서 막힌 사이트(아카·펨코·퀘존·쿨엔·핫구사·지름알림)의 목록·본문을 Jina 서버로 읽을 수 있는지 봐요(사용자 허용).
#   키 없이도 되고(분당 20회), Secrets에 JINA_API_KEY가 있으면 씀. 사양 이미지 설명(X-With-Generated-Alt)이 붙는지도 봐요.
# 차단 주의 규칙 유지: 사이트당 회차 목록 1·본문 1, 요청 사이 6~12초, 차단 응답이면 그 회차엔 그 사이트 중단.
# - Parallel Search·Exa(검색 MCP, 키 없는 무료 등급): 검색으로 커뮤니티 글이 잡히는지, 막힌 본문을 읽는지(2026-12-08 사용자 추가).
# 결과: state/source_test.json(기록), state/시험-네이버-Jina.md(요약).
# - 공개 핫딜 모음 피드(2026-12-08 추가, --only=feeds): 핫딜시트 RSS(hotdealsheet.com)·텔레그램 @hotdeal_kr 공개 미리보기가 러너에서 열리는지, PC 글이 얼마나 잡히는지.
import html, os, sys, re, json, time, random, urllib.request, urllib.parse, urllib.error, datetime as dt

REPO = os.environ.get('PCDEAL_REPO') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST = os.path.join(REPO, 'state')
KST = dt.timezone(dt.timedelta(hours=9)); NOW = dt.datetime.now(KST)
END = dt.datetime(2026, 12, 15, 23, 59, tzinfo=KST)
EVERY_H = 3
F = os.path.join(ST, 'source_test.json'); MD = os.path.join(ST, '시험-네이버-Jina.md')
S = json.load(open(F, encoding='utf-8')) if os.path.exists(F) else {}
S.setdefault('naver', {'runs': 0, 'calls': 0, 'errors': [], 'found': {}})
S.setdefault('jina', {'runs': 0, 'results': []})
S.setdefault('rot', 0)
UA = 'pc-hotdeal-watch/1.0 (+https://github.com/jihune/pc-hotdeal-watch)'


def norm(u):   # check.py와 같은 방식(사이트+글 번호)
    h = re.sub(r'^https?://(www\.|m\.)?', '', u).split('/')[0]; n = re.findall(r'(\d{5,})', u)
    return f'{h}/{n[-1]}' if n else re.sub(r'^https?://(www\.|m\.)?', '', u).split('#')[0].rstrip('/')


SITES = {'arca.live': '아카', 'fmkorea.com': '펨코', 'quasarzone.com': '퀘존', 'coolenjoy.net': '쿨엔', 'ppomppu.co.kr': '뽐뿌',
         'bbs.ruliweb.com': '루리웹', 'ruliweb.com': '루리웹', 'zod.kr': '조드', 'hotgusa.com': '핫구사', 'jirum-alarm.com': '지름알림',
         'cafe.naver.com': '네이버카페', 'blog.naver.com': '네이버블로그', 'etoland.co.kr': '이토랜드', 'dealbada.com': '딜바다'}
site = lambda u: next((v for k, v in SITES.items() if k in u.split('/')[2]), '기타') if u.count('/') >= 2 else '기타'
PC = re.compile(r'(완본|본체|조립\s*PC|게이밍\s*PC|데스크탑)', re.I)
PART = re.compile(r'\d{4,5}X3D|1[2-4]\d00F?|2[2-6]5K?F?|7[5-7]00F?|RTX\s*\d{4}|RX\s*\d{4}|50[5-9]0|90[67]0', re.I)


def http(url, headers, timeout=60):
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')[:2000]
    except Exception as e:
        return 0, str(e)[:300]


# ---------- 1. 네이버 API HUB ----------
def naver():
    cid, sec = os.environ.get('NAVER_CLIENT_ID', '').strip(), os.environ.get('NAVER_CLIENT_SECRET', '').strip()
    if not cid or not sec:
        return '네이버: 키 없음(Secrets에 NAVER_CLIENT_ID·NAVER_CLIENT_SECRET 넣으면 시작)'
    N = S['naver']; seen = set(json.load(open(os.path.join(ST, 'seen.json')))) if os.path.exists(os.path.join(ST, 'seen.json')) else set()
    seen |= {norm('https://' + k) for k in seen}
    kws = ['완본체 핫딜', '완본체', '7800X3D 9070', '9800X3D 9070XT', '14400F 5060Ti', '9070 GRE 완본체', '게이밍 완본체 특가', '7500F 5060Ti']
    r = S['rot']
    jobs = [('webkr', kws[r % len(kws)], ''), ('webkr', kws[(r + 1) % len(kws)], ''), ('cafearticle', '완본체 핫딜', 'date'), ('blog', '완본체 특가', 'date')]
    hd = {'X-NCP-APIGW-API-KEY-ID': cid, 'X-NCP-APIGW-API-KEY': sec, 'User-Agent': UA}
    got = 0
    for api, q, sort in jobs:
        url = f'https://naverapihub.apigw.ntruss.com/search/v1/{api}?' + urllib.parse.urlencode(dict(query=q, display=100, **({'sort': sort} if sort else {})))
        code, body = http(url, hd); N['calls'] += 1
        if code != 200:
            N['errors'].append(f'{NOW:%m-%d %H:%M} {api} {q}: HTTP {code} {body[:150]}'); N['errors'] = N['errors'][-20:]
            if code in (401, 403, 429): break
            continue
        for it in json.loads(body).get('items', []):
            link = it.get('link', ''); k = norm(link)
            txt = re.sub(r'<[^>]+>', '', it.get('title', '') + ' ' + it.get('description', ''))
            if k not in N['found']:   # 제목·요약은 저장 안 함(약관)
                N['found'][k] = dict(link=link, site=site(link), api=api, q=q, at=NOW.isoformat(timespec='minutes'),
                                     pc=bool(PC.search(txt) and PART.search(txt)), new=k not in seen, date=it.get('postdate', ''))
                got += 1
        time.sleep(random.uniform(1, 2))
    N['runs'] += 1
    return f'네이버: 호출 {len(jobs)}번, 새로 잡은 링크 {got}개'


# ---------- 1-2. 네이버 최신 글 시험(2026-12-08, --only=naverfresh) ----------
# 카페·블로그·뉴스를 sort=date(최신순)로 부품 조합 키워드 검색해서, 최근 3일 글이 얼마나 나오고 그중 PC 완본체 글·커뮤니티/판매처 글이 몇 개인지 봐요.
# 블로그는 postdate, 뉴스는 pubDate가 있고 카페는 날짜 칸이 없어 우리 수집에 없던 글인지만 봐요.
def naver_fresh():
    cid, sec = os.environ.get('NAVER_CLIENT_ID', '').strip(), os.environ.get('NAVER_CLIENT_SECRET', '').strip()
    if not cid or not sec:
        return '네이버 최신: 키 없음'
    hd = {'X-NCP-APIGW-API-KEY-ID': cid, 'X-NCP-APIGW-API-KEY': sec, 'User-Agent': UA}
    seen = set(json.load(open(os.path.join(ST, 'seen.json')))) if os.path.exists(os.path.join(ST, 'seen.json')) else set()
    lim = (NOW - dt.timedelta(days=3)).strftime('%Y%m%d')
    res = []
    for q in ['완본체', '7800X3D 9070', '9070 GRE 완본체', '14400F 5060', '게이밍 본체 특가']:
        for api in ('cafearticle', 'blog', 'news'):
            url = f'https://naverapihub.apigw.ntruss.com/search/v1/{api}?' + urllib.parse.urlencode(dict(query=q, display=100, sort='date'))
            code, body = http(url, hd)
            r = dict(at=NOW.isoformat(timespec='minutes'), api=api, q=q, http=code)
            if code == 200:
                its = json.loads(body).get('items', [])
                rows = []
                for it in its:
                    link = it.get('link', '') or it.get('originallink', '')
                    txt = re.sub(r'<[^>]+>', '', it.get('title', '') + ' ' + it.get('description', ''))
                    d = it.get('postdate', '')
                    if api == 'news' and it.get('pubDate'):
                        try: d = __import__('email.utils').utils.parsedate_to_datetime(it['pubDate']).strftime('%Y%m%d')
                        except Exception: d = ''
                    who = it.get('cafename') or it.get('bloggername') or site(link)
                    rows.append(dict(link=link, d=d, who=who, pc=bool(PC.search(txt) and PART.search(txt)), new=norm(link) not in seen,
                                     title=re.sub(r'<[^>]+>', '', it.get('title', ''))[:80]))
                fresh = [x for x in rows if x['d'] and x['d'] >= lim]
                from collections import Counter
                r.update(n=len(rows), fresh=len(fresh), pc=sum(x['pc'] for x in rows), fresh_pc=[x for x in (fresh if api != 'cafearticle' else rows) if x['pc']][:12],
                         who=Counter(x['who'] for x in rows).most_common(8))
            else:
                r['note'] = body[:150]
            res.append(r)
            if code in (401, 403, 429): break
            time.sleep(random.uniform(1, 2))
    S['naver_fresh'] = res
    return f'네이버 최신: 호출 {len(res)}번'


# ---------- 1-3. 네이버 핫딜 카페 검토(2026-12-08, --only=navercafe) ----------
# 핫딜 재게시 카페(카페 이름에 핫딜·특가·최저가·할인·알람)에 완본체 글이 실제로 있는지, 우리 수집과 겹치는지 보려고
# PC 키워드 여러 개를 최신순·정확도순으로 검색해 그 카페들 글만 모음(제목·링크·카페). 한 번만 실행.
DEALCAFE = re.compile(r'핫딜|특가|최저가|할인|알\s*람|딜\b|지름', re.I)
def naver_cafe_review():
    cid, sec = os.environ.get('NAVER_CLIENT_ID', '').strip(), os.environ.get('NAVER_CLIENT_SECRET', '').strip()
    if not cid or not sec: return '네이버 카페 검토: 키 없음'
    hd = {'X-NCP-APIGW-API-KEY-ID': cid, 'X-NCP-APIGW-API-KEY': sec, 'User-Agent': UA}
    from collections import Counter
    cafes, rows, calls = Counter(), {}, 0
    for q in ['완본체', '본체 특가', '조립PC', '게이밍PC', '게이밍 컴퓨터', '7800X3D', '9800X3D', '9070XT', '9070 GRE', '9070', '5060Ti', '5070', '14400F', '7500F']:
        for sort in ('date', 'sim'):
            url = 'https://naverapihub.apigw.ntruss.com/search/v1/cafearticle?' + urllib.parse.urlencode(dict(query=q, display=100, sort=sort))
            code, body = http(url, hd); calls += 1
            if code != 200:
                S.setdefault('naver_cafe', {})['err'] = f'{q} {sort} HTTP {code} {body[:100]}'
                if code in (401, 403, 429): break
                continue
            for it in json.loads(body).get('items', []):
                name = it.get('cafename', ''); link = it.get('link', '')
                if not DEALCAFE.search(name): continue
                cafes[name + ' | ' + it.get('cafeurl', '')] += 1
                t = re.sub(r'<[^>]+>', '', it.get('title', '')); d = re.sub(r'<[^>]+>', '', it.get('description', ''))
                rows.setdefault(link, dict(link=link, cafe=name, q=q, title=html.unescape(t)[:120], desc=html.unescape(d)[:160],
                                           pc=bool(PCW.search(t) or PCW.search(d)), part=bool(PART.search(t))))
            time.sleep(random.uniform(1, 2))
    S['naver_cafe'] = dict(at=NOW.isoformat(timespec='minutes'), calls=calls, cafes=cafes.most_common(30), rows=list(rows.values()))
    return f'네이버 카페 검토: 호출 {calls}번, 핫딜류 카페 글 {len(rows)}개'


# ---------- 2. Jina Reader ----------
LISTS = [('아카', 'https://arca.live/b/hotdeal?category=pc', r'/b/hotdeal/\d{6,}'),
         ('펨코', 'https://www.fmkorea.com/search.php?mid=hotdeal&search_target=title&search_keyword=%EC%99%84%EB%B3%B8%EC%B2%B4', r'fmkorea\.com/(?:index\.php\?document_srl=)?\d{9,}|/\d{10,}'),
         ('퀘존', 'https://quasarzone.com/bbs/qb_saleinfo', r'/views/\d{6,}'),
         ('쿨엔', 'https://coolenjoy.net/bbs/jirum?sfl=wr_subject&stx=%EC%99%84%EB%B3%B8%EC%B2%B4', r'/bbs/jirum/\d{6,}'),
         ('핫구사', 'https://www.hotgusa.com/search/%EC%99%84%EB%B3%B8', r'arca\.live/b/hotdeal/\d+|fmkorea\.com/\d+|/product/'),
         ('지름알림', 'https://jirum-alarm.com/search?keyword=%EC%99%84%EB%B3%B8%EC%B2%B4', r'/products/\d{6,}')]
BLOCKW = re.compile(r'Just a moment|captcha|Attention Required|Access denied|cf-chl|봇 확인|자동 등록 방지|Target URL returned error|Forbidden', re.I)


def body_targets():   # 실제로 막혔던 본문(직접 확인 목록) 먼저, 없으면 최근 수집 글
    out = {}
    for f in ('manual_check.json', 'recent.json'):
        p = os.path.join(ST, f)
        if not os.path.exists(p): continue
        for it in reversed(json.load(open(p, encoding='utf-8'))):
            s = site(it.get('link', ''))
            if s in ('아카', '펨코', '퀘존', '쿨엔') and s not in out: out[s] = it['link']
    return out


def jina(url, alt=False):
    hd = {'User-Agent': UA, 'X-Respond-With': 'markdown'}
    key = os.environ.get('JINA_API_KEY', '').strip()
    if key: hd['Authorization'] = 'Bearer ' + key
    if alt and key: hd['X-With-Generated-Alt'] = 'true'   # 이미지 설명은 키가 있어야 됨(키 없으면 401, 2026-12-08 첫 실행)
    code, txt = http('https://r.jina.ai/' + url, hd, timeout=45)
    return code, txt


def jina_run():
    J = S['jina']; bt = body_targets(); r = S['rot']
    order = LISTS[r % len(LISTS):] + LISTS[:r % len(LISTS)]
    msgs = []
    for name, url, pat in order[:3]:   # 회차당 3개 사이트(목록 1 + 본문 1)
        code, txt = jina(url)
        n = len(set(re.findall(pat, txt)))
        blk = BLOCKW.search(txt[:5000])
        ok = code == 200 and n >= 5 and not blk
        J['results'].append(dict(at=NOW.isoformat(timespec='minutes'), site=name, kind='목록', url=url, http=code, ok=ok, links=n,
                                 chars=len(txt), note=(blk.group(0) if blk else '') or txt[:120].replace('\n', ' ')))
        msgs.append(f'{name} 목록 {"성공" if ok else "실패"}(HTTP {code}, 글 링크 {n}개)')
        time.sleep(random.uniform(6, 12))
        if code in (403, 429, 451) or (code != 200 and 'rate' in txt.lower()): break
        if name not in bt: continue   # 목록이 막혀도 본문은 따로 시험
        code, txt = jina(bt[name], alt=True)
        blk = BLOCKW.search(txt[:5000]); imgs = len(re.findall(r'!\[', txt)); alts = len(re.findall(r'!\[Image \d+: [^\]]{8,}', txt))
        ok = code == 200 and len(txt) > 800 and not blk
        J['results'].append(dict(at=NOW.isoformat(timespec='minutes'), site=name, kind='본문', url=bt[name], http=code, ok=ok, chars=len(txt),
                                 images=imgs, alt=alts, note=(blk.group(0) if blk else '') or txt[:120].replace('\n', ' ')))
        msgs.append(f'{name} 본문 {"성공" if ok else "실패"}(HTTP {code}, 이미지 {imgs}개 중 설명 {alts}개)')
        time.sleep(random.uniform(6, 12))
    J['results'] = J['results'][-300:]; J['runs'] += 1
    return 'Jina: ' + ', '.join(msgs)


# ---------- 3. 검색 MCP(Parallel Search·Exa, 키 없는 무료 등급, 2026-12-08 사용자 추가) ----------
# 둘 다 MCP(HTTP) 서버라 initialize → tools/list → tools/call 순서로 불러요. 키가 있으면(PARALLEL_API_KEY·EXA_API_KEY) 헤더로 붙임.
# 회차당 검색 1번 + 막힌 본문 읽기 1번만(무료 등급은 '가벼운 개인 사용' 기준).
MCPS = {'Parallel': dict(url='https://search.parallel.ai/mcp', key='PARALLEL_API_KEY', hk='Authorization', hv='Bearer {}', search='web_search', fetch='web_fetch'),
        'Exa': dict(url='https://mcp.exa.ai/mcp', key='EXA_API_KEY', hk='x-api-key', hv='{}', search='web_search_exa', fetch='web_fetch_exa')}


def mcp_post(url, msg, hd, sid=None):
    h = dict(hd, **{'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'MCP-Protocol-Version': '2025-06-18'})
    if sid: h['Mcp-Session-Id'] = sid
    req = urllib.request.Request(url, data=json.dumps(msg).encode(), headers=h, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            sid = r.headers.get('Mcp-Session-Id') or sid; raw = r.read().decode('utf-8', 'replace'); code = r.status
    except urllib.error.HTTPError as e:
        return e.code, {'error': e.read().decode('utf-8', 'replace')[:300]}, sid
    if 'id' not in msg: return code, {}, sid
    if raw.lstrip().startswith('{'): return code, json.loads(raw), sid
    for line in raw.splitlines():   # SSE 응답
        if line.startswith('data:'):
            try:
                d = json.loads(line[5:].strip())
                if d.get('id') == msg['id']: return code, d, sid
            except Exception: pass
    return code, {'error': raw[:300]}, sid


def fill(schema, text, q=None, url=None):   # 도구 입력 이름이 서버마다 달라서 스키마를 보고 채움
    props = (schema or {}).get('properties', {}); a = {}
    for k, v in props.items():
        t = v.get('type')
        if k in ('objective', 'query', 'prompt') and q is not None: a[k] = q if k == 'query' else text
        elif k in ('search_queries', 'queries') and q is not None: a[k] = [q]
        elif k in ('urls',) and url: a[k] = [url]
        elif k in ('url',) and url: a[k] = url
        elif k in ('numResults', 'num_results', 'max_results') : a[k] = 10
    return a


def mcp_run():
    bt = body_targets(); r = S['rot']; out = []
    blist = [u for s_, u in sorted(bt.items())]
    for name, c in MCPS.items():
        M = S.setdefault('mcp', {}).setdefault(name, {'runs': 0, 'search': [], 'fetch': [], 'tools': ''})
        hd = {'User-Agent': UA}; k = os.environ.get(c['key'], '').strip()
        if k: hd[c['hk']] = c['hv'].format(k)
        try:
            code, d, sid = mcp_post(c['url'], {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'pc-hotdeal-watch', 'version': '1'}}}, hd)
            if code != 200 or 'result' not in d:
                out.append(f'{name}: 연결 실패 HTTP {code} {str(d.get("error", ""))[:80]}'); M['search'].append(dict(at=NOW.isoformat(timespec='minutes'), ok=False, note=f'연결 HTTP {code}')); continue
            mcp_post(c['url'], {'jsonrpc': '2.0', 'method': 'notifications/initialized'}, hd, sid)
            _, d, sid = mcp_post(c['url'], {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}, hd, sid)
            tools = {t['name']: t.get('inputSchema') for t in d.get('result', {}).get('tools', [])}
            M['tools'] = ', '.join(sorted(tools))
            q = ['완본체 핫딜 아카라이브', '완본체 핫딜 펨코', '완본체 퀘이사존 핫딜', '7800X3D 9070 완본체 핫딜'][r % 4]
            if c['search'] in tools:
                code, d, sid = mcp_post(c['url'], {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': c['search'], 'arguments': fill(tools[c['search']], '한국 커뮤니티 핫딜 게시판의 최근 게이밍 완본체 PC 특가 글 찾기', q=q)}}, hd, sid)
                txt = json.dumps(d.get('result', d), ensure_ascii=False)
                links = sorted({norm(u) for u in re.findall(r'https?://[^\s"\\)\]]+', txt) if site(u) in ('아카', '펨코', '퀘존', '쿨엔', '뽐뿌', '루리웹', '조드')})
                seen = set(json.load(open(os.path.join(ST, 'seen.json')))) if os.path.exists(os.path.join(ST, 'seen.json')) else set()
                newl = [x for x in links if x not in seen]
                M['search'].append(dict(at=NOW.isoformat(timespec='minutes'), q=q, ok=code == 200 and 'result' in d, links=len(links), new=newl[:20],
                                        note='' if 'result' in d else str(d.get('error', ''))[:120]))
                out.append(f'{name} 검색: 커뮤니티 글 {len(links)}개(수집에 없던 것 {len(newl)}개)')
                time.sleep(random.uniform(3, 6))
            if c['fetch'] in tools and blist:
                u = blist[r % len(blist)]
                code, d, sid = mcp_post(c['url'], {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call', 'params': {'name': c['fetch'], 'arguments': fill(tools[c['fetch']], '게이밍 PC 사양(CPU·그래픽카드·메모리·SSD·파워·메인보드)과 가격', url=u)}}, hd, sid)
                res = d.get('result', {}); txt = '\n'.join(x.get('text', '') for x in res.get('content', []) if isinstance(x, dict))
                blk = BLOCKW.search(txt[:5000]); ok = code == 200 and not res.get('isError') and len(txt) > 600 and not blk
                M['fetch'].append(dict(at=NOW.isoformat(timespec='minutes'), url=u, site=site(u), ok=ok, chars=len(txt), parts=bool(PART.search(txt)),
                                       note=(blk.group(0) if blk else '') or txt[:120].replace('\n', ' ') or str(d.get('error', ''))[:120]))
                out.append(f'{name} 본문({site(u)}): {"성공" if ok else "실패"}({len(txt)}자)')
        except Exception as e:
            out.append(f'{name} 오류: {e}'); M['search'].append(dict(at=NOW.isoformat(timespec='minutes'), ok=False, note=str(e)[:120]))
        M['runs'] += 1; M['search'] = M['search'][-60:]; M['fetch'] = M['fetch'][-60:]
    return ' / '.join(out)


# ---------- 4. 공개 핫딜 모음 피드(2026-12-08 추가): 핫딜시트 RSS·텔레그램 공개 채널 미리보기 ----------
# 핫딜시트(hotdealsheet.com): 아카·퀘존·뽐뿌·루리웹·클리앙·다모앙·어미새를 몇 분마다 모아 RSS(최근 50건)·API로 공개(인증 없음, llms.txt 안내).
# 텔레그램 @hotdeal_kr: 루리웹·뽐뿌·클리앙·쿨엔·퀘존·아카·조드를 약 1분마다 옮기는 공개 채널. t.me/s/ 는 누구나 보는 웹 미리보기.
# 러너에서 열리는지, 몇 시간치가 담기는지, PC 글이 우리 수집(seen.json)에 없던 것이 있는지만 봄. 한 번씩만 요청.
HDS_SRC = {'arcalive': 'arca.live', 'quasarzone': 'quasarzone.com', 'ppomppu': 'ppomppu.co.kr', 'ruliweb': 'bbs.ruliweb.com',
           'clien': 'clien.net', 'damoang': 'damoang.net', 'eomisae': 'eomisae.co.kr'}
PCW = re.compile(r'(완본|본체|조립\s*PC|게이밍\s*PC|데스크탑|데스크톱)', re.I)


def feeds_run():
    seen = set(json.load(open(os.path.join(ST, 'seen.json')))) if os.path.exists(os.path.join(ST, 'seen.json')) else set()
    R = S.setdefault('feeds', [])
    out = []
    # 1) 핫딜시트 RSS
    code, body = http('https://hotdealsheet.com/rss.xml', {'User-Agent': UA}, timeout=40)
    r = dict(at=NOW.isoformat(timespec='minutes'), name='핫딜시트 RSS', http=code, ok=code == 200 and '<item>' in body)
    if r['ok']:
        items = re.findall(r'<item>(.*?)</item>', body, re.S)
        g = lambda t, x: (re.search(rf'<{t}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{t}>', x, re.S) or [None, ''])[1].strip()
        rows = []
        for it in items:
            link, title, pub, cat = g('link', it), g('title', it), g('pubDate', it), g('category', it)
            m = re.search(r'-([a-z]+)-(\d{5,})/?$', link); src, no = (m.group(1), m.group(2)) if m else ('?', '')
            key = f'{HDS_SRC.get(src, src)}/{no}'
            pc = bool(cat == '컴퓨터' or PCW.search(title) or PART.search(title))
            rows.append(dict(src=src, key=key, pc=pc, full=bool(PCW.search(title) and PART.search(title)), new=key not in seen, pub=pub))
        from collections import Counter
        ts = [dt.datetime.strptime(x['pub'][:25].strip(), '%a, %d %b %Y %H:%M:%S') for x in rows if x['pub']]
        span = (max(ts) - min(ts)).total_seconds() / 3600 if len(ts) > 1 else 0
        r.update(items=len(rows), span_h=round(span, 2), by_src=dict(Counter(x['src'] for x in rows)),
                 pc=sum(x['pc'] for x in rows), full=sum(x['full'] for x in rows),
                 pc_new=[x['key'] for x in rows if x['pc'] and x['new']][:15])
        out.append(f'핫딜시트 RSS: {len(rows)}건, {span:.1f}시간치, PC {r["pc"]}건(완본체로 보임 {r["full"]})')
    else:
        r['note'] = body[:150]; out.append(f'핫딜시트 RSS: HTTP {code}')
    R.append(r)
    time.sleep(random.uniform(6, 12))
    # 2) 텔레그램 공개 채널 미리보기
    code, body = http('https://t.me/s/hotdeal_kr', {'User-Agent': UA}, timeout=40)
    r = dict(at=NOW.isoformat(timespec='minutes'), name='텔레그램 @hotdeal_kr', http=code, ok=code == 200 and 'tgme_widget_message' in body)
    if r['ok']:
        msgs = body.split('tgme_widget_message_wrap')[1:]
        from collections import Counter
        rows = []
        for mm in msgs:
            links = re.findall(r'href="(https?://[^"]+)"', mm)
            orig = next((u for u in links if any(d in u for d in ('arca.live', 'quasarzone', 'coolenjoy', 'zod.kr', 'ppomppu', 'ruliweb', 'clien'))), '')
            tm = re.search(r'<time datetime="([^"]+)"', mm)
            txt = re.sub(r'<[^>]+>', ' ', mm)
            rows.append(dict(key=norm(orig) if orig else '', site=site(orig) if orig else '?', t=tm.group(1) if tm else '',
                             pc=bool(PCW.search(txt) or 'PC/하드웨어' in txt), new=bool(orig) and norm(orig) not in seen))
        ts = [dt.datetime.fromisoformat(x['t']) for x in rows if x['t']]
        span = (max(ts) - min(ts)).total_seconds() / 3600 if len(ts) > 1 else 0
        r.update(items=len(rows), span_h=round(span, 2), by_src=dict(Counter(x['site'] for x in rows)),
                 pc=sum(x['pc'] for x in rows), pc_new=[x['key'] for x in rows if x['pc'] and x['new']][:15])
        out.append(f'텔레그램: {len(rows)}건, {span:.1f}시간치, PC {r["pc"]}건')
    else:
        r['note'] = body[:150]; out.append(f'텔레그램: HTTP {code}')
    R.append(r)
    S['feeds'] = R[-20:]
    return ' / '.join(out)


def report():
    N, J = S['naver'], S['jina']
    L = [f'# 수집 보강 시험: 네이버 검색 · Jina Reader · Parallel · Exa', '',
         f'일회성 수동 실행(Actions → source-test → Run workflow). 같은 기록에 실행할 때마다 쌓임. 마지막 갱신 {NOW:%Y-%m-%d %H:%M} KST.', '',
         '## 네이버 API HUB (웹문서·카페·블로그)', '']
    if not N['runs']:
        L.append('아직 실행 안 됨(Secrets에 NAVER_CLIENT_ID·NAVER_CLIENT_SECRET이 없으면 건너뜀).')
    else:
        fd = list(N['found'].values()); com = [x for x in fd if x['site'] in ('아카', '펨코', '퀘존', '쿨엔', '뽐뿌', '루리웹', '조드')]
        from collections import Counter
        L += [f'실행 {N["runs"]}회, 호출 {N["calls"]}회, 잡은 링크 {len(fd)}개.', '',
              '| 사이트 | 링크 | PC 글로 보임 | 우리가 못 본 글 |', '|---|---|---|---|']
        for s_, c in Counter(x['site'] for x in fd).most_common(12):
            xs = [x for x in fd if x['site'] == s_]
            L.append(f'| {s_} | {c} | {sum(x["pc"] for x in xs)} | {sum(x["pc"] and x["new"] for x in xs)} |')
        miss = [x for x in com if x['pc'] and x['new']]
        L += ['', f'커뮤니티 핫딜 글 {len(com)}개 중 PC 글이면서 우리 수집에 없던 글 {len(miss)}개' + (':' if miss else '.')]
        L += [f'- {x["at"][5:16].replace("T", " ")} {x["site"]} ({x["api"]} "{x["q"]}") {x["link"]}' for x in sorted(miss, key=lambda x: x['at'], reverse=True)[:30]]
        if N['errors']: L += ['', '오류(최근):'] + [f'- {e}' for e in N['errors'][-5:]]
    L += ['', '## 네이버 최신 글 시험(sort=date, 최근 3일)', '']
    for x in S.get('naver_fresh', []):
        if x['http'] != 200: L.append(f'- {x["api"]} "{x["q"]}": HTTP {x["http"]} {str(x.get("note", ""))[:80]}'); continue
        L.append(f'- {x["api"]} "{x["q"]}": {x["n"]}건, 최근 3일 {x["fresh"]}건, PC 글 {x["pc"]}건, 많이 나온 곳 {x["who"][:5]}')
        for y in x['fresh_pc'][:6]: L.append(f'  - {y["d"]} {y["who"]} {y["title"]} {y["link"]}' + (' (수집에 없던 글)' if y['new'] else ''))
    NC = S.get('naver_cafe')
    if NC and NC.get('rows') is not None:
        L += ['', f'## 네이버 핫딜류 카페 검토 ({NC["at"][5:16].replace("T", " ")}, 호출 {NC["calls"]}번)', '', '카페별 글 수: ' + ', '.join(f'{c} {n}' for c, n in NC['cafes'][:15]), '']
        pcs = [x for x in NC['rows'] if x['pc'] and x['part']]
        L.append(f'PC 부품명과 본체·완본 등이 함께 보이는 글 {len(pcs)}개:')
        for x in pcs[:80]: L.append(f'- [{x["cafe"][:12]}] {x["title"]} {x["link"]}')
        if NC.get('err'): L.append(f'오류: {NC["err"]}')
    L += ['', '## Jina Reader (막힌 사이트 목록·본문)', '']
    R = J['results']
    if not R:
        L.append('아직 실행 안 됨.')
    else:
        L += ['| 사이트 | 목록 성공/시도 | 본문 성공/시도 | 이미지 설명 붙은 본문 | 마지막 결과 |', '|---|---|---|---|---|']
        for name, _, _ in LISTS:
            ls = [x for x in R if x['site'] == name and x['kind'] == '목록']; bs = [x for x in R if x['site'] == name and x['kind'] == '본문']
            last = (bs or ls)[-1] if (bs or ls) else None
            L.append(f'| {name} | {sum(x["ok"] for x in ls)}/{len(ls)} | {sum(x["ok"] for x in bs)}/{len(bs)} | {sum(1 for x in bs if x.get("alt"))} | '
                     + (f'{last["at"][5:16].replace("T", " ")} {last["kind"]} HTTP {last["http"]} {str(last["note"])[:60].replace("|", "/")}' if last else '-') + ' |')
    L += ['', '## 검색 MCP (Parallel Search · Exa, 키 없는 무료 등급)', '']
    for name in MCPS:
        M = S.get('mcp', {}).get(name)
        if not M: L.append(f'- {name}: 아직 실행 안 됨'); continue
        se, fe = M['search'], M['fetch']
        L.append(f'- {name}: 실행 {M["runs"]}회, 검색 성공 {sum(x["ok"] for x in se)}/{len(se)}, 검색에서 찾은 커뮤니티 글 {sum(x.get("links", 0) for x in se)}개(수집에 없던 것 {sum(len(x.get("new", [])) for x in se)}개), '
                 f'본문 읽기 성공 {sum(x["ok"] for x in fe)}/{len(fe)}(부품명 보임 {sum(x.get("parts", False) for x in fe)}). 도구: {M["tools"] or "-"}')
        for x in fe[-3:]: L.append(f'  - {x["at"][5:16].replace("T", " ")} {x["site"]} {"성공" if x["ok"] else "실패"} {x["chars"]}자 {str(x["note"])[:60]}')
        for x in se[-3:]:
            for u in x.get('new', [])[:5]: L.append(f'  - 수집에 없던 글: {u}')
    L += ['', '## 공개 핫딜 모음 피드 (핫딜시트 RSS · 텔레그램 @hotdeal_kr)', '']
    for x in S.get('feeds', [])[-6:]:
        if not x['ok']: L.append(f'- {x["at"][5:16].replace("T", " ")} {x["name"]}: 실패 HTTP {x["http"]} {str(x.get("note", ""))[:80]}'); continue
        L.append(f'- {x["at"][5:16].replace("T", " ")} {x["name"]}: {x["items"]}건, {x["span_h"]}시간치, 출처 {x["by_src"]}, PC 글 {x["pc"]}건'
                 + (f'(완본체로 보임 {x["full"]})' if 'full' in x else '') + f', PC 글 중 우리 수집에 없던 것 {len(x["pc_new"])}건')
        for u in x['pc_new'][:8]: L.append(f'  - {u}')
    open(MD, 'w', encoding='utf-8').write('\n'.join(L) + '\n')


if __name__ == '__main__':
    force = '--force' in sys.argv
    last = S.get('last')
    if not force:
        if NOW > END: print('시험 기간 끝'); raise SystemExit
        if 1 <= NOW.hour < 9: print('새벽 쉼'); raise SystemExit
        if last and S.get('mcp') and (NOW - dt.datetime.fromisoformat(last)).total_seconds() < EVERY_H * 3600 - 600: print('3시간 안 됨, 건너뜀'); raise SystemExit   # 검색 MCP를 처음 붙인 뒤 첫 실행은 바로
    out = []
    only = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--only=')), 'all')
    FN = {'naver': naver, 'naverfresh': naver_fresh, 'navercafe': naver_cafe_review, 'jina': jina_run, 'mcp': mcp_run, 'feeds': feeds_run}
    for f in ([FN[k] for k in only.split(',') if k in FN] if only != 'all' else (naver, jina_run, mcp_run, feeds_run)):
        try: out.append(f())
        except Exception as e: out.append(f'{f.__name__} 오류: {e}')
    S['last'] = NOW.isoformat(timespec='seconds'); S['rot'] += 1
    json.dump(S, open(F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    report()
    print('\n'.join(out))
