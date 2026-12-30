# 막힌 본문 대신 읽기(2026-12-08 사용자 승인): Parallel Search MCP의 web_fetch → 안 되면 Exa MCP의 web_fetch_exa.
# 둘 다 키 없이 무료 등급으로 되고, Secrets의 PARALLEL_API_KEY·EXA_API_KEY가 있으면 헤더로 붙여요.
# 결과는 글자(마크다운)만 와요. 사양 이미지는 없으니 부품은 본문 글자로 확인되는 만큼만 봐요.
import os, re, json, urllib.request, urllib.error

SERVERS = [('Parallel', 'https://search.parallel.ai/mcp', 'PARALLEL_API_KEY', 'Authorization', 'Bearer {}', 'web_fetch'),
           ('Exa', 'https://mcp.exa.ai/mcp', 'EXA_API_KEY', 'x-api-key', '{}', 'web_fetch_exa')]
UA = 'pc-hotdeal-watch/1.0 (+https://github.com/jihune/pc-hotdeal-watch)'
BLOCKW = re.compile(r'Just a moment|captcha|Attention Required|Access denied|cf-chl|봇 확인|자동 등록 방지|CRAWL_LIVECRAWL_TIMEOUT|Error fetching', re.I)


def _post(url, msg, hd, sid=None, timeout=20):
    h = dict(hd, **{'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'MCP-Protocol-Version': '2025-06-18'})
    if sid: h['Mcp-Session-Id'] = sid
    req = urllib.request.Request(url, data=json.dumps(msg).encode(), headers=h, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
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


def _args(schema, url, objective, full=False):   # 도구 입력 이름이 서버마다 달라서 스키마를 보고 채움
    a = {}
    for k in (schema or {}).get('properties', {}):
        if k == 'urls': a[k] = [url]
        elif k == 'url': a[k] = url
        elif k in ('objective', 'query', 'prompt'): a[k] = objective
        elif k == 'full_content' and full: a[k] = True   # 목록 화면은 발췌하면 글이 빠져서 전체로
    return a


def fetch_one(name, url, env_key, hk, hv, tool, target, objective, full=False):
    hd = {'User-Agent': UA}; k = os.environ.get(env_key, '').strip()
    if k: hd[hk] = hv.format(k)
    code, d, sid = _post(url, {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'pc-hotdeal-watch', 'version': '1'}}}, hd)
    if code != 200 or 'result' not in d: raise RuntimeError(f'{name} 연결 HTTP {code}')
    _post(url, {'jsonrpc': '2.0', 'method': 'notifications/initialized'}, hd, sid)
    _, d, sid = _post(url, {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}, hd, sid)
    tools = {t['name']: t.get('inputSchema') for t in d.get('result', {}).get('tools', [])}
    if tool not in tools: raise RuntimeError(f'{name}에 {tool} 도구 없음')
    code, d, sid = _post(url, {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': tool, 'arguments': _args(tools[tool], target, objective, full)}}, hd, sid, timeout=50)
    res = d.get('result') or {}
    txt = '\n'.join(x.get('text', '') for x in res.get('content', []) if isinstance(x, dict))
    if code != 200 or res.get('isError') or len(txt) < 600 or BLOCKW.search(txt[:3000]):
        raise RuntimeError(f'{name} 못 읽음({len(txt)}자{", " + BLOCKW.search(txt[:3000]).group(0) if BLOCKW.search(txt[:3000]) else ""})')
    try:   # Parallel은 JSON(결과 목록 안 excerpts·full_content)으로 줄 때가 있어 글만 꺼냄
        j = json.loads(txt)
        parts = []
        for r in j.get('results', []):
            parts += [r.get('title') or ''] + [r.get('full_content') or ''] + list(r.get('excerpts') or [])
        if sum(map(len, parts)) > 300: txt = '\n'.join(p for p in parts if p)
    except Exception:
        pass
    return txt


def read(target, objective='게이밍 PC 완본체 사양(CPU·그래픽카드·메모리·SSD·파워·메인보드·케이스)과 가격·할인 조건·판매처'):
    """막힌 원 글을 Parallel → Exa 순서로 읽어 (서비스 이름, 글) 반환. 둘 다 안 되면 RuntimeError."""
    errs = []
    for s in SERVERS:
        try:
            return s[0], fetch_one(*s, target, objective)
        except Exception as e:
            errs.append(str(e)[:80])
    raise RuntimeError(' / '.join(errs))
