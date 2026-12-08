import subprocess, re, json
from bs4 import BeautifulSoup
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
out = []
for u in ['https://www.tomshardware.com/reviews/gpu-hierarchy,4388.html', 'https://www.tomshardware.com/reviews/cpu-hierarchy,4312.html',
          'https://www.techpowerup.com/gpu-specs/', 'https://www.techpowerup.com/gpu-specs/geforce-rtx-5070-ti.c4243']:
    r = subprocess.run(['curl', '-s', '-L', '-A', UA, '--max-time', '40', '-w', '\n%{http_code}', u], capture_output=True)
    body, _, code = r.stdout.rpartition(b'\n'); h = body.decode('utf-8', 'replace')
    out.append(f'== {u} HTTP {code.decode()} {len(h)}B')
    s = BeautifulSoup(h, 'html.parser')
    m = re.search(r'(Updated|Last updated)[^<]{0,80}', h); out.append('updated: ' + (m.group(0) if m else '-'))
    for i, t in enumerate(s.select('table')[:8]):
        rows = t.select('tr')
        out.append(f'-- table {i} rows {len(rows)} caption {(t.find_previous(["h2","h3"]).get_text(" ", strip=True)[:80] if t.find_previous(["h2","h3"]) else "")}')
        for tr in rows[:4]: out.append('   ' + ' | '.join(c.get_text(' ', strip=True)[:30] for c in tr.select('th,td'))[:300])
open('/tmp/res2.txt', 'w').write('\n'.join(out)); print('\n'.join(out))
