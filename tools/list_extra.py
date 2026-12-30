# 펨코·쿨엔조이 완본체 글 목록을 대신 읽기(2026-12-30 추가).
# 두 곳은 GitHub 러너에서 막히고 핫딜시트에도 없어서, 지름알림까지 막히면 글을 통째로 놓쳤어요(12-08~16 펨코 모음글 9건).
#  ① Parallel(tools/mcp_read.py)이 두 사이트의 제목 검색 화면을 읽음 → ② 안 되면 네이버 웹문서 검색(NAVER_CLIENT_ID·NAVER_CLIENT_SECRET, 글이 며칠 늦게 잡힐 수 있고 날짜가 없음).
# 혼자 실행하면(python3 tools/list_extra.py) 두 방법을 모두 시험해 건수와 최근 글을 보여 줘요. 상태 파일은 안 건드려요.
import os, re, sys, json, html, datetime as dt, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

Q = urllib.parse.quote
FM = 'https://www.fmkorea.com/search.php?mid=hotdeal&search_target=title&search_keyword='
CE = 'https://coolenjoy.net/bbs/jirum?sfl=wr_subject&stx='
POST = {'fm': 'https://www.fmkorea.com/{}', 'ce': 'https://coolenjoy.net/bbs/jirum/{}'}
NAVER_Q = {'fm': ['에펨코리아 핫딜 완본체', '핫딜 - 에펨코리아 완본체 모음', '에펨코리아 핫딜 11번가 완본체', '에펨코리아 핫딜 조립PC', '핫딜 에펨코리아 7800X3D', '핫딜 에펨코리아 9800X3D'],
           'ce': ['쿨엔조이 완본체', '쿨엔조이 게이밍 PC 특가']}
won = lambda s: (lambda m: int(m.group(1).replace(',', '')) / 1e4 if m else 0)(re.search(r'(\d[\d,]{4,})\s*원', s or ''))
clean = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s)).replace('\\', '').replace('**', '').replace('PC Ie', 'PCIe')).strip()


def _when(s, now):   # '09:20'(오늘) · '2026.12.28' · '26.11.30' · '12.29' → ISO 시각
    try:
        m = re.fullmatch(r'(\d\d):(\d\d)', s)
        if m:
            t = now.replace(hour=int(m[1]), minute=int(m[2]), second=0, microsecond=0)
            return (t if t <= now else t - dt.timedelta(days=1)).isoformat(timespec='seconds')
        p = [int(x) for x in s.split('.')]
        if len(p) == 2:
            p = [now.year] + p
            if dt.date(*p) > now.date(): p[0] -= 1
        if p[0] < 100: p[0] += 2000
        return dt.datetime(*p, tzinfo=now.tzinfo).isoformat(timespec='seconds')
    except Exception:
        return ''


def parse_fm(txt, now):
    heads = list(re.finditer(r'^\s*#{2,4}\s*\[(.+)\]\((https://www\.fmkorea\.com/[^)\s]*document_srl=(\d+)[^)\s]*)\)', txt, re.M)); out = {}
    for i, m in enumerate(heads):
        seg = txt[m.end():heads[i + 1].start() if i + 1 < len(heads) else m.end() + 3000]
        g = lambda k: clean((re.search(k + r':\s*\[(.*?)\]\(', seg) or [None, ''])[1])
        d = re.search(r'/\s*(\d{4}\.\d\d\.\d\d|\d\d:\d\d)\s*/', seg); price = g('가격')
        out.setdefault(m[3], dict(id=m[3], title=re.sub(r'\s*\[\d+\]$', '', clean(m[1])), price=won(price), mall=g('쇼핑몰'), at=_when(d[1], now) if d else ''))
    return list(out.values())


def parse_ce(txt, now):
    heads = list(re.finditer(r'\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\(https://coolenjoy\.net/bbs/jirum/(\d+)[^)\s]*\)', txt)); out = {}
    for i, m in enumerate(heads):
        seg = txt[m.end():heads[i + 1].start() if i + 1 < len(heads) else m.end() + 3000]
        t = re.sub(r'(?:RTX|RX)?\s*(?:50|90)60\s*[TX]?\s*…$', '…', clean(m[1]))   # '…RTX 5060 T…'로 잘리면 기준 미달 5060으로 오해하니 지워서 'GPU 모름'(본문 확인)으로
        d = re.search(r'^\s*((?:\d\d\.)?\d\d\.\d\d|\d\d:\d\d)\s*$', seg, re.M)
        mall = re.match(r'\[([^\]]+)\]', t); pl = re.search(r'^\s*(\d[\d,]{4,}원)\s*$', seg, re.M)
        out.setdefault(m[2], dict(id=m[2], title=re.sub(r'^\[[^\]]+\]\s*', '', t), price=won(pl[1] if pl else t), mall='' if not mall or mall[1] == '기타' else mall[1], at=_when(d[1], now) if d else ''))
    return list(out.values())


