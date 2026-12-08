# 성능 지수 갱신 후보 감시(주 1회, 2026-12-08 사용자 결정)
#  자동화는 '감지와 후보 목록 쌓기'까지만 해요(Claude 자동 호출 없음, 검토는 사용자가 필요할 때 요청). 지수를 정하고 반영하는 건 Claude가 기존 방식대로(가이드·사용자 요구·벤치마크 여러 출처·과거 핫딜 비교) 검토해서 해요.
#  - Tom's Hardware GPU 계층표(래스터 1440p Ultra)와 CPU 계층표(1080p 게임 점수)를 읽어 지난주 사본과 비교해요.
#  - 후보: 표에 새로 올라온 GPU·CPU, 값이 바뀐 것, 우리 지수 표(verify.py C·G)에 없는데 딜에 나온 것(state/unknown_parts.json의 CPU·GPU).
#  - 결과: state/index_watch.json(사본·후보), 요약 페이지 직접 확인 탭. 새 후보가 생기면 푸시 한 번, 메일은 check.py 저녁 회차 요약에 한 줄(mailed로 중복 방지).
#  사용: python3 tools/index_watch.py <저장소>   (7일 안에 이미 돌았으면 아무것도 안 함, --force로 강제)
import datetime as dt, json, os, re, subprocess, sys, urllib.parse
from bs4 import BeautifulSoup

REPO = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else '.'
ST = os.path.join(REPO, 'state', 'index_watch.json')
KST = dt.timezone(dt.timedelta(hours=9)); NOW = dt.datetime.now(KST)
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
SRC = {'gpu': 'https://www.tomshardware.com/reviews/gpu-hierarchy,4388.html', 'cpu': 'https://www.tomshardware.com/reviews/cpu-hierarchy,4312.html'}

def jl(p, d):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return d

def get(u):
    r = subprocess.run(['curl', '-s', '-L', '-A', UA, '--max-time', '40', '-w', '\n%{http_code}', u], capture_output=True)
    body, _, code = r.stdout.rpartition(b'\n')
    if code != b'200': raise RuntimeError('HTTP ' + code.decode())
    return BeautifulSoup(body.decode('utf-8', 'replace'), 'html.parser')

def gcode(name):   # 'GeForce RTX 5060 Ti 16GB' → '5060TI16', 'Radeon RX 9070 XT' → '9070XT' (verify.py G 표 표기)
    n = re.sub(r'GEFORCE|RADEON|INTEL|NVIDIA|AMD|\(.*?\)', '', name.upper()); n = re.sub(r'\s+', '', n)
    n = re.sub(r'^(RTX|RX|GTX)', '', n)
    if n.startswith('5060TI') and '16GB' in n: return '5060TI16'
    if n.startswith('9060XT') and '8GB' in n: return '9060XT8'
    return re.sub(r'\d+GB$', '', n)

def ccode(name):   # 'Ryzen 7 9800X3D ($480)' → '9800X3D', 'Core Ultra 7 270K Plus' → '270K', 'Core i5-14400' → '14400'
    n = re.sub(r'\(.*?\)', '', name).upper()
    m = re.search(r'(\d{3,5}[A-Z0-9]*)', n.replace('-', ' '))
    return m.group(1) if m else re.sub(r'\s+', '', n)

def read():
    snap = {'gpu': {}, 'cpu': {}}
    s = get(SRC['gpu'])
    t = next(t for t in s.select('table') if 'Rasterization' in (t.find_previous(['h2', 'h3']).get_text() if t.find_previous(['h2', 'h3']) else ''))
    head = [c.get_text(' ', strip=True) for c in t.select('tr')[0].select('th,td')]
    k = next(i for i, h in enumerate(head) if '1440p' in h)
    for tr in t.select('tr')[1:]:
        c = [x.get_text(' ', strip=True) for x in tr.select('th,td')]
        m = re.search(r'\(([\d.]+)\)', c[k]) if len(c) > k else None
        if c and m: snap['gpu'][c[0]] = {'code': gcode(c[0]), 'fps1440': float(m.group(1)), 'pct': c[k].split('(')[0].strip()}
    s = get(SRC['cpu'])
    t = next(t for t in s.select('table') if 'Gaming CPU' in (t.find_previous(['h2', 'h3']).get_text() if t.find_previous(['h2', 'h3']) else ''))
    head = [c.get_text(' ', strip=True) for c in t.select('tr')[0].select('th,td')]
    k = next(i for i, h in enumerate(head) if 'Gaming Score' in h or '1080p' in h)
    for tr in t.select('tr')[1:]:
        c = [x.get_text(' ', strip=True) for x in tr.select('th,td')]
        m = re.search(r'([\d.]+)%', c[k]) if len(c) > k else None
        if c and m: snap['cpu'][c[0]] = {'code': ccode(c[0]), 'score1080': float(m.group(1))}
    if len(snap['gpu']) < 10 or len(snap['cpu']) < 10: raise RuntimeError(f"표를 거의 못 읽음(GPU {len(snap['gpu'])}, CPU {len(snap['cpu'])})")
    return snap

