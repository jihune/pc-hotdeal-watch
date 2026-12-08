# 일회성 시험(병합 전 삭제): DB의 루리웹 딜 6건을 Gemini 1차 검토 → 스크립트 채점하고, 기존(Claude) 부품 점수·점수와 비교
import json, os, re, sys, time, random, subprocess, datetime as dt
ROOT = os.getcwd(); VER = os.path.join(ROOT, 'data'); sys.path.insert(0, os.path.join(ROOT, 'tools'))
import ocr_read as OCRM, gemini_review as GRV
from bs4 import BeautifulSoup
s = open('check.py', encoding='utf-8').read()
sv = open(VER + '/chk/score_v5.py', encoding='utf-8').read().split('T, HALF, BASE0')[0].replace("here = sys.argv[0].rsplit('/', 1)[0] if '/' in sys.argv[0] else '.'", f"here = {VER!r}")
ns = {}; exec(sv, ns); g = {'re': re, 'C': ns['ns']['C']}
i = s.index('LOWGPU = re.compile'); exec(s[i:s.index('\n', i)], g)
i = s.index('def parse(t):'); exec(s[i:s.index('GPU_RE =', i)], g)
scorer, intel = GRV.load_scorer(VER); R = GRV.load_rules()
DB = {r['id']: r for r in json.load(open(VER + '/verified_m.json', encoding='utf-8'))}
ids = ['R95220', 'R95291', 'R96731', '루리웹-97093', '루리웹-98235', '루리웹-101234']
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
out = []
for k in ids:
    db = DB[k]; link = db['link']; d = f'/tmp/cmp/{k}'; os.makedirs(d, exist_ok=True)
    time.sleep(random.uniform(6, 10))
    html = subprocess.run(['curl', '-s', '-L', '-A', UA, '--max-time', '30', link], capture_output=True).stdout.decode('utf-8', 'replace')
    b = BeautifulSoup(html, 'html.parser').select_one('.view_content')
    if not b: out.append(f'{k}: 본문 못 읽음'); continue
    body = b.get_text('\n', strip=True)[:8000]; imgs = []
    for n, u in enumerate([i.get('data-original') or i.get('src') for i in b.select('img')][:10]):
        if not u or u.startswith('data:'): continue
        u = 'https:' + u if u.startswith('//') else u; fn = f'{d}/img{n:02d}' + (os.path.splitext(u.split('?')[0])[1][:5] or '.jpg')
        time.sleep(random.uniform(1, 2))
        r = subprocess.run(['curl', '-s', '-L', '-A', UA, '-e', link, '--max-time', '30', '-o', fn, '-w', '%{http_code}', u], capture_output=True, text=True)
        if r.stdout == '200' and os.path.getsize(fn) > 2000: imgs.append(os.path.basename(fn))
    txt, _ = OCRM.ocr([f'{d}/{x}' for x in imgs])
    if txt: open(f'{d}/ocr.txt', 'w', encoding='utf-8').write(txt)
    q = dict(title=db['title'], link=link, price=db['price'], date=db['date'], body=body, images=imgs)
    res, note = GRV.review(q, d, OCRM.call, OCRM.img_parts, g['parse'], scorer, intel, dt.date.today(), R, g['LOWGPU'])
    ref = dict(db); scorer(ref)
    line = [f"{k} {db['cpu']}+{db['gpu']} {db['price']}만 이미지 {len(imgs)}장 | 기존: 점수 {ref['score']} 보드 {db['board']} AS {db['as_']} 사양 {db['spec']} 파워 {db['psu']} SSD {db['ssd']} 기타 {db['oth']}"]
    if res is None: line.append(f'  Gemini 실패 {note}')
    else:
        for r in res['rows']:
            if r.get('skip'): line.append('  원문: ' + json.dumps([{k: c.get(k) for k in ('name', 'cpu', 'gpu', 'ram_total_gb')} for c in res['raw'].get('configs', [])], ensure_ascii=False)[:400])
            line.append(f"  Gemini({note}): {r.get('skip') or ''} 점수 {r.get('score')} 가격 {r.get('price')} {r.get('cpu')}+{r.get('gpu')} 보드 {r.get('board')} AS {r.get('as_')} 사양 {r.get('spec')} 파워 {r.get('psu')} SSD {r.get('ssd')} 기타 {r.get('oth')} | {r.get('tags')} | {r.get('basis')}")
    line.append('  DB 부품: ' + db['parts'][:160])
    out.append('\n'.join(line)); print(out[-1], flush=True)
open('/tmp/res2.txt', 'w', encoding='utf-8').write('\n\n'.join(out))
