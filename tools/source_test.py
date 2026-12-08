# 수집 보강 일회성 비교 시험(2026-12-08, 처음엔 1주 시험이었다가 사용자 지시로 한 번만 수동 실행: .github/workflows/source-test.yml): 네이버 API HUB 검색과 Jina Reader(r.jina.ai)
# - 네이버: 웹문서·카페·블로그 검색으로 아카·펨코·퀘존 등 핫딜 글이 잡히는지, 우리가 못 본(seen.json에 없는) 글이 있는지 봐요.
#   키는 Secrets의 NAVER_CLIENT_ID·NAVER_CLIENT_SECRET. 약관(취지 밖 저장·가공 금지)에 맞춰 제목·요약은 저장하지 않고 링크·사이트·PC 글 여부만 남겨요.
# - Jina Reader: 러너에서 막힌 사이트(아카·펨코·퀘존·쿨엔·핫구사·지름알림)의 목록·본문을 Jina 서버로 읽을 수 있는지 봐요(사용자 허용).
#   키 없이도 되고(분당 20회), Secrets에 JINA_API_KEY가 있으면 씀. 사양 이미지 설명(X-With-Generated-Alt)이 붙는지도 봐요.
# 차단 주의 규칙 유지: 사이트당 회차 목록 1·본문 1, 요청 사이 6~12초, 차단 응답이면 그 회차엔 그 사이트 중단.
# - Parallel Search·Exa(검색 MCP, 키 없는 무료 등급): 검색으로 커뮤니티 글이 잡히는지, 막힌 본문을 읽는지(2026-12-08 사용자 추가).
# 결과: state/source_test.json(기록), state/시험-네이버-Jina.md(요약).
import os, sys, re, json, time, random, urllib.request, urllib.parse, urllib.error, datetime as dt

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
    open(MD, 'w', encoding='utf-8').write('\n'.join(L) + '\n')


if __name__ == '__main__':
    force = '--force' in sys.argv
    last = S.get('last')
    if not force:
        if NOW > END: print('시험 기간 끝'); raise SystemExit
        if 1 <= NOW.hour < 9: print('새벽 쉼'); raise SystemExit
        if last and S.get('mcp') and (NOW - dt.datetime.fromisoformat(last)).total_seconds() < EVERY_H * 3600 - 600: print('3시간 안 됨, 건너뜀'); raise SystemExit   # 검색 MCP를 처음 붙인 뒤 첫 실행은 바로
    out = []
    for f in (naver, jina_run, mcp_run):
        try: out.append(f())
        except Exception as e: out.append(f'{f.__name__} 오류: {e}')
    S['last'] = NOW.isoformat(timespec='seconds'); S['rot'] += 1
    json.dump(S, open(F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    report()
    print('\n'.join(out))