def by_parallel(site, kw, now):
    import mcp_read
    txt = mcp_read.fetch_one(*mcp_read.SERVERS[0], {'fm': FM, 'ce': CE}[site] + Q(kw), '핫딜 글 제목·가격·날짜 목록', full=True)
    rows = {'fm': parse_fm, 'ce': parse_ce}[site](txt, now)
    if not rows: raise RuntimeError(f'글 0건(화면 형식이 바뀌었을 수 있음, {len(txt)}자)')
    return rows


def by_naver(site, floor):
    """floor보다 큰 글 번호만(네이버 웹문서엔 날짜가 없어 글 번호로 최근 글을 가름)."""
    cid, sec = os.environ.get('NAVER_CLIENT_ID', '').strip(), os.environ.get('NAVER_CLIENT_SECRET', '').strip()
    if not (cid and sec) and not os.environ.get('NAVER_VIA_PROXY'): raise RuntimeError('네이버 키 없음')
    hd = {'X-NCP-APIGW-API-KEY-ID': cid or 'proxy', 'X-NCP-APIGW-API-KEY': sec or 'proxy', 'User-Agent': 'pc-hotdeal-watch/1.0'}; out = {}
    for q in NAVER_Q[site]:
        u = 'https://naverapihub.apigw.ntruss.com/search/v1/webkr?' + urllib.parse.urlencode(dict(query=q, display=100))
        with urllib.request.urlopen(urllib.request.Request(u, headers=hd), timeout=20) as r: d = json.loads(r.read().decode('utf-8', 'replace'))
        for it in d.get('items', []):
            t, l = clean(it.get('title', '')), it.get('link', '')
            m = re.search(r'fmkorea\.com/(?:\S*document_srl=|best/)?(\d{9,})', l) if site == 'fm' else re.search(r'coolenjoy\.net/bbs/jirum/(\d+)', l)
            if not m or int(m[1]) <= floor or (site == 'fm' and not re.search(r'\s-\s핫딜', t)): continue   # 펨코는 핫딜 게시판 글만
            t = re.sub(r'\s+[->]\s+(핫딜|지름).*$', '', t); mall = re.match(r'\[([^\]]+)\]', t)
            out.setdefault(m[1], dict(id=m[1], title=re.sub(r'\s*\((?:무료|[\d,]+원)\)', '', re.sub(r'^\[[^\]]+\]\s*', '', t)), price=won(t), mall='' if not mall or mall[1] == '기타' else mall[1], at=''))
    return list(out.values())


def read(site, kw, now, floor):
    """(방법, 글 목록, 메모). 둘 다 안 되면 RuntimeError."""
    try: return 'Parallel', by_parallel(site, kw, now), ''
    except Exception as e: e1 = str(e)[:80]
    try: return '네이버', by_naver(site, floor), f'Parallel 실패({e1})'
    except Exception as e: raise RuntimeError(f'Parallel {e1} / 네이버 {str(e)[:60]}')


if __name__ == '__main__':
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    for site, kw in (('fm', '완본체'), ('fm', '조립'), ('ce', '완본체'), ('ce', 'PC')):
        try: rows = by_parallel(site, kw, now)
        except Exception as e: print(f'Parallel {site} {kw}: 실패 {str(e)[:150]}'); continue
        print(f'Parallel {site} {kw}: {len(rows)}건, 날짜 {sum(bool(r["at"]) for r in rows)}건, 가격 {sum(bool(r["price"]) for r in rows)}건')
        for r in rows[:4]: print('  ', r)
    for site, floor in (('fm', 10_640_000_000), ('ce', 3_600_000)):
        try: rows = by_naver(site, floor)
        except Exception as e: print(f'네이버 {site}: 실패 {str(e)[:150]}'); continue
        print(f'네이버 {site}: {len(rows)}건')
        for r in sorted(rows, key=lambda r: -int(r['id']))[:4]: print('  ', r)