def our_tables():
    src = open(os.path.join(REPO, 'data', 'verify.py'), encoding='utf-8').read()
    keys = lambda name: set(re.findall(r"'([0-9A-Z]+)'\s*:", (re.search(r'^' + name + r'\s*=\s*\{(.*?)\}', src, re.S | re.M) or re.match('', '')).group(1) or ''))
    return keys('G'), keys('C')

def main():
    st = jl(ST, {})
    if st.get('last') and '--force' not in sys.argv and dt.datetime.fromisoformat(st['last']) > NOW - dt.timedelta(days=7): print('index_watch: 이번 주 이미 확인'); return
    try: snap = read()
    except Exception as e:
        st.update(last=NOW.isoformat(timespec='minutes'), error=str(e)[:200]); json.dump(st, open(ST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('index_watch: 표를 못 읽음', e); return
    G, C = our_tables(); old = st.get('snap') or {}
    cand = {(c['kind'], c['name']): c for c in st.get('cand', [])}
    def add(kind, name, why, **v):
        key = (kind, name)
        if key not in cand: cand[key] = dict(kind=kind, name=name, why=why, first=NOW.isoformat(timespec='minutes'), **v); return True
        cand[key].update(v); return False
    new = 0
    gate = min([v['fps1440'] for n, v in snap['gpu'].items() if v['code'] in ('5060TI', '9060XT8')] or [0]) * 0.95   # 최소 성능선(5060 Ti 8GB급) 밑은 무시
    for kind, rows, ours, val in (('GPU', snap['gpu'], G, 'fps1440'), ('CPU', snap['cpu'], C, 'score1080')):
        before = (old.get(kind.lower()) or {})
        for name, v in rows.items():
            if kind == 'GPU' and v['fps1440'] < gate: continue
            if old and name not in before: new += add(kind, name, "Tom's 표에 새로 올라옴" + ('' if v['code'] in ours else ' · 우리 지수 표에 없음'), code=v['code'], value=v[val])
            elif name in before and before[name].get(val) != v[val] and v['code'] in ours:
                new += add(kind, name, f"Tom's 값 바뀜 {before[name].get(val)} → {v[val]}", code=v['code'], value=v[val])
    for u in jl(os.path.join(REPO, 'state', 'unknown_parts.json'), []):   # 딜에 나왔는데 지수 표에 없는 CPU·GPU
        if u.get('kind') in ('CPU', 'GPU'): new += add(u['kind'], u['name'], '딜에 나왔는데 우리 지수 표에 없음', links=(u.get('links') or [])[-3:])
    st.update(last=NOW.isoformat(timespec='minutes'), error='', snap=snap, cand=list(cand.values())[-200:],
              src=SRC, note="Tom's 값은 참고용 원자료예요. 지수는 Claude가 기존 방식(Tom's+TPU 평균 등, 16·18번 문서)으로 정해 data/verify.py에 반영해요.")
    json.dump(st, open(ST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"index_watch: GPU {len(snap['gpu'])}·CPU {len(snap['cpu'])}개 읽음, 새 후보 {new}개, 전체 후보 {len(cand)}개" + ('' if old else ' (첫 실행: 기준 사본만 저장)'))
    url = os.environ.get('NTFY_URL')
    if new and url:
        subprocess.run(['curl', '-s', '--max-time', '20', '-H', 'Click: https://jihune.github.io/pc-hotdeal-watch/#manual', '-d',
                        f'성능 지수 갱신 후보 {new}개가 새로 생겼어요. 자동 반영은 안 해요. 필요할 때 Claude에게 검토를 요청해 주세요(요약 페이지 직접 확인 탭).',
                        url + '?title=' + urllib.parse.quote('[PC 핫딜] 성능 지수 갱신 후보')], capture_output=True)

if __name__ == '__main__':
    main()
